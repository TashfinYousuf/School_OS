# backend/tests/test_multi_tenant_domains.py
"""
Phase 9 Acceptance Tests: Multi-Tenant Domain Platform, Dynamic CORS,
DNS Verification, Canonical Redirects, Anti-Takeover & Email Reply-To Policy.
"""
from __future__ import annotations

import datetime
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db as get_tenant_scoped_db
from app.core.database import get_db as get_public_db
from app.core.security import create_access_token
from app.main import app
from app.models.audit import AuditLog
from app.models.base import Base
from app.models.domain import TenantDomain
from app.models.tenant import SchoolProfile, Tenant, User
from app.models.website import WebsiteConfig
from app.services.domain_service import (
    DNS_CNAME_TARGET,
    TXT_CHALLENGE_PREFIX,
    check_domain_ssl_status,
    invalidate_domain_cors_cache,
    is_allowed_dynamic_origin,
    normalize_hostname,
    normalize_subdomain_slug,
    register_custom_domain,
    register_platform_subdomain,
    set_primary_domain,
    verify_domain_ownership,
)
from app.services.email_providers import EmailCategory, validate_sender_identity
from app.services.email_templates import render_email_template


@pytest.fixture()
def isolated_domain_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    tables = [
        Tenant.__table__,
        SchoolProfile.__table__,
        User.__table__,
        TenantDomain.__table__,
        WebsiteConfig.__table__,
        AuditLog.__table__,
    ]
    Base.metadata.create_all(bind=engine, tables=tables)
    SessionTesting = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionTesting()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine, tables=tables)


def _seed_school(db, name: str, domain_code: str, tenant_id: str | None = None):
    tid = uuid.UUID(tenant_id) if tenant_id else uuid.uuid4()
    uid = uuid.uuid4()
    t = Tenant(id=tid, school_name=name, domain=domain_code, is_active=True)
    db.add(t)
    db.add(
        SchoolProfile(
            tenant_id=str(tid),
            school_name=name,
            address="Banani, Dhaka",
            contact_phone="+8801700000000",
            contact_email="office@kidsshine.example",
            academic_year="2026",
            tagline="Inspiring Young Minds",
            eiin_or_code="KSIS-101",
        )
    )
    db.add(
        User(
            id=uid,
            tenant_id=tid,
            email=f"admin+{domain_code}@educationosbd.com",
            password_hash="hashed",
            role="admin",
            is_active=True,
        )
    )
    db.commit()
    return str(tid), str(uid)


def test_hostname_and_slug_normalization_security():
    assert normalize_hostname("https://KidsShineBD.com:443/login?x=1.") == "kidsshinebd.com"
    assert normalize_subdomain_slug("Kids-Shine") == "kids-shine"

    with pytest.raises(ValueError):
        normalize_hostname("127.0.0.1")
    with pytest.raises(ValueError):
        normalize_hostname("*.kidsshinebd.com")
    with pytest.raises(ValueError):
        normalize_subdomain_slug("www")
    with pytest.raises(ValueError):
        normalize_subdomain_slug("api")
    with pytest.raises(ValueError):
        normalize_subdomain_slug("ab")


def test_ksis_subdomain_custom_domain_verification_canonical_and_unknown_404(isolated_domain_db):
    ksis_tid, ksis_uid = _seed_school(
        isolated_domain_db,
        "Kids Shine International School",
        "kidsshinebd.com",
        tenant_id="1dcd99ff-0c62-4a45-a6d9-a06a6b5b3b31",
    )
    other_tid, other_uid = _seed_school(isolated_domain_db, "ABC Academy", "abcacademy")

    # Register KSIS subdomain kids-shine.educationosbd.com
    sub_row = register_platform_subdomain(
        isolated_domain_db, tenant_id=ksis_tid, slug="kids-shine", actor_id=ksis_uid, set_primary=True
    )
    assert sub_row.domain == "kids-shine.educationosbd.com"
    assert sub_row.status == "active"
    assert sub_row.ssl_status == "active"
    assert sub_row.is_primary is True

    # Register KSIS custom domains (pending verification initially!)
    custom_root = register_custom_domain(
        isolated_domain_db, tenant_id=ksis_tid, raw_domain="kidsshinebd.com", actor_id=ksis_uid
    )
    custom_www = register_custom_domain(
        isolated_domain_db, tenant_id=ksis_tid, raw_domain="www.kidsshinebd.com", actor_id=ksis_uid
    )
    assert custom_root.verification_status == "pending"
    assert custom_root.status == "pending"
    assert custom_root.ssl_status == "pending"

    def _override_db():
        yield isolated_domain_db

    app.dependency_overrides[get_public_db] = _override_db
    app.dependency_overrides[get_tenant_scoped_db] = _override_db
    try:
        client = TestClient(app)

        # 1. KSIS subdomain resolves cleanly with school branding
        r_sub = client.get("/api/v1/domains/resolve?hostname=kids-shine.educationosbd.com")
        assert r_sub.status_code == 200
        d_sub = r_sub.json()
        assert d_sub["tenant_id"] == ksis_tid
        assert d_sub["school_name"] == "Kids Shine International School"
        assert d_sub["should_redirect"] is False

        # 2. Unverified custom domain MUST NOT resolve (404)
        r_unverified = client.get("/api/v1/domains/resolve?hostname=kidsshinebd.com")
        assert r_unverified.status_code == 404

        # 3. Unknown hostname MUST return safe 404
        r_unknown = client.get("/api/v1/domains/resolve?hostname=unknown-school.educationosbd.com")
        assert r_unknown.status_code == 404
        r_unknown2 = client.get("/api/v1/domains/resolve?hostname=nonexistent-domain.org")
        assert r_unknown2.status_code == 404

        # 4. Duplicate registration & takeover attempt by another tenant blocked (409)
        ksis_headers = {
            "Authorization": f"Bearer {create_access_token({'sub': ksis_uid, 'tenant_id': ksis_tid, 'role': 'admin'})}"
        }
        other_headers = {
            "Authorization": f"Bearer {create_access_token({'sub': other_uid, 'tenant_id': other_tid, 'role': 'admin'})}"
        }
        r_takeover_sub = client.post(
            "/api/v1/domains/subdomain",
            json={"slug": "kids-shine"},
            headers=other_headers,
        )
        assert r_takeover_sub.status_code == 409

        r_takeover_custom = client.post(
            "/api/v1/domains/custom",
            json={"domain": "kidsshinebd.com"},
            headers=other_headers,
        )
        assert r_takeover_custom.status_code == 409

        # Cross-tenant verify/delete/primary attempt returns 404 (isolated)
        r_cross_del = client.delete(f"/api/v1/domains/{custom_root.id}", headers=other_headers)
        assert r_cross_del.status_code == 404

        # 5. Primary switch before verification MUST fail (400)
        r_premature = client.post(f"/api/v1/domains/{custom_root.id}/primary", headers=ksis_headers)
        assert r_premature.status_code == 400

        # 6. Failed DNS lookup keeps domain pending
        fail_res = verify_domain_ownership(
            isolated_domain_db,
            tenant_id=ksis_tid,
            domain_id=custom_root.id,
            dns_resolver=lambda fqdn, rtype: [],
            tls_checker=lambda h: ("pending", "no cert"),
        )
        assert fail_res["verified"] is False
        assert fail_res["domain"].status == "pending"

        # 7. Real TXT match + CNAME routing activates custom domain; TLS checked truthfully
        def good_dns(fqdn: str, rtype: str):
            if rtype == "TXT" and fqdn == f"{TXT_CHALLENGE_PREFIX}.kidsshinebd.com":
                return [custom_root.verification_token]
            if rtype == "CNAME" and fqdn == "kidsshinebd.com":
                return [DNS_CNAME_TARGET]
            if rtype == "TXT" and fqdn == f"{TXT_CHALLENGE_PREFIX}.www.kidsshinebd.com":
                return [custom_www.verification_token]
            if rtype == "CNAME" and fqdn == "www.kidsshinebd.com":
                return [DNS_CNAME_TARGET]
            return []

        ok_root = verify_domain_ownership(
            isolated_domain_db,
            tenant_id=ksis_tid,
            domain_id=custom_root.id,
            dns_resolver=good_dns,
            tls_checker=lambda h: ("pending", "waiting for edge certificate"),
        )
        assert ok_root["verified"] is True
        assert ok_root["routing_ready"] is True
        assert ok_root["domain"].status == "active"
        # SSL was NOT faked as active!
        assert ok_root["domain"].ssl_status == "pending"

        # Now TLS succeeds via check_domain_ssl_status
        ssl_checked = check_domain_ssl_status(
            isolated_domain_db,
            tenant_id=ksis_tid,
            domain_id=custom_root.id,
            tls_checker=lambda h: ("active", None),
        )
        assert ssl_checked.ssl_status == "active"

        verify_domain_ownership(
            isolated_domain_db,
            tenant_id=ksis_tid,
            domain_id=custom_www.id,
            dns_resolver=good_dns,
            tls_checker=lambda h: ("active", None),
        )

        # Promote www.kidsshinebd.com as primary -> kids-shine.educationosbd.com & kidsshinebd.com redirect!
        set_primary_domain(isolated_domain_db, tenant_id=ksis_tid, domain_id=custom_www.id)

        r_redirect_sub = client.get("/api/v1/domains/resolve?hostname=kids-shine.educationosbd.com")
        assert r_redirect_sub.status_code == 200
        assert r_redirect_sub.json()["should_redirect"] is True
        assert r_redirect_sub.json()["canonical_hostname"] == "www.kidsshinebd.com"

        r_redirect_apex = client.get("/api/v1/domains/resolve?hostname=kidsshinebd.com")
        assert r_redirect_apex.status_code == 200
        assert r_redirect_apex.json()["should_redirect"] is True
        assert r_redirect_apex.json()["canonical_hostname"] == "www.kidsshinebd.com"

        r_primary = client.get("/api/v1/domains/resolve?hostname=www.kidsshinebd.com")
        assert r_primary.status_code == 200
        assert r_primary.json()["should_redirect"] is False
        assert r_primary.json()["is_primary"] is True

        # 8. Hostname alone MUST NEVER authorize protected endpoints without valid JWT
        r_unauth_dash = client.get(
            "/api/v1/dashboard/metrics",
            headers={"Host": "www.kidsshinebd.com", "X-Tenant-ID": ksis_tid},
        )
        assert r_unauth_dash.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_expired_verification_token_rejected_and_dynamic_cors(isolated_domain_db, monkeypatch):
    tid, uid = _seed_school(isolated_domain_db, "Sunrise School", "sunrise")
    row = register_custom_domain(isolated_domain_db, tenant_id=tid, raw_domain="sunrise-edu.bd", actor_id=uid)
    row.verification_expires_at = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=5)
    isolated_domain_db.commit()

    exp_res = verify_domain_ownership(
        isolated_domain_db,
        tenant_id=tid,
        domain_id=row.id,
        dns_resolver=lambda fqdn, rtype: [row.verification_token],
    )
    assert exp_res["verified"] is False
    assert exp_res["domain"].verification_status == "expired"
    assert exp_res["domain"].status == "failed"

    # Dynamic CORS allows active verified custom domains & blocks unverified/evil domains
    sub = register_platform_subdomain(isolated_domain_db, tenant_id=tid, slug="sunrise-school", actor_id=uid)
    row2 = register_custom_domain(isolated_domain_db, tenant_id=tid, raw_domain="portal.sunrise.com.bd", actor_id=uid)
    verify_domain_ownership(
        isolated_domain_db,
        tenant_id=tid,
        domain_id=row2.id,
        dns_resolver=lambda fqdn, rtype: [row2.verification_token] if rtype == "TXT" else [DNS_CNAME_TARGET],
        tls_checker=lambda h: ("active", None),
    )

    from app.core import database as db_mod
    from sqlalchemy.orm import sessionmaker as sm

    TestingSessionLocal = sm(autocommit=False, autoflush=False, bind=isolated_domain_db.get_bind())
    monkeypatch.setattr(db_mod, "SessionLocal", TestingSessionLocal)
    invalidate_domain_cors_cache()

    assert sub.domain == "sunrise-school.educationosbd.com"
    assert is_allowed_dynamic_origin("https://portal.sunrise.com.bd") is True
    assert is_allowed_dynamic_origin("http://portal.sunrise.com.bd") is False  # HTTPS required
    assert is_allowed_dynamic_origin("https://unverified-attacker.com") is False

    # Preflight OPTIONS through ASGI app confirms dynamic custom domain CORS works live
    client = TestClient(app)
    r_opt_ok = client.options(
        "/api/v1/domains/resolve",
        headers={
            "Origin": "https://portal.sunrise.com.bd",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert r_opt_ok.status_code == 200
    assert r_opt_ok.headers.get("access-control-allow-origin") == "https://portal.sunrise.com.bd"

    r_opt_sub = client.options(
        "/api/v1/auth/staff",
        headers={
            "Origin": "https://kids-shine.educationosbd.com",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,authorization",
        },
    )
    assert r_opt_sub.status_code == 200
    assert r_opt_sub.headers.get("access-control-allow-origin") == "https://kids-shine.educationosbd.com"


def test_email_identity_policy_support_admin_and_reply_to():
    assert "support@educationosbd.com" in validate_sender_identity("EducationOS Support <support@educationosbd.com>")
    assert "admin@educationosbd.com" in validate_sender_identity("EducationOS Admin <admin@educationosbd.com>")

    sec = render_email_template("security_alert", {"event_title": "Password Changed"})
    assert sec.category == EmailCategory.SECURITY
    assert sec.reply_to == "security@educationosbd.com"

    bill = render_email_template("payment_receipt", {"invoice_number": "INV-99", "amount": "2490.00"})
    assert bill.category == EmailCategory.BILLING
    assert bill.reply_to == "billing@educationosbd.com"

    reg = render_email_template("school_registration_confirmation", {"school_name": "KSIS", "school_code": "KSIS"})
    assert reg.category == EmailCategory.TRANSACTIONAL
    assert reg.reply_to == "support@educationosbd.com"


def test_dual_host_www_canonical_redirect_and_masked_verification_secret(isolated_domain_db):
    tid = uuid.uuid4()
    admin_uid = uuid.uuid4()
    cm_uid = uuid.uuid4()
    isolated_domain_db.add(
        Tenant(id=tid, school_name="Dual Host Academy", domain="dualhost.local", is_active=True)
    )
    isolated_domain_db.add(
        SchoolProfile(tenant_id=str(tid), school_name="Dual Host Academy", academic_year="2026-27")
    )
    isolated_domain_db.add_all([
        User(id=admin_uid, tenant_id=tid, email="admin@dualhost.test", password_hash="x", role="admin", is_active=True),
        User(id=cm_uid, tenant_id=tid, email="cm@dualhost.test", password_hash="x", role="content_manager", is_active=True),
    ])
    isolated_domain_db.add(
        WebsiteConfig(
            tenant_id=str(tid),
            slug="dualhost",
            workflow_status="PUBLISHED",
            is_published=True,
            published_snapshot={"brand_identity": {"school_name": "Dual Host Academy"}},
            brand_identity={"school_name": "Dual Host Academy"},
        )
    )
    isolated_domain_db.commit()

    sub = register_platform_subdomain(isolated_domain_db, tenant_id=tid, slug="dualhost", actor_id=str(admin_uid))
    apex = register_custom_domain(isolated_domain_db, tenant_id=tid, raw_domain="dualhostbd.com", actor_id=str(admin_uid))
    www_alias = register_custom_domain(isolated_domain_db, tenant_id=tid, raw_domain="www.dualhostbd.com", actor_id=str(admin_uid))

    def _override():
        yield isolated_domain_db

    app.dependency_overrides[get_tenant_scoped_db] = _override
    app.dependency_overrides[get_public_db] = _override
    try:
        client = TestClient(app)
        admin_hdrs = {
            "Authorization": f"Bearer {create_access_token({'sub': str(admin_uid), 'user_id': str(admin_uid), 'tenant_id': str(tid), 'role': 'admin'})}",
            "X-Tenant-ID": str(tid),
        }
        cm_hdrs = {
            "Authorization": f"Bearer {create_access_token({'sub': str(cm_uid), 'user_id': str(cm_uid), 'tenant_id': str(tid), 'role': 'content_manager'})}",
            "X-Tenant-ID": str(tid),
        }

        # Before verification: admin sees TXT challenge inside dns_instructions, never top-level verification_token
        r_admin_pre = client.get("/api/v1/domains", headers=admin_hdrs)
        assert r_admin_pre.status_code == 200
        apex_pre = next(d for d in r_admin_pre.json()["domains"] if d["domain"] == "dualhostbd.com")
        assert "verification_token" not in apex_pre
        assert apex_pre["dns_instructions"]["txt_value"] == apex.verification_token

        # Content manager read-only view masks raw txt_value
        r_cm = client.get("/api/v1/domains", headers=cm_hdrs)
        assert r_cm.status_code == 200
        apex_cm = next(d for d in r_cm.json()["domains"] if d["domain"] == "dualhostbd.com")
        assert apex_cm["dns_instructions"]["txt_value"] is None

        # Verify both apex and www, then promote apex to primary
        verify_domain_ownership(
            isolated_domain_db,
            tenant_id=tid,
            domain_id=apex.id,
            dns_resolver=lambda fqdn, rtype: [apex.verification_token] if rtype == "TXT" else [DNS_CNAME_TARGET],
            tls_checker=lambda h: ("active", None),
        )
        verify_domain_ownership(
            isolated_domain_db,
            tenant_id=tid,
            domain_id=www_alias.id,
            dns_resolver=lambda fqdn, rtype: [www_alias.verification_token] if rtype == "TXT" else [DNS_CNAME_TARGET],
            tls_checker=lambda h: ("active", None),
        )
        set_primary_domain(isolated_domain_db, tenant_id=tid, domain_id=apex.id)

        # After verification, admin API omits raw TXT challenge secret
        r_admin_post = client.get("/api/v1/domains", headers=admin_hdrs)
        assert r_admin_post.status_code == 200
        apex_post = next(d for d in r_admin_post.json()["domains"] if d["domain"] == "dualhostbd.com")
        assert apex_post["dns_instructions"]["txt_value"] is None

        # Primary apex serves directly without redirect
        res_apex = client.get("/api/v1/domains/resolve?hostname=dualhostbd.com")
        assert res_apex.status_code == 200
        assert res_apex.json()["should_redirect"] is False
        assert res_apex.json()["canonical_hostname"] == "dualhostbd.com"
        assert res_apex.json()["website_slug"] == "dualhost"

        # www alias points to canonical primary
        res_www = client.get("/api/v1/domains/resolve?hostname=www.dualhostbd.com")
        assert res_www.status_code == 200
        assert res_www.json()["should_redirect"] is True
        assert res_www.json()["canonical_hostname"] == "dualhostbd.com"

        # Platform subdomain resolves to same tenant & published website
        res_sub = client.get(f"/api/v1/domains/resolve?hostname={sub.domain}")
        assert res_sub.status_code == 200
        assert res_sub.json()["domain_type"] == "platform_subdomain"
        assert res_sub.json()["canonical_hostname"] == "dualhostbd.com"
        assert res_sub.json()["website_slug"] == "dualhost"
        assert res_sub.json()["website_published"] is True

        # Dedicated admin.<domain> entry resolves to tenant without forcing marketing-site redirect
        admin_sub = register_custom_domain(isolated_domain_db, tenant_id=tid, raw_domain="admin.dualhostbd.com", actor_id=str(admin_uid))
        verify_domain_ownership(
            isolated_domain_db,
            tenant_id=tid,
            domain_id=admin_sub.id,
            dns_resolver=lambda fqdn, rtype: [admin_sub.verification_token] if rtype == "TXT" else [DNS_CNAME_TARGET],
            tls_checker=lambda h: ("active", None),
        )
        res_admin_host = client.get("/api/v1/domains/resolve?hostname=admin.dualhostbd.com")
        assert res_admin_host.status_code == 200
        assert res_admin_host.json()["should_redirect"] is False
        assert res_admin_host.json()["tenant_id"] == str(tid)

        # include_www works for Bangladeshi 2nd-level TLDs (.edu.bd, .com.bd)
        r_edu_bd = client.post(
            "/api/v1/domains/custom",
            json={"domain": "dualhost.edu.bd", "verification_method": "DNS_TXT", "include_www": True},
            headers=admin_hdrs,
        )
        assert r_edu_bd.status_code == 201, r_edu_bd.text
        edu_data = r_edu_bd.json()
        assert edu_data["domain"]["domain"] == "dualhost.edu.bd"
        assert edu_data["www_domain"]["domain"] == "www.dualhost.edu.bd"
    finally:
        app.dependency_overrides.clear()
