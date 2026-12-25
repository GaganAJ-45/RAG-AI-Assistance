# AGENTS.md — Knowledge Assistant

## 1. Project identity and scope

**Application name:** Knowledge Assistant

Knowledge Assistant is an AI-powered, multi-purpose knowledge-management and conversational assistant that allows individuals, students, professionals, researchers, developers and organisations to upload documents, create knowledge bases and ask questions about their information.

The product is general-purpose. Students, employees, developers, researchers, teachers, individuals and businesses are supported as user personas, not as fixed account types or hardcoded workflows. Do not restrict the application to a profession, industry or document category.

This repository is currently at the specification stage. Implement only the feature explicitly requested in the current task. The current documentation task does not authorise application implementation.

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

MySQL remains the production relational database. Do not replace it with PostgreSQL or SQLite. Use ChromaDB for vectors and LlamaIndex for ingestion, indexing, retrieval and response synthesis. Do not introduce LangChain, LangGraph or another agent framework. Traditional RAG is the initial implementation; the modules must remain extensible for future agent orchestration, query rewriting, tool selection and iterative retrieval without implementing Agentic RAG now.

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
- Owners can manage workspace settings and membership; editors can perform the document and conversation actions granted by the product; viewers can read permitted content.
- Every document and conversation belongs to exactly one workspace.
- Backend authorization must be checked before every workspace, document, conversation, message, download, update, delete, reprocess and retrieval operation.
- Documents, conversations and vector results must never cross workspace boundaries.

Platform roles are only `admin` and `user`. Do not create fixed roles for students, employees, teachers, developers or researchers. A user can own one workspace, participate in another and view a third.

### Relational data design

MySQL stores the following core tables; this is a planned design, not a request to create tables in a specification-only task:

1. `users` — identity, credentials, platform role and account status.
2. `workspaces` — name, description, owner foreign key and timestamps.
3. `workspace_members` — workspace/user membership and constrained workspace permission (`owner`, `editor`, `viewer`), with a uniqueness constraint per workspace/user.
4. `documents` — workspace foreign key, uploader, safe storage metadata, processing state and timestamps.
5. `conversations` — workspace foreign key, creator and title/timestamps.
6. `messages` — conversation foreign key, author/role, content and timestamps.
7. `document_processing_jobs` — document foreign key, status, error details safe for operators, attempts and timestamps.
8. `feedback` — message/user references, rating and optional comment.

Use explicit primary keys, foreign keys, `NOT NULL`, unique and check constraints where supported, UTC timestamps and indexes for ownership, membership, workspace/document, workspace/conversation and common status lookups. The important relationships are: one user owns many workspaces; one workspace has many members, documents and conversations; one conversation has many messages; each document and conversation has exactly one workspace. Decide during implementation whether platform roles remain a constrained `users.role` field or become a separate table; do not add a separate roles table without a demonstrated need.

Use Alembic for schema changes. Do not manually modify production schemas or create actual tables during a documentation-only task.

### ChromaDB and RAG isolation

ChromaDB stores embeddings, chunks and retrieval metadata, including `workspace_id`, `document_id`, `owner_user_id`, `page_number` and `chunk_id`. Retrieval must derive the caller’s allowed workspace set from authenticated backend state and apply workspace-level metadata filtering before vector search. Post-filtering after unauthorized content enters the model context is insufficient.

The LlamaIndex pipeline should load PDF, DOCX and TXT files, clean extraction artefacts, preserve page metadata, chunk with configurable size/overlap, embed with Gemini, index in persistent ChromaDB, and return only authorized sources actually retrieved. Unsupported or weakly supported questions must receive a clear no-answer response rather than invented facts or citations. Document IDs and node IDs must be stable for duplicate detection and reprocessing.

Updates and reprocessing must replace or version the document’s vector records idempotently without touching other workspaces. Deletion must remove the relational record, stored file and corresponding ChromaDB records according to an explicit failure/retry policy. Because MySQL and ChromaDB do not share a transaction, record processing state, handle partial failure, retry safely and provide reconciliation rather than claiming atomicity.

## 4. Planned project structure

This is an architectural direction. Create source files and directories only when their corresponding feature is implemented, and reconcile it with the actual repository rather than blindly creating everything.

```text
rag-chatbot/
├── .agents/skills/
│   ├── frontend-development/SKILL.md
│   ├── fastapi-development/SKILL.md
│   ├── mysql-database/SKILL.md
│   ├── llamaindex-rag/SKILL.md
│   └── security-testing/SKILL.md
├── AGENTS.md
├── DESIGN.md
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── repositories/
│   │   ├── services/{auth,workspace,document,conversation}/
│   │   ├── rag/{ingestion,indexing,retrieval,generation}/
│   │   ├── database/
│   │   └── utils/
│   ├── migrations/
│   └── tests/
├── frontend/{index.html,assets/{css,js,images,icons},pages}/
├── storage/{uploads,chroma_db}/
└── docs/{architecture.md,database-schema.md,api-documentation.md}
```

## 5. Product navigation and planned features

The general-purpose authenticated dashboard should provide Dashboard, Workspaces, New Chat, Chat History, Documents and Search. Account navigation includes Profile, Settings, Help and Logout. Administration includes User Management, System Overview and Activity Monitoring, visible and accessible only to authorized administrators.

Dashboard data may include workspace and document totals, recent conversations, recent uploads, processing status and recent activity. Do not use employee-only or company-only statistics.

Planned workspace capabilities are create, rename, delete, detail view, document upload/search, workspace conversations/history and access management. Planned chat responses include traceable source references with document and page metadata when available.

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

Use pytest where appropriate. Test authentication, platform and workspace permissions, owner/editor/viewer behavior, IDOR attempts, document and conversation isolation, upload validation, processing failures, RAG metadata filters, no-answer behavior, real source references, cross-store partial failure, frontend responsive/error states and integration flows. Do not claim tests passed unless they were run.

Use Docker and Docker Compose with environment variables, health checks and persistent MySQL, uploads and ChromaDB storage. Prepare Railway deployment with a configurable port, persistent storage strategy, safe logging and documented environment variables. Do not hardcode production secrets.

## 9. Incremental workflow and scope controls

Before changing code, inspect the repository, read this file and `DESIGN.md` for frontend work, inspect relevant existing files and identify the smallest requested change. Reuse existing configuration and do not replace working code without evidence.

The current specification task is documentation-only. Do not implement authentication, database tables, endpoints, frontend pages, document processing, LlamaIndex pipelines, Gemini connections or ChromaDB configuration; do not install packages, rewrite `requirements.txt` without a verified technical reason, delete files, modify `.env`, initialize/reset/commit/push Git, or create all planned source files. Preserve existing code, dependencies, `.env` and virtual environments.

For every implementation task, report files changed/created, dependencies, migrations, run commands, tests and unresolved issues. A feature is done only when it works, is integrated, validated, authorized, tested, documented and does not break existing behavior.
