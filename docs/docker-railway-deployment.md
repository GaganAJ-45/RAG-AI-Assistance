# Docker Compose operations and Railway preparation

The project owner confirmed that all four local services worked together on Docker Desktop. The publication review checked the configuration statically. The latest image and healthcheck edits still need a local rebuild to confirm runtime behavior. Railway is a separate deployment plan and has not been verified.

## Local service layout

Compose creates a [default network](https://docs.docker.com/compose/how-tos/networking/) with service-name DNS. The browser connects to the API. Only the API publishes a host port. The current mapping uses all host interfaces by default, so use a trusted development network or bind the host side to loopback for local-only access.

| Service | Image and role | Readiness |
| --- | --- | --- |
| `mysql` | `mysql:8.4` on `mysql:3306` with `mysql_data:/var/lib/mysql` | `mysqladmin ping` over TCP every 10 seconds, 5 second timeout, 10 retries. Checks server availability. |
| `chromadb` | `chromadb/chroma:1.5.9` on `chromadb:8000` with `chroma_data:/data` | HTTP heartbeat every 15 seconds, 5 second timeout, 10 retries, 20 second start period. |
| `migrate` | `knowledge-assistant:local`, working directory `/app`, no ports or mounts | Waits for MySQL, runs `alembic upgrade head` once and exits. `Exited (0)` means success. |
| `api` | Same image as `migrate`, with `app_storage:/app/storage` for uploads and processed JSON | Waits for healthy MySQL and Chroma and successful migration. Python requests `/api/v1/health` every 15 seconds with a 5 second timeout, 5 retries and a 20 second start period. |

The shared build uses `python:3.13-slim` and installs `requirements.txt`. The Dockerfile copies selected files, prepares storage permissions and switches to `app:app`. Uvicorn listens on `0.0.0.0` using `PORT`, default 8000. The API logs route templates and timings. The container disables duplicate Uvicorn access logs that could include search strings.

The [Chroma CLI](https://github.com/chroma-core/chroma/blob/1.5.9/rust/cli/src/commands/run.rs) receives this command through its image entrypoint.

```text
chroma run --path /data --host 0.0.0.0 --port 8000
```

The [runtime image](https://github.com/chroma-core/chroma/blob/1.5.9/rust/Dockerfile) uses Debian. The Compose check runs `/bin/bash -ec`, opens `/dev/tcp/127.0.0.1/8000`, requests `GET /api/v2/heartbeat`, waits up to three seconds for the status line and requires HTTP 200. It needs neither Python nor curl. The API uses `CHROMA_MODE=http` and connects to `chromadb`. Its own local Chroma directory is unused in this mode.

## Configure and start

From the repository root in PowerShell, keep native Windows settings in `.env`. Create a private `.env.docker` only if missing.

```powershell
if (!(Test-Path .env.docker)) { Copy-Item .env.docker.example .env.docker }
notepad .env.docker
```

Choose independent URL-safe passwords for `MYSQL_PASSWORD` and `MYSQL_ROOT_PASSWORD`. Use a separate random `JWT_SECRET_KEY` for each installation. Configure `GOOGLE_API_KEY` and an available `GEMINI_LLM_MODEL`. Keep the configured embedding model and 3072 dimensions consistent with the existing collection. The [example](../.env.docker.example) lists Compose inputs. Check for conflicting exported shell variables before starting.

Compose interpolates values and explicitly maps variables per service. Both app services use a shared `mysql+pymysql` URL targeting `mysql:3306`. The migration container receives only that URL and development mode. The root password stays in MySQL. Only the API receives the JWT and Gemini keys. Internal hostnames, storage paths and development mode are fixed in Compose. Secrets are supplied at runtime. Do not publish expanded Compose output, container inspection dumps or private env files.

```powershell
docker compose --env-file .env.docker config --quiet
docker compose --env-file .env.docker up -d --build
docker compose --env-file .env.docker ps -a
docker compose --env-file .env.docker logs --tail=60 migrate mysql chromadb api
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

Allow first-time MySQL setup to finish. Use the configured `API_PORT` if different. Check [the UI](http://127.0.0.1:8000/) and [API docs](http://127.0.0.1:8000/docs). A healthy API confirms liveness only. Verify registration, upload, indexing, search and conversation continuation with non-sensitive test material.

## Daily operations

```powershell
# Build the shared image without starting services
docker compose --env-file .env.docker build api

# Start or apply changed configuration to the stack
docker compose --env-file .env.docker up -d

# Inspect status, images and logs
docker compose --env-file .env.docker ps -a
docker compose --env-file .env.docker images
docker compose --env-file .env.docker logs -f --tail=50 api

# Stop, then resume the existing installation
docker compose --env-file .env.docker stop
docker compose --env-file .env.docker up -d

# Rebuild after changing application code, requirements or Dockerfile
docker compose --env-file .env.docker up -d --build

# Optional clean image rebuild
docker compose --env-file .env.docker build --no-cache api
docker compose --env-file .env.docker up -d
```

A restart alone does not apply changed environment mappings or rebuild source. Compose can run the migration service again on subsequent starts. Alembic uses `alembic_version` and applies only outstanding revisions. Never run multiple migrators concurrently. Native Windows uses the manual [Alembic step](../README.md#native-windows-setup).

**Deleting named volumes may permanently erase your data.** The `mysql_data` volume contains accounts, memberships, jobs, activity, conversations and messages. The `chroma_data` volume contains embeddings, chunk text and metadata. The `app_storage` volume holds original files and extracted chunks. Ordinary `stop` keeps all three. `docker compose --env-file .env.docker down` removes containers and the project network while retaining these named volumes. Avoid the volume removal flag and volume pruning. Back up all three stores consistently and test restoration before destructive maintenance.

## Troubleshooting

- **API waiting** — Check `ps -a` and `logs migrate` first. If migration fails, review permissions and the last revision. MySQL DDL can partially apply. Preserve a backup and investigate the existing state before retrying.
- **MySQL starts but migration fails** — The ping checks liveness only. Verify database grants, the service hostname and credentials originally used to initialize the volume. Editing environment variables does not update an existing MySQL account.
- **Chroma unreachable** — Check the actual listening address in its logs, the heartbeat status, network name and `/data` mount. The API must use the Compose service hostname. Reapply changed Compose settings with `up -d`.
- **Storage errors** — Check the volume mounts, free space and write permissions for the non-root user. Keep the local and Compose environments separate.
- **Inconsistent results after interruption** — Inspect processing and indexing status and job history. Reprocess or reindex affected documents after resolving the failure. File, SQL and vector changes do not share an atomic transaction.

## Railway deployment plan — unverified

1. Create a [Dockerfile service](https://docs.railway.com/builds/dockerfiles) for the API and private MySQL and Chroma services. Use the pinned Chroma version, check its private network binding and attach a [persistent volume](https://docs.railway.com/volumes) to `/data`. Verify private connectivity before opening public traffic.
2. Create a private [S3-compatible bucket](https://docs.railway.com/storage-buckets). Map its endpoint, actual bucket name, region and credentials to `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_REGION`, `S3_ACCESS_KEY_ID` and `S3_SECRET_ACCESS_KEY`. The storage client uses virtual-host addressing. Verify upload, temporary download and deletion with a disposable file.
3. Configure `ENVIRONMENT=production`, `STORAGE_BACKEND=s3`, `CHROMA_MODE=http`, private `CHROMA_HTTP_HOST` and port, TLS and authentication as needed. Supply `DATABASE_URL` with the `mysql+pymysql` driver, unique signing and provider keys, an available LLM and `GEMINI_EMBEDDING_DIMENSIONS=3072`. Use Railway service variables instead of local files. Leave `PORT` to the platform.
4. Set the API [pre-deploy command](https://docs.railway.com/deployments/pre-deploy-command) to `python -m alembic upgrade head`. Only one migration runner should own this step. Set the [healthcheck path](https://docs.railway.com/deployments/healthchecks) to `/api/v1/health`.
5. Require HTTPS, verify Secure cookies and CSRF, configure explicit origins if needed and keep storage private. Verify persistence across redeployment, backup recovery and workspace isolation before production use. Plan durable workers and shared throttling before scaling.
