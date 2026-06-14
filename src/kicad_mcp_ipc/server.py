"""MCP server exposing KiCad IPC API tools."""

from __future__ import annotations

import logging

from mcp.server.fastmcp import FastMCP

from kicad_mcp_ipc.connection import get_connection
from kicad_mcp_ipc.services.api import KiCadAPI
from kicad_mcp_ipc.tools.register import register_mcp_tools

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

mcp = FastMCP(
    "kicad-ipc",
    instructions=(
        "KiCad PCB editor control via the official IPC API (kipy). "
        "Requires KiCad 9+ running with IPC enabled and a PCB open. "
        "All edits appear immediately in the KiCad UI. "
        "Use list_tool_categories or search_tools to discover available operations."
    ),
)

_connection = get_connection()
_api = KiCadAPI(_connection)
_tool_count = register_mcp_tools(mcp, _api)

logger.info("Registered %d KiCad IPC MCP tools", _tool_count)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()