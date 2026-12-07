# Kids Shine International School — Unified Integration Architecture

**Document ID:** `docs/KIDS_SHINE_INTEGRATION_ARCHITECTURE.md`  
**Date:** 2026-12-05  
**Primary Architectural Invariant:** One administrative update, one authoritative Education OS data source, consistent information across the Public Institutional Website (`kidsshinebd.com`) and the Education OS Dashboard (`app.educationosbd.com` / `admin.kidsshinebd.com`).

---

## 1. System Topology & Domain Routing

```mermaid
flowchart TD
    Visitor["Public Visitor / Parent"] --> Edge["DNS / Cloudflare / Vercel Edge"]
    Admin["School Admin / Staff"] --> Edge

    Edge -->|"www.kidsshinebd.com"| Redirect["308 Canonical Redirect -> https://kidsshinebd.com"]
    Edge -->|"kidsshinebd.com/*"| Middleware["Next.js Middleware (frontend/middleware.ts)"]
    Edge -->|"admin.kidsshinebd.com"| AdminEntry["Tenant Login Entry (/login?tab=staff&host=...)"]
    Edge -->|"app.educationosbd.com"| Dashboard["Education OS Authenticated Dashboard (/dashboard/*)"]

    Middleware -->|"GET /api/v1/domains/resolve?hostname=..."| API["FastAPI Core API (api.educationosbd.com)"]
    Middleware -->|"Rewrite to /school/[slug]/*"| PublicApp["SSR Public Website Pages (/school/[slug]/*)"]

    PublicApp -->|"GET /api/v1/public/site/*"| API
    Dashboard -->|"JWT Auth + /api/v1/website/admin/* + /api/v1/notices/*"| API

    API --> DB[("PostgreSQL / Supabase (RLS Enforced)")]
    API --> Storage[("R2 / S3 / Local Media Storage")]
    API --> Outbox["Transactional Outbox (website_sync_events) + Cache Invalidation"]
```

### Canonical Domain & Route Matrix
| Hostname / Path | Target Behavior | Tenant Resolution Source |
| :--- | :--- | :--- |
| `https://kidsshinebd.com/*` | Rewrites public pages (`/`, `/about`, `/academics`, `/admissions`, `/notices`, `/gallery`, `/teachers`, `/contact`, `/student-parent-corner`) to `/school/[slug]/*` | Verified `TenantDomain` + `WebsiteConfig.slug` |
| `https://www.kidsshinebd.com/*` | `308 Permanent Redirect` to `https://kidsshinebd.com/*` | `TenantDomain.is_primary` canonical target |
| `https://admin.kidsshinebd.com` | Redirects `/` to `/login?tab=staff` with tenant domain context; allows `/dashboard/*` | Verified `TenantDomain` (branding only; JWT enforces auth) |
| `https://kids-shine.educationosbd.com/*` | Platform-managed institutional subdomain (immediately active without custom DNS) | Verified `TenantDomain` (`platform_subdomain`) |
| `/school/kidsshine/*` | Direct path-based preview and local/staging access on `educationosbd.com` / `localhost:3000` | `WebsiteConfig.slug` |

---

## 2. Single Source of Truth Data Model

All institutional data resides inside Education OS PostgreSQL with strict `tenant_id` scoping and Native PostgreSQL RLS:

| Domain | Authoritative Table(s) | Admin Write Path | Public Website Read Path |
| :--- | :--- | :--- | :--- |
| **School Identity & Contact** | `tenants`, `school_profiles`, `website_configs` | `PATCH /api/v1/institution/profile`, `PATCH /api/v1/website/admin/config` | `GET /api/v1/public/site/bootstrap` |
| **Official Notices** | `notices` (shared!) | `POST/PATCH/DELETE /api/v1/notices/` & `/api/v1/website/admin/notices` | `GET /api/v1/public/site/notices` (only `is_public=True`, `is_published=True`, non-expired) |
| **Academics & Routines** | `grade_levels`, `subjects`, `class_routines`, `website_configs.academics_sections` | `/api/v1/academic/*` & `/api/v1/website/admin/config` | `GET /api/v1/public/site/academics` |
| **Gallery & Media Library** | `uploaded_assets`, `website_gallery_albums`, `website_gallery_items` | `/api/v1/website/admin/media`, `/api/v1/website/admin/gallery/*` | `GET /api/v1/public/site/gallery`, `GET /api/v1/public/site/media/{asset_id}` |
| **Teacher Directory** | `teachers` (shared!) | `/api/v1/teachers/*` & `PATCH /api/v1/website/admin/teachers/{id}` | `GET /api/v1/public/site/teachers` (strict allowlist; only `is_public_directory=True`) |
| **Admission Inquiries (CRM)** | `admission_leads` | `GET/PATCH /api/v1/website/admin/leads/*` | **Write-only** `POST /api/v1/public/site/inquiries` (NEVER readable publicly) |
| **Application Status Tracking** | `admission_applications` | `/api/v1/admissions/*` | `GET /api/v1/public/site/admissions/track` (requires `application_number` + `phone_last4`; minimal status DTO) |
| **Content Lifecycle & Audit** | `website_content_revisions`, `audit_logs` | `POST /api/v1/website/admin/workflow/{action}` | Internal admin/auditor only |
| **Sync Outbox & Cache** | `website_sync_events` | Automatic in-transaction emission + `/api/v1/website/admin/sync-health` & `/retry` & `/reconcile` | Drives `ETag` / cache version invalidation |

---

## 3. Content Lifecycle & Event-Driven Synchronization

### Lifecycle State Machine
`DRAFT → REVIEW → APPROVED → PUBLISHED → ARCHIVED`
- Editing content updates the working draft without altering live public output until `publish` is executed.
- Every `publish` writes an immutable `WebsiteContentRevision` snapshot, copies approved sections into `published_snapshot`, increments `revision_number`, logs an `AuditLog` record, and emits a `WebsiteSyncEvent` inside the **same database transaction**.
- Rollback restores any historical revision snapshot cleanly and emits a `WEBSITE_ROLLED_BACK` sync event.

### Transactional Outbox & Cache Invalidation Flow
1. Authoritative mutation commits to PostgreSQL alongside a `website_sync_events` row (`status = "PENDING"`).
2. Post-commit dispatcher increments the tenant cache version (`website_cache_version:{tenant_id}`), updates the HTTP `ETag`, optionally triggers Next.js on-demand revalidation if configured (`NEXT_REVALIDATE_URL` + `NEXT_REVALIDATE_SECRET`), and marks the event `PROCESSED`.
3. Transient failures increment `retry_count` with exponential `next_retry_at` backoff up to `max_retries`, transitioning exhausted items to `DEAD_LETTER`.
4. Administrators inspect Integration Health in `/dashboard/website` and can trigger manual retry or full tenant reconciliation at any time.

---

## 4. Security, Privacy & RBAC Boundaries

- **Zero Public PII Exposure:** Public endpoints NEVER query `students`, `guardians`, `fee_payments`, `invoices`, `users`, `refresh_token_sessions`, or return `admission_leads` lists.
- **Minor Photo Privacy Guard:** `website_gallery_albums` and `website_gallery_items` require explicit `student_privacy_cleared = True` confirmation before appearing on public gallery APIs.
- **Public Lead Anti-Spam:** Validates Bangladeshi mobile formats (`013`–`019`, 11 digits with optional `+88`/`88`), rejects honeypot bots, enforces per-IP rate limits (10/hour), requires explicit `consent_to_contact = True`, and suppresses duplicate submissions within 24 hours via SHA-256 fingerprint.
- **Tenant Isolation & RLS:** Every new table (`website_configs`, `website_content_revisions`, `website_gallery_albums`, `website_gallery_items`, `admission_leads`, `website_sync_events`) enforces PostgreSQL RLS (`ENABLE` + `FORCE ROW LEVEL SECURITY`).
- **Role-Based Permissions:** Extended RBAC permissions (`website.read`, `website.manage`, `website.publish`, `admissions.leads.read`, `admissions.leads.manage`) mapped cleanly across `superadmin`, `admin`, `content_manager`, `admission_officer`, `academic_coordinator`, `teacher`, and `auditor`.
