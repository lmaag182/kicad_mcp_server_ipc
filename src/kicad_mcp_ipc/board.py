"""Backward-compatible board service alias."""

from kicad_mcp_ipc.services.api import KiCadAPI

BoardService = KiCadAPI

__all__ = ["BoardService"]