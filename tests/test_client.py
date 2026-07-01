import pytest
import httpx
from uuid import uuid4, UUID
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from rudder_trim_sdk.client import RudderTrimClient

@pytest.fixture
def mock_http():
    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client_instance = AsyncMock()
        mock_client_instance.is_closed = False
        mock_client_class.return_value = mock_client_instance
        mock_client_class.return_value.__aenter__.return_value = mock_client_instance
        yield mock_client_instance

@pytest.mark.asyncio
async def test_record_trace(mock_http):
    trace_id = uuid4()
    task_id = uuid4()
    org_uuid = uuid4()
    api_key_uuid = uuid4()
    started_at = datetime.now(timezone.utc)
    
    mock_response = MagicMock()
    mock_http.post.return_value = mock_response
    
    client = RudderTrimClient(base_url="http://mock-api", api_key="test_key")
    await client.record_trace(
        trace_id=trace_id,
        task_id=task_id,
        input_msg={"q": "hi"},
        started_at=started_at,
        org_id=org_uuid,
        service_name="test-svc",
        environment="test",
        api_key_id=api_key_uuid
    )
    
    mock_http.post.assert_called_once()
    args, kwargs = mock_http.post.call_args
    assert args[0] == "http://mock-api/api/v1/telemetry/traces"
    assert kwargs["json"]["id"] == str(trace_id)
    assert kwargs["json"]["task_id"] == str(task_id)
    assert kwargs["json"]["org_id"] == str(org_uuid)
    assert kwargs["json"]["service_name"] == "test-svc"
    assert kwargs["json"]["environment"] == "test"
    assert kwargs["json"]["api_key_id"] == str(api_key_uuid)
    assert kwargs["headers"]["x-service-name"] == "test-svc"
    assert kwargs["headers"]["x-environment"] == "test"
    assert kwargs["headers"]["Authorization"] == "Bearer test_key"

@pytest.mark.asyncio
async def test_record_span(mock_http):
    span_id = uuid4()
    trace_id = uuid4()
    started_at = datetime.now(timezone.utc)
    
    mock_response = MagicMock()
    mock_http.post.return_value = mock_response
    
    client = RudderTrimClient(base_url="http://mock-api", api_key="test_key")
    await client.record_span(
        span_id=span_id,
        trace_id=trace_id,
        name="test_span",
        started_at=started_at
    )
    
    mock_http.post.assert_called_once()
    args, kwargs = mock_http.post.call_args
    assert args[0] == "http://mock-api/api/v1/telemetry/spans"
    assert kwargs["json"]["id"] == str(span_id)
    assert kwargs["json"]["trace_id"] == str(trace_id)
    assert kwargs["json"]["name"] == "test_span"
    assert kwargs["headers"]["Authorization"] == "Bearer test_key"

@pytest.mark.asyncio
async def test_record_trace_http_error(mock_http):
    trace_id = uuid4()
    mock_response = MagicMock()
    mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
        message="Forbidden",
        request=MagicMock(),
        response=MagicMock(status_code=403)
    )
    mock_http.post.return_value = mock_response
    
    client = RudderTrimClient(base_url="http://mock-api", api_key="test_key")
    with pytest.raises(httpx.HTTPStatusError):
        await client.record_trace(
            trace_id=trace_id,
            started_at=datetime.now(timezone.utc)
        )

@pytest.mark.asyncio
async def test_client_lifecycle(mock_http):
    client = RudderTrimClient(base_url="http://mock-api", api_key="test_key")
    client._get_client()
    await client.close()
    mock_http.aclose.assert_called_once()

@pytest.mark.asyncio
async def test_client_context_manager(mock_http):
    async with RudderTrimClient(base_url="http://mock-api", api_key="test_key") as client:
        client._get_client()
    
    mock_http.aclose.assert_called_once()


