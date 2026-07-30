import re
from typing import Any

SECRET_KEYS = {
    "authorization",
    "bearer_token",
    "token",
    "password",
    "connection_string",
    "api_key",
}
FORMULA_PREFIXES = ("=", "+", "-", "@")


def redact(value: Any, *, live: bool = False) -> Any:
    if isinstance(value, dict):
        output: dict[str, Any] = {}
        for key, item in value.items():
            if key.casefold() in SECRET_KEYS:
                output[key] = "[REDACTED]"
            elif live and key.casefold() in {"rid", "doc"}:
                output[key] = _tokenize(str(item))
            else:
                output[key] = redact(item, live=live)
        return output
    if isinstance(value, list):
        return [redact(item, live=live) for item in value]
    return value


def spreadsheet_safe(value: object) -> object:
    if isinstance(value, str) and value.startswith(FORMULA_PREFIXES):
        return "'" + value
    return value


def _tokenize(value: str) -> str:
    import hashlib

    return "token_" + hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]


def redact_error_message(message: str) -> str:
    return re.sub(r"(?i)(bearer|token|password)\s+\S+", r"\1 [REDACTED]", message)
