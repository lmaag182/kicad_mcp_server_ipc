"""KiCad board layer name ↔ enum helpers."""

from __future__ import annotations

from kipy.proto.board.board_types_pb2 import BoardLayer

# Common KiCad layer names to protobuf enum names.
LAYER_ALIASES: dict[str, str] = {
    "F.Cu": "BL_F_Cu",
    "B.Cu": "BL_B_Cu",
    "In1.Cu": "BL_In1_Cu",
    "In2.Cu": "BL_In2_Cu",
    "In3.Cu": "BL_In3_Cu",
    "In4.Cu": "BL_In4_Cu",
    "F.Adhes": "BL_F_Adhes",
    "B.Adhes": "BL_B_Adhes",
    "F.Paste": "BL_F_Paste",
    "B.Paste": "BL_B_Paste",
    "F.SilkS": "BL_F_SilkS",
    "B.SilkS": "BL_B_SilkS",
    "F.Mask": "BL_F_Mask",
    "B.Mask": "BL_B_Mask",
    "Dwgs.User": "BL_Dwgs_User",
    "Cmts.User": "BL_Cmts_User",
    "Eco1.User": "BL_Eco1_User",
    "Eco2.User": "BL_Eco2_User",
    "Edge.Cuts": "BL_Edge_Cuts",
    "Margin": "BL_Margin",
    "F.CrtYd": "BL_F_CrtYd",
    "B.CrtYd": "BL_B_CrtYd",
    "F.Fab": "BL_F_Fab",
    "B.Fab": "BL_B_Fab",
}


def resolve_layer(name_or_id: str | int) -> int:
    """Resolve a layer name, alias, or numeric id to a BoardLayer enum value."""
    if isinstance(name_or_id, int):
        return name_or_id
    text = str(name_or_id).strip()
    if text.isdigit():
        return int(text)
    attr = LAYER_ALIASES.get(text, text)
    if hasattr(BoardLayer, attr):
        return getattr(BoardLayer, attr)
    raise ValueError(
        f"Unknown layer '{text}'. Use a standard name like F.Cu or a numeric layer id."
    )


def layer_names(layers: list[int]) -> list[dict[str, str | int]]:
    return [{"id": int(layer), "name": BoardLayer.Name(layer)} for layer in layers]