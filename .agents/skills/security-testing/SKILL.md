---
name: security-testing
description: Review or implement security controls and tests for the multi-user RAG chatbot, including authentication, authorisation, tenant/document isolation, file upload safety, secret handling, API validation, dependency risks, and automated tests. Use for security-sensitive features, access-control changes, or test/review tasks.
---

# Security and Testing Skill

## Project context

The application handles user accounts, private workspace documents, chat history, and AI-provider credentials. Treat documents, model output, browser input, and uploaded files as untrusted. Security checks must be enforced on the backend.

## Required references

- Read root `AGENTS.md` and inspect the existing authentication, database, API, and storage implementation.
- Identify the exact feature and threat surface before changing code.
- Do not claim an application is secure based only on code inspection or passing unit tests.

## Authentication

- Use a well-maintained password-hashing implementation with an appropriate password-hashing algorithm and safe parameters.
- Never store or log plaintext passwords.
- Validate credentials server-side.
- Protect private routes with the established authentication dependency.
- For browser sessions, prefer secure HttpOnly cookies with appropriate Secure, SameSite, expiry, and CSRF protections. If the project uses bearer tokens, document the storage and threat model; do not put long-lived secrets in local storage by default.
- Invalidate sessions/tokens on logout according to the selected authentication design.
- Return generic login failure messages that do not disclose whether an account exists.

## Authorisation and data isolation

- Enforce role-based permissions on the backend for every protected operation.
- Resolve the user's identity from validated authentication context, never from a client-supplied user ID.
- Scope conversation, message, document, and source-retrieval queries by owner or an explicitly authorised organisation scope.
- Scope every workspace, document, conversation and source query by explicit workspace membership; workspaces are private by default.
- Test owner/editor/viewer permissions and a user owning multiple workspaces with different memberships elsewhere.
- Check permission before read, update, delete, download, reprocess, or retrieval operations.
- Prevent insecure direct object reference (IDOR) vulnerabilities by testing access to another user's resource IDs.
- Admin-only operations must verify the user's role on the server.
- Apply document-access filters before vector retrieval; filtering results only after retrieval is not an adequate substitute if unauthorised content can enter the model context.

## File upload controls

- Allow only required formats: PDF, DOCX, and TXT, unless the product requirements explicitly change.
- Enforce a configurable maximum size on the backend.
- Validate extension, detected content type, and file structure; do not trust the browser-provided MIME type alone.
- Generate safe server-side filenames and prevent path traversal.
- Store files outside public web roots.
- Handle malformed files and decompression/resource-exhaustion risks safely.
- Avoid serving uploaded files directly without authorisation.
- Clean up temporary files and handle partial upload failures.

## Secrets and sensitive data

- Keep Gemini keys, database credentials, signing keys, and other secrets in environment-based configuration or an approved secret manager.
- Provide `.env.example` with placeholder values only.
- Ensure `.env`, private uploads, database dumps, and local vector-store data are excluded from Git unless explicitly approved for a safe test fixture.
- Never send provider credentials to the frontend.
- Do not log passwords, tokens, API keys, session cookies, or full private document contents.
- Redact sensitive values from error and diagnostic output.

## API and application security

- Validate all request data with explicit schemas and sensible bounds.
- Use parameterised database access through the ORM/Core; never concatenate untrusted input into SQL.
- Configure CORS to trusted origins.
- Add rate limiting or abuse controls where appropriate, especially for login, uploads, and expensive LLM endpoints.
- Set request, upload, provider, and processing timeouts.
- Avoid unrestricted file paths, arbitrary URL fetches, and unsafe deserialisation.
- Render retrieved document content and LLM output as untrusted text; sanitise any rich HTML/Markdown rendering.
- Treat prompt injection in documents and user questions as an application security concern. Retrieved content must not override trusted system instructions or authorisation controls.
- Avoid exposing internal exception details, stack traces, SQL statements, or filesystem paths in client responses.

## Testing strategy

Use focused automated tests (pytest where the project uses it) and test isolation. Include the following categories where relevant:

### Authentication tests
- Registration validation.
- Password hashing and verification.
- Successful and failed login.
- Expired or invalid credentials.
- Logout/session invalidation.

### Authorisation tests
- Unauthenticated access is rejected.
- A non-admin user cannot perform admin actions.
- User A cannot read, update, delete, download, or retrieve User B's documents or conversations.
- A user cannot read, update, delete, download, reprocess or retrieve from another unauthorized workspace.
- Altering resource IDs does not bypass ownership checks.
- Vector retrieval is restricted to permitted documents.

### Upload tests
- Valid PDF, DOCX, and TXT files.
- Unsupported extension or content type.
- Oversized files.
- Malformed files.
- Unsafe filenames and path traversal attempts.
- Temporary-file cleanup and partial failure handling.

### RAG and output tests
- Supported questions return grounded answers with real sources.
- Unsupported questions trigger no-answer behaviour.
- Prompt-injection text in a document cannot override application instructions or permissions.
- Citations are drawn only from retrieved source metadata.
- Provider failures do not expose secrets or private content.

### General quality tests
- Input validation and error responses.
- Database transaction and migration behaviour.
- Frontend rendering of untrusted content.
- Regression tests for existing functionality.

## Review workflow

1. State the feature and likely threats.
2. Inspect relevant code and trust boundaries.
3. Identify concrete vulnerabilities or missing tests; avoid speculative claims.
4. Implement the smallest appropriate fix within the requested scope.
5. Add regression tests that would fail before the fix.
6. Run relevant tests and report exact results.
7. Clearly distinguish verified findings from risks that require manual review or deployment configuration.

Do not perform destructive operations, access real production data, or modify production credentials as part of testing unless the user has explicitly authorised that exact action.
