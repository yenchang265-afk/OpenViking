# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Secret-free display forms for values frozen into approval records.

Records are plain JSON outside VikingFS encryption and outlive the upload, so
they must never hold credentials, signed-URL tokens or uploaded text. The
approval commit replays the staged artifact, so it never needs the original
source string.
"""

from __future__ import annotations

import hashlib
from pathlib import PurePath
from typing import Any, Dict, Mapping, Optional
from urllib.parse import urlsplit, urlunsplit

_URL_SCHEMES = frozenset({"http", "https", "ssh", "git", "s3", "ftp", "ftps"})
_INLINE_MAX_LENGTH = 1024


def display_source(value: Optional[str]) -> str:
    """Return a short, secret-free label for a source path, URL or inline text.

    - URLs keep scheme, host, port and path; userinfo, query and fragment go.
    - Inline content (multi-line or long text) becomes a content hash label.
    - Local and server paths keep only the file name.
    """
    if not value:
        return ""
    text = str(value)
    if "\n" in text or "\r" in text or len(text) > _INLINE_MAX_LENGTH:
        digest = hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:12]
        return f"inline content (sha256:{digest})"
    parsed = urlsplit(text)
    if parsed.scheme.lower() in _URL_SCHEMES and parsed.netloc:
        host = parsed.hostname or ""
        try:
            port = f":{parsed.port}" if parsed.port else ""
        except ValueError:
            port = ""
        return urlunsplit((parsed.scheme, f"{host}{port}", parsed.path, "", ""))
    if text.startswith("git@") and ":" in text:
        # scp-like Git address: the user is the fixed "git" account, no secret.
        return text.split("?", 1)[0]
    return PurePath(text).name or text


def scalar_meta(meta: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    """Keep only scalar parser metadata (counts, flags, formats)."""
    if not isinstance(meta, Mapping):
        return {}
    kept: Dict[str, Any] = {}
    for key, value in meta.items():
        if isinstance(value, bool) or isinstance(value, (int, float)):
            kept[str(key)] = value
        elif isinstance(value, str) and len(value) <= 128 and "\n" not in value:
            kept[str(key)] = display_source(value)
    return kept
