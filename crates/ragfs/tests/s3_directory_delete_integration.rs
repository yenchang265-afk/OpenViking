//! S3FS recursive delete and directory rename against a real S3-compatible endpoint.
//!
//! SeaweedFS keeps a folder whose `dir/` marker is deleted while the folder
//! still holds objects: the marker delete is ignored, and the empty folder then
//! answers HEAD and shows up as a CommonPrefix, so a deleted directory comes back
//! as an empty one. These tests check that no directory survives `remove_all`
//! or the source side of a directory `rename`.
//!
//! Ignored by default. Run against the local SeaweedFS sidecar with:
//!
//! ```text
//! OV_S3_TEST_ENDPOINT=http://127.0.0.1:8333 \
//! OV_S3_TEST_ACCESS_KEY=... OV_S3_TEST_SECRET_KEY=... \
//! OV_S3_TEST_BUCKET=openviking \
//!   cargo test -p ragfs --features s3 --test s3_directory_delete_integration -- --ignored
//! ```
//!
//! Every run writes under a unique `_it/dirdelete/` prefix (outside the app's
//! `prefix`) and deletes what it wrote afterwards.

#![cfg(feature = "s3")]

use std::collections::HashMap;
use std::time::{SystemTime, UNIX_EPOCH};

use aws_sdk_s3::config::{BehaviorVersion, Credentials, Region};
use aws_sdk_s3::Client;
use ragfs::core::{ConfigValue, Error, FileSystem, PluginConfig, ServicePlugin, WriteFlag};
use ragfs::plugins::S3FSPlugin;

struct TestEnv {
    endpoint: String,
    access_key: String,
    secret_key: String,
    bucket: String,
    prefix: String,
}

impl TestEnv {
    /// Read the endpoint settings, or `None` to skip when they are not configured.
    fn from_env(case: &str) -> Option<Self> {
        let var = |name: &str| std::env::var(name).ok().filter(|v| !v.is_empty());
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        Some(Self {
            endpoint: var("OV_S3_TEST_ENDPOINT")?,
            access_key: var("OV_S3_TEST_ACCESS_KEY")?,
            secret_key: var("OV_S3_TEST_SECRET_KEY")?,
            bucket: var("OV_S3_TEST_BUCKET").unwrap_or_else(|| "ragfs-it".to_string()),
            prefix: format!("_it/dirdelete/{case}-{}-{nanos}", std::process::id()),
        })
    }

    fn raw_client(&self) -> Client {
        let config = aws_sdk_s3::Config::builder()
            .behavior_version(BehaviorVersion::latest())
            .region(Region::new("us-east-1"))
            .force_path_style(true)
            .endpoint_url(&self.endpoint)
            .credentials_provider(Credentials::new(
                &self.access_key,
                &self.secret_key,
                None,
                None,
                "ragfs-it",
            ))
            .build();
        Client::from_conf(config)
    }

    async fn ensure_bucket(&self) {
        let client = self.raw_client();
        if client
            .head_bucket()
            .bucket(&self.bucket)
            .send()
            .await
            .is_err()
        {
            client
                .create_bucket()
                .bucket(&self.bucket)
                .send()
                .await
                .expect("create test bucket");
        }
    }

    async fn filesystem(&self, marker_mode: &str) -> Box<dyn FileSystem> {
        let params: HashMap<String, ConfigValue> = [
            ("bucket", ConfigValue::String(self.bucket.clone())),
            ("region", ConfigValue::String("us-east-1".to_string())),
            ("endpoint", ConfigValue::String(self.endpoint.clone())),
            (
                "access_key_id",
                ConfigValue::String(self.access_key.clone()),
            ),
            (
                "secret_access_key",
                ConfigValue::String(self.secret_key.clone()),
            ),
            ("use_path_style", ConfigValue::Bool(true)),
            ("prefix", ConfigValue::String(self.prefix.clone())),
            (
                "directory_marker_mode",
                ConfigValue::String(marker_mode.to_string()),
            ),
        ]
        .into_iter()
        .map(|(k, v)| (k.to_string(), v))
        .collect();
        let config = PluginConfig::single_backend("s3fs", "/s3", params);
        let plugin = S3FSPlugin::new();
        plugin.validate(&config).await.expect("valid s3fs config");
        plugin.initialize(config).await.expect("s3fs mounts")
    }

    /// Whether S3 still reports `dir` (relative to the run prefix) in any form:
    /// a HEAD-able `dir/` key, any object under it, or a CommonPrefix.
    async fn dir_visible(&self, dir: &str) -> bool {
        let client = self.raw_client();
        let key = format!("{}/{dir}/", self.prefix);
        if client
            .head_object()
            .bucket(&self.bucket)
            .key(&key)
            .send()
            .await
            .is_ok()
        {
            return true;
        }
        let parent = match dir.rsplit_once('/') {
            Some((parent, _)) => format!("{}/{parent}/", self.prefix),
            None => format!("{}/", self.prefix),
        };
        let resp = client
            .list_objects_v2()
            .bucket(&self.bucket)
            .prefix(&parent)
            .delimiter("/")
            .send()
            .await
            .expect("list parent");
        let as_prefix = resp
            .common_prefixes()
            .iter()
            .any(|p| p.prefix() == Some(&key));
        let as_object = resp.contents().iter().any(|o| o.key() == Some(&key));
        as_prefix || as_object
    }

    /// Delete everything this run wrote, markers last and deepest first.
    async fn cleanup(&self) {
        let client = self.raw_client();
        let mut keys: Vec<String> = Vec::new();
        if let Ok(resp) = client
            .list_objects_v2()
            .bucket(&self.bucket)
            .prefix(&self.prefix)
            .send()
            .await
        {
            keys.extend(
                resp.contents()
                    .iter()
                    .filter_map(|o| o.key().map(str::to_string)),
            );
        }
        keys.push(format!("{}/", self.prefix));
        keys.sort_by_key(|k| (k.ends_with('/'), std::cmp::Reverse(k.matches('/').count())));
        for key in keys {
            let _ = client
                .delete_object()
                .bucket(&self.bucket)
                .key(key)
                .send()
                .await;
        }
    }
}

/// `/tree` with a nested subdirectory, an empty subdirectory and files.
async fn build_tree(fs: &dyn FileSystem, root: &str) {
    fs.mkdir(root, 0o755).await.expect("mkdir root");
    fs.mkdir(&format!("{root}/sub"), 0o755)
        .await
        .expect("mkdir sub");
    fs.mkdir(&format!("{root}/empty"), 0o755)
        .await
        .expect("mkdir empty");
    for file in ["a.md", "sub/b.md", "sub/.abstract.md"] {
        fs.write(&format!("{root}/{file}"), b"x", 0, WriteFlag::Create)
            .await
            .expect("write file");
    }
}

async fn assert_gone(env: &TestEnv, fs: &dyn FileSystem, dir: &str) {
    for rel in [
        dir.to_string(),
        format!("{dir}/sub"),
        format!("{dir}/empty"),
    ] {
        assert!(
            !env.dir_visible(&rel).await,
            "S3 still shows directory {rel} after it was removed"
        );
    }
    match fs.stat(&format!("/{dir}")).await {
        Err(Error::NotFound(_)) => {}
        other => panic!("stat of removed /{dir} returned {other:?}"),
    }
    let names: Vec<String> = fs
        .read_dir("/", None, None, None, None)
        .await
        .expect("list root")
        .into_iter()
        .map(|info| info.name)
        .collect();
    assert!(
        !names.contains(&dir.to_string()),
        "root still lists {dir}: {names:?}"
    );
}

async fn remove_all_leaves_no_directory(marker_mode: &str) {
    let Some(env) = TestEnv::from_env(&format!("rm-{marker_mode}")) else {
        eprintln!("skipping: OV_S3_TEST_* not set");
        return;
    };
    env.ensure_bucket().await;
    let fs = env.filesystem(marker_mode).await;
    build_tree(fs.as_ref(), "/tree").await;

    fs.remove_all("/tree").await.expect("remove_all");

    assert_gone(&env, fs.as_ref(), "tree").await;
    env.cleanup().await;
}

#[tokio::test]
#[ignore = "needs an S3-compatible endpoint; see module docs"]
async fn remove_all_leaves_no_directory_with_empty_markers() {
    remove_all_leaves_no_directory("empty").await;
}

#[tokio::test]
#[ignore = "needs an S3-compatible endpoint; see module docs"]
async fn remove_all_leaves_no_directory_without_markers() {
    remove_all_leaves_no_directory("none").await;
}

#[tokio::test]
#[ignore = "needs an S3-compatible endpoint; see module docs"]
async fn rename_directory_leaves_no_source_directory() {
    let Some(env) = TestEnv::from_env("mv") else {
        eprintln!("skipping: OV_S3_TEST_* not set");
        return;
    };
    env.ensure_bucket().await;
    let fs = env.filesystem("empty").await;
    build_tree(fs.as_ref(), "/old").await;

    fs.rename("/old", "/new").await.expect("rename");

    assert_gone(&env, fs.as_ref(), "old").await;
    assert_eq!(
        fs.read("/new/sub/b.md", 0, 0).await.expect("moved file"),
        b"x"
    );
    let empty = fs
        .stat("/new/empty")
        .await
        .expect("moved empty subdirectory");
    assert!(empty.is_dir, "/new/empty should be a directory");
    env.cleanup().await;
}

#[tokio::test]
#[ignore = "needs an S3-compatible endpoint; see module docs"]
async fn remove_all_pages_past_one_listing() {
    let Some(env) = TestEnv::from_env("paged") else {
        eprintln!("skipping: OV_S3_TEST_* not set");
        return;
    };
    env.ensure_bucket().await;
    let fs = env.filesystem("empty").await;
    build_tree(fs.as_ref(), "/tree").await;
    // More than one 1000-key ListObjectsV2 page, spread over two subfolders.
    for i in 0..1005 {
        let dir = if i % 2 == 0 { "sub" } else { "empty" };
        fs.write(
            &format!("/tree/{dir}/f{i:04}.md"),
            b"x",
            0,
            WriteFlag::Create,
        )
        .await
        .expect("write file");
    }

    fs.remove_all("/tree").await.expect("remove_all");

    assert_gone(&env, fs.as_ref(), "tree").await;
    env.cleanup().await;
}
