# Security Policy — Nexus AI Workspace

- **Authentication & Passwords**: PBKDF2-HMAC-SHA256 (`120,000` iterations, random 16-byte salt) and HS256 JWT (`APP_SECRET_KEY`).
- **Workspace Isolation**: Every document, chunk, chat session, API key, and analytics query filters by `workspace_id` and validates membership role (`viewer < member < admin < owner`).
- **Programmatic API Keys**: Minted with `nxs_live_` prefix, returned once on creation, and stored strictly as SHA-256 digests (`key_hash`).
- **Input & Abuse Controls**: Pydantic v2 `StrictSchema` (`extra="forbid"`), 5 MB UTF-8 upload cap, extension allowlist, sliding-window HTTP `429` rate limiting with `Retry-After`, explicit CORS origins, security response headers, and sanitized HTTP 500 JSON responses.
