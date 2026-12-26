# Testing, security and performance report

This report covers the reliability and security hardening stage. It does not certify production readiness.

## Automated verification

Command executed:

```powershell
venv\Scripts\python.exe -m pytest backend\tests -q --durations=10
```

Result: **50 passed** in 28.04 seconds. The suite uses isolated in-memory SQLite databases and temporary upload/processed/Chroma directories. Gemini calls are mocked with deterministic embedding and generation substitutes; no live Gemini request was made.

The new `test_end_to_end.py` covers the complete local workflow: PDF/DOCX/TXT upload, processing, mocked embedding generation, Chroma persistence, workspace-filtered search, persisted chat continuation, document cleanup and workspace cleanup. `test_security_hardening.py` covers missing/expired JWTs, CSRF mismatch, response security headers/request IDs, authentication rate limiting and MIME mismatch.

Additional checks:

```powershell
venv\Scripts\python.exe -m ruff check backend
& 'C:\Program Files\nodejs\node.exe' --check frontend\assets\js\app.js
git diff --check
venv\Scripts\alembic.exe upgrade head --sql
```

Ruff, JavaScript syntax validation and the diff check passed. Alembic generated MySQL-compatible offline SQL through migration `0007_activity_events`; no live MySQL server was available in this run.

## Security fixes

- Added a small process-local fixed-window limiter for registration, login, upload, processing, indexing, search and chat. It returns `429` with `Retry-After`. This is intentionally not a distributed production limiter.
- Added request IDs, safe request-duration/status logging, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, and production HSTS.
- Added optional explicit CORS origins; credentials are allowed only for configured origins, never a wildcard.
- Empty optional `GEMINI_EMBEDDING_DIMENSIONS` environment values now load as unset instead of crashing configuration parsing. A configured non-empty value remains validated and enforced by the embedding/indexing path.
- Uploads now reject a non-generic browser MIME type that conflicts with the required extension. Content validation, server-generated storage names, size limits, private storage, path checks and workspace authorization remain in force.

## Verified isolation and consistency

Existing and new tests verify IDOR resistance for private workspaces/documents/conversations, owner/editor/viewer permissions, mandatory Chroma `workspace_id` filtering, document-level vector deletion, idempotent re-indexing, stale-vector replacement, restart persistence, and cleanup during document/workspace deletion.

## Performance observations

The pytest duration output is a local test-suite measurement, not a capacity benchmark. The slowest deterministic workflow was 1.43s for Chroma idempotency and 1.28s for the end-to-end workflow. Those values include test setup and local filesystem/SQLite/Chroma work and exclude real Gemini latency. No meaningful p95 or concurrency capacity claim is made.

Before production capacity planning, run a separate benchmark with mocked providers for API latency, extraction, chunking, indexing, retrieval top-k, and concurrent users; then run a small, explicitly approved live-provider smoke test without aggressive load.

## Manual and environment-dependent checks remaining

- Live MySQL migration, foreign-key behavior and connection recovery were not executed because no development MySQL endpoint was available.
- Live Gemini embedding/LLM connectivity, provider timeout behavior and quota handling were not executed. Use the existing `test_gemini.py` and `test_gemini_llm.py` only with an approved non-production key and never as ordinary CI tests.
- Browser regression, responsive layout, console and network checks were not executed in this environment. Do not treat the frontend as browser-verified from the JavaScript syntax check alone.
- Distributed rate limiting, durable background processing, malware scanning and deployment-level TLS/CORS configuration remain operational concerns.
- The test suite emits one third-party `fitz` deprecation warning; it is not suppressed or misreported as a pass/fail result.
