# Kids Shine International School — Repository Discovery & Website Audit

**Document ID:** `docs/KIDS_SHINE_WEBSITE_AUDIT.md`  
**Audit Date:** 2026-12-05  
**Target Institution:** Kids Shine International School (KSIS), Nazrul Avenue, Kandirpar, Cumilla, Bangladesh  
**Public Domain Target:** `https://kidsshinebd.com` | **Platform:** `https://educationosbd.com`  
**Audit Scope:** Full empirical inspection of `School_OS` backend, frontend, database, migrations, storage, domains, RBAC, and visual assets.

---

## 1. Empirical Repository & Live Database Baseline

| Component | Observed State | Evidence |
| :--- | :--- | :--- |
| **Git Base Commit** | `55b211f` (`main`) branched to `feat/kidsshine-unified-website` | `git log -n 5 --oneline` |
| **Live Supabase Alembic Revision** | `f8a9b0c1d2e3` (Repo head is `a9b0c1d2e3f4`, not yet applied to Supabase) | `alembic current` vs `alembic heads` |
| **Authoritative KSIS Tenant ID** | `1dcd99ff-0c62-4a45-a6d9-a06a6b5b3b31` (`tenants.domain = 'kidsshinebd.com'`, `is_active = True`) | Live Supabase query on `tenants` & `school_profiles` |
| **Existing KSIS `SchoolProfile`** | `school_name = 'Kids Shine International School'`, `address = 'Nazrul Avenue, Kandirpar, Cumilla-3500'`, `contact_phone = '+8801971122084'`, `contact_email = 'kidsshineschool@gmail.com'`, `academic_year = '2027'` | Live Supabase `school_profiles` row `8951a76b-0721-48d0-9e5a-3ae54a71e90f` |
| **Existing KSIS Live Counts** | `notices: 1`, `teachers: 1`, `grade_levels: 2`, `subjects: 0`, `class_routines: 1`, `students: 4`, `admission_applications: 0`, `uploaded_assets: 0` | Live Supabase table counts |
| **Hardcoded Tenant Branding Gate** | `backend/scripts/check_hardcoded_tenant.sh` rejects hardcoded `kids shine\|ksis\|kandirpar\|nazrul avenue\|udvash\|8801971122084` in `backend/app`, `frontend/app`, `frontend/components`, `frontend/lib` (excludes `*seed*`, `*test*`, `*.md`) | `backend/scripts/check_hardcoded_tenant.sh` |

---

## 2. Existing Infrastructure Inventory (Implemented vs Missing)

### Already Implemented & Reusable (Do NOT Duplicate)
1. **Multi-Tenant Domain Resolution (`backend/app/models/domain.py`, `backend/app/services/domain_service.py`, `backend/app/api/endpoints/domains.py`, `frontend/middleware.ts`, `frontend/lib/tenant-domain.ts`):**
   - `TenantDomain` table (defined in `a9b0c1d2e3f4`) supports platform subdomains (`*.educationosbd.com`) and custom domains (`kidsshinebd.com`), DNS TXT/CNAME ownership verification, TLS/SSL probing, canonical 308 redirects, and dynamic CORS (`is_allowed_dynamic_origin`).
   - `frontend/middleware.ts` intercepts custom/subdomain hostnames, calls `/api/v1/domains/resolve`, enforces canonical redirects, and rewrites `/` to `/portal`.
2. **Cloud Object Storage (`backend/app/models/storage.py`, `backend/app/services/storage_service.py`):**
   - `UploadedAsset` table + `StorageService` supports Cloudflare R2 / AWS S3 with local filesystem fallback, magic-byte validation (`PDF`, `PNG`, `JPG/JPEG`, `DOCX`), SHA-256 checksums, tenant key hierarchy `tenant/{tenant_id}/{category}/{asset_id}/{safe_filename}`, and `is_public` flag.
3. **Authoritative Notices (`backend/app/models/notice.py`, `backend/app/api/endpoints/notices.py`):**
   - `Notice` and `NoticeAcknowledgement` tables exist with `title`, `content`, `official_notice`, `guardian_sms`, `social_copy`, `target_audience`, `is_published`, `expiry_date`, `status`.
4. **Authoritative Admissions (`backend/app/models/admission.py`, `backend/app/api/endpoints/admissions.py`):**
   - Full `AdmissionSession`, `AdmissionApplication`, and `AdmissionReceipt` workflow (`DRAFT -> SUBMITTED -> UNDER_REVIEW -> APPROVED -> ENROLLED`).
5. **Authoritative Academics & Teachers (`backend/app/models/academic.py`, `backend/app/models/users.py`):**
   - `GradeLevel`, `Subject`, `ClassRoutine`, `Teacher` tables exist with tenant scoping and PostgreSQL RLS.
6. **Authentication, RBAC & Audit Logs (`backend/app/core/rbac.py`, `backend/app/models/audit.py`, `backend/app/models/notification.py`):**
   - JWT auth, MFA/Passkey support, `AuditLog`, and `NotificationOutbox` exist.

### Missing / Incomplete for KSIS Institutional Website & Unified CMS
1. **No Multi-Page Public Institutional Website:** `frontend/app/portal/page.tsx` is only a minimal sign-in landing card; there are no public institutional pages for Homepage, About, Academics, Admissions, Notices, Gallery, Teachers, or Contact, and `middleware.ts` only rewrites `/` (not subpages like `/about`, `/notices`, `/admissions`).
2. **No Website CMS Configuration, Workflow, or Revisions:** No `website_configs` or `website_content_revisions` tables exist to manage `DRAFT -> REVIEW -> APPROVED -> PUBLISHED -> ARCHIVED` content, scheduled publishing, rollback, or SEO/OG settings.
3. **Notices Lack Public Website Fields:** `notices` lacks `category` (General/Admission/Exam/Holiday/Academic/Event), `is_public`, `is_pinned`, `attachment_url`, `scheduled_publish_at`, and `workflow_status`.
4. **No Gallery Albums / Items or Minor-Privacy Clearance Controls:** No `website_gallery_albums` or `website_gallery_items` tables exist, nor an explicit `student_privacy_cleared` guard before publishing student photographs.
5. **No Admission Lead CRM:** `admission_applications` handles formal student admissions, but there is no dedicated `admission_leads` inquiry CRM (`NEW -> CONTACTED -> INTERESTED -> APPLICATION_STARTED -> DOCUMENTS_PENDING -> ADMITTED | CLOSED`) with Bangladeshi phone validation, spam deduplication, and consent tracking.
6. **No Public Website API or Transactional Sync Outbox:** No `/api/v1/public/site/*` read-only surface, no public media serving route, no `website_sync_events` transactional outbox, and no cache invalidation/reconciliation controls.
7. **Teachers Lack Public Directory Opt-In:** `teachers` rows have no `is_public_directory`, `public_display_order`, `public_photo_url`, or `public_bio` fields to separate private HR data from approved public profiles.

---

## 3. External Verification & Visual Assets Audit

1. **Facebook Page (`@kidsshineschool`) Verification:**
   - Web search queries for `"Kids Shine International School" Cumilla` and `facebook.com/kidsshineschool` returned no publicly indexed Facebook graph posts or external structured records accessible to automated search crawlers.
   - **Governance Action:** In strict compliance with Part 2, **zero** establishment year, EIIN, board affiliation, teacher names, examination results, awards, testimonials, or unverified leaflet facility claims are invented. All unverified items are structured as editable CMS blocks explicitly tagged `REQUIRES_ADMIN_APPROVAL` and omitted from public factual structured data (`JSON-LD`) until approved by the School Admin.
2. **Owner Visual Assets Check (`frontend/public` & Repository Scan):**
   - Full repository scan (`*.png`, `*.jpg`, `*.jpeg`, `*.webp`) confirmed that only generic EducationOS PWA icons (`frontend/public/icons/*`) and prior SaaS UI audit screenshots (`ui-audit/*`) exist on disk.
   - The owner-supplied KSIS circular logo, school building photo, classroom collage, reception/staircase photos, and historical admission leaflet are **not yet committed to the repository**.
   - **Governance Action:** Built a complete unified **Media Library** (`UploadedAsset` + `/api/v1/website/admin/media` + public serving endpoint `/api/v1/public/site/media/{asset_id}`) and Gallery Manager so the School Admin can upload the official logo and authentic campus photos with zero code edits. Clean institutional placeholders (never AI-generated stock children) indicate where authentic media will display once uploaded.

---

## 4. Risks Identified & Mitigations

| Risk | Severity | Mitigation |
| :--- | :--- | :--- |
| Leaking private student/guardian/finance/lead data via public website APIs | **CRITICAL** | Strict public DTO allowlists, zero public read policy on `admission_leads`/`students`/`guardians`/`fee_payments`, PostgreSQL RLS enforced on all new tables. |
| Hardcoding KSIS strings in shared SaaS code breaks `check_hardcoded_tenant.sh` and multi-tenancy | **HIGH** | Zero KSIS literals in `backend/app` or `frontend/app|components|lib`; all KSIS content lives in DB seeded via `backend/scripts/seed_kidsshine_website.py` and rendered dynamically by tenant slug/domain. |
| Dual-CMS drift between Education OS internal notices and public website | **HIGH** | Single `notices` table + transactional `website_sync_events` outbox + immediate cache version bump on every notice mutation. |
| Unapplied Alembic migration `a9b0c1d2e3f4` in live Supabase | **HIGH** | Apply `a9b0c1d2e3f4` followed by new additive migration `b1c2d3e4f5a6`, then verify `schema_drift.py` reports `0 issue(s)`. |
| Unverified historical leaflet claims published as verified facts | **MEDIUM** | Explicit `approval_status: "REQUIRES_ADMIN_APPROVAL"` metadata on editable sections; unverified items excluded from public JSON-LD and clearly flagged in Admin CMS. |
