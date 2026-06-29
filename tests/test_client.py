import pytest
from uuid import uuid4, UUID
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock
from rudder_trim_sdk.client import RudderTrimClient

@pytest.fixture
def mock_pool_and_conn():
    mock_conn = AsyncMock()
    mock_conn.fetchrow.return_value = None
    mock_pool = MagicMock()
    
    class MockAcquireContext:
        async def __aenter__(self):
            return mock_conn
        async def __aexit__(self, exc_type, exc_val, exc_tb):
            pass
            
    mock_pool.acquire.return_value = MockAcquireContext()
    return mock_pool, mock_conn

@pytest.mark.asyncio
async def test_fetch_tasks(mock_pool_and_conn):
    mock_pool, mock_conn = mock_pool_and_conn
    org_uuid = uuid4()
    mock_records = [
        {
            "task_id": uuid4(),
            "title": "Task 1",
            "input": "Input 1",
            "acceptable_response": "Acceptable 1",
            "org_id": org_uuid,
            "created_at": datetime.now(timezone.utc)
        }
    ]
    mock_conn.fetch.return_value = mock_records
    
    client = RudderTrimClient(mock_pool)
    tasks = await client.fetch_tasks(org_uuid)
    
    assert len(tasks) == 1
    assert tasks[0].title == "Task 1"
    assert tasks[0].input == "Input 1"
    assert tasks[0].acceptable_response == "Acceptable 1"
    assert tasks[0].org_id == org_uuid
    mock_conn.fetch.assert_called_once()

@pytest.mark.asyncio
async def test_create_eval_run(mock_pool_and_conn):
    mock_pool, mock_conn = mock_pool_and_conn
    client = RudderTrimClient(mock_pool)
    org_uuid = uuid4()
    
    run_id = await client.create_eval_run(total_tasks=5, org_id=org_uuid)
    assert run_id is not None
    mock_conn.execute.assert_called_once()
    args = mock_conn.execute.call_args[0]
    assert "INSERT INTO eval_runs" in args[0]
    assert args[1] == run_id
    assert args[2] == 5
    assert args[3] == org_uuid

@pytest.mark.asyncio
async def test_update_eval_run_status(mock_pool_and_conn):
    mock_pool, mock_conn = mock_pool_and_conn
    client = RudderTrimClient(mock_pool)
    
    run_id = uuid4()
    await client.update_eval_run_status(run_id, "completed")
    mock_conn.execute.assert_called_once()
    args = mock_conn.execute.call_args[0]
    assert "UPDATE eval_runs" in args[0]
    assert args[1] == run_id
    assert args[2] == "completed"

@pytest.mark.asyncio
async def test_record_trace(mock_pool_and_conn):
    mock_pool, mock_conn = mock_pool_and_conn
    client = RudderTrimClient(mock_pool)
    
    trace_id = uuid4()
    task_id = uuid4()
    org_uuid = uuid4()
    api_key_uuid = uuid4()
    
    await client.record_trace(
        trace_id=trace_id,
        task_id=task_id,
        input_msg={"q": "hi"},
        started_at=datetime.now(timezone.utc),
        org_id=org_uuid,
        service_name="test-svc",
        environment="test",
        api_key_id=api_key_uuid
    )
    mock_conn.execute.assert_called_once()
    args = mock_conn.execute.call_args[0]
    assert "INSERT INTO traces" in args[0]
    assert args[1] == str(trace_id)
    assert args[2] == task_id
    assert args[9] == org_uuid
    assert args[10] == "test-svc"
    assert args[11] == "test"
    assert args[12] == api_key_uuid

@pytest.mark.asyncio
async def test_record_span(mock_pool_and_conn):
    mock_pool, mock_conn = mock_pool_and_conn
    client = RudderTrimClient(mock_pool)
    
    span_id = uuid4()
    trace_id = uuid4()
    await client.record_span(
        span_id=span_id,
        trace_id=trace_id,
        name="test_span",
        started_at=datetime.now(timezone.utc)
    )
    mock_conn.execute.assert_called_once()
    args = mock_conn.execute.call_args[0]
    assert "INSERT INTO spans" in args[0]
    assert args[1] == str(span_id)
    assert args[2] == str(trace_id)
    assert args[4] == "test_span"

@pytest.mark.asyncio
async def test_record_trace_cross_tenant_error(mock_pool_and_conn):
    mock_pool, mock_conn = mock_pool_and_conn
    client = RudderTrimClient(mock_pool)
    
    trace_id = uuid4()
    org_a = uuid4()
    org_b = uuid4()
    
    # Mock existing trace owned by org_b
    mock_conn.fetchrow.return_value = {"org_id": org_b}
    
    with pytest.raises(ValueError, match="is owned by another organization"):
        await client.record_trace(
            trace_id=trace_id,
            org_id=org_a,
            started_at=datetime.now(timezone.utc)
        )

@pytest.mark.asyncio
async def test_record_span_cross_tenant_trace_error(mock_pool_and_conn):
    mock_pool, mock_conn = mock_pool_and_conn
    client = RudderTrimClient(mock_pool)
    
    span_id = uuid4()
    trace_id = uuid4()
    org_a = uuid4()
    org_b = uuid4()
    
    # Mock existing trace owned by org_b
    mock_conn.fetchrow.return_value = {"org_id": org_b}
    
    with pytest.raises(ValueError, match="is owned by another organization"):
        await client.record_span(
            span_id=span_id,
            trace_id=trace_id,
            name="test_span",
            started_at=datetime.now(timezone.utc),
            org_id=org_a
        )

