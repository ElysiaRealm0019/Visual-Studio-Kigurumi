# SPDX-FileCopyrightText: 2026 Elysia (ElysiaRealm0019)
# SPDX-License-Identifier: LicenseRef-VSK-MIT-NC
"""Extract the tables needed for §4 (Blender asset interface) from the dump JSON."""
import json
import sys
from pathlib import Path

DUMP = Path(r"F:\KiguBench\docs\spec-drafts\blend-interface-dump.json")
OUT = Path(r"F:\KiguBench\docs\spec-drafts\gen\blend-tables.md")
d = json.loads(DUMP.read_text(encoding="utf-8"))
objs = {o["name"]: o for o in d["objects"]}
lines = []


def p(s=""):
    lines.append(s)


# ---- 1. objects referenced by the build, with render flags
build_objs = ["头壳", "头壳低面封闭", "视孔", "耳朵", "后壳打洞", "前壳配置", "后壳配置",
              "眼线配置", "睫毛", "眼白", "眼珠", "开口嘴巴", "开口牙齿", "开口舌头", "睫毛形变"]
p("### 构建直接引用的对象")
p()
p("| 对象 | 类型 | 顶点 | hide_render | 父级 | 修改器链（名称[类型]→节点组） |")
p("| --- | --- | ---: | --- | --- | --- |")
for name in build_objs:
    o = objs[name]
    mods = "、".join(
        f"{m['name']}[{m['type']}]" + (f"→{m.get('node_group')}" if m.get("node_group") else "")
        for m in o["modifiers"]
    ) or "—"
    p(f"| `{name}` | {o['type']} | {o.get('vertices') or '—'} | {o['hide_render']} | {o['parent'] or '—'} | {mods} |")
p()

# ---- 2. render set (visible, not hide_render)
p("### 渲染可见对象（render_views 的包围盒/画面输入）")
p()
render_objs = [o for o in d["objects"] if o["type"] == "MESH" and not o["hide_render"] and o["visible"]]
p("、".join(f"`{o['name']}`" for o in render_objs))
p()

# ---- 3. modifier parameter details for key objects
p("### 关键修改器参数（非节点修改器与节点修改器存储值）")
p()
p("| 对象 | 修改器 | 关键参数 |")
p("| --- | --- | --- |")
for name in ["头壳", "头壳低面封闭", "视孔", "耳朵", "睫毛", "眼白", "开口嘴巴"]:
    for m in objs[name]["modifiers"]:
        typ = m["type"]
        detail = ""
        if typ == "SOLIDIFY":
            detail = f"thickness={m.get('thickness')} m, offset={m.get('offset')}"
        elif typ == "REMESH":
            detail = f"mode={m.get('mode')}, voxel_size={m.get('voxel_size')} m"
        elif typ == "WELD":
            detail = f"merge_threshold={m.get('merge_threshold')} m"
        elif typ == "SUBSURF":
            detail = f"levels={m.get('levels')}, render_levels={m.get('render_levels')}"
        elif typ == "MIRROR":
            detail = f"use_axis={m.get('use_axis')}"
        elif typ == "NODES":
            stored = {k: v for k, v in (m.get("stored_values") or {}).items()
                      if not isinstance(v, list) and not str(v).startswith("bpy id")}
            detail = f"node_group={m.get('node_group')}; stored={stored}"
        else:
            detail = typ
        p(f"| `{name}` | {m['name']} [{typ}] | {detail[:400]} |")
p()

# ---- 4. driver variables
p("### 驱动器变量（跨对象缩放/参数传导）")
p()
for name in ["头壳低面封闭", "头壳", "睫毛形变"]:
    o = objs[name]
    for drv in o.get("drivers", []):
        p(f"- `{name}` `{drv['data_path']}[{drv['array_index']}]` = `{drv['expression']}`")
        for v in drv["variables"]:
            tgts = ", ".join(f"{t['id']}:{t['data_path']}" for t in v["targets"])
            p(f"  - var `{v['name']}` ({v['type']}): {tgts}")
p()

# ---- 5. node group -> object mapping
p("### 节点组与宿主对象")
p()
p("| 节点组 | 节点/连线 | 宿主对象（修改器名） |")
p("| --- | --- | --- |")
for ng in sorted(d["node_groups"], key=lambda x: x["name"]):
    hosts = []
    for o in d["objects"]:
        for m in o["modifiers"]:
            if m.get("node_group") == ng["name"]:
                hosts.append(f"`{o['name']}`({m['name']})")
    p(f"| `{ng['name']}` | {ng['nodes']}/{ng['links']} | {'、'.join(hosts) or '—'} |")
p()

# ---- 6. attributes on 头壳 / 头壳低面封闭
p("### 头壳网格属性场")
p()
for name in ["头壳", "头壳低面封闭"]:
    attrs = [a["name"] for a in objs[name]["attributes"]
             if a["name"] not in {"position", ".edge_verts", "sharp_face", ".corner_vert", ".corner_edge",
                                  ".sculpt_mask", ".sculpt_face_set", ".select_vert", ".select_edge",
                                  ".select_poly", "crease_edge", "UV 贴图", "Color", "face_maps"}]
    p(f"- `{name}`：{len(attrs)} 个业务属性：{'、'.join(f'`{a}`' for a in attrs)}")
p()

# ---- 7. collections
p("### 场景集合结构")
p()


def walk(c, depth=0):
    p("  " * depth + f"- {c['name']}：{len(c['objects'])} 个直接对象")
    for child in c["children"]:
        walk(child, depth + 1)


for c in d["collections"]:
    walk(c)
p()

OUT.write_text("\n".join(lines), encoding="utf-8")
print(f"wrote {OUT} ({len(lines)} lines)")
