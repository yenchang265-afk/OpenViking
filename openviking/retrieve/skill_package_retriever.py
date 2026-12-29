# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Package search used exclusively by the Skills API."""

import asyncio
import math
import time
from dataclasses import replace
from typing import Optional

from openviking.core.retrieval_types import SearchType
from openviking.retrieve.hierarchical_retriever import HierarchicalRetriever
from openviking.retrieve.rank_fusion import fuse_rankings
from openviking.retrieve.retrieval_stats import get_stats_collector
from openviking.retrieve.skill_results import SkillResultResolver, candidate_key, pagination_key
from openviking.server.identity import RequestContext
from openviking.storage.vikingdb_manager import VikingDBManagerProxy
from openviking.telemetry import get_current_telemetry
from openviking_cli.retrieve.types import MatchedContext, QueryResult, TypedQuery


class SkillPackageRetriever(HierarchicalRetriever):
    """Reuse hit conversion and thresholds; keep package pagination out of general search."""

    MIN_PAGE_SIZE = 10

    async def retrieve_skills(
        self,
        query: TypedQuery,
        ctx: RequestContext,
        *,
        skill_resolver: SkillResultResolver,
        limit: int = 10,
        score_threshold: Optional[float] = None,
        score_gte: bool = False,
        level: Optional[list[int]] = None,
        scope_dsl=None,
        search_type: SearchType = "semantic",
        query_vector: Optional[list[float]] = None,
        sparse_query_vector: Optional[dict[str, float]] = None,
    ) -> QueryResult:
        started = time.monotonic()
        telemetry = get_current_telemetry()
        proxy = VikingDBManagerProxy(self.vector_store, ctx)
        target_dirs = query.target_directories or []
        if limit <= 0 or not await proxy.collection_exists_bound():
            return QueryResult(query=query, matched_contexts=[], searched_directories=target_dirs)

        # Package search never reranks, so only an explicit threshold filters recall scores.
        threshold = self._resolve_threshold(score_threshold)

        def rank(kind: SearchType, count: int, minimum: float, inclusive: bool):
            return self._rank_packages(
                query,
                ctx,
                proxy=proxy,
                skill_resolver=skill_resolver,
                limit=count,
                threshold=minimum,
                score_gte=inclusive,
                level=level,
                scope_dsl=scope_dsl,
                search_type=kind,
                query_vector=query_vector,
                sparse_query_vector=sparse_query_vector,
            )

        if search_type == "hybrid":
            # The request threshold applies to fused scores, so each search uses the
            # default one. Finding more packages may mean paging through every skill
            # file, so recall stays closer to the limit than in general search.
            rankings = await asyncio.gather(
                *(rank(kind, limit * 2, 0.0, False) for kind in ("semantic", "keywords"))
            )
            best = {}
            for ranked in rankings:
                for match in ranked:
                    best.setdefault(match.uri, match)
            matches = [
                replace(best[uri], score=score)
                for uri, score in fuse_rankings(
                    [[match.uri for match in ranked] for ranked in rankings]
                ).items()
                if self._passes_threshold(score, threshold, score_gte)
            ][:limit]
        else:
            matches = await rank(search_type, limit, threshold, score_gte)

        telemetry.set("vector.returned", len(matches))
        get_stats_collector().record_query(
            account_id=ctx.account_id,
            context_type="skill",
            result_count=len(matches),
            scores=[item.score for item in matches],
            latency_ms=(time.monotonic() - started) * 1000,
            rerank_used=False,
        )
        return QueryResult(query=query, matched_contexts=matches, searched_directories=target_dirs)

    async def _rank_packages(
        self,
        query: TypedQuery,
        ctx: RequestContext,
        *,
        proxy: VikingDBManagerProxy,
        skill_resolver: SkillResultResolver,
        limit: int,
        threshold: float,
        score_gte: bool,
        level: Optional[list[int]],
        scope_dsl,
        search_type: SearchType,
        query_vector: Optional[list[float]],
        sparse_query_vector: Optional[dict[str, float]],
    ) -> list[MatchedContext]:
        """Page one search until it yields *limit* distinct packages, best first."""
        telemetry = get_current_telemetry()
        target_dirs = query.target_directories or []
        page_size = max(limit, self.MIN_PAGE_SIZE)
        offset = 0
        seen = set()
        candidates = {}
        matches = []
        while True:
            with telemetry.measure("search.vector_retrieval"):
                if search_type == "keywords":
                    page = await proxy.search_by_keywords_in_tenant(
                        query=query.query,
                        context_type="skill",
                        target_directories=target_dirs,
                        extra_filter=scope_dsl,
                        level=level,
                        limit=page_size,
                        offset=offset,
                    )
                else:
                    page = await proxy.search_in_tenant(
                        query_vector=query_vector,
                        sparse_query_vector=sparse_query_vector,
                        context_type="skill",
                        target_directories=target_dirs,
                        extra_filter=scope_dsl,
                        level=level,
                        limit=page_size,
                        offset=offset,
                    )
            telemetry.count("vector.searches", 1)
            telemetry.count("vector.scored", len(page))
            telemetry.count("vector.scanned", len(page))
            keys = {pagination_key(item) for item in page}
            if offset and keys and keys <= seen:
                raise RuntimeError(
                    "Skill search pagination did not advance; results are incomplete"
                )
            seen.update(keys)
            for item in page:
                if item.get("context_type") != "skill" or not item.get("uri"):
                    continue
                score = self._finite_score(item.get("_score", 0.0))
                if not self._passes_threshold(score, threshold, score_gte):
                    continue
                key = candidate_key(item)
                previous = candidates.get(key)
                if previous is None or score > previous["_final_score"]:
                    candidates[key] = {**item, "_score": score, "_final_score": score}
            converted = await self._convert_to_matched_contexts(list(candidates.values()), ctx=ctx)
            matches = await skill_resolver.resolve(converted)
            if len(matches) >= limit or len(page) < page_size:
                break
            # Every page uses the same query vectors and vector-score ordering.
            boundary = self._finite_score(page[-1].get("_score"), default=math.nan)
            if math.isfinite(boundary) and not self._passes_threshold(
                boundary, threshold, score_gte
            ):
                break
            offset += len(page)
        return matches[:limit]
