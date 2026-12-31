---
description: Locate exact symbols, error codes, config keys, and file paths with OpenViking BM25 keyword search, Rust regex grep (index-accelerated or strict scan), and multi-root path globbing.
---

# Keyword, Regex, and Path Search

Semantic embeddings excel at conceptual recall, while **exact function names, error codes, config keys, log fragments, and file paths** are best served by lexical and pattern matching. OpenViking provides three exact-search tools that all enforce path prefixes, explicit tags (`--tags k=v`), and ACL / Peer isolation:

| Tool | Matching Strategy | Best For | Requirements |
| --- | --- | --- | --- |
| **`search --search-type keywords`** | BM25 full-text ranking | Domain terms, error codes, identifiers ranked across long documents | Remote VikingDB or Elasticsearch backend |
| **`grep`** | Rust `regex` line matching | Exact code symbols, config keys, line-level matches with surrounding context | All deployments (index-accelerated when available; supports `strict` FS scan) |
| **`glob`** | Shell path wildcards (`*`, `**`, `?`, `[]`) | Locating files and directories by name or tree pattern | All deployments |

For full HTTP and SDK parameters, see [Retrieval API](../reference/api/retrieval.md).

## BM25 Full-Text Keyword Search

Pass `--search-type keywords` to `ov search` for BM25 full-text recall instead of dense vector lookup. It supports `--uri` path prefixes, `--tags` filters, time windows, reranking, and BM25 tuning via `--args`:

```bash
# Exact recall for error codes or symbols inside a documentation subtree
ov search "ERR_PATH_LOCK_TIMEOUT" --search-type keywords \
  --uri viking://resources/docs

# Combine tag filters with custom BM25 parameters (bm25_k1 > 0, bm25_b in [0, 1])
ov search "SessionCompressorV3" --search-type keywords \
  --uri viking://resources/codebase \
  --tags team=core \
  --args '{"bm25_k1":1.5,"bm25_b":0.75}'
```

Key boundaries:
- Requires a non-empty `query` and rejects `--image` (multimodal queries require semantic search).
- `--args` accepts `bm25_k1` (term-frequency saturation, `> 0`), `bm25_b` (length normalization, `[0, 1]`), and `post_process_input_limit` (`limit`–`2000000`); unknown keys return `400 INVALID_ARGUMENT`. Elasticsearch sets BM25 parameters [per index](../operate/storage/vector-backends.md#elasticsearch), so it rejects `bm25_k1` / `bm25_b` here and ignores `post_process_input_limit`.
- On Elasticsearch, records written before content indexing was available must be [reindexed](../operate/storage/vector-backends.md#elasticsearch) first.
- Pair with [Semantic Retrieval and Filtering](retrieval.md): use `keywords` for exact identifiers/codes and `semantic` for conceptual questions.

## Hybrid Search

Hybrid search runs semantic and keyword search together, for queries that mix a concept with an exact term. It is the default for `search` (not `find`) on Elasticsearch once the account has indexed content. Pass `--search-type semantic` to opt out.

A request that sets `--threshold` or `--image` without a search type stays semantic, and so does context assembly when a quota bucket sets `min_score`. To combine a threshold with hybrid search, request hybrid explicitly:

```bash
ov search "why do sessions fail with ERR_PATH_LOCK_TIMEOUT" --search-type hybrid --threshold 0.4 \
  --uri viking://resources/docs
```

- The two result lists are merged with reciprocal rank fusion, so a document that both searches find ranks above one that only a single search finds.
- Scores run from 0 to 1 and describe **rank, not similarity**: `1.0` is first in both searches, and a document found by only one scores at most `0.5`. Do not reuse a `--threshold` tuned for semantic search. With reranking enabled, results carry the rerank model's scores instead.
- It has the same backend and query requirements as keyword search, also needs an embedding model, and does not accept `--args`. `events_time_decay_protection` affects only the semantic side.

Automatic recall in the memory plugins (Claude Code, Codex, OpenClaw, and others) also uses hybrid search on Elasticsearch and semantic search on other backends. On hybrid, the plugins' `scoreThreshold` filters by rank: the default `0.35` keeps roughly the top 25 hits of either search, and a value above `0.5` keeps only what both searches found.

## Regex Content Search (`grep`)

`grep` runs Rust `regex` line matching (no lookaround or backreferences) across 1–10 `-u/--uri` roots, with `-x/--exclude-uri` prefix exclusions, `-i` case-insensitivity, `-b`/`-a` context lines, and `--tags` pre-filtering:

```bash
# Search config keys across multiple roots with 2 lines of context, excluding archives
ov grep "recall_rewrite_timeout_s" \
  -u viking://resources/docs -u viking://resources/codebase \
  -x viking://resources/docs/archive \
  -b 2 -a 2 --tags env=prod

# Case-insensitive search returning tags on matched files
ov grep "token_header_prefix" -u viking://resources/docs -i -f tags
```

### Index-Accelerated vs. `strict` Direct Scan

| Mode | Behavior | Best For |
| --- | --- | --- |
| **Default (`strict=false`)** | Pulls candidate files from the full-text index before running regex matching for low latency; includes a `notice` noting index-based candidate recall | Fast everyday search across large repositories |
| **Direct scan (`strict=true`)** | Bypasses index candidates and scans filesystem files directly (still subject to `node_limit`, `level_limit`, and ACLs) | Audits, migration checks, or searches requiring 100% completeness |

Calling `strict=true` over HTTP:

```bash
curl -sS -X POST "http://127.0.0.1:1933/api/v1/search/grep" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "uri": "viking://resources/docs",
    "pattern": "ov_privacy:[a-z0-9_-]+:",
    "before_context": 1,
    "after_context": 1,
    "strict": true
  }'
```

Responses return `matches[]` (`uri`, `line`, `size`, `content`, optional context lines) and `count`, plus `limit_reached` / `candidate_limit_reached` flags when truncated at `node_limit` (default `256`) or candidate limits.

## Wildcard Path Matching (`glob`)

`glob` matches files and directories with `*`, `**`, `?`, and `[]` relative to 1–10 root URIs, merging and deduplicating matches in URI order:

```bash
# Find every SKILL.md across user-private and account-shared skill roots
ov glob "**/SKILL.md" -u viking://~/skills -u viking://agent/skills

# Filter by tags and attach metadata fields (returns structured entry objects)
ov glob "**/*.md" -u viking://resources/docs \
  --tags team=security \
  -f uri,size,mtime,tags
```

- Returns a list of URI strings by default; passing `--tags` or `-f/--fields` / `extra_fields` (`name,uri,path,type,size,mode,mtime,locked,id,tags,metadata`) switches matches to structured objects containing the requested fields.

## Related Documentation

- [Semantic Retrieval and Filtering](retrieval.md) — `find`, `search`, path prefixes, tags, time decay, and multimodal search
- [Context Assembly and Recall Tuning](context-assembly.md) — Token-budgeted `search --mode context` and plugin latency tuning
- [Filesystem](filesystem.md) — `ov ls`, `ov tree`, `ov read`, and `ov attrs set-tags`
- [Retrieval API](../reference/api/retrieval.md) — Complete BM25, `grep`, and `glob` contracts
