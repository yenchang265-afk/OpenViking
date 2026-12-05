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
    as_item: bool,
    item_attrs: Option<Value>,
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
            as_item,
            item_attrs,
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
///
/// A synchronous hold carries an `approval_id`; an asynchronous submission only
/// carries a `task_id` (the approval ID appears in the task result later).
pub(crate) fn approval_note(result: &Value) -> Option<String> {
    let held = result.get("status").and_then(Value::as_str) == Some("pending_approval")
        || result.get("approval_required").and_then(Value::as_bool) == Some(true);
    if !held {
        return None;
    }
    let approval_id = result
        .get("approval_id")
        .and_then(Value::as_str)
        .filter(|id| !id.is_empty());
    if let Some(id) = approval_id {
        return Some(format!(
            "Note: Upload is held for approval (approval_id: {id}). It becomes searchable \
             after an administrator approves it. Check it with 'ov approvals show {id}'."
        ));
    }
    let task_id = result
        .get("task_id")
        .and_then(Value::as_str)
        .unwrap_or_default();
    Some(format!(
        "Note: Upload is queued for approval (task_id: {task_id}). It becomes searchable \
         after an administrator approves it. Check it with 'ov approvals list'."
    ))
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
    fn explains_a_queued_async_upload_without_an_approval_id() {
        // The real wait=false shape: pending status, a task_id, no approval_id yet.
        let note = approval_note(&json!({
            "status": "pending_approval",
            "approval_required": true,
            "task_id": "t1"
        }))
        .expect("note");
        assert!(note.contains("task_id: t1"));
        assert!(note.contains("ov approvals list"));
        assert!(!note.contains("approval_id"));
    }

    #[test]
    fn ignores_ordinary_results() {
        assert!(
            approval_note(&json!({"status": "success", "root_uri": "viking://resources/a"}))
                .is_none()
        );
    }
}
