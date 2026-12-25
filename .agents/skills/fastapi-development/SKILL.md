---
name: fastapi-development
description: Implement or modify Knowledge Assistant's FastAPI backend, including workspace-based routers, endpoints, Pydantic schemas, dependencies, services, file uploads, authentication integration, authorization, and API error handling. Use whenever backend HTTP/API code is being changed.
---

# FastAPI Development Skill

## Project context

The backend is a modular monolith built with FastAPI. It serves the HTML/CSS/JavaScript frontend and coordinates authentication, workspace and membership access, chat, document management, MySQL persistence, and RAG services.

## Required references

- Read root `AGENTS.md` before implementation.
- Read `DESIGN.md` only when an API change affects frontend behaviour or response presentation.
- Inspect the existing backend structure, dependency versions, configuration, and route conventions before changing code.

## Architecture

Keep responsibilities separate:

- `api/routes/`: HTTP routing, request/response handling, dependency declarations.
- `schemas/`: Pydantic request and response models.
- `services/`: business workflows and orchestration.
- `repositories/`: database access.
- `models/`: SQLAlchemy ORM models.
- `core/`: configuration, security primitives, shared exceptions.
- `rag/`: document ingestion, indexing, retrieval, and generation integrations.

Do not put the complete application in `main.py` or implement business logic directly inside route handlers. Keep route handlers thin and delegate work to services.

## API conventions

1. Use `APIRouter` and a consistent `/api/v1/` prefix for application endpoints.
2. Use Pydantic models to validate request data and define explicit response schemas.
3. Use appropriate HTTP methods and status codes. Return `201` for successful creation where appropriate, `204` for successful no-content deletion where appropriate, `401` for unauthenticated requests, `403` for forbidden operations, `404` for missing resources, `409` for conflicts, and `422` for validation failures.
4. Keep response shapes consistent and documented. Do not expose ORM objects directly as public API contracts.
5. Use FastAPI dependency injection for database sessions, current-user resolution, and shared service dependencies.
6. Configure CORS with explicit trusted frontend origins. Do not use unrestricted wildcard origins with credentialed requests.
7. Keep API documentation useful through clear endpoint names, schema descriptions, and response models.
8. Validate query parameters, path parameters, pagination limits, and uploaded files.
9. Avoid blocking long-running document processing in an async request handler. Use a suitable background-job approach when the feature requires durable or lengthy processing; do not claim an in-process background task is durable across restarts.
10. Do not add WebSockets, streaming, or a task queue unless the task requires them and the architecture is agreed.

## Database interaction

- Use the project's SQLAlchemy session pattern and MySQL configuration.
- Obtain sessions through dependencies; do not create a new engine per request.
- Keep query logic in repositories or clearly scoped data-access functions.
- Use transactions for related writes and roll back safely on failure.
- Avoid N+1 queries and unbounded list endpoints.
- Enforce ownership and access scope in database queries, not only in frontend visibility or later response filtering.
- Resolve the caller's authorized workspaces from authenticated membership records before accessing workspace, document or conversation resources.
- Do not silently swallow database exceptions.

## Authentication and authorisation integration

- Protect private endpoints with the established current-user dependency.
- Enforce role permissions on the backend.
- Use only platform roles `admin` and `user`; use workspace permissions `owner`, `editor` and `viewer`.
- Verify that the current user is allowed to read, update, delete, or retrieve each conversation and document.
- Require every document and conversation to belong to exactly one workspace and reject cross-workspace access.
- Do not trust user IDs, role names, or access scope supplied by the client; derive identity and permissions from validated authentication context and database records.

## File upload endpoints

- Support only the formats required by the product: PDF, DOCX, and TXT, unless requirements change.
- Validate file size, extension, detected content type, and file content as appropriate.
- Use safe server-generated storage names; never build filesystem paths directly from an untrusted filename.
- Store uploads outside public static directories.
- Close file handles and clean up temporary files on success and failure.
- Return a clear processing status and document identifier. Do not report indexing as complete until the indexing operation has actually succeeded.

## Errors and observability

- Return safe, actionable error messages to clients.
- Log diagnostic details server-side with appropriate context, but never log passwords, tokens, API keys, or full private document contents.
- Use centralised exception handling where appropriate.
- Set timeouts and handle failures from Gemini and ChromaDB.
- Avoid exposing stack traces, SQL details, filesystem paths, or provider secrets in API responses.

## Testing and completion

- Add or update tests for every changed endpoint and relevant service.
- Test success, validation failure, unauthenticated access, forbidden access, missing records, and dependency failures as applicable.
- Use test database configuration and isolate test data.
- Run focused tests and relevant project checks; report the exact commands and results.
- Summarise routes, schemas, services, migrations, and unresolved integration assumptions.
