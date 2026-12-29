# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Reciprocal rank fusion of semantic and keyword results."""

from typing import Dict, Hashable, Iterable, Sequence, TypeVar

Key = TypeVar("Key", bound=Hashable)

# Rank smoothing from the original RRF paper; also the default of most engines.
_RANK_CONSTANT = 60

# Results each search contributes at least, so that a document ranked modestly by
# both can still beat one that only a single search found.
HYBRID_RECALL_LIMIT = 50


def fuse_rankings(rankings: Sequence[Iterable[Key]]) -> Dict[Key, float]:
    """Score keys by their ranks in *rankings*, best first.

    Cosine and BM25 scores are not comparable, so only ranks count. Scores are
    scaled to (0, 1]: 1.0 means first in every ranking, and a key found by one of
    two rankings scores at most 0.5. Equal scores keep first-seen order.
    """
    scale = (_RANK_CONSTANT + 1) / max(len(rankings), 1)
    scores: Dict[Key, float] = {}
    for ranking in rankings:
        for rank, key in enumerate(dict.fromkeys(ranking), start=1):
            scores[key] = scores.get(key, 0.0) + scale / (_RANK_CONSTANT + rank)
    return dict(sorted(scores.items(), key=lambda item: item[1], reverse=True))
