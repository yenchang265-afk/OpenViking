# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Serve the preset directories without storing them.

Every user space gets the same preset directories (``memories/preferences``,
``sessions``, ``tools``, ...) and every account the same ``agent/skills``,
``resources/assets``, ... with fixed L0/L1 text. Storing them costs two objects
per directory per user or account, which dominates the object count of an
object store backend. This client keeps them virtual: once a scope root
(``/local/{account}/user/{user}``, ``/local/{account}/agent``,
``/local/{account}/resources``) is initialized (its ``.abstract.md`` is
stored), its preset descendants and their ``.abstract.md`` / ``.overview.md``
read as present with the built-in text.
The builtin system assets (:mod:`._packaged_assets`) are served the same way
below every initialized account. Anything really stored wins, and writes go to
storage: a write into a virtual directory first stores the parents it needs,
so the directory becomes real once something is written into it. Glob and grep
run inside the storage backend, so this client adds the matches of virtual
entries itself (:mod:`._virtual_search`).
"""

from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Callable, Dict, List, Optional

from openviking.concurrency import bounded_map
from openviking.pyagfs.async_client import AsyncAGFSClient
from openviking.server.error_mapping import is_not_found_error
from openviking.storage.viking_fs._overlay_entries import (
    _dfs_order,
    _dir_info,
    _file_info,
    _merge_window,
    _page,
    _sorted_entries,
    _window,
    visibility,
)
from openviking.storage.viking_fs._packaged_assets import (
    is_packaged_dir,
    packaged_bytes,
    packaged_candidates,
    packaged_children,
    packaged_dirs,
    packaged_files,
    split_account_path,
)
from openviking.storage.viking_fs._preset_tree import (
    _SUMMARY_LEVELS,
    Rel,
    _is_container,
    _preset_children,
    _split_scope_path,
    _summary_bytes,
    preset_tree,
)
from openviking.storage.viking_fs._virtual_search import (
    compile_glob,
    decode_glob_token,
    encode_glob_token,
    grep_virtual_files,
    is_excluded_path,
    rel_path_key,
)

# Storage checks of virtual glob/grep candidates in flight at once.
_STAT_CONCURRENCY = 8


class PresetOverlayAGFSClient(AsyncAGFSClient):
    """``AsyncAGFSClient`` that serves missing preset directories and builtin assets from code."""

    async def _real_stat(self, path: str) -> Optional[Dict[str, Any]]:
        try:
            return await super().stat(path)
        except Exception as exc:
            if is_not_found_error(exc):
                return None
            raise

    async def _anchor_mod_time(self, user_root: str) -> Optional[str]:
        """modTime of an initialized scope root, or None.

        Initialization stores the root's ``.abstract.md``; a root that only holds
        sessions or uploads was never initialized and gets no preset directories.
        """
        info, summary = await asyncio.gather(
            self._real_stat(user_root), self._real_stat(f"{user_root}/.abstract.md")
        )
        if not info or not info.get("isDir", info.get("is_dir")) or summary is None:
            return None
        return str(info.get("modTime", ""))

    async def _account_mod_time(self, account_root: str) -> Optional[str]:
        """An account is initialized once its ``agent`` scope root is."""
        return await self._anchor_mod_time(f"{account_root}/agent")

    async def is_initialized(self, root: str) -> bool:
        """Whether the scope root is initialized, so its preset directories are served."""
        return await self._anchor_mod_time(root) is not None

    async def is_stored(self, path: str) -> bool:
        """Whether storage itself holds ``path``, ignoring anything served from code."""
        return await self._real_stat(path) is not None

    @staticmethod
    def _preset_dir(path: str) -> Optional[tuple[str, Rel]]:
        split = _split_scope_path(path)
        if split is None or split[1] not in preset_tree(split[0]):
            return None
        return split

    @classmethod
    def _preset_summary(cls, path: str) -> Optional[tuple[str, Rel, str]]:
        parent, _, filename = path.rstrip("/").rpartition("/")
        if filename not in _SUMMARY_LEVELS:
            return None
        found = cls._preset_dir(parent)
        return None if found is None else (*found, filename)

    @classmethod
    def _virtual_file_bytes(cls, path: str) -> Optional[bytes]:
        """Built-in bytes of a virtual file, without checking that its root is initialized."""
        summary = cls._preset_summary(path)
        if summary is not None:
            return _summary_bytes(*summary)
        account = split_account_path(path)
        if account is not None and account[1] in packaged_files():
            return packaged_bytes(account[1])
        return None

    async def _virtual_node(self, path: str) -> Optional[tuple[bool, Optional[bytes], str]]:
        """(is_dir, file bytes, modTime) when ``path`` is served from code, else None."""
        directory = self._preset_dir(path)
        summary = None if directory else self._preset_summary(path)
        if directory or summary:
            mod_time = await self._anchor_mod_time((directory or summary)[0])
            if mod_time is None:
                return None
            return (
                (True, None, mod_time) if directory else (False, _summary_bytes(*summary), mod_time)
            )
        account = split_account_path(path)
        if account is None or not account[1]:
            return None
        account_root, rel = account
        if rel not in packaged_dirs() and rel not in packaged_files():
            return None
        mod_time = await self._account_mod_time(account_root)
        if mod_time is None:
            return None
        if rel in packaged_dirs():
            return True, None, mod_time
        return False, packaged_bytes(rel), mod_time

    async def _is_virtual_dir(self, path: str) -> bool:
        node = await self._virtual_node(path)
        return node is not None and node[0]

    @staticmethod
    def _in_virtual_scope(path: str) -> bool:
        """Whether a listing, tree, glob or grep of ``path`` may include virtual entries."""
        if _is_container(path):
            return True
        split = _split_scope_path(path)
        if split is not None and (not split[1] or split[1] in preset_tree(split[0])):
            return True
        account = split_account_path(path)
        return account is not None and is_packaged_dir(account[1])

    # -- reads -------------------------------------------------------------

    async def stat(
        self,
        path: str,
        *,
        fs_ctx: Dict[str, str] | None = None,
        bypass_cache: bool = False,
        refresh: bool = False,
    ) -> Dict[str, Any]:
        try:
            return await super().stat(
                path, fs_ctx=fs_ctx, bypass_cache=bypass_cache, refresh=refresh
            )
        except Exception as exc:
            if not is_not_found_error(exc):
                raise
            node = await self._virtual_node(path)
            if node is None:
                raise
            name = path.rstrip("/").rsplit("/", 1)[-1]
            is_dir, data, mod_time = node
            return _dir_info(name, mod_time) if is_dir else _file_info(name, len(data), mod_time)

    async def read(
        self,
        path: str,
        offset: int = 0,
        size: int = -1,
        stream: bool = False,
        *,
        fs_ctx: Dict[str, str] | None = None,
    ) -> Any:
        try:
            return await super().read(path, offset, size, stream, fs_ctx=fs_ctx)
        except Exception as exc:
            return await self._read_virtual_or_raise(exc, path, offset, size)

    async def cat(
        self,
        path: str,
        offset: int = 0,
        size: int = -1,
        stream: bool = False,
        *,
        fs_ctx: Dict[str, str] | None = None,
    ) -> Any:
        try:
            return await super().cat(path, offset, size, stream, fs_ctx=fs_ctx)
        except Exception as exc:
            return await self._read_virtual_or_raise(exc, path, offset, size)

    async def _read_virtual_or_raise(
        self, exc: Exception, path: str, offset: int, size: int
    ) -> bytes:
        if not is_not_found_error(exc):
            raise exc
        node = await self._virtual_node(path)
        if node is None or node[0]:
            raise exc
        data = node[1]
        return data[offset:] if size < 0 else data[offset : offset + size]

    # -- writes ------------------------------------------------------------

    async def _parent_is_virtual(self, path: str) -> bool:
        """Whether ``path``'s parent reads as a directory from code but is not stored."""
        parent = path.rstrip("/").rpartition("/")[0]
        if not await self._is_virtual_dir(parent):
            return False
        return not await self.is_stored(parent)

    async def _store_virtual_parents(self, path: str, fs_ctx: Dict[str, str] | None) -> None:
        await super().ensure_parent_dirs(path, fs_ctx=fs_ctx)

    async def _with_stored_parents(
        self, path: str, fs_ctx: Dict[str, str] | None, call: Callable[[], Awaitable[Any]]
    ) -> Any:
        """Run ``call``; if it fails because a virtual parent is not stored, store it and retry once.

        Backends such as the local one refuse to create an entry whose parent is
        missing, while ``stat`` reports a virtual parent as present.
        """
        try:
            return await call()
        except Exception as exc:
            if not is_not_found_error(exc) or not await self._parent_is_virtual(path):
                raise
        await self._store_virtual_parents(path, fs_ctx)
        return await call()

    async def mkdir(
        self, path: str, mode: str = "755", *, fs_ctx: Dict[str, str] | None = None
    ) -> Dict[str, Any]:
        return await self._with_stored_parents(
            path,
            fs_ctx,
            lambda: super(PresetOverlayAGFSClient, self).mkdir(path, mode, fs_ctx=fs_ctx),
        )

    async def write(
        self,
        path: str,
        data: Any,
        max_retries: int = 3,
        *,
        fs_ctx: Dict[str, str] | None = None,
        auto_pathlock: bool = True,
    ) -> str:
        def call() -> Awaitable[str]:
            return super(PresetOverlayAGFSClient, self).write(
                path, data, max_retries, fs_ctx=fs_ctx, auto_pathlock=auto_pathlock
            )

        if isinstance(data, (bytes, bytearray, memoryview)):
            return await self._with_stored_parents(path, fs_ctx, call)
        # A stream cannot be replayed after a failed attempt: prepare the parent first.
        if await self._parent_is_virtual(path):
            await self._store_virtual_parents(path, fs_ctx)
        return await call()

    async def write_file_from_path(
        self,
        path: str,
        local_path: Any,
        *,
        fs_ctx: Dict[str, str] | None = None,
        auto_pathlock: bool = True,
    ) -> int:
        return await self._with_stored_parents(
            path,
            fs_ctx,
            lambda: super(PresetOverlayAGFSClient, self).write_file_from_path(
                path, local_path, fs_ctx=fs_ctx, auto_pathlock=auto_pathlock
            ),
        )

    async def mv(
        self,
        old_path: str,
        new_path: str,
        *,
        fs_ctx: Dict[str, str] | None = None,
        auto_pathlock: bool = True,
    ) -> Dict[str, Any]:
        return await self._with_stored_parents(
            new_path,
            fs_ctx,
            lambda: super(PresetOverlayAGFSClient, self).mv(
                old_path, new_path, fs_ctx=fs_ctx, auto_pathlock=auto_pathlock
            ),
        )

    # -- listings ----------------------------------------------------------

    async def ls_stored(
        self, path: str, *, fs_ctx: Dict[str, str] | None = None
    ) -> List[Dict[str, Any]]:
        """List only what storage holds, without virtual entries."""
        return await super().ls(path, fs_ctx=fs_ctx)

    async def ls(
        self,
        path: str = "/",
        *,
        offset: int = 0,
        limit: int | None = None,
        sort_by: str | None = None,
        sort_order: str = "asc",
        fs_ctx: Dict[str, str] | None = None,
    ) -> List[Dict[str, Any]]:
        paging = {"offset": offset, "limit": limit, "sort_by": sort_by, "sort_order": sort_order}
        split = _split_scope_path(path)
        if split is not None and (not split[1] or split[1] in preset_tree(split[0])):
            return await self._ls_preset(path, *split, fs_ctx=fs_ctx, **paging)
        account = split_account_path(path)
        if account is not None and is_packaged_dir(account[1]):
            return await self._ls_packaged(path, *account, fs_ctx=fs_ctx, **paging)
        return await super().ls(path, fs_ctx=fs_ctx, **paging)

    async def _ls_preset(
        self,
        path: str,
        user_root: str,
        rel: Rel,
        *,
        offset: int,
        limit: Optional[int],
        sort_by: Optional[str],
        sort_order: str,
        fs_ctx: Dict[str, str] | None,
    ) -> List[Dict[str, Any]]:
        child_dirs = _preset_children(user_root, rel)
        if rel and not child_dirs:
            # A leaf preset directory may hold many files: keep paging in storage.
            try:
                return await super().ls(
                    path,
                    offset=offset,
                    limit=limit,
                    sort_by=sort_by,
                    sort_order=sort_order,
                    fs_ctx=fs_ctx,
                )
            except Exception as exc:
                if not is_not_found_error(exc):
                    raise
                mod_time = await self._anchor_mod_time(user_root)
                if mod_time is None:
                    raise
                summaries = [
                    self._summary_info(user_root, rel, n, mod_time) for n in _SUMMARY_LEVELS
                ]
                return _page(_sorted_entries(summaries, sort_by, sort_order), offset, limit)

        real = await self._ls_window(
            path, _window(offset, limit), sort_by=sort_by, sort_order=sort_order, fs_ctx=fs_ctx
        )
        present = {entry.get("name") for entry in real}
        missing_dirs = [name for name in child_dirs if name not in present]
        missing_summaries = [name for name in _SUMMARY_LEVELS if name not in present] if rel else []
        added: List[Dict[str, Any]] = []
        if missing_dirs or missing_summaries:
            mod_time = await self._anchor_mod_time(user_root)
            if mod_time is not None:
                added = [_dir_info(name, mod_time) for name in missing_dirs] + [
                    self._summary_info(user_root, rel, name, mod_time) for name in missing_summaries
                ]
        return _merge_window(
            real, added, lambda e: _sorted_entries(e, sort_by, sort_order), offset, limit
        )

    async def _ls_packaged(
        self,
        path: str,
        account_root: str,
        rel: Rel,
        *,
        offset: int,
        limit: Optional[int],
        sort_by: Optional[str],
        sort_order: str,
        fs_ctx: Dict[str, str] | None,
    ) -> List[Dict[str, Any]]:
        real = await self._ls_window(
            path, _window(offset, limit), sort_by=sort_by, sort_order=sort_order, fs_ctx=fs_ctx
        )
        present = {entry.get("name") for entry in real}
        dirs, files = packaged_children(rel)
        missing = [(n, True) for n in dirs if n not in present] + [
            (n, False) for n in files if n not in present
        ]
        added: List[Dict[str, Any]] = []
        if missing:
            mod_time = await self._account_mod_time(account_root)
            if mod_time is not None:
                added = [
                    _dir_info(name, mod_time)
                    if is_dir
                    else _file_info(name, len(packaged_bytes((*rel, name))), mod_time)
                    for name, is_dir in missing
                ]
        return _merge_window(
            real, added, lambda e: _sorted_entries(e, sort_by, sort_order), offset, limit
        )

    async def _ls_window(
        self, path: str, window: Optional[int], **listing: Any
    ) -> List[Dict[str, Any]]:
        """The stored prefix one page needs; empty for an unstored virtual directory."""
        try:
            return await super().ls(path, limit=window, **listing)
        except Exception as exc:
            if not is_not_found_error(exc) or not await self._is_virtual_dir(path):
                raise
            return []

    @staticmethod
    def _summary_info(user_root: str, rel: Rel, filename: str, mod_time: str) -> Dict[str, Any]:
        return _file_info(filename, len(_summary_bytes(user_root, rel, filename)), mod_time)

    async def tree_directory(
        self,
        path: str,
        show_hidden: bool = False,
        node_limit: int | None = None,
        level_limit: int | None = None,
        *,
        offset: int = 0,
        sort_by: str | None = None,
        sort_order: str = "asc",
        directories_only: bool = False,
        fs_ctx: Dict[str, str] | None = None,
    ) -> list[Dict[str, Any]]:
        if not self._in_virtual_scope(path):
            return await super().tree_directory(
                path,
                show_hidden,
                node_limit,
                level_limit,
                offset=offset,
                sort_by=sort_by,
                sort_order=sort_order,
                directories_only=directories_only,
                fs_ctx=fs_ctx,
            )
        base = path.rstrip("/")
        real = await self._stored_tree(
            path,
            show_hidden,
            _window(offset, node_limit),
            level_limit,
            sort_by=sort_by,
            sort_order=sort_order,
            directories_only=directories_only,
            fs_ctx=fs_ctx,
        )
        added = await self._virtual_entries(
            base, real, level_limit, show_hidden=show_hidden, directories_only=directories_only
        )
        return _merge_window(
            real,
            added,
            lambda entries: _dfs_order(base, entries, sort_by, sort_order),
            offset,
            node_limit,
        )

    async def _stored_tree(self, path: str, *args: Any, **kwargs: Any) -> List[Dict[str, Any]]:
        """Stored tree entries; empty when ``path`` itself is a virtual directory."""
        try:
            return await super().tree_directory(path, *args, **kwargs)
        except Exception as exc:
            if not is_not_found_error(exc) or not await self._is_virtual_dir(path):
                raise
            return []

    async def _virtual_entries(
        self,
        base: str,
        real: List[Dict[str, Any]],
        level_limit: Optional[int],
        *,
        show_hidden: bool,
        directories_only: bool,
    ) -> List[Dict[str, Any]]:
        """Tree entries served from code below ``base`` that ``real`` does not hold."""
        present = {entry["path"].rstrip("/") for entry in real}
        found: List[tuple[str, Dict[str, Any]]] = []
        for user_root, mod_time in await self._tree_user_roots(_split_scope_path(base), real):
            for candidate, rel, filename in self._tree_candidates(
                user_root, base, present, level_limit, show_hidden, directories_only
            ):
                name = candidate.rsplit("/", 1)[-1]
                info = (
                    _dir_info(name, mod_time)
                    if filename is None
                    else self._summary_info(user_root, rel, filename, mod_time)
                )
                found.append((candidate, info))
        for account_root, mod_time in await self._tree_accounts(base, real):
            for candidate, rel, is_dir in packaged_candidates(
                account_root, base, present, level_limit, show_hidden, directories_only
            ):
                name = candidate.rsplit("/", 1)[-1]
                info = (
                    _dir_info(name, mod_time)
                    if is_dir
                    else _file_info(name, len(packaged_bytes(rel)), mod_time)
                )
                found.append((candidate, info))
        return [
            {"path": path, "rel_path": path[len(base) + 1 :], "info": info, "extra": {}}
            for path, info in found
        ]

    async def _tree_user_roots(
        self, split: Optional[tuple[str, Rel]], real: List[Dict[str, Any]]
    ) -> List[tuple[str, str]]:
        """(scope root, modTime) pairs whose preset directories the tree may show."""
        if split is not None:
            if split[1] and split[1] not in preset_tree(split[0]):
                return []
            mod_time = await self._anchor_mod_time(split[0])
            return [] if mod_time is None else [(split[0], mod_time)]
        # Container: only scope roots inside the read window.
        roots = [
            entry["path"].rstrip("/")
            for entry in real
            if entry.get("info", {}).get("isDir")
            and _split_scope_path(entry["path"]) == (entry["path"].rstrip("/"), ())
        ]
        mod_times = await asyncio.gather(*(self._anchor_mod_time(root) for root in roots))
        return [(root, mod) for root, mod in zip(roots, mod_times, strict=True) if mod is not None]

    async def _tree_accounts(self, base: str, real: List[Dict[str, Any]]) -> List[tuple[str, str]]:
        """(account root, modTime) pairs whose builtin assets the tree may show."""
        account = split_account_path(base)
        if account is not None:
            roots = [account[0]] if is_packaged_dir(account[1]) else []
        elif base == "/local":
            roots = [
                entry["path"].rstrip("/")
                for entry in real
                if entry.get("info", {}).get("isDir")
                and split_account_path(entry["path"]) == (entry["path"].rstrip("/"), ())
            ]
        else:
            roots = []
        mod_times = await asyncio.gather(*(self._account_mod_time(root) for root in roots))
        return [(root, mod) for root, mod in zip(roots, mod_times, strict=True) if mod is not None]

    @staticmethod
    def _tree_candidates(
        user_root: str,
        base: str,
        present: set[str],
        level_limit: Optional[int],
        show_hidden: bool,
        directories_only: bool,
    ) -> List[tuple[str, Rel, Optional[str]]]:
        """Missing preset dirs (and hidden summaries) under ``base`` within the level limit."""
        visible = visibility(base, present, level_limit)
        found: List[tuple[str, Rel, Optional[str]]] = []
        for rel in preset_tree(user_root):
            directory = "/".join((user_root, *rel))
            if visible(directory):
                found.append((directory, rel, None))
            if show_hidden and not directories_only:
                for filename in _SUMMARY_LEVELS:
                    summary = f"{directory}/{filename}"
                    if visible(summary):
                        found.append((summary, rel, filename))
        return found

    # -- search ------------------------------------------------------------

    async def glob_directory(
        self,
        path: str,
        pattern: str,
        show_hidden: bool = False,
        page_size: int | None = None,
        level_limit: int | None = None,
        continuation_token: str | None = None,
        *,
        fs_ctx: Dict[str, str] | None = None,
    ) -> Dict[str, Any]:
        if not self._emulates_search(path) or (page_size is not None and page_size <= 0):
            return await super().glob_directory(
                path,
                pattern,
                show_hidden,
                page_size,
                level_limit,
                continuation_token,
                fs_ctx=fs_ctx,
            )
        query = (path, pattern, show_hidden, level_limit)
        start = decode_glob_token(continuation_token, query)
        try:
            real = (
                await super().glob_directory(
                    path, pattern, show_hidden, None, level_limit, None, fs_ctx=fs_ctx
                )
            ).get("entries", [])
        except Exception as exc:
            if not is_not_found_error(exc) or not await self._is_virtual_dir(path):
                raise
            real = []
        matches = compile_glob(pattern)
        virtual = [
            {
                "path": entry["path"],
                "rel_path": entry["rel_path"],
                "name": entry["info"]["name"],
                "is_dir": entry["info"]["isDir"],
            }
            for entry in await self._unstored_virtual_entries(
                path,
                level_limit,
                show_hidden=show_hidden,
                keep=lambda entry: matches(entry["rel_path"]),
                fs_ctx=fs_ctx,
            )
        ]
        merged = sorted([*real, *virtual], key=lambda entry: rel_path_key(entry["rel_path"]))
        if start > len(merged):
            raise ValueError("continuation token out of range")
        end = len(merged) if page_size is None else min(len(merged), start + page_size)
        token = encode_glob_token(end, query) if end < len(merged) else None
        return {"entries": merged[start:end], "next_token": token}

    async def grep(self, **kwargs: Any) -> Dict[str, Any]:
        path = kwargs.get("path")
        try:
            result = await super().grep(**kwargs)
        except Exception as exc:
            if not isinstance(path, str) or not is_not_found_error(exc):
                raise
            node = await self._virtual_node(path)
            if node is None:
                raise
            if not node[0]:  # a virtual file: grep its built-in bytes as RagFS would
                return grep_virtual_files(kwargs, {"matches": [], "count": 0}, [(".", node[1])])
            result = {"matches": [], "count": 0}
        if not isinstance(path, str) or not self._emulates_search(path):
            return result
        limit = kwargs.get("node_limit")
        if limit is not None and len(result.get("matches", [])) >= limit:
            return result
        exclude = kwargs.get("exclude_path")
        recursive = kwargs.get("recursive", True)

        def keep(entry: Dict[str, Any]) -> bool:
            return (
                not entry["info"]["isDir"]
                and not (exclude and is_excluded_path(entry["path"], exclude))
                and (recursive or "/" not in entry["rel_path"])
            )

        entries = await self._unstored_virtual_entries(
            path, kwargs.get("level_limit"), show_hidden=True, keep=keep, fs_ctx=kwargs.get("ctx")
        )
        selected = [
            (entry["rel_path"], data)
            for entry in sorted(entries, key=lambda e: rel_path_key(e["rel_path"]))
            if (data := self._virtual_file_bytes(entry["path"])) is not None
        ]
        return grep_virtual_files(kwargs, result, selected)

    @classmethod
    def _emulates_search(cls, path: str) -> bool:
        """Whether glob and grep of ``path`` add virtual matches.

        Of the containers only an account root does, for its account-level scope
        roots and builtin assets: ``/local`` and ``/local/{account}/user`` would
        need every user root, so they keep the backend result alone.
        """
        base = path.rstrip("/")
        if _is_container(base):
            account = split_account_path(base)
            return account is not None and not account[1]
        return cls._in_virtual_scope(path)

    async def _unstored_virtual_entries(
        self,
        path: str,
        level_limit: Optional[int],
        *,
        show_hidden: bool,
        keep: Callable[[Dict[str, Any]], bool],
        fs_ctx: Dict[str, str] | None,
    ) -> List[Dict[str, Any]]:
        """Virtual entries below ``path`` that ``keep`` accepts and storage does not hold.

        The candidates are known from code, so each kept one is checked in
        storage instead of walking the stored tree.
        """
        base = path.rstrip("/")
        roots: List[Dict[str, Any]] = []
        if _is_container(base):  # an account root: offer its account-level scope roots
            roots = [
                {"path": f"{base}/{scope}", "info": {"isDir": True}}
                for scope in ("agent", "resources")
            ]
        candidates = [
            entry
            for entry in await self._virtual_entries(
                base, roots, level_limit, show_hidden=show_hidden, directories_only=False
            )
            if keep(entry)
        ]
        stored = await bounded_map(
            candidates, lambda entry: self.is_stored(entry["path"]), concurrency=_STAT_CONCURRENCY
        )
        return [entry for entry, is_stored in zip(candidates, stored, strict=True) if not is_stored]
