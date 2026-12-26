# Knowledge Assistant

Knowledge Assistant is a planned AI-powered, multi-purpose knowledge-management and conversational assistant. Individuals and organisations will be able to create private workspaces, upload documents and ask grounded questions about their information using Retrieval-Augmented Generation (RAG).

The product is not limited to employees, companies or a particular document category. Planned personas include students studying from textbooks and notes, employees using workplace documentation, developers exploring technical documentation, researchers analysing papers, teachers managing educational materials, individuals managing personal documents and businesses managing organisational knowledge. These are use cases, not hardcoded account types.

## Planned capabilities

- Multiple private workspaces / knowledge bases per user.
- Workspace ownership, explicit sharing and owner/editor/viewer permissions.
- PDF, DOCX and TXT document upload and processing.
- Workspace-scoped search and grounded conversational Q&A.
- Persistent conversations, history and traceable source references.
- General-purpose dashboard, document management and account settings.
- Admin-only user management, system overview and activity monitoring.
- Secure multi-user isolation, Docker deployment and Railway readiness.

The current foundation includes authentication, workspace membership permissions, secure PDF/DOCX/TXT uploads, document processing, vector indexing, workspace-scoped semantic search, grounded chat, and persistent private conversations. Processing extracts text with PyMuPDF/python-docx, cleans it, chunks it with LlamaIndex `SentenceSplitter`, and stores private chunk JSON artifacts. Indexing generates Gemini embeddings and persists deterministic, workspace-scoped vectors in ChromaDB. Search and chat embed each query with Gemini, apply a mandatory `workspace_id` Chroma metadata filter through a LlamaIndex retriever, and return source metadata from actual retrieved chunks. Chat uses Gemini through LlamaIndex `GoogleGenAI`, bounds prompt context, validates citations, loads recent messages from MySQL for follow-ups, and abstains when selected documents do not support an answer.

Document processing endpoints are available under `/api/v1/workspaces/{workspace_id}/documents/{document_id}`:

- `POST /process` queues extraction and chunking for an owner/editor.
- `GET /processing` returns current status and the latest attempt.
- `GET /processing/history` returns retry history for authorized members.
- `POST /index` queues Gemini embedding generation and ChromaDB indexing for an owner/editor.
- `GET /indexing` returns vector-indexing status and the latest attempt.
- `GET /indexing-jobs` returns vector-indexing retry history for authorized members.

Semantic search is available at `POST /api/v1/workspaces/{workspace_id}/search`. The request accepts a natural-language `query`, optional `top_k` (default 5, maximum 10), and optional indexed `document_ids`. Results include the document filename, file type, page number when available, chunk index, text, and a LlamaIndex similarity score derived from Chroma cosine distance. The score is a ranking signal, not a confidence probability. The endpoint requires workspace membership and never trusts client-supplied ownership fields.

Grounded chat is available at `POST /api/v1/workspaces/{workspace_id}/chat`. It accepts `query`, optional `top_k`, optional indexed `document_ids`, and optional `conversation_id`. It returns `answered`, `insufficient_context`, or `no_relevant_documents` responses with backend-owned source IDs and excerpts. Recent messages are loaded server-side only from the authenticated user's selected conversation and are never treated as document evidence.

Persistent conversation APIs are available at `/api/v1/workspaces/{workspace_id}/conversations`. Conversations and messages are private to their creator, even when another user shares the workspace. Chat creates a conversation on the first successful request, accepts an optional `conversation_id` for follow-ups, stores validated source metadata, and bounds MySQL-backed memory using `CHAT_HISTORY_MAX_MESSAGES` and `CHAT_HISTORY_MAX_CHARACTERS`.

The dashboard timeline is backed by `GET /api/v1/activity`. It records authenticated user actions such as workspace, membership, document-processing, indexing and conversation changes, and only returns events in workspaces the caller can currently access.

Apply Alembic migrations before running against MySQL:

```powershell
venv\Scripts\alembic.exe upgrade head
```

Indexing uses FastAPI in-process background tasks for the current development stage. These jobs are not durable across process restarts; the indexing service is separated so a durable worker can replace this mechanism later.

## Technology and architecture

- FastAPI modular monolith with separate authentication, user, workspace, document, conversation and RAG modules.
- MySQL for users, workspaces, memberships, document metadata, conversations, messages, jobs and feedback.
- SQLAlchemy and Alembic for relational models and migrations.
- LlamaIndex for ingestion, chunking, indexing, retrieval and response synthesis.
- Google Gemini for server-side generation and embeddings.
- ChromaDB for persistent vectors and chunk metadata, filtered by authorized `workspace_id`.
- HTML, CSS and JavaScript frontend communicating through versioned REST APIs.
- Docker, Docker Compose and Railway deployment configuration.

Each document and conversation belongs to exactly one workspace. Workspace authorization is enforced in the backend before database access or vector retrieval; frontend visibility is never treated as security.

## Planned structure

```text
rag-chatbot/
├── .agents/skills/{frontend-development,fastapi-development,mysql-database,llamaindex-rag,security-testing}/SKILL.md
├── AGENTS.md  DESIGN.md  README.md  requirements.txt  .env.example  .gitignore
├── Dockerfile  docker-compose.yml
├── backend/{app/{api,core,models,schemas,repositories,services,rag,database,utils},migrations,tests}
├── frontend/{index.html,assets/{css,js,images,icons},pages}
├── storage/{uploads,chroma_db}
└── docs/{architecture.md,database-schema.md,api-documentation.md}
```

This is a planned structure. Do not create every directory or source file before its feature is requested.

## Development roadmap

1. Confirm specifications, visual system and data-isolation rules.
2. Establish configuration, FastAPI foundations and MySQL/Alembic schema design.
3. Implement authentication, platform roles and workspace membership authorization.
4. Implement workspace and document management with secure uploads and processing jobs.
5. Implement traditional LlamaIndex RAG with Gemini, persistent ChromaDB, metadata filtering and source references.
6. Extend persistent conversations, dashboard and history with additional responsive frontend integration.
7. Add administration, security regression tests, integration tests and observability.
8. Containerize and prepare Railway deployment with persistent storage and health checks.

Agentic RAG may be evaluated later. It is not part of the initial implementation and no LangChain, LangGraph or other agent framework should be introduced for this specification work.

## Project guidance

`AGENTS.md` is the central development instruction file. `DESIGN.md` is the visual and interaction specification. The five files under `.agents/skills/` provide focused guidance for frontend, FastAPI, MySQL, LlamaIndex RAG and security/testing work.
