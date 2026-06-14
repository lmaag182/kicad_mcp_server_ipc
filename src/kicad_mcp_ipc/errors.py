class KiCadIPCError(Exception):
    """Base error for KiCad IPC operations."""


class NotConnectedError(KiCadIPCError):
    """Raised when KiCad is not reachable via IPC."""


class NoBoardOpenError(KiCadIPCError):
    """Raised when no PCB is open in KiCad."""