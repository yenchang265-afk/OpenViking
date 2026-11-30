use crate::client::HttpClient;
use crate::error::Result;
use crate::output::{OutputFormat, output_success};
use serde_json::{Map, Value};

pub async fn add_resource(
    client: &HttpClient,
    path: &str,
    add_type: Option<String>,
    to: Option<String>,
    parent: Option<String>,
    parent_auto_create: Option<String>,
    reason: String,
    instruction: String,
    wait: bool,
    strict: bool,
    ignore_dirs: Option<String>,
    include: Option<String>,
    exclude: Option<String>,
    directly_upload_media: bool,
    watch_interval: f64,
    processing_mode: String,
    resource_args: Option<Map<String, Value>>,
    tags: Vec<String>,
    tag_mode: String,
    acl: Option<serde_json::Value>,
    format: OutputFormat,
    compact: bool,
    show_progress: bool,
    verbose: bool,
) -> Result<()> {
    let result = client
        .add_resource(
            path,
            add_type,
            to,
            parent,
            parent_auto_create,
            &reason,
            &instruction,
            wait,
            strict,
            ignore_dirs,
            include,
            exclude,
            directly_upload_media,
            watch_interval,
            processing_mode,
            resource_args,
            tags,
            tag_mode,
            acl,
            show_progress,
            verbose,
        )
        .await?;

    if matches!(format, OutputFormat::Table) {
        if let Some(note) = approval_note(&result) {
            eprintln!("{note}");
        } else if !wait {
            eprintln!("Note: Resource is being processed in the background.");
            eprintln!(
                "Use 'ov task status <task_id>' to check progress, or 'ov task list' to see all tasks."
            );
        }
    }

    output_success(&result, format, compact);
    Ok(())
}

/// Explain an upload the account's approval policy is holding.
pub(crate) fn approval_note(result: &Value) -> Option<String> {
    let status = result.get("status").and_then(Value::as_str);
    if status == Some("pending_approval") {
        let id = result
            .get("approval_id")
            .and_then(Value::as_str)
            .unwrap_or_default();
        return Some(format!(
            "Note: Upload is held for approval (approval_id: {id}). It becomes searchable \
             after an administrator approves it. Check it with 'ov approvals show {id}'."
        ));
    }
    if result.get("approval_required").and_then(Value::as_bool) == Some(true) {
        return Some(
            "Note: Upload is queued for approval. It becomes searchable after an \
             administrator approves it. Check it with 'ov approvals list'."
                .to_string(),
        );
    }
    None
}

#[cfg(test)]
mod approval_tests {
    use super::approval_note;
    use serde_json::json;

    #[test]
    fn explains_a_held_upload() {
        let note = approval_note(&json!({"status": "pending_approval", "approval_id": "abc"}))
            .expect("note");
        assert!(note.contains("approval_id: abc"));
        assert!(note.contains("ov approvals show abc"));
    }

    #[test]
    fn explains_a_queued_async_upload() {
        let note = approval_note(&json!({"status": "pending_approval", "approval_required": true}));
        assert!(note.is_some());
        let queued =
            approval_note(&json!({"status": "success", "approval_required": true})).expect("note");
        assert!(queued.contains("ov approvals list"));
    }

    #[test]
    fn ignores_ordinary_results() {
        assert!(
            approval_note(&json!({"status": "success", "root_uri": "viking://resources/a"}))
                .is_none()
        );
    }
}
