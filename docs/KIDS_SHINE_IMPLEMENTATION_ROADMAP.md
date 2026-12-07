# Kids Shine International School — Implementation Roadmap

**Document ID:** `docs/KIDS_SHINE_IMPLEMENTATION_ROADMAP.md`  
**Date:** 2026-12-05  
**Branch:** `feat/kidsshine-unified-website`

---

## Phase-by-Phase Execution Plan

### Phase 0 — Discovery & Audit (Completed)
- Audited full `School_OS` repository, existing multi-tenant domain infrastructure, storage service, notices, admissions, RBAC, and live Supabase state.
- Confirmed authoritative KSIS tenant `1dcd99ff-0c62-4a45-a6d9-a06a6b5b3b31` and documented missing owner photo assets honestly.
- Authored `docs/KIDS_SHINE_WEBSITE_AUDIT.md`, `docs/KIDS_SHINE_INTEGRATION_ARCHITECTURE.md`, and `docs/KIDS_SHINE_IMPLEMENTATION_ROADMAP.md`.

### Phase 1 — Database Schema, RLS, RBAC & Multi-Tenant Foundation
- Add models in `backend/app/models/website.py` (`WebsiteConfig`, `WebsiteContentRevision`, `WebsiteGalleryAlbum`, `WebsiteGalleryItem`, `AdmissionLead`, `WebsiteSyncEvent`) and additive fields to `Notice` and `Teacher`.
- Add additive RBAC permissions & roles in `backend/app/core/rbac.py` and `frontend/lib/permissions.ts`.
- Create Alembic migration `b1c2d3e4f5a6_institutional_website_cms_and_leads.py` (revises `a9b0c1d2e3f4`) with full PostgreSQL RLS policies, apply `alembic upgrade head`, and verify `schema_drift.py` clean.
- Create idempotent KSIS seed script `backend/scripts/seed_kidsshine_website.py` (strictly verified facts + `REQUIRES_ADMIN_APPROVAL` editable placeholders; zero fabricated data).
- Upgrade `frontend/middleware.ts` & `frontend/lib/tenant-domain.ts` to support full sub-route rewriting for custom school domains (`kidsshinebd.com/*`), `www.` canonical redirects, and `admin.<domain>` tenant login routing.

### Phase 2 — Shared Backend Services & Unified Public/Admin APIs
- Build `backend/app/services/website_service.py` (tenant resolution by hostname/slug, caching + `ETag` invalidation, transactional outbox emission & retry/reconciliation, Bangladesh phone validation, duplicate lead protection, revision/rollback management).
- Build `backend/app/api/endpoints/website.py` exposing:
  - Public read-only & inquiry endpoints under `/api/v1/public/site/*`
  - Authenticated tenant-scoped admin endpoints under `/api/v1/website/admin/*`
- Wire existing `backend/app/api/endpoints/notices.py` and `backend/app/api/endpoints/institution.py` so mutations emit `WebsiteSyncEvent` and invalidate public site caches automatically.

### Phase 3 — Premium Public Institutional Website (`frontend/app/school/[slug]/...`)
- Implement Contemporary Bangladeshi Institutional Elegance design system (Deep Navy, Golden Yellow, Warm Ivory, Emerald Green, Restrained Red; fluent Bengali & English support; authentic media frame handling).
- Build all SSR/App Router institutional pages under `frontend/app/school/[slug]/`:
  - Homepage (`/`)
  - About (`/about`)
  - Academics (`/academics`)
  - Admissions (`/admissions` — inquiry form + application tracker + 25–30% fee waiver disclosure)
  - Notice Board (`/notices`)
  - Gallery (`/gallery`)
  - Teachers Directory (`/teachers`)
  - Contact & Student/Parent Corner (`/contact`)

### Phase 4 — Unified Education OS Administration Workspace (`/dashboard/website`)
- Build `/dashboard/website` with tabs for Overview/Publish Workflow, Content Editor, Unified Notice Manager, Admission Lead CRM, Gallery & Media Library, Public Teacher Directory, SEO/Domains, Revisions/Rollback, Audit Logs, and Sync Outbox Health.
- Wire navigation in `frontend/app/dashboard/layout.tsx` and `frontend/components/RoleRouteGuard.tsx`.
- Enhance `/dashboard/notices` to support category, pinned, public website toggle, and attachment URL.

### Phase 5 — SEO, Metadata, Security Headers & Conversion Tracking Readiness
- Dynamic per-page `generateMetadata` (bilingual EN/BN titles, descriptions, canonical URLs, Open Graph tags for Facebook sharing).
- Verified-facts-only `EducationalOrganization` JSON-LD structured data (omitting unverified EIIN/founding year).
- Update `frontend/app/sitemap.ts`, `frontend/app/robots.ts`, and conversion event hooks (feature-flagged, consent-gated, zero fake analytics IDs).

### Phase 6 — Automated Testing, Quality Gates & Production Readiness
- Add comprehensive backend tests (`backend/tests/test_institutional_website_and_sync.py`):
  - Single-source-of-truth Notice update propagating immediately to public website API & invalidating ETag
  - Tenant isolation & cross-tenant denial on admin CMS, leads, gallery, and media
  - Public API security (zero leakage of students, guardians, finance, unapproved teachers, draft notices, or leads)
  - Bangladeshi phone validation, honeypot, duplicate prevention, and consent enforcement on admission leads
  - Gallery upload magic-byte validation & minor-privacy clearance guard
  - Content lifecycle `DRAFT -> REVIEW -> APPROVED -> PUBLISHED -> ROLLBACK` and outbox retry/reconciliation
- Add frontend unit tests (`frontend/tests/test_institutional_website.test.ts`).
- Run all quality gates: `bash backend/scripts/check.sh`, `cd backend && pytest -q`, `python backend/scripts/openapi_contract.py --update`, `bash backend/scripts/check_hardcoded_tenant.sh`, `cd frontend && npm test`, `npx tsc --noEmit`, `npx eslint`, and `npm run build`.
- Deliver final production readiness & owner action summary.
