// @vitest-environment jsdom

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import type { AllowanceBill } from "./api";

const bill: AllowanceBill = {
  id: 7,
  student_name: "Ada",
  period_start: "2026-04-13",
  period_end: "2026-04-19",
  earned_amount: 1,
  adjustment: 0,
  total_due: 1,
  paid: false,
  paid_at: null,
  created_at: "2026-04-13T00:00:00",
  transactions: [],
};

beforeEach(() => {
  localStorage.setItem("admin_token", "saved-test-token");
  localStorage.setItem("admin_username", "operator");
});

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.unstubAllGlobals();
});

describe("Given an admin session saved on this browser", () => {
  it("When the token is verified and the admin pays a bill, then the authorized bill list refreshes", async () => {
    let currentBill = bill;
    const fetchMock = vi.fn<typeof fetch>(async (input, options) => {
      expect(new Headers(options?.headers).get("Authorization")).toBe("Bearer saved-test-token");
      const path = new URL(String(input)).pathname;
      if (path === "/api/admin/verify") {
        return Response.json({ authenticated: true, username: "operator" });
      }
      if (path === "/api/admin/allowance") {
        return Response.json({ total_allowance: 1, total_tests: 1, students: [] });
      }
      if (path === "/api/admin/bills") {
        return Response.json({
          bills: [currentBill],
          total_paid: currentBill.paid ? 1 : 0,
          total_unpaid: currentBill.paid ? 0 : 1,
        });
      }
      if (path === "/api/admin/bills/7/pay" && options?.method === "POST") {
        currentBill = { ...bill, paid: true, paid_at: "2026-04-15T12:00:00" };
        return Response.json(currentBill);
      }
      throw new Error(`Unexpected request: ${path}`);
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    fireEvent.click(screen.getByRole("button", { name: "Admin" }));
    expect(await screen.findByRole("heading", { name: "Allowance Dashboard" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Weekly Bills" }));
    fireEvent.click(await screen.findByRole("button", { name: "Pay" }));

    expect(await screen.findByRole("button", { name: "Undo" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Pay" })).toBeNull();
    expect(fetchMock.mock.calls.map(([input]) => new URL(String(input)).pathname)).toEqual([
      "/api/admin/verify", "/api/admin/allowance", "/api/admin/bills", "/api/admin/bills/7/pay", "/api/admin/bills",
    ]);
    expect(localStorage.getItem("admin_token")).toBe("saved-test-token");
  });

  it("When verification rejects an expired token, then the stored session is cleared and the admin can sign in again", async () => {
    const fetchMock = vi.fn<typeof fetch>(async (input, options) => {
      const path = new URL(String(input)).pathname;
      if (path === "/api/admin/verify") {
        return Response.json({ detail: "Invalid or expired token" }, { status: 401 });
      }
      if (path === "/api/admin/status") return Response.json({ admin_exists: true });
      if (path === "/api/admin/login" && options?.method === "POST") {
        expect(JSON.parse(String(options.body))).toEqual({ username: "operator", password: "test-password" });
        return Response.json({ access_token: "new-test-token", username: "operator" });
      }
      if (path === "/api/admin/allowance") {
        expect(new Headers(options?.headers).get("Authorization")).toBe("Bearer new-test-token");
        return Response.json({ total_allowance: 0, total_tests: 0, students: [] });
      }
      throw new Error(`Unexpected request: ${path}`);
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);
    await waitFor(() => expect(localStorage.getItem("admin_token")).toBeNull());
    expect(localStorage.getItem("admin_username")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Admin" }));
    expect(await screen.findByRole("heading", { name: "Admin Login" })).toBeTruthy();
    fireEvent.change(screen.getByPlaceholderText("Enter username"), { target: { value: "operator" } });
    fireEvent.change(screen.getByPlaceholderText("Enter password"), { target: { value: "test-password" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    expect(await screen.findByRole("heading", { name: "Allowance Dashboard" })).toBeTruthy();
    expect(localStorage.getItem("admin_token")).toBe("new-test-token");
  });
});
