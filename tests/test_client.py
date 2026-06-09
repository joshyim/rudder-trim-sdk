import pytest
from uuid import uuid4
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock
from rudder_trim.client import RudderTrimClient

@pytest.fixture
def mock_pool_and_conn():
    mock_conn = AsyncMock()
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
    mock_records = [
        {
            "task_id": uuid4(),
            "title": "Task 1",
            "input": "Input 1",
            "acceptable_response": "Acceptable 1",
            "created_at": datetime.now(timezone.utc)
        }
    ]
    mock_conn.fetch.return_value = mock_records
    
    client = RudderTrimClient(mock_pool)
    tasks = await client.fetch_tasks()
    
    assert len(tasks) == 1
    assert tasks[0].title == "Task 1"
    assert tasks[0].input == "Input 1"
    assert tasks[0].acceptable_response == "Acceptable 1"
    mock_conn.fetch.assert_called_once()

@pytest.mark.asyncio
async def test_create_eval_run(mock_pool_and_conn):
    mock_pool, mock_conn = mock_pool_and_conn
    client = RudderTrimClient(mock_pool)
    
    run_id = await client.create_eval_run(total_tasks=5)
    assert run_id is not None
    mock_conn.execute.assert_called_once()
    args = mock_conn.execute.call_args[0]
    assert "INSERT INTO eval_runs" in args[0]
    assert args[1] == run_id
    assert args[2] == 5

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
    await client.record_trace(
        trace_id=trace_id,
        task_id=task_id,
        input_msg={"q": "hi"},
        started_at=datetime.now(timezone.utc)
    )
    mock_conn.execute.assert_called_once()
    args = mock_conn.execute.call_args[0]
    assert "INSERT INTO traces" in args[0]
    assert args[1] == trace_id
    assert args[2] == task_id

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
    assert args[1] == span_id
    assert args[2] == trace_id
    assert args[4] == "test_span"
