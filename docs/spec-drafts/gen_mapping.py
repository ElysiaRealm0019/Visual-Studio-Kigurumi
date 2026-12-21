# SPDX-FileCopyrightText: 2026 Elysia (ElysiaRealm0019)
# SPDX-License-Identifier: LicenseRef-VSK-MIT-NC
"""Generate the §7 end-to-end mapping tables from the two authoritative sources."""
import json
import sys
from pathlib import Path

KIG = Path(r"F:\KiguBench")
PULSAR = Path(r"F:\Pulsar_VSKAdapt")
sys.path.insert(0, str(PULSAR / "vsk" / "v2"))
import vsk_head_v2 as v2  # noqa: E402

schema = json.loads((KIG / "blender" / "params" / "schema.json").read_text(encoding="utf-8"))
params = {p["key"]: p for p in schema["params"]}

# flat key -> (v2 field or derived expression, blender target, transform/note)
MAP = {
    "base.size_tier": ("size.tier / size.mode（派生）", "仅 sizing：档位→s（非 custom 时取 tiers 表）", "v2 mode=scale/wearer 时转 custom"),
    "base.scale_step": ("size.step", "仅 sizing：custom 档向上取整步长", ""),
    "base.face_width_mm": ("size.scale（派生）", "仅 sizing：手动需求下限（宽）", "v2 mode=scale 时 =236.9×scale；⚠ 0.0001 步长被夹到 0.01"),
    "base.head_depth_mm": ("—（派生）", "仅 sizing：手动需求下限（深）", "v2 无对应手动字段"),
    "base.face_height_mm": ("—（派生）", "仅 sizing：手动需求下限（高）", "v2 无对应手动字段"),
    "fit.head_circumference_mm": ("size.wearer.head_circumference_mm", "仅 sizing：推导需求下限", ""),
    "fit.head_width_mm": ("size.wearer.head_width_mm", "仅 sizing：推导需求下限", ""),
    "fit.head_height_mm": ("size.wearer.head_height_mm", "仅 sizing：推导需求下限", ""),
    "fit.pad_side_mm": ("size.wearer.pad_side_mm", "仅 sizing：推导需求下限", ""),
    "fit.pad_top_mm": ("size.wearer.pad_top_mm", "仅 sizing：推导需求下限", ""),
    "fit.pad_back_mm": ("size.wearer.pad_back_mm", "仅 sizing：推导需求下限", ""),
    "base.chin_gap_mm": ("size.wearer.chin_gap_mm", "仅 sizing：推导需求下限", ""),
    "structure.face_clearance_mm": ("size.wearer.face_clearance_mm", "仅 sizing：推导需求下限", ""),
    "fit.shoulder_width_mm": ("⚠ 无", "仅 derived.shoulder_ratio 报告", "v2 无此字段，转换后肩宽比丢失"),
    "fit.wig_mm": ("⚠ 无", "仅 derived.shoulder_ratio 报告", "v2 无此字段"),
    "fit.ipd_mm": ("size.wearer.ipd_mm", "仅 sizing：derived.view_spacing_mm 的 ipd 回退", "再经 4.4.3 写入视孔间距"),
    "face.slide": ("face.slide", "头壳/头壳低面封闭 · 捏脸 · `滑移脸型`", ""),
    "face.eye_close": ("expression.eye_close", "… · 捏脸 · `睁眼大小`", ">0.5 时渲染隐藏眼白/眼珠"),
    "face.cheek": ("face.cheek", "… · 捏脸 · `腮帮子`", ""),
    "face.lower_length_mm": ("face.lower_length_mm", "… · 捏脸 · `下半脸拉长`", "参考空间 mm，随 s"),
    "face.lower_recede_mm": ("face.lower_recede_mm", "… · 捏脸 · `下半脸后收`", ""),
    "face.jaw_width_mm": ("face.jaw_width_mm", "… · 捏脸 · `下颌宽度`", ""),
    "face.mouth_open": ("expression.mouth_open", "… · 捏脸 · `张嘴大小`", ""),
    "eye.offset_x_mm": ("派生（eye.inner_dx/outer_dx 解算）", "… · VSK_五官 · `眼孔X位移`", "v2 经 8×8 雅可比求解；眼角 socket 归中性"),
    "eye.offset_z_mm": ("派生（inner_dz/outer_dz 解算）", "… · VSK_五官 · `眼孔Z位移`", ""),
    "eye.width_scale": ("派生（特征点解算）", "… · VSK_五官 · `眼孔宽倍率`", "中性 1.0"),
    "eye.height_scale": ("eye.opening_mm → 1+Δ/32.909", "… · VSK_五官 · `眼孔高倍率`", "ENV: EYE_OPEN0=32.909"),
    "eye.tilt_deg": ("派生（特征点解算）", "… · VSK_五官 · `眼孔倾斜角`", ""),
    "eye.outer_corner_z_mm": ("派生（to_legacy 固定 0）", "… · VSK_五官 · `外眼角Z位移`", "v2 不用该自由度，恒 0"),
    "eye.inner_corner_z_mm": ("派生（固定 0）", "… · VSK_五官 · `内眼角Z位移`", ""),
    "eye.outer_corner_x_mm": ("派生（固定 0）", "… · VSK_五官 · `外眼角X外延`", ""),
    "eye.upper_lid_arc_mm": ("派生（特征点解算）", "… · VSK_五官 · `上眼睑弧度`", ""),
    "eye.lower_lid_arc_mm": ("派生（特征点解算）", "… · VSK_五官 · `下眼睑弧度`", ""),
    "eye.upper_peak_shift_mm": ("派生（特征点解算）", "… · VSK_五官 · `上眼睑峰位`", ""),
    "eye.lower_peak_shift_mm": ("派生（特征点解算）", "… · VSK_五官 · `下眼睑峰位`", ""),
    "eye.inner_corner_x_mm": ("派生（固定 0）", "… · VSK_五官 · `内眼角X位移`", ""),
    "eye.outer_sharp": ("eye.outer_sharp", "… · VSK_五官 · `外眼角锐度`", "包络 ≤0.9"),
    "eye.inner_sharp": ("eye.inner_sharp", "… · VSK_五官 · `内眼角锐度`", "包络 ≤0.55"),
    "nose.tip_height_mm": ("nose.height_mm", "… · VSK_五官 · `鼻尖高度`", ""),
    "nose.tip_protrusion_mm": ("nose.protrusion_mm", "… · VSK_五官 · `鼻尖突出`", ""),
    "mouth.width_scale": ("mouth.width_mm → 1+Δ/24.7", "… · VSK_五官 · `嘴宽倍率`", "中性嘴宽 24.7 mm"),
    "mouth.smile_deg": ("mouth.smile_deg", "… · VSK_五官 · `嘴角上扬角`", ""),
    "mouth.offset_z_mm": ("mouth.dz_mm", "… · VSK_五官 · `嘴Z位移`", "Socket_19 补丁"),
    "view.spacing_mm": ("parts.view_slit_spacing_mm", "视孔 · VSK_等比缩放 · `视孔目标间距 mm`", "absolute mm，不随 s"),
    "view.auto_fit": ("派生（parts.view_slit_dz_mm == \"auto\"）", "视孔对象 location.z 的算法开关（`apply.fit_view_slit`）", "auto 时忽略 view.offset_z_mm"),
    "view.offset_z_mm": ("parts.view_slit_dz_mm（数值）", "视孔对象 location.z（真实 mm，±10 夹取）", "manual 模式"),
    "ears.offset_z_mm": ("parts.ear_dz_mm", "耳朵 · VSK_耳朵变换 · `平移(m)`", "世界语义：绕枢轴换算成局部值"),
    "ears.tilt_deg": ("parts.ear_tilt_deg", "耳朵 · VSK_耳朵变换 · `旋转欧拉(rad)`", "正 = 外撇"),
    "structure.wall_thickness_mm": ("build.wall_mm", "头壳 · 实体化 `thickness` = mm/1000", "真实 mm，不随 s"),
    "structure.split_position": ("build.split", "前壳配置 · `前后基准值`", ""),
    "structure.lock_type": ("build.lock_type", "前壳配置 · `锁类型`（Int）", ""),
    "structure.lock_offset_mm": ("build.lock_offset_mm", "前壳配置 · `锁深度位移` = mm/10", "节点侧厘米语义"),
    "structure.back_fillet": ("build.back_fillet", "后壳配置 · `圆角位置`", ""),
    "structure.drain_holes": ("build.drain_holes", "后壳打洞 · VSK_孔数 · `孔数`（Int 0–29）", "按 vsk_hole_rank"),
    "structure.remesh_mm": ("build.remesh_mm", "视孔 · 重构网格 `voxel_size` = mm/1000", "真实 mm"),
    "text.front": ("build.text_front", "前壳配置 · `前壳文字`", "≤24 字符"),
    "text.back": ("build.text_back", "后壳配置 · `后壳文字`", "≤24 字符"),
    "text.eyeline": ("build.text_eyeline", "眼线配置 · `眼线文字`", "≤24 字符"),
    "text.eyeline_engrave": ("build.engrave_eyeline", "眼线配置 · `是否刻字`", ""),
    "lashes.style": ("parts.lash_style", "睫毛 · `睫毛类型`（Int 0–15）", "3–15 = 眼线 1–13"),
    "output.views": ("output.views", "构建脚本 · `render.render_views`", "front/three_quarter/side/back；job 级"),
    "output.render_px": ("output.render_px", "构建脚本 · 渲染尺寸", "正方形 256–2048；job 级"),
    "output.export_formats": ("output.formats", "构建脚本 · `export.export_parts`", "glb/stl；job 级"),
    "output.parts": ("output.parts", "构建脚本 · 导出部件", "front_shell/back_shell/eyeline；job 级"),
}

V2_ONLY = [
    ("size.mode", "tier 直接用档位；scale 生成 custom + 精确宽度；wearer 用佩戴者推导", "当前 flat 侧无 mode 字段，转换后信息折叠为 base.size_tier / base.scale_step / base.face_width_mm"),
    ("size.scale", "→ base.face_width_mm = 236.9 × scale（custom 档）", "⚠ 精度缺陷见 §2.7：预计 s 等于给定值，实际被 0.01 网格取整"),
    ("eye.inner_dx_mm / inner_dz_mm / outer_dx_mm / outer_dz_mm", "→ 8 个眼 socket 的线性解（雅可比）", "信息在 flat 侧被拆成 12 个 socket，不可逐字段回读"),
    ("eye.upper_lid_mm / lower_lid_mm / upper_peak_mm / lower_peak_mm", "→ 上/下眼睑弧度、上/下峰位 socket", "同上"),
    ("id / label / notes / provenance", "元数据，不进入 flat params", "可随任务 note 保存；当前 build_shell 忽略"),
]

lines = []
lines.append("### 7.2 flat 参数 → v2 字段 → Blender 目标")
lines.append("")
lines.append("| flat key | 类型 / 单位 | 随 s | v2 字段（或派生） | Blender 写入目标 | 换算 / 备注 |")
lines.append("| --- | --- | --- | --- | --- | --- |")
for key, p in params.items():
    v2f, target, note = MAP[key]
    typ = p["type"]
    unit = p.get("unit") or ""
    if p["type"] in ("float", "int"):
        rng = f"[{p.get('min')}, {p.get('max')}]"
        typ = f"{typ} {unit}".strip() + f" {rng}"
    elif p["type"] in ("enum", "multi"):
        typ = f"{typ} {p.get('options')}"
    elif p["type"] == "string":
        typ = f"string ≤{p.get('max_length')}"
    s = "是" if p.get("scales_with_shell") else ("—" if p["group"] in ("fit", "output") else "否")
    target = target.replace("头壳/头壳低面封闭 · ", "头壳+低面 · ")
    lines.append(f"| `{key}` | {typ} | {s} | {v2f} | {target} | {note} |")
lines.append("")
lines.append("### 7.3 v2 独有字段的去向")
lines.append("")
lines.append("| v2 字段 | 去向 | 说明 |")
lines.append("| --- | --- | --- |")
for k, t, n in V2_ONLY:
    lines.append(f"| `{k}` | {t} | {n} |")
lines.append("")
lines.append(f"（生成：`python docs/spec-drafts/gen_mapping.py`；flat 参数 {len(params)} 个，v2 FIELDS {len(v2.FIELDS)} 个）")

out = KIG / "docs" / "spec-drafts" / "gen" / "mapping.md"
out.write_text("\n".join(lines), encoding="utf-8")
print(f"wrote {out} ({len(lines)} lines, flat={len(params)}, v2={len(v2.FIELDS)})")
