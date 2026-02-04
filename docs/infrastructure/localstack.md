# LocalStack for AutoRAG Studio

## What LocalStack simulates
LocalStack provides a local emulator for many AWS services so you can develop and test cloud integrations without hitting real AWS endpoints. In this setup we enable:

- **S3**: object storage APIs for buckets and objects.
- **Lambda**: serverless function management and invocation APIs.
- **IAM**: basic identity and access management APIs used by tools that create roles/policies.

## What LocalStack does  **not**  simulate
LocalStack is not a full AWS cloud environment. Key limitations include:

- **Not a real AWS account**: no actual AWS billing, quotas, or account-level settings.
- **Partial feature coverage**: some APIs are missing or only partially implemented; behavior can differ from AWS.
- **No managed infrastructure**: it does not replicate AWS networking primitives, global service behaviors, or managed scaling.
- **No production guarantees**: performance, durability, and security are not equivalent to AWS.

## Docker Compose
Use the following `docker-compose.yml` at the repo root:

```yaml
version: "3.8"

services:
  localstack:
    image: localstack/localstack:3.4
    container_name: autorag-localstack
    ports:
      - "4566:4566"
    environment:
      - SERVICES=s3,lambda,iam
      - EDGE_PORT=4566
      - DEFAULT_REGION=us-east-1
      - LS_LOG=info
    volumes:
      - "./localstack-data:/var/lib/localstack"
      - "/var/run/docker.sock:/var/run/docker.sock"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:4566/health"]
      interval: 10s
      timeout: 5s
      retries: 10
```

## Verify S3 using AWS CLI
1. Start LocalStack:
   ```bash
   docker compose up -d
   ```

2. List buckets via the LocalStack endpoint:
   ```bash
   aws --endpoint-url=http://localhost:4566 s3 ls
   ```

If the command returns an empty list (or buckets you created earlier), S3 is responding.
