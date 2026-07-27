import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from aymon_ai.agent.graph import AgentRunner
from aymon_ai.domain.errors import GatewayError, RunNotFoundError


@dataclass
class RunRecord:
    run_id: str
    conversation_id: str
    message: str
    request_id: str
    events: list[dict[str, Any]] = field(default_factory=list)
    completed: bool = False
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class InMemoryRunStore:
    """Faz 1 için process-local run store; Faz 3'te PostgreSQL checkpoint ile değiştirilir."""

    def __init__(self) -> None:
        self._runs: dict[str, RunRecord] = {}

    def create(self, *, conversation_id: str, message: str) -> RunRecord:
        run_id = f"run_{uuid4().hex}"
        record = RunRecord(
            run_id=run_id,
            conversation_id=conversation_id,
            message=message,
            request_id=f"req_{uuid4().hex}",
        )
        self._runs[run_id] = record
        return record

    def get(self, run_id: str) -> RunRecord:
        try:
            return self._runs[run_id]
        except KeyError as exc:
            raise RunNotFoundError("Run bulunamadı.", details={"run_id": run_id}) from exc


class RunService:
    def __init__(self, store: InMemoryRunStore, runner: AgentRunner) -> None:
        self.store = store
        self.runner = runner

    def create_run(self, *, conversation_id: str, message: str) -> RunRecord:
        return self.store.create(conversation_id=conversation_id, message=message)

    async def event_stream(self, run_id: str) -> AsyncIterator[dict[str, Any]]:
        record = self.store.get(run_id)
        async with record.lock:
            if not record.completed:
                record.events = await self._execute(record)
                record.completed = True
        for event in record.events:
            yield event

    async def _execute(self, record: RunRecord) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = [self._event(record, "run.started", {"status": "running"})]
        try:
            result = await self.runner.run(record.message)
            if result.tool_call is not None and result.artifact is not None:
                events.append(self._event(record, "tool.started", result.tool_call.model_dump()))
                events.append(
                    self._event(
                        record,
                        "tool.completed",
                        {
                            "tool_call_id": result.tool_call.id,
                            "artifact": result.artifact.model_dump(),
                        },
                    )
                )
            for chunk in self._chunks(result.text):
                events.append(self._event(record, "message.delta", {"text": chunk}))
            events.append(
                self._event(
                    record,
                    "run.completed",
                    {
                        "status": "completed",
                        "artifacts": [result.artifact.model_dump()] if result.artifact else [],
                    },
                )
            )
        except GatewayError as exc:
            events.append(
                self._event(
                    record,
                    "run.failed",
                    {
                        "error": {
                            "code": exc.code,
                            "message": str(exc),
                            "retryable": exc.retryable,
                            "request_id": record.request_id,
                            "details": exc.details,
                        }
                    },
                )
            )
        return [{**event, "id": str(index)} for index, event in enumerate(events, start=1)]

    @staticmethod
    def _chunks(text: str) -> list[str]:
        return [f"{part} " for part in text.split()]

    @staticmethod
    def _event(record: RunRecord, event_type: str, data: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": str(len(record.events) + 1),
            "event": event_type,
            "data": {"run_id": record.run_id, "request_id": record.request_id, **data},
        }


def encode_sse(event: dict[str, Any]) -> str:
    data = json.dumps(event["data"], ensure_ascii=False)
    return f"id: {event['id']}\nevent: {event['event']}\ndata: {data}\n\n"
