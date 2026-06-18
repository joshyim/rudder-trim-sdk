import json
from typing import List, Optional, Dict, Any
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
        trace_id: UUID,
        input_msg: Dict[str, Any],
        task_id: Optional[UUID] = None,
        eval_run_id: Optional[UUID] = None,
        response_msg: Optional[Dict[str, Any]] = None,
        started_at: datetime = None,
        ended_at: Optional[datetime] = None,
        error: Optional[str] = None,
        org_id: Optional[UUID] = None,
        service_name: Optional[str] = None,
        environment: Optional[str] = None,
        api_key_id: Optional[UUID] = None
    ) -> None:
        """Store a top-level trace for a task execution."""
        target_org_id = org_id or UUID("00000000-0000-0000-0000-000000000000")
        query = """
            INSERT INTO traces (id, task_id, eval_run_id, input, response, started_at, ended_at, error, org_id, service_name, environment, api_key_id)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
            ON CONFLICT (id) DO UPDATE SET
                task_id = COALESCE(EXCLUDED.task_id, traces.task_id),
                eval_run_id = COALESCE(EXCLUDED.eval_run_id, traces.eval_run_id),
                input = COALESCE(EXCLUDED.input, traces.input),
                response = COALESCE(EXCLUDED.response, traces.response),
                started_at = LEAST(EXCLUDED.started_at, traces.started_at),
                ended_at = COALESCE(EXCLUDED.ended_at, traces.ended_at),
                error = COALESCE(EXCLUDED.error, traces.error),
                org_id = COALESCE(EXCLUDED.org_id, traces.org_id),
                service_name = COALESCE(EXCLUDED.service_name, traces.service_name),
                environment = COALESCE(EXCLUDED.environment, traces.environment),
                api_key_id = COALESCE(EXCLUDED.api_key_id, traces.api_key_id)
        """
        async with self.pool.acquire() as conn:
            await conn.execute(
                query,
                trace_id,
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
                api_key_id
            )

    async def record_span(
        self,
        span_id: UUID,
        trace_id: UUID,
        name: str,
        started_at: datetime,
        parent_span_id: Optional[UUID] = None,
        attributes: Optional[Dict[str, Any]] = None,
        ended_at: Optional[datetime] = None
    ) -> None:
        """Store an individual execution span."""
        query = """
            INSERT INTO spans (id, trace_id, parent_span_id, name, attrs, started_at, ended_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
        """
        async with self.pool.acquire() as conn:
            await conn.execute(
                query,
                span_id,
                trace_id,
                parent_span_id,
                name,
                json.dumps(attributes) if attributes else None,
                started_at,
                ended_at
            )
