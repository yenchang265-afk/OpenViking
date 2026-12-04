# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Glob and grep over virtual files, matching the RagFS backend's semantics.

RagFS runs glob and grep inside the storage backend, so files that are served
from code (see :mod:`._preset_overlay`) are invisible to it. These helpers
reproduce the backend rules for those files: ``globset`` patterns with a
literal separator over query-root-relative paths, ordering by path segment,
Rust ``str::lines`` splitting, and the grep match shape of the Python binding.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any, Callable, Dict, List, Optional, Tuple


def _segments(value: str) -> List[str]:
    return [segment for segment in value.split("/") if segment and segment != "."]


def rel_path_key(rel_path: str) -> List[str]:
    """Sort key matching RagFS ``compare_rel_paths``: compare segment by segment."""
    return _segments(rel_path)


def _translate_part(pattern: str, start: int, stop: str) -> tuple[str, int]:
    """Translate ``pattern[start:]`` up to an unescaped character in ``stop``."""
    out: List[str] = []
    index = start
    while index < len(pattern):
        char = pattern[index]
        if char in stop:
            return "".join(out), index
        if char == "\\" and index + 1 < len(pattern):
            out.append(re.escape(pattern[index + 1]))
            index += 2
        elif char == "*":
            end = index
            while end < len(pattern) and pattern[end] == "*":
                end += 1
            whole = (index == 0 or pattern[index - 1] == "/") and (
                end == len(pattern) or pattern[end] == "/"
            )
            if end - index >= 2 and whole:
                if end < len(pattern):  # "**/" matches zero or more directories
                    out.append("(?:.*/)?")
                    end += 1
                else:  # trailing "**" matches everything below
                    out.append(".*")
            else:
                out.append("[^/]*")
            index = end
        elif char == "?":
            out.append("[^/]")
            index += 1
        elif char == "[":
            # A "]" right after "[" or "[!" is a literal member, as in globset.
            first = index + 2 if pattern.startswith("[!", index) else index + 1
            close = pattern.find("]", first + 1)
            if close < 0:
                out.append(re.escape(char))
                index += 1
                continue
            body = pattern[index + 1 : close]
            if body.startswith("!"):
                body = "^" + body[1:]
            out.append("[" + body.replace("\\", "\\\\") + "]")
            index = close + 1
        elif char == "{":
            options: List[str] = []
            index += 1
            while True:
                part, index = _translate_part(pattern, index, ",}")
                options.append(part)
                if index >= len(pattern) or pattern[index] == "}":
                    index += 1
                    break
                index += 1
            out.append("(?:" + "|".join(options) + ")")
        else:
            out.append(re.escape(char))
            index += 1
    return "".join(out), index


def compile_glob(pattern: str) -> Callable[[str], bool]:
    """Matcher for a relative path, like RagFS ``PreparedGlob`` (literal separator)."""
    normalized = "/".join(_segments(pattern))
    if not normalized:
        return lambda _rel_path: False
    try:
        regex = re.compile(_translate_part(normalized, 0, "")[0], re.DOTALL)
    except re.error:
        # A pattern Python cannot express adds no virtual matches; the backend's still count.
        return lambda _rel_path: False
    return lambda rel_path: regex.fullmatch("/".join(_segments(rel_path))) is not None


def compile_grep(pattern: str, case_insensitive: bool) -> Optional[re.Pattern[str]]:
    """Python equivalent of the backend regex, or None when Python cannot compile it."""
    try:
        return re.compile(("(?i)" if case_insensitive else "") + pattern)
    except re.error:
        return None


def text_lines(data: bytes) -> List[str]:
    """Split like Rust ``String::from_utf8_lossy(..).lines()``."""
    text = data.decode("utf-8", errors="replace")
    parts = text.split("\n")
    last = parts.pop()
    lines = [part[:-1] if part.endswith("\r") else part for part in parts]
    return lines + [last] if last else lines


def _context(lines: List[str], start: int, end: int) -> List[Dict[str, Any]]:
    return [{"line": index + 1, "content": lines[index]} for index in range(start, end)]


def grep_file(
    rel_file: str,
    data: bytes,
    regex: re.Pattern[str],
    *,
    before_context: int,
    after_context: int,
    limit: Optional[int],
) -> List[Dict[str, Any]]:
    """Matches in one file, shaped like the binding's grep result entries."""
    lines = text_lines(data)
    matches: List[Dict[str, Any]] = []
    for index, line in enumerate(lines):
        if limit is not None and len(matches) >= limit:
            break
        if not regex.search(line):
            continue
        match: Dict[str, Any] = {"file": rel_file, "line": index + 1, "content": line}
        if before_context > 0:
            match["before_context"] = _context(lines, max(0, index - before_context), index)
        if after_context > 0:
            end = min(len(lines), index + after_context + 1)
            match["after_context"] = _context(lines, index + 1, end)
        matches.append(match)
    return matches


_GLOB_TOKEN_PREFIX = "overlay:"


def _query_tag(query: Tuple[Any, ...]) -> str:
    return hashlib.sha256(repr(query).encode("utf-8")).hexdigest()[:16]


def encode_glob_token(offset: int, query: Tuple[Any, ...]) -> str:
    """Continuation token for ``offset`` in the merged result of ``query``."""
    return f"{_GLOB_TOKEN_PREFIX}{offset}:{_query_tag(query)}"


def decode_glob_token(token: Optional[str], query: Tuple[Any, ...]) -> int:
    """Offset from a token this client issued for the same ``query``."""
    if token is None:
        return 0
    offset, _, tag = token.removeprefix(_GLOB_TOKEN_PREFIX).partition(":")
    if not token.startswith(_GLOB_TOKEN_PREFIX) or not offset.isdigit() or tag != _query_tag(query):
        raise ValueError("invalid continuation token")
    return int(offset)


def is_excluded_path(path: str, exclude: str) -> bool:
    """Like RagFS ``is_excluded_path``."""
    exclude = exclude.rstrip("/") or "/"
    return exclude == "/" or path == exclude or path.startswith(exclude + "/")


def grep_virtual_files(
    options: Dict[str, Any], result: Dict[str, Any], files: List[tuple[str, bytes]]
) -> Dict[str, Any]:
    """Append matches from virtual ``files`` to the backend grep ``result``.

    ``options`` are the grep call's keyword arguments; ``files`` holds
    (query-relative path, bytes) pairs in result order.
    """
    regex = compile_grep(str(options.get("pattern", "")), bool(options.get("case_insensitive")))
    matches = list(result.get("matches", []))
    limit = options.get("node_limit")
    if regex is not None:
        for rel, data in files:
            left = None if limit is None else max(limit, 0) - len(matches)
            if left is not None and left <= 0:
                break
            matches += grep_file(
                rel,
                data,
                regex,
                before_context=max(int(options.get("before_context") or 0), 0),
                after_context=max(int(options.get("after_context") or 0), 0),
                limit=left,
            )
    return {**result, "matches": matches, "count": len(matches)}
