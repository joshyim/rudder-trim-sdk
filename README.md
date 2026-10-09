# Rudder Trim SDK

Python SDK client for logging telemetry traces and spans to the Rudder Trim Backend API.

## Installation

Using `uv` (recommended):
```bash
uv add rudder-trim-sdk
```

Using `pip`:
```bash
pip install rudder-trim-sdk
```

## Compatibility

| SDK Version | Backend (Legacy Paths) | Backend (New ADR 0001 Paths) |
| :--- | :--- | :--- |
| **SDK 0.1.0** | Works | 404 on ingest |
| **SDK $\ge$ 0.1.1** | 404 on ingest | Works |

> [!IMPORTANT]
> **Clean Break:** SDK versions $\ge$ 0.1.1 require a Rudder Trim backend running the new REST endpoints (`/api/v1/traces` and `/api/v1/spans`). SDK 0.1.0 is not supported against newer backends.

## Backend Service Configuration (`base_url`)

When configuring `base_url` for `RudderTrimClient`:
- **Local Dev:** In local development running combined mode (e.g. `http://localhost:8765`), `base_url` can point directly to the combined server.
- **Test / Production (Split Mode):** In multi-service deployments with separated `SERVICE_MODE` routers, `base_url` **must point directly to the Ingestion Service**.
- **Important:** If `base_url` is mistakenly pointed at the Dashboard Service, requests will receive **HTTP 405 (Method Not Allowed)** rather than 404, because the Dashboard service only exposes read routes (`GET /api/v1/traces`).


## Quick Start

### Using the Async Context Manager (Recommended)

Reusing the client connection pool via the async context manager:

```python
import uuid
from datetime import datetime, timezone
from rudder_trim_sdk.client import RudderTrimClient

async def main():
    async with RudderTrimClient(
        base_url="http://localhost:8765", 
        api_key="your_api_key"
    ) as client:
        trace_id = uuid.uuid4()
        task_id = uuid.uuid4()

        # Log a high-level trace execution
        await client.record_trace(
            trace_id=trace_id,
            task_id=task_id,
            input_msg={"query": "Evaluate my response"},
            started_at=datetime.now(timezone.utc)
        )

        # Log a sub-operation span within the trace
        await client.record_span(
            span_id=uuid.uuid4(),
            trace_id=trace_id,
            name="retrieval_step",
            started_at=datetime.now(timezone.utc),
            attributes={"chunks_retrieved": 3}
        )
```

### Manual Initialization and Close

If you manage the lifecycle of the client manually in your application (e.g. in startup/shutdown hooks of a web framework):

```python
from rudder_trim_sdk.client import RudderTrimClient

client = RudderTrimClient(base_url="http://localhost:8765", api_key="your_api_key")

# ... record traces/spans ...

# Remember to close the client to release connection pools
await client.close()
```
