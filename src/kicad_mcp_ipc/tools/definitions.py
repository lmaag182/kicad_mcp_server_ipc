"""All KiCad IPC MCP tool definitions."""

from __future__ import annotations

from typing import TYPE_CHECKING

from kicad_mcp_ipc.tools.registry import ParamDef, ToolDef, get_registry

if TYPE_CHECKING:
    from kicad_mcp_ipc.services.api import KiCadAPI


def _p(name: str, type_: str, desc: str, default=None, required: bool = True) -> ParamDef:
    return ParamDef(name, type_, desc, default, required)


def register_all_tools(api: KiCadAPI) -> None:
    """Register every IPC-backed tool in the global registry."""
    registry = get_registry()
    tools = _build_tools(api)
    for tool in tools:
        registry.register(tool)


def _build_tools(api: KiCadAPI) -> list[ToolDef]:
    return [
        # --- Session ---
        ToolDef("ping_kicad", "Check connectivity to the running KiCad IPC server.", "session", api.ping),
        ToolDef("get_kicad_status", "Get KiCad connection status and version information.", "session", api.status),
        ToolDef("list_open_documents", "List documents currently open in KiCad.", "session", api.list_open_documents),
        ToolDef("get_kicad_version", "Get KiCad and API version details.", "session", api.get_version),
        ToolDef(
            "run_kicad_action",
            "Run a KiCad editor action by name (unstable API).",
            "session",
            api.run_action,
            [_p("action", "str", "KiCad TOOL_ACTION name")],
        ),

        # --- Board query ---
        ToolDef("get_board_info", "Get summary information about the open PCB.", "board_query", api.get_info),
        ToolDef("get_board_size", "Get bounding box size of the board outline in mm.", "board_query", api.get_size),
        ToolDef("get_board_as_string", "Get the board file contents as a KiCad S-expression string.", "board_query", api.get_board_as_string),
        ToolDef("get_selection_as_string", "Get current selection as KiCad S-expression string.", "board_query", api.get_selection_as_string),
        ToolDef("list_components", "List all footprint instances on the board.", "board_query", api.list_components),
        ToolDef("get_component", "Get a component by reference designator.", "board_query", api.get_component, [_p("reference", "str", "Reference designator e.g. R1")]),
        ToolDef("list_tracks", "List all tracks and arc tracks.", "board_query", api.list_tracks),
        ToolDef("list_vias", "List all vias.", "board_query", api.list_vias),
        ToolDef("list_pads", "List all pads on the board.", "board_query", api.list_pads),
        ToolDef("list_nets", "List all nets, optionally filtered by net class.", "board_query", api.list_nets, [_p("netclass", "optional_str", "Net class name filter", None, False)]),
        ToolDef("list_zones", "List all copper and rule zones.", "board_query", api.list_zones),
        ToolDef("list_groups", "List all item groups on the board.", "board_query", api.list_groups),
        ToolDef("list_dimensions", "List all dimension objects.", "board_query", api.list_dimensions),
        ToolDef("list_board_text", "List all board text and text boxes.", "board_query", api.list_board_text),
        ToolDef("list_board_shapes", "List graphic shapes (segments, arcs, rects, etc.).", "board_query", api.list_shapes),
        ToolDef("list_barcodes", "List barcode objects on the board.", "board_query", api.list_barcodes),
        ToolDef(
            "get_items_by_id",
            "Retrieve board items by their KiCad UUID.",
            "board_query",
            api.get_items_by_id,
            [_p("item_ids", "list", "List of item UUID strings")],
        ),
        ToolDef(
            "get_items_by_net",
            "Retrieve items belonging to a net.",
            "board_query",
            api.get_items_by_net,
            [
                _p("net_name", "str", "Net name"),
                _p("item_types", "list", "Optional filter: track, via, pad, footprint, zone", None, False),
            ],
        ),
        ToolDef(
            "get_connected_items",
            "Get all copper-connected items from a starting item.",
            "board_query",
            api.get_connected_items,
            [_p("item_id", "str", "Starting item UUID")],
        ),
        ToolDef("get_stackup", "Get the board layer stackup.", "board_query", api.get_stackup),
        ToolDef("get_title_block", "Get board title block fields.", "board_query", api.get_title_block),

        # --- Board edit ---
        ToolDef(
            "save_board",
            "Save the current board, optionally to a new path.",
            "board_edit",
            api.save,
            [_p("path", "optional_str", "Optional save path", None, False)],
        ),
        ToolDef("revert_board", "Revert board to last saved state.", "board_edit", api.revert_board),
        ToolDef(
            "place_component",
            "Place a footprint on the board.",
            "board_edit",
            api.place_component,
            [
                _p("reference", "str", "Reference designator"),
                _p("footprint", "str", "Library:FootprintName"),
                _p("x", "float", "X position in mm"),
                _p("y", "float", "Y position in mm"),
                _p("rotation", "float", "Rotation in degrees", 0, False),
                _p("layer", "str", "Board layer e.g. F.Cu", "F.Cu", False),
                _p("value", "str", "Component value", "", False),
            ],
        ),
        ToolDef(
            "move_component",
            "Move a component to a new position.",
            "board_edit",
            api.move_component,
            [
                _p("reference", "str", "Reference designator"),
                _p("x", "float", "X in mm"),
                _p("y", "float", "Y in mm"),
                _p("rotation", "float", "Absolute rotation degrees", None, False),
            ],
        ),
        ToolDef(
            "rotate_component",
            "Rotate a component by a relative angle.",
            "board_edit",
            api.rotate_component,
            [_p("reference", "str", "Reference"), _p("angle", "float", "Degrees to rotate")],
        ),
        ToolDef("delete_component", "Delete a component by reference.", "board_edit", api.delete_component, [_p("reference", "str", "Reference designator")]),
        ToolDef(
            "route_trace",
            "Add a copper trace between two points.",
            "board_edit",
            api.route_trace,
            [
                _p("start_x", "float", "Start X mm"),
                _p("start_y", "float", "Start Y mm"),
                _p("end_x", "float", "End X mm"),
                _p("end_y", "float", "End Y mm"),
                _p("width", "float", "Track width mm", 0.25, False),
                _p("layer", "str", "Layer name", "F.Cu", False),
                _p("net", "optional_str", "Net name", None, False),
            ],
        ),
        ToolDef(
            "add_via",
            "Add a through-hole via.",
            "board_edit",
            api.add_via,
            [
                _p("x", "float", "X mm"),
                _p("y", "float", "Y mm"),
                _p("size", "float", "Outer diameter mm", 0.8, False),
                _p("drill", "float", "Drill diameter mm", 0.4, False),
                _p("net", "optional_str", "Net name", None, False),
            ],
        ),
        ToolDef(
            "add_copper_pour",
            "Add a copper pour zone from polygon points.",
            "board_edit",
            api.add_copper_pour,
            [
                _p("points", "list", "List of {x, y} coordinates in mm"),
                _p("layer", "str", "Layer", "F.Cu", False),
                _p("net", "optional_str", "Net name", None, False),
                _p("clearance", "float", "Clearance mm", 0.5, False),
                _p("min_width", "float", "Minimum width mm", 0.25, False),
                _p("priority", "int", "Zone priority", 0, False),
            ],
        ),
        ToolDef("refill_zones", "Refill all copper zones.", "board_edit", api.refill_zones, [_p("block", "bool", "Wait for completion", True, False)]),
        ToolDef(
            "add_board_text",
            "Add silkscreen or copper text.",
            "board_edit",
            api.add_text,
            [
                _p("text", "str", "Text content"),
                _p("x", "float", "X mm"),
                _p("y", "float", "Y mm"),
                _p("layer", "str", "Layer", "F.SilkS", False),
                _p("size", "float", "Text size mm", 1.0, False),
                _p("rotation", "float", "Rotation degrees", 0, False),
            ],
        ),
        ToolDef(
            "add_board_outline",
            "Add board outline segments on Edge.Cuts.",
            "board_edit",
            api.add_board_outline,
            [_p("points", "list", "List of {x,y} mm; auto-closes"), _p("width", "float", "Line width mm", 0.1, False)],
        ),
        ToolDef(
            "add_mounting_hole",
            "Add circular mounting hole on Edge.Cuts.",
            "board_edit",
            api.add_mounting_hole,
            [_p("x", "float", "X mm"), _p("y", "float", "Y mm"), _p("diameter", "float", "Diameter mm", 3.2, False)],
        ),
        ToolDef(
            "set_board_size",
            "Create rectangular board outline.",
            "board_edit",
            api.set_board_size,
            [_p("width", "float", "Width mm"), _p("height", "float", "Height mm")],
        ),
        ToolDef(
            "delete_items_by_id",
            "Delete board items by UUID.",
            "board_edit",
            api.delete_items_by_id,
            [_p("item_ids", "list", "Item UUIDs to delete")],
        ),
        ToolDef(
            "set_title_block",
            "Update board title block fields.",
            "board_edit",
            api.set_title_block,
            [
                _p("title", "str", "Title", "", False),
                _p("date", "str", "Date", "", False),
                _p("revision", "str", "Revision", "", False),
                _p("company", "str", "Company", "", False),
                _p("comment1", "str", "Comment 1", "", False),
                _p("comment2", "str", "Comment 2", "", False),
                _p("comment3", "str", "Comment 3", "", False),
                _p("comment4", "str", "Comment 4", "", False),
            ],
        ),

        # --- Layers ---
        ToolDef("get_layer_list", "List all enabled board layers.", "layers", api.get_layers),
        ToolDef("get_visible_layers", "List layers visible in the editor.", "layers", api.get_visible_layers),
        ToolDef("get_active_layer", "Get the active drawing layer.", "layers", api.get_active_layer),
        ToolDef("set_active_layer", "Set the active drawing layer.", "layers", api.set_active_layer, [_p("layer", "str", "Layer name e.g. F.Cu")]),
        ToolDef(
            "set_visible_layers",
            "Set which layers are visible in the editor.",
            "layers",
            api.set_visible_layers,
            [_p("layers", "list", "Layer names to show")],
        ),
        ToolDef("get_copper_layer_count", "Get number of copper layers.", "layers", api.get_copper_layer_count),
        ToolDef(
            "set_enabled_layers",
            "Set copper layer count and enabled non-copper layers (destructive).",
            "layers",
            api.set_enabled_layers,
            [_p("copper_layer_count", "int", "Even count >= 2"), _p("layers", "list", "Non-copper layers to enable")],
        ),
        ToolDef("get_layer_name", "Get display name for a layer.", "layers", api.get_layer_name, [_p("layer", "str", "Layer name or id")]),

        # --- Selection ---
        ToolDef("get_selection", "Get currently selected board items.", "selection", api.get_selection),
        ToolDef("add_to_selection", "Add items to selection by UUID.", "selection", api.add_to_selection, [_p("item_ids", "list", "Item UUIDs")]),
        ToolDef("remove_from_selection", "Remove items from selection.", "selection", api.remove_from_selection, [_p("item_ids", "list", "Item UUIDs")]),
        ToolDef("clear_selection", "Clear the editor selection.", "selection", api.clear_selection),

        # --- Geometry ---
        ToolDef(
            "get_item_bounding_box",
            "Get bounding box for a board item.",
            "geometry",
            api.get_item_bounding_box,
            [_p("item_id", "str", "Item UUID"), _p("include_text", "bool", "Include child text", False, False)],
        ),
        ToolDef(
            "hit_test",
            "Test if a point hits a board item.",
            "geometry",
            api.hit_test,
            [
                _p("item_id", "str", "Item UUID"),
                _p("x", "float", "X mm"),
                _p("y", "float", "Y mm"),
                _p("tolerance_mm", "float", "Hit tolerance mm", 0, False),
            ],
        ),

        # --- Origins ---
        ToolDef("get_board_origin", "Get grid or drill origin.", "origins", api.get_origin, [_p("origin_type", "str", "grid or drill", "grid", False)]),
        ToolDef(
            "set_board_origin",
            "Set grid or drill origin.",
            "origins",
            api.set_origin,
            [_p("origin_type", "str", "grid or drill"), _p("x", "float", "X mm"), _p("y", "float", "Y mm")],
        ),

        # --- Appearance ---
        ToolDef("get_editor_appearance", "Get PCB editor appearance settings.", "appearance", api.get_editor_appearance),

        # --- Project ---
        ToolDef("get_net_classes", "Get project net classes.", "project", api.get_net_classes),
        ToolDef("get_text_variables", "Get project text variables.", "project", api.get_text_variables),
        ToolDef("set_text_variables", "Set project text variables.", "project", api.set_text_variables, [_p("variables", "dict", "Key-value text variables")]),
        ToolDef("expand_text_variables", "Expand ${VAR} placeholders in text strings.", "project", api.expand_text_variables, [_p("texts", "list", "Strings to expand")]),

        # --- Export ---
        ToolDef(
            "export_gerbers",
            "Export Gerber manufacturing files.",
            "export",
            api.export_gerbers,
            [_p("output_path", "str", "Output directory"), _p("layers", "list", "Layers to plot", None, False)],
        ),
        ToolDef("export_drill", "Export Excellon drill files.", "export", api.export_drill, [_p("output_path", "str", "Output directory")]),
        ToolDef(
            "export_pdf",
            "Export board as PDF.",
            "export",
            api.export_pdf,
            [_p("output_path", "str", "Output file or directory"), _p("layers", "list", "Layers", None, False)],
        ),
        ToolDef(
            "export_svg",
            "Export board as SVG.",
            "export",
            api.export_svg,
            [_p("output_path", "str", "Output path"), _p("layers", "list", "Layers", None, False)],
        ),
        ToolDef(
            "export_dxf",
            "Export board as DXF.",
            "export",
            api.export_dxf,
            [_p("output_path", "str", "Output path"), _p("layers", "list", "Layers", None, False)],
        ),
        ToolDef(
            "export_3d",
            "Export 3D model (STEP, GLB, STL, etc.).",
            "export",
            api.export_3d,
            [_p("output_path", "str", "Output file"), _p("format_name", "str", "step, glb, stl, vrml, ...", "step", False)],
        ),
        ToolDef(
            "export_position",
            "Export pick-and-place position files.",
            "export",
            api.export_position,
            [_p("output_path", "str", "Output directory"), _p("side", "str", "front, back, or both", "both", False)],
        ),
        ToolDef("export_ipc2581", "Export IPC-2581 package.", "export", api.export_ipc2581, [_p("output_path", "str", "Output path")]),
        ToolDef("export_odb", "Export ODB++ package.", "export", api.export_odb, [_p("output_path", "str", "Output path")]),
        ToolDef("export_stats", "Export board statistics report.", "export", api.export_stats, [_p("output_path", "str", "Output path")]),
    ]