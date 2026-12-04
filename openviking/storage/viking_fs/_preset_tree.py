# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Where preset directories sit below the scope roots, and their built-in summaries."""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING, Dict, List, Optional

from openviking.core.context import ContextLevel
from openviking.storage.abstract_overview import render_abstract_overview

if TYPE_CHECKING:
    from openviking.core.directories import DirectoryDefinition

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
