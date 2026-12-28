# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Elasticsearch adapter against a live cluster.

Set ``OPENVIKING_ELASTICSEARCH_URL`` (e.g. ``http://127.0.0.1:9200``) to run.
"""

from __future__ import annotations

import os
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from openviking.retrieve.hierarchical_retriever import HierarchicalRetriever
from openviking.server.identity import RequestContext, Role
from openviking.service.search.service import SearchService
from openviking.storage.collection_schemas import CollectionSchemas
from openviking.storage.expr import Contains, Eq, In, Or, PathScope, Range
from openviking.storage.vectordb_adapters.elasticsearch.collection import ElasticsearchCollection
from openviking.storage.vectordb_adapters.elasticsearch_adapter import (
    ElasticsearchCollectionAdapter,
)
from openviking.storage.viking_vector_index_backend import _SingleAccountBackend
from openviking_cli.retrieve.types import TypedQuery
from openviking_cli.session.user_id import UserIdentifier
from openviking_cli.utils.config.vectordb_config import ElasticsearchConfig, VectorDBBackendConfig

pytestmark = pytest.mark.integration

_RECORDS = [
    {
        "id": "a",
        "uri": "viking://resources/docs",
        "level": 0,
        "vector": [1, 0, 0, 0],
        "abstract": "root docs",
        "account_id": "acc",
        "search_tags": ["team=x"],
        "updated_at": "2026-01-01T00:00:00",
    },
    {
        "id": "b",
        "uri": "viking://resources/docs/a.md",
        "level": 2,
        "vector": [0.9, 0.1, 0, 0],
        "abstract": "apple banana",
        "account_id": "acc",
        "search_tags": ["team=y"],
        "updated_at": "2026-02-01T00:00:00",
    },
    {
        "id": "c",
        "uri": "viking://resources/docs/sub/b.md",
        "level": 2,
        "vector": [0, 1, 0, 0],
        "abstract": "cherry",
        "account_id": "acc",
        "updated_at": "2026-03-01T00:00:00",
    },
    {
        "id": "d",
        "uri": "viking://resources/other.md",
        "level": 2,
        "vector": [0, 0, 1, 0],
        "abstract": "durian apple",
        "account_id": "acc2",
    },
]


def _config(prefix: str) -> ElasticsearchConfig:
    url = os.getenv("OPENVIKING_ELASTICSEARCH_URL")
    if not url:
        pytest.skip("OPENVIKING_ELASTICSEARCH_URL is not configured")
    return ElasticsearchConfig(hosts=[url], index_prefix=prefix, number_of_replicas=0)


@pytest.fixture
def make_adapter():
    """Create empty collections, each in its own index, and drop them afterwards."""
    pytest.importorskip("elasticsearch")
    created = []

    def make(**options):
        config = ElasticsearchConfig(
            **_config(f"ovtest_{uuid.uuid4().hex[:8]}_").model_dump(exclude_unset=True), **options
        )
        instance = ElasticsearchCollectionAdapter("context", config)
        instance.create_collection(
            "context",
            CollectionSchemas.context_collection("context", 4),
            distance="cosine",
            sparse_weight=0.0,
            index_name="default",
        )
        created.append(instance)
        return instance

    yield make
    for instance in created:
        instance.drop_collection()
        instance.close()


def _write_texts(adapter, **texts):
    adapter.upsert(
        [
            {"id": key, "uri": f"viking://resources/{key}.md", "content": text}
            for key, text in texts.items()
        ]
    )


@pytest.fixture
def adapter():
    pytest.importorskip("elasticsearch")
    config = _config(f"ovtest_{uuid.uuid4().hex[:8]}_")
    instance = ElasticsearchCollectionAdapter("context", config)
    instance.create_collection(
        "context",
        CollectionSchemas.context_collection("context", 4),
        distance="cosine",
        sparse_weight=0.0,
        index_name="default",
    )
    instance.upsert([dict(record) for record in _RECORDS])
    yield instance
    instance.drop_collection()
    instance.close()


def _ids(records):
    return sorted(record["id"] for record in records)


def test_fetch_count_and_reload(adapter):
    assert [r["uri"] for r in adapter.get(["a", "missing"])] == ["viking://resources/docs"]
    assert adapter.count() == 4
    assert adapter.count(Eq("account_id", "acc")) == 3

    reloaded = ElasticsearchCollectionAdapter("context", adapter._config)
    assert reloaded.collection_exists()
    assert reloaded.count() == 4
    reloaded.close()


@pytest.mark.parametrize(
    ("depth", "expected"), [(0, ["a"]), (1, ["a", "b"]), (-1, ["a", "b", "c"])]
)
def test_path_scope_depth(adapter, depth, expected):
    records = adapter.query(
        filter=PathScope("uri", "viking://resources/docs/", depth=depth), limit=50
    )
    assert _ids(records) == expected


def test_path_scope_from_root(adapter):
    records = adapter.query(filter=PathScope("uri", "viking://", depth=2), limit=50)
    assert _ids(records) == ["a", "d"]


def test_vector_search_scores_and_paging(adapter):
    records = adapter.query(query_vector=[1, 0, 0, 0], limit=3, filter=Eq("account_id", "acc"))
    assert [r["id"] for r in records] == ["a", "b", "c"]
    assert records[0]["_score"] == pytest.approx(1.0, abs=1e-3)
    assert records[2]["_score"] == pytest.approx(0.0, abs=1e-3)
    assert [r["id"] for r in adapter.query(query_vector=[1, 0, 0, 0], limit=2, offset=1)] == [
        "b",
        "c",
    ]


def test_filters(adapter):
    assert _ids(adapter.query(filter=In("search_tags", ["team=y"]), limit=10)) == ["b"]
    assert _ids(adapter.query(filter=Contains("abstract", "pple"), limit=10)) == ["b", "d"]
    assert _ids(adapter.query(filter=Range("level", gte=1), limit=10)) == ["b", "c", "d"]
    assert adapter.count(Or([])) == 0


def test_scalar_order_puts_missing_last(adapter):
    records = adapter.query(order_by="updated_at", order_desc=True, limit=10)
    assert [r["id"] for r in records] == ["c", "b", "a", "d"]
    assert records[-1]["_score"] == 0.0


def test_keyword_search(adapter):
    assert _ids(adapter.search_by_keywords(query="apple")) == ["b", "d"]
    assert _ids(adapter.search_by_keywords(query="apple", filter=Eq("account_id", "acc2"))) == ["d"]


@pytest.mark.asyncio
async def test_backend_writes_are_found_by_content_keywords(adapter):
    """The full write path must keep ``content``; tenant keyword search reads only it."""
    config = VectorDBBackendConfig(
        backend="elasticsearch",
        name="context",
        dimension=4,
        elasticsearch=adapter._config,
    )
    backends = {
        account: _SingleAccountBackend(
            config=config, bound_account_id=account, shared_adapter=adapter
        )
        for account in ("acc", "acc2")
    }

    async def search(account):
        records = await backends[account].search_by_keywords(
            query="ERR_PATH_LOCK_TIMEOUT", mode="bm25", fields=["content"], output_fields=["uri"]
        )
        return _ids(records)

    # The fixture's records have no content, like records from older versions.
    assert await backends["acc"].keyword_content_ready() is False

    for account in backends:
        await backends[account].upsert(
            {
                "id": f"{account}-log",
                "uri": f"viking://resources/{account}.log",
                "level": 2,
                "vector": [1, 0, 0, 0],
                "abstract": "log file",
                "content": "worker failed: ERR_PATH_LOCK_TIMEOUT after 30s",
                "account_id": account,
            }
        )
    assert await backends["acc"].keyword_content_ready() is True
    assert await search("acc") == ["acc-log"]
    assert await search("acc2") == ["acc2-log"]

    result = await backends["acc"].update({"id": "acc-log", "search_tags": ["team=z"]})
    assert result.ok
    assert await search("acc") == ["acc-log"]


def test_large_content_is_split_across_bulk_requests(adapter):
    # Over 100 MB in total, which a single bulk request may not carry.
    records = [
        {
            "id": f"big-{i}",
            "uri": f"viking://resources/big/{i}.txt",
            "vector": [1, 0, 0, 0],
            "account_id": "big",
            "content": f"needle{i} " + "filler " * 150_000,
        }
        for i in range(100)
    ]

    adapter.upsert(records)

    assert adapter.count(Eq("account_id", "big")) == 100
    assert _ids(adapter.search_by_keywords(query="needle99", fields=["content"])) == ["big-99"]


def test_update_preserves_other_fields_and_rejects_missing(adapter):
    adapter.update_data([{"id": "b", "abstract": "apple updated"}])
    record = adapter.get(["b"])[0]
    assert record["abstract"] == "apple updated"
    assert record["uri"] == "viking://resources/docs/a.md"
    assert record["level"] == 2
    with pytest.raises(ValueError, match="nope"):
        adapter.update_data([{"id": "nope", "abstract": "x"}])


def test_grouped_count_and_deletes(adapter):
    collection = adapter.get_collection()
    assert collection.aggregate_data("default", field="account_id").agg == {"acc": 3, "acc2": 1}
    assert adapter.delete(filter=Eq("account_id", "acc2")) == 1
    adapter.delete(ids=["a"])
    assert adapter.count() == 2
    adapter.clear()
    assert adapter.count() == 0


def test_zero_vector_record_is_stored_but_not_recalled(adapter):
    adapter.upsert({"id": "z", "uri": "viking://resources/empty.md", "vector": [0, 0, 0, 0]})
    assert [r["id"] for r in adapter.get(["z"])] == ["z"]
    recalled = adapter.query(query_vector=[1, 0, 0, 0], limit=10)
    assert "z" not in {r["id"] for r in recalled}


def test_distance_mismatch_on_existing_index(adapter):
    other = ElasticsearchCollectionAdapter("context", adapter._config, distance_metric="l2")
    with pytest.raises(ValueError, match="distance"):
        other.collection_exists()
    other.close()


@pytest.fixture
def sparse_adapter():
    pytest.importorskip("elasticsearch")
    config = _config(f"ovtest_{uuid.uuid4().hex[:8]}_")
    instance = ElasticsearchCollectionAdapter("context", config)
    instance.create_collection(
        "context",
        CollectionSchemas.context_collection("context", 4),
        distance="cosine",
        sparse_weight=0.5,
        index_name="default",
    )
    instance.upsert(
        [
            {"id": "a", "vector": [1, 0, 0, 0], "sparse_vector": {"apple": 1.0}},
            {"id": "b", "vector": [0.9, 0.1, 0, 0], "sparse_vector": {"u.s.": 2.0}},
            {"id": "c", "vector": [0, 1, 0, 0], "sparse_vector": {"u.s.": 0.5, "cherry": 3.0}},
            {"id": "d", "vector": [0, 0, 1, 0]},
        ]
    )
    yield instance
    instance.drop_collection()
    instance.close()


def test_hybrid_search_fuses_dense_and_sparse_scores(sparse_adapter):
    records = sparse_adapter.query(
        query_vector=[1, 0, 0, 0], sparse_query_vector={"u.s.": 1.0}, limit=4
    )
    assert [r["id"] for r in records] == ["b", "a", "c", "d"]
    b_cosine = 0.9 / (0.82**0.5)
    assert records[0]["_score"] == pytest.approx(0.5 * b_cosine + 0.5 * 2.0, abs=1e-3)
    assert records[2]["_score"] == pytest.approx(0.25, abs=1e-3)


def test_sparse_only_search_and_round_trip(sparse_adapter):
    records = sparse_adapter.query(sparse_query_vector={"cherry": 1.0}, limit=10)
    assert [r["id"] for r in records] == ["c"]
    assert records[0]["_score"] == pytest.approx(1.5)
    assert sparse_adapter.get(["b"])[0]["sparse_vector"] == {"u.s.": 2.0}


def test_default_bbq_hnsw_index_rescores_to_exact_similarity():
    pytest.importorskip("elasticsearch")
    config = _config(f"ovtest_{uuid.uuid4().hex[:8]}_")
    instance = ElasticsearchCollectionAdapter("context", config)
    instance.create_collection(
        "context",
        CollectionSchemas.context_collection("context", 64),
        distance="cosine",
        sparse_weight=0.0,
        index_name="default",
    )
    try:
        basis = [[1.0 if i == j else 0.0 for i in range(64)] for j in range(4)]
        instance.upsert([{"id": str(j), "vector": vector} for j, vector in enumerate(basis)])
        records = instance.query(query_vector=basis[2], limit=2)
        assert records[0]["id"] == "2"
        assert records[0]["_score"] == pytest.approx(1.0, abs=1e-3)
        stored = instance.get_collection().get_index_meta_data("default")
        assert stored["VectorIndex"]["IndexType"] == "bbq_hnsw"
    finally:
        instance.drop_collection()
        instance.close()


def test_cjk_analyzer_drops_single_character_matches(make_adapter):
    # "scattered" shares only isolated characters with the query.
    texts = {"exact": "本系統支援向量檢索", "scattered": "檢查方向與數量，搜索紀錄"}

    def search(adapter):
        return _ids(adapter.search_by_keywords(query="向量檢索", fields=["content"]))

    standard, cjk = make_adapter(), make_adapter(content_analyzer="cjk")
    _write_texts(standard, **texts)
    _write_texts(cjk, **texts)

    assert search(standard) == ["exact", "scattered"]
    assert search(cjk) == ["exact"]


def test_cjk_analyzer_keeps_identifiers_whole(make_adapter):
    adapter = make_adapter(content_analyzer="cjk")
    _write_texts(adapter, hit="錯誤碼 ERR_PATH_LOCK_TIMEOUT 逾時", other="ERR PATH LOCK")

    records = adapter.search_by_keywords(query="err_path_lock_timeout", fields=["content"])

    assert _ids(records) == ["hit"]


def test_bm25_length_normalization_is_applied(make_adapter):
    texts = {"short": "needle", "long": "needle " + "filler " * 50}

    def scores(adapter):
        _write_texts(adapter, **texts)
        records = adapter.search_by_keywords(query="needle", fields=["content"])
        return {record["id"]: record["_score"] for record in records}

    default, flat = scores(make_adapter()), scores(make_adapter(bm25_b=0))

    assert default["short"] > default["long"]
    assert flat["short"] == pytest.approx(flat["long"])


def test_text_settings_are_checked_against_the_live_index(make_adapter):
    adapter = make_adapter(content_analyzer="cjk", bm25_k1=1.6)
    index = adapter.es_index
    assert ElasticsearchCollection.read_content_analyzer(adapter._client, index) == "cjk"
    assert ElasticsearchCollection.read_bm25_parameters(adapter._client, index) == (1.6, 0.75)

    changed = adapter._config.model_copy(update={"content_analyzer": "standard"})
    other = ElasticsearchCollectionAdapter("context", changed)
    with pytest.raises(ValueError, match="content_analyzer"):
        other.collection_exists()
    other.close()


@pytest.mark.asyncio
async def test_hybrid_search_combines_live_vector_and_keyword_hits(make_adapter):
    adapter = make_adapter()
    backend = _SingleAccountBackend(
        config=VectorDBBackendConfig(
            backend="elasticsearch", name="context", dimension=4, elasticsearch=adapter._config
        ),
        bound_account_id="acc",
        shared_adapter=adapter,
    )

    class Store:
        """Tenant scoping is covered elsewhere; this keeps only the two searches."""

        async def get_account_backend(self, _account_id):
            return backend

        async def search_in_tenant(self, _ctx, *, query_vector, limit, **_scope):
            return await backend.query(query_vector=query_vector, limit=limit)

        async def search_by_keywords_in_tenant(self, _ctx, *, query, limit, **_scope):
            return await backend.search_by_keywords(query=query, fields=["content"], limit=limit)

    documents = {
        "meaning": ([1, 0, 0, 0], "sessions stall while waiting"),
        "both": ([0.9, 0.3, 0, 0], "sessions stall on ERR_PATH_LOCK_TIMEOUT after a while"),
        "term": ([0, 0, 0, 1], "ERR_PATH_LOCK_TIMEOUT"),
        "neither": ([-1, 0, 0, 0], "unrelated"),
    }
    for key, (vector, content) in documents.items():
        await backend.upsert(
            {
                "id": key,
                "uri": f"viking://resources/{key}.md",
                "context_type": "resource",
                "level": 2,
                "vector": vector,
                "abstract": key,
                "content": content,
                "account_id": "acc",
            }
        )

    async def search(search_type):
        result = await HierarchicalRetriever(storage=Store()).retrieve(
            TypedQuery("ERR_PATH_LOCK_TIMEOUT", None, ""),
            ctx=RequestContext(user=UserIdentifier("acc", "user"), role=Role.USER),
            search_type=search_type,
            query_vector=[1, 0, 0, 0],
        )
        return [item.abstract for item in result.matched_contexts]

    assert await search("semantic") == ["meaning", "both"]
    assert await search("keywords") == ["term", "both"]
    hybrid = await search("hybrid")
    assert hybrid[0] == "both"
    assert sorted(hybrid) == ["both", "meaning", "term"]


@pytest.mark.asyncio
async def test_default_search_type_follows_the_state_of_a_live_index(make_adapter):
    adapter = make_adapter()
    backend = _SingleAccountBackend(
        config=VectorDBBackendConfig(
            backend="elasticsearch", name="context", dimension=4, elasticsearch=adapter._config
        ),
        bound_account_id="acc",
        shared_adapter=adapter,
    )
    store = SimpleNamespace(get_account_backend=AsyncMock(return_value=backend))
    fs = SimpleNamespace(_get_vector_store=lambda: store, _get_embedder=lambda _ctx: object())
    ctx = RequestContext(user=UserIdentifier("acc", "user"), role=Role.USER)

    async def default_type():
        return await SearchService(fs).resolve_search_type(None, ctx, query="OAuth token")

    record = {
        "uri": "viking://resources/a.md",
        "context_type": "resource",
        "level": 2,
        "vector": [1, 0, 0, 0],
        "account_id": "acc",
    }
    # Written before content indexing existed: hybrid would only half work.
    await backend.upsert({**record, "id": "old"})
    assert await default_type() == "semantic"
    await backend.upsert({**record, "id": "new", "content": "OAuth token"})
    assert await default_type() == "hybrid"
