from fastapi.testclient import TestClient


def _bootstrap(client: TestClient) -> tuple[dict, int]:
    resp = client.post(
        "/api/auth/register",
        json={"email": "chatadmin@example.com", "full_name": "Chat Admin", "password": "StrongPass!2026"},
    )
    headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}
    ws_id = client.get("/api/workspaces", headers=headers).json()[0]["id"]
    assert client.post(f"/api/workspaces/{ws_id}/seed", headers=headers).status_code == 200
    return headers, ws_id


def test_grounded_chat_citations_and_insufficient_evidence(client: TestClient) -> None:
    headers, ws_id = _bootstrap(client)

    good_chat = client.post(
        f"/api/workspaces/{ws_id}/chat",
        headers=headers,
        json={"query": "How are API keys hashed and what prefix do they use?"},
    )
    assert good_chat.status_code == 200
    body = good_chat.json()
    assert body["assistant_message"]["grounded"] is True
    assert len(body["assistant_message"]["citations"]) >= 1
    assert "[1]" in body["assistant_message"]["content"]

    session_id = body["session_id"]

    # Unrelated question should trigger strict insufficient-evidence threshold
    off_topic = client.post(
        f"/api/workspaces/{ws_id}/chat",
        headers=headers,
        json={"session_id": session_id, "query": "Give me a banana bread baking temperature recipe in Celsius"},
    )
    assert off_topic.status_code == 200
    off_body = off_topic.json()
    assert off_body["assistant_message"]["grounded"] is False
    assert off_body["synthesis_mode"] == "insufficient_evidence"
    assert off_body["assistant_message"]["citations"] == []

    analytics_resp = client.get(f"/api/workspaces/{ws_id}/analytics", headers=headers)
    assert analytics_resp.status_code == 200
    summary = analytics_resp.json()["summary"]
    assert summary["documents"] == 3
    assert summary["chat_queries"] == 2
    assert summary["grounded_rate_pct"] == 50.0


def test_api_key_lifecycle_and_revocation(client: TestClient) -> None:
    headers, ws_id = _bootstrap(client)

    key_resp = client.post(
        f"/api/workspaces/{ws_id}/api-keys",
        headers=headers,
        json={"name": "CI Automation Client"},
    )
    assert key_resp.status_code == 201
    raw_key = key_resp.json()["raw_key"]
    key_id = key_resp.json()["api_key"]["id"]
    assert raw_key.startswith("nxs_live_")

    # Use X-API-Key to chat without JWT
    api_chat = client.post(
        f"/api/workspaces/{ws_id}/chat",
        headers={"X-API-Key": raw_key},
        json={"query": "What is the max upload size and rate limiter status code?"},
    )
    assert api_chat.status_code == 200
    assert api_chat.json()["assistant_message"]["grounded"] is True

    # Revoke key
    rev_resp = client.post(f"/api/workspaces/{ws_id}/api-keys/{key_id}/revoke", headers=headers)
    assert rev_resp.status_code == 200
    assert rev_resp.json()["is_revoked"] is True

    denied = client.post(
        f"/api/workspaces/{ws_id}/chat",
        headers={"X-API-Key": raw_key},
        json={"query": "Still working?"},
    )
    assert denied.status_code == 401
