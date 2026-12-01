// Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
// SPDX-License-Identifier: AGPL-3.0

package openviking

import (
	"context"
	"fmt"
	"net/http"
	"net/url"
	"regexp"
	"strings"
)

var approvalIDPattern = regexp.MustCompile(`^[0-9a-f]{32}$`)

// ListApprovalsOptions filters uploads held for approval.
type ListApprovalsOptions struct {
	Status    string
	Submitter string
	Kind      string
	Cursor    string
	Limit     int
}

// ApproveUploadOptions are optional changes made when approving an upload.
type ApproveUploadOptions struct {
	Note string
	// To stores the upload at this exact resource URI instead of the requested location.
	To   string
	Tags []string
}

func approvalPath(approvalID, action string) (string, error) {
	id := strings.TrimSpace(approvalID)
	if !approvalIDPattern.MatchString(id) {
		return "", fmt.Errorf("approval ID must be 32 lowercase hex characters")
	}
	path := "/api/v1/approvals/" + id
	if action != "" {
		path += "/" + action
	}
	return path, nil
}

// ListApprovals lists uploads held for approval: the account for ADMIN/ROOT,
// otherwise the caller's own uploads.
func (c *Client) ListApprovals(ctx context.Context, opts *ListApprovalsOptions) (map[string]any, error) {
	query := url.Values{}
	if opts != nil {
		setQueryString(query, "status", opts.Status)
		setQueryString(query, "submitter", opts.Submitter)
		setQueryString(query, "kind", opts.Kind)
		setQueryString(query, "cursor", opts.Cursor)
		if opts.Limit > 0 {
			queryInt(query, "limit", opts.Limit)
		}
	}
	var result map[string]any
	err := c.doJSON(ctx, http.MethodGet, "/api/v1/approvals", query, nil, &result)
	return result, err
}

// ApprovalSummary returns the pending approval count.
func (c *Client) ApprovalSummary(ctx context.Context) (map[string]any, error) {
	var result map[string]any
	err := c.doJSON(ctx, http.MethodGet, "/api/v1/approvals/summary", nil, nil, &result)
	return result, err
}

// GetApproval reads one held upload.
func (c *Client) GetApproval(ctx context.Context, approvalID string) (map[string]any, error) {
	return c.approvalCall(ctx, http.MethodGet, approvalID, "", nil)
}

// ApproveUpload approves a held upload (ADMIN/ROOT); the import runs in the background.
func (c *Client) ApproveUpload(
	ctx context.Context,
	approvalID string,
	opts *ApproveUploadOptions,
) (map[string]any, error) {
	body := map[string]any{}
	if opts != nil {
		if opts.Note != "" {
			body["note"] = opts.Note
		}
		if opts.To != "" {
			body["to"] = opts.To
		}
		if opts.Tags != nil {
			body["tags"] = opts.Tags
		}
	}
	return c.approvalCall(ctx, http.MethodPost, approvalID, "approve", body)
}

// RejectUpload rejects a held upload with a reason (ADMIN/ROOT).
func (c *Client) RejectUpload(ctx context.Context, approvalID, note string) (map[string]any, error) {
	return c.approvalCall(ctx, http.MethodPost, approvalID, "reject", map[string]any{"note": note})
}

// WithdrawUpload withdraws the caller's own pending upload.
func (c *Client) WithdrawUpload(ctx context.Context, approvalID string) (map[string]any, error) {
	return c.approvalCall(ctx, http.MethodPost, approvalID, "withdraw", nil)
}

// RetryApproval re-runs a failed import (ADMIN/ROOT).
func (c *Client) RetryApproval(ctx context.Context, approvalID string) (map[string]any, error) {
	return c.approvalCall(ctx, http.MethodPost, approvalID, "retry", nil)
}

// DecideApprovals approves or rejects up to 100 uploads ("approve" or "reject").
func (c *Client) DecideApprovals(
	ctx context.Context,
	approvalIDs []string,
	action string,
	note string,
) (map[string]any, error) {
	var result map[string]any
	body := map[string]any{"ids": approvalIDs, "action": action, "note": note}
	err := c.doJSON(ctx, http.MethodPost, "/api/v1/approvals/batch", nil, body, &result)
	return result, err
}

func (c *Client) approvalCall(
	ctx context.Context,
	method string,
	approvalID string,
	action string,
	body any,
) (map[string]any, error) {
	path, err := approvalPath(approvalID, action)
	if err != nil {
		return nil, err
	}
	var result map[string]any
	err = c.doJSON(ctx, method, path, nil, body, &result)
	return result, err
}
