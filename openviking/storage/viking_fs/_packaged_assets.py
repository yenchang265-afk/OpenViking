# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Builtin system assets as they appear below every account root.

The image ships the builtin memory templates and example skills
(``SYSTEM_ASSET_ROOT_MAPPINGS``). Only ROOT may change them and the asset
synchronizer converges them back to the packaged bytes, so every account would
store the same copies. :mod:`._preset_overlay` serves them from the package
instead. Paths here are relative to ``/local/{account}``.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Dict, FrozenSet, List, Optional, Tuple

from openviking.storage.viking_fs._overlay_entries import visibility

Rel = Tuple[str, ...]


def _uri_rel(uri: str) -> Rel:
    return tuple(part for part in uri.removeprefix("viking://").split("/") if part)


@lru_cache(maxsize=1)
def packaged_files() -> Dict[Rel, Path]:
    """Packaged asset files keyed by their path relative to the account root."""
    from openviking.core.namespace_constants import SYSTEM_ASSET_ROOT_MAPPINGS
    from openviking.system_assets import SYSTEM_ASSETS_DIR

    files: Dict[Rel, Path] = {}
    for relative_root, target_uri in SYSTEM_ASSET_ROOT_MAPPINGS:
        source_root = Path(SYSTEM_ASSETS_DIR) / relative_root
        for source in sorted(path for path in source_root.rglob("*") if path.is_file()):
            files[_uri_rel(target_uri) + source.relative_to(source_root).parts] = source
    return files


@lru_cache(maxsize=1)
def fixed_dirs() -> FrozenSet[Rel]:
    """The fixed system directories, which the asset synchronizer keeps stored."""
    from openviking.core.namespace_constants import SYSTEM_FIXED_DIRECTORIES

    return frozenset(_uri_rel(uri) for uri in SYSTEM_FIXED_DIRECTORIES)


@lru_cache(maxsize=1)
def packaged_dirs() -> FrozenSet[Rel]:
    """The fixed system directories and every directory holding a packaged file."""
    dirs = set(fixed_dirs())
    for rel in packaged_files():
        dirs.update(rel[:end] for end in range(1, len(rel)))
    return frozenset(dirs)


@lru_cache(maxsize=None)
def packaged_bytes(rel: Rel) -> bytes:
    return packaged_files()[rel].read_bytes()


def packaged_children(rel: Rel) -> Tuple[List[str], List[str]]:
    """(directory names, file names) the package places directly below ``rel``."""
    depth = len(rel) + 1
    dirs = sorted({d[-1] for d in packaged_dirs() if len(d) == depth and d[:-1] == rel})
    files = sorted(f[-1] for f in packaged_files() if len(f) == depth and f[:-1] == rel)
    return dirs, files


def split_account_path(path: str) -> Optional[Tuple[str, Rel]]:
    """``/local/{account}/a/b`` -> (``/local/{account}``, ("a", "b")).

    Internal namespaces such as ``/local/_system`` are not accounts.
    """
    parts = [part for part in path.split("/") if part]
    if len(parts) < 2 or parts[0] != "local" or parts[1].startswith("_"):
        return None
    return f"/local/{parts[1]}", tuple(parts[2:])


def is_packaged_dir(rel: Rel) -> bool:
    """Whether ``rel`` (relative to an account root) is served as a directory.

    The account root itself counts: the package places ``system`` below it.
    """
    return rel == () or rel in packaged_dirs()


def packaged_candidates(
    account_root: str,
    base: str,
    present: set[str],
    level_limit: Optional[int],
    show_hidden: bool,
    directories_only: bool,
) -> List[tuple[str, Rel, bool]]:
    """Missing builtin asset dirs and files under ``base`` within the level limit."""
    visible = visibility(base, present, level_limit)
    rels = [(rel, True) for rel in packaged_dirs()]
    if not directories_only:
        rels += [(rel, False) for rel in packaged_files()]
    found: List[tuple[str, Rel, bool]] = []
    for rel, is_dir in rels:
        path = "/".join((account_root, *rel))
        if visible(path) and (show_hidden or not rel[-1].startswith(".")):
            found.append((path, rel, is_dir))
    return found
