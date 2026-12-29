from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from openviking.models.embedder.base import EmbedResult
from openviking.retrieve.context_assembler.params import AssembleParams
from openviking.retrieve.context_assembler.pipeline import _resolve_search_type
from openviking.retrieve.context_assembler.quota_config import QuotaBucket
from openviking.retrieve.hierarchical_retriever import HierarchicalRetriever
from openviking.server.identity import RequestContext, Role
from openviking.server.routers.search import SearchRequest
from openviking.service.search import service as search_service
from openviking.service.search.service import SearchService
from openviking_cli.exceptions import FailedPreconditionError, InvalidArgumentError
from openviking_cli.session.user_id import UserIdentifier


def _ctx():
    return RequestContext(user=UserIdentifier("account", "user"), role=Role.USER)


def _fs_with_backend_mode(mode, *, indexed=True, ready=True):
    requested = []

    async def get_account_backend(account_id):
        requested.append(account_id)
        return SimpleNamespace(
            _mode=mode,
            fulltext_available=AsyncMock(return_value=indexed),
            keyword_content_ready=AsyncMock(return_value=ready),
        )

    vector_store = SimpleNamespace(get_account_backend=get_account_backend)
    return SimpleNamespace(_get_vector_store=lambda: vector_store), requested


@pytest.mark.asyncio
async def test_keywords_search_is_allowed_on_an_elasticsearch_backend():
    # Elasticsearch indexes the content field and scores keyword queries with BM25.
    fs, requested = _fs_with_backend_mode("elasticsearch")

    await SearchService(fs).ensure_keywords_search_supported(_ctx())

    assert requested == ["account"]


@pytest.mark.asyncio
async def test_keywords_search_is_rejected_when_elasticsearch_content_is_disabled():
    fs, _ = _fs_with_backend_mode("elasticsearch", indexed=False)

    with pytest.raises(InvalidArgumentError, match="index_content"):
        await SearchService(fs).ensure_keywords_search_supported(_ctx())


@pytest.mark.asyncio
async def test_keywords_search_asks_for_a_reindex_of_legacy_elasticsearch_records():
    fs, _ = _fs_with_backend_mode("elasticsearch", ready=False)

    with pytest.raises(FailedPreconditionError, match="reindexed"):
        await SearchService(fs).ensure_keywords_search_supported(_ctx())


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["local", "http", "cuvs"])
async def test_keywords_search_is_rejected_without_a_fulltext_backend(mode):
    fs, _ = _fs_with_backend_mode(mode)

    with pytest.raises(InvalidArgumentError, match="Keyword search is not supported"):
        await SearchService(fs).ensure_keywords_search_supported(_ctx())


@pytest.mark.asyncio
async def test_keywords_search_is_rejected_without_a_vector_store():
    fs = SimpleNamespace(_get_vector_store=lambda: None)

    with pytest.raises(InvalidArgumentError, match="Keyword search is not supported"):
        await SearchService(fs).ensure_keywords_search_supported(_ctx())


@pytest.mark.asyncio
@pytest.mark.parametrize("has_fulltext", [True, False])
async def test_keywords_search_on_opengauss_follows_the_fulltext_probe(has_fulltext):
    fs, _ = _fs_with_backend_mode("opengauss")
    check = AsyncMock(return_value=has_fulltext)
    fs._collection_has_fulltext = check
    service = SearchService(fs)

    if has_fulltext:
        await service.ensure_keywords_search_supported(_ctx())
    else:
        with pytest.raises(InvalidArgumentError, match="Keyword search is not supported"):
            await service.ensure_keywords_search_supported(_ctx())

    check.assert_awaited_once_with(
        fs._get_vector_store(),
        _ctx(),
        supported_modes=("opengauss",),
        raise_on_error=True,
    )


@pytest.mark.asyncio
async def test_keywords_capability_check_propagates_metadata_failures():
    fs, _ = _fs_with_backend_mode("opengauss")
    fs._collection_has_fulltext = AsyncMock(side_effect=RuntimeError("metadata unavailable"))

    with pytest.raises(RuntimeError, match="metadata unavailable"):
        await SearchService(fs).ensure_keywords_search_supported(_ctx())


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["search", "find"])
@pytest.mark.parametrize(
    "options", [{"image_url": "https://example.com/a.png"}, {"search_as_item": True}]
)
async def test_hybrid_search_rejects_images_and_items(method, options):
    fs, _ = _fs_with_backend_mode("elasticsearch")

    with pytest.raises(InvalidArgumentError, match="hybrid"):
        await getattr(SearchService(fs), method)(
            query="OAuth token", ctx=_ctx(), search_type="hybrid", **options
        )


@pytest.mark.asyncio
async def test_hybrid_search_requires_a_fulltext_backend():
    fs, _ = _fs_with_backend_mode("local")

    with pytest.raises(InvalidArgumentError, match="Keyword search is not supported"):
        await SearchService(fs).search(query="OAuth token", ctx=_ctx(), search_type="hybrid")


def _searchable_fs(embedder):
    fs, _ = _fs_with_backend_mode("elasticsearch")
    fs.rerank_config = None
    fs.retrieval_config = None
    fs._require_request_context = lambda ctx: ctx
    fs.authorize_read = lambda ctx, _uris: ctx
    fs._ensure_retrieval_scope = AsyncMock()
    fs._get_embedder = lambda _ctx: embedder
    return fs


@pytest.mark.asyncio
async def test_hybrid_search_embeds_the_query(monkeypatch):
    retrieve = AsyncMock(return_value=SimpleNamespace(matched_contexts=[]))
    monkeypatch.setattr(HierarchicalRetriever, "retrieve", retrieve)
    embedded = EmbedResult(dense_vector=[0.1, 0.2])
    monkeypatch.setattr(search_service, "embed_compat", AsyncMock(return_value=embedded))

    await SearchService(_searchable_fs(object())).search(
        query="OAuth token", ctx=_ctx(), search_type="hybrid"
    )

    assert retrieve.await_args.kwargs["search_type"] == "hybrid"
    assert retrieve.await_args.kwargs["query_vector"] == [0.1, 0.2]


@pytest.mark.asyncio
async def test_hybrid_search_requires_an_embedder():
    with pytest.raises(FailedPreconditionError, match="embedder"):
        await SearchService(_searchable_fs(None)).search(
            query="OAuth token", ctx=_ctx(), search_type="hybrid"
        )


@pytest.mark.parametrize(
    "payload",
    [
        {"query": " "},
        {"query": "OAuth", "image_url": "https://example.com/a.png"},
        {"query": "OAuth", "args": {"bm25_b": 0.5}},
    ],
)
def test_hybrid_request_model_rejects_unsupported_input(payload):
    assert SearchRequest(query="OAuth", search_type="auto", mode="context").search_type == "auto"
    assert SearchRequest(query="OAuth", search_type="hybrid").search_type == "hybrid"
    with pytest.raises(ValueError):
        SearchRequest(search_type="hybrid", **payload)


async def _searched_type(monkeypatch, fs, **options):
    """The search type the retriever receives for a request."""
    retrieve = AsyncMock(return_value=SimpleNamespace(matched_contexts=[]))
    monkeypatch.setattr(HierarchicalRetriever, "retrieve", retrieve)
    embedded = EmbedResult(dense_vector=[0.1, 0.2])
    monkeypatch.setattr(search_service, "embed_compat", AsyncMock(return_value=embedded))
    await SearchService(fs).search(query="OAuth token", ctx=_ctx(), **options)
    return retrieve.await_args.kwargs["search_type"]


@pytest.mark.asyncio
async def test_search_defaults_to_hybrid_where_it_can_run(monkeypatch):
    fs = _searchable_fs(object())

    assert await _searched_type(monkeypatch, fs) == "hybrid"
    assert await _searched_type(monkeypatch, fs, search_type="semantic") == "semantic"
    # "auto" accepts rank scores, so its threshold does not rule hybrid out.
    assert await _searched_type(monkeypatch, fs, search_type="auto", score_threshold=0.35) == (
        "hybrid"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "options",
    [
        {"score_threshold": 0.35},
        {"score_threshold": 0.0},
        {"image_url": "https://example.com/a.png"},
    ],
)
async def test_search_defaults_to_semantic_for_requests_hybrid_cannot_honor(monkeypatch, options):
    assert await _searched_type(monkeypatch, _searchable_fs(object()), **options) == "semantic"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mode,state",
    [
        ("local", {}),
        ("opengauss", {}),
        ("elasticsearch", {"indexed": False}),
        ("elasticsearch", {"ready": False}),
    ],
)
@pytest.mark.parametrize("requested", [None, "auto"])
async def test_search_defaults_to_semantic_without_searchable_text(mode, state, requested):
    fs, _ = _fs_with_backend_mode(mode, **state)
    fs._get_embedder = lambda _ctx: object()

    resolved = await SearchService(fs).resolve_search_type(requested, _ctx(), query="OAuth")
    assert resolved == "semantic"


@pytest.mark.asyncio
async def test_a_failing_hybrid_check_falls_back_to_semantic():
    store = SimpleNamespace(get_account_backend=AsyncMock(side_effect=RuntimeError("down")))
    fs = SimpleNamespace(_get_vector_store=lambda: store, _get_embedder=lambda _ctx: object())

    assert await SearchService(fs).resolve_search_type(None, _ctx(), query="OAuth") == "semantic"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "requested,min_score,expected",
    [(None, None, "hybrid"), (None, 0.2, "semantic"), ("keywords", 0.2, "keywords")],
)
async def test_context_assembly_keeps_similarity_floors_semantic(requested, min_score, expected):
    fs = _searchable_fs(object())
    service = SimpleNamespace(search=SearchService(fs))
    bucket = QuotaBucket(name="docs", uris=("viking://resources",), limit=3, min_score=min_score)
    params = AssembleParams(query="OAuth", search_type=requested)

    assert await _resolve_search_type(service, _ctx(), params, (bucket,)) == expected
    if requested is None:
        params.score_threshold = 0.35
        assert await _resolve_search_type(service, _ctx(), params, None) == "semantic"
        params.search_type = "auto"
        assert await _resolve_search_type(service, _ctx(), params, None) == "hybrid"
