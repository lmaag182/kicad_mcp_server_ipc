"""Board export via IPC jobs with kicad-cli fallback."""

from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path
from typing import Any, Callable, Optional, Sequence

from google.protobuf.message import Message

from kicad_mcp_ipc.errors import KiCadIPCError
from kicad_mcp_ipc.layers import resolve_layer

logger = logging.getLogger(__name__)


class ExportService:
    def __init__(self, get_board: Callable[[], Any], get_kicad: Callable[[], Any]) -> None:
        self._get_board = get_board
        self._get_kicad = get_kicad

    def _run_ipc_job(self, job: Message) -> dict[str, Any]:
        from kipy.board_jobs import JobResult
        from kipy.proto.common.types.jobs_pb2 import RunJobResponse

        board = self._get_board()
        response = board.client.send(job, RunJobResponse)
        result = JobResult(response)
        return {
            "succeeded": result.succeeded,
            "status": int(result.status),
            "message": result.message,
            "outputPaths": result.output_paths,
            "method": "ipc",
        }

    def _job_settings(self, job: Message, output_path: str) -> None:
        board = self._get_board()
        job.job_settings.document.CopyFrom(board.document)
        job.job_settings.output_path = output_path

    def _resolve_board_path(self) -> str:
        board = self._get_board()
        doc = board.document
        if hasattr(doc, "board_filename") and doc.board_filename:
            return doc.board_filename
        raise KiCadIPCError("Board file path is unavailable; save the board first.")

    def _run_cli(self, args: list[str], output_path: str) -> dict[str, Any]:
        kicad = self._get_kicad()
        cli = kicad.get_kicad_binary_path("kicad-cli")
        board_path = self._resolve_board_path()
        os.makedirs(output_path, exist_ok=True)
        cmd = [cli, "pcb", *args, "--output", output_path, board_path]
        logger.info("Running kicad-cli: %s", " ".join(cmd))
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if proc.returncode != 0:
            raise KiCadIPCError(
                f"kicad-cli failed (exit {proc.returncode}): {proc.stderr or proc.stdout}"
            )
        outputs = []
        out = Path(output_path)
        if out.is_file():
            outputs = [str(out)]
        elif out.is_dir():
            outputs = [str(p) for p in sorted(out.rglob("*")) if p.is_file()]
        return {
            "succeeded": True,
            "status": 1,
            "message": proc.stdout.strip(),
            "outputPaths": outputs,
            "method": "kicad-cli",
        }

    def _try_ipc_then_cli(
        self,
        build_job: Callable[[], Message],
        cli_args: list[str],
        output_path: str,
    ) -> dict[str, Any]:
        try:
            job = build_job()
            self._job_settings(job, output_path)
            result = self._run_ipc_job(job)
            if result["succeeded"]:
                return result
            logger.warning("IPC export failed: %s; trying kicad-cli", result.get("message"))
        except Exception as exc:
            logger.warning("IPC export error: %s; trying kicad-cli", exc)
        return self._run_cli(cli_args, output_path)

    def export_gerbers(
        self,
        output_path: str,
        layers: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        from kipy.proto.board import board_jobs_pb2

        def build() -> Message:
            job = board_jobs_pb2.RunBoardJobExportGerbers()
            if layers:
                job.layers.extend(resolve_layer(layer) for layer in layers)
            return job

        return self._try_ipc_then_cli(build, ["export", "gerbers"], output_path)

    def export_drill(self, output_path: str) -> dict[str, Any]:
        from kipy.proto.board import board_jobs_pb2

        def build() -> Message:
            return board_jobs_pb2.RunBoardJobExportDrill()

        return self._try_ipc_then_cli(build, ["export", "drill"], output_path)

    def export_pdf(self, output_path: str, layers: Optional[list[str]] = None) -> dict[str, Any]:
        from kipy.proto.board import board_jobs_pb2

        def build() -> Message:
            job = board_jobs_pb2.RunBoardJobExportPdf()
            if layers:
                job.plot_settings.layers.extend(resolve_layer(layer) for layer in layers)
            return job

        return self._try_ipc_then_cli(build, ["export", "pdf"], output_path)

    def export_svg(self, output_path: str, layers: Optional[list[str]] = None) -> dict[str, Any]:
        from kipy.proto.board import board_jobs_pb2

        def build() -> Message:
            job = board_jobs_pb2.RunBoardJobExportSvg()
            if layers:
                job.plot_settings.layers.extend(resolve_layer(layer) for layer in layers)
            return job

        return self._try_ipc_then_cli(build, ["export", "svg"], output_path)

    def export_dxf(self, output_path: str, layers: Optional[list[str]] = None) -> dict[str, Any]:
        from kipy.proto.board import board_jobs_pb2

        def build() -> Message:
            job = board_jobs_pb2.RunBoardJobExportDxf()
            if layers:
                job.plot_settings.layers.extend(resolve_layer(layer) for layer in layers)
            return job

        return self._try_ipc_then_cli(build, ["export", "dxf"], output_path)

    def export_3d(
        self,
        output_path: str,
        format_name: str = "step",
    ) -> dict[str, Any]:
        from kipy.proto.board import board_jobs_pb2

        fmt_map = {
            "step": board_jobs_pb2.Board3DFormat.B3D_STEP,
            "stp": board_jobs_pb2.Board3DFormat.B3D_STEP,
            "stepz": board_jobs_pb2.Board3DFormat.B3D_STEPZ,
            "glb": board_jobs_pb2.Board3DFormat.B3D_GLB,
            "xao": board_jobs_pb2.Board3DFormat.B3D_XAO,
            "brep": board_jobs_pb2.Board3DFormat.B3D_BREP,
            "ply": board_jobs_pb2.Board3DFormat.B3D_PLY,
            "stl": board_jobs_pb2.Board3DFormat.B3D_STL,
            "vrml": board_jobs_pb2.Board3DFormat.B3D_VRML,
            "u3d": board_jobs_pb2.Board3DFormat.B3D_U3D,
            "pdf": board_jobs_pb2.Board3DFormat.B3D_PDF,
        }
        fmt = fmt_map.get(format_name.lower())
        if fmt is None:
            raise ValueError(f"Unsupported 3D format '{format_name}'")

        def build() -> Message:
            job = board_jobs_pb2.RunBoardJobExport3D()
            job.format = fmt
            return job

        cli_fmt = format_name.lower()
        if cli_fmt == "stp":
            cli_fmt = "step"
        return self._try_ipc_then_cli(
            build,
            ["export", "3d", "--format", cli_fmt],
            output_path,
        )

    def export_position(self, output_path: str, side: str = "both") -> dict[str, Any]:
        from kipy.proto.board import board_jobs_pb2

        side_map = {
            "front": board_jobs_pb2.PositionSide.PS_FRONT,
            "back": board_jobs_pb2.PositionSide.PS_BACK,
            "both": board_jobs_pb2.PositionSide.PS_BOTH,
        }
        pos_side = side_map.get(side.lower(), board_jobs_pb2.PositionSide.PS_BOTH)

        def build() -> Message:
            job = board_jobs_pb2.RunBoardJobExportPosition()
            job.side = pos_side
            return job

        cli_side = side.lower()
        return self._try_ipc_then_cli(
            build,
            ["export", "pos", "--side", cli_side],
            output_path,
        )

    def export_ipc2581(self, output_path: str) -> dict[str, Any]:
        from kipy.proto.board import board_jobs_pb2

        def build() -> Message:
            return board_jobs_pb2.RunBoardJobExportIpc2581()

        return self._try_ipc_then_cli(build, ["export", "ipc2581"], output_path)

    def export_odb(self, output_path: str) -> dict[str, Any]:
        from kipy.proto.board import board_jobs_pb2

        def build() -> Message:
            return board_jobs_pb2.RunBoardJobExportODB()

        return self._try_ipc_then_cli(build, ["export", "odb"], output_path)

    def export_stats(self, output_path: str) -> dict[str, Any]:
        from kipy.proto.board import board_jobs_pb2

        def build() -> Message:
            return board_jobs_pb2.RunBoardJobExportStats()

        return self._try_ipc_then_cli(build, ["export", "stats"], output_path)