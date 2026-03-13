# Week 2 Day 5 - Threat Model (AutoRAG Studio)

## Scope
System components considered:
- Control plane: Django + DRF
- Execution plane: FastAPI RAG service
- Data plane: S3/LocalStack storage, document metadata DB
- UI: React internal dashboard

## Threats and Current Mitigations

### 1) Unauthorized access
Risk:
- Unauthenticated or improperly authenticated users access protected APIs.
- Stolen user token used to perform control-plane actions.

Current mitigations:
- JWT authentication on protected DRF endpoints.
- Frontend protected routes and automatic 401 handling.
- Owner-scoped querysets enforce per-user agent visibility.
- Separate runtime credential type (agent API key) for execution calls.

Residual risk / next hardening:
- Add refresh-token rotation and token revocation list.
- Add rate limits and account lockout for repeated auth failures.

### 2) Data leakage
Risk:
- One agent can access another agent's documents.
- Incorrect storage path or API filtering exposes cross-tenant data.

Current mitigations:
- Document upload validates authenticated user owns target agent.
- Document listing is owner-scoped.
- Per-agent storage boundary strategy (bucket/prefix isolation).
- Query endpoints tie retrieval to validated agent identity.

Residual risk / next hardening:
- Add explicit storage IAM policies for production AWS.
- Add periodic policy tests to detect cross-agent access regressions.

### 3) API abuse
Risk:
- Automated scraping, credential stuffing, high-volume abuse on query endpoints.
- Replayed or leaked keys continue to be used.

Current mitigations:
- Query endpoints require `X-Agent-Key`.
- FastAPI validates keys against control plane on each request.
- API keys are stored hashed and can be rotated per agent.
- Invalid/missing keys return unauthorized before execution work starts.

Residual risk / next hardening:
- Add per-IP and per-agent rate limiting.
- Add key age policies and forced rotation windows.
- Add anomaly alerts on sudden traffic spikes per key.

### 4) Prompt injection
Risk:
- Malicious uploaded content or user prompts manipulate downstream generation.
- Unsafe tools/data exposure from unrestricted agent behavior.

Current mitigations:
- Agent metadata carries safety/visibility scope into execution flow.
- Query and document operations are scoped per agent identity.
- Query logging preserves traceability for suspicious prompts and outputs.

Residual risk / next hardening:
- Add prompt/content sanitization and policy filters pre-inference.
- Add retrieval-time document trust scoring.
- Add output guardrails and blocked tool invocation policies.

## Why current design is defensible
- Identity split: humans use JWT; agents use API keys.
- Trust split: execution plane validates identity via control plane.
- Data split: storage and query access are agent-scoped.
- Evidence split: query logs provide auditable traces for operations and incidents.

