import json
from typing import List, Optional, Dict, Any, Union
from datetime import datetime, timezone
from uuid import UUID, uuid4
import httpx

from .models import Trace, Span

class RudderTrimClient:
    """Client for interacting with the Rudder Trim HTTP/REST API."""

    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}"
        }
        self._client: Optional[httpx.AsyncClient] = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient()
        return self._client

    async def close(self) -> None:
        """Close the underlying HTTP client."""
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()

    async def __aenter__(self) -> "RudderTrimClient":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()

    async def record_trace(
        self,
        trace_id: Union[str, UUID],
        input_msg: Optional[Dict[str, Any]] = None,
        task_id: Optional[UUID] = None,
        eval_run_id: Optional[UUID] = None,
        response_msg: Optional[Dict[str, Any]] = None,
        started_at: Optional[datetime] = None,
        ended_at: Optional[datetime] = None,
        error: Optional[str] = None,
        org_id: Optional[UUID] = None,
        service_name: Optional[str] = None,
        environment: Optional[str] = None,
        api_key_id: Optional[UUID] = None,
        # OTel specific parameters (accepted but mapped to Trace model/headers)
        service_version: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        duration_ms: Optional[int] = None,
        span_count: int = 0,
        status: Optional[str] = None,
        resource_attributes: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Store a top-level trace for a task execution."""
        trace_obj = Trace(
            id=trace_id,
            task_id=task_id,
            eval_run_id=eval_run_id,
            input=input_msg,
            response=response_msg,
            started_at=started_at or datetime.now(timezone.utc),
            ended_at=ended_at,
            error=error,
            org_id=org_id,
            service_name=service_name,
            environment=environment,
            api_key_id=api_key_id
        )
        payload = json.loads(trace_obj.model_dump_json())
        
        headers = self.headers.copy()
        if service_name:
            headers["x-service-name"] = service_name
        if environment:
            headers["x-environment"] = environment

        client = self._get_client()
        response = await client.post(
            f"{self.base_url}/api/v1/telemetry/traces",
            json=payload,
            headers=headers
        )
        response.raise_for_status()

    async def record_span(
        self,
        span_id: Union[str, UUID],
        trace_id: Union[str, UUID],
        name: str,
        started_at: datetime,
        parent_span_id: Optional[Union[str, UUID]] = None,
        attributes: Optional[Dict[str, Any]] = None,
        ended_at: Optional[datetime] = None,
        # OTel specific parameters (accepted for compatibility)
        org_id: Optional[UUID] = None,
        kind: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        duration_ms: Optional[int] = None,
        status_code: Optional[str] = None,
        status_message: Optional[str] = None,
        events: Optional[List[Dict[str, Any]]] = None,
        input: Optional[Dict[str, Any]] = None,
        output: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Store an individual execution span."""
        span_obj = Span(
            id=span_id,
            trace_id=trace_id,
            parent_span_id=parent_span_id,
            name=name,
            attrs=attributes,
            started_at=started_at,
            ended_at=ended_at
        )
        payload = json.loads(span_obj.model_dump_json())

        client = self._get_client()
        response = await client.post(
            f"{self.base_url}/api/v1/telemetry/spans",
            json=payload,
            headers=self.headers
        )
        response.raise_for_status()

