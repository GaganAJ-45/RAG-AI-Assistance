# Testing, security and performance

## Reproduce the local checks

Use the project virtual environment from the repository root. No running Compose stack is required.

```powershell
.\venv\Scripts\python.exe -m pytest -q --durations=5
.\venv\Scripts\python.exe -m ruff check backend test_gemini.py test_gemini_llm.py workspaces_info.py
.\venv\Scripts\python.exe -m pip check
node --check frontend/assets/js/app.js
git diff --check
git diff --cached --check
```

The publication review recorded **58 passing tests in 41.26 seconds**. Ruff, JavaScript syntax and installed package consistency checks passed. The test runner discovers `backend/tests` via `pytest.ini`. Fixtures use in-memory SQLite, temporary file and Chroma directories, synthetic credentials and deterministic Gemini substitutes. Production uses MySQL. No application database, provider quota or production bucket is needed for these tests.

| Area | What the suite exercises |
| --- | --- |
| Authentication | Password hashing and validation, credential whitespace, expired sessions, CSRF, registration roles and login throttling |
| Permissions | Owner, editor and viewer operations, private workspaces, unrelated document IDs and private conversation history |
| Documents | File type, content and size checks, duplicates, extraction, chunking, status filters, retries and storage cleanup |
| Retrieval | Stable IDs, repeat indexing, stale vector removal, workspace filtering, selected documents, persistence and source metadata |
| Chat | Bounded history, continuation, unsupported questions, citation validation and provider failures |
| Deployment | Configuration validation, local blob operations and cleanup of simulated remote chunk downloads |
| Error handling | Sensitive markers absent from request failure logs and validation responses, no-store responses and generated request IDs |

The end-to-end test combines uploads, processing, local Chroma, retrieval, simulated generation, history and deletion. SQLite cannot reproduce all MySQL behavior. No live S3, Railway or Gemini behavior is established by this suite.

## Security and privacy boundaries

- Passwords use Argon2. The access JWT is in an HttpOnly cookie. Authenticated writes compare a readable CSRF cookie with the request header. Production enables Secure cookies and HSTS. Keep credentialed origins explicit.
- Logout clears browser cookies and reloads the page. A copied JWT can remain valid until expiry. Use independent signing keys for deployments with different users or databases. Rotating a signing key invalidates existing sessions.
- The server resolves identity and membership before workspace operations. Conversation lookups also match the creator. Activity is scoped to the actor. Private downloads go through the API.
- Uploads and extracted JSON, Chroma vectors and text, MySQL chat excerpts, filenames and activity descriptions can all contain sensitive information. Deleting an original document does not purge existing chat references, activity records or backups. Apply retention controls to every store.
- Gemini processes document text, queries and selected conversation context. Retrieved content is untrusted. Similarity and citation validation cannot establish factual correctness or prevent every prompt injection.
- The API records generated request IDs, route templates, status and duration. SQL parameter hiding and sanitized error paths reduce accidental disclosure. Review reverse-proxy logs, provider diagnostics and migration failures before sharing. Never publish raw request bodies, cookies, database URLs or full environment output.
- `test_gemini.py` and `test_gemini_llm.py` are optional manual scripts that use live quota when run directly. `workspaces_info.py` reports a local aggregate count. Ordinary imports do not run these checks.

## Public release checks

1. Review `git status --short`, `git diff --stat`, `git diff --cached --stat` and `git ls-files --others --exclude-standard`. Inspect actual diffs locally before staging.
2. Use `git check-ignore -v .env .env.docker storage/uploads/example.pdf`. Check that `git ls-files -- .env .env.docker storage` is empty. Both example files should be shareable and contain placeholders only.
3. Scan the working tree, index and available refs for secrets and personal information, including commit author metadata. Ignore rules cannot remove tracked content or previous commits. If a real credential appears, revoke or rotate it, update runtime consumers and coordinate history remediation before publishing.
4. Validate Compose with `docker compose --env-file .env.docker config --quiet`. Follow the [deployment guide](docker-railway-deployment.md) on disposable data for database upgrades, restart persistence and recovery checks.

## Performance and remaining checks

The slowest call in the recorded run was the full workflow at 2.26 seconds. The repeat-indexing test took 1.79 seconds. These local timings include filesystem and fixture activity and exclude live model latency. They do not measure production throughput or p95 latency.

Before deployment, measure extraction time by file size, embedding latency by batch, search and chat p50/p95, memory, error rate and concurrent request behavior with representative non-sensitive fixtures. Record hardware, dependency versions, sample sizes and cache state. Keep provider traffic within an agreed test budget.

Verify browser behavior at desktop, tablet and mobile sizes, including logout failures, switching users, permission changes, empty states and source rendering. Confirm MySQL foreign keys and upgrades, remote storage, backups and restore procedures separately. Use deployment-level request size and resource limits. Durable jobs, shared rate limiting, archive expansion controls, malware scanning and a reproducible dependency lock remain follow-up work.
