# Role-Based UAT & UX / Accessibility Audit Report

**Audit Date:** 2026-11-30 (Asia/Dhaka)  
**Roles Audited:** `superadmin`, `admin`, `teacher`, `guardian`, `student`, `finance_officer` / `accountant`.

---

## 1. Role-by-Role Journey Verification Status

| Role | Post-Login Entry | Core Flows Status | Workspace Fixes Applied | Remaining UX / Role Gaps |
| :--- | :--- | :--- | :--- | :--- |
| **`superadmin`** | `/dashboard/platform` | Platform stats, tenant suspend/activate, manual billing payment review | Unauthenticated Passkey bypass closed; settings `?tab=domains` enabled | Rotate git-leaked owner MFA secret; `/admin/reverse-payment` lacks UI & voids all tenant invoices |
| **`admin`** | `/dashboard` | Students, Guardians, Teachers, Academics, Attendance, Exams/Results, Admissions, Finance, Notices, Settings, Domains | `students.py` `AuditLog` crash fixed; `finance.py` `?search=` fixed; `exams/page.tsx` 422 crash fixed | Email delivery logs / invoice CRUD / fee structure UI missing; many dashboard strings EN-only |
| **`teacher`** | `/dashboard` | Attendance, Results, Exams, Live Exams, Academic, Admissions (Class 5 scoping now enforced) | Added `/dashboard/profile` to `RoleRouteGuard`; fixed dead `/dashboard/teachers` link on overview; prevented teacher calling admin-only `/guardians/admin/all`; blocked teacher reading student fee ledger | Admissions review button & teacher invite UI polish; add Bangla UI translations |
| **`accountant` / `finance_officer`** | `/dashboard/finance` | **Previously 100% Blocked at Login** -> **Fixed in Workspace** | Allowed in `login/page.tsx` staff tab; added Finance sidebar in `layout.tsx`; added overview card in `dashboard/page.tsx`; aligned route guards & `/dashboard/profile` | Needs live manual/pilot account UAT after deployment |
| **`guardian`** | `/dashboard` *(was broken loop)* | Multi-child overview, attendance, fee summary (`/dashboard/finance`), results (`/dashboard/results`), notices | Fixed login redirect loop (`/dashboard/guardians` -> `/dashboard`); fixed blank child switcher (`c.student_name \|\| c.name`) & table scroll on `/dashboard/results` | Cannot self-reset child password/PIN; no online MFS checkout UI |
| **`student`** | `/dashboard` *(was broken loop)* | Learning studio, attendance, results, live exams, fee summary | Fixed login redirect loop (`/dashboard/students` -> `/dashboard`); populated `user_id` from JWT in `persistSession`; removed fake fallback UUID & admin delete button in `live-exams/page.tsx` | Live exam OMR question-jump palette highlight bug (`q_${idx}` vs `id`) & `/activate` UX still need minor polish; no student SMS password reset |

---

## 2. Production UX, Localization & Accessibility Findings

1. **Responsive Layout & Touch Targets:**
   - **Fixed in workspace:** Removed `maximumScale: 1, userScalable: false` in `frontend/app/layout.tsx:31` (WCAG 1.4.4 pinch-to-zoom); fixed `PublicSupportAssistant.tsx:167` (`w-[calc(100vw-2rem)]`) to stop 360px mobile overflow; wrapped guardian results table (`results/page.tsx:342`) in `overflow-x-auto`.
   - **Remaining:** Only 3 buttons enforce `>=44px` touch targets; mobile horizontal overflows remain on `results/page.tsx:469`, `guardians/page.tsx:693`, `teachers/page.tsx:303`, `admissions/page.tsx:527`, `finance/page.tsx:1221`.
2. **Bengali / English Localization:**
   - `frontend/lib/i18n.ts` (`t()`) is unused across the entire `/dashboard/*` app; dashboard teacher/student/guardian/admissions/platform pages are primarily EN-only, while some banners (`dashboard/page.tsx:279`, `exams/page.tsx`, `notices/page.tsx`) hardcode Bengali strings even in EN mode (`academic/page.tsx:676` contains Banglish).
3. **422 Error Formatting & Network Timeouts:**
   - Fixed `exams/page.tsx:137` React render crash (`detail` array/object into JSX). Remaining ~13 dashboard/secondary auth files still pass `data.detail` raw instead of a shared `formatApiError()` helper, and `fetchWithTenant` has no default timeout outside `/login` & `/portal`.
4. **Accessibility (WCAG 2.1 AA):**
   - `<html lang="en">` stays static on BN toggle; most dashboard forms lack `<label htmlFor>` pairing; icon-only action buttons across several tables lack `aria-label`; custom modals in `results/`, `live-exams/`, `SettingsModal` lack `role="dialog"`/`aria-modal="true"`; `PublicNavbar` dropdown blurs away on Tab; `text-gray-400` / `text-slate-500` helpers fall below 4.5:1 contrast.

*Note on Live Browser UAT:* All frontend fixes passed TypeScript (`npx tsc --noEmit`), ESLint (`0 errors`), and `node --test` (`101/101`), **not** a live multi-role browser session against deployed Render/Vercel.

