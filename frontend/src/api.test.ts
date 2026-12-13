import { afterEach, describe, expect, it, vi } from "vitest";
import { adjustBill, getBills, getSpellingTtsUrl, getStudentAllowance } from "./api";

afterEach(() => vi.unstubAllGlobals());

describe("Given an authenticated admin using the billing API", () => {
  it("When filtering bills, then it sends the bearer header and encodes the filters", async () => {
    const summary = { bills: [], total_paid: 0, total_unpaid: 0 };
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(Response.json(summary));
    vi.stubGlobal("fetch", fetchMock);

    await expect(getBills("test-token", "Ada & Sam", "2026-04-13", "2026-04-19")).resolves.toEqual(summary);

    const [requested, options] = fetchMock.mock.calls[0];
    const url = new URL(String(requested));
    expect(url.pathname).toBe("/api/admin/bills");
    expect(url.searchParams.get("student_name")).toBe("Ada & Sam");
    expect(url.searchParams.get("period_start")).toBe("2026-04-13");
    expect(url.searchParams.get("period_end")).toBe("2026-04-19");
    expect(new Headers(options?.headers).get("Authorization")).toBe("Bearer test-token");
  });

  it.each([
    ["a JSON validation error", Response.json({ detail: "Adjustment would make total negative" }, { status: 400 }), "Adjustment would make total negative"],
    ["a non-JSON error", new Response("Unavailable", { status: 503 }), "Adjustment failed"],
  ])("When an adjustment is rejected with %s, then it exposes an actionable error", async (_kind, response, message) => {
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(response);
    vi.stubGlobal("fetch", fetchMock);

    await expect(adjustBill("test-token", 7, -2, "Correction")).rejects.toThrow(message);

    const [requested, options] = fetchMock.mock.calls[0];
    expect(new URL(String(requested)).pathname).toBe("/api/admin/bills/7/adjust");
    expect(options?.method).toBe("POST");
    expect(new Headers(options?.headers).get("Authorization")).toBe("Bearer test-token");
    expect(new Headers(options?.headers).get("Content-Type")).toBe("application/json");
    expect(JSON.parse(String(options?.body))).toEqual({ amount: -2, note: "Correction" });
  });
});

describe("Given a student name or spelling word with reserved URL characters", () => {
  it("When building public URLs, then it encodes each path segment without adding an auth header", async () => {
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(Response.json({ total_allowance: 0 }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(getStudentAllowance("Zoë & Sam?")).resolves.toEqual({ total_allowance: 0 });

    const [requested, options] = fetchMock.mock.calls[0];
    expect(new URL(String(requested)).pathname).toBe("/api/student/allowance/Zo%C3%AB%20%26%20Sam%3F");
    expect(new Headers(options?.headers).has("Authorization")).toBe(false);
    expect(new URL(getSpellingTtsUrl("ice cream?")).pathname).toBe("/api/spelling/tts/ice%20cream%3F");
  });
});
