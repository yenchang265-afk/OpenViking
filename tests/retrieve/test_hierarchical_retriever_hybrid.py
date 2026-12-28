import pytest

from openviking.retrieve.hierarchical_retriever import HierarchicalRetriever, RetrieverMode
from openviking.retrieve.rank_fusion import HYBRID_RECALL_LIMIT, fuse_rankings
from openviking.retrieve.skill_package_retriever import SkillPackageRetriever
from openviking.server.identity import RequestContext, Role
from openviking_cli.retrieve.types import TypedQuery
from openviking_cli.session.user_id import UserIdentifier


class HybridStorage:
    """Serves fixed ``(uri, score)`` hits per search and records the calls."""

    def __init__(self, semantic, keywords, context_type="resource"):
        self.hits = {"semantic": semantic, "keywords": keywords}
        self.context_type = context_type
        self.calls = {"semantic": [], "keywords": []}

    async def get_account_backend(self, _account_id):
        return self

    async def collection_exists(self):
        return True

    def _page(self, kind, kwargs):
        self.calls[kind].append(kwargs)
        offset = kwargs.get("offset", 0)
        return [
            {
                "uri": uri,
                "context_type": self.context_type,
                "level": 2,
                "abstract": f"{kind} hit",
                "_score": score,
            }
            for uri, score in self.hits[kind][offset : offset + kwargs["limit"]]
        ]

    async def search_in_tenant(self, _ctx, **kwargs):
        return self._page("semantic", kwargs)

    async def search_by_keywords_in_tenant(self, _ctx, **kwargs):
        return self._page("keywords", kwargs)


def _ctx():
    return RequestContext(user=UserIdentifier("account", "user"), role=Role.USER)


async def _retrieve(storage, *, limit=5, rerank_client=None, **kwargs):
    retriever = HierarchicalRetriever(storage=storage)
    retriever._rerank_client = rerank_client
    return await retriever.retrieve(
        TypedQuery("OAuth token", None, ""),
        ctx=_ctx(),
        limit=limit,
        search_type="hybrid",
        query_vector=[0.1, 0.2],
        **kwargs,
    )


def test_fusion_scores_are_normalized_and_reward_agreement():
    scores = fuse_rankings([["a", "b"], ["c", "b"]])

    assert list(scores) == ["b", "a", "c"]
    assert scores["a"] == scores["c"] == pytest.approx(0.5)
    assert 0.5 < scores["b"] < 1.0
    assert fuse_rankings([["a"], ["a"]]) == {"a": pytest.approx(1.0)}
    assert fuse_rankings([[], []]) == {}


@pytest.mark.asyncio
async def test_hybrid_fuses_by_rank_not_by_raw_score():
    # BM25 scores dwarf cosine ones; "both" is second in each list yet wins.
    storage = HybridStorage(
        semantic=[("viking://resources/s.md", 0.9), ("viking://resources/both.md", 0.8)],
        keywords=[("viking://resources/k.md", 40.0), ("viking://resources/both.md", 2.0)],
    )

    result = await _retrieve(storage, mode=RetrieverMode.QUICK)

    assert [item.uri.rsplit("/", 1)[-1] for item in result.matched_contexts] == [
        "both.md",
        "s.md",
        "k.md",
    ]
    assert all(0 < item.score <= 1 for item in result.matched_contexts)


@pytest.mark.asyncio
async def test_hybrid_gives_both_searches_the_same_scope_and_a_deeper_recall():
    storage = HybridStorage(semantic=[], keywords=[])

    await _retrieve(storage, level=[2], scope_dsl={"op": "must", "field": "x", "conds": [1]})

    (semantic,), (keywords,) = storage.calls["semantic"], storage.calls["keywords"]
    assert semantic["query_vector"] == [0.1, 0.2]
    assert keywords["query"] == "OAuth token"
    for scope in ("context_type", "target_directories", "extra_filter", "level", "limit"):
        assert semantic[scope] == keywords[scope]
    assert semantic["limit"] == HYBRID_RECALL_LIMIT


@pytest.mark.asyncio
async def test_hybrid_applies_limit_threshold_and_drops_unrelated_hits():
    storage = HybridStorage(
        semantic=[(f"viking://resources/{i}.md", 0.9 - i / 100) for i in range(10)]
        + [("viking://resources/opposite.md", -0.2)],
        keywords=[("viking://resources/0.md", 5.0)],
    )

    assert len((await _retrieve(storage, limit=3)).matched_contexts) == 3
    everything = (await _retrieve(storage, limit=20)).matched_contexts
    assert len(everything) == 10
    strict = (await _retrieve(storage, score_threshold=0.6)).matched_contexts
    assert [item.uri for item in strict] == ["viking://resources/0.md"]


@pytest.mark.asyncio
async def test_hybrid_reranks_only_the_fused_head():
    class Reranker:
        documents = None

        def rerank_batch(self, _query, documents):
            self.documents = documents
            return [i / 10 + 0.1 for i in range(len(documents))]

    reranker = Reranker()
    storage = HybridStorage(
        semantic=[(f"viking://resources/{i}.md", 0.9 - i / 100) for i in range(30)], keywords=[]
    )

    result = await _retrieve(storage, limit=2, rerank_client=reranker)

    assert len(reranker.documents) == 2 * HierarchicalRetriever.RERANK_CANDIDATE_MULTIPLIER
    assert len(result.matched_contexts) == 2


@pytest.mark.asyncio
async def test_hybrid_ranks_skill_packages():
    class Resolver:
        async def resolve(self, contexts):
            return sorted(contexts, key=lambda item: item.score, reverse=True)

    storage = HybridStorage(
        semantic=[("viking://agent/skills/s", 0.9), ("viking://agent/skills/both", 0.8)],
        keywords=[("viking://agent/skills/k", 9.0), ("viking://agent/skills/both", 3.0)],
        context_type="skill",
    )

    async def search(limit, **kwargs):
        result = await SkillPackageRetriever(storage=storage).retrieve_skills(
            TypedQuery("OAuth token", None, ""),
            _ctx(),
            skill_resolver=Resolver(),
            limit=limit,
            search_type="hybrid",
            query_vector=[0.1, 0.2],
            **kwargs,
        )
        return [item.uri.rsplit("/", 1)[-1] for item in result.matched_contexts]

    assert await search(3) == ["both", "s", "k"]
    assert await search(1) == ["both"]
    assert await search(3, score_threshold=0.6) == ["both"]
