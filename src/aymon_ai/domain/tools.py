GET_ALARMS_TOOL_SCHEMA: dict[str, object] = {
    "type": "function",
    "function": {
        "name": "get_alarms",
        "description": "Read-only aktif alarm listesini sayfalı olarak getirir.",
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "offset": {"type": "integer", "minimum": 0},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100},
            },
        },
    },
}


def benchmark_tool_registry() -> list[dict[str, object]]:
    return [GET_ALARMS_TOOL_SCHEMA]
