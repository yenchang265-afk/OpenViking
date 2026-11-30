use clap::Subcommand;

#[derive(Subcommand)]
pub(crate) enum ApprovalCommands {
    /// List uploads held for approval (the account for ADMIN/ROOT, otherwise your own)
    List {
        /// Filter by status (pending, approved, committing, committed, commit_failed, rejected, withdrawn, expired)
        #[arg(long, value_name = "status")]
        status: Option<String>,
        /// Filter by submitter user ID (ADMIN/ROOT only)
        #[arg(long, value_name = "user-id")]
        submitter: Option<String>,
    },
    /// Show one upload held for approval
    Show {
        /// Approval ID returned by add-resource
        #[arg(value_name = "approval-id")]
        approval_id: String,
    },
    /// Approve an upload and import it (ADMIN/ROOT)
    Approve {
        /// Approval ID
        #[arg(value_name = "approval-id")]
        approval_id: String,
        /// Message for the submitter
        #[arg(long, value_name = "text")]
        note: Option<String>,
        /// Store at this exact resource URI instead of the requested location
        #[arg(long, value_name = "uri")]
        to: Option<String>,
    },
    /// Reject an upload; its staged files are deleted (ADMIN/ROOT)
    Reject {
        /// Approval ID
        #[arg(value_name = "approval-id")]
        approval_id: String,
        /// Reason shown to the submitter (required)
        #[arg(long, value_name = "text")]
        note: String,
    },
    /// Withdraw your own pending upload
    Withdraw {
        /// Approval ID
        #[arg(value_name = "approval-id")]
        approval_id: String,
    },
    /// Re-run a failed import (ADMIN/ROOT)
    Retry {
        /// Approval ID
        #[arg(value_name = "approval-id")]
        approval_id: String,
    },
}
