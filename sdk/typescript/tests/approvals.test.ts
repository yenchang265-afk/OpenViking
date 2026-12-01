// Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
// SPDX-License-Identifier: AGPL-3.0

import { describe, expect, it, vi } from "vitest";
import { OpenVikingClient, OpenVikingError } from "../src/index.js";

const ID = "0123456789abcdef0123456789abcdef";
const json = (status: number, payload: unknown) =>
  new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });

function setup(response: Response = json(200, { status: "ok", result: {} })) {
  const fetcher = vi.fn<typeof fetch>().mockResolvedValue(response);
  const client = new OpenVikingClient({
    baseUrl: "https://example.com",
    fetch: fetcher,
  });
  return { client, fetcher };
}

describe("approvals", () => {
  it("lists with only the given filters", async () => {
    const { client, fetcher } = setup();
    await client.listApprovals({ status: "pending", limit: 20 });
    const [url] = fetcher.mock.calls[0]!;
    expect(String(url)).toBe(
      "https://example.com/api/v1/approvals?status=pending&limit=20",
    );
  });

  it("approves with only the filled-in overrides", async () => {
    const { client, fetcher } = setup();
    await client.approveUpload(ID, { note: "ok", to: "" });
    const [url, init] = fetcher.mock.calls[0]!;
    expect(String(url)).toBe(
      `https://example.com/api/v1/approvals/${ID}/approve`,
    );
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual({ note: "ok" });
  });

  it("rejects, withdraws, retries and batches", async () => {
    const { client, fetcher } = setup();
    fetcher.mockImplementation(async () =>
      json(200, { status: "ok", result: {} }),
    );
    await client.rejectUpload(ID, "not ours");
    await client.withdrawUpload(ID);
    await client.retryApproval(ID);
    await client.decideApprovals([ID], "reject", "dup");
    const urls = fetcher.mock.calls.map(([url]) => String(url));
    expect(urls).toEqual([
      `https://example.com/api/v1/approvals/${ID}/reject`,
      `https://example.com/api/v1/approvals/${ID}/withdraw`,
      `https://example.com/api/v1/approvals/${ID}/retry`,
      "https://example.com/api/v1/approvals/batch",
    ]);
    expect(JSON.parse(String(fetcher.mock.calls[0]![1]?.body))).toEqual({
      note: "not ours",
    });
    expect(JSON.parse(String(fetcher.mock.calls[3]![1]?.body))).toEqual({
      ids: [ID],
      action: "reject",
      note: "dup",
    });
  });

  it("refuses malformed approval IDs before sending", () => {
    const { client, fetcher } = setup();
    expect(() => client.getApproval("../admin")).toThrow(TypeError);
    expect(fetcher).not.toHaveBeenCalled();
  });

  it("surfaces approval errors as OpenVikingError", async () => {
    const { client } = setup(
      json(409, {
        status: "error",
        error: { code: "APPROVAL_STATE_CONFLICT", message: "already decided" },
      }),
    );
    await expect(client.approveUpload(ID)).rejects.toMatchObject({
      code: "APPROVAL_STATE_CONFLICT",
    });
    await expect(client.approveUpload(ID)).rejects.toBeInstanceOf(
      OpenVikingError,
    );
  });
});
