import json
from fastapi.testclient import TestClient


def test_sse_streaming_chat_emits_meta_delta_done_events(client: TestClient) -> None:
    reg = client.post(
        "/api/auth/register",
        json={"email": "stream@nexus.io", "full_name": "Stream Lead", "password": "StrongPass!2026"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    ws_id = client.get("/api/workspaces", headers=headers).json()[0]["id"]
    assert client.post(f"/api/workspaces/{ws_id}/seed", headers=headers).status_code == 200

    with client.stream(
        "POST",
        f"/api/workspaces/{ws_id}/chat/stream",
        headers=headers,
        json={"query": "How does Reciprocal Rank Fusion RRF prevent unsupported claims?"},
    ) as resp:
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]
        events = []
        for line in resp.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))

    types = [ev["type"] for ev in events]
    assert types[0] == "meta"
    assert "delta" in types
    assert types[-1] == "done"
    assert events[0]["grounded"] is True
    assert len(events[0]["citations"]) >= 1
    assert events[-1]["assistant_message"]["content"]
