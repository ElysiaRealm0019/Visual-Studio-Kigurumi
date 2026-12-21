# SPDX-FileCopyrightText: 2026 Elysia (ElysiaRealm0019)
# SPDX-License-Identifier: LicenseRef-VSK-MIT-NC
"""Print a compact human-readable summary of a blend-interface dump (working helper).

usage: python summarize_dump.py <dump.json> <summary.txt>
"""
import json
import sys

path, outpath = sys.argv[1], sys.argv[2]
d = json.load(open(path, encoding="utf-8"))
lines = []


def p(text=""):
    lines.append(text)


p(f"blend: {d['blend_file']}")
p(f"blender: {d['blender_version']}")
p(f"scene: {d['scene']}")
p("texts: " + ", ".join(t["name"] for t in d["text_blocks"]))
p()
for ng in d["node_groups"]:
    p(f"## NODE GROUP {ng['name']} ({ng['type']}, nodes={ng['nodes']}, links={ng['links']})")
    for item in ng["interface"]:
        if item.get("item_type") != "SOCKET":
            p(f"   [panel] {item['name']}")
            continue
        p(
            f"   {item.get('in_out','?'):6} {str(item.get('identifier')):12} {str(item.get('socket_type')):16} "
            f"{item['name']!r} default={item.get('default_value')!r}"
        )
    p()
p("## OBJECTS")
for ob in d["objects"]:
    mods = ", ".join(
        f"{m['name']}[{m['type']}]" + (f"->{m.get('node_group')}" if m.get("node_group") else "")
        for m in ob["modifiers"]
    )
    attrs = ",".join(a["name"] for a in ob.get("attributes", []))
    p(
        f"- {ob['name']} type={ob['type']} verts={ob.get('vertices')} parent={ob['parent']} "
        f"hide_render={ob['hide_render']} loc={ob['location_m']} dims={ob['dimensions_m']}"
    )
    if ob.get("custom_properties"):
        p(f"    custom: {ob['custom_properties']}")
    if mods:
        p(f"    modifiers: {mods}")
    if attrs:
        p(f"    attributes: {attrs}")
    if ob.get("drivers"):
        for drv in ob["drivers"]:
            p(f"    driver {drv['data_path']}[{drv['array_index']}] = {drv['expression']}")
    # stored node-group inputs
    for m in ob["modifiers"]:
        if m.get("stored_values") and m.get("stored_values"):
            p(f"    [{m['name']}] stored: {m['stored_values']}")
    p()

open(outpath, "w", encoding="utf-8").write("\n".join(lines))
print(f"wrote {outpath} ({len(lines)} lines)")
