import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import {
  buildSchoolHref,
  buildWhatsAppHref,
  fetchPublicBootstrap,
  fetchPublicBootstrapForMetadata,
  isValidBangladeshiPhone,
  PublicSiteFetchError,
  resolvePublicMediaUrl,
  sanitizeHexColor,
  sanitizeSafeHttpUrl,
} from "../lib/website-api.ts";

describe("Institutional Website & Unified CMS Frontend Suite", () => {
  it("validates Bangladeshi mobile phone formats accurately", () => {
    assert.equal(isValidBangladeshiPhone("01971122084"), true);
    assert.equal(isValidBangladeshiPhone("01705587837"), true);
    assert.equal(isValidBangladeshiPhone("+8801711122084"), true);
    assert.equal(isValidBangladeshiPhone("8801812345678"), true);
    assert.equal(isValidBangladeshiPhone("01234567890"), false);
    assert.equal(isValidBangladeshiPhone("12345"), false);
    assert.equal(isValidBangladeshiPhone(""), false);
  });

  it("constructs canonical WhatsApp deep links with Bangladesh country code", () => {
    assert.equal(buildWhatsAppHref("01857332071"), "https://wa.me/8801857332071");
    assert.equal(
      buildWhatsAppHref("+8801857332071", "Hello"),
      "https://wa.me/8801857332071?text=Hello"
    );
    assert.equal(buildWhatsAppHref(""), null);
  });

  it("resolves public media asset URLs safely with tenant slug and preview token", () => {
    const resolved = resolvePublicMediaUrl("/api/v1/public/site/media/abc-123", "alpha-school", "signed-jwt");
    assert.ok(resolved && resolved.includes("/api/v1/public/site/media/abc-123"));
    assert.ok(resolved && resolved.includes("slug=alpha-school"));
    assert.ok(resolved && resolved.includes("preview_token=signed-jwt"));
    assert.equal(resolvePublicMediaUrl("https://cdn.example.com/logo.png"), "https://cdn.example.com/logo.png");
    assert.equal(resolvePublicMediaUrl(""), null);

    assert.equal(buildSchoolHref("/school/alpha-school", "/fee-structure"), "/school/alpha-school/fee-structure");
    assert.equal(buildSchoolHref("", "/fee-structure"), "/fee-structure");
    assert.equal(buildSchoolHref("", "/"), "/");
    assert.equal(buildSchoolHref("/school/alpha-school", "/events", "tok-1"), "/school/alpha-school/events?preview_token=tok-1");
  });

  it("sanitizes CMS theme hex colors and external URLs against XSS/CSS injection", () => {
    assert.equal(sanitizeHexColor("#0B1F3A", "#000000"), "#0B1F3A");
    assert.equal(sanitizeHexColor("red; background:url(x)", "#0B1F3A"), "#0B1F3A");
    assert.equal(sanitizeSafeHttpUrl("https://facebook.com/kidsshine"), "https://facebook.com/kidsshine");
    assert.equal(sanitizeSafeHttpUrl("javascript:alert(1)"), null);
    assert.equal(sanitizeSafeHttpUrl("data:text/html,<script>"), null);
    assert.equal(sanitizeSafeHttpUrl("http://maps.example.com", { httpsOnly: true }), null);
  });

  it("contains all required SSR institutional website routes and unified admin dashboard", () => {
    const root = path.resolve(process.cwd());
    const requiredRoutes = [
      "app/school/error.tsx",
      "app/school/[slug]/error.tsx",
      "app/school/[slug]/layout.tsx",
      "app/school/[slug]/page.tsx",
      "app/school/[slug]/about/page.tsx",
      "app/school/[slug]/mission-vision/page.tsx",
      "app/school/[slug]/principal-message/page.tsx",
      "app/school/[slug]/administration/page.tsx",
      "app/school/[slug]/academics/page.tsx",
      "app/school/[slug]/programs/page.tsx",
      "app/school/[slug]/fee-structure/page.tsx",
      "app/school/[slug]/class-routine/page.tsx",
      "app/school/[slug]/exam-schedule/page.tsx",
      "app/school/[slug]/marks-distribution/page.tsx",
      "app/school/[slug]/events/page.tsx",
      "app/school/[slug]/parent-portal/page.tsx",
      "app/school/[slug]/admissions/page.tsx",
      "app/school/[slug]/notices/page.tsx",
      "app/school/[slug]/gallery/page.tsx",
      "app/school/[slug]/teachers/page.tsx",
      "app/school/[slug]/contact/page.tsx",
      "app/dashboard/website/page.tsx",
    ];
    for (const rel of requiredRoutes) {
      assert.equal(
        fs.existsSync(path.join(root, rel)),
        true,
        `Missing required institutional website route: ${rel}`
      );
    }

    const schoolMetaSrc = fs.readFileSync(path.join(root, "lib/school-metadata.ts"), "utf-8");
    for (const subpath of [
      "/about", "/mission-vision", "/principal-message", "/administration",
      "/academics", "/programs", "/fee-structure", "/class-routine",
      "/exam-schedule", "/marks-distribution", "/events", "/parent-portal",
      "/admissions", "/notices", "/gallery", "/teachers", "/contact",
    ]) {
      assert.ok(schoolMetaSrc.includes(`"${subpath}"`), `Missing SEO definition for ${subpath}`);
    }
  });

  it("distinguishes genuine unknown-slug 404 from upstream route, server, and network failures", async () => {
    const originalFetch = globalThis.fetch;
    const originalConsoleError = console.error;
    console.error = () => {};

    try {
      globalThis.fetch = (async () =>
        new Response(JSON.stringify({ detail: "Institutional website not found." }), {
          status: 404,
          headers: { "Content-Type": "application/json" },
        })) as typeof fetch;
      assert.equal(await fetchPublicBootstrap("unknown-school"), null);

      globalThis.fetch = (async () =>
        new Response(JSON.stringify({ detail: "This institutional website is not currently published." }), {
          status: 404,
          headers: { "Content-Type": "application/json" },
        })) as typeof fetch;
      assert.equal(await fetchPublicBootstrap("unpublished-school"), null);

      globalThis.fetch = (async () =>
        new Response(JSON.stringify({ detail: "Invalid or expired website preview token." }), {
          status: 403,
          headers: { "Content-Type": "application/json" },
        })) as typeof fetch;
      assert.equal(await fetchPublicBootstrap("kidsshine", "bad-preview-token"), null);

      globalThis.fetch = (async () =>
        new Response(JSON.stringify({ detail: "Not Found" }), {
          status: 404,
          headers: { "Content-Type": "application/json" },
        })) as typeof fetch;
      await assert.rejects(
        () => fetchPublicBootstrap("kidsshine"),
        (err: unknown) =>
          err instanceof PublicSiteFetchError &&
          err.status === 502 &&
          err.code === "UPSTREAM_ROUTE_MISSING"
      );

      globalThis.fetch = (async () =>
        new Response(JSON.stringify({ detail: "Service Unavailable" }), {
          status: 503,
          headers: { "Content-Type": "application/json" },
        })) as typeof fetch;
      await assert.rejects(
        () => fetchPublicBootstrap("kidsshine"),
        (err: unknown) =>
          err instanceof PublicSiteFetchError &&
          err.status === 503 &&
          err.code === "UPSTREAM_HTTP_ERROR"
      );

      globalThis.fetch = (async () => {
        throw new TypeError("fetch failed");
      }) as typeof fetch;
      await assert.rejects(
        () => fetchPublicBootstrap("kidsshine"),
        (err: unknown) =>
          err instanceof PublicSiteFetchError &&
          err.status === 503 &&
          err.code === "UPSTREAM_UNREACHABLE"
      );
      assert.equal(await fetchPublicBootstrapForMetadata("kidsshine"), null);

      globalThis.fetch = (async () =>
        new Response("<html>not json</html>", {
          status: 200,
          headers: { "Content-Type": "text/html" },
        })) as typeof fetch;
      await assert.rejects(
        () => fetchPublicBootstrap("kidsshine"),
        (err: unknown) =>
          err instanceof PublicSiteFetchError &&
          err.status === 502 &&
          err.code === "UPSTREAM_INVALID_JSON"
      );
    } finally {
      globalThis.fetch = originalFetch;
      console.error = originalConsoleError;
    }
  });
});
