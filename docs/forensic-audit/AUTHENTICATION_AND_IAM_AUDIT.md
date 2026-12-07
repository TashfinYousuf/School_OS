# Authentication & Identity (IAM) Forensic Audit

**Audit Date:** 2026-11-30 (Asia/Dhaka)  
**Scope:** Multi-tenant authentication, RBAC, MFA, Passkeys/WebAuthn, session lifecycle, rate limiting, invitations/activation, and student no-email recovery across `backend/` and `frontend/`.

---

## 1. Feature Classification Matrix

| Capability | Classification | Backend | Frontend | Database | Automated Tests | Live End-to-End |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Role Model (`superadmin`, `admin`, `teacher`, `guardian`, `student`)** | Implemented & Unit-Tested | `app/core/rbac.py`, `app/api/deps.py` | `lib/permissions.ts`, `RoleRouteGuard.tsx` | `users.role` (`models/tenant.py`) | `test_stage05_rbac.py`, `test_rbac_role_isolation.py` | Staff login tested; full 5-role live matrix partial |
| **Role (`accountant` / `finance_officer`)** | **Partially Implemented (Fixed in workspace, not live-tested)** | Alias `accountant -> finance_officer` (`rbac.py:218`) | Added to `login/page.tsx`, `dashboard/layout.tsx`, `dashboard/page.tsx`, `RoleRouteGuard.tsx` | `users.role` string | `test_stage05_rbac.py`, `frontend/npm test` | Not live-tested |
| **Staff / Student / Guardian Login & Logout** | **Implemented (Critical guardian login wildcard bug fixed in workspace)** | `app/api/endpoints/auth.py` | `app/login/page.tsx`, `lib/api-client.ts` | `users`, `refresh_token_sessions`, `revoked_token_records` | `test_stage03_auth.py`, `test_security_forensic_remediation.py` | Staff `/auth/staff` cold-start tested live; student/guardian unverified live |
| **Forgot Password & Reset Password** | **Partially Implemented (Blocked in Prod if `SUPABASE_AUTH_MANAGED_EMAILS=true`)** | `auth.py:1930-2106` | `app/forgot-password/page.tsx`, `app/reset-password/page.tsx` | `password_reset_tokens` (`models/auth.py:69`) | `test_stage03_auth.py`, `test_production_email_resend.py` | **Broken in Prod defaults** (`supabase_owns_auth_emails=True` disables token/email dispatch without GoTrue integration) |
| **Email Verification (OTP & Token)** | **Partially Implemented (Cross-user OTP takeover fixed in workspace)** | `auth.py:2319-2447` | `app/verify-email/page.tsx` | `email_verification_tokens`, `users.is_email_verified` | `test_security_forensic_remediation.py`, `test_production_email_resend.py` | **Disabled in Prod** when `supabase_owns_auth_emails=True`; `?token=` button blocked in UI |
| **Invitation & Account Activation** | **Implemented (UI pre-check route fixed in workspace)** | `identity_service.py`, `auth.py`, `students.py`, `guardians.py` | `app/activate/page.tsx` | `account_invitations` (`models/auth.py:47`) | `test_student_guardian_reconstruction.py` | Not live-tested |
| **TOTP-Based 2FA & Recovery Codes** | **Partially Implemented (Bypass closed in workspace; split-brain remains)** | `auth.py:1499-1683, 2109-2261` | `app/platform/login/page.tsx`, `app/verify-otp/page.tsx`, `dashboard/settings/page.tsx` | `users.mfa_enabled`, `mfa_totp_secret`, `mfa_recovery_codes` | `test_mfa_and_passkey_auth.py`, `test_security_forensic_remediation.py` | Not live-tested; ephemeral file store breaks multi-worker |
| **Passkeys / WebAuthn Login** | **Disabled / Incomplete (Fake bypass closed with HTTP 501)** | `auth.py:1686-1860` (`login-verify` fails closed `501`) | `dashboard/settings/page.tsx` (registration only) | `user_webauthn_credentials` (unused) | `test_mfa_and_passkey_auth.py` | Not operational (no FIDO2 COSE library) |
| **Refresh Token Rotation & Sessions** | **Implemented (Device metadata/non-admin UI missing)** | `auth.py:916-1055, 2264-2316` | `lib/api-client.ts`, `settings/page.tsx` | `refresh_token_sessions`, `revoked_token_records` | `test_stage03_auth.py` | Not live-tested across workers |
| **Rate Limiting & Brute-Force Protection** | **Partially Implemented (Process-local dict only)** | `auth.py:151-202`, `services/rate_limiter.py` | Client error surfacing | None (memory-only) | Minimal; no dedicated 429 flood suite | Broken across `--workers 2` / restarts |
| **Security Notifications** | **Implemented (Unit-tested; login alerts missing)** | `email_service.py`, `auth.py`, `users.py` | None | `notification_outbox` | `test_production_email_resend.py` | Awaits live `RESEND_API_KEY` verification |
| **Student No-Email Recovery** | **Partially Implemented (Admin/Guardian WhatsApp link only)** | `students.py:1003`, `auth.py:660` | `dashboard/students/page.tsx` | `account_invitations` + `@students.internal` | `test_student_guardian_reconstruction.py` | Admin share only; no SMS or self-service guardian reset |

---

## 2. Detailed Findings & Remediations

### Critical Severity
1. **Unauthenticated Passkey / WebAuthn Login Bypass — CLOSED IN WORKSPACE (`HTTP 501`)**
   - **Reference:** `backend/app/api/endpoints/auth.py:1796-1860`, `backend/tests/security/test_mfa_and_passkey_auth.py:244-260`
   - **Evidence:** `verify_passkey_login` popped `_WEBAUTHN_CHALLENGES` by email and issued full JWTs without verifying `credential_id` ownership, `clientDataJSON`, `authenticatorData`, or ECDSA/RSA `signature`.
   - **Business Impact:** Any unauthenticated actor knowing an owner/admin email could forge a full session without password or TOTP.
   - **Remediation Applied (Safe):** `POST /api/v1/auth/passkey/login-verify` now fails closed with `HTTP 501`, and `test_mfa_and_passkey_auth.py` asserts `501` rejection. Before re-enabling passkeys, install `webauthn` / `fido2`, persist public keys to `user_webauthn_credentials`, and enforce dynamic `rpId` checks.

2. **MFA Verify Raw-Email Fallback & Unthrottled Brute-Force — CLOSED IN WORKSPACE**
   - **Reference:** `backend/app/api/endpoints/auth.py:1564-1660`
   - **Evidence:** Previously, if `decode_token(payload.mfa_token)` failed, `verify_mfa_token` queried `User` directly by `User.email.ilike(payload.mfa_token)` or `username`, with zero rate limit.
   - **Business Impact:** Passwordless bypass + 6-digit TOTP brute-force (`1,000,000` combinations).
   - **Remediation Applied (Safe):** Removed raw email/username fallback, required `decode_token(..., verify_revocation=True)` + `user.is_active`, read DB `mfa_totp_secret` / `mfa_recovery_codes`, and enforced `_guard(request, "mfa_verify", ...)` rate limiting (`test_security_forensic_remediation.py`). Still remaining: enforce `mfa_pending == True` strictly after migrating `test_mfa_and_passkey_auth.py` tokens, and consolidate `_MFA_USER_SECRETS` / `mfa_store.json` solely into encrypted DB columns (`users.mfa_totp_secret`).

3. **Email Verification Cross-User OTP Takeover — CLOSED IN WORKSPACE**
   - **Reference:** `backend/app/api/endpoints/auth.py:2406-2447`
   - **Evidence:** `verify_email_code` queried `EmailVerificationToken` by `otp_code` or `token_hash` without filtering `user_id` or `tenant_id`, and had no rate limiting.
   - **Remediation Applied (Safe):** Added `EmailVerificationToken.user_id == user_uuid`, `EmailVerificationToken.tenant_id == tenant_id`, and `_guard(..., "email_verify", ...)` throttling (`test_security_forensic_remediation.py`).

4. **Guardian Login Email Wildcard Match Bug (`ilike("%%")`) & `UUID` Scope Crash — CLOSED IN WORKSPACE**
   - **Reference:** `backend/app/api/endpoints/auth.py:518-555`, `341-345`
   - **Evidence:** `_digits(identifier)` returned `""` on email inputs without digits, evaluating `(User.email.ilike("%%"))` across active guardians; additionally `_resolve_tenant()` returned `str` which crashed `UUID(as_uuid=True)` in SQLite and unscoped strict comparisons.
   - **Remediation Applied (Safe):** Removed wildcard `ilike`, switched to exact lowercase `email`/`username` + `len(clean_phone) >= 6` phone match, and safely cast `uuid.UUID(str(scope))` (`test_security_forensic_remediation.py`).

### High Severity
5. **Production Password Reset & Email Verification Silently No-Op Under `SUPABASE_AUTH_MANAGED_EMAILS=true`**
   - **Reference:** `backend/app/core/config.py:125-132`, `render.yaml:49-50`, `auth.py:1964, 2340`, `frontend/app/forgot-password/page.tsx:23`, `verify-email/page.tsx:27`
   - **Evidence:** Supabase GoTrue Auth is not integrated in the codebase; all auth UIs call FastAPI endpoints directly. In production (`ENVIRONMENT=production`), `supabase_owns_auth_emails` defaults `True`, skipping token creation and Resend delivery while returning `200 OK`.
   - **Required Remediation (Env Approval):** Set `SUPABASE_AUTH_MANAGED_EMAILS=false` in Render and explicitly update `Settings.supabase_owns_auth_emails` to default `False` unless Supabase Auth client SDKs are integrated.

6. **MFA Secrets Tracked in Git & Multi-Worker Split-Brain**
   - **Reference:** `backend/app/data/mfa_store.json`, `backend/app/app/data/mfa_store.json`, `auth.py:1499-1537`, `bootstrap_platform_owner.py:45`
   - **Remediation Applied (Safe):** Untracked both `mfa_store.json` files from git index and added `**/mfa_store.json` to `.gitignore`.
   - **Required Follow-Up:** Rotate TOTP secret and recovery codes for owner user `eba88c83-dbda-4bdd-9025-3d20de5238cb`, remove JSON file storage, and store encrypted TOTP secrets exclusively in PostgreSQL `users`.

7. **Broken Frontend Activation Pre-Check, MFA Redirect, & `accountant`/`student`/`guardian` Login Flows — CLOSED IN WORKSPACE**
   - **Reference:** `frontend/app/activate/page.tsx:48`, `frontend/app/login/page.tsx:24, 159-172, 239, 313-328`
   - **Remediation Applied:** Fixed `/invitation-status` -> `/activate/status`, allowed `finance_officer` & `accountant` in staff tab, fixed student/guardian post-login destination (`/dashboard` instead of admin-only `/dashboard/students` & `/dashboard/guardians`), added `mfa_required` redirect to `/verify-otp`, and populated `user_id` from JWT `sub`.

8. **Process-Local In-Memory Rate Limiting & Missing Proxy `X-Forwarded-For` Awareness**
   - **Reference:** `auth.py:101, 151-202`, `services/rate_limiter.py`, `render.yaml:10` (`--workers 2`)
   - **Required Remediation:** Move `_AttemptLimiter` and `RateLimiterService` to Redis or PostgreSQL, throttle `/platform/login`, `/activate`, `/refresh`, and `/passkey/*`, and resolve client IP safely behind Render's trusted reverse proxy.

### Medium Severity
9. **Password Reset / Change / Suspension Leaves 60-Min Access Tokens Active & `logout` Fails on Expired Access Tokens**
   - **Reference:** `auth.py:1061-1095`, `identity_service.py:388-399`, `users.py:195-220`
   - **Required Remediation:** Add `User.token_valid_after` timestamp claim check in `decode_token`, call `revoke_user_sessions` in `/me/change-password`, and allow `/logout` with refresh token alone.

10. **Non-Admin Users Lack Session Revocation UI & `RefreshTokenSession` Lacks Device/IP Metadata**
    - **Reference:** `auth.py:2264-2316`, `dashboard/settings/page.tsx`
    - **Required Remediation:** Fix `is_current` comparison (refresh JTI vs access JTI), store masked IP + User-Agent, and expose Active Sessions on `/dashboard/profile` for all roles.

