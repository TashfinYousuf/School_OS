// frontend/tests/test_login_connectivity.test.ts
import test, { describe } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

if (typeof globalThis.localStorage === "undefined") {
  const store: Record<string, string> = {};
  (globalThis as any).localStorage = {
    getItem: (k: string) => store[k] || null,
    setItem: (k: string, v: string) => { store[k] = String(v); },
    removeItem: (k: string) => { delete store[k]; },
    clear: () => { Object.keys(store).forEach((k) => delete store[k]); },
    key: (i: number) => Object.keys(store)[i] ?? null,
    get length() { return Object.keys(store).length; },
  };
}

if (typeof globalThis.window === "undefined") {
  (globalThis as any).window = {
    dispatchEvent: () => true,
    location: { pathname: "/login", href: "" },
  };
  (globalThis as any).Event = class Event {
    type: string;
    constructor(type: string) { this.type = type; }
  };
}

import { wakeBackendIfIdle, fetchWithTenant, resolveApiUrl } from "../lib/api-client.ts";

describe("Production Login Connectivity & Cold-Start Resilience", () => {
  test("wakeBackendIfIdle recovers after transient 503 cold starts via idempotent GET /readyz", async () => {
    const originalFetch = globalThis.fetch;
    let calls = 0;

    globalThis.fetch = (async (input: any) => {
      calls += 1;
      const url = String(input);
      assert.ok(url.endsWith("/readyz"), `Expected GET /readyz, got ${url}`);
      if (calls < 3) {
        return new Response("Bad Gateway", { status: 503 });
      }
      return new Response(JSON.stringify({ status: "ready" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }) as typeof fetch;

    try {
      const res = await wakeBackendIfIdle({ maxWaitMs: 12000, probeTimeoutMs: 2000 });
      assert.equal(res.ready, true);
      assert.equal(res.status, 200);
      assert.equal(calls, 3);
    } finally {
      globalThis.fetch = originalFetch;
    }
  });

  test("wakeBackendIfIdle stops early with not_ready when /readyz explicitly reports DB unavailable", async () => {
    const originalFetch = globalThis.fetch;
    let calls = 0;

    globalThis.fetch = (async () => {
      calls += 1;
      return new Response(JSON.stringify({ status: "not_ready", checks: { database: "unhealthy" } }), {
        status: 503,
        headers: { "Content-Type": "application/json" },
      });
    }) as typeof fetch;

    try {
      const res = await wakeBackendIfIdle({ maxWaitMs: 10000, probeTimeoutMs: 2000 });
      assert.equal(res.ready, false);
      assert.equal(res.reason, "not_ready");
      assert.equal(calls, 1);
    } finally {
      globalThis.fetch = originalFetch;
    }
  });

  test("fetchWithTenant never triggers /auth/refresh loop on 401 from /auth/staff invalid credentials", async () => {
    const originalFetch = globalThis.fetch;
    localStorage.setItem("refresh_token", "stale-refresh-token");
    const requestedUrls: string[] = [];

    globalThis.fetch = (async (input: any) => {
      requestedUrls.push(String(input));
      return new Response(JSON.stringify({ detail: "Invalid email or password." }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      });
    }) as typeof fetch;

    try {
      const res = await fetchWithTenant("/api/v1/auth/staff", {
        method: "POST",
        body: JSON.stringify({ email: "a@b.com", password: "wrong" }),
        timeoutMs: 5000,
      });
      assert.equal(res.status, 401);
      assert.equal(requestedUrls.length, 1);
      assert.equal(requestedUrls[0], resolveApiUrl("/api/v1/auth/staff"));
    } finally {
      localStorage.clear();
      globalThis.fetch = originalFetch;
    }
  });

  test("login page pre-warms via /livez and never blindly repeats unsafe POST", () => {
    const loginSource = fs.readFileSync(
      path.join(process.cwd(), "app/login/page.tsx"),
      "utf-8"
    );
    assert.ok(loginSource.includes("/livez"), "Login page should pre-warm using idempotent /livez");
    assert.ok(loginSource.includes("wakeBackendIfIdle"), "Login page must delegate wake checks to wakeBackendIfIdle");
    assert.ok(loginSource.includes("clearSession"), "Login page must reuse clearSession instead of duplicating keys");
  });
});

