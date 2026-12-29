# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Shared retrieval types without runtime dependencies."""

from typing import Literal

SearchType = Literal["semantic", "keywords", "hybrid"]
# "auto" is hybrid where it can run and semantic elsewhere, for callers that do not
# know the server's backend and accept rank scores along with a score threshold.
RequestedSearchType = Literal["semantic", "keywords", "hybrid", "auto"]

# Search types that run a vector search and need a query embedding.
VECTOR_SEARCH_TYPES = frozenset({"semantic", "hybrid"})
# Search types that run a BM25 search and need a full-text index and a text query.
KEYWORD_SEARCH_TYPES = frozenset({"keywords", "hybrid"})
