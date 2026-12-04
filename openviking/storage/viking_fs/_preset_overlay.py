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
Anything really stored wins, and writes go to storage: a write into a preset
directory first stores the preset parents it needs, so the directory becomes
real once something is written into it.
"""

from __future__ import annotations

import asyncio
from functools import lru_cache
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Dict, Iterable, List, Optional

from openviking.core.context import ContextLevel
from openviking.pyagfs.async_client import AsyncAGFSClient
from openviking.server.error_mapping import is_not_found_error
from openviking.storage.abstract_overview import render_abstract_overview

if TYPE_CHECKING:
    from openviking.core.directories import DirectoryDefinition

DIR_MODE = 0x80000000 | 0o755
FILE_MODE = 0o644
_SUMMARY_LEVELS = {".abstract.md": ContextLevel.ABSTRACT, ".overview.md": ContextLevel.OVERVIEW}
_GENERATED_BY = {"generated_by": {"component": "PresetOverlay", "trigger": "preset_directory"}}

Rel = tuple[str, ...]


@lru_cache(maxsize=None)
def _scope_preset_tree(scope: str) -> Dict[Rel, "DirectoryDefinition"]:
    """Preset directories below a scope root, keyed by their relative parts."""
    from openviking.core.directories import PRESET_DIRECTORIES

    tree: Dict[Rel, DirectoryDefinition] = {}

    def walk(definition: "DirectoryDefinition", prefix: Rel) -> None:
        for child in definition.children:
            rel = prefix + tuple(child.path.split("/"))
            tree[rel] = child
            walk(child, rel)

    if scope in PRESET_DIRECTORIES:
        walk(PRESET_DIRECTORIES[scope], ())
    return tree


def _root_parts(root: str) -> List[str]:
    """``/local/{account}/user/{user}`` -> ["user", "{user}"]; ``/local/{account}/agent`` -> ["agent"]."""
    return [part for part in root.split("/") if part][2:]


def preset_tree(root: str) -> Dict[Rel, "DirectoryDefinition"]:
    """Preset directories below the scope root ``root``."""
    return _scope_preset_tree(_root_parts(root)[0])


def _preset_children(root: str, rel: Rel) -> List[str]:
    return [key[-1] for key in preset_tree(root) if len(key) == len(rel) + 1 and key[:-1] == rel]


def _split_scope_path(path: str) -> Optional[tuple[str, Rel]]:
    """Split a path below a scope root that has preset directories.

    ``/local/{account}/user/{user}/a/b`` -> (``/local/{account}/user/{user}``, ("a", "b"));
    ``/local/{account}/agent/a`` -> (``/local/{account}/agent``, ("a",)).
    """
    parts = [part for part in path.split("/") if part]
    if len(parts) < 3 or parts[0] != "local" or not _scope_preset_tree(parts[2]):
        return None
    depth = 4 if parts[2] == "user" else 3
    if len(parts) < depth:
        return None
    return "/" + "/".join(parts[:depth]), tuple(parts[depth:])


def _is_container(path: str) -> bool:
    """Paths above the scope roots: ``/local``, ``/local/{account}``, ``/local/{account}/user``."""
    parts = [part for part in path.split("/") if part]
    if not parts or parts[0] != "local":
        return False
    return len(parts) <= 2 or (len(parts) == 3 and parts[2] == "user")


def _dir_uri(root: str, rel: Rel) -> str:
    return "viking://" + "/".join((*_root_parts(root), *rel))


def _summary_bytes(root: str, rel: Rel, filename: str) -> bytes:
    definition = preset_tree(root)[rel]
    level = _SUMMARY_LEVELS[filename]
    text = definition.abstract if level == ContextLevel.ABSTRACT else definition.overview
    return render_abstract_overview(level, _dir_uri(root, rel), text, _GENERATED_BY).encode()


def _dir_info(name: str, mod_time: str) -> Dict[str, Any]:
    return {"name": name, "size": 0, "mode": DIR_MODE, "modTime": mod_time, "isDir": True}


def _file_info(name: str, size: int, mod_time: str) -> Dict[str, Any]:
    return {"name": name, "size": size, "mode": FILE_MODE, "modTime": mod_time, "isDir": False}


def _sort_key(info: Dict[str, Any], sort_by: Optional[str]) -> tuple:
    name = str(info.get("name", ""))
    if sort_by == "mtime":
        return (str(info.get("modTime", "")), name.lower(), name)
    return (name.lower(), name)


def _sorted_entries(
    infos: Iterable[Dict[str, Any]], sort_by: Optional[str], sort_order: str
) -> List[Dict[str, Any]]:
    """Directories first, then by name (or mtime), matching RagFS listings."""
    infos = list(infos)
    reverse = sort_by is not None and sort_order == "desc"
    dirs = sorted(
        (i for i in infos if i.get("isDir")), key=lambda i: _sort_key(i, sort_by), reverse=reverse
    )
    files = sorted(
        (i for i in infos if not i.get("isDir")),
        key=lambda i: _sort_key(i, sort_by),
        reverse=reverse,
    )
    return dirs + files


def _page(items: List[Any], offset: int, limit: Optional[int]) -> List[Any]:
    items = items[offset:] if offset else items
    return items if limit is None else items[:limit]


def _window(offset: int, limit: Optional[int]) -> Optional[int]:
    """How many leading entries one page needs from storage."""
    return None if limit is None else offset + limit


def _merge_window(
    real: List[Dict[str, Any]],
    added: List[Dict[str, Any]],
    order: Callable[[List[Dict[str, Any]]], List[Dict[str, Any]]],
    offset: int,
    limit: Optional[int],
) -> List[Dict[str, Any]]:
    """Merge virtual entries into the stored prefix and return one page.

    ``real`` holds the first ``offset + limit`` stored entries, in the same
    order ``order`` produces. When storage had more, a virtual entry sorting
    after the last stored one may still have unread stored entries before it
    (or be stored itself), so the merged list is cut there. The cut list still
    holds at least ``offset + limit`` entries, and every page is a slice of
    one global order.
    """
    if not added:
        return _page(real, offset, limit)
    merged = order([*real, *added])
    window = _window(offset, limit)
    if window is not None and real and len(real) >= window:
        last = real[-1]
        cut = next(index for index, entry in enumerate(merged) if entry is last)
        merged = merged[: cut + 1]
    return _page(merged, offset, limit)


class PresetOverlayAGFSClient(AsyncAGFSClient):
    """``AsyncAGFSClient`` that serves missing preset directories from code."""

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

    async def is_initialized(self, root: str) -> bool:
        """Whether the scope root is initialized, so its preset directories are served."""
        return await self._anchor_mod_time(root) is not None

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

    async def _virtual_summary(self, path: str) -> Optional[bytes]:
        found = self._preset_summary(path)
        if found is None or await self._anchor_mod_time(found[0]) is None:
            return None
        return _summary_bytes(*found)

    # -- reads -------------------------------------------------------------

    async def stat(
        self, path: str, *, fs_ctx: Dict[str, str] | None = None, bypass_cache: bool = False
    ) -> Dict[str, Any]:
        try:
            return await super().stat(path, fs_ctx=fs_ctx, bypass_cache=bypass_cache)
        except Exception as exc:
            if not is_not_found_error(exc):
                raise
            virtual = await self._virtual_stat(path)
            if virtual is None:
                raise
            return virtual

    async def _virtual_stat(self, path: str) -> Optional[Dict[str, Any]]:
        name = path.rstrip("/").rsplit("/", 1)[-1]
        directory = self._preset_dir(path)
        if directory is not None:
            mod_time = await self._anchor_mod_time(directory[0])
            return None if mod_time is None else _dir_info(name, mod_time)
        summary = self._preset_summary(path)
        if summary is not None:
            mod_time = await self._anchor_mod_time(summary[0])
            if mod_time is not None:
                return _file_info(name, len(_summary_bytes(*summary)), mod_time)
        return None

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
        data = await self._virtual_summary(path)
        if data is None:
            raise exc
        return data[offset:] if size < 0 else data[offset : offset + size]

    # -- writes ------------------------------------------------------------

    async def _parent_is_virtual(self, path: str) -> bool:
        """Whether ``path``'s parent is a preset directory that reads as present but is not stored."""
        parent = path.rstrip("/").rpartition("/")[0]
        directory = self._preset_dir(parent)
        if directory is None or await self._real_stat(parent) is not None:
            return False
        return await self._anchor_mod_time(directory[0]) is not None

    async def _store_virtual_parents(self, path: str, fs_ctx: Dict[str, str] | None) -> None:
        await super().ensure_parent_dirs(path, fs_ctx=fs_ctx)

    async def _with_stored_parents(
        self, path: str, fs_ctx: Dict[str, str] | None, call: Callable[[], Awaitable[Any]]
    ) -> Any:
        """Run ``call``; if it fails because a virtual parent is not stored, store it and retry once.

        Backends such as the local one refuse to create an entry whose parent is
        missing, while ``stat`` reports a virtual preset parent as present.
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
        """List only what storage holds, without virtual preset entries."""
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
        split = _split_scope_path(path)
        if split is None or (split[1] and split[1] not in preset_tree(split[0])):
            return await super().ls(
                path,
                offset=offset,
                limit=limit,
                sort_by=sort_by,
                sort_order=sort_order,
                fs_ctx=fs_ctx,
            )
        user_root, rel = split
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

        window = _window(offset, limit)
        try:
            real = await super().ls(
                path, limit=window, sort_by=sort_by, sort_order=sort_order, fs_ctx=fs_ctx
            )
        except Exception as exc:
            if not rel or not is_not_found_error(exc):
                raise
            if await self._anchor_mod_time(user_root) is None:
                raise
            real = []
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
            real,
            added,
            lambda entries: _sorted_entries(entries, sort_by, sort_order),
            offset,
            limit,
        )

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
        split = _split_scope_path(path)
        in_scope = _is_container(path) or (
            split is not None and (not split[1] or split[1] in preset_tree(split[0]))
        )
        if not in_scope:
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
        try:
            real = await super().tree_directory(
                path,
                show_hidden,
                _window(offset, node_limit),
                level_limit,
                sort_by=sort_by,
                sort_order=sort_order,
                directories_only=directories_only,
                fs_ctx=fs_ctx,
            )
        except Exception as exc:
            if split is None or not split[1] or not is_not_found_error(exc):
                raise
            if await self._anchor_mod_time(split[0]) is None:
                raise
            real = []

        present = {entry["path"].rstrip("/") for entry in real}
        added: List[Dict[str, Any]] = []
        for user_root, mod_time in await self._tree_user_roots(split, real):
            for candidate_path, rel, filename in self._tree_candidates(
                user_root, base, present, level_limit, show_hidden, directories_only
            ):
                name = candidate_path.rsplit("/", 1)[-1]
                info = (
                    _dir_info(name, mod_time)
                    if filename is None
                    else self._summary_info(user_root, rel, filename, mod_time)
                )
                added.append(
                    {
                        "path": candidate_path,
                        "rel_path": candidate_path[len(base) + 1 :],
                        "info": info,
                        "extra": {},
                    }
                )
        return _merge_window(
            real,
            added,
            lambda entries: _dfs_order(base, entries, sort_by, sort_order),
            offset,
            node_limit,
        )

    async def _tree_user_roots(
        self, split: Optional[tuple[str, Rel]], real: List[Dict[str, Any]]
    ) -> List[tuple[str, str]]:
        """(scope root, modTime) pairs whose preset directories the tree may show."""
        if split is not None:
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
        try:
            return await super().glob_directory(
                path,
                pattern,
                show_hidden,
                page_size,
                level_limit,
                continuation_token,
                fs_ctx=fs_ctx,
            )
        except Exception as exc:
            directory = self._preset_dir(path)
            if (
                directory is None
                or not is_not_found_error(exc)
                or await self._anchor_mod_time(directory[0]) is None
            ):
                raise
            return {"entries": [], "next_token": None}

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
        base_depth = len([part for part in base.split("/") if part])
        found: List[tuple[str, Rel, Optional[str]]] = []

        def visible(candidate: str) -> bool:
            if not candidate.startswith(base + "/") or candidate in present:
                return False
            depth = len([part for part in candidate.split("/") if part]) - base_depth
            return level_limit is None or depth <= level_limit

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


def _dfs_order(
    base: str, entries: List[Dict[str, Any]], sort_by: Optional[str], sort_order: str
) -> List[Dict[str, Any]]:
    """Order tree entries depth-first with each directory's children sorted like RagFS."""
    children: Dict[str, List[Dict[str, Any]]] = {}
    for entry in entries:
        parent = entry["path"].rstrip("/").rsplit("/", 1)[0]
        children.setdefault(parent, []).append(entry)

    ordered: List[Dict[str, Any]] = []

    def walk(parent: str) -> None:
        by_info = {id(entry["info"]): entry for entry in children.get(parent, [])}
        infos = _sorted_entries(
            (entry["info"] for entry in children.get(parent, [])), sort_by, sort_order
        )
        for info in infos:
            entry = by_info[id(info)]
            ordered.append(entry)
            if info.get("isDir"):
                walk(entry["path"].rstrip("/"))

    walk(base)
    return ordered
