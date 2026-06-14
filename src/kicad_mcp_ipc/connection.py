"""KiCad IPC connection management."""

from __future__ import annotations

import logging
import os
import platform
from typing import Any, Optional

from kicad_mcp_ipc.errors import NotConnectedError

logger = logging.getLogger(__name__)


class KiCadConnection:
    """Lazy singleton connection to a running KiCad instance."""

    def __init__(self) -> None:
        self._kicad: Any = None
        self._connected = False
        self._version: Optional[str] = None

    @property
    def kicad(self) -> Any:
        if not self.is_connected():
            self.connect()
        return self._kicad

    def connect(self, socket_path: Optional[str] = None) -> bool:
        from kipy import KiCad

        timeout_ms = int(os.environ.get("KICAD_IPC_TIMEOUT_MS", "5000"))
        token = os.environ.get("KICAD_API_TOKEN")

        candidates: list[Optional[str]] = []
        if socket_path:
            candidates.append(socket_path)
        elif os.environ.get("KICAD_API_SOCKET"):
            candidates.append(os.environ["KICAD_API_SOCKET"])
        elif platform.system() != "Windows":
            candidates.extend(
                [
                    "ipc:///tmp/kicad/api.sock",
                    f"ipc:///run/user/{os.getuid()}/kicad/api.sock",
                ]
            )
        candidates.append(None)

        last_error: Optional[Exception] = None
        for path in candidates:
            try:
                kwargs: dict[str, Any] = {"timeout_ms": timeout_ms}
                if token:
                    kwargs["kicad_token"] = token
                if path:
                    kwargs["socket_path"] = path
                    logger.debug("Connecting to KiCad IPC socket: %s", path)
                else:
                    logger.debug("Connecting to KiCad IPC (auto-detect)")

                self._kicad = KiCad(**kwargs)
                self._kicad.ping()
                self._connected = True
                self._version = self._read_version()
                logger.info("Connected to KiCad %s", self._version)
                return True
            except Exception as exc:
                last_error = exc
                self._kicad = None
                self._connected = False
                logger.debug("IPC connect attempt failed: %s", exc)

        raise NotConnectedError(
            "Could not connect to KiCad IPC. Ensure KiCad 9+ is running, "
            "a PCB is open, and IPC is enabled "
            "(Preferences → Plugins → Enable IPC API Server). "
            f"Last error: {last_error}"
        )

    def _read_version(self) -> str:
        try:
            if self._kicad.check_version():
                return str(self._kicad.get_version())
            return str(self._kicad.get_api_version())
        except Exception:
            return "unknown"

    def is_connected(self) -> bool:
        if not self._connected or self._kicad is None:
            return False
        try:
            self._kicad.ping()
            return True
        except Exception:
            self._connected = False
            return False

    def disconnect(self) -> None:
        if self._kicad is not None:
            try:
                self._kicad.close()
            except Exception:
                pass
        self._kicad = None
        self._connected = False

    def status(self) -> dict[str, Any]:
        connected = self.is_connected()
        return {
            "connected": connected,
            "version": self._version if connected else None,
            "socket": os.environ.get("KICAD_API_SOCKET"),
            "backend": "ipc",
        }

    def list_open_documents(self) -> list[dict[str, Any]]:
        from kipy.proto.common.types.enums_pb2 import DocumentType

        kicad = self.kicad
        docs: list[dict[str, Any]] = []

        for doc_type, label in (
            (DocumentType.DOCTYPE_PCB, "pcb"),
            (DocumentType.DOCTYPE_SCHEMATIC, "schematic"),
            (DocumentType.DOCTYPE_PROJECT, "project"),
        ):
            try:
                for doc in kicad.get_open_documents(doc_type):
                    docs.append(
                        {
                            "type": label,
                            "name": getattr(doc, "name", "") or "",
                            "path": getattr(doc, "path", "") or "",
                        }
                    )
            except Exception as exc:
                logger.debug("Could not list %s documents: %s", label, exc)

        return docs


_connection = KiCadConnection()


def get_connection() -> KiCadConnection:
    return _connection