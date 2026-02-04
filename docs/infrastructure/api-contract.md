# API Contract — Control Plane (v1)

Base URL: `/api/v1`  
Auth: none (for now)  
Content-Type: `application/json`

---

## Create Agent
**POST** `/agents`

### Request schema
```json
{
  "name": "string",
  "description": "string (optional)",
  "visibility": "private|team|org (optional)",
  "allowed_tools": ["string (optional)"],
  "data_access_tags": ["string (optional)"],
  "safety_level": "low|medium|high (optional)"
}
```

### Response schema (201)
```json
{
  "id": "uuid",
  "name": "string",
  "description": "string",
  "owner_id": "uuid",
  "visibility": "private|team|org",
  "allowed_tools": ["string"],
  "data_access_tags": ["string"],
  "safety_level": "low|medium|high",
  "is_active": true,
  "created_at": "iso-8601",
  "updated_at": "iso-8601"
}
```

### Error cases
- `400 Bad Request`: missing `name`, invalid enum values, malformed JSON
- `409 Conflict`: duplicate agent name within owner scope
- `500 Internal Server Error`: unexpected failures

---

## List Agents
**GET** `/agents`

### Response schema (200)
```json
{
  "items": [
    {
      "id": "uuid",
      "name": "string",
      "description": "string",
      "owner_id": "uuid",
      "visibility": "private|team|org",
      "is_active": true,
      "created_at": "iso-8601",
      "updated_at": "iso-8601"
    }
  ],
  "total": 1
}
```

### Error cases
- `500 Internal Server Error`: unexpected failures

---

## Upload Document
**POST** `/documents`

### Request schema
```json
{
  "agent_id": "uuid (optional)",
  "title": "string",
  "source": "upload|s3|url|db",
  "source_uri": "string (optional)",
  "mime_type": "string",
  "size_bytes": 12345,
  "classification": "public|internal|confidential|restricted",
  "retention_policy": "string (optional)"
}
```

### Response schema (201)
```json
{
  "id": "uuid",
  "owner_id": "uuid",
  "agent_id": "uuid or null",
  "title": "string",
  "source": "upload|s3|url|db",
  "source_uri": "string or null",
  "mime_type": "string",
  "size_bytes": 12345,
  "classification": "public|internal|confidential|restricted",
  "status": "queued|processed|failed",
  "content_hash": "string",
  "created_at": "iso-8601",
  "updated_at": "iso-8601"
}
```

### Error cases
- `400 Bad Request`: missing required fields, invalid enums
- `413 Payload Too Large`: document size exceeds limit
- `404 Not Found`: `agent_id` not found
- `500 Internal Server Error`

---

## Query Agent
**POST** `/agents/{agent_id}/query`

### Request schema
```json
{
  "query": "string",
  "top_k": 5,
  "filters": {
    "classification": ["public", "internal"],
    "tags": ["string"]
  }
}
```

### Response schema (200)
```json
{
  "request_id": "uuid",
  "agent_id": "uuid",
  "query": "string",
  "answer": "string",
  "documents": [
    {
      "document_id": "uuid",
      "title": "string",
      "score": 0.0,
      "snippet": "string"
    }
  ],
  "model": "string",
  "latency_ms": 1234,
  "created_at": "iso-8601"
}
```

### Error cases
- `400 Bad Request`: empty query, invalid filters
- `404 Not Found`: agent does not exist
- `422 Unprocessable Entity`: agent exists but is inactive
- `500 Internal Server Error`

---

## Why API contracts matter in distributed AI systems
- Prevent silent breakage when multiple services exchange payloads.
- Improve debuggability by keeping request/response shapes consistent.
- Enable safe iteration with versioned, stable interfaces.
- Support governance by enforcing policy fields across the pipeline.
