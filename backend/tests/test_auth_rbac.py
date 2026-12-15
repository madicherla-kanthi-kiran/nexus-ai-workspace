from fastapi.testclient import TestClient


def _register_and_headers(client: TestClient, email: str, name: str, password: str = "StrongPass!2026") -> dict:
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": name, "password": password},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_register_login_and_workspace_bootstrap(client: TestClient) -> None:
    headers = _register_and_headers(client, "kanthi@example.com", "Kanthi Kiran")

    me_resp = client.get("/api/auth/me", headers=headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "kanthi@example.com"

    ws_resp = client.get("/api/workspaces", headers=headers)
    assert ws_resp.status_code == 200
    workspaces = ws_resp.json()
    assert len(workspaces) == 1
    assert workspaces[0]["role"] == "owner"

    login_resp = client.post(
        "/api/auth/login",
        json={"email": "kanthi@example.com", "password": "StrongPass!2026"},
    )
    assert login_resp.status_code == 200
    assert "access_token" in login_resp.json()


def test_rbac_viewer_cannot_mutate_and_nonmember_denied(client: TestClient) -> None:
    owner_headers = _register_and_headers(client, "owner@example.com", "Owner User")
    viewer_headers = _register_and_headers(client, "viewer@example.com", "Viewer User")
    outsider_headers = _register_and_headers(client, "outsider@example.com", "Outsider User")

    ws_id = client.get("/api/workspaces", headers=owner_headers).json()[0]["id"]

    add_resp = client.post(
        f"/api/workspaces/{ws_id}/members",
        headers=owner_headers,
        json={"email": "viewer@example.com", "role": "viewer"},
    )
    assert add_resp.status_code == 201

    # Viewer can read workspaces & docs
    assert client.get(f"/api/workspaces/{ws_id}/documents", headers=viewer_headers).status_code == 200

    # Viewer cannot upload docs or create API keys
    deny_doc = client.post(
        f"/api/workspaces/{ws_id}/documents",
        headers=viewer_headers,
        json={"title": "Denied Doc", "content": "This should fail for viewers.", "source_type": "text"},
    )
    assert deny_doc.status_code == 403

    deny_key = client.post(
        f"/api/workspaces/{ws_id}/api-keys",
        headers=viewer_headers,
        json={"name": "viewer-key"},
    )
    assert deny_key.status_code == 403

    # Outsider cannot even list workspace documents
    assert client.get(f"/api/workspaces/{ws_id}/documents", headers=outsider_headers).status_code == 403
