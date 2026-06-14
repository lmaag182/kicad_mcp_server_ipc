"""Tool definition registry for KiCad IPC MCP server."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Optional


@dataclass(frozen=True)
class ParamDef:
    name: str
    type: str  # str, float, int, bool, list, dict, optional_str
    description: str
    default: Any = None
    required: bool = True


@dataclass
class ToolDef:
    name: str
    description: str
    category: str
    handler: Callable[..., Any]
    params: list[ParamDef] = field(default_factory=list)
    returns: str = "JSON result with success flag"


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolDef] = {}
        self._categories: dict[str, str] = {}

    def register(self, tool: ToolDef) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Duplicate tool name: {tool.name}")
        self._tools[tool.name] = tool
        if tool.category not in self._categories:
            self._categories[tool.category] = _CATEGORY_DESCRIPTIONS.get(
                tool.category, tool.category
            )

    def get(self, name: str) -> Optional[ToolDef]:
        return self._tools.get(name)

    def list_tools(self) -> list[ToolDef]:
        return list(self._tools.values())

    def list_categories(self) -> list[dict[str, Any]]:
        cats: dict[str, list[str]] = {}
        for tool in self._tools.values():
            cats.setdefault(tool.category, []).append(tool.name)
        return [
            {
                "category": cat,
                "description": self._categories.get(cat, cat),
                "toolCount": len(names),
                "tools": sorted(names),
            }
            for cat, names in sorted(cats.items())
        ]

    def search(self, query: str) -> list[dict[str, Any]]:
        q = query.lower()
        results = []
        for tool in self._tools.values():
            haystack = f"{tool.name} {tool.description} {tool.category}".lower()
            if q in haystack:
                results.append({
                    "name": tool.name,
                    "category": tool.category,
                    "description": tool.description,
                })
        return results

    def schema(self, name: str) -> dict[str, Any]:
        tool = self._tools.get(name)
        if not tool:
            raise KeyError(f"Unknown tool: {name}")
        properties: dict[str, Any] = {}
        required: list[str] = []
        for p in tool.params:
            prop: dict[str, Any] = {"description": p.description}
            if p.type == "str":
                prop["type"] = "string"
            elif p.type == "optional_str":
                prop["type"] = "string"
            elif p.type == "float":
                prop["type"] = "number"
            elif p.type == "int":
                prop["type"] = "integer"
            elif p.type == "bool":
                prop["type"] = "boolean"
            elif p.type == "list":
                prop["type"] = "array"
            elif p.type == "dict":
                prop["type"] = "object"
            else:
                prop["type"] = "string"
            if p.default is not None:
                prop["default"] = p.default
            properties[p.name] = prop
            if p.required:
                required.append(p.name)
        return {
            "name": tool.name,
            "description": tool.description,
            "category": tool.category,
            "parameters": {"type": "object", "properties": properties, "required": required},
            "returns": tool.returns,
        }


_REGISTRY = ToolRegistry()


def get_registry() -> ToolRegistry:
    return _REGISTRY


_CATEGORY_DESCRIPTIONS = {
    "session": "Connection, version, and document management",
    "board_query": "Read-only board inspection and listing",
    "board_edit": "Create, modify, and delete board items",
    "layers": "Layer visibility, activation, and stackup configuration",
    "selection": "Editor selection control",
    "geometry": "Bounding boxes, hit testing, and spatial queries",
    "project": "Project-level settings, net classes, and text variables",
    "origins": "Grid and drill/place file origins",
    "appearance": "PCB editor appearance settings",
    "export": "Manufacturing and documentation export jobs",
}