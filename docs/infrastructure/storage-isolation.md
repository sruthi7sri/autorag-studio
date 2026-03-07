# Per-Agent Storage Strategy (LocalStack S3 -> AWS Pattern)

## Goal
Guarantee hard document isolation so one agent cannot read another agent's data.

## Strategy Implemented
- Isolation mode is configurable by env var `S3_ISOLATION_MODE`.
- `bucket` mode (default): one bucket per agent.
  - Bucket pattern: `autorag-agent-<agent_id>`
  - Object key pattern: `documents/<document_id>-<suffix>-<filename>`
- `prefix` mode: one shared bucket with strict per-agent prefixes.
  - Bucket: `S3_SHARED_BUCKET` (default `autorag-documents`)
  - Prefix pattern: `agent-<agent_id>/documents/...`

## Why This Prevents Cross-Agent Sharing
- The upload path always derives from the server-side `agent_id`.
- Clients cannot choose arbitrary bucket/key.
- Agent ownership is validated before upload.

## AWS Best Practices for Tenant Isolation
- Prefer separate buckets for strong isolation and simpler bucket policy boundaries.
- If bucket-per-tenant is not feasible, enforce strict prefix IAM conditions:
  - `s3:prefix` + explicit `Deny` on out-of-prefix access.
- Never trust client-provided bucket/key names.
- Keep object keys opaque and non-guessable (`document_id` + random suffix).
- Log all writes and access attempts for auditability.
- Use server-side encryption (SSE-S3/SSE-KMS) in real AWS.

## Environment Variables
- `LOCALSTACK_ENDPOINT` (default `http://localhost:4566`)
- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`
- `S3_ISOLATION_MODE` = `bucket` or `prefix`
- `AGENT_BUCKET_PREFIX` (default `autorag-agent`)
- `S3_SHARED_BUCKET` (used only in prefix mode)
