# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Entry shapes, ordering and paging shared by the overlay's virtual listings."""

from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, List, Optional

DIR_MODE = 0x80000000 | 0o755
FILE_MODE = 0o644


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


def visibility(base: str, present: set[str], level_limit: Optional[int]) -> Callable[[str], bool]:
    """Whether a candidate path below ``base`` is missing from storage and within the level limit."""
    base_depth = len([part for part in base.split("/") if part])

    def visible(candidate: str) -> bool:
        if not candidate.startswith(base + "/") or candidate in present:
            return False
        depth = len([part for part in candidate.split("/") if part]) - base_depth
        return level_limit is None or depth <= level_limit

    return visible
