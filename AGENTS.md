# AGENTS.md — Knowledge Assistant

## 1. Project identity and scope

**Application name:** Knowledge Assistant

Knowledge Assistant is an AI-powered, multi-purpose knowledge-management and conversational assistant that allows individuals, students, professionals, researchers, developers and organisations to upload documents, create knowledge bases and ask questions about their information.

The product is general-purpose. Students, employees, developers, researchers, teachers, individuals and businesses are supported as user personas, not as fixed account types or hardcoded workflows. Do not restrict the application to a profession, industry or document category.

The application is implemented. Keep changes scoped to the requested task and preserve working native Windows and Docker workflows.

## 2. Technology decisions

| Layer | Technology |
|---|---|
| Language | Python |
| Backend | FastAPI |
| RAG orchestration | LlamaIndex |
| LLM and embeddings | Google Gemini |
| Vector storage | ChromaDB |
| Relational storage | MySQL |
| ORM and migrations | SQLAlchemy and Alembic |
| Frontend | HTML, CSS and JavaScript |
| API | REST, versioned under `/api/v1/` |
| Packaging and deployment | Docker, Docker Compose and Railway |

MySQL remains the production relational database. Do not replace it with PostgreSQL or SQLite. Use ChromaDB for vectors and LlamaIndex for ingestion, indexing, retrieval and response synthesis. Do not introduce LangChain, LangGraph or another agent framework. The current pipeline uses traditional retrieval and generation. Agentic orchestration is future work.

## 3. Architecture

Use a modular monolith: one FastAPI backend with separate API, authentication, user, workspace, document, conversation and RAG modules. Keep routes thin, services responsible for business rules, repositories responsible for persistence, and schemas separate from ORM models.

The primary flow is:

```text
Frontend -> FastAPI API -> authentication and authorization
                         -> workspace/document/conversation services
                         -> MySQL metadata and history
                         -> LlamaIndex -> Gemini + ChromaDB
```

The frontend must never connect directly to MySQL, ChromaDB or Gemini. Provider credentials stay server-side and configuration comes from environment variables.

### Workspace / knowledge-base model

Workspaces are the primary knowledge boundary. A user may create multiple workspaces with arbitrary names and descriptions, upload documents, search within a workspace, start conversations there, view its history and manage access. Examples such as “Python Learning” or “Research Papers” are examples only, not categories.

- Every workspace has an owner and is private by default.
- Sharing requires an explicit workspace membership grant.
- Workspace members have `owner`, `editor` or `viewer` permission.
- Only owners manage settings and membership. Owners and editors manage documents. All members can read, download, search and use private chat. Only the conversation creator can access its messages, even when the workspace is shared.
- Every document and conversation belongs to exactly one workspace.
- Backend authorization must be checked before every workspace, document, conversation, message, download, update, delete, reprocess and retrieval operation.
- Documents, conversations and vector results must never cross workspace boundaries.

Platform roles are only `admin` and `user`. Do not create fixed roles for students, employees, teachers, developers or researchers. A user can own one workspace, participate in another and view a third.

### Relational data design

MySQL stores the following tables. Alembic tracks migrations separately.

1. `users` — identity, credentials, platform role and account status.
2. `workspaces` — name, description, owner foreign key and timestamps.
3. `workspace_members` — non-owner membership with an `editor` or `viewer` role, unique per workspace/user.
4. `documents` — workspace foreign key, uploader, safe storage metadata, processing state and timestamps.
5. `conversations` — workspace foreign key, creator and title/timestamps.
6. `messages` — conversation foreign key, author/role, content and timestamps.
7. `document_processing_jobs` — document foreign key, status, error details safe for operators, attempts and timestamps.
8. `document_indexing_jobs` — indexing attempts, counts, provider model and safe error details.
9. `activity_events` — actor, optional workspace, entity, description and timestamp.

Use explicit primary keys, foreign keys, `NOT NULL`, unique and check constraints where supported, UTC timestamps and indexes for ownership, membership, workspace/document, workspace/conversation and common status lookups. The important relationships are: one user owns many workspaces; one workspace has many members, documents and conversations; one conversation has many messages; each document and conversation has exactly one workspace. The existing `users.role` field holds platform roles. Workspace ownership comes from `workspaces.owner_id`.

Use Alembic for schema changes. Do not manually modify production schemas.

### ChromaDB and RAG isolation

ChromaDB stores vectors and chunk text under deterministic chunk IDs. Metadata includes `workspace_id`, `document_id`, `owner_user_id` (the uploader), `chunk_index` and page number when available. Retrieval must verify membership and apply the workspace filter before vector search. Treat uploader metadata as descriptive only.

The pipeline uses PyMuPDF, python-docx and a text reader to load PDF, DOCX and TXT files, clean extraction artefacts, preserve page metadata, chunk with configurable size/overlap, embed with Gemini, index in persistent ChromaDB, and return only authorized sources actually retrieved. Unsupported or weakly supported questions must receive a clear no-answer response rather than invented facts or citations. Document IDs and node IDs must be stable for duplicate detection and reprocessing.

Updates and reprocessing must replace or version the document’s vector records idempotently without touching other workspaces. Deletion must remove the relational record, stored file and corresponding ChromaDB records according to an explicit failure/retry policy. Because MySQL and ChromaDB do not share a transaction, record processing state, handle partial failure, retry safely and provide reconciliation rather than claiming atomicity.

## 4. Project structure

See the [repository layout](README.md#repository-layout). Keep REST handlers under `backend/app/api/routes`, business rules in `services`, persistence in `repositories` and environment settings in `core/config.py`. LlamaIndex chunking lives in `services/document_processing`. The `rag` package owns embeddings, Chroma, retrieval, prompt construction and generation. Schema revisions live under `backend/migrations/versions`.

Serve only `frontend/index.html` and `frontend/assets` publicly. Keep uploads, chunks and vector files private. For local execution use `.env` or Compose with `--env-file .env.docker`. Share only the two example files. Keep the Docker allowlist synchronized with any new runtime file types.

## 5. Navigation and scope

Dashboard, New Chat, Chat History, Workspaces, Documents, Search, Settings, Help and Logout are implemented. The dashboard requests four recent events. Workspace tabs include Overview, Documents, Search, Members and Chat history. Keep chat and citations scoped to the selected workspace and signed-in user.

Administration pages, feedback collection, OCR, durable workers and agentic workflows are future work. The existing admin role alone grants no workspace access.

## 6. FastAPI standards

- Organize endpoints with `APIRouter` and version them under `/api/v1/`.
- Keep request/response schemas in Pydantic and business logic out of route handlers.
- Use dependency injection for authenticated users, database sessions and authorization checks.
- Return meaningful status codes and consistent, non-sensitive errors.
- Resolve identity from validated authentication context, never from client-supplied ownership fields.
- Treat all workspace IDs and resource IDs as authorization checks, not proof of access.

## 7. Python, frontend and security standards

Use type hints, focused functions, PEP 8, structured logging and environment-based configuration. Do not expose stack traces, credentials, database details or internal paths.

Use semantic HTML, responsive HTML/CSS/JavaScript, accessible labels and keyboard/focus support. Follow `DESIGN.md`; keep the warm cream background, coral accent, dark surfaces, typography hierarchy, reusable components and responsive behavior.

Hash passwords with a maintained implementation, prefer secure HttpOnly browser cookies with suitable SameSite/CSRF controls, validate all inputs, restrict and inspect PDF/DOCX/TXT uploads, enforce size limits, generate safe filenames, prevent path traversal, store private files outside public roots and never expose provider keys to the browser. Sanitize rendered untrusted document and model content and consider prompt injection in retrieved files.

## 8. Testing, Docker and deployment

Run `python -m pytest -q` and the checks in [the testing guide](docs/testing-security-performance.md). Compose runs migrations from a shared non-root image. Follow [the deployment guide](docs/docker-railway-deployment.md) for startup order and the unverified Railway plan.

Use pytest where appropriate. Test authentication, platform and workspace permissions, owner/editor/viewer behavior, IDOR attempts, document and conversation isolation, upload validation, processing failures, RAG metadata filters, no-answer behavior, real source references, cross-store partial failure, frontend responsive/error states and integration flows. Do not claim tests passed unless they were run.

Use Docker and Docker Compose with environment variables, health checks and persistent MySQL, uploads and ChromaDB storage. Prepare Railway deployment with a configurable port, persistent storage strategy, safe logging and documented environment variables. Do not hardcode production secrets.

## 9. Incremental workflow and scope controls

Before changing code, inspect the repository, read this file and `DESIGN.md` for frontend work, inspect relevant existing files and identify the smallest requested change. Reuse existing configuration and do not replace working code without evidence.

Preserve private environment files and existing databases, storage and virtual environments. Never log credentials, private text, SQL parameters or raw provider exceptions. Use the isolated pytest suite. Keep live provider scripts opt-in. Do not reset databases, remove volumes, rewrite history, commit or push without explicit authorization.

For every implementation task, report files changed/created, dependencies, migrations, run commands, tests and unresolved issues. A feature is done only when it works, is integrated, validated, authorized, tested, documented and does not break existing behavior.
