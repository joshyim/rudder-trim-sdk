from typing import Optional, Dict, Any, List, Union
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel

class Trace(BaseModel):
    """A pipeline execution trace."""
    id: Union[str, UUID]
    task_id: Optional[UUID] = None
    eval_run_id: Optional[UUID] = None
    input: Optional[Dict[str, Any]] = None
    response: Optional[Dict[str, Any]] = None
    started_at: datetime
    ended_at: Optional[datetime] = None
    error: Optional[str] = None
    org_id: Optional[UUID] = None
    service_name: Optional[str] = None
    environment: Optional[str] = None
    api_key_id: Optional[UUID] = None

class Span(BaseModel):
    """An individual execution span within a trace."""
    id: Union[str, UUID]
    trace_id: Union[str, UUID]
    parent_span_id: Optional[Union[str, UUID]] = None
    name: str
    attrs: Optional[Dict[str, Any]] = None
    started_at: datetime
    ended_at: Optional[datetime] = None


