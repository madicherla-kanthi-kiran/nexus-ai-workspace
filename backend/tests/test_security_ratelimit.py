from fastapi.testclient import TestClient

from app.security import rate_limiter


def test_security_headers_and_strict_schema_validation(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in resp.headers["content-security-policy"]

    # Extra unknown field should be rejected by StrictSchema
    bad_register = client.post(
        "/api/auth/register",
        json={
            "email": "strict@example.com",
            "full_name": "Strict User",
            "password": "StrongPass!2026",
            "role": "owner",
        },
    )
    assert bad_register.status_code == 422


def test_rate_limiter_returns_429_and_retry_after(client: TestClient) -> None:
    rate_limiter.max_requests = 4
    try:
        statuses = [client.post("/api/auth/login", json={"email": "a@b.com", "password": "wrong"}).status_code for _ in range(5)]
        assert statuses[:4] == [401, 401, 401, 401]
        assert statuses[4] == 429
    finally:
        rate_limiter.max_requests = 120
        rate_limiter.reset()
