# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Remove stored preset summaries that only repeat the built-in text.

Users and accounts initialized before :mod:`._preset_overlay` served their
preset directories store every preset
directory with its default ``.abstract.md`` / ``.overview.md``. The overlay
serves the same text without storing it, so those files only cost objects.
A summary is removed only while it still matches the built-in text, and a
preset directory only once nothing else is stored in it; edited summaries and
any other content stay.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Dict, List, Optional

from openviking.server.error_mapping import is_not_found_error
from openviking.storage.abstract_overview import AbstractOverviewFormatError, body_for_preview
from openviking.storage.viking_fs._preset_overlay import (
    _SUMMARY_LEVELS,
    PresetOverlayAGFSClient,
    preset_tree,
)

if TYPE_CHECKING:
    from openviking.core.directories import DirectoryDefinition


@dataclass(frozen=True)
class PresetPruneReport:
    """AGFS paths removed (or, in a dry run, that would be removed) and kept."""

    removed_files: tuple[str, ...] = ()
    removed_dirs: tuple[str, ...] = ()
    kept_files: tuple[str, ...] = ()


async def prune_default_preset_summaries(
    agfs: PresetOverlayAGFSClient,
    root: str,
    *,
    fs_ctx: Optional[Dict[str, str]] = None,
    dry_run: bool = False,
) -> PresetPruneReport:
    """Prune default preset summaries below the scope root ``root``, deepest first.

    ``root`` is a user root (``/local/{account}/user/{user}``) or an account
    scope root (``/local/{account}/agent``, ``/local/{account}/resources``). The
    root and its own summaries are never touched: they mark the scope as
    initialized, and without them nothing is pruned. Run it under a lease on the
    root's tree (``fs_ctx`` carries the ``lease_ref``) so nothing writes into a
    directory while it is pruned.
    """
    if not await agfs.is_initialized(root):
        # Nothing is served from code for an uninitialized root: stored copies are the only copies.
        return PresetPruneReport()
    removed_files: List[str] = []
    removed_dirs: List[str] = []
    kept_files: List[str] = []
    tree = preset_tree(root)
    for rel in sorted(tree, key=len, reverse=True):
        path = "/".join((root, *rel))
        names = await _stored_names(agfs, path, fs_ctx)
        if names is None:
            continue
        # A dry run leaves pruned children listed; they no longer count.
        names -= {d.rsplit("/", 1)[-1] for d in removed_dirs if d.rpartition("/")[0] == path}
        summaries = sorted(names & set(_SUMMARY_LEVELS))
        defaults = [
            name for name in summaries if await _is_default(agfs, path, tree[rel], name, fs_ctx)
        ]
        kept_files.extend(f"{path}/{name}" for name in summaries if name not in defaults)
        files = [f"{path}/{name}" for name in defaults]
        empty = names == set(defaults)
        if not dry_run:
            for file_path in files:
                await agfs.rm(file_path, fs_ctx=fs_ctx)
            if empty:
                await _remove_empty_dir(agfs, path, fs_ctx)
        removed_files.extend(files)
        if empty:
            removed_dirs.append(path)
    return PresetPruneReport(tuple(removed_files), tuple(removed_dirs), tuple(kept_files))


async def _stored_names(
    agfs: PresetOverlayAGFSClient, path: str, fs_ctx: Optional[Dict[str, str]]
) -> Optional[set[str]]:
    """Names stored in ``path``, or None when the directory is not stored."""
    try:
        entries = await agfs.ls_stored(path, fs_ctx=fs_ctx)
    except Exception as exc:
        if is_not_found_error(exc):
            return None
        raise
    return {str(entry.get("name", "")) for entry in entries}


async def _is_default(
    agfs: PresetOverlayAGFSClient,
    path: str,
    definition: "DirectoryDefinition",
    name: str,
    fs_ctx: Optional[Dict[str, str]],
) -> bool:
    """Whether the stored summary's body is the built-in text of its preset directory."""
    default = definition.abstract if name == ".abstract.md" else definition.overview
    raw = await agfs.read(f"{path}/{name}", fs_ctx=fs_ctx)
    text = raw.decode("utf-8") if isinstance(raw, (bytes, bytearray)) else str(raw)
    try:
        return body_for_preview(text).strip() == default.strip()
    except AbstractOverviewFormatError:
        return False


async def _remove_empty_dir(
    agfs: PresetOverlayAGFSClient, path: str, fs_ctx: Optional[Dict[str, str]]
) -> None:
    """Remove the emptied directory; object stores without markers already dropped it."""
    try:
        await agfs.rm(path, fs_ctx=fs_ctx)
    except Exception as exc:
        if not is_not_found_error(exc):
            raise
