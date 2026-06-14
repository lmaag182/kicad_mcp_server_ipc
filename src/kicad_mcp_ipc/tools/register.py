"""Register KiCad IPC tools with FastMCP."""

from __future__ import annotations

import inspect
import json
import logging
from typing import Any, Callable, Optional

from mcp.server.fastmcp import FastMCP

from kicad_mcp_ipc.errors import KiCadIPCError
from kicad_mcp_ipc.services.api import KiCadAPI
from kicad_mcp_ipc.tools.definitions import register_all_tools
from kicad_mcp_ipc.tools.registry import ParamDef, ToolDef, get_registry
from kicad_mcp_ipc.utils import failure, success

logger = logging.getLogger(__name__)

_TYPE_MAP = {
    "str": str,
    "optional_str": Optional[str],
    "float": float,
    "int": int,
    "bool": bool,
    "list": list,
    "dict": dict,
}


def _handle(operation: str, fn: Callable[[], Any]) -> str:
    try:
        result = fn()
        if result is None:
            return success(message=f"{operation} completed")
        if isinstance(result, str):
            return result
        if isinstance(result, dict):
            return success(**result)
        if isinstance(result, list):
            key = _result_key(operation)
            return success(**{key: result, "count": len(result)})
        return success(result=result)
    except KiCadIPCError as exc:
        return failure(str(exc), operation=operation)
    except ValueError as exc:
        return failure(str(exc), operation=operation)
    except KeyError as exc:
        return failure(str(exc), operation=operation)
    except Exception as exc:
        logger.exception("%s failed", operation)
        return failure(f"{operation} failed: {exc}", operation=operation)


def _result_key(operation: str) -> str:
    mapping = {
        "list_open_documents": "documents",
        "list_components": "components",
        "list_tracks": "tracks",
        "list_vias": "vias",
        "list_pads": "pads",
        "list_nets": "nets",
        "list_zones": "zones",
        "list_groups": "groups",
        "list_dimensions": "dimensions",
        "list_board_text": "text",
        "list_board_shapes": "shapes",
        "list_barcodes": "barcodes",
        "get_layer_list": "layers",
        "get_visible_layers": "layers",
        "get_selection": "selection",
        "get_net_classes": "netClasses",
        "expand_text_variables": "expanded",
        "get_items_by_id": "items",
        "get_items_by_net": "items",
        "get_connected_items": "items",
        "add_to_selection": "selection",
        "remove_from_selection": "selection",
    }
    return mapping.get(operation, "items")


def _build_signature(tool: ToolDef) -> inspect.Signature:
    params = []
    for p in tool.params:
        annotation = _TYPE_MAP.get(p.type, str)
        if p.required:
            params.append(
                inspect.Parameter(
                    p.name,
                    inspect.Parameter.KEYWORD_ONLY,
                    annotation=annotation,
                )
            )
        else:
            default = p.default
            params.append(
                inspect.Parameter(
                    p.name,
                    inspect.Parameter.KEYWORD_ONLY,
                    default=default,
                    annotation=annotation,
                )
            )
    return inspect.Signature(params, return_annotation=str)


def _make_tool_function(tool: ToolDef) -> Callable[..., str]:
    def tool_impl(**kwargs: Any) -> str:
        return _handle(tool.name, lambda: tool.handler(**kwargs))

    tool_impl.__name__ = tool.name
    tool_impl.__doc__ = tool.description
    annotations = {p.name: _TYPE_MAP.get(p.type, str) for p in tool.params}
    annotations["return"] = str
    tool_impl.__annotations__ = annotations
    tool_impl.__signature__ = _build_signature(tool)  # type: ignore[attr-defined]
    return tool_impl


def register_mcp_tools(mcp: FastMCP, api: KiCadAPI) -> int:
    """Register all IPC tools and meta discovery tools. Returns tool count."""
    register_all_tools(api)
    registry = get_registry()

    for tool in registry.list_tools():
        fn = _make_tool_function(tool)
        mcp.add_tool(fn, name=tool.name, description=tool.description)

    @mcp.tool()
    def list_tool_categories() -> str:
        """Browse all KiCad IPC tool categories and their tools."""
        return success(categories=registry.list_categories())

    @mcp.tool()
    def search_tools(query: str) -> str:
        """Search KiCad IPC tools by name, description, or category."""
        results = registry.search(query)
        return success(query=query, tools=results, count=len(results))

    @mcp.tool()
    def get_tool_schema(tool_name: str) -> str:
        """Get the parameter schema for a KiCad IPC tool."""
        try:
            schema = registry.schema(tool_name)
            return success(schema=schema)
        except KeyError as exc:
            return failure(str(exc), operation="get_tool_schema")

    @mcp.tool()
    def execute_kicad_tool(tool_name: str, arguments: Optional[dict] = None) -> str:
        """Execute any KiCad IPC tool by name with a JSON arguments object."""
        tool = registry.get(tool_name)
        if not tool:
            return failure(f"Unknown tool: {tool_name}", operation="execute_kicad_tool")
        args = arguments or {}
        return _handle(tool_name, lambda: tool.handler(**args))

    return len(registry.list_tools()) + 4


def list_registered_tool_names() -> list[str]:
    registry = get_registry()
    names = [t.name for t in registry.list_tools()]
    names.extend(["list_tool_categories", "search_tools", "get_tool_schema", "execute_kicad_tool"])
    return sorted(names)