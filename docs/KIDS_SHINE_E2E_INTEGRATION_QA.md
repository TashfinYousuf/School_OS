# Kids Shine International School — E2E Integration & Conversion QA Report

**Document ID:** `docs/KIDS_SHINE_E2E_INTEGRATION_QA.md`  
**Date:** 2026-12-05  
**Branch:** `feat/kidsshine-unified-website`  
**Authoritative Tenant:** `1dcd99ff-0c62-4a45-a6d9-a06a6b5b3b31` (`Kids Shine International School`, slug `kidsshine`)

---

## 1. Automated End-to-End Test Matrix

All scenarios below were executed post-final-edit against FastAPI (`app.main:app`) using isolated per-test SQLite databases and mocked Resend HTTP transport (`httpx.MockTransport`), with zero test data persisted to Supabase.

| Scenario / Invariant | Verification Path | Status | Observed Evidence |
| :--- | :--- | :--- | :--- |
| **Single-Source Notice Sync** | Create internal & public notices via `/api/v1/notices/`, `PATCH /api/v1/notices/{id}`, verify `/api/v1/public/site/notices` | **VERIFIED** | Public site returned only `is_public=True`, `is_published=True` notice; updating notice changed public title and mutated `ETag` header immediately. |
| **Transactional Sync Outbox** | `/api/v1/website/admin/sync-health` after notice create/patch | **VERIFIED** | `NOTICE_UPDATED` and `WEBSITE_PUBLISHED` rows recorded in `website_sync_events` with `status="PROCESSED"`. |
| **Content Workflow & Rollback** | `PATCH /config` (`content_manager`) → `submit_review` → publish blocked (`403`) → admin `publish` → `rollback` | **VERIFIED** | Non-admin blocked (`403`) from publish; admin publish updated live bootstrap payload; rollback restored prior published revision snapshot and emitted sync event. |
| **Tenant Isolation & RBAC** | Student token blocked (`403`), Cross-tenant admin sees `0` leads and receives `404` on cross-tenant `PATCH` | **VERIFIED** | Strict `tenant_id` scoping enforced across CMS, notices, leads, gallery, media, and teachers. |
| **Unpublished Draft Protection** | Draft config & unapproved teacher/gallery album excluded from `/api/v1/public/site/*` | **VERIFIED** | Draft/unapproved albums and teachers (`is_public_directory=False`) never returned publicly. |
| **BD Phone & Anti-Spam Lead Intake** | Invalid phone (`422`), `consent_to_contact=False` (`422`), honeypot (`400`), valid `+8801705587837` (`201`), 24h repeat (`is_duplicate=True`) | **VERIFIED** | Normalized stored contact to `+8801705587837`; 24h duplicate fingerprint returned same `lead_reference` without duplicate DB rows. |
| **Privacy-Safe Status Tracking** | `GET /api/v1/public/site/admissions/track` with wrong/right `phone_last4` | **VERIFIED** | Mismatched `phone_last4` returned `404`; matched check returned status DTO with zero PII (`contact_number`, `guardian_name` excluded). |
| **Lead Stage Pipeline & Analytics** | Transition `NEW -> INTERESTED` + follow-up notes; inspect `/leads` `conversion_metrics` | **VERIFIED** | Distinct stages preserved (`NEW → CONTACTED → INTERESTED → APPLICATION_STARTED → DOCUMENTS_PENDING → ADMITTED / CLOSED`); analytics counts matched. |
| **Authorized CSV Lead Export** | `GET /api/v1/website/admin/leads/export` across roles + `=CMD(...)` payload | **VERIFIED** | Student role received `403`; Tenant B received `0` Tenant A leads; Tenant A export returned `text/csv` with `'=CMD('calc')` formula-injection prefix. |
| **Admin Email Notification Pipeline** | Public inquiry → `NotificationOutbox`; admin `POST /leads/test-notification` with mocked Resend HTTP | **VERIFIED** (Code + Mock Transport) / **REQUIRES_OWNER_ACTION** (Live Key Alignment) | Queued `admission_inquiry_admin_alert` rows for both `kidsshineschool@gmail.com` and `yousufaltashfin@gmail.com`; mocked Resend HTTP returned `200 SENT`. Live Resend delivery requires `RESEND_API_KEY` set in production runtime (see Env Audit). |
| **Media Upload & Minor Privacy** | Spoofed PNG (`422`), valid PNG (`201`), public `/media/{id}` (`200`), album publish without clearance (`400`), cleared album (`201`) | **VERIFIED** | Magic-byte check rejected spoofed content; private assets inaccessible (`404`); albums blocked from public release unless `student_privacy_cleared=True`. |
| **Public Teacher Directory Allowlist** | Inspect `/api/v1/public/site/teachers` before and after admin opt-in | **VERIFIED** | Unapproved teacher hidden; approved teacher DTO excluded `phone_number`, `email`, `address`, and `emergency_contact`. |

---

## 2. Live Database & API Verification Summary

- **Supabase PostgreSQL Connectivity:** **VERIFIED** (`SELECT 1` + `schema_drift.py` = `0 issue(s). Schema mile gache.`).
- **Alembic State:** **VERIFIED** (`b1c2d3e4f5a6 (head)`, linear parent chain from `f8a9b0c1d2e3 -> a9b0c1d2e3f4 -> b1c2d3e4f5a6`).
- **Live KSIS Seed State:** **VERIFIED**
  - `WebsiteConfig`: `slug="kidsshine"`, `is_published=True`, `workflow_status="PUBLISHED"`
  - Public Notice: `KSIS/ADM/2026-27/01` (live in `/api/v1/public/site/notices?slug=kidsshine` and Education OS `/dashboard/notices`)
  - Notification Recipients: `["kidsshineschool@gmail.com", "yousufaltashfin@gmail.com"]`
  - Draft Gallery Albums: `Our School`, `Campus and Reception`, `Classrooms`, `Learning Environment`, `School Activities`, `Campus & Building`, `Classrooms & Learning Spaces` (`is_public=False`, `student_privacy_cleared=False` pending owner photo upload).
- **Email Runtime Note (`REQUIRES_OWNER_ACTION`):** Local `backend/.env` currently defines `EMAIL_API_KEY` instead of `RESEND_API_KEY`, and `S3_*`/`STORAGE_PROVIDER` instead of `STORAGE_*`/`STORAGE_BACKEND`. In production (`render.yaml`), ensure `RESEND_API_KEY` is populated and `educationosbd.com` domain verification in Resend is active before marking live email delivery `VERIFIED`.
