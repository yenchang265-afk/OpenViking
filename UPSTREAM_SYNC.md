# Syncing upstream with focused AI assistance

Official remote: `upstream` (`volcengine/OpenViking`). Fork remote: `origin`
(`yenchang265-afk/OpenViking`). Use regular merge commits to preserve shared history.

## Prepare a sync

Run from the repository root, replacing the refs with the intended fork branch and
upstream revision. The script fetches upstream unless `--no-fetch` is supplied.

```sh
python3 scripts/sync_upstream.py --base origin/main --upstream upstream/main --worktree /tmp/openviking-sync
```

Choose the base explicitly: the script merges committed history only. Commit and
push any fork changes you want included first, or select a local committed branch.
Existing uncommitted work stays in the original checkout. The destination must be
new. A timestamped sync branch is created; use `--branch` to choose its name.
No commit, push, or PR is performed automatically.

The script prints a context report path in the new worktree's Git metadata. Feed
that report and this guide to the agent first. Exit 1 with unresolved paths means
the merge needs resolution; other failures require inspecting the merge output.
Git may reuse conflict resolutions, but they still need review and staging.

## Fork behavior to preserve

- Web search and fetch are disabled by default through `tools.web.enabled`.
  External-service skills are opt-in; the deleted github-proxy skill stays deleted.
  Reference: `7b662074bd2c`.
- Removed Volcengine/VikingDB embedding, VLM and rerank implementations and the Ark
  SDK dependency stay removed. OpenAI remains the embedding default; unsupported
  sparse/hybrid embedding is rejected. Reference: `3e69425e550c`.
- Volcengine KMS stays removed. Keep the `0x03` envelope marker for stored-data
  compatibility. Keep fork image defaults and fork project URLs.
  Reference: `d97c2fe724bc`.
- The Feishu Drive accessor stays removed; drop upstream Feishu-only helpers and
  examples (e.g. `_source_skipped_items`). The Volcengine/VikingDB vector adapters
  and remote `path_glob`/grep sections stay removed; upstream backends such as
  `pgvector` are added next to the fork's `elasticsearch`.
- These are scoped fork decisions, not a blanket ban on every Volcengine string.
  The provider-removal commit explicitly left wizard and bot registry references
  for follow-up. Investigate relevant changes rather than deleting all matches.

Last documented upstream sync: branch `claude/sharp-mayer-s6zejo`, through
upstream `93bbe66` (previous: `claude/project-thread-a1ys9u`, through `ee7cc82`).
Confirm ancestry with Git; update this note after each accepted sync.

- The single-provider `cache` shape (`{"backend"|"provider": ..., "params": ...}`) keeps
  loading as `cache.instances.default` in Python (`normalize_legacy_cache`) and Rust
  (`normalize_canonical_cache`); `connections.redis` is inherited per Redis instance.
  CacheFS `multi_instance` / `max_file_size_bytes` travel in the binding's `cache.cachefs`.
- In-server Compile keeps upstream's configuration API (`compile_name`, create/update,
  runs, scheduler) but executes in-process (`CompileService.run`); there is no Runtime
  HTTP client, archive call or `CompileDependencyFailure` path.
- The Compile pipeline (`openviking/compile`) follows upstream `989e6c7`'s Markdown
  file-worker design. `agent_loop.agent_runner` implements upstream's worker contract
  in-server (private output directory, read-only `assignment.json`/`inputs/`, natural
  completion); upstream's VikingBot "simple" executor (`simple.py`) is not ported, and
  the llm-wiki example Skill stays at the fork version because upstream's rewrite
  persists pages by running `scripts/write_wiki.py`, which in-server Compile cannot exec.
- Studio keeps the fork's context-menu delete/move UI; upstream's header copy/move/delete
  dialogs were not adopted (their API helpers remain in `resources/lib/api.ts`).
- Server hosting follows upstream's `ServerRuntime` (`openviking/server/runtime.py`) and
  phased service lifecycle (`initialize` → `wire_runtime` → `recover` → `start_background`).
  Fork hooks live there: durable ExternalTask owners are re-checked through
  `key_store_identity_resolver` in `ServerRuntime.wire`; watch options are enabled in
  `OpenVikingService.configure_runtime`; `create_app` still runs `validate_shared_deployment`,
  the `external_bot_api_url` proxy and the local temp-upload sweep loop. No Compile Runtime
  backend is configured (`configure_local_backend` is not called).
- `redis_mysql` account storage uses upstream's named CacheRuntime instance
  (`account_store.params.cache = {"instance": "<name>"}`); the old inline Redis `cache`
  shape and the `redis-mysql` extra are gone (the `mysql` extra covers it).
- Keyword search `args` (`bm25_k1`, `bm25_b`, `post_process_input_limit`) are validated
  upstream-style; the Elasticsearch adapter rejects BM25 tuning (similarity is per index)
  and ignores `advance`. The adapter stores `content` unless `elasticsearch.index_content`
  is false.
- Hybrid search is fork-only: `search_type` accepts `hybrid` and `auto`, fused in
  `openviking/retrieve/rank_fusion.py`. On Elasticsearch, `search` without a `search_type`
  resolves to hybrid (`SearchService.resolve_search_type`), and plugin recall sends `auto`
  (`examples/agent-hook-plugin/lib/recall-core.mjs`). Upstream's default is `semantic`.
- In-server Compile ports upstream's recovery proof (`completion_status`,
  `recovery_proof`, `verify_recovery_sources`; `OVClient.git_show_bytes` reads snapshot
  blobs) and Compile image normalization (`media.read_image(for_compile=True)`).
- Compile stays pinned at upstream `a4b083e` (`openviking/compile/UPSTREAM.json`).
  Upstream `f04ea42d` (VikingBot conversation resume and the simple-executor rewrite)
  is not ported, and neither are one-off `owner_user_id` delegation or session-id
  resume. Their upstream tests carry `_FORK_SKIP`. The Configuration API, including
  owner-or-executor `update_config`, follows upstream.
- Item Search (`as_item`, `search_as_item`) needs a commercial VikingDB backend, so
  the fork refuses it (`supports_item_search = False`). Keep the VikingDB Item
  catalog modules removed. The plumbing stays so the API shape matches upstream.
- The VikingDB embedding STS `session_token` and the BytePlus VikingDB guide
  (`guides/28-byteplus-vikingdb`) stay removed.
- Shared uploads keep the fork's single streamed object and chunked upload sessions,
  stored in upstream's per-user layout (`viking://buckets/temp/<user>/YYYY/MM/DD/up-<hex>`,
  ids `shared_<YYYYMMDD>-<hex>`) with upstream's `directory_expire` TTL cleanup.
  Upstream's chunked layout is read when `meta.chunk_count > 0`.
- Upstream's semantic executor treats `file_abstracts` as cached L2 summaries and skips
  those files. Skill ingest (`generation_trigger="skill_ingest"`) passes SKILL.md header
  summaries there instead, so the executor still indexes those files and only skips
  the LLM call.
- Packaged system assets with Chinese text, including upstream's
  `semantic/templates/builtin/*`, are converted to zh-TW like the docs. Regenerate
  `system_assets/manifest.json` after changing any asset.
- Upstream's `ov_svr` native module (`crates/ov_svr`, `crates/ov_svr-python`,
  `openviking.pysvr`) only signs and sends Volcengine/VikingDB requests. It stays out,
  together with its build, packaging and CI hooks (setup.py, Makefile, MANIFEST.in,
  pyproject package data, native bundle and smoke tests).
- ExternalTaskService follows upstream `f94b4d56`: no in-memory target reservations
  (`_owners`, `_executing`, `restore_tasks`); QueueFS `serial_key` delivery serializes
  same-target work. The fork's identity re-check and in-process execution stay.
- Upstream's offline model queue (`openviking/utils/model_aimd.py`) keys embedding routes
  without the removed VikingDB STS `session_token`.
- Grep stays filesystem-only: no `grep` config section, no full-text candidate recall
  (`_resolve_grep_engine`, `_grep_vikingdb_then_fs`, `fulltext_available` probing).
  The API keeps upstream's `strict` flag and `notice` field; the fork never sets the
  notice because results are never index-based.
- Add-resource into Compile output directories is allowed (upstream `681aff6b`).
  `_ensure_resource_target_available` is gone; the fork's Approval Center keeps the
  `target_validator` hook and passes a WRITE-access check (`_ensure_target_writable`).
- Compile `args.owner_user_id` is accepted only from GLOBAL callers
  (`_require_global_owner`), as upstream.
- Usage/audit storage supports the fork's `mysql` backend next to upstream's `postgres`;
  the queue observer keeps the fork's per-context `active_errors` alongside upstream's
  per-account scoping.
- Web Studio follows upstream's split: `web-studio/legacy/` is the classic UI and stays
  the default; `web-studio/src/` is upstream's opt-in new UI (built on `../frontend`).
  The fork's Studio changes live in `legacy/` (imports use `#legacy/`). `src/` follows
  upstream except: zh-TW locales, no Feishu resource import or VikingBot Feishu provider
  (the fork's Telegram provider and `vikingbot/api.ts` are used instead), the fork's
  `resource-source*` helpers, and bot token fields in `home/lib/normalize.ts`.
  `@openviking/react`/Arco still receive `zh-CN` locale props (they have no zh-TW).
  Studio's `package.json` adds back the fork-only dependencies `legacy/` imports
  (tiptap, d3, `ignore`) and keeps the fork's version bumps and security overrides.
- The MCP endpoint uses MCP SDK 2.x (`MCPServer`); per-user tool filtering lives in
  `_UserScopedMCPServer` (`list_tools`/`call_tool` overrides).
- Content writes accept both the fork's `expected_content_sha256` and upstream's
  `expected_timestamp_version` CAS checks. `PresetOverlayAGFSClient.stat` forwards
  upstream's `refresh` flag.
- Remote `path_glob` stays removed, but the tag-indexed glob path and its generic
  helpers in `viking_fs/_ops.py` follow upstream.
- `frontend/` raises upstream's pins for security fixes: `dompurify` 3.5.1 (root override
  and agentic-ui/react). Upstream now pins `@tiptap/*` at 3.35.2, past the fork's old 3.30.5. The root override keeps
  `@univerjs/core`'s `nanoid` at 5.1.16. Re-check these pins when upstream bumps them.
- Docs follow upstream's restructure (kebab-case pages under `agents/`, `features/`,
  `operate/`, `reference/`, `superagent/`; `docs/redirects.json`; upstream's
  `check-docs-consistency.mjs`). Fork-only pages live at `reference/api/approvals`,
  `reference/config/fork` and `operate/deployment/shared-deployment`, and are in the
  nav (`docs-sections.ts`). Lark/Feishu community links stay out of `about-us` and the
  READMEs. The VitePress zh locale is `zh-TW` (繁體中文).
  The fork's API routes are documented in the new `reference/api/*` pages (`check:api`
  fails otherwise). Open follow-up from the `ee7cc82` sync: other fork edits to
  pre-restructure `docs/en` pages (e.g. the configuration guide rewrite, authentication,
  RAGFS cache, provider removals) were not yet carried into the new pages; diff
  `435740b..7dc020789` under `docs/en` to port them.
- Services are grouped by feature as upstream (`openviking/service/task/*`,
  `service/search/service.py`, `service/compile/*`, ...). The fork's task change feed and
  Work completion batching live in `service/task/change_feed.py` and
  `service/task/work_completion.py`.
- The MCP endpoint follows upstream's tool set (`rm` replaces `forget`, `mv` added,
  `health` removed) with the fork's `_UserScopedMCPServer` and branding.
- The in-process Compile adds upstream's configuration `revision`/`expected_revision`
  check. Upstream's `codebase-wiki-builder` example Skill is shipped (converted to zh-TW).
- Compile configurations follow upstream's run retention: 15 days of history, snapshot
  cleanup, and no Skill snapshot in the change plan (Skills are read live). Rules-target
  compiles (`to` = the caller's rules root, no `skill`) run through `RuleService`.
- Local temp uploads are bound to their uploader: files without owner metadata resolve
  only for ROOT, and another user's upload session id is reported as not found.
- When a synced test fails, run it in a clean `upstream/main` worktree first. At
  `ee7cc82` about 20 upstream tests failed on upstream itself (e.g. the short-page cases in
  `test_vector_transfer.py`, the VLM-less provisioning tests in `test_admin_api.py`).
  At `93bbe66` upstream also fails about 20 cases of `test_resource_processor_mv.py`. A worktree
  of the old fork needs its own `ragfs_python` build: native method names change between syncs.
- `ov_cli` uses `zip` 9: upstream code written for `zip` 2 needs `ZipFile<'a, R>` and
  `set_raw_zip64_extensible_data_sector` instead of `set_zip64_comment`.
- The OpenClaw plugin release (`clawhub-dev-release.yml`) runs on push only in the upstream
  repository; the fork has no npm or ClawHub credentials. Keep that `if` on its first job.
- The Security Gate scans every upstream commit in a sync PR. Review each hit, then
  allowlist fake test values by exact value in `.gitleaks.toml`, and annotate constant or
  validated SQL with `nosemgrep: <rule id> -- <reason>`. `superagent/package.json`
  overrides `basic-ftp` (6.x) and `js-yaml` for HIGH advisories; drop the overrides once
  `get-uri` and `pm2` ship fixed versions.
- Both Studio versions (`web-studio/src`, `web-studio/legacy`) and the React package's product labels
  say "Business Context Platform", and "OpenViking Studio" drops the "Studio". The new UI's logos
  (`src/assets/brand-lockup-*.svg`, `src/assets/onboarding/brand.svg`) and `onboarding-team.png` carry
  the name as artwork. Rename it in new upstream strings. Keep "OpenViking" in headers, URLs,
  identifiers, "OpenViking plugin" and the agent-connect guides, which quote names other apps show.
- The fork bumps plugin versions itself, so a sync can land shared plugin changes on an unchanged
  number. Run `check-plugin-version-bumps.sh origin/main` after committing the merge (it reads
  `HEAD`) and bump what it names. The Hermes bridge comes from upstream's npm package.
- Upstream's native async RAGFS calls run behind the fork's storage breaker through
  `_native_call` in `openviking/pyagfs/async_client.py`. Route new native calls the same way.
- `ragfs` write paths take `bytes::Bytes` (fork), and `ragfs-python` builds on pyo3 0.29, where
  upstream's `GILOnceCell` is `PyOnceLock`.
- Resource `metadata`/`metadata_mode` (upstream) also travel through Approval Center holds,
  and `staging.py` freezes the provenance keys `_semantic_source_metadata` reads from parse
  metadata. When upstream reads a new `parse_result` field after parsing, freeze it there too.
  Elasticsearch stores the `metadata` field as a JSON string in a non-indexed object mapping,
  so a replace drops old keys instead of merging them.
- `examples/skills` is bilingual upstream (`en/`, `zh/`); the `zh/` side is converted to zh-TW.
  `GLOBAL_POLICY.md` became the bilingual template `GLOBAL_POLICY.md.j2`, also zh-TW.
- Upstream removed the example FUSE mount (`openviking_mount`) and collection `update_data`;
  the Elasticsearch adapter dropped its `update_data` with it.
- `langchain_openviking` also reads the session id from `runtime.execution_info.thread_id`,
  because `get_config()` fails in async nodes before Python 3.11.

## Chinese text conventions

The fork's Chinese docs (`docs/zh`, `bot/docs/zh`, top-level `*_CN.md`)
are Traditional Chinese (Taiwan), converted with OpenCC `s2twp` plus term fixes
(全域, 帳號/帳戶, 回呼, 連接器, 進階). Upstream edits these files in Simplified, so
resolve them as a 3-way merge of the fork file against the *converted* merge base
and *converted* upstream side, and convert newly added upstream zh docs. Web Studio
uses `zh-TW` locales instead of upstream `zh-CN`; port upstream `zh-CN` changes
there. Exception: `frontend/` zh docs and `README_CN.md` files use plain `s2twp`
(only 賬→帳; they keep 回撥, 全域性); realign their tables with prettier 3.6.
The catalogue blocks in `frontend/docs/docs/zh/guide/{analytics,monitoring-events}.mdx`
are generated in Simplified; after converting, rerun `node scripts/analytics-docs.mjs` and
`node scripts/monitoring-docs.mjs` in `frontend/`. Links to their headings stay Simplified.
The generated `frontend/docs/docs/zh/guide/changelog.md` stays Simplified, byte-identical
to upstream (`npm run check:release-notes` regenerates it from `CHANGELOG.md`).
Frontend React sources, demos, tests and site config stay Simplified.

Merge sync PRs with a merge commit, never squash. Squashing #120 dropped the
upstream parents, so the next sync replayed already-synced commits; #129 fixed it
with a tree-preserving `git merge -s ours <last-synced-upstream>` before merging.
After the merge, run `scripts/compile_upstream_sync.py sync --to upstream/main`
and `check` (ruff version from `openviking/compile/UPSTREAM.json`).

## Resolve and validate

Give the agent this instruction:

> Read UPSTREAM_SYNC.md and the generated sync context. Resolve remaining conflicts
> while preserving the listed fork behavior. Inspect relevant code and callers as
> needed, preferring the code graph when available. Review reused resolutions too.
> Run focused checks, expand validation according to changed areas and CI, and
> report failures and risks. Do not commit or push without instruction.

From the sync worktree, with project and bot dependencies/native runtime installed:

```sh
bash bot/scripts/test_all.sh -q -k web_tools_disabled
uv run --no-sync pytest -q -o addopts='' tests/misc/test_config_validation.py tests/unit/crypto/test_providers_mock.py tests/misc/test_rerank_openai.py
uv run --no-sync pytest -q -o addopts='' tests/vectordb/test_cuvs_config.py tests/vectordb/test_cuvs_index.py tests/vectordb/test_cuvs_collection.py tests/vectordb/test_str_to_uint64.py
git diff --check
git diff --cached --check
```

The cuVS command matches `_test_lite.yml`. These checks are a starting point;
run relevant tests for other changed areas and required PR checks. Provider removal
and deployment defaults also require reviewing the merged diff. Passing the listed
tests alone does not prove every fork invariant. Missing dependencies or native
runtime are blocked checks, not passes.

Stage resolved files explicitly, review `git diff --cached`, and commit the merge
after validation. Update this guide's synced revision. Push the sync branch and
open a PR targeting the fork branch when authorized. Suggested cadence: weekly,
adjusted to upstream activity.

To abandon an uncommitted merge, run `git merge --abort` in its worktree. Keep the
worktree until any useful edits are saved. No automatic cleanup deletes work.

## Conflict memory

Repository-local settings (enabled during initial setup):

```sh
git config --local rerere.enabled true
git config --local rerere.autoupdate false
```

Git records resolutions locally; they are not distributed through ordinary pushes.
To correct a reused resolution during a conflict, use `git rerere forget path/to/file`,
then resolve it again. To undo setup, unset these two local settings. Keep agent
context focused on this guide, the report, relevant conflicts and failed checks;
load additional context when the evidence requires it.
