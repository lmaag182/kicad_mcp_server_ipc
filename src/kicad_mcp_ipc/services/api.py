"""Unified KiCad IPC API facade."""

from __future__ import annotations

import logging
from typing import Any, Optional, Sequence

from kicad_mcp_ipc.connection import KiCadConnection
from kicad_mcp_ipc.errors import NoBoardOpenError
from kicad_mcp_ipc.layers import layer_names, resolve_layer
from kicad_mcp_ipc.serialize import (
    box2_mm,
    footprint_dict,
    item_summary,
    net_class_dict,
    pad_dict,
    track_dict,
    via_dict,
    vec2_mm,
    zone_dict,
)
from kicad_mcp_ipc.services.export import ExportService

logger = logging.getLogger(__name__)


class KiCadAPI:
    """Single entry point for all KiCad IPC operations exposed as MCP tools."""

    def __init__(self, connection: KiCadConnection) -> None:
        self._connection = connection
        self._board: Any = None
        self._export = ExportService(self._get_board, lambda: self._connection.kicad)

    def invalidate(self) -> None:
        self._board = None

    # --- Session ---

    def ping(self) -> dict[str, Any]:
        self._connection.connect()
        return self._connection.status()

    def status(self) -> dict[str, Any]:
        return self._connection.status()

    def list_open_documents(self) -> list[dict[str, Any]]:
        return self._connection.list_open_documents()

    def get_version(self) -> dict[str, Any]:
        kicad = self._connection.kicad
        ver = kicad.get_version()
        api_ver = kicad.get_api_version()
        return {
            "kicadVersion": str(ver),
            "apiVersion": str(api_ver),
            "compatible": kicad.check_version(),
        }

    def run_action(self, action: str) -> dict[str, Any]:
        response = self._connection.kicad.run_action(action)
        return {"action": action, "status": int(response.status)}

    # --- Board access ---

    def _get_board(self) -> Any:
        if self._board is None:
            try:
                self._board = self._connection.kicad.get_board()
            except Exception as exc:
                raise NoBoardOpenError(
                    "No PCB board is open in KiCad. Open a .kicad_pcb file first."
                ) from exc
        return self._board

    def _find_footprint(self, reference: str) -> Any:
        board = self._get_board()
        for fp in board.get_footprints():
            if fp.reference_field and fp.reference_field.text.value == reference:
                return fp
        raise ValueError(f"Component '{reference}' not found")

    def _find_net(self, name: str) -> Any:
        for net in self._get_board().get_nets():
            if net.name == name:
                return net
        raise ValueError(f"Net '{name}' not found")

    def _commit(self, fn, message: str) -> None:
        board = self._get_board()
        commit = board.begin_commit()
        fn(board)
        board.push_commit(commit, message)

    # --- Board info ---

    def get_info(self) -> dict[str, Any]:
        board = self._get_board()
        size = self.get_size()
        return {
            "name": board.name,
            "size": size,
            "componentCount": len(self.list_components()),
            "trackCount": len(self.list_tracks()),
            "viaCount": len(self.list_vias()),
            "padCount": len(self.list_pads()),
            "zoneCount": len(self.list_zones()),
            "netCount": len(self.list_nets()),
            "activeLayer": int(board.get_active_layer()),
            "copperLayerCount": board.get_copper_layer_count(),
            "backend": "ipc",
            "realtime": True,
        }

    def get_size(self) -> dict[str, Any]:
        from kipy.util.units import to_mm

        board = self._get_board()
        shapes = board.get_shapes()
        min_x = min_y = float("inf")
        max_x = max_y = float("-inf")

        for shape in shapes:
            bbox = board.get_item_bounding_box(shape)
            if bbox:
                min_x = min(min_x, bbox.min.x)
                min_y = min(min_y, bbox.min.y)
                max_x = max(max_x, bbox.max.x)
                max_y = max(max_y, bbox.max.y)

        if min_x == float("inf"):
            return {"width": 0, "height": 0, "unit": "mm"}

        return {
            "width": round(to_mm(max_x - min_x), 3),
            "height": round(to_mm(max_y - min_y), 3),
            "unit": "mm",
        }

    def get_board_as_string(self) -> dict[str, Any]:
        return {"contents": self._get_board().get_as_string()}

    def get_selection_as_string(self) -> dict[str, Any]:
        return {"contents": self._get_board().get_selection_as_string()}

    def save(self, path: Optional[str] = None) -> dict[str, Any]:
        board = self._get_board()
        if path:
            board.save_as(path)
        else:
            board.save()
        return {"path": path or board.name}

    def revert_board(self) -> dict[str, Any]:
        self._get_board().revert()
        self.invalidate()
        return {"reverted": True}

    # --- Layers ---

    def get_layers(self) -> list[dict[str, Any]]:
        board = self._get_board()
        layers = []
        for layer in board.get_enabled_layers():
            try:
                name = board.get_layer_name(layer)
            except Exception:
                name = str(layer)
            layers.append({"id": int(layer), "name": name})
        return layers

    def get_visible_layers(self) -> list[dict[str, Any]]:
        board = self._get_board()
        return layer_names(list(board.get_visible_layers()))

    def set_visible_layers(self, layers: list[str]) -> dict[str, Any]:
        board = self._get_board()
        resolved = [resolve_layer(layer) for layer in layers]
        board.set_visible_layers(resolved)
        return {"layers": layer_names(resolved)}

    def get_active_layer(self) -> dict[str, Any]:
        board = self._get_board()
        layer = board.get_active_layer()
        try:
            name = board.get_layer_name(layer)
        except Exception:
            name = str(layer)
        return {"id": int(layer), "name": name}

    def set_active_layer(self, layer: str) -> dict[str, Any]:
        board = self._get_board()
        resolved = resolve_layer(layer)
        board.set_active_layer(resolved)
        return {"layer": layer, "id": int(resolved)}

    def get_copper_layer_count(self) -> dict[str, Any]:
        return {"count": self._get_board().get_copper_layer_count()}

    def set_enabled_layers(
        self,
        copper_layer_count: int,
        layers: list[str],
    ) -> dict[str, Any]:
        board = self._get_board()
        resolved = [resolve_layer(layer) for layer in layers]
        updated = board.set_enabled_layers(copper_layer_count, resolved)
        return {
            "copperLayerCount": copper_layer_count,
            "layers": layer_names(list(updated)),
        }

    def get_layer_name(self, layer: str) -> dict[str, Any]:
        board = self._get_board()
        resolved = resolve_layer(layer)
        return {"id": int(resolved), "name": board.get_layer_name(resolved)}

    # --- Components ---

    def list_components(self) -> list[dict[str, Any]]:
        board = self._get_board()
        return [footprint_dict(fp) for fp in board.get_footprints()]

    def get_component(self, reference: str) -> dict[str, Any]:
        return footprint_dict(self._find_footprint(reference))

    def place_component(
        self,
        reference: str,
        footprint: str,
        x: float,
        y: float,
        rotation: float = 0,
        layer: str = "F.Cu",
        value: str = "",
    ) -> dict[str, Any]:
        from kipy.board_types import FootprintInstance
        from kipy.common_types import LibraryIdentifier
        from kipy.geometry import Angle, Vector2
        from kipy.util.units import from_mm

        if ":" in footprint:
            lib_name, fp_name = footprint.split(":", 1)
        else:
            lib_name, fp_name = "", footprint

        instance = FootprintInstance()
        if lib_name:
            lib_id = LibraryIdentifier()
            lib_id.library = lib_name
            lib_id.name = fp_name
            instance.definition.id = lib_id
        instance.position = Vector2.from_xy(from_mm(x), from_mm(y))
        instance.orientation = Angle.from_degrees(rotation)
        instance.layer = resolve_layer(layer)

        if instance.reference_field:
            instance.reference_field.text.value = reference
        if instance.value_field:
            instance.value_field.text.value = value or fp_name

        def create(board):
            board.create_items(instance)

        self._commit(create, f"Place component {reference}")
        return footprint_dict(instance) if hasattr(instance, "id") else {
            "reference": reference,
            "footprint": footprint,
            "position": {"x": x, "y": y, "unit": "mm"},
            "rotation": rotation,
            "layer": layer,
        }

    def move_component(
        self,
        reference: str,
        x: float,
        y: float,
        rotation: Optional[float] = None,
    ) -> dict[str, Any]:
        from kipy.geometry import Angle, Vector2
        from kipy.util.units import from_mm

        target = self._find_footprint(reference)
        target.position = Vector2.from_xy(from_mm(x), from_mm(y))
        if rotation is not None:
            target.orientation = Angle.from_degrees(rotation)

        def update(board):
            board.update_items([target])

        self._commit(update, f"Move component {reference}")
        return footprint_dict(target)

    def rotate_component(self, reference: str, angle: float) -> dict[str, Any]:
        comp = self.get_component(reference)
        new_rotation = (comp["rotation"] + angle) % 360
        pos = comp["position"]
        self.move_component(reference, pos["x"], pos["y"], rotation=new_rotation)
        return {"reference": reference, "newRotation": new_rotation}

    def delete_component(self, reference: str) -> dict[str, Any]:
        target = self._find_footprint(reference)

        def remove(board):
            board.remove_items([target])

        self._commit(remove, f"Delete component {reference}")
        return {"reference": reference, "deleted": True}

    # --- Routing ---

    def route_trace(
        self,
        start_x: float,
        start_y: float,
        end_x: float,
        end_y: float,
        width: float = 0.25,
        layer: str = "F.Cu",
        net: Optional[str] = None,
    ) -> dict[str, Any]:
        from kipy.board_types import Track
        from kipy.geometry import Vector2
        from kipy.util.units import from_mm

        track = Track()
        track.start = Vector2.from_xy(from_mm(start_x), from_mm(start_y))
        track.end = Vector2.from_xy(from_mm(end_x), from_mm(end_y))
        track.width = from_mm(width)
        track.layer = resolve_layer(layer)
        if net:
            track.net = self._find_net(net)

        def create(board):
            board.create_items(track)

        self._commit(create, "Add trace")
        return track_dict(track)

    def add_via(
        self,
        x: float,
        y: float,
        size: float = 0.8,
        drill: float = 0.4,
        net: Optional[str] = None,
    ) -> dict[str, Any]:
        from kipy.board_types import Via
        from kipy.geometry import Vector2
        from kipy.proto.board.board_types_pb2 import ViaType
        from kipy.util.units import from_mm

        via = Via()
        via.position = Vector2.from_xy(from_mm(x), from_mm(y))
        via.diameter = from_mm(size)
        via.drill_diameter = from_mm(drill)
        via.type = ViaType.VT_THROUGH
        if net:
            via.net = self._find_net(net)

        def create(board):
            board.create_items(via)

        self._commit(create, "Add via")
        return via_dict(via)

    def list_tracks(self) -> list[dict[str, Any]]:
        return [track_dict(t) for t in self._get_board().get_tracks()]

    def list_vias(self) -> list[dict[str, Any]]:
        return [via_dict(v) for v in self._get_board().get_vias()]

    def list_pads(self) -> list[dict[str, Any]]:
        return [pad_dict(p) for p in self._get_board().get_pads()]

    def list_nets(self, netclass: Optional[str] = None) -> list[dict[str, Any]]:
        board = self._get_board()
        filt = [netclass] if netclass else None
        return [{"name": net.name, "id": str(net.id)} for net in board.get_nets(filt)]

    def list_zones(self) -> list[dict[str, Any]]:
        return [zone_dict(z) for z in self._get_board().get_zones()]

    def list_groups(self) -> list[dict[str, Any]]:
        groups = []
        for group in self._get_board().get_groups():
            items = getattr(group, "_unwrapped_items", [])
            groups.append({
                "id": str(group.id),
                "name": group.name,
                "itemCount": len(items),
                "items": [item_summary(i) for i in items],
            })
        return groups

    def list_dimensions(self) -> list[dict[str, Any]]:
        return [item_summary(d) for d in self._get_board().get_dimensions()]

    def list_board_text(self) -> list[dict[str, Any]]:
        return [item_summary(t) for t in self._get_board().get_text()]

    def list_shapes(self) -> list[dict[str, Any]]:
        return [item_summary(s) for s in self._get_board().get_shapes()]

    def list_barcodes(self) -> list[dict[str, Any]]:
        return [item_summary(b) for b in self._get_board().get_barcodes()]

    def get_items_by_id(self, item_ids: list[str]) -> list[dict[str, Any]]:
        from kipy.common_types import KIID

        board = self._get_board()
        ids = [KIID(item_id) for item_id in item_ids]
        return [item_summary(i) for i in board.get_items_by_id(ids)]

    def get_items_by_net(
        self,
        net_name: str,
        item_types: Optional[list[str]] = None,
    ) -> list[dict[str, Any]]:
        from kipy.proto.common.types.enums_pb2 import KiCadObjectType

        type_map = {
            "track": KiCadObjectType.KOT_PCB_TRACE,
            "via": KiCadObjectType.KOT_PCB_VIA,
            "pad": KiCadObjectType.KOT_PCB_PAD,
            "footprint": KiCadObjectType.KOT_PCB_FOOTPRINT,
            "zone": KiCadObjectType.KOT_PCB_ZONE,
        }
        types = None
        if item_types:
            types = [type_map[t.lower()] for t in item_types if t.lower() in type_map]

        net = self._find_net(net_name)
        items = self._get_board().get_items_by_net(net, types)
        return [item_summary(i) for i in items]

    def get_connected_items(self, item_id: str) -> list[dict[str, Any]]:
        from kipy.common_types import KIID

        board = self._get_board()
        items = board.get_connected_items(KIID(item_id))
        return [item_summary(i) for i in items]

    def delete_items_by_id(self, item_ids: list[str]) -> dict[str, Any]:
        from kipy.common_types import KIID

        def remove(board):
            board.remove_items_by_id([KIID(i) for i in item_ids])

        self._commit(remove, f"Delete {len(item_ids)} items")
        return {"deleted": item_ids, "count": len(item_ids)}

    # --- Zones ---

    def add_copper_pour(
        self,
        points: list[dict[str, float]],
        layer: str = "F.Cu",
        net: Optional[str] = None,
        clearance: float = 0.5,
        min_width: float = 0.25,
        priority: int = 0,
    ) -> dict[str, Any]:
        from kipy.board_types import Zone, ZoneFillMode, ZoneType
        from kipy.geometry import PolyLine, PolyLineNode
        from kipy.util.units import from_mm

        if len(points) < 3:
            raise ValueError("At least 3 points are required for a copper pour")

        zone = Zone()
        zone.type = ZoneType.ZT_COPPER
        zone.layers = [resolve_layer(layer)]
        zone.fill_mode = ZoneFillMode.ZFM_SOLID
        zone.priority = priority
        zone.min_thickness = from_mm(min_width)
        zone.clearance = from_mm(clearance)
        if net:
            zone.net = self._find_net(net)

        outline = PolyLine()
        outline.closed = True
        for point in points:
            outline.append(PolyLineNode.from_xy(from_mm(point["x"]), from_mm(point["y"])))

        zone._proto.outline.polygons.add()
        zone._proto.outline.polygons[0].outline.CopyFrom(outline._proto)

        def create(board):
            board.create_items(zone)

        self._commit(create, f"Add copper pour on {layer}")
        return zone_dict(zone)

    def refill_zones(self, block: bool = True) -> dict[str, Any]:
        self._get_board().refill_zones(block=block)
        return {"refilled": True, "blocked": block}

    # --- Board graphics ---

    def add_text(
        self,
        text: str,
        x: float,
        y: float,
        layer: str = "F.SilkS",
        size: float = 1.0,
        rotation: float = 0,
    ) -> dict[str, Any]:
        from kipy.board_types import BoardText
        from kipy.geometry import Vector2
        from kipy.util.units import from_mm

        board_text = BoardText()
        board_text.value = text
        board_text.position = Vector2.from_xy(from_mm(x), from_mm(y))
        board_text.attributes.angle = rotation
        board_text.attributes.size = Vector2.from_xy(from_mm(size), from_mm(size))
        board_text.layer = resolve_layer(layer)

        def create(board):
            board.create_items(board_text)

        self._commit(create, f"Add text: {text}")
        return {
            "text": text,
            "position": {"x": x, "y": y, "unit": "mm"},
            "layer": layer,
            "size": size,
            "rotation": rotation,
        }

    def add_board_outline(
        self,
        points: list[dict[str, float]],
        width: float = 0.1,
    ) -> dict[str, Any]:
        from kipy.board_types import BoardSegment
        from kipy.geometry import Vector2
        from kipy.util.units import from_mm

        if len(points) < 2:
            raise ValueError("At least 2 points are required for a board outline")

        def create(board):
            for i in range(len(points)):
                start = points[i]
                end = points[(i + 1) % len(points)]
                segment = BoardSegment()
                segment.start = Vector2.from_xy(from_mm(start["x"]), from_mm(start["y"]))
                segment.end = Vector2.from_xy(from_mm(end["x"]), from_mm(end["y"]))
                segment.layer = resolve_layer("Edge.Cuts")
                segment.attributes.stroke.width = from_mm(width)
                board.create_items(segment)

        self._commit(create, "Add board outline")
        return {"segments": len(points), "width": width}

    def add_mounting_hole(self, x: float, y: float, diameter: float = 3.2) -> dict[str, Any]:
        from kipy.board_types import BoardCircle
        from kipy.geometry import Vector2
        from kipy.util.units import from_mm

        circle = BoardCircle()
        center = Vector2.from_xy(from_mm(x), from_mm(y))
        circle.center = center
        circle.radius_point = Vector2.from_xy(from_mm(x) + from_mm(diameter / 2), from_mm(y))
        circle.layer = resolve_layer("Edge.Cuts")
        circle.attributes.stroke.width = from_mm(0.1)

        def create(board):
            board.create_items(circle)

        self._commit(create, f"Add mounting hole at ({x}, {y})")
        return {"position": {"x": x, "y": y, "unit": "mm"}, "diameter": diameter}

    def set_board_size(self, width: float, height: float) -> dict[str, Any]:
        from kipy.board_types import BoardRectangle
        from kipy.geometry import Vector2
        from kipy.util.units import from_mm

        rect = BoardRectangle()
        rect.top_left = Vector2.from_xy(0, 0)
        rect.bottom_right = Vector2.from_xy(from_mm(width), from_mm(height))
        rect.layer = resolve_layer("Edge.Cuts")
        rect.attributes.stroke.width = from_mm(0.1)

        def create(board):
            board.create_items(rect)

        self._commit(create, f"Set board size to {width}x{height} mm")
        return {"width": width, "height": height, "unit": "mm"}

    # --- Selection ---

    def get_selection(self) -> list[dict[str, Any]]:
        return [item_summary(i) for i in self._get_board().get_selection()]

    def add_to_selection(self, item_ids: list[str]) -> list[dict[str, Any]]:
        from kipy.common_types import KIID

        board = self._get_board()
        items = board.get_items_by_id([KIID(i) for i in item_ids])
        selected = board.add_to_selection(items)
        return [item_summary(i) for i in selected]

    def remove_from_selection(self, item_ids: list[str]) -> list[dict[str, Any]]:
        from kipy.common_types import KIID

        board = self._get_board()
        items = board.get_items_by_id([KIID(i) for i in item_ids])
        selected = board.remove_from_selection(items)
        return [item_summary(i) for i in selected]

    def clear_selection(self) -> dict[str, Any]:
        self._get_board().clear_selection()
        return {"cleared": True}

    # --- Geometry ---

    def get_item_bounding_box(
        self,
        item_id: str,
        include_text: bool = False,
    ) -> dict[str, Any]:
        from kipy.common_types import KIID

        board = self._get_board()
        items = board.get_items_by_id([KIID(item_id)])
        if not items:
            raise ValueError(f"Item '{item_id}' not found")
        bbox = board.get_item_bounding_box(items[0], include_text=include_text)
        if bbox is None:
            raise ValueError(f"No bounding box for item '{item_id}'")
        return box2_mm(bbox)

    def hit_test(
        self,
        item_id: str,
        x: float,
        y: float,
        tolerance_mm: float = 0,
    ) -> dict[str, Any]:
        from kipy.common_types import KIID
        from kipy.geometry import Vector2
        from kipy.util.units import from_mm

        board = self._get_board()
        items = board.get_items_by_id([KIID(item_id)])
        if not items:
            raise ValueError(f"Item '{item_id}' not found")
        hit = board.hit_test(
            items[0],
            Vector2.from_xy(from_mm(x), from_mm(y)),
            tolerance=int(from_mm(tolerance_mm)),
        )
        return {"hit": hit, "position": {"x": x, "y": y, "unit": "mm"}}

    # --- Stackup & origins ---

    def get_stackup(self) -> dict[str, Any]:
        from kipy.util.units import to_mm

        stackup = self._get_board().get_stackup()
        layers = []
        for layer in stackup.layers:
            layers.append({
                "type": int(layer.type),
                "layer": int(layer.layer) if layer.layer else None,
                "enabled": layer.enabled,
                "thicknessMm": round(to_mm(layer.thickness), 4),
                "material": layer.material_name,
                "userName": layer.user_name,
            })
        return {"layers": layers, "count": len(layers)}

    def get_origin(self, origin_type: str = "grid") -> dict[str, Any]:
        from kipy.proto.board import board_commands_pb2

        type_map = {
            "grid": board_commands_pb2.BoardOriginType.BOT_GRID,
            "drill": board_commands_pb2.BoardOriginType.BOT_DRILL,
        }
        ot = type_map.get(origin_type.lower())
        if ot is None:
            raise ValueError("origin_type must be 'grid' or 'drill'")
        origin = self._get_board().get_origin(ot)
        return {"type": origin_type, "position": vec2_mm(origin)}

    def set_origin(self, origin_type: str, x: float, y: float) -> dict[str, Any]:
        from kipy.geometry import Vector2
        from kipy.proto.board import board_commands_pb2
        from kipy.util.units import from_mm

        type_map = {
            "grid": board_commands_pb2.BoardOriginType.BOT_GRID,
            "drill": board_commands_pb2.BoardOriginType.BOT_DRILL,
        }
        ot = type_map.get(origin_type.lower())
        if ot is None:
            raise ValueError("origin_type must be 'grid' or 'drill'")
        self._get_board().set_origin(ot, Vector2.from_xy(from_mm(x), from_mm(y)))
        return {"type": origin_type, "position": {"x": x, "y": y, "unit": "mm"}}

    # --- Title block ---

    def get_title_block(self) -> dict[str, Any]:
        tb = self._get_board().get_title_block_info()
        comments = tb.comments
        return {
            "title": tb.title,
            "date": tb.date,
            "revision": tb.revision,
            "company": tb.company,
            "comment1": comments.get(1, ""),
            "comment2": comments.get(2, ""),
            "comment3": comments.get(3, ""),
            "comment4": comments.get(4, ""),
        }

    def set_title_block(
        self,
        title: str = "",
        date: str = "",
        revision: str = "",
        company: str = "",
        comment1: str = "",
        comment2: str = "",
        comment3: str = "",
        comment4: str = "",
    ) -> dict[str, Any]:
        from kipy.common_types import TitleBlockInfo

        tb = TitleBlockInfo()
        tb.title = title
        tb.date = date
        tb.revision = revision
        tb.company = company
        tb.comments = {1: comment1, 2: comment2, 3: comment3, 4: comment4}
        self._get_board().set_title_block_info(tb)
        return self.get_title_block()

    # --- Appearance ---

    def get_editor_appearance(self) -> dict[str, Any]:
        settings = self._get_board().get_editor_appearance_settings()
        return {
            "inactiveLayerDisplay": int(settings.inactive_layer_display),
            "netColorDisplay": int(settings.net_color_display),
            "boardFlip": settings.board_flip,
            "ratsnestDisplay": int(settings.ratsnest_display),
        }

    # --- Project ---

    def _get_project(self) -> Any:
        return self._get_board().get_project()

    def get_net_classes(self) -> list[dict[str, Any]]:
        return [net_class_dict(nc) for nc in self._get_project().get_net_classes()]

    def get_text_variables(self) -> dict[str, str]:
        variables = self._get_project().get_text_variables()
        return dict(variables.variables)

    def set_text_variables(self, variables: dict[str, str]) -> dict[str, Any]:
        from kipy.project_types import TextVariables

        tv = TextVariables()
        for key, value in variables.items():
            tv.variables[key] = value
        self._get_project().set_text_variables(tv)
        return {"variables": variables}

    def expand_text_variables(self, texts: list[str]) -> dict[str, Any]:
        expanded = self._get_board().expand_text_variables(texts)
        return {"expanded": expanded}

    # --- Export (delegated) ---

    def export_gerbers(self, output_path: str, layers: Optional[list[str]] = None) -> dict[str, Any]:
        return self._export.export_gerbers(output_path, layers)

    def export_drill(self, output_path: str) -> dict[str, Any]:
        return self._export.export_drill(output_path)

    def export_pdf(self, output_path: str, layers: Optional[list[str]] = None) -> dict[str, Any]:
        return self._export.export_pdf(output_path, layers)

    def export_svg(self, output_path: str, layers: Optional[list[str]] = None) -> dict[str, Any]:
        return self._export.export_svg(output_path, layers)

    def export_dxf(self, output_path: str, layers: Optional[list[str]] = None) -> dict[str, Any]:
        return self._export.export_dxf(output_path, layers)

    def export_3d(self, output_path: str, format_name: str = "step") -> dict[str, Any]:
        return self._export.export_3d(output_path, format_name)

    def export_position(self, output_path: str, side: str = "both") -> dict[str, Any]:
        return self._export.export_position(output_path, side)

    def export_ipc2581(self, output_path: str) -> dict[str, Any]:
        return self._export.export_ipc2581(output_path)

    def export_odb(self, output_path: str) -> dict[str, Any]:
        return self._export.export_odb(output_path)

    def export_stats(self, output_path: str) -> dict[str, Any]:
        return self._export.export_stats(output_path)