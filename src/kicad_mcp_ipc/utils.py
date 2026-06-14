import json
from typing import Any


def to_json(data: Any) -> str:
    return json.dumps(data, indent=2, default=str)


def success(**kwargs: Any) -> str:
    return to_json({"success": True, **kwargs})


def failure(message: str, **kwargs: Any) -> str:
    return to_json({"success": False, "message": message, **kwargs})