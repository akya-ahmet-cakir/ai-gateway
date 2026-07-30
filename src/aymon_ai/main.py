import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
import uvicorn
from fastapi import FastAPI

from aymon_ai.agent.graph import AgentRunner
from aymon_ai.api.routes import router
from aymon_ai.application.ports import LlmPort, McpPort
from aymon_ai.application.run_service import InMemoryRunStore, RunService
from aymon_ai.config.settings import Settings, get_settings
from aymon_ai.domain.policy import ToolPolicy
from aymon_ai.providers.llm import FakeLlm, OllamaLlm
from aymon_ai.providers.mcp import FakeMcpClient, StreamableHttpMcpClient


def build_run_service(settings: Settings) -> RunService:
    llm: LlmPort = (
        FakeLlm()
        if settings.llm_mode == "fake"
        else OllamaLlm(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
            timeout_seconds=settings.ollama_timeout_seconds,
        )
    )
    if settings.mcp_mode == "fake":
        mcp: McpPort = FakeMcpClient()
    else:
        if settings.mcp_server_url is None:
            raise RuntimeError("MCP_MODE=streamable_http için MCP_SERVER_URL zorunludur.")
        mcp = StreamableHttpMcpClient(
            server_url=str(settings.mcp_server_url), bearer_token=settings.mcp_bearer_token
        )
    runner = AgentRunner(
        llm=llm,
        mcp=mcp,
        policy=ToolPolicy(settings.max_alarm_limit),
        summary_mode=settings.summary_mode,
    )
    return RunService(store=InMemoryRunStore(), runner=runner)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    structlog.configure(
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.getLevelNamesMapping().get(settings.log_level.upper(), logging.INFO)
        )
    )
    app.state.run_service = build_run_service(settings)
    try:
        yield
    finally:
        await app.state.run_service.runner.llm.aclose()


app = FastAPI(
    title="AyMON AI Gateway",
    version="0.1.0",
    description="Faz 1: read-only alarm sorgusu için LLM/MCP gateway PoC.",
    lifespan=lifespan,
)
app.include_router(router)


def run() -> None:
    settings = get_settings()
    uvicorn.run(
        "aymon_ai.main:app",
        host=settings.server_host,
        port=settings.server_port,
        reload=False,
    )
