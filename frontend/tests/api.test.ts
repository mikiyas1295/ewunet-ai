import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, setCsrf } from "@/lib/api";

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
let calls: { url: string; init?: RequestInit }[] = [];

function mockFetch(routes: Record<string, () => Response>) {
  calls = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, init });
    const key = Object.keys(routes).find((k) => `${(init?.method || "GET").toUpperCase()} ${url}` === k);
    if (!key) throw new Error(`unexpected request ${(init?.method || "GET")} ${url}`);
    return routes[key]();
  }));
}
beforeEach(() => setCsrf(null));
afterEach(() => vi.unstubAllGlobals());

describe("api client", () => {
  it("sends the CSRF token on state-changing requests after login", async () => {
    mockFetch({ "POST /api/v1/auth/login": () => json({ user: { id: "1" }, csrf_token: "tok123" }), "POST /api/v1/auth/logout": () => new Response(null, { status: 204 }) });
    await api.login("a@example.com", "pw");
    await api.logout();
    const logout = calls.find((c) => c.url.endsWith("/logout"))!;
    expect(new Headers(logout.init?.headers).get("X-CSRF-Token")).toBe("tok123");
  });
  it("does not send a CSRF header on GET", async () => {
    mockFetch({ "GET /api/v1/users/me": () => json({ id: "1" }) });
    await api.me();
    expect(new Headers(calls[0].init?.headers).get("X-CSRF-Token")).toBeNull();
  });
  it("always includes the session cookie", async () => {
    mockFetch({ "GET /api/v1/users/me": () => json({ id: "1" }) });
    await api.me();
    expect(calls[0].init?.credentials).toBe("include");
  });
  it("turns the backend error format into an ApiError", async () => {
    mockFetch({ "GET /api/v1/analyses/x": () => json({ error: { code: "not_found", message: "Analysis not found." } }, 404) });
    await expect(api.analysis("x")).rejects.toMatchObject({ status: 404, code: "not_found", message: "Analysis not found." });
    await expect(api.analysis("x")).rejects.toBeInstanceOf(ApiError);
  });
  it("sends the provider with a receipt upload", async () => {
    setCsrf("t");
    mockFetch({ "POST /api/v1/receipts/analyze": () => json({ id: "1" }, 202) });
    await api.uploadReceipt(new File([new Uint8Array([1])], "r.png", { type: "image/png" }), "telebirr");
    const body = calls[0].init?.body as FormData;
    expect(body.get("provider")).toBe("telebirr");
  });
});
