import json
from typing import List, Optional, Dict, Any, Union
from datetime import datetime
from uuid import UUID, uuid4
import asyncpg

from .models import TaskResponse, EvalRun, Trace, Span

class RudderTrimClient:
    """Client for interacting with the Rudder Trim database."""

    def __init__(self, pool: asyncpg.Pool):
        self.pool = pool

    async def fetch_tasks(self, org_id: Optional[UUID] = None) -> List[TaskResponse]:
        """Retrieve all pending evaluation tasks for an organization."""
        target_org_id = org_id or UUID("00000000-0000-0000-0000-000000000000")
        query = "SELECT task_id, title, input, acceptable_response, org_id, created_at FROM tasks WHERE org_id = $1 ORDER BY created_at ASC;"
        async with self.pool.acquire() as conn:
            records = await conn.fetch(query, target_org_id)
            
        tasks = []
        for record in records:
            tasks.append(
                TaskResponse(
                    task_id=record["task_id"],
                    title=record["title"],
                    input=record["input"],
                    acceptable_response=record["acceptable_response"],
                    org_id=record["org_id"],
                    created_at=str(record["created_at"])
                )
            )
        return tasks

    async def create_eval_run(self, total_tasks: int, org_id: Optional[UUID] = None) -> UUID:
        """Initialize a new eval run."""
        run_id = uuid4()
        target_org_id = org_id or UUID("00000000-0000-0000-0000-000000000000")
        query = """
            INSERT INTO eval_runs (id, total_tasks, status, org_id)
            VALUES ($1, $2, 'pending', $3)
        """
        async with self.pool.acquire() as conn:
            await conn.execute(query, run_id, total_tasks, target_org_id)
        return run_id

    async def update_eval_run_status(
        self, 
        eval_run_id: UUID, 
        status: str, 
        started_at: Optional[datetime] = None, 
        ended_at: Optional[datetime] = None
    ) -> None:
        """Update metadata for an eval run."""
        query = """
            UPDATE eval_runs
            SET status = $2, started_at = COALESCE($3, started_at), ended_at = COALESCE($4, ended_at)
            WHERE id = $1
        """
        async with self.pool.acquire() as conn:
            await conn.execute(query, eval_run_id, status, started_at, ended_at)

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
        # OTel specific parameters
        service_version: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        duration_ms: Optional[int] = None,
        span_count: int = 0,
        status: Optional[str] = None,
        resource_attributes: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Store a top-level trace for a task execution."""
        target_org_id = org_id or UUID("00000000-0000-0000-0000-000000000000")
        query = """
            INSERT INTO traces (
                id, task_id, eval_run_id, input, response, started_at, ended_at, error, org_id, service_name, environment, api_key_id,
                service_version, start_time, end_time, duration_ms, span_count, status, resource_attributes
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19)
            ON CONFLICT (id) DO UPDATE SET
                task_id = COALESCE(EXCLUDED.task_id, traces.task_id),
                eval_run_id = COALESCE(EXCLUDED.eval_run_id, traces.eval_run_id),
                input = COALESCE(EXCLUDED.input, traces.input),
                response = COALESCE(EXCLUDED.response, traces.response),
                started_at = LEAST(COALESCE(EXCLUDED.started_at, EXCLUDED.start_time, traces.started_at), traces.started_at),
                ended_at = GREATEST(COALESCE(EXCLUDED.ended_at, EXCLUDED.end_time, traces.ended_at), traces.ended_at),
                error = COALESCE(EXCLUDED.error, traces.error),
                org_id = COALESCE(traces.org_id, EXCLUDED.org_id),
                service_name = COALESCE(EXCLUDED.service_name, traces.service_name),
                environment = COALESCE(EXCLUDED.environment, traces.environment),
                api_key_id = COALESCE(EXCLUDED.api_key_id, traces.api_key_id),
                service_version = COALESCE(EXCLUDED.service_version, traces.service_version),
                start_time = LEAST(COALESCE(EXCLUDED.start_time, EXCLUDED.started_at, traces.start_time), traces.start_time),
                end_time = GREATEST(COALESCE(EXCLUDED.end_time, EXCLUDED.ended_at, traces.end_time), traces.end_time),
                duration_ms = COALESCE(
                    EXTRACT(EPOCH FROM (GREATEST(COALESCE(EXCLUDED.end_time, EXCLUDED.ended_at, traces.end_time), traces.end_time) - LEAST(COALESCE(EXCLUDED.start_time, EXCLUDED.started_at, traces.start_time), traces.start_time))) * 1000,
                    EXCLUDED.duration_ms,
                    traces.duration_ms
                ),
                span_count = traces.span_count + EXCLUDED.span_count,
                status = COALESCE(EXCLUDED.status, traces.status),
                resource_attributes = COALESCE(traces.resource_attributes, EXCLUDED.resource_attributes)
        """
        async with self.pool.acquire() as conn:
            # Check if trace exists and belongs to a different organization
            existing = await conn.fetchrow("SELECT org_id FROM traces WHERE id = $1", str(trace_id))
            if existing:
                existing_org_id = existing["org_id"] or UUID("00000000-0000-0000-0000-000000000000")
                if existing_org_id != target_org_id:
                    raise ValueError(f"Trace {trace_id} is owned by another organization.")

            await conn.execute(
                query,
                str(trace_id),
                task_id,
                eval_run_id,
                json.dumps(input_msg) if input_msg is not None else None,
                json.dumps(response_msg) if response_msg is not None else None,
                started_at,
                ended_at,
                error,
                target_org_id,
                service_name,
                environment,
                api_key_id,
                service_version,
                start_time,
                end_time,
                duration_ms,
                span_count,
                status,
                json.dumps(resource_attributes) if resource_attributes else None
            )

    async def record_span(
        self,
        span_id: Union[str, UUID],
        trace_id: Union[str, UUID],
        name: str,
        started_at: datetime,
        parent_span_id: Optional[Union[str, UUID]] = None,
        attributes: Optional[Dict[str, Any]] = None,
        ended_at: Optional[datetime] = None,
        # OTel specific parameters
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
        target_org_id = org_id or UUID("00000000-0000-0000-0000-000000000000")
        query = """
            INSERT INTO spans (
                id, trace_id, parent_span_id, name, attrs, started_at, ended_at,
                org_id, kind, start_time, end_time, duration_ms, status_code, status_message, events, input, output
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17)
            ON CONFLICT (id) DO UPDATE SET
                parent_span_id = COALESCE(EXCLUDED.parent_span_id, spans.parent_span_id),
                name = COALESCE(EXCLUDED.name, spans.name),
                attrs = COALESCE(EXCLUDED.attrs, spans.attrs),
                started_at = COALESCE(EXCLUDED.started_at, spans.started_at),
                ended_at = COALESCE(EXCLUDED.ended_at, spans.ended_at),
                org_id = COALESCE(spans.org_id, EXCLUDED.org_id),
                kind = COALESCE(EXCLUDED.kind, spans.kind),
                start_time = COALESCE(EXCLUDED.start_time, spans.start_time),
                end_time = COALESCE(EXCLUDED.end_time, spans.end_time),
                duration_ms = COALESCE(EXCLUDED.duration_ms, spans.duration_ms),
                status_code = COALESCE(EXCLUDED.status_code, spans.status_code),
                status_message = COALESCE(EXCLUDED.status_message, spans.status_message),
                events = COALESCE(EXCLUDED.events, spans.events),
                input = COALESCE(EXCLUDED.input, spans.input),
                output = COALESCE(EXCLUDED.output, spans.output)
        """
        async with self.pool.acquire() as conn:
            # Check if referenced trace exists and belongs to a different organization
            trace_record = await conn.fetchrow("SELECT org_id FROM traces WHERE id = $1", str(trace_id))
            if trace_record:
                existing_trace_org = trace_record["org_id"] or UUID("00000000-0000-0000-0000-000000000000")
                if existing_trace_org != target_org_id:
                    raise ValueError(f"Trace {trace_id} is owned by another organization.")
                    
            # Check if span exists and belongs to a different organization
            span_record = await conn.fetchrow("SELECT org_id FROM spans WHERE id = $1", str(span_id))
            if span_record:
                existing_span_org = span_record["org_id"] or UUID("00000000-0000-0000-0000-000000000000")
                if existing_span_org != target_org_id:
                    raise ValueError(f"Span {span_id} is owned by another organization.")

            await conn.execute(
                query,
                str(span_id),
                str(trace_id),
                str(parent_span_id) if parent_span_id else None,
                name,
                json.dumps(attributes) if attributes else None,
                started_at,
                ended_at,
                target_org_id,
                kind,
                start_time,
                end_time,
                duration_ms,
                status_code,
                status_message,
                json.dumps(events) if events else None,
                json.dumps(input) if input is not None else None,
                json.dumps(output) if output is not None else None
            )

