from collections.abc import AsyncIterator
from typing import cast

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse

from aymon_ai.api.schemas import CreateRunRequest, CreateRunResponse, ErrorBody, ErrorResponse
from aymon_ai.application.run_service import RunService, encode_sse
from aymon_ai.domain.errors import GatewayError

router = APIRouter()


def get_run_service(request: Request) -> RunService:
    return cast(RunService, request.app.state.run_service)


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
async def ready(request: Request) -> dict[str, str]:
    return {"status": "ready" if hasattr(request.app.state, "run_service") else "not_ready"}


@router.post("/api/v1/runs", status_code=202, response_model=CreateRunResponse)
async def create_run(payload: CreateRunRequest, request: Request) -> CreateRunResponse:
    run = get_run_service(request).create_run(
        conversation_id=payload.conversation_id, message=payload.message.content
    )
    return CreateRunResponse(
        run_id=run.run_id,
        conversation_id=run.conversation_id,
        stream_url=f"/api/v1/runs/{run.run_id}/events",
        request_id=run.request_id,
    )


@router.get(
    "/api/v1/runs/{run_id}/events",
    response_model=None,
    responses={404: {"model": ErrorResponse}},
)
async def run_events(run_id: str, request: Request) -> StreamingResponse | JSONResponse:
    service = get_run_service(request)
    try:
        service.store.get(run_id)
    except GatewayError as exc:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                error=ErrorBody(
                    code=exc.code, message=str(exc), retryable=exc.retryable, details=exc.details
                )
            ).model_dump(),
        )

    async def stream() -> AsyncIterator[str]:
        async for event in service.event_stream(run_id):
            yield encode_sse(event)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
