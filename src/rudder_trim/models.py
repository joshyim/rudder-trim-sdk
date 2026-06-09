from typing import Optional, Dict, Any, List
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field

class TaskCreate(BaseModel):
    """Schema for parsing and validating an incoming task for ingestion."""
    title: str = Field(..., description="Title of the evaluation task.")
    input: str = Field(..., description="The query/input to be evaluated.")
    acceptable_response: Optional[str] = Field(None, description="Human-readable text describing a good answer.")

class TaskResponse(TaskCreate):
    """Schema representing an evaluation task as returned from the DB."""
    task_id: UUID
    created_at: str

class TraceMessage(BaseModel):
    message: str
    role: str
    metadata: Optional[Dict[str, Any]] = None

class EvalRun(BaseModel):
    id: UUID
    initiated_at: datetime
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    total_tasks: int
    status: str

class Trace(BaseModel):
    """A pipeline execution trace. task_id and eval_run_id are nullable for passive (non-eval) executions."""
    id: UUID
    task_id: Optional[UUID] = None
    eval_run_id: Optional[UUID] = None
    input: Optional[Dict[str, Any]] = None
    response: Optional[Dict[str, Any]] = None
    started_at: datetime
    ended_at: Optional[datetime] = None
    error: Optional[str] = None

class Span(BaseModel):
    """An individual execution span within a trace."""
    id: UUID
    trace_id: UUID
    parent_span_id: Optional[UUID] = None
    name: str
    attrs: Optional[Dict[str, Any]] = None
    started_at: datetime
    ended_at: Optional[datetime] = None
