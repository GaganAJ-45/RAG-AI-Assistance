# Knowledge Assistant

Knowledge Assistant lets you upload documents to private workspaces, search them by meaning and ask questions with references to the original material. Share a workspace with registered users while keeping each person's conversations private.

## What works today

- Register and sign in with email and password. The dashboard shows workspace counts and the four latest activity events.
- Create, edit, share and delete workspaces. Owners manage membership. Owners and editors upload, process, index and delete documents. All members can browse, download, search and chat.
- Upload PDF, DOCX or TXT files, check processing progress, retry failed jobs and inspect indexing history. Duplicate content is detected within each workspace.
- Search all indexed material in a workspace or select documents. Review ranked excerpts, filenames and PDF page numbers when available.
- Start a chat from a workspace or select one in New Chat. Reopen, rename and delete private conversations through Chat History. Follow-up questions use bounded history from MySQL.
- Change display and chat preferences in the browser. The application serves its own HTML, CSS and JavaScript.

## Architecture

```text
Browser
  └─ FastAPI  /api/v1  → authentication and workspace access
       ├─ SQLAlchemy + PyMySQL → MySQL 8.4 (metadata, jobs, activity and messages)
       ├─ Private files → local directories or S3-compatible storage
       └─ LlamaIndex → Gemini embeddings → ChromaDB
                    → retrieved excerpts + recent history → Gemini answers
```

The backend is a Python modular monolith. Pydantic validates inputs and configuration, Alembic manages the schema, and Argon2 and PyJWT handle passwords and signed sessions. Provider credentials stay on the server. **Data sent to Gemini** includes document chunks during indexing, queries during retrieval and selected excerpts and recent messages during generation. Use material you are permitted to process with the provider.

### Document and answer workflow

1. Upload one file per API request. The UI queues up to ten per selection. The backend checks size, type and structure, assigns a generated storage name and records a checksum.
2. Choose **Process**. PyMuPDF, python-docx or the text reader extracts text. LlamaIndex `SentenceSplitter` creates chunks with source metadata. Private JSON artifacts support reindexing.
3. Choose **Index** after processing reaches `chunked`. Gemini generates batches of vectors. Chroma upserts deterministic chunk IDs and removes stale IDs after replacement.
4. Search or send a question. The API checks membership and any selected document IDs before retrieval. The retriever filters by `workspace_id` and optional document IDs in Chroma. Similarity ranks matches. An optional threshold can exclude weak matches.
5. Chat bounds the retrieved context and conversation history, checks cited source IDs against the supplied excerpts, and saves the exchange. Missing evidence or a model abstention produces a no-answer response. Citation validation cannot guarantee that every statement is correct.

### Repository layout

```text
backend/
  app/
    api/                 REST routes and authentication dependencies
    core/                settings, security and rate limits
    database/ models/ repositories/ schemas/
    services/            accounts, workspaces, storage, processing and history
    rag/                 embeddings, indexing, vector_store, retrieval, llm, generation
  migrations/versions/   Alembic revisions
  tests/                 isolated pytest suite
frontend/                index.html, assets/css/style.css, assets/js/app.js
docs/                    deployment and verification guides
.agents/skills/          contributor guidance
storage/                 private runtime uploads, processed chunks and Chroma (ignored)
Dockerfile  docker-compose.yml  .dockerignore
.env.example  .env.docker.example  requirements.txt  alembic.ini  pytest.ini
```

## Quick start with Docker Compose

Use Docker Desktop with Linux containers and Compose v2. Run these PowerShell commands from the repository root. Native Python and a separate MySQL server are unnecessary for this route.

```powershell
if (!(Test-Path .env.docker)) { Copy-Item .env.docker.example .env.docker }
notepad .env.docker
```

Replace both MySQL password placeholders, the JWT signing key, Gemini key and generation model before the first start. Use independent random URL-safe values for each password and signing key. See [configuration](#configuration).

```powershell
docker compose --env-file .env.docker config --quiet
docker compose --env-file .env.docker up -d --build
docker compose --env-file .env.docker ps -a
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

Wait for healthy MySQL and ChromaDB, a successful `migrate` exit and a healthy API. The one-time migration service runs `alembic upgrade head` automatically. Open [Knowledge Assistant](http://127.0.0.1:8000/) and register. See the [Docker operations and Railway guide](docs/docker-railway-deployment.md) for service logs, stopping, rebuilding and storage recovery.

**Keep the named volumes.** Deleting them can permanently remove accounts, chats, uploaded documents, processed chunks and embeddings.

## Native Windows setup

Use Python 3.13, MySQL 8.4 and PowerShell. Create a dedicated MySQL database and application user with schema migration and data privileges on that database. Run the following from the repository root. Reuse an existing virtual environment if available.

```powershell
py -3.13 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Set the MySQL URL for the database you created, the JWT secret, Gemini API key and available generation model. Confirm that the URL points to the intended development database before applying migrations.

```powershell
.\venv\Scripts\alembic.exe upgrade head
.\venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --no-access-log
```

Open [the local app](http://127.0.0.1:8000/). Native mode uses local MySQL and private directories under `storage/`. Compose uses separate volumes. Running both requires different host ports. Use different browser profiles or hostnames to avoid cookies overlapping on the same host.

## Configuration

| Setting | Where and how to configure it |
| --- | --- |
| Native | Copy [.env.example](.env.example) to `.env`. Set `DATABASE_URL` using `mysql+pymysql` and URL-encode reserved characters in credentials. |
| Compose | Copy [.env.docker.example](.env.docker.example) to `.env.docker`. Compose builds the database URL from `MYSQL_USER`, `MYSQL_PASSWORD` and `MYSQL_DATABASE`. Only MySQL receives `MYSQL_ROOT_PASSWORD`. Set `API_PORT` for an alternate host port. |
| Authentication | Generate a unique `JWT_SECRET_KEY` per environment. The default HS256 session lifetime is 60 minutes. Keep `COOKIE_SAMESITE=lax` for same-origin use. |
| Gemini | Set `GOOGLE_API_KEY` and `GEMINI_LLM_MODEL` to a model available to your account. The project uses `gemini-embedding-001` and 3072 dimensions for documents and queries. |
| Storage | Native defaults to `CHROMA_MODE=persistent` and `STORAGE_BACKEND=local`. Compose sets its own private network hosts and container paths. Use a separate collection and reindex if the embedding model or dimensions change. |
| Limits | Default upload size is 20 MiB per file. Chunk size and overlap default to 512 and 50 tokens. Search requests default to five results with a maximum of ten. Leave `RETRIEVAL_RELEVANCE_THRESHOLD` empty to keep all ranked matches. |
| Browser and prompts | Keep `CORS_ALLOWED_ORIGINS` empty for same-origin use. The templates expose rate limits, `RAG_*` context limits and `CHAT_HISTORY_*` memory limits. |

Generate each secret separately with a password manager or `python -c "import secrets; print(secrets.token_urlsafe(32))"` on a private terminal. Keep the real files out of Git, screenshots and logs.

## API and first-use check

- [Swagger UI](http://127.0.0.1:8000/docs), [ReDoc](http://127.0.0.1:8000/redoc) and [OpenAPI JSON](http://127.0.0.1:8000/openapi.json) describe the running version.
- [GET /api/v1/health](http://127.0.0.1:8000/api/v1/health) reports API liveness. It does not check MySQL, Chroma or Gemini.
- Register and log in at `/api/v1/auth/register` and `/api/v1/auth/login`. Keep the returned cookies. For authenticated mutations, including search, chat and logout, send `X-CSRF-Token` with the value of the readable `knowledge_assistant_csrf` cookie. The UI handles this automatically.

Under `/api/v1/workspaces/{workspace_id}` use these routes.

| Method and path | Purpose |
| --- | --- |
| `GET /members` | View members and permissions |
| `POST /documents` | Upload one multipart `file` |
| `POST /documents/{id}/process` and `POST /documents/{id}/index` | Queue extraction and indexing separately |
| `GET /documents/{id}/processing` and `GET /documents/{id}/indexing` | Inspect progress |
| `POST /search` and `POST /chat` | Send `query`, optional `document_ids` and `top_k`. For follow-ups include `conversation_id` in chat. |
| `GET /conversations` and `GET /conversations/{id}` | Read your private history |

For a smoke test, create a workspace, upload a short non-sensitive TXT file, process and index it, then ask about a fact from the file. Check the cited excerpt and reopen the conversation. Indexing, search and chat can consume Gemini quota.

## Testing

```powershell
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m ruff check backend test_gemini.py test_gemini_llm.py workspaces_info.py
node --check frontend/assets/js/app.js
```

Node.js is only needed for the JavaScript syntax check. The backend suite uses temporary storage, in-memory test databases and mocked providers. The root Gemini scripts are separate, manual live checks. See [testing, security and performance](docs/testing-security-performance.md).

## Troubleshooting

| Symptom | First check |
| --- | --- |
| API has not started | Check `docker compose --env-file .env.docker ps -a` and the migration and dependency logs. A successful migration exits with code 0. |
| Database access denied | Verify the selected environment file, database grants and existing volume credentials. Editing initialization variables does not rotate passwords on an existing database. |
| Login fails after switching environments | Sign in again with the account for that database. Check cookies, hostname and the signing key. |
| No documents available for chat | Select a workspace, wait for `chunked` and then run indexing until `indexed`. Image-only PDFs require OCR outside this app. |
| Gemini or vector error | Check the model, quota, API key, collection name and embedding dimensions. Avoid mixing incompatible vectors. |
| Port 8000 occupied | Change `API_PORT` in Compose or pass `--port` to Uvicorn. Use that port in the links above. |

## Limits and future work

Processing and indexing run inside the API process. A restart can interrupt jobs. Rate limits are process-local. Durable workers, shared rate limiting, OCR, an administration console and automated cross-store recovery are future improvements. Railway deployment is documented separately and remains unverified.

Contributors can find the architecture rules in [AGENTS.md](AGENTS.md) and interface conventions in [DESIGN.md](DESIGN.md).
