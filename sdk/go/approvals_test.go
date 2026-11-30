// Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
// SPDX-License-Identifier: AGPL-3.0

package openviking

import (
	"context"
	"net/http"
	"reflect"
	"testing"
)

const testApprovalID = "0123456789abcdef0123456789abcdef"

func TestListApprovalsSendsOnlyGivenFilters(t *testing.T) {
	client, closeServer := testClient(t, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method+" "+r.URL.Path != "GET /api/v1/approvals" {
			t.Fatalf("request = %s %s", r.Method, r.URL)
		}
		if got := r.URL.Query(); got.Get("status") != "pending" || got.Get("limit") != "20" || got.Has("submitter") {
			t.Fatalf("query = %v", got)
		}
		writeOK(t, w, map[string]any{"items": []any{}})
	}))
	defer closeServer()

	if _, err := client.ListApprovals(context.Background(), &ListApprovalsOptions{Status: "pending", Limit: 20}); err != nil {
		t.Fatal(err)
	}
}

func TestApproveUploadSendsOnlyFilledOverrides(t *testing.T) {
	client, closeServer := testClient(t, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method+" "+r.URL.Path != "POST /api/v1/approvals/"+testApprovalID+"/approve" {
			t.Fatalf("request = %s %s", r.Method, r.URL)
		}
		if body := readJSONBody(t, r); !reflect.DeepEqual(body, map[string]any{"note": "ok"}) {
			t.Fatalf("body = %#v", body)
		}
		writeOK(t, w, map[string]any{"status": "approved"})
	}))
	defer closeServer()

	result, err := client.ApproveUpload(context.Background(), testApprovalID, &ApproveUploadOptions{Note: "ok"})
	if err != nil || result["status"] != "approved" {
		t.Fatalf("result = %#v, err = %v", result, err)
	}
}

func TestRejectWithdrawRetryAndBatchPaths(t *testing.T) {
	var seen []string
	client, closeServer := testClient(t, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		seen = append(seen, r.Method+" "+r.URL.Path)
		if r.URL.Path == "/api/v1/approvals/batch" {
			want := map[string]any{"ids": []any{testApprovalID}, "action": "reject", "note": "dup"}
			if body := readJSONBody(t, r); !reflect.DeepEqual(body, want) {
				t.Fatalf("batch body = %#v", body)
			}
		}
		writeOK(t, w, map[string]any{})
	}))
	defer closeServer()

	ctx := context.Background()
	for _, call := range []func() error{
		func() error { _, err := client.RejectUpload(ctx, testApprovalID, "not ours"); return err },
		func() error { _, err := client.WithdrawUpload(ctx, testApprovalID); return err },
		func() error { _, err := client.RetryApproval(ctx, testApprovalID); return err },
		func() error {
			_, err := client.DecideApprovals(ctx, []string{testApprovalID}, "reject", "dup")
			return err
		},
	} {
		if err := call(); err != nil {
			t.Fatal(err)
		}
	}
	want := []string{
		"POST /api/v1/approvals/" + testApprovalID + "/reject",
		"POST /api/v1/approvals/" + testApprovalID + "/withdraw",
		"POST /api/v1/approvals/" + testApprovalID + "/retry",
		"POST /api/v1/approvals/batch",
	}
	if !reflect.DeepEqual(seen, want) {
		t.Fatalf("requests = %#v", seen)
	}
}

func TestApprovalIDIsValidatedBeforeSending(t *testing.T) {
	client, closeServer := testClient(t, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		t.Fatalf("unexpected request %s", r.URL)
	}))
	defer closeServer()

	if _, err := client.GetApproval(context.Background(), "../admin"); err == nil {
		t.Fatal("expected an error for a malformed approval ID")
	}
}
