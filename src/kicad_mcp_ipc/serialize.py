"""Serialize KiCad IPC objects to JSON-safe structures."""

from __future__ import annotations

from typing import Any

from kipy.util.units import to_mm


def vec2_mm(v: Any) -> dict[str, float]:
    return {"x": round(to_mm(v.x), 4), "y": round(to_mm(v.y), 4), "unit": "mm"}


def box2_mm(box: Any) -> dict[str, Any]:
    return {
        "min": vec2_mm(box.min),
        "max": vec2_mm(box.max),
    }


def item_summary(item: Any) -> dict[str, Any]:
    """Best-effort summary for any board/schematic item."""
    data: dict[str, Any] = {
        "type": type(item).__name__,
        "id": str(getattr(item, "id", "")),
    }
    if hasattr(item, "layer"):
        try:
            data["layer"] = int(item.layer)
        except Exception:
            pass
    if hasattr(item, "position"):
        try:
            data["position"] = vec2_mm(item.position)
        except Exception:
            pass
    if hasattr(item, "net") and item.net:
        data["net"] = item.net.name
    if hasattr(item, "value"):
        try:
            data["value"] = item.value
        except Exception:
            pass
    if hasattr(item, "reference_field") and item.reference_field:
        data["reference"] = item.reference_field.text.value
    if hasattr(item, "value_field") and item.value_field:
        data["componentValue"] = item.value_field.text.value
    return data


def footprint_dict(fp: Any) -> dict[str, Any]:
    lib_id = ""
    if fp.definition and fp.definition.id:
        lib_id = f"{fp.definition.id.library}:{fp.definition.id.name}"
    pos = fp.position
    return {
        "reference": fp.reference_field.text.value if fp.reference_field else "",
        "value": fp.value_field.text.value if fp.value_field else "",
        "footprint": lib_id,
        "position": vec2_mm(pos) if pos else {"x": 0, "y": 0, "unit": "mm"},
        "rotation": round(fp.orientation.degrees, 2) if fp.orientation else 0,
        "layer": int(fp.layer),
        "locked": bool(fp.locked),
        "id": str(fp.id),
    }


def track_dict(track: Any) -> dict[str, Any]:
    return {
        "type": type(track).__name__,
        "start": vec2_mm(track.start),
        "end": vec2_mm(track.end),
        "width": round(to_mm(track.width), 4),
        "layer": int(track.layer),
        "net": track.net.name if track.net else "",
        "locked": bool(getattr(track, "locked", False)),
        "id": str(track.id),
    }


def via_dict(via: Any) -> dict[str, Any]:
    return {
        "position": vec2_mm(via.position),
        "diameter": round(to_mm(via.diameter), 4),
        "drill": round(to_mm(via.drill_diameter), 4),
        "net": via.net.name if via.net else "",
        "type": int(via.type),
        "id": str(via.id),
    }


def pad_dict(pad: Any) -> dict[str, Any]:
    return {
        "number": pad.number,
        "position": vec2_mm(pad.position),
        "net": pad.net.name if pad.net else "",
        "padType": int(pad.pad_type),
        "id": str(pad.id),
    }


def zone_dict(zone: Any) -> dict[str, Any]:
    return {
        "name": zone.name,
        "type": int(zone.type),
        "layers": [int(layer) for layer in zone.layers],
        "net": zone.net.name if zone.net else "",
        "priority": zone.priority,
        "filled": zone.filled,
        "locked": bool(zone.locked),
        "id": str(zone.id),
    }


def net_class_dict(nc: Any) -> dict[str, Any]:
    return {
        "name": nc.name,
        "clearance": round(to_mm(nc.clearance), 4) if hasattr(nc, "clearance") else None,
        "trackWidth": round(to_mm(nc.track_width), 4) if hasattr(nc, "track_width") else None,
        "viaDiameter": round(to_mm(nc.via_diameter), 4) if hasattr(nc, "via_diameter") else None,
        "viaDrill": round(to_mm(nc.via_drill), 4) if hasattr(nc, "via_drill") else None,
        "diffPairWidth": round(to_mm(nc.diff_pair_width), 4) if hasattr(nc, "diff_pair_width") else None,
        "diffPairGap": round(to_mm(nc.diff_pair_gap), 4) if hasattr(nc, "diff_pair_gap") else None,
    }