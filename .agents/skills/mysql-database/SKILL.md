---
name: mysql-database
description: Design, implement, migrate, query, or troubleshoot this project's MySQL relational database using SQLAlchemy and Alembic. Use when changing ORM models, relationships, schemas, migrations, repository queries, indexes, transactions, or database configuration.
---

# MySQL Database Skill

## Project context

MySQL is Knowledge Assistant's relational database. SQLAlchemy is the ORM and Alembic manages schema migrations. ChromaDB is used separately for vector embeddings and similarity search; do not confuse the two stores.

## Required references

- Read root `AGENTS.md` and inspect the existing database configuration before making changes.
- Check the installed SQLAlchemy, driver, and Alembic versions. Follow the APIs used by those versions rather than assuming a different version.
- Inspect existing ORM models and migration history before creating or editing tables.

## Responsibilities and data ownership

MySQL stores relational application data, including:

- Users and roles.
- Workspaces and workspace memberships with owner/editor/viewer permissions.
- Document metadata, ownership, and access scope.
- Conversations and messages.
- Processing-job/status records where required.
- User feedback and relevant application settings.

ChromaDB stores vector records and chunk content needed for retrieval, with stable metadata identifiers linking back to MySQL records. Do not store embedding arrays in ordinary MySQL text columns as a substitute for ChromaDB.

## Schema design rules

1. Use explicit primary keys and appropriate foreign keys.
2. Define relationship cardinality clearly and configure SQLAlchemy relationships deliberately.
3. Add `NOT NULL`, `UNIQUE`, and `CHECK` constraints where supported and appropriate.
4. Use suitable MySQL column types and lengths. Store timestamps consistently, preferably in UTC, and convert for display at the application boundary.
5. Add indexes for common lookup and join paths, including ownership filters and foreign keys where appropriate.
6. Use unique constraints for identities such as normalised email addresses and other fields that must not duplicate.
7. Define deletion behaviour deliberately. Do not cascade-delete user documents or conversations without an explicit product requirement and safe policy.
8. Do not store plaintext passwords, authentication tokens, or provider API keys.
9. Avoid duplicated or denormalised data unless there is a measured reason and a consistency strategy.
10. Keep document IDs and vector-store IDs stable so MySQL records can be reconciled with ChromaDB records.

## SQLAlchemy rules

- Reuse the central engine and session factory; never create an engine for each request.
- Use the project's established SQLAlchemy style (synchronous or asynchronous). Do not mix sync and async sessions casually.
- Use typed mappings where supported by the installed SQLAlchemy version.
- Keep ORM models, Pydantic schemas, and repository logic separate.
- Use parameterised ORM/Core queries; never concatenate untrusted input into SQL.
- Use transactions for multi-record changes and explicitly commit or roll back according to the established session lifecycle.
- Eager-load relationships when needed to avoid N+1 query patterns, but avoid loading large collections unnecessarily.
- Paginate list queries and apply sensible limits.

## Alembic migration rules

1. Inspect the current migration head before generating a migration.
2. Generate migrations from model changes, then review the generated file manually.
3. Ensure upgrade and downgrade operations are coherent where downgrade is safe and meaningful.
4. Never edit an already-applied production migration to change historical schema state; create a new migration.
5. Do not run destructive migrations against a production database without explicit user authorisation and a verified backup/rollback plan.
6. Do not reset, drop, or recreate the database as a shortcut.
7. Test migrations against a disposable development/test database.
8. Report migration commands and whether they were actually executed.

## Data isolation and integrity

- Scope user-owned queries by the authenticated user's identity or an authorised organisation scope.
- Scope every workspace query by authenticated membership and enforce private-by-default workspace ownership.
- Require every document and conversation to reference exactly one workspace through a foreign key.
- Add indexes for workspace membership, workspace/document and workspace/conversation lookups.
- Test that a user can own multiple workspaces and have different permissions in other workspaces.
- Never rely on a client-provided `user_id` to establish ownership.
- Check ownership before reading, updating, or deleting documents and conversations.
- Use transactions and idempotent operation patterns where MySQL changes must coordinate with ChromaDB operations.
- Since MySQL and ChromaDB do not share a transaction, design failure handling and reconciliation for partial success. Do not claim cross-store atomicity.

## Configuration and troubleshooting

- Read connection details from environment-based configuration.
- Keep credentials out of source code and logs.
- Use an explicit MySQL driver already selected by the project and document it in dependencies.
- Handle connection failures and pool configuration appropriately.
- When troubleshooting, inspect the exact error, database version, driver version, migration head, and table definition before proposing schema changes.

## Verification

- Test model creation and relationships.
- Test unique and foreign-key constraints.
- Test repository queries and pagination.
- Test transaction rollback and ownership filters.
- Run migration upgrade tests against a test database.
- Report schema changes, indexes, migration files, test commands, and any data-risk considerations.
