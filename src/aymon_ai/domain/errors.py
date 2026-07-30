class GatewayError(Exception):
    """Kullanıcıya güvenli bir hata zarfı olarak döndürülebilen temel hata."""

    code = "GATEWAY_ERROR"
    retryable = False

    def __init__(self, message: str, *, details: dict[str, object] | None = None) -> None:
        super().__init__(message)
        self.details = details or {}


class ToolDeniedError(GatewayError):
    code = "TOOL_DENIED"


class InvalidToolArgumentsError(GatewayError):
    code = "INVALID_TOOL_ARGUMENTS"


class McpToolError(GatewayError):
    code = "MCP_TOOL_ERROR"
    retryable = True


class McpConnectionError(McpToolError):
    code = "MCP_CONNECTION_ERROR"


class McpTimeoutError(McpToolError):
    code = "MCP_TIMEOUT"


class McpProtocolError(McpToolError):
    code = "MCP_PROTOCOL_ERROR"


class McpToolNotFoundError(McpToolError):
    code = "MCP_TOOL_NOT_FOUND"
    retryable = False


class McpInputInvalidError(McpToolError):
    code = "MCP_INPUT_INVALID"
    retryable = False


class McpResultInvalidError(McpToolError):
    code = "MCP_RESULT_INVALID"
    retryable = False


class McpTransportError(McpToolError):
    code = "MCP_TRANSPORT_ERROR"


class McpUnknownError(McpToolError):
    code = "MCP_UNKNOWN_ERROR"


class RunNotFoundError(GatewayError):
    code = "RUN_NOT_FOUND"
