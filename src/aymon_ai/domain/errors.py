class GatewayError(Exception):
    """Kullanıcıya güvenli bir hata zarfı olarak döndürülebilen temel hata."""

    code = "GATEWAY_ERROR"
    retryable = False

    def __init__(self, message: str, *, details: dict[str, object] | None = None) -> None:
        super().__init__(message)
        self.details = details or {}


class ToolDeniedError(GatewayError):
    code = "TOOL_DENIED"


class McpToolError(GatewayError):
    code = "MCP_TOOL_ERROR"
    retryable = True


class RunNotFoundError(GatewayError):
    code = "RUN_NOT_FOUND"
