"""Dump the VSK base .blend interface as JSON (read-only; never saves the file).

    blender -b --factory-startup ProjectPulsar_Base.blend --python-exit-code 1 \
        -P tools/vsk_blend_probe.py -- --out docs/spec-drafts/blend-interface-dump.json \
        --textdir docs/spec-drafts/blend-texts

Why: the Blender procedural generation system's real interface (head-shell objects,
modifier stack, geometry-node input sockets, mesh attributes, driver wiring and the
in-file `VSK_*.py` text blocks) lives inside a binary .blend that is not in this repo.
This probe writes that interface out as a reviewable JSON so the parameter standard can
be diffed against the actual asset.

The dump is intentionally exhaustive but small (no mesh vertex data is written).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import bpy


def jsonable(value):
    """Best-effort conversion for bpy ID-property / socket default values."""
    import mathutils

    if value is None or isinstance(value, (bool, int, float, str)):
        if isinstance(value, float) and (value != value or value in (float("inf"), float("-inf"))):
            return str(value)
        return value
    if isinstance(value, mathutils.Vector):
        return [round(float(v), 6) for v in value]
    if isinstance(value, mathutils.Euler):
        return [round(float(v), 6) for v in value]
    if isinstance(value, mathutils.Quaternion):
        return [round(float(v), 6) for v in value]
    if isinstance(value, mathutils.Matrix):
        return [[round(float(v), 6) for v in row] for row in value]
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if hasattr(value, "to_dict"):
        try:
            return jsonable(value.to_dict())
        except Exception:
            pass
    return repr(value)


def interface_dump(node_group: bpy.types.NodeTree) -> list[dict]:
    items: list[dict] = []
    tree = node_group.interface.items_tree
    for item in tree:
        kind = getattr(item, "item_type", "SOCKET")
        entry: dict = {
            "item_type": kind,
            "name": item.name,
            "parent": getattr(item, "parent", None) and item.parent.name,
        }
        if kind == "PANEL":
            items.append(entry)
            continue
        entry.update(
            {
                "identifier": getattr(item, "identifier", None),
                "in_out": getattr(item, "in_out", None),
                "socket_type": getattr(item, "socket_type", None),
                "description": getattr(item, "description", ""),
                "default_value": jsonable(getattr(item, "default_value", None)),
                "enabled": getattr(item, "enabled", None),
                "hide_value": getattr(item, "hide_value", None),
                "default_input": getattr(item, "default_input", None),
            }
        )
        for attr in ("min_value", "max_value", "subtype"):
            if hasattr(item, attr):
                try:
                    entry[attr] = jsonable(getattr(item, attr))
                except Exception:
                    pass
        items.append(entry)
    return items


def modifier_dump(mod: bpy.types.Modifier) -> dict:
    entry: dict = {
        "name": mod.name,
        "type": mod.type,
        "show_viewport": mod.show_viewport,
        "show_render": mod.show_render,
        "show_expanded": getattr(mod, "show_expanded", None),
    }
    if mod.type == "NODES":
        entry["node_group"] = mod.node_group.name if mod.node_group else None
        if mod.node_group:
            inputs = {}
            stored = {}
            for item in mod.node_group.interface.items_tree:
                if getattr(item, "in_out", "") != "INPUT":
                    continue
                ident = getattr(item, "identifier", None)
                if ident is None:
                    continue
                inputs[item.name] = {
                    "identifier": ident,
                    "socket_type": getattr(item, "socket_type", None),
                    "default_value": jsonable(getattr(item, "default_value", None)),
                }
                try:
                    stored[ident] = jsonable(mod[ident])
                except Exception:
                    pass
            entry["inputs"] = inputs
            entry["stored_values"] = stored
    elif mod.type == "SOLIDIFY":
        entry.update(
            {
                "thickness": round(float(mod.thickness), 6),
                "offset": round(float(getattr(mod, "offset", 0) or 0), 6),
            }
        )
    elif mod.type == "REMESH":
        entry.update(
            {
                "mode": getattr(mod, "mode", None),
                "voxel_size": round(float(getattr(mod, "voxel_size", 0) or 0), 6),
            }
        )
    elif mod.type == "WELD":
        entry["merge_threshold"] = round(float(mod.merge_threshold), 6)
    elif mod.type == "SUBSURF":
        entry["levels"] = getattr(mod, "levels", None)
        entry["render_levels"] = getattr(mod, "render_levels", None)
    elif mod.type == "MIRROR":
        entry["use_axis"] = jsonable(getattr(mod, "use_axis", None))
    return entry


def object_dump(ob: bpy.types.Object) -> dict:
    entry: dict = {
        "name": ob.name,
        "type": ob.type,
        "hide_render": ob.hide_render,
        "hide_viewport": ob.hide_viewport,
        "visible": ob.visible_get(),
        "parent": ob.parent.name if ob.parent else None,
        "collections": [c.name for c in ob.users_collection],
        "location_m": jsonable(ob.location),
        "dimensions_m": jsonable(ob.dimensions),
        "matrix_world": jsonable(ob.matrix_world),
        "custom_properties": {k: jsonable(ob[k]) for k in ob.keys() if k != "_RNA_UI"},
        "vertex_groups": [vg.name for vg in ob.vertex_groups],
        "materials": [slot.material.name if slot.material else None for slot in ob.material_slots],
        "modifiers": [modifier_dump(mod) for mod in ob.modifiers],
    }
    if ob.type == "MESH":
        entry["vertices"] = len(ob.data.vertices)
        entry["polygons"] = len(ob.data.polygons)
        entry["attributes"] = [
            {
                "name": attr.name,
                "domain": attr.domain,
                "data_type": attr.data_type,
            }
            for attr in ob.data.attributes
        ]
        entry["uv_layers"] = [uv.name for uv in ob.data.uv_layers]
    drivers: list[dict] = []
    ad = ob.animation_data
    if ad:
        for fc in ad.drivers:
            drv = fc.driver
            drivers.append(
                {
                    "data_path": fc.data_path,
                    "array_index": fc.array_index,
                    "type": drv.type,
                    "expression": drv.expression,
                    "variables": [
                        {
                            "name": v.name,
                            "type": v.type,
                            "targets": [
                                {
                                    "id": t.id.name if getattr(t, "id", None) else None,
                                    "data_path": t.data_path,
                                }
                                for t in v.targets
                            ],
                        }
                        for v in drv.variables
                    ],
                }
            )
    if drivers:
        entry["drivers"] = drivers
    return entry


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="vsk_blend_probe.py")
    parser.add_argument("--out", required=True)
    parser.add_argument("--textdir", default=None)
    args = parser.parse_args(argv)

    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    dump: dict = {
        "blend_file": bpy.data.filepath,
        "blender_version": bpy.app.version_string,
        "scene": {
            "name": bpy.context.scene.name,
            "unit_system": bpy.context.scene.unit_settings.system,
            "unit_scale": bpy.context.scene.unit_settings.scale_length,
            "length_unit": bpy.context.scene.unit_settings.length_unit,
            "engine": bpy.context.scene.render.engine,
            "camera": bpy.context.scene.camera.name if bpy.context.scene.camera else None,
            "resolution": [bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y],
            "frame_range": [bpy.context.scene.frame_start, bpy.context.scene.frame_end],
        },
        "objects": [object_dump(ob) for ob in bpy.data.objects],
        "node_groups": [],
        "text_blocks": [],
        "materials": [],
        "collections": [],
    }
    for ng in bpy.data.node_groups:
        dump["node_groups"].append(
            {
                "name": ng.name,
                "type": ng.type,
                "nodes": len(ng.nodes),
                "links": len(ng.links),
                "interface": interface_dump(ng),
            }
        )
    if args.textdir:
        textdir = Path(args.textdir).resolve()
        textdir.mkdir(parents=True, exist_ok=True)
    for text in bpy.data.texts:
        body = text.as_string()
        dump["text_blocks"].append({"name": text.name, "chars": len(body)})
        if args.textdir:
            safe = "".join(ch if ch.isalnum() or ch in "._- " else "_" for ch in text.name).strip()
            (Path(args.textdir) / f"{safe}.py").write_text(body, encoding="utf-8")
    dump["materials"] = [
        {
            "name": mat.name,
            "use_nodes": mat.use_nodes,
            "nodes": len(mat.node_tree.nodes) if mat.node_tree else 0,
        }
        for mat in bpy.data.materials
    ]

    def walk(collection: bpy.types.Collection) -> dict:
        return {
            "name": collection.name,
            "objects": [ob.name for ob in collection.objects],
            "children": [walk(child) for child in collection.children],
        }

    dump["collections"] = [walk(c) for c in bpy.context.scene.collection.children]

    out.write_text(json.dumps(dump, ensure_ascii=False, indent=1), encoding="utf-8")
    print(
        f"VSK_PROBE objects={len(dump['objects'])} node_groups={len(dump['node_groups'])} "
        f"texts={len(dump['text_blocks'])} -> {out}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
