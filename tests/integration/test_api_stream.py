import json

import pytest
from fastapi.testclient import TestClient

from aymon_ai.config.settings import get_settings
from aymon_ai.main import app


@pytest.fixture(autouse=True)
def use_fake_runtime(monkeypatch: pytest.MonkeyPatch) -> None:
    """HTTP integration testi dış Ollama/MCP yerine deterministic adapterlarla çalışır."""
    monkeypatch.setenv("LLM_MODE", "fake")
    monkeypatch.setenv("MCP_MODE", "fake")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_alarm_run_emits_expected_sse_events() -> None:
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/runs",
            json={
                "conversation_id": "conversation-1",
                "message": {"content": "Son 10 aktif alarmı getir."},
            },
        )
        assert created.status_code == 202
        stream = client.get(created.json()["stream_url"])

    assert stream.status_code == 200
    event_types = [
        line.removeprefix("event: ")
        for line in stream.text.splitlines()
        if line.startswith("event:")
    ]
    assert event_types[:3] == ["run.started", "tool.started", "tool.completed"]
    assert event_types[-1] == "run.completed"
    assert event_types.count("message.delta") > 0
    data = [
        line.removeprefix("data: ") for line in stream.text.splitlines() if line.startswith("data:")
    ]
    tool_completed = next(json.loads(item) for item in data if '"artifact"' in item)
    assert tool_completed["artifact"]["rows"][0]["rid"] == "alarm-001"
    assert tool_completed["artifact"]["total"] == 40


def test_health_and_unknown_run() -> None:
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        response = client.get("/api/v1/runs/run_missing/events")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "RUN_NOT_FOUND"
