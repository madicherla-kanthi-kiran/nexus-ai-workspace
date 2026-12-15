from fastapi.testclient import TestClient


def _setup_owner_ws(client: TestClient) -> tuple[dict, int]:
    resp = client.post(
        "/api/auth/register",
        json={"email": "ragowner@example.com", "full_name": "Rag Owner", "password": "StrongPass!2026"},
    )
    assert resp.status_code == 201
    headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}
    ws_id = client.get("/api/workspaces", headers=headers).json()[0]["id"]
    return headers, ws_id


def test_seed_ingest_upload_and_hybrid_search(client: TestClient) -> None:
    headers, ws_id = _setup_owner_ws(client)

    seed_resp = client.post(f"/api/workspaces/{ws_id}/seed", headers=headers)
    assert seed_resp.status_code == 200
    assert len(seed_resp.json()) == 3

    upload_resp = client.post(
        f"/api/workspaces/{ws_id}/documents/upload",
        headers=headers,
        files={"file": ("hvac_policy.md", b"Chiller COP baseline is 5.2 with 19% HVAC optimization gain.", "text/markdown")},
        data={"title": "HVAC Optimization Spec"},
    )
    assert upload_resp.status_code == 201
    doc_id = upload_resp.json()["id"]

    chunks_resp = client.get(f"/api/workspaces/{ws_id}/documents/{doc_id}/chunks", headers=headers)
    assert chunks_resp.status_code == 200
    assert len(chunks_resp.json()) >= 1

    search_resp = client.post(
        f"/api/workspaces/{ws_id}/search",
        headers=headers,
        json={"query": "Reciprocal Rank Fusion RRF confidence score", "top_k": 3},
    )
    assert search_resp.status_code == 200
    hits = search_resp.json()["hits"]
    assert len(hits) > 0
    assert hits[0]["document_title"] == "Hybrid RAG Retrieval Architecture"
    assert hits[0]["rrf_score"] > 0

    del_resp = client.delete(f"/api/workspaces/{ws_id}/documents/{doc_id}", headers=headers)
    assert del_resp.status_code == 204


def test_upload_rejects_bad_extension(client: TestClient) -> None:
    headers, ws_id = _setup_owner_ws(client)
    bad_resp = client.post(
        f"/api/workspaces/{ws_id}/documents/upload",
        headers=headers,
        files={"file": ("malware.exe", b"MZbinary", "application/octet-stream")},
    )
    assert bad_resp.status_code == 415
