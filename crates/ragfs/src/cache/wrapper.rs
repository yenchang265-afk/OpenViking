//! A transparent [`FileSystem`](crate::FileSystem) cache wrapper.

use super::envelope::{decode_file_content, encode_file_content, QueryCacheEnvelope};
use super::{CacheMetrics, CacheOperation};
use crate::cache_runtime::{
    CacheError, CacheResult, CacheRuntime, ScriptRequest, ScriptValue,
};
use crate::core::filesystem::{apply_read_dir_options, normalize_prefix_path};
use crate::core::internal_names::is_hidden_internal_name;
use crate::core::{
    FileInfo, FileSystem, GlobPage, GrepOptions, GrepResult, ListSortBy, Result, SortOrder,
    TreeEntry, WriteFlag,
};
use async_trait::async_trait;
use bytes::Bytes;
use futures::stream::{self, StreamExt};
use rand::Rng;
use serde::de::DeserializeOwned;
use serde::Serialize;
use serde_json::{json, Value};
use std::collections::HashMap;
use std::future::Future;
use std::path::Path;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};
use tokio::sync::Mutex;
use tracing::{error, warn};
use uuid::Uuid;
use xxhash_rust::xxh3::xxh3_128;

// V2 retains millisecond modification times; V1 payloads only stored seconds.
const QUERY_CACHE_FORMAT_VERSION: u32 = 2;
const QUERY_INDEX_GC_TRIGGER_THRESHOLD: u64 = 64;
const UNLINK_MAX_RETRIES: u32 = 3;
const UNLINK_RETRY_BASE_MS: u64 = 10;
const UNLINK_CONCURRENCY: usize = 16;
/// Default largest file whose full contents CacheFS stores.
pub const DEFAULT_MAX_FILE_SIZE_BYTES: usize = 1024 * 1024;
/// HASH field holding a file's contents in its `read` bucket.
const FILE_CONTENT_FIELD: &str = "content";
const PENDING_EPOCH_TTL_MS: u64 = 300_000;
const BEGIN_FILL_SCRIPT_ID: &str = "ragfs.cache.query.begin_fill.v1";
const FILL_SCRIPT_ID: &str = "ragfs.cache.query.fill_if_epoch.v1";
const DELETE_BUCKET_SCRIPT_ID: &str = "ragfs.cache.query.delete_bucket.v1";
const BEGIN_FILL_SCRIPT: &str = r#"
local epoch = redis.call("HGET", KEYS[1], "__epoch")
local created = 0
local now_ms = tonumber(ARGV[5])
local score
if not epoch then
    epoch = ARGV[2]
    created = 1
    redis.call("HSET", KEYS[1], "__epoch", epoch)
end
local value = redis.call("HGET", KEYS[1], ARGV[1])
local ttl = tonumber(ARGV[3])
if ttl > 0 then
    redis.call("PEXPIRE", KEYS[1], ttl)
    score = now_ms + ttl
elseif created == 1 then
    redis.call("PEXPIRE", KEYS[1], ARGV[4])
    score = now_ms + tonumber(ARGV[4])
else
    local pttl = redis.call("PTTL", KEYS[1])
    if pttl >= 0 then score = now_ms + pttl
    else score = tonumber(ARGV[6]) end
end
redis.call("ZADD", KEYS[2], score, KEYS[1])
if value then return { epoch, 1, value } end
return { epoch, 0 }
"#;
const FILL_SCRIPT: &str = r#"
if redis.call("HGET", KEYS[1], "__epoch") ~= ARGV[1] then return 0 end
redis.call("HSET", KEYS[1], ARGV[2], ARGV[3])
local ttl = tonumber(ARGV[4])
local score
if ttl > 0 then
    redis.call("PEXPIRE", KEYS[1], ttl)
    score = tonumber(ARGV[5]) + ttl
else
    redis.call("PERSIST", KEYS[1])
    score = tonumber(ARGV[6])
end
redis.call("ZADD", KEYS[2], score, KEYS[1])
return 1
"#;
const DELETE_BUCKET_SCRIPT: &str = r#"
if #ARGV > 0 then
    if ARGV[1] ~= "cleanup_expired" then
        return redis.error_reply("unsupported delete bucket mode")
    end
    local members = redis.call("ZRANGEBYSCORE", KEYS[1], ARGV[2], ARGV[3], "LIMIT", 0, ARGV[4])
    if #members == 0 then return 0 end
    local expired = {}
    for _, member in ipairs(members) do
        if redis.call("EXISTS", member) == 0 then
            expired[#expired + 1] = member
        end
    end
    if #expired == 0 then return 0 end
    return redis.call("ZREM", KEYS[1], unpack(expired))
end
redis.call("UNLINK", KEYS[1])
redis.call("ZREM", KEYS[2], KEYS[1])
return 1
"#;
const SCRIPT_DEFINITIONS: &[(&str, &str)] = &[
    (BEGIN_FILL_SCRIPT_ID, BEGIN_FILL_SCRIPT),
    (FILL_SCRIPT_ID, FILL_SCRIPT),
    (DELETE_BUCKET_SCRIPT_ID, DELETE_BUCKET_SCRIPT),
];

/// A provider-independent read-through filesystem cache.
///
/// Construction is explicit. RAGFS does not install this wrapper in the
/// default mount path, so existing filesystem behavior remains unchanged.
pub struct CachedFileSystem {
    backend: Box<dyn FileSystem>,
    runtime: Arc<CacheRuntime>,
    service_name: String,
    shared_redis_ttl: Option<Duration>,
    metrics: Arc<CacheMetrics>,
    inflight: Mutex<HashMap<String, Arc<Mutex<()>>>>,
    index_gc_changes: Arc<AtomicU64>,
    index_gc_running: Arc<AtomicBool>,
    multi_instance: bool,
    max_file_size_bytes: usize,
}

impl CachedFileSystem {
    /// Wrap an existing backend with the unified cache runtime.
    pub fn with_runtime(
        backend: Box<dyn FileSystem>,
        runtime: Arc<CacheRuntime>,
        service_name: impl Into<String>,
    ) -> Self {
        Self::build(backend, runtime, service_name.into())
    }

    fn build(
        backend: Box<dyn FileSystem>,
        runtime: Arc<CacheRuntime>,
        service_name: String,
    ) -> Self {
        for &(script_id, redis_lua) in SCRIPT_DEFINITIONS {
            runtime
                .register_script(script_id.to_string(), redis_lua.to_string())
                .expect("CacheFS script registration must succeed");
        }
        Self {
            backend,
            runtime,
            service_name,
            shared_redis_ttl: None,
            metrics: Arc::new(CacheMetrics::default()),
            inflight: Mutex::new(HashMap::new()),
            index_gc_changes: Arc::new(AtomicU64::new(0)),
            index_gc_running: Arc::new(AtomicBool::new(false)),
            multi_instance: false,
            max_file_size_bytes: DEFAULT_MAX_FILE_SIZE_BYTES,
        }
    }

    /// Cache full-file reads of files up to this size; `0` disables file caching.
    ///
    /// Ranged reads always go to the backend. A file's `read` bucket is
    /// invalidated with its other exact-path buckets, so file contents follow
    /// the same epoch and multi-instance rules as query results.
    pub fn with_max_file_size_bytes(mut self, max_file_size_bytes: usize) -> Self {
        self.max_file_size_bytes = max_file_size_bytes;
        self
    }

    /// Make invalidation safe for several instances sharing one namespace.
    ///
    /// Single-instance mode invalidates in the background after a mutation
    /// returns. Multi-instance mode deletes the affected buckets before the
    /// mutation returns, so a read on any instance that starts after the write
    /// returned cannot hit an entry the write made stale. A delete that still
    /// fails after retries is counted in `invalidation_failures`; the entry then
    /// lives until the cache TTL, which is why multi-instance mode requires one.
    pub fn with_multi_instance(mut self, multi_instance: bool) -> Self {
        self.multi_instance = multi_instance;
        self
    }

    /// Return whether invalidation runs before mutations return.
    pub fn multi_instance(&self) -> bool {
        self.multi_instance
    }

    /// Override the TTL for every query bucket when Redis is shared.
    ///
    /// `None` keeps every query bucket on the provider default TTL. This is a
    /// retention bound for shared deployments, not a per-query priority.
    pub fn with_shared_redis_ttl(mut self, ttl: Option<Duration>) -> Self {
        self.shared_redis_ttl = ttl;
        self
    }

    /// Return this wrapper's cache metrics.
    pub fn metrics(&self) -> Arc<CacheMetrics> {
        Arc::clone(&self.metrics)
    }

    /// Return the unified cache runtime used by this wrapper.
    pub fn runtime(&self) -> Arc<CacheRuntime> {
        Arc::clone(&self.runtime)
    }

    /// Return the wrapped filesystem for mount-stack capability discovery.
    pub(crate) fn inner_fs(&self) -> &dyn FileSystem {
        self.backend.as_ref()
    }

    /// Invalidate cache objects affected by a write that bypassed this wrapper.
    pub(crate) async fn invalidate_external_write(&self, path: &str) {
        self.invalidate_path(path).await;
    }

    /// Read one query cache field from a provider HASH bucket.
    async fn cache_hash_get(&self, key: &str, field: &str) -> CacheResult<Option<Bytes>> {
        let started = Instant::now();
        let result = self.runtime.hget(key, field).await;
        self.metrics.get(started.elapsed());
        match result {
            Ok(value) => Ok(value),
            Err(error) => {
                self.metrics.error();
                Err(error)
            }
        }
    }

    /// Capture the bucket epoch, index the bucket, and recheck one missed field atomically.
    async fn begin_query_fill(
        &self,
        key: &str,
        field: &str,
        ttl_ms: u64,
    ) -> CacheResult<(Bytes, Option<Bytes>)> {
        let started = Instant::now();
        let result = self
            .runtime
            .execute_script(ScriptRequest {
                script_id: BEGIN_FILL_SCRIPT_ID.to_string(),
                keys: vec![key.to_string(), self.query_index_key()],
                args: vec![
                    Bytes::copy_from_slice(field.as_bytes()),
                    Bytes::from(Uuid::new_v4().to_string()),
                    Bytes::from(ttl_ms.to_string()),
                    Bytes::from(PENDING_EPOCH_TTL_MS.to_string()),
                    Bytes::from(current_time_ms().to_string()),
                    Bytes::from(u64::MAX.to_string()),
                ],
            })
            .await
            .and_then(|result| result.decode());
        self.metrics.get(started.elapsed());
        match result {
            Ok(ScriptValue::Array(values)) => match values.as_slice() {
                [ScriptValue::Bytes(epoch), ScriptValue::Integer(0)] => {
                    Ok((Bytes::copy_from_slice(epoch), None))
                }
                [ScriptValue::Bytes(epoch), ScriptValue::Integer(1), ScriptValue::Bytes(value)] => {
                    Ok((
                        Bytes::copy_from_slice(epoch),
                        Some(Bytes::copy_from_slice(value)),
                    ))
                }
                _ => Err(CacheError::InvalidData(
                    "CacheFS begin-fill script returned invalid data".to_string(),
                )),
            },
            Ok(value) => Err(CacheError::InvalidData(format!(
                "CacheFS begin-fill script returned {value:?}"
            ))),
            Err(error) => Err(error),
        }
        .inspect_err(|_| self.metrics.error())
    }

    /// Store one query field and final index score only when its epoch is still current.
    async fn cache_hash_put(
        &self,
        key: &str,
        epoch: Bytes,
        field: &str,
        value: Bytes,
        ttl_ms: u64,
    ) -> bool {
        let started = Instant::now();
        let result = self
            .runtime
            .execute_script(ScriptRequest {
                script_id: FILL_SCRIPT_ID.to_string(),
                keys: vec![key.to_string(), self.query_index_key()],
                args: vec![
                    epoch,
                    Bytes::copy_from_slice(field.as_bytes()),
                    value,
                    Bytes::from(ttl_ms.to_string()),
                    Bytes::from(current_time_ms().to_string()),
                    Bytes::from(u64::MAX.to_string()),
                ],
            })
            .await
            .and_then(|result| result.decode());
        self.metrics.put(started.elapsed());
        match result {
            Ok(ScriptValue::Integer(1)) => return true,
            Ok(ScriptValue::Integer(0)) => return false,
            Ok(_) | Err(_) => {
                self.metrics.error();
                return false;
            }
        }
    }

    /// Return the configured cache TTL in milliseconds, or zero when disabled.
    fn default_ttl_ms(&self) -> u64 {
        self.runtime
            .default_ttl()
            .map(|ttl| ttl.as_millis().min(u128::from(u64::MAX)) as u64)
            .unwrap_or(0)
    }

    /// Return the TTL for query buckets in a shared Redis deployment.
    ///
    /// The override applies uniformly because query buckets have no stable
    /// file-body priority in the query-driven cache model.
    fn query_ttl_ms(&self) -> u64 {
        let default_ttl = self.default_ttl_ms();
        self.shared_redis_ttl
            .map(|ttl| ttl.as_millis().min(u128::from(u64::MAX)) as u64)
            .unwrap_or(default_ttl)
    }

    /// Delete query cache buckets and remove them from the provider index atomically.
    async fn delete_query_buckets(
        runtime: Arc<CacheRuntime>,
        metrics: Arc<CacheMetrics>,
        index_key: String,
        mut keys: Vec<String>,
        affected_path: String,
    ) {
        if keys.is_empty() {
            return;
        }
        keys.sort();
        keys.dedup();

        let started = Instant::now();
        let deleted_count = stream::iter(keys.into_iter().enumerate())
            .map(|(index, key)| {
                let runtime = Arc::clone(&runtime);
                let metrics = Arc::clone(&metrics);
                let index_key = index_key.clone();
                let affected_path = affected_path.clone();
                async move {
                    Self::delete_query_bucket(
                        &runtime,
                        &metrics,
                        &index_key,
                        &key,
                        index,
                        &affected_path,
                    )
                    .await
                }
            })
            .buffer_unordered(UNLINK_CONCURRENCY)
            .collect::<Vec<bool>>()
            .await
            .into_iter()
            .filter(|deleted| *deleted)
            .count();
        metrics.delete(started.elapsed());
        if deleted_count > 0 {
            metrics.invalidation();
        }
    }

    /// Delete one query bucket, retrying with jittered backoff.
    async fn delete_query_bucket(
        runtime: &CacheRuntime,
        metrics: &CacheMetrics,
        index_key: &str,
        key: &str,
        index: usize,
        affected_path: &str,
    ) -> bool {
        for attempt in 0..=UNLINK_MAX_RETRIES {
            let result = runtime
                .execute_script(ScriptRequest {
                    script_id: DELETE_BUCKET_SCRIPT_ID.to_string(),
                    keys: vec![key.to_string(), index_key.to_string()],
                    args: Vec::new(),
                })
                .await;
            match result {
                Ok(_) => return true,
                Err(_) if attempt < UNLINK_MAX_RETRIES => {
                    metrics.error();
                    let delay_ms = (UNLINK_RETRY_BASE_MS << attempt)
                        + rand::thread_rng().gen_range(0..=UNLINK_RETRY_BASE_MS);
                    tokio::time::sleep(Duration::from_millis(delay_ms)).await;
                }
                Err(err) => {
                    metrics.error();
                    metrics.invalidation_failure();
                    error!(
                        path = %affected_path,
                        bucket_index = index,
                        retry_count = UNLINK_MAX_RETRIES,
                        error = %err,
                        "query cache invalidation delete failed; entry may be stale until its TTL"
                    );
                }
            }
        }
        false
    }

    /// Return a cached query payload when the stored request matches.
    async fn probe_query<T>(&self, bucket_key: &str, query_hash: &str, request: &Value) -> Option<T>
    where
        T: DeserializeOwned,
    {
        let value = match self.cache_hash_get(bucket_key, query_hash).await {
            Ok(value) => value?,
            Err(_) => return None,
        };
        self.decode_query(&value, request)
    }

    /// Decode one query envelope and require an exact request match.
    fn decode_query<T>(&self, value: &[u8], request: &Value) -> Option<T>
    where
        T: DeserializeOwned,
    {
        let envelope = match QueryCacheEnvelope::<T>::decode(&value) {
            Ok(envelope) if envelope.request_matches(request) => envelope,
            Ok(_) => return None,
            Err(_) => {
                self.metrics.error();
                return None;
            }
        };

        Some(envelope.into_payload())
    }

    /// Store one query payload in its HASH bucket.
    async fn fill_query<T>(
        &self,
        bucket_key: &str,
        epoch: Bytes,
        query_hash: &str,
        request: Value,
        payload: &T,
        ttl_ms: u64,
    ) where
        T: Serialize,
    {
        match QueryCacheEnvelope::new(request, payload).encode() {
            Ok(value) => {
                self.cache_hash_put(bucket_key, epoch, query_hash, value, ttl_ms)
                    .await;
            }
            Err(_) => self.metrics.error(),
        }
    }

    /// Load one query through the HASH cache, coalescing concurrent misses.
    async fn get_or_fill_query<T, F, Fut>(
        &self,
        op: &str,
        path: &str,
        request: Value,
        query_hash: String,
        load: F,
    ) -> Result<T>
    where
        T: Serialize + DeserializeOwned,
        F: FnOnce() -> Fut,
        Fut: Future<Output = Result<T>>,
    {
        let normalized = normalize_path(path);
        let bucket_key = self.query_bucket_key(&normalized, op);
        let operation = query_operation(op);
        let ttl_ms = self.query_ttl_ms();
        if let Some(payload) = self.probe_query(&bucket_key, &query_hash, &request).await {
            self.metrics.operation_hit(operation);
            return Ok(payload);
        }
        self.metrics.operation_miss(operation);

        let inflight_key = format!("{bucket_key}:{query_hash}");
        let (inflight, _) = self.acquire_inflight(&inflight_key).await;
        let inflight_guard = inflight.lock().await;

        let epoch = match self
            .begin_query_fill(&bucket_key, &query_hash, ttl_ms)
            .await
        {
            Ok((epoch, Some(value))) => match self.decode_query::<T>(&value, &request) {
                Some(payload) => {
                    drop(inflight_guard);
                    self.release_inflight(&inflight_key, &inflight).await;
                    return Ok(payload);
                }
                None => Some(epoch),
            },
            Ok((epoch, None)) => Some(epoch),
            Err(_) => None,
        };
        let result = load().await;
        if let Ok(value) = &result {
            self.metrics.backend_fallback();
            if let Some(epoch) = epoch {
                self.fill_query(&bucket_key, epoch, &query_hash, request, value, ttl_ms)
                    .await;
            }
        }
        drop(inflight_guard);
        self.release_inflight(&inflight_key, &inflight).await;
        result
    }

    /// Load a full file through its `read` bucket, coalescing concurrent misses.
    async fn get_or_fill_file(&self, path: &str, normalized: &str) -> Result<Vec<u8>> {
        let bucket_key = self.query_bucket_key(normalized, "read");
        if let Ok(Some(value)) = self.cache_hash_get(&bucket_key, FILE_CONTENT_FIELD).await {
            if let Some(data) = self.decode_file(&value, normalized) {
                self.metrics.operation_hit(CacheOperation::Read);
                return Ok(data);
            }
        }
        self.metrics.operation_miss(CacheOperation::Read);

        let inflight_key = format!("{bucket_key}:{FILE_CONTENT_FIELD}");
        let (inflight, _) = self.acquire_inflight(&inflight_key).await;
        let inflight_guard = inflight.lock().await;

        let ttl_ms = self.query_ttl_ms();
        let epoch = match self
            .begin_query_fill(&bucket_key, FILE_CONTENT_FIELD, ttl_ms)
            .await
        {
            Ok((epoch, Some(value))) => match self.decode_file(&value, normalized) {
                Some(data) => {
                    drop(inflight_guard);
                    self.release_inflight(&inflight_key, &inflight).await;
                    return Ok(data);
                }
                None => Some(epoch),
            },
            Ok((epoch, None)) => Some(epoch),
            Err(_) => None,
        };
        let result = self.backend.read(path, 0, 0).await;
        if let Ok(data) = &result {
            self.metrics.backend_fallback();
            if let Some(epoch) = epoch.filter(|_| data.len() <= self.max_file_size_bytes) {
                match encode_file_content(normalized, data) {
                    Ok(value) => {
                        self.cache_hash_put(&bucket_key, epoch, FILE_CONTENT_FIELD, value, ttl_ms)
                            .await;
                    }
                    Err(_) => self.metrics.error(),
                }
            }
        }
        drop(inflight_guard);
        self.release_inflight(&inflight_key, &inflight).await;
        result
    }

    /// Decode cached file contents, counting corrupt values as cache errors.
    fn decode_file(&self, value: &[u8], normalized: &str) -> Option<Vec<u8>> {
        match decode_file_content(value, normalized) {
            Ok(data) => data,
            Err(_) => {
                self.metrics.error();
                None
            }
        }
    }

    async fn acquire_inflight(&self, key: &str) -> (Arc<Mutex<()>>, bool) {
        let mut inflight = self.inflight.lock().await;
        if let Some(lock) = inflight.get(key) {
            (Arc::clone(lock), false)
        } else {
            let lock = Arc::new(Mutex::new(()));
            inflight.insert(key.to_string(), Arc::clone(&lock));
            (lock, true)
        }
    }

    async fn release_inflight(&self, key: &str, lock: &Arc<Mutex<()>>) {
        let mut inflight = self.inflight.lock().await;
        if inflight
            .get(key)
            .is_some_and(|current| Arc::ptr_eq(current, lock) && Arc::strong_count(lock) == 2)
        {
            inflight.remove(key);
        }
    }

    /// Invalidate the query buckets affected by one changed path.
    async fn invalidate_path(&self, path: &str) {
        self.invalidate_changed_path(path, false).await;
    }

    /// Invalidate after one or more ancestor directories may have been created.
    /// In addition to the normal path invalidation, every ancestor directory's
    /// read_dir bucket must be cleared so new children become visible to cached
    /// listings.
    async fn invalidate_parent_dirs(&self, path: &str) {
        self.invalidate_changed_path(path, true).await;
    }

    async fn invalidate_changed_path(&self, path: &str, include_ancestor_read_dirs: bool) {
        if is_encryption_temp_path(path) {
            return;
        }
        self.note_query_index_change();
        let mut keys = Vec::new();
        self.collect_path_change_buckets(path, &mut keys);
        if include_ancestor_read_dirs {
            let normalized = normalize_path(path);
            let parent = parent_path(&normalized);
            for scope in ancestor_scopes(&parent) {
                if scope != parent {
                    keys.push(query_bucket_key(&self.service_name, &scope, "read_dir"));
                }
            }
        }
        self.run_invalidation(Self::delete_query_buckets(
            Arc::clone(&self.runtime),
            Arc::clone(&self.metrics),
            self.query_index_key(),
            keys,
            normalize_path(path),
        ))
        .await;
    }

    /// Invalidate the query buckets of one changed path and its descendants.
    async fn invalidate_descendants(&self, path: &str) {
        if is_encryption_temp_path(path) {
            return;
        }
        self.note_query_index_change();
        let path = normalize_path(path);
        let runtime = Arc::clone(&self.runtime);
        let metrics = Arc::clone(&self.metrics);
        let service_name = self.service_name.clone();
        let index_key = self.query_index_key();
        self.run_invalidation(async move {
            let mut keys = Self::indexed_descendant_query_buckets(
                Arc::clone(&runtime),
                Arc::clone(&metrics),
                &index_key,
                &service_name,
                &path,
            )
            .await;
            Self::collect_path_change_buckets_for(&service_name, &path, &mut keys);
            Self::delete_query_buckets(runtime, metrics, index_key, keys, path).await;
        })
        .await;
    }

    /// Await invalidation in multi-instance mode, otherwise run it in the background.
    async fn run_invalidation<F>(&self, task: F)
    where
        F: Future<Output = ()> + Send + 'static,
    {
        if self.multi_instance {
            task.await;
        } else {
            tokio::spawn(task);
        }
    }

    /// Record one write-driven invalidation and trigger bounded index GC when needed.
    fn note_query_index_change(&self) {
        let changes = self.index_gc_changes.fetch_add(1, Ordering::Relaxed) + 1;
        if changes < QUERY_INDEX_GC_TRIGGER_THRESHOLD {
            return;
        }
        if self.index_gc_running.swap(true, Ordering::AcqRel) {
            return;
        }
        self.index_gc_changes.store(0, Ordering::Relaxed);

        let runtime = Arc::clone(&self.runtime);
        let metrics = Arc::clone(&self.metrics);
        let index_key = self.query_index_key();
        let running = Arc::clone(&self.index_gc_running);
        tokio::spawn(async move {
            Self::cleanup_expired_query_index_members(
                runtime,
                metrics,
                index_key,
                QUERY_INDEX_GC_TRIGGER_THRESHOLD << 1,
            )
            .await;
            running.store(false, Ordering::Release);
        });
    }

    /// Remove a bounded batch of expired query index members.
    async fn cleanup_expired_query_index_members(
        runtime: Arc<CacheRuntime>,
        metrics: Arc<CacheMetrics>,
        index_key: String,
        limit: u64,
    ) {
        let limit = u32::try_from(limit).unwrap_or(u32::MAX);
        let max_score = current_time_ms() as f64;
        match runtime
            .execute_script(ScriptRequest {
                script_id: DELETE_BUCKET_SCRIPT_ID.to_string(),
                keys: vec![index_key.clone()],
                args: vec![
                    Bytes::from_static(b"cleanup_expired"),
                    Bytes::from(f64::NEG_INFINITY.to_string()),
                    Bytes::from(max_score.to_string()),
                    Bytes::from(limit.to_string()),
                ],
            })
            .await
        {
            Ok(_) => {}
            Err(error) => {
                metrics.error();
                warn!(
                    index_key = %index_key,
                    limit = limit,
                    error = %error,
                    "query cache index gc cleanup failed"
                );
            }
        }
    }

    /// Return indexed query buckets below one path by scanning the global index.
    async fn indexed_descendant_query_buckets(
        runtime: Arc<CacheRuntime>,
        metrics: Arc<CacheMetrics>,
        index_key: &str,
        service_name: &str,
        path: &str,
    ) -> Vec<String> {
        let pattern = query_descendant_pattern(service_name, path);
        match runtime.zscan_match(index_key, &pattern, 1_000).await {
            Ok(keys) => keys,
            Err(error) => {
                metrics.error();
                warn!(
                    path = %path,
                    pattern = %pattern,
                    error = %error,
                    "query cache descendant scan failed"
                );
                Vec::new()
            }
        }
    }

    /// Collect exact and ancestor query buckets affected by a path change.
    fn collect_path_change_buckets(&self, path: &str, keys: &mut Vec<String>) {
        Self::collect_path_change_buckets_for(&self.service_name, path, keys);
    }

    /// Collect exact and ancestor query buckets for the provided service name.
    fn collect_path_change_buckets_for(service_name: &str, path: &str, keys: &mut Vec<String>) {
        let normalized = normalize_path(path);
        for op in [
            "read",
            "stat",
            "read_dir",
            "tree_directory",
            "glob_directory",
            "grep",
        ] {
            keys.push(query_bucket_key(service_name, &normalized, op));
        }

        let parent = parent_path(&normalized);
        keys.push(query_bucket_key(service_name, &parent, "read_dir"));
        for scope in ancestor_scopes(&parent) {
            for op in ["tree_directory", "glob_directory", "grep", "stat"] {
                keys.push(query_bucket_key(service_name, &scope, op));
            }
        }
    }

    fn query_bucket_key(&self, path: &str, op: &str) -> String {
        query_bucket_key(&self.service_name, path, op)
    }

    fn query_index_key(&self) -> String {
        format!(
            "{{{}}}:ov:cacheidx:v{QUERY_CACHE_FORMAT_VERSION}",
            self.service_name
        )
    }
}

#[async_trait]
impl FileSystem for CachedFileSystem {
    async fn create(&self, path: &str) -> Result<()> {
        self.backend.create(path).await?;
        self.invalidate_path(path).await;
        Ok(())
    }

    async fn mkdir(&self, path: &str, mode: u32) -> Result<()> {
        self.backend.mkdir(path, mode).await?;
        self.invalidate_path(path).await;
        Ok(())
    }

    async fn ensure_parent_dirs(&self, path: &str, mode: u32) -> Result<()> {
        let normalized = normalize_path(path);
        if normalized == "/" {
            return Ok(());
        }
        if is_internal_cache_path(&normalized) {
            return self.backend.ensure_parent_dirs(path, mode).await;
        }
        let parent = parent_path(&normalized);
        if parent == "/" {
            return Ok(());
        }
        // Fast path: an already cached parent stat avoids touching the backend.
        if self.stat(&parent).await.is_ok() {
            return Ok(());
        }
        self.backend.ensure_parent_dirs(path, mode).await?;
        self.invalidate_parent_dirs(path).await;
        Ok(())
    }

    async fn remove(&self, path: &str) -> Result<()> {
        self.backend.remove(path).await?;
        self.invalidate_path(path).await;
        Ok(())
    }

    async fn remove_all(&self, path: &str) -> Result<()> {
        let result = self.backend.remove_all(path).await;
        // Recursive deletion is not transactional: a backend can remove part of
        // the descendant range before reporting an error. Invalidate conservatively so
        // provider-backed caches cannot continue serving deleted objects.
        self.invalidate_descendants(path).await;
        result
    }

    async fn read(&self, path: &str, offset: u64, size: u64) -> Result<Vec<u8>> {
        let normalized = normalize_path(path);
        let full_read = offset == 0 && size == 0;
        if !full_read || self.max_file_size_bytes == 0 || is_internal_cache_path(&normalized) {
            self.metrics.operation_bypass(CacheOperation::Read);
            return self.backend.read(path, offset, size).await;
        }
        self.get_or_fill_file(path, &normalized).await
    }

    async fn write(&self, path: &str, data: &[u8], offset: u64, flags: WriteFlag) -> Result<u64> {
        let written = self.backend.write(path, data, offset, flags).await?;
        self.invalidate_path(path).await;
        Ok(written)
    }

    async fn write_from_path(&self, path: &str, src: &Path, flags: WriteFlag) -> Result<u64> {
        // Forward so backends can stream the upload instead of buffering it.
        let written = self.backend.write_from_path(path, src, flags).await?;
        self.invalidate_path(path).await;
        Ok(written)
    }

    async fn read_to_path(&self, path: &str, dst: &Path) -> Result<u64> {
        // Downloads stream from the backend instead of going through the file cache.
        self.backend.read_to_path(path, dst).await
    }

    async fn write_owned(
        &self,
        path: &str,
        data: bytes::Bytes,
        offset: u64,
        flags: WriteFlag,
    ) -> Result<u64> {
        let written = self
            .backend
            .write_owned(path, data, offset, flags)
            .await?;
        self.invalidate_path(path).await;
        Ok(written)
    }

    async fn read_dir(
        &self,
        path: &str,
        offset: Option<usize>,
        limit: Option<usize>,
        sort_by: Option<ListSortBy>,
        sort_order: Option<SortOrder>,
    ) -> Result<Vec<FileInfo>> {
        let normalized = normalize_path(path);
        if is_internal_cache_path(&normalized) {
            self.metrics.operation_bypass(CacheOperation::ReadDir);
            return self
                .backend
                .read_dir(path, offset, limit, sort_by, sort_order)
                .await;
        }

        let (request, query_hash) = match canonical_query_request(json!({
            "path": normalized.as_str(),
            "offset": offset,
            "limit": limit,
            "sort_by": sort_by,
            "sort_order": sort_order,
        })) {
            Ok(request) => request,
            Err(_) => {
                self.metrics.error();
                self.metrics.operation_bypass(CacheOperation::ReadDir);
                return self
                    .backend
                    .read_dir(path, offset, limit, sort_by, sort_order)
                    .await;
            }
        };
        self.get_or_fill_query("read_dir", &normalized, request, query_hash, || async {
            let mut entries = self
                .backend
                .read_dir(path, None, None, sort_by, sort_order)
                .await?;
            entries.retain(|entry| !is_hidden_internal_name(&entry.name));
            Ok(apply_read_dir_options(
                entries, offset, limit, sort_by, sort_order,
            ))
        })
        .await
    }

    async fn read_internal_dir(&self, path: &str) -> Result<Vec<FileInfo>> {
        self.backend.read_internal_dir(path).await
    }

    async fn stat(&self, path: &str) -> Result<FileInfo> {
        if crate::core::context::FsContextView::current().bypass_cache() {
            return self.backend.stat(path).await;
        }
        let normalized = normalize_path(path);
        if is_internal_cache_path(&normalized) {
            self.metrics.operation_bypass(CacheOperation::Stat);
            return self.backend.stat(path).await;
        }

        let (request, query_hash) = match canonical_query_request(json!({
            "path": normalized.as_str(),
        })) {
            Ok(request) => request,
            Err(_) => {
                self.metrics.error();
                self.metrics.operation_bypass(CacheOperation::Stat);
                return self.backend.stat(path).await;
            }
        };
        self.get_or_fill_query("stat", &normalized, request, query_hash, || async {
            self.backend.stat(path).await
        })
        .await
    }

    async fn rename(&self, old_path: &str, new_path: &str) -> Result<()> {
        self.backend.rename(old_path, new_path).await?;
        self.invalidate_descendants(old_path).await;
        self.invalidate_descendants(new_path).await;
        Ok(())
    }

    async fn replace(&self, src_path: &str, dst_path: &str) -> Result<()> {
        self.backend.replace(src_path, dst_path).await?;
        self.invalidate_path(src_path).await;
        self.invalidate_path(dst_path).await;
        Ok(())
    }

    async fn chmod(&self, path: &str, mode: u32) -> Result<()> {
        self.backend.chmod(path, mode).await?;
        self.invalidate_path(path).await;
        Ok(())
    }

    async fn truncate(&self, path: &str, size: u64) -> Result<()> {
        self.backend.truncate(path, size).await?;
        self.invalidate_path(path).await;
        Ok(())
    }

    async fn exists(&self, path: &str) -> bool {
        self.backend.exists(path).await
    }

    async fn grep(
        &self,
        path: &str,
        pattern: &str,
        options: GrepOptions<'_>,
    ) -> Result<GrepResult> {
        let normalized = normalize_path(path);
        if is_internal_cache_path(&normalized) {
            self.metrics.operation_bypass(CacheOperation::Grep);
            return self.backend.grep(path, pattern, options).await;
        }
        // A temporarily unreadable candidate must not cache an empty grep result.
        if crate::core::grep::is_candidate_scan() || !options.content_callbacks.is_empty() {
            let mut result = self.backend.grep(path, pattern, options).await?;
            result
                .matches
                .retain(|entry| !is_internal_entry_path(&entry.file));
            result.count = result.matches.len();
            return Ok(result);
        }

        let (request, query_hash) = match canonical_query_request(json!({
            "path": normalized.as_str(),
            "pattern": pattern,
            "recursive": options.recursive,
            "case_insensitive": options.case_insensitive,
            "node_limit": options.node_limit,
            "exclude_path": options.exclude_path.map(normalize_prefix_path),
            "level_limit": options.level_limit,
            "before_context": options.before_context,
            "after_context": options.after_context,
            "files_with_matches": options.files_with_matches,
        })) {
            Ok(request) => request,
            Err(_) => {
                self.metrics.error();
                self.metrics.operation_bypass(CacheOperation::Grep);
                return self.backend.grep(path, pattern, options).await;
            }
        };
        self.get_or_fill_query("grep", &normalized, request, query_hash, || async {
            let mut result = self.backend.grep(path, pattern, options).await?;
            result
                .matches
                .retain(|entry| !is_internal_entry_path(&entry.file));
            result.count = result.matches.len();
            Ok(result)
        })
        .await
    }

    async fn tree_directory(
        &self,
        path: &str,
        show_hidden: bool,
        node_limit: Option<usize>,
        level_limit: Option<usize>,
        offset: Option<usize>,
        sort_by: Option<ListSortBy>,
        sort_order: Option<SortOrder>,
        directories_only: bool,
    ) -> Result<Vec<TreeEntry>> {
        let normalized = normalize_path(path);
        if is_internal_cache_path(&normalized) {
            self.metrics.operation_bypass(CacheOperation::Tree);
            return self
                .backend
                .tree_directory(
                    path,
                    show_hidden,
                    node_limit,
                    level_limit,
                    offset,
                    sort_by,
                    sort_order,
                    directories_only,
                )
                .await;
        }

        let (request, query_hash) = match canonical_query_request(json!({
            "path": normalized.as_str(),
            "show_hidden": show_hidden,
            "node_limit": node_limit,
            "level_limit": level_limit,
            "offset": offset,
            "sort_by": sort_by,
            "sort_order": sort_order,
            "directories_only": directories_only,
        })) {
            Ok(request) => request,
            Err(_) => {
                self.metrics.error();
                self.metrics.operation_bypass(CacheOperation::Tree);
                return self
                    .backend
                    .tree_directory(
                        path,
                        show_hidden,
                        node_limit,
                        level_limit,
                        offset,
                        sort_by,
                        sort_order,
                        directories_only,
                    )
                    .await;
            }
        };
        self.get_or_fill_query(
            "tree_directory",
            &normalized,
            request,
            query_hash,
            || async {
                let mut entries = self
                    .backend
                    .tree_directory(
                        path,
                        show_hidden,
                        node_limit,
                        level_limit,
                        offset,
                        sort_by,
                        sort_order,
                        directories_only,
                    )
                    .await?;
                entries.retain(|entry| {
                    !is_hidden_internal_name(&entry.info.name)
                        && !is_internal_entry_path(&entry.path)
                });
                Ok(entries)
            },
        )
        .await
    }

    async fn glob_directory(
        &self,
        path: &str,
        pattern: &str,
        show_hidden: bool,
        page_size: Option<usize>,
        level_limit: Option<usize>,
        continuation_token: Option<String>,
    ) -> Result<GlobPage> {
        let normalized = normalize_path(path);
        if is_internal_cache_path(&normalized) {
            self.metrics.operation_bypass(CacheOperation::Glob);
            return self
                .backend
                .glob_directory(
                    path,
                    pattern,
                    show_hidden,
                    page_size,
                    level_limit,
                    continuation_token,
                )
                .await;
        }

        let (request, query_hash) = match canonical_query_request(json!({
            "path": normalized.as_str(),
            "pattern": pattern,
            "show_hidden": show_hidden,
            "page_size": page_size,
            "level_limit": level_limit,
            "continuation_token": continuation_token.as_deref(),
        })) {
            Ok(request) => request,
            Err(_) => {
                self.metrics.error();
                self.metrics.operation_bypass(CacheOperation::Glob);
                return self
                    .backend
                    .glob_directory(
                        path,
                        pattern,
                        show_hidden,
                        page_size,
                        level_limit,
                        continuation_token,
                    )
                    .await;
            }
        };
        self.get_or_fill_query(
            "glob_directory",
            &normalized,
            request,
            query_hash,
            || async {
                let mut page = self
                    .backend
                    .glob_directory(
                        path,
                        pattern,
                        show_hidden,
                        page_size,
                        level_limit,
                        continuation_token,
                    )
                    .await?;
                page.entries.retain(|entry| {
                    !is_hidden_internal_name(&entry.name) && !is_internal_entry_path(&entry.path)
                });
                Ok(page)
            },
        )
        .await
    }
}

/// Map a query bucket operation name to its metric label.
fn query_operation(op: &str) -> CacheOperation {
    match op {
        "read" => CacheOperation::Read,
        "stat" => CacheOperation::Stat,
        "read_dir" => CacheOperation::ReadDir,
        "tree_directory" => CacheOperation::Tree,
        "glob_directory" => CacheOperation::Glob,
        _ => CacheOperation::Grep,
    }
}

/// Build a stable JSON request value and its field hash.
fn canonical_query_request(request: Value) -> CacheResult<(Value, String)> {
    let canonical =
        serde_json::to_vec(&request).map_err(|error| CacheError::InvalidData(error.to_string()))?;
    let hash = format!("{:032x}", xxh3_128(&canonical));
    Ok((request, hash))
}

/// Return the current Unix timestamp in milliseconds, saturating at u64::MAX.
fn current_time_ms() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_millis()
        .min(u128::from(u64::MAX)) as u64
}

/// Build one query HASH bucket key from service, path, and operation.
fn query_bucket_key(service_name: &str, path: &str, op: &str) -> String {
    let normalized = normalize_path(path);
    format!(
        "{{{}}}:ov:cache:v{QUERY_CACHE_FORMAT_VERSION}:{}:{}",
        service_name,
        encode_path_key(&normalized),
        op
    )
}

/// Build the Redis glob pattern for descendant query buckets under one path.
fn query_descendant_pattern(service_name: &str, path: &str) -> String {
    let normalized = normalize_path(path);
    if normalized == "/" {
        return format!(
            "{{{}}}:ov:cache:v{QUERY_CACHE_FORMAT_VERSION}:*",
            service_name
        );
    }
    format!(
        "{{{}}}:ov:cache:v{QUERY_CACHE_FORMAT_VERSION}:{}/*:*",
        service_name,
        encode_path_key(&normalized)
    )
}

/// Percent-encode a normalized path for use in provider bucket keys.
fn encode_path_key(path: &str) -> String {
    let mut encoded = String::with_capacity(path.len());
    for ch in path.chars() {
        match ch {
            ':' => encoded.push_str("%3A"),
            '%' => encoded.push_str("%25"),
            '*' => encoded.push_str("%2A"),
            '?' => encoded.push_str("%3F"),
            '[' => encoded.push_str("%5B"),
            ']' => encoded.push_str("%5D"),
            _ => encoded.push(ch),
        }
    }
    encoded
}

/// Return true when a normalized query path names a runtime-internal file.
fn is_internal_cache_path(path: &str) -> bool {
    let normalized = normalize_path(path);
    is_encryption_temp_path(&normalized)
        || normalized
            .rsplit('/')
            .next()
            .is_some_and(is_hidden_internal_name)
}

/// Return true when a path names the encryption staging directory or one of its descendants.
fn is_encryption_temp_path(path: &str) -> bool {
    let normalized = normalize_path(path);
    normalized.ends_with("/temp/.encrypt_stage") || normalized.contains("/temp/.encrypt_stage/")
}

/// Return true when a result path names a runtime-internal file.
fn is_internal_entry_path(path: &str) -> bool {
    path.rsplit('/').next().is_some_and(is_hidden_internal_name)
}

/// Normalize one query path into the cache key path form.
fn normalize_path(path: &str) -> String {
    if path.is_empty() || path == "/" {
        "/".to_string()
    } else {
        format!("/{}", path.trim_matches('/'))
    }
}

/// Return the normalized parent path for one normalized or unnormalized path.
fn parent_path(path: &str) -> String {
    let normalized = normalize_path(path);
    if normalized == "/" {
        return "/".to_string();
    }
    normalized
        .rsplit_once('/')
        .map(|(parent, _)| {
            if parent.is_empty() {
                "/".to_string()
            } else {
                parent.to_string()
            }
        })
        .unwrap_or_else(|| "/".to_string())
}

/// Return all ancestor scopes from root through the provided path.
fn ancestor_scopes(path: &str) -> Vec<String> {
    let normalized = normalize_path(path);
    if normalized == "/" {
        return vec!["/".to_string()];
    }

    let mut scopes = vec!["/".to_string()];
    let mut current = String::new();
    for component in normalized.trim_start_matches('/').split('/') {
        current.push('/');
        current.push_str(component);
        scopes.push(current.clone());
    }
    scopes
}

#[cfg(test)]
#[path = "tests/test_wrapper.rs"]
mod tests;

#[cfg(test)]
#[path = "tests/test_multi_instance.rs"]
mod multi_instance_tests;

#[cfg(test)]
#[path = "tests/test_file_cache.rs"]
mod file_cache_tests;
