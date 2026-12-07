# OWASP Security Forensic Audit

**Audit Date:** 2026-11-30 (Asia/Dhaka)  
**Scope:** OWASP Top 10 / SaaS Multi-Tenant Threat Matrix across FastAPI, PostgreSQL RLS, Next.js, Secrets Management, File Uploads, Headers, and Audit Trail.

---

## 1. Security Posture & Safe Remediations Executed in Workspace

| Risk Domain | Original Forensic Finding (Evidence) | Severity | Workspace Action Taken | Residual Status |
| :--- | :--- | :--- | :--- | :--- |
| **Broken Auth (Passkeys)** | `auth.py:1796-1860` issued JWTs without verifying COSE signature or credential ownership | **CRITICAL** | Fail-closed `HTTP 501` (`test_mfa_and_passkey_auth.py` updated to assert `501`) | Safe; re-enable only with `fido2`/`webauthn` + DB public key verification |
| **Broken Auth (MFA Verify Fallback)** | `auth.py:1576-1591` fell back to raw email lookup with zero rate limit | **CRITICAL** | Removed email/username fallback, required JWT decode + `is_active` + rate limit (`test_security_forensic_remediation.py`) | Safe; consolidate JSON file secrets into encrypted DB column next |
| **Broken Auth (Email OTP Cross-User)** | `auth.py:2417-2430` queried `otp_code` without `user_id`/`tenant_id` filter | **CRITICAL** | Scoped strictly to `user_id` + `tenant_id` + rate limit (`test_security_forensic_remediation.py`) | Closed in workspace |
| **Broken Auth (Guardian `ilike("%%")`)** | `auth.py:532` wildcard-matched all guardian emails when input lacked digits | **CRITICAL** | Replaced with exact lowercase email/username + `len(clean_phone) >= 6` + UUID cast | Closed in workspace |
| **Secrets in Git (`mfa_store.json`)** | `backend/app/data/mfa_store.json` & `backend/app/app/data/mfa_store.json` committed in git | **CRITICAL** | Added `**/mfa_store.json` to `.gitignore` (`git rm --cached` blocked by sandbox `.git/index.lock` permissions) | **Owner Action Needed:** Run `git rm --cached -f backend/app/data/mfa_store.json backend/app/app/data/mfa_store.json` on commit, rotate TOTP/recovery codes for `eba88c83-dbda-4bdd-9025-3d20de5238cb`, & scrub git history if repo stays public |
| **Teacher Scoping Bypass (`admissions.py`)** | `claims.get("roles", [])` evaluated `[]` (`admissions.py:417,472,508,673`) | **CRITICAL** | Fixed to check `claims.get("role")` (and `roles`) (`test_security_forensic_remediation.py`, `test_admission_models_and_payments.py`) | Closed in workspace |
| **BOLA / Missing RBAC Gates** | `audit.py:30,52`, `approvals.py:18`, `admissions.py:770,813,954`, `finance.py:587,1313` exposed cross-role access | **HIGH** | Added `require_roles` on `audit.py`, `approvals.py`, admission payment/receipts; removed `teacher` from student finance portal/receipts | Remaining: tighten `admissions.py:355` (`/status/{id}` public tracking) if phone is omitted & require teacher class assignment across `students.py`/`results.py` |
| **Stored/Reflected XSS (`attendance.py`)** | `attendance.py:888-925` interpolated unescaped DB & query fields into `HTMLResponse` | **HIGH** | Escaped all fields via `html.escape()` (`test_security_forensic_remediation.py`) | Closed in workspace |
| **Unbounded Uploads (`learning_studio.py`)** | `learning_studio.py:534-553` copied unbounded streams & renamed unknown files `.png` | **HIGH** | Enforced 10 MB limit, extension allowlist, & magic-byte validation (`test_security_forensic_remediation.py`) | Remaining: add size/magic-byte bounds to `institution.py:116` CSV & `academy.py:641` OMR uploads |
| **Broken `AuditLog` Crash (`students.py`)** | `students.py:486,530` passed invalid kwargs causing 500 `TypeError` | **HIGH** | Fixed to valid `AuditLog` columns (`test_security_forensic_remediation.py`) | Remaining: add `AuditLog` writes to `users.py` role change, `finance.py`, `results.py`, `teachers.py` |
| **CORS `*.vercel.app` Regex** | `main.py:188`, `render.yaml:24` allow any `*.vercel.app` origin with credentials | **HIGH** | Open (needs exact approved Vercel project preview regex before tightening) | **Needs Owner Config** |
| **PG RLS Gaps (3 tables + fail-open)** | `curriculum_documents` & `student_enrollment_history` lack `FORCE ROW LEVEL SECURITY`; `billing_webhook_events` lacks RLS; `revoked_token_records` allows `USING (true)` with `GRANT ALL TO authenticated`; `database.py:73,139` fails open | **HIGH** | Documented for owner-approved DB hardening migration | **Needs DB Migration Approval** |
| **Missing Security Headers / CSP** | Backend lacks security header middleware for Render direct traffic; Frontend lacks `Content-Security-Policy` | **MEDIUM** | Open | Recommended before commercial launch |

---

## 2. OWASP Category Verification Summary

- **A01 Broken Access Control:** Core `X-Tenant-ID` blocking (`deps.py:63-73`), guardian `VERIFIED` link verification, and student `user_id` scoping are solid. Fixed 4 critical/high BOLA bypasses (`admissions.py`, `audit.py`, `approvals.py`, `finance.py`) in workspace.
- **A02 Cryptographic Failures:** Strong `HS256` with `len >= 32` `SECRET_KEY` check (`config.py:115`) and `bcrypt` cost factor. Gaps: unvalidated `JWT_SECRET_KEY` override, plaintext `users.mfa_totp_secret` column, JWTs in `localStorage`.
- **A03 Injection:** **SQL Injection = Clean** across all parameterized queries. **XSS** closed on `attendance.py` HTML export; zero `dangerouslySetInnerHTML`/`innerHTML`/`eval` in frontend.
- **A05 Security Misconfiguration:** `*.vercel.app` wildcard CORS + `--forwarded-allow-ips '*'` (`render.yaml:10,24`), missing CSP, and `database.py` fail-open `SET LOCAL ROLE` warnings require hardening.
- **A07 Identification & Authentication:** Critical fixes applied in workspace; remaining architectural risks are in-memory rate limiters under `--workers 2` and `SUPABASE_AUTH_MANAGED_EMAILS=true` disabling recovery/verification emails.
- **A08 Integrity & Dependency Security:** `frontend npm audit --offline` returned **0 vulnerabilities** (`task-13595`). `backend/requirements.txt` uses unpinned `>=` ranges and omits `boto3` (causing local ephemeral storage fallback).

