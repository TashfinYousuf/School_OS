# Multi-Tenant Domain Architecture Forensic Audit

**Audit Date:** 2026-11-30 (Asia/Dhaka)  
**Target Hostnames:** `educationosbd.com`, `ksis.educationosbd.com`, `portal.kidsshinebd.com`, `kidsshinebd.com` (and `kids-shine.educationosbd.com`).

---

## 1. Classification Matrix

| Capability | Classification | Code / Config Reference | Current Status |
| :--- | :--- | :--- | :--- |
| **Domain Registry Model & Migration (`tenant_domains`)** | **Implemented Locally — UNAPPLIED TO SUPABASE** | `models/domain.py`, `alembic/versions/a9b0c1d2e3f4_add_tenant_domains_table.py` | Validated in SQLite & PG `--sql`; awaiting owner approval to run `alembic upgrade head` on Supabase |
| **DNS TXT / CNAME Ownership & Anti-Takeover Service** | Implemented & Unit-Tested | `services/domain_service.py`, `endpoints/domains.py` | Mocked DNS/TLS in `test_multi_tenant_domains.py`; duplicate/expired-claim takeover tested |
| **SSL Certificate Lifecycle Verification** | Implemented (Truthful TLS Probe Only — No Auto-Provisioning) | `domain_service.py:269-286` (`default_tls_checker`) | Probes port 443; **no Vercel Domains API / Cloudflare Custom Hostnames API automation exists** |
| **Next.js Wildcard & Custom Domain Routing (`middleware.ts`)** | Implemented Locally — **Not Deployed** | `frontend/middleware.ts`, `lib/tenant-domain.ts`, `app/portal/page.tsx`, `app/domain-not-found/page.tsx` | Tested locally via `node --test` + `tsc`; 1 cold-start fail-open caveat noted below |
| **Dynamic CORS (`DynamicTenantCORSMiddleware`)** | Implemented Locally — **Blocked Until Migration Applies** | `backend/app/main.py:194-210` | Returns empty dynamic set gracefully when `tenant_domains` table does not yet exist in PG |
| **School Admin Custom Domain UI** | Implemented Locally (Query-tab bug fixed in workspace) | `components/settings/DomainManagementPanel.tsx`, `dashboard/settings/page.tsx:345` | Fixed missing `"domains"` in `?tab=` allowlist |
| **Target: `educationosbd.com` / `www.educationosbd.com`** | Implemented & Live (Platform SaaS) | `config.py`, `main.py`, `render.yaml`, `tenant-domain.ts` | Live; leftover `.app` fallback strings exist in `seo.ts`/`robots.ts`/`sitemap.ts`/`billing.py` |
| **Target: `ksis.educationosbd.com`** | **Not Configured (`kids-shine.educationosbd.com` seeded instead)** | `a9b0c1d2e3f4:130`, `domain_service.py:372` | Migration seeds `kids-shine.educationosbd.com`; service enforces 1 subdomain row per tenant |
| **Target: `kidsshinebd.com` & `portal.kidsshinebd.com`** | **Not Provisioned Yet** | Registered on demand via `POST /api/v1/domains/custom` | Must be added, TXT-verified, mapped via CNAME, and added to Vercel Domains manually |

---

## 2. Architecture, Security & Operational Gaps

1. **[CRITICAL DEPLOYMENT BLOCKER] Local-Only Migration & Code Not Deployed:** `tenant_domains` table, `/api/v1/domains/*` router, `middleware.ts`, and `/portal` exist **only** in the uncommitted workspace and `alembic upgrade head` has NOT run on Supabase (correctly held per no-unapproved-DDL rule).
2. **[HIGH] No Automated Vercel / Cloudflare Edge Provisioning:** Registering and verifying DNS TXT for `kidsshinebd.com` or `portal.kidsshinebd.com` updates EducationOS Postgres, **but Vercel/Cloudflare still must have the hostname added on their edge before TLS/routing works externally**. Also, Cloudflare proxied CNAMEs trigger CNAME flattening (`A` lookup matches any IP in `routing_ok` at `domain_service.py:596`, risking false `"active"` status before DNS actually points to EducationOS).
3. **[HIGH] Render Cold-Start Middleware Timeout (`middleware.ts:47, 60-62`):** `resolvePublicDomain(hostname, 4000)` times out after 4s; if Render free tier hibernates (`30-50s` cold start), `middleware.ts` passes through (`NextResponse.next()`), temporarily rendering the EducationOS SaaS landing page at `/` instead of KSIS's `/portal`.
4. **[MEDIUM] Target Domain Naming Alignment (`ksis` vs `kids-shine`, `portal.kidsshinebd.com`):**
   - Owner selected `kids-shine.educationosbd.com` for KSIS; if `ksis.educationosbd.com` is also desired as a redirect alias, `TenantDomain` currently allows 1 `platform_subdomain` per tenant (`register_platform_subdomain` replaces the existing slug).
   - `portal.kidsshinebd.com` and `kidsshinebd.com` must each be added explicitly as separate `custom_domain` entries (wildcards rejected) after deploying + applying `a9b0c1d2e3f4`.
5. **[MEDIUM] Legacy `Tenants.domain` vs `tenant_domains`:** Existing tenants created via `register-school` or `/tenants/` still only populate `tenants.domain` (used as `school_code`) and do not automatically receive a `<slug>.educationosbd.com` row in `tenant_domains`.

### Host-Header & Auth Separation Verification
- Verified both in code (`backend/app/api/deps.py:63-73`) and in automated test (`test_multi_tenant_domains.py:269-273`): sending `Host: www.kidsshinebd.com` + forged `X-Tenant-ID` without a valid JWT returns `401 Unauthorized`; cross-tenant `X-Tenant-ID` tampering by non-superadmin returns `403 Forbidden`.

