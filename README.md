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

No application functionality is claimed as implemented yet. This repository currently contains project specifications and development skills; implementation will follow the incremental roadmap below.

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
6. Implement conversations, dashboard, history, search and responsive frontend integration.
7. Add administration, security regression tests, integration tests and observability.
8. Containerize and prepare Railway deployment with persistent storage and health checks.

Agentic RAG may be evaluated later. It is not part of the initial implementation and no LangChain, LangGraph or other agent framework should be introduced for this specification work.

## Project guidance

`AGENTS.md` is the central development instruction file. `DESIGN.md` is the visual and interaction specification. The five files under `.agents/skills/` provide focused guidance for frontend, FastAPI, MySQL, LlamaIndex RAG and security/testing work.
