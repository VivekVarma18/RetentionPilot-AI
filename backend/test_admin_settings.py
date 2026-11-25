"""
Backend test suite for RetentionPilot AI Phase 8: Settings & User Management.
Covers all 18 security, RBAC, lifecycle, persistence, and audit criteria from Section 33.
"""
from __future__ import annotations

import hashlib
import uuid

from fastapi.testclient import TestClient

from app.config import CSV_PRIORITIZATION, MODEL_PATH
from app.import_storage import get_import_storage
from app.main import app

client = TestClient(app)
EXPECTED_CHURN_MODEL_SHA256 = "f7ccb9d37564d92483e138d4d352c976af125dfd02697224b23f6b6e2e619f30"


def _login(username: str, password: str):
    return client.post("/api/auth/login", data={"username": username, "password": password})


def _auth_header(username: str, password: str) -> dict:
    r = _login(username, password)
    assert r.status_code == 200, f"Login failed for {username}: {r.text}"
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _cleanup_phase8_test_records(usernames: list[str]):
    storage = get_import_storage()
    con = storage.connect()
    try:
        for u in usernames:
            con.execute("DELETE FROM app_users WHERE LOWER(username) = LOWER(?)", [u])
        con.execute("DELETE FROM security_audit_logs WHERE target_id != 'USR-0001' OR action = 'SETTINGS_UPDATED'")
        con.execute("DELETE FROM app_settings")
    finally:
        con.close()


def test_1_to_9_user_crud_validation_hashing_and_token_revocation():
    admin_hdr = _auth_header("admin", "RetentionAdmin2026!")
    uname = f"analyst.{uuid.uuid4().hex[:6]}"
    email = f"{uname}@retentionpilot.local"

    try:
        # 1. List users cleanly without password hashes
        ls = client.get("/api/users", headers=admin_hdr)
        assert ls.status_code == 200
        payload = ls.json()
        assert payload["total"] >= 2
        assert "hashed_password" not in ls.text

        # 8. Weak password rejected
        weak = client.post(
            "/api/users",
            headers=admin_hdr,
            json={
                "username": uname,
                "display_name": "Weak Test",
                "email": email,
                "role": "retention_manager",
                "password": "short",
            },
        )
        assert weak.status_code in (400, 422)

        # 2 & 6. Create user -> hashes password & logs in
        cr = client.post(
            "/api/users",
            headers=admin_hdr,
            json={
                "username": uname,
                "display_name": "Temp Retention Analyst",
                "email": email,
                "role": "retention_manager",
                "password": "ValidPass2026!",
            },
        )
        assert cr.status_code == 201
        created = cr.json()
        uid = created["user_id"]
        assert "hashed_password" not in cr.text

        # Appears in active Retention Action Center assignees
        assignees = client.get("/api/actions/assignees", headers=admin_hdr).json()
        assert any(a["username"] == uname for a in assignees)

        # 9. Duplicate username and email rejected cleanly (409)
        dup_u = client.post(
            "/api/users",
            headers=admin_hdr,
            json={
                "username": uname,
                "display_name": "Dup User",
                "email": f"other_{email}",
                "role": "retention_manager",
                "password": "ValidPass2026!",
            },
        )
        assert dup_u.status_code == 409

        dup_e = client.post(
            "/api/users",
            headers=admin_hdr,
            json={
                "username": f"other_{uname}",
                "display_name": "Dup Email",
                "email": email,
                "role": "retention_manager",
                "password": "ValidPass2026!",
            },
        )
        assert dup_e.status_code == 409

        # Login with new user succeeds + token valid
        user_login = _login(uname, "ValidPass2026!")
        assert user_login.status_code == 200
        u_tok1 = user_login.json()["access_token"]
        u_hdr1 = {"Authorization": f"Bearer {u_tok1}"}
        assert client.get("/api/auth/me", headers=u_hdr1).status_code == 200

        # 3 & 4. Update user details & role
        upd = client.patch(
            f"/api/users/{uid}",
            headers=admin_hdr,
            json={"display_name": "Updated Analyst", "role": "admin"},
        )
        assert upd.status_code == 200
        assert upd.json()["display_name"] == "Updated Analyst"
        assert upd.json()["role"] == "admin"

        # 14. Role change revoked u_tok1 immediately
        assert client.get("/api/auth/me", headers=u_hdr1).status_code == 401

        # Re-login & demote back to retention_manager
        u_hdr2 = _auth_header(uname, "ValidPass2026!")
        assert client.patch(f"/api/users/{uid}", headers=admin_hdr, json={"role": "retention_manager"}).status_code == 200
        assert client.get("/api/auth/me", headers=u_hdr2).status_code == 401

        # 7. User updates own profile & changes own password -> invalidates prior token
        u_hdr3 = _auth_header(uname, "ValidPass2026!")
        prof = client.patch(
            "/api/settings/profile",
            headers=u_hdr3,
            json={"display_name": "Self Renamed Analyst", "email": email},
        )
        assert prof.status_code == 200
        assert prof.json()["display_name"] == "Self Renamed Analyst"

        bad_pw = client.post(
            "/api/settings/profile/password",
            headers=u_hdr3,
            json={
                "current_password": "WrongOldPassword!",
                "new_password": "NewStrongPass2026!",
                "confirm_password": "NewStrongPass2026!",
            },
        )
        assert bad_pw.status_code == 400

        good_pw = client.post(
            "/api/settings/profile/password",
            headers=u_hdr3,
            json={
                "current_password": "ValidPass2026!",
                "new_password": "NewStrongPass2026!",
                "confirm_password": "NewStrongPass2026!",
            },
        )
        assert good_pw.status_code == 200
        u_hdr4 = {"Authorization": f"Bearer {good_pw.json()['access_token']}"}
        assert client.get("/api/auth/me", headers=u_hdr3).status_code == 401
        assert client.get("/api/auth/me", headers=u_hdr4).status_code == 200

        # 5. Admin deactivate revokes sessions & blocks login; re-activate restores
        deact = client.patch(f"/api/users/{uid}/status", headers=admin_hdr, json={"is_active": False})
        assert deact.status_code == 200
        assert deact.json()["is_active"] is False
        assert client.get("/api/auth/me", headers=u_hdr4).status_code == 401
        assert _login(uname, "NewStrongPass2026!").status_code == 403

        react = client.patch(f"/api/users/{uid}/status", headers=admin_hdr, json={"is_active": True})
        assert react.status_code == 200
        assert _login(uname, "NewStrongPass2026!").status_code == 200

        # Admin password reset works & invalidates active sessions
        u_hdr5 = _auth_header(uname, "NewStrongPass2026!")
        rst = client.post(
            f"/api/users/{uid}/reset-password",
            headers=admin_hdr,
            json={"new_password": "ResetStrong2026!", "confirm_password": "ResetStrong2026!"},
        )
        assert rst.status_code == 200
        assert client.get("/api/auth/me", headers=u_hdr5).status_code == 401
        assert _login(uname, "ResetStrong2026!").status_code == 200
    finally:
        _cleanup_phase8_test_records([uname])


def test_10_to_18_rbac_self_lockout_last_admin_settings_and_audit_log():
    admin_hdr = _auth_header("admin", "RetentionAdmin2026!")
    mgr_hdr = _auth_header("retention.manager", "RetentionMgr2026!")

    try:
        # 10 & 11 & 17. Retention manager denied all admin user/settings/audit endpoints
        assert client.get("/api/users", headers=mgr_hdr).status_code == 403
        assert client.post(
            "/api/users",
            headers=mgr_hdr,
            json={
                "username": "forbidden.user",
                "display_name": "Forbidden",
                "email": "forbidden@retentionpilot.local",
                "role": "retention_manager",
                "password": "ValidPass2026!",
            },
        ).status_code == 403
        assert client.get("/api/settings/audit-logs", headers=mgr_hdr).status_code == 403
        assert client.get("/api/users/roles/matrix", headers=mgr_hdr).status_code == 200

        cur_settings = client.get("/api/settings", headers=mgr_hdr)
        assert cur_settings.status_code == 200
        assert cur_settings.json()["read_only_for_role"] is True

        # Mgr denied settings PUT
        assert client.put("/api/settings", headers=mgr_hdr, json=cur_settings.json()["settings"]).status_code == 403

        # 12 & 13. Last-admin & self-lockout protection
        assert client.patch("/api/users/USR-0001/status", headers=admin_hdr, json={"is_active": False}).status_code == 400
        assert client.patch("/api/users/USR-0001", headers=admin_hdr, json={"role": "retention_manager"}).status_code == 400

        # 15. Functional settings persistence
        base_cfg = cur_settings.json()["settings"]
        updated_cfg = dict(base_cfg, max_import_file_mb=5, min_password_length=10, timezone="Asia/Kolkata")
        save_res = client.put("/api/settings", headers=admin_hdr, json=updated_cfg)
        assert save_res.status_code == 200
        assert save_res.json()["settings"]["max_import_file_mb"] == 5
        assert save_res.json()["settings"]["timezone"] == "Asia/Kolkata"

        # Verify Data Import actually enforces tightened 5 MB limit when setting is 5
        oversized_for_5mb = b"organization_id\n" + b"100001\n" * 900000  # ~6.3 MB
        imp_res = client.post(
            "/api/imports/validate",
            headers=admin_hdr,
            files={"file": ("six_mb.csv", oversized_for_5mb, "text/csv")},
        )
        assert imp_res.status_code == 413

        # 16. Audit logs persisted without secrets
        aud_res = client.get("/api/settings/audit-logs", headers=admin_hdr)
        assert aud_res.status_code == 200
        aud_items = aud_res.json()["items"]
        assert any(a["action"] == "SETTINGS_UPDATED" for a in aud_items)
        assert "RetentionAdmin2026!" not in aud_res.text

        # 18. Existing auth & canonical model/dataset intact
        assert _login("admin", "RetentionAdmin2026!").status_code == 200
        assert _login("retention.manager", "RetentionMgr2026!").status_code == 200
        assert hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest() == EXPECTED_CHURN_MODEL_SHA256
        with open(CSV_PRIORITIZATION, "r", encoding="utf-8") as fh:
            assert sum(1 for _ in fh) - 1 == 1918
    finally:
        _cleanup_phase8_test_records([])
