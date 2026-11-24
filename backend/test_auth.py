import sys
import os
sys.path.insert(0, os.path.abspath("backend"))

from starlette.testclient import TestClient
from app.main import app

def test_auth_workflow():
    client = TestClient(app)
    print("=" * 70)
    print("RUNNING AUTHENTICATION ENDPOINT TESTS")
    print("=" * 70)

    # 1. Admin login
    res = client.post("/api/auth/login", data={"username": "admin", "password": "RetentionAdmin2026!"})
    assert res.status_code == 200, f"Admin login failed: {res.status_code} {res.text}"
    data = res.json()
    token = data["access_token"]
    assert token, "No access token returned"
    assert data["token_type"] == "bearer"
    assert data["role"] == "admin"
    print(f"   [PASS] Admin login: {data['display_name']} ({data['role']})")

    # 2. GET /api/auth/me with Bearer token
    headers = {"Authorization": f"Bearer {token}"}
    res_me = client.get("/api/auth/me", headers=headers)
    assert res_me.status_code == 200, f"GET /api/auth/me failed: {res_me.status_code}"
    me_data = res_me.json()
    assert me_data["username"] == "admin"
    assert me_data["role"] == "admin"
    print(f"   [PASS] GET /api/auth/me verified for {me_data['username']}")

    # 3. Manager login
    res_mgr = client.post("/api/auth/login", data={"username": "retention.manager", "password": "RetentionMgr2026!"})
    assert res_mgr.status_code == 200
    mgr_data = res_mgr.json()
    assert mgr_data["role"] == "retention_manager"
    print(f"   [PASS] Manager login: {mgr_data['display_name']} ({mgr_data['role']})")

    # 4. Invalid credentials rejected
    res_bad = client.post("/api/auth/login", data={"username": "admin", "password": "WrongPassword!"})
    assert res_bad.status_code == 401
    print("   [PASS] Bad password rejected with 401 Unauthorized")

    # 5. Non-existent user rejected
    res_no_user = client.post("/api/auth/login", data={"username": "unknown_user", "password": "AnyPassword!"})
    assert res_no_user.status_code == 401
    print("   [PASS] Non-existent user rejected with 401 Unauthorized")

    # 6. Unauthorized /api/auth/me without token
    res_unauth = client.get("/api/auth/me")
    assert res_unauth.status_code == 401
    print("   [PASS] GET /api/auth/me rejected without token (401)")

    # 7. Logout endpoint
    res_logout = client.post("/api/auth/logout", headers=headers)
    assert res_logout.status_code == 200
    print("   [PASS] POST /api/auth/logout succeeds (200)")

    print("=" * 70)
    print("ALL AUTHENTICATION TESTS PASSED SUCCESSFULLY!")
    print("=" * 70)

if __name__ == "__main__":
    test_auth_workflow()
