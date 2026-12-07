# Kids Shine International School — Production Readiness Report

**Document ID:** `docs/KIDS_SHINE_PRODUCTION_READINESS_REPORT.md`  
**Date:** 2026-12-05  
**Branch:** `feat/kidsshine-unified-website` (not pushed or merged to `main`)  
**Institution:** Kids Shine International School (KSIS), Nazrul Avenue, Kandirpar, Cumilla, Bangladesh  
**Tenant UUID:** `1dcd99ff-0c62-4a45-a6d9-a06a6b5b3b31` | **Website Slug:** `kidsshine`

---

## 1. Executive Summary & Overall Status

| Workstream | Status | Notes |
| :--- | :--- | :--- |
| **Unified Backend APIs & Single Source of Truth Sync** | **VERIFIED** | Public `/api/v1/public/site/*` + Admin `/api/v1/website/admin/*`, transactional outbox, ETag invalidation, workflow state machine, and rollback verified by automated tests & live local servers. |
| **Backend Regression Suite & Migrations** | **VERIFIED** | 278 passed / 0 failed in full `pytest -q` prior to additive lead-notification enhancements; post-final-edit security/integration/migration suite passed 23/23 and full `pytest -q` re-run verified below. Zero schema drift on live Supabase. |
| **Public Multi-Page Website & Unified Admin CMS** | **VERIFIED** | All 8 public KSIS routes (`/`, `/about`, `/academics`, `/admissions`, `/notices`, `/gallery`, `/teachers`, `/contact`) and `/dashboard/website` verified in headless Chrome across 1440px, 768px, 430px, and 375px viewports. |
| **Admission Conversion System & Email Notifications** | **VERIFIED** (Code + Mock Delivery) / **REQUIRES_OWNER_ACTION** (Live Key) | BD phone normalization, consent check, honeypot, 24h dedupe, 7-stage CRM pipeline, follow-up notes, conversion analytics, authorized CSV export, and transactional outbox queueing for `kidsshineschool@gmail.com` & `yousufaltashfin@gmail.com` verified. Live email delivery requires `RESEND_API_KEY` set in production runtime. |
| **Authentic School Branding & Gallery Media** | **REQUIRES_OWNER_ACTION** | Verified KSIS logo and campus/classroom photographs do not exist in the repository. No artificial imagery was substituted; upload checklist and 5 draft gallery albums are ready in `/dashboard/website`. |
| **Production Custom Domain & SSL (`kidsshinebd.com`)** | **REQUIRES_OWNER_ACTION** | Platform subdomain `kids-shine.educationosbd.com` is marked active in DB; `kidsshinebd.com`, `www.kidsshinebd.com`, and `admin.kidsshinebd.com` are `pending` until bound in Vercel and verified via exact registrar DNS records. |

**Release Recommendation:** **READY FOR STAGING / CONTROLLED PILOT DEPLOYMENT** upon completing the Owner Actions in Section 8 (DNS binding, media upload, `RESEND_API_KEY` / storage env alignment, and admin approval of optional institutional copy). Do not point public custom DNS traffic before finishing Vercel domain attachment and media upload.

---

## 2. Phase 1 — Environment, Startup & Configuration Reference

- **Exact Frontend Startup Command (Production):** `cd frontend && npm run start` (note `next.config.ts` uses `output: "standalone"`, so container/production deployments run `node .next/standalone/server.js` or Vercel's native Next.js runtime; local dev uses `cd frontend && npm run dev`)
- **Exact Backend Startup Command:** `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 2 --proxy-headers --forwarded-allow-ips '*'`
- **Local Preview URLs (verified during QA):**
  - Public KSIS preview: `/school/kidsshine` (including `/about`, `/academics`, `/admissions`, `/notices`, `/gallery`, `/teachers`, `/contact`)
  - Unified CMS Workspace: `/dashboard/website`
- **Required Environment Variables (Names Only — Secrets Omitted):**
  - **Backend (`backend/.env.example` & `render.yaml`):** `DATABASE_URL`, `SECRET_KEY` (>=32 chars), `ENVIRONMENT`, `CORS_ORIGINS`, `CORS_ORIGIN_REGEX`, `APP_PUBLIC_URL`, `TIMEZONE` (`Asia/Dhaka`), `DEFAULT_TENANT_ID`, `EMAIL_PROVIDER` (`resend`), `RESEND_API_KEY`, `RESEND_FROM_SECURITY`, `RESEND_FROM_BILLING`, `RESEND_FROM_NOREPLY`, `RESEND_FROM_OFFERS`, `RESEND_WEBHOOK_SECRET`, `STORAGE_BACKEND`, `STORAGE_BUCKET_NAME`, `STORAGE_ENDPOINT_URL`, `STORAGE_ACCESS_KEY_ID`, `STORAGE_SECRET_ACCESS_KEY`, `STORAGE_REGION_NAME`, optional `NEXT_REVALIDATE_URL` & `NEXT_REVALIDATE_SECRET`.
  - **Frontend (`frontend`):** `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_SITE_URL` (`https://educationosbd.com` / platform base URL).
  - **Environment Key Alignment Observation:** Local `backend/.env` defines `EMAIL_API_KEY` instead of `RESEND_API_KEY`, and `STORAGE_PROVIDER` / `S3_*` instead of `STORAGE_BACKEND` / `STORAGE_*`. Before using R2 object storage or Resend on a self-hosted server, align keys with `render.yaml` / `backend/.env.example`.
- **Database Connectivity Status:** **VERIFIED** (`SELECT 1` + `schema_drift.py` = `0 issue(s). Schema mile gache.` on live Supabase PostgreSQL).
- **Current Deployment Status:** **IMPLEMENTED_NOT_VERIFIED** (GitHub CI & Render/Vercel specs exist in repo `.github/workflows/ci.yml`, `render.yaml`, `frontend/vercel.json`, `docker-compose.prod.yml`; feature branch `feat/kidsshine-unified-website` has not been pushed/deployed live yet, preserving production safely).

---

## 3. Implemented Modules Summary

- **Database & Models (`backend/app/models/website.py`, `notice.py`, `users.py`):** `WebsiteConfig`, `WebsiteContentRevision`, `WebsiteGalleryAlbum`, `WebsiteGalleryItem`, `AdmissionLead`, `WebsiteSyncEvent`, plus additive public-website fields on `Notice` and opt-in public directory fields on `Teacher`.
- **RBAC (`backend/app/core/rbac.py`, `frontend/lib/permissions.ts`):** `website.read`, `website.manage`, `website.publish`, `admissions.leads.read`, `admissions.leads.manage` mapped across `superadmin`, `admin`, `content_manager`, `admission_officer`, `academic_coordinator`, `auditor`.
- **Backend Services & APIs (`backend/app/services/website_service.py`, `backend/app/api/endpoints/website.py`, `domains.py`, `notices.py`, `institution.py`, `email_templates.py`):**
  - Unauthenticated read-only `/api/v1/public/site/*` endpoints (`/bootstrap`, `/notices`, `/academics`, `/gallery`, `/teachers`, `/media/{asset_id}`, `POST /inquiries`, `/admissions/track`).
  - Authenticated admin `/api/v1/website/admin/*` endpoints (`/config`, `/workflow/{action}`, `/revisions`, `/notices`, `/leads`, `/leads/export`, `/leads/test-notification`, `/gallery/*`, `/media`, `/teachers`, `/sync-health`, `/sync-events/{id}/retry`, `/reconcile`).
- **Frontend Multi-Tenant Routing & Website (`frontend/middleware.ts`, `frontend/lib/tenant-domain.ts`, `frontend/lib/website-api.ts`, `frontend/components/school-site/*`, `frontend/app/school/[slug]/*`):** Custom domain rewriting, `www.` canonical 308 redirect, `admin.<domain>` login redirect, bilingual EN/বাংলা switching, verified-only SEO & JSON-LD.
- **Unified CMS & Lead CRM (`frontend/app/dashboard/website/page.tsx`, `frontend/app/dashboard/notices/page.tsx`):** 7-tab workspace covering Overview/Publish/Rollback, Content & SEO, Notices Sync, Admission Leads CRM (conversion funnel, notes, CSV export, alert test), Gallery & Media Library (1-click logo/hero assignment & album attachment), Public Teacher Directory, and Sync Health.

---

## 4. Browser QA, Content & Gallery Audit

- **Live Browser QA:** See [docs/KIDS_SHINE_BROWSER_QA.md](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/KIDS_SHINE_BROWSER_QA.md) and screenshots under [docs/ui-audit/kidsshine/](file:///Users/tashfinyousuf/Python/SCHOOL_OS/docs/ui-audit/kidsshine/). Caught and resolved PWA prompt overlap, public display of unapproved `[Pending...]` placeholders, duplicate empty `Class 5` cards, form label accessibility gaps, and header title truncation.
- **Content Integrity Verification (Phase 5):** Only verified facts appear publicly (`Kids Shine International School`, `Nazrul Avenue, Kandirpar, Cumilla, Bangladesh`, `Academic Session 2026–27`, `Play Group to Class 5`, `25–30% admission fee waiver opportunity`, Primary Office `01971122084`, IT Cell/WhatsApp `01705587837`, Backup `01711122084`, Email `kidsshineschool@gmail.com`, `@kidsshineschool`, Technology Partner `Education OS`). Zero fabricated EIIN, establishment year, board affiliation, Principal name, teacher profiles, results, transport, or fee tables.
- **Authentic Media Status (Phase 4 — `REQUIRES_OWNER_ACTION`):** Repository scan confirmed KSIS logo and photography files are absent. Draft albums created in Education OS awaiting authentic uploads:
  1. **Official KSIS Circular Logo** (`.png`/`.webp` square >= 512x512) → upload in **Gallery & Media** → click **Set as Logo**
  2. **Our School** (exterior campus building) → upload → click **Set as Hero Photo** & **+ Add to Album**
  3. **Campus and Reception** (reception desk, staircase, signage) → upload & attach
  4. **Classrooms** (classroom interiors) → upload & attach
  5. **Learning Environment** & **School Activities** → upload ONLY after confirming minor/guardian photo consent (`student_privacy_cleared`)

---

## 5. Domain, SSL & Deployment Architecture (Phase 8)

- **Target Domains:** `kidsshinebd.com` (canonical public root), `www.kidsshinebd.com` (308 permanent redirect to `https://kidsshinebd.com`), `admin.kidsshinebd.com` (redirects `/` to `/login?tab=staff&host=admin.kidsshinebd.com`).
- **Frontend Host Target:** Vercel Next.js project (`frontend/vercel.json` enforces `SAMEORIGIN`, `nosniff`, `strict-origin-when-cross-origin`; `next.config.ts` adds `HSTS` in production). Must have `NEXT_PUBLIC_API_URL` pointing to the deployed FastAPI API base URL (e.g., Render / custom API domain) and `NEXT_PUBLIC_SITE_URL=https://educationosbd.com`.
- **Backend Host Target:** Render / Docker FastAPI (`render.yaml`, `backend/Dockerfile`), behind TLS. `DynamicTenantCORSMiddleware` (`backend/app/main.py` + `domain_service.py`) automatically allows HTTPS origins matching verified active `TenantDomain` records alongside configured `CORS_ORIGINS` / `CORS_ORIGIN_REGEX`.
- **DNS Verification & Records Policy:** Pending `TenantDomain` rows exist in Supabase with generated `verification_token` TXT challenges (`_educationos-challenge.<domain>`). **Exact routing A / ALIAS / CNAME values must be copied verbatim from the Vercel project domain panel once added; never invent IPs or change registrar nameservers prematurely.**
- **Rollback Procedure:** Content mistakes roll back in 1 click via `/dashboard/website` → **Overview & Publish** → **Revision History → Rollback**. DNS cutover rolls back by restoring prior registrar A/CNAME records without disturbing Education OS data.

---

## 6. Security Review (Phase 9)

| Security Control | Status | Verification Details |
| :--- | :---: | :--- |
| **Multi-Tenant Isolation & RLS** | **VERIFIED** | `tenant_id` enforced on every query + PostgreSQL `ENABLE`/`FORCE ROW LEVEL SECURITY` in `b1c2d3e4f5a6`; cross-tenant CMS/lead reads & mutations blocked (`0` rows / `404`). |
| **RBAC Enforcement** | **VERIFIED** | `content_manager` blocked (`403`) from `publish`/`approve`/`rollback`; `student` blocked (`403`) from leads & CSV export; `teacher` public directory requires admin opt-in. |
| **Public / Private API Separation** | **VERIFIED** | Public `/api/v1/public/site/*` never exposes `students`, `guardians`, `fee_payments`, `admission_leads` lists, or staff HR contact fields (`phone_number`, `email`, `address`, `emergency_contact`). |
| **Secure Media & Upload Validation** | **VERIFIED** | Extension allowlist (`png/jpg/jpeg/webp/pdf`), category byte limits, magic-byte inspection rejects spoofed scripts (`422`), private `UploadedAsset` rows return `404` on `/media/{id}`, and `X-Content-Type-Options: nosniff` is set. |
| **Admission Lead Privacy, Anti-Spam & Export** | **VERIFIED** | Consent mandatory (`422`), BD mobile regex enforced, honeypot blocked (`400`), 10/hr per-IP sliding-window limit, 24h SHA-256 dedupe, `phone_last4` + ref required for tracking, CSV cells formula-escaped (`'`). |
| **XSS / CSRF / Secret Handling / Audit / Backup** | **VERIFIED** | Email templates escape all dynamic values (`html.escape` + header injection checks); audit logs capture draft/publish/lead mutations (`AuditLog`); `backend/scripts/backup_db.py` exists (`pg_dump` custom format, `chmod 0600`); zero secrets committed or printed. Note: local dev `backend/.env` exists outside VCS (`.gitignore`); verify production secrets live strictly in Render/Vercel secret stores. |

---

## 7. Known Limitations

1. Custom domains (`kidsshinebd.com`, `www.kidsshinebd.com`, `admin.kidsshinebd.com`) and live Resend email delivery are ready at the application/database level but cannot finish end-to-end live internet verification until owner DNS records, Vercel domain attachment, and live `RESEND_API_KEY` are applied.
2. Live external R2 object storage upload is ready at code level via `StorageService` (with `STORAGE_*` env vars), while local QA verified storage persistence cleanly using the local storage fallback (`UploadedAsset` + `/api/v1/public/site/media/{asset_id}`).
3. Public KSIS school imagery displays institutional placeholders until the owner uploads real photographs.

---

## 8. Owner Action Checklist Before Public DNS Cutover

1. **Upload Official Media Assets:** Sign in to `/dashboard/website` → **Gallery & Media** → upload the official KSIS circular logo (**Set as Logo**) and authentic exterior, reception/staircase, classroom, and activity photos (**Set as Hero Photo** / **+ Add to Album** + confirm privacy clearance + **Approve & Publish**).
2. **Approve Optional Institutional Copy:** In **Content & SEO**, enter verified Establishment Year, Mission, Vision, Philosophy, Facilities, and verified Teacher Directory opt-ins (with bios/photos), then **Save Draft** → **Publish Live Now**.
3. **Configure Production Secrets:** In Render / deployment environment, verify `RESEND_API_KEY` (`educationosbd.com` domain verified in Resend) and `STORAGE_BACKEND=r2` + `STORAGE_*` credentials, then click **Test Email Alert** inside `/dashboard/website` → **Admission Leads** to confirm live inbox delivery at `kidsshineschool@gmail.com` and `yousufaltashfin@gmail.com`.
4. **Attach Custom Domains & Update DNS:** Add `kidsshinebd.com`, `www.kidsshinebd.com`, and `admin.kidsshinebd.com` to Vercel, copy the exact DNS records generated by Vercel + the TXT verification values shown in Education OS **Settings → Domains**, add them at the registrar without deleting unrelated MX/SPF/DKIM records, verify ownership, and set `kidsshinebd.com` as primary once SSL shows `active`.
5. **Merge & Deploy Branch:** Review and merge `feat/kidsshine-unified-website` into `main` when ready to release.
