use serde_json::json;

use crate::client::HttpClient;
use crate::error::Result;
use crate::output::{OutputFormat, output_success};

pub struct ListFilters<'a> {
    pub status: Option<&'a str>,
    pub submitter: Option<&'a str>,
    pub kind: Option<&'a str>,
    pub cursor: Option<&'a str>,
    pub limit: Option<u32>,
}

pub async fn list(
    client: &HttpClient,
    filters: ListFilters<'_>,
    output_format: OutputFormat,
    compact: bool,
) -> Result<()> {
    let result = client
        .list_approvals(
            filters.status,
            filters.submitter,
            filters.kind,
            filters.cursor,
            filters.limit,
        )
        .await?;
    output_success(&result, output_format, compact);
    Ok(())
}

pub async fn show(
    client: &HttpClient,
    approval_id: &str,
    output_format: OutputFormat,
    compact: bool,
) -> Result<()> {
    let result = client.get_approval(approval_id).await?;
    output_success(&result, output_format, compact);
    Ok(())
}

pub async fn approve(
    client: &HttpClient,
    approval_id: &str,
    note: Option<&str>,
    to: Option<&str>,
    output_format: OutputFormat,
    compact: bool,
) -> Result<()> {
    let mut body = json!({});
    if let Some(note) = note.filter(|value| !value.trim().is_empty()) {
        body["note"] = json!(note);
    }
    if let Some(to) = to.filter(|value| !value.trim().is_empty()) {
        body["to"] = json!(to);
    }
    let result = client
        .decide_approval(approval_id, "approve", &body)
        .await?;
    output_success(&result, output_format, compact);
    Ok(())
}

pub async fn reject(
    client: &HttpClient,
    approval_id: &str,
    note: &str,
    output_format: OutputFormat,
    compact: bool,
) -> Result<()> {
    let body = json!({ "note": note });
    let result = client.decide_approval(approval_id, "reject", &body).await?;
    output_success(&result, output_format, compact);
    Ok(())
}

pub async fn action(
    client: &HttpClient,
    approval_id: &str,
    action: &str,
    output_format: OutputFormat,
    compact: bool,
) -> Result<()> {
    let result = client
        .decide_approval(approval_id, action, &json!({}))
        .await?;
    output_success(&result, output_format, compact);
    Ok(())
}
