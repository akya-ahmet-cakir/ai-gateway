from dataclasses import dataclass
from typing import Any

from langgraph.graph import END, START, StateGraph

from aymon_ai.application.ports import LlmPort, McpPort
from aymon_ai.domain.models import AlarmArtifact, ToolCall
from aymon_ai.domain.policy import ToolPolicy

from .state import AgentState


@dataclass
class AgentResult:
    text: str
    tool_call: ToolCall | None
    artifact: AlarmArtifact | None


class AgentRunner:
    """Tek, explicit ve read-only LangGraph akışı."""

    def __init__(
        self,
        llm: LlmPort,
        mcp: McpPort,
        policy: ToolPolicy,
        summary_mode: str = "llm",
    ) -> None:
        self.llm = llm
        self.mcp = mcp
        self.policy = policy
        self.summary_mode = summary_mode
        self.graph = self._build_graph()

    def _build_graph(self) -> Any:
        graph = StateGraph(AgentState)
        graph.add_node("classify_request", self._classify_request)
        graph.add_node("build_tool_set", self._build_tool_set)
        graph.add_node("call_model", self._call_model)
        graph.add_node("policy_check", self._policy_check)
        graph.add_node("execute_tools", self._execute_tools)
        graph.add_node("assemble_response", self._assemble_response)
        graph.add_edge(START, "classify_request")
        graph.add_conditional_edges(
            "classify_request",
            lambda state: "tool" if state["route"] == "tool_candidate" else "chat",
            {"tool": "build_tool_set", "chat": "call_model"},
        )
        graph.add_edge("build_tool_set", "call_model")
        graph.add_conditional_edges(
            "call_model",
            lambda state: "tool" if state.get("tool_call") else "final",
            {"tool": "policy_check", "final": "assemble_response"},
        )
        graph.add_edge("policy_check", "execute_tools")
        graph.add_edge("execute_tools", "assemble_response")
        graph.add_edge("assemble_response", END)
        return graph.compile()

    async def run(self, message: str) -> AgentResult:
        state = await self.graph.ainvoke({"message": message})
        return AgentResult(
            text=state["final_text"],
            tool_call=state.get("tool_call"),
            artifact=state.get("artifact"),
        )

    async def _classify_request(self, state: AgentState) -> dict[str, str]:
        lower = state["message"].casefold()
        return {"route": "tool_candidate" if "alarm" in lower or "alar" in lower else "chat"}

    async def _build_tool_set(self, state: AgentState) -> dict[str, object]:
        return {}

    async def _call_model(self, state: AgentState) -> dict[str, object]:
        outcome = await self.llm.plan_tool_call(state["message"])
        return {"tool_call": outcome.tool_call, "final_text": outcome.text or ""}

    async def _policy_check(self, state: AgentState) -> dict[str, dict[str, int]]:
        tool_call = state["tool_call"]
        if tool_call is None:
            return {"tool_arguments": {}}
        args = self.policy.authorize(tool_call)
        return {"tool_arguments": args.model_dump()}

    async def _execute_tools(self, state: AgentState) -> dict[str, object]:
        args = state["tool_arguments"]
        result = await self.mcp.get_alarms(offset=args["offset"], limit=args["limit"])
        artifact = AlarmArtifact(
            rows=result.alarms,
            total=result.total,
            truncated=result.truncated,
            offset=args["offset"],
            limit=args["limit"],
        )
        return {"artifact": artifact}

    async def _assemble_response(self, state: AgentState) -> dict[str, str]:
        artifact = state.get("artifact")
        if artifact is None:
            return {"final_text": state.get("final_text") or "Bu istek için bir araç çağrılmadı."}
        if self.summary_mode == "none":
            return {"final_text": ""}
        if self.summary_mode == "deterministic":
            text = f"Toplam {artifact.total} aktif alarm bulundu."
            if artifact.truncated:
                text += f" {len(artifact.rows)} kayıt gösteriliyor."
            return {"final_text": text}
        summary = await self.llm.generate_alarm_summary(
            artifact.rows,
            offset=artifact.offset,
            limit=artifact.limit,
            total=artifact.total,
            truncated=artifact.truncated,
        )
        return {"final_text": summary.text or ""}
