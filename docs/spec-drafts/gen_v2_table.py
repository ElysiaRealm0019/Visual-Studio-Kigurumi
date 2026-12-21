# SPDX-FileCopyrightText: 2026 Elysia (ElysiaRealm0019)
# SPDX-License-Identifier: LicenseRef-VSK-MIT-NC
"""Generate the §2.3 all-fields table and the §2.7 DIRECT table from the single source of truth.

Everything that comes from the contract (key / group / default / min / max / unit / flat target and
flat metadata) is read from code at run time:

  * vsk_head_v2.FIELDS / DIRECT / TIERS  ->  F:\\Pulsar_VSKAdapt\\vsk\\v2\\vsk_head_v2.py
  * KiguBench flat schema                ->  F:\\KiguBench\\blender\\params\\schema.json

Only the Chinese semantics column and the "随 s" wording are a hand-authored dictionary, because the
source descriptions are English; the script asserts that dictionary covers exactly len(FIELDS) keys.

Usage
  python -X utf8 docs/spec-drafts/gen_v2_table.py                  # print both tables
  python -X utf8 docs/spec-drafts/gen_v2_table.py --embed <draft>  # replace marker blocks in place

Markers replaced in the draft:
  <!-- BEGIN:V2_FIELDS_TABLE ... -->  ... <!-- END:V2_FIELDS_TABLE -->   (56 rows)
  <!-- BEGIN:V2_DIRECT_TABLE ... -->  ... <!-- END:V2_DIRECT_TABLE -->   (42 rows)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np  # noqa: F401  (vsk_head_v2 imports numpy)

KIG = Path(r"F:\KiguBench")
PULSAR = Path(r"F:\Pulsar_VSKAdapt")
sys.path.insert(0, str(PULSAR / "vsk" / "v2"))
import vsk_head_v2 as v2  # noqa: E402

FLAT_SCHEMA = json.loads((KIG / "blender" / "params" / "schema.json").read_text(encoding="utf-8"))
FLAT = {p["key"]: p for p in FLAT_SCHEMA["params"]}

GROUP_CN = {
    "size": "尺寸 size", "face": "脸型 face", "eye": "眼部 eye", "nose": "鼻 nose",
    "mouth": "嘴 mouth", "expression": "表情 expression", "parts": "附件 parts",
    "build": "制造 build", "output": "输出 output",
}

# 中文语义（人工撰写；键集合必须与 FIELDS 完全一致，下方 assert 保证）
LABELS = {
    "size.mode": "尺寸选择模式：tier 档位 / scale 直接给 s / wearer 由佩戴者数据推导",
    "size.tier": "档位：lite 0.92、standard 1.00、extra 1.09",
    "size.scale": "缩放系数 s（mode=scale 时直接给定）",
    "size.step": "mode=wearer 时 s 向上取整的步长",
    "size.wearer.head_circumference_mm": "佩戴者头围",
    "size.wearer.head_width_mm": "佩戴者裸头宽（最宽处）",
    "size.wearer.head_height_mm": "佩戴者头高（下巴到头顶）",
    "size.wearer.ipd_mm": "佩戴者瞳距；同时作为视孔间距的默认值",
    "size.wearer.pad_side_mm": "左右海绵垫单侧厚度",
    "size.wearer.pad_top_mm": "顶部垫层厚度",
    "size.wearer.pad_back_mm": "后脑海绵垫厚度",
    "size.wearer.chin_gap_mm": "壳底沿到下巴尖的间隙",
    "size.wearer.face_clearance_mm": "深度方向的面部固有空间",
    "face.slide": "Pulsar 滑移脸型：0 成熟、1 幼态；>1.2 会雕出眼下凹陷",
    "face.cheek": "Pulsar 腮帮子形态目标",
    "face.lower_length_mm": "下半脸拉长：下巴下移量（+ 下移）",
    "face.lower_recede_mm": "下半脸后收：下巴后移量（+ 后收）",
    "face.jaw_width_mm": "下颌半宽增量（单侧，+ 变宽）",
    "eye.inner_dx_mm": "内眼角横移（+ 向中线）",
    "eye.inner_dz_mm": "内眼角升降（+ 上）",
    "eye.outer_dx_mm": "外眼角横移（+ 向中线）",
    "eye.outer_dz_mm": "外眼角升降（+ 上）",
    "eye.opening_mm": "眼孔高增量（保形等比缩放眼环；中性开口 32.909 mm）",
    "eye.upper_lid_mm": "上眼睑弧度（+ 更圆）",
    "eye.lower_lid_mm": "下眼睑弧度（+ 上抬/更平）",
    "eye.upper_peak_mm": "上眼睑最高点外移量（+ 偏外）",
    "eye.lower_peak_mm": "下眼睑最低点外移量（+ 偏外）",
    "eye.outer_sharp": "外眼角锐度：0 圆角、1 尖角（收拢 + 折痕）",
    "eye.inner_sharp": "内眼角锐度：0 圆角、1 尖角（收拢 + 折痕）",
    "nose.height_mm": "鼻尖升降（+ 上）",
    "nose.protrusion_mm": "鼻尖突出（+ 前）",
    "mouth.width_mm": "嘴宽增量（中性嘴宽 24.7 mm）",
    "mouth.dz_mm": "嘴（含唇部浮雕）沿脸面整体升降（+ 上）；鼻与下巴不动",
    "mouth.smile_deg": "嘴角上扬角",
    "expression.eye_close": "Pulsar 闭眼滑轨：0 睁眼、1 完全闭眼",
    "expression.mouth_open": "Pulsar 张嘴滑轨",
    "parts.lash_style": "睫毛样式索引：0–2 为 Pulsar 原三套，3–15 为预设眼线 1–13",
    "parts.ear_dz_mm": "耳朵升降（参考空间，相对 Pulsar 原位）",
    "parts.ear_tilt_deg": "耳朵外撇角（+ 外撇）",
    "parts.view_slit_spacing_mm": "视孔间距绝对值（mm，不随 s）；null 时回退见 §2.7.5",
    "parts.view_slit_dz_mm": "视孔升降：\"auto\" 自动贴睫毛上沿；数字为手动毫米（不随 s）",
    "build.wall_mm": "壳壁厚（真实毫米）",
    "build.split": "前后分割位置（Pulsar 归一化基准值）",
    "build.lock_type": "锁件类型（flat 合法值 0|1；v2 FIELDS 无 options）",
    "build.lock_offset_mm": "锁件沿左右方向的位移（真实毫米）",
    "build.back_fillet": "后壳圆角位置（Pulsar 原参数）",
    "build.drain_holes": "后壳散热孔数（0–29，29 = 全部保留）",
    "build.remesh_mm": "视孔重构体素（真实毫米）",
    "build.text_front": "前壳刻字文字",
    "build.text_back": "后壳刻字文字",
    "build.text_eyeline": "眼线件刻字文字",
    "build.engrave_eyeline": "眼线件是否刻字",
    "output.parts": "导出部件：front_shell / back_shell / eyeline",
    "output.views": "渲染视图：front / three_quarter / side / back",
    "output.formats": "导出格式：glb / stl",
    "output.render_px": "渲染正方形边长（px）",
}

assert set(LABELS) == set(v2.FIELDS), (
    "LABELS/FIELDS mismatch: missing=%s extra=%s"
    % (sorted(set(v2.FIELDS) - set(LABELS)), sorted(set(LABELS) - set(v2.FIELDS)))
)
assert len(v2.FIELDS) == 56, f"expected 56 FIELDS, got {len(v2.FIELDS)}"
assert len(v2.DIRECT) == 42, f"expected 42 DIRECT entries, got {len(v2.DIRECT)}"
assert all(t in FLAT for t in v2.DIRECT.values()), "DIRECT target missing from flat schema"

# 随 s 判定：size.* 是尺寸输入；非数值字段不随；其余按 DIRECT 目标的 flat ``scales_with_shell``，
# 无 DIRECT 的数值字段按语义（眼部/嘴宽是参考空间造型量，视孔升降是真实毫米）。
MANUAL_SCALES = {
    "eye.inner_dx_mm": "是", "eye.inner_dz_mm": "是", "eye.outer_dx_mm": "是", "eye.outer_dz_mm": "是",
    "eye.opening_mm": "是", "eye.upper_lid_mm": "是", "eye.lower_lid_mm": "是", "eye.upper_peak_mm": "是",
    "eye.lower_peak_mm": "是", "mouth.width_mm": "是", "parts.view_slit_dz_mm": "否（真实 mm）",
}
ENUM_INT_KEYS = {"parts.lash_style", "build.lock_type"}


def _fmt_num(v):
    if isinstance(v, float):
        s = repr(v)
        if s.endswith(".0"):
            s = s[:-2]
        return s
    return str(v)


def default_str(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return _fmt_num(v)
    if isinstance(v, str):
        return f'"{v}"'
    if isinstance(v, list):
        return "[" + ", ".join(f'"{x}"' for x in v) + "]"
    return str(v)


def type_str(key, unit):
    flat_key = v2.DIRECT.get(key)
    flat = FLAT.get(flat_key) if flat_key else None
    if unit == "enum":
        return "enum(int)" if key in ENUM_INT_KEYS else "enum"
    if unit == "str":
        return "string"
    if unit == "bool":
        return "boolean"
    if unit == "list":
        return "string[]"
    if flat and flat["type"] == "int":
        return "integer"
    if flat and flat["type"] == "enum":
        return "enum(int)"
    return "number"


def range_str(key, lo, hi, unit):
    if unit == "enum":
        if key == "size.mode":
            return "tier | scale | wearer"
        if key == "size.tier":
            return "lite | standard | extra"
        if key == "build.lock_type":
            return "—（flat 合法值 0|1）"
        return "—"
    if lo is None:
        return "—"
    return f"{_fmt_num(lo)} – {_fmt_num(hi)}"


def unit_str(unit):
    return {"": "—", "mm": "mm", "deg": "deg", "px": "px"}.get(unit, "—")


def scales_str(key, unit):
    flat_key = v2.DIRECT.get(key)
    flat = FLAT.get(flat_key) if flat_key else None
    if key.startswith("size."):
        return "—（尺寸输入）"
    if key in MANUAL_SCALES:
        return MANUAL_SCALES[key]
    if unit in ("enum", "str", "bool", "list") or key in ENUM_INT_KEYS:
        return "否（枚举/文字/选项）"
    if key == "output.render_px":
        return "否（像素）"
    if key == "build.drain_holes":
        return "否（计数）"
    if flat is not None:
        if flat.get("scales_with_shell"):
            return "是"
        return "否（真实 mm）" if unit == "mm" else "否（归一化）"
    raise AssertionError(f"no scales_with_shell decision for {key}")


def _cell(text: str) -> str:
    """Escape a Markdown table cell (enum option lists contain '|')."""
    return str(text).replace("|", "\\|")


def fields_table():
    lines = [
        "| # | key | 组 | 类型 | 默认值 | 合法范围 | 单位 | 中文语义 | 随 s |",
        "|---:|---|---|---|---|---|---|---|---|",
    ]
    for i, (key, (dflt, lo, hi, unit, _desc)) in enumerate(v2.FIELDS.items(), 1):
        group = key.split(".")[0]
        lines.append(
            f"| {i} | `{key}` | {GROUP_CN[group]} | {type_str(key, unit)} | {_cell(default_str(dflt))} | "
            f"{_cell(range_str(key, lo, hi, unit))} | {unit_str(unit)} | {_cell(LABELS[key])} | "
            f"{_cell(scales_str(key, unit))} |"
        )
    assert len(lines) == 58, len(lines)
    return "\n".join(lines)


def direct_table():
    lines = [
        "| # | v2 字段 | KiguBench flat 字段（schema_version 1） |",
        "|---:|---|---|",
    ]
    for i, (k2, k1) in enumerate(v2.DIRECT.items(), 1):
        lines.append(f"| {i} | `{k2}` | `{k1}` |")
    assert len(lines) == 44, len(lines)
    return "\n".join(lines)


def embed(path: Path):
    text = path.read_text(encoding="utf-8")
    blocks = {"V2_FIELDS_TABLE": fields_table(), "V2_DIRECT_TABLE": direct_table()}
    for name, body in blocks.items():
        begin = f"<!-- BEGIN:{name}"
        end = f"<!-- END:{name} -->"
        i = text.find(begin)
        j = text.find(end)
        assert i >= 0 and j > i, f"markers for {name} not found in {path}"
        line_end = text.find("\n", i)
        text = text[: line_end + 1] + body + "\n" + text[j:]
    path.write_text(text, encoding="utf-8")
    print(f"[embed] {path} rows: fields={len(v2.FIELDS)} direct={len(v2.DIRECT)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--embed", help="draft markdown file whose marker blocks are replaced in place")
    args = ap.parse_args()
    if args.embed:
        embed(Path(args.embed))
        return
    print("<!-- generated from vsk_head_v2.FIELDS; do not edit by hand -->")
    print(fields_table())
    print()
    print("<!-- generated from vsk_head_v2.DIRECT; do not edit by hand -->")
    print(direct_table())
    print(f"\n[counts] FIELDS={len(v2.FIELDS)} DIRECT={len(v2.DIRECT)} "
          f"flat={len(FLAT_SCHEMA['params'])}")


if __name__ == "__main__":
    main()
