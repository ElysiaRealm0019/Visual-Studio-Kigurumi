"""Extended audit for the vsk-head v2 <-> KiguBench flat contract (draft §2 evidence).

Complements check_v2_flat.py (Lead's baseline) with the measurements quoted in
docs/spec-drafts/02-v2-standard.md. Writes a UTF-8 report next to itself.

    python -X utf8 docs/spec-drafts/audit_v2_extra.py

Requires numpy (system Python 3.14 is fine). Read-only: no source file is written.
"""
import json
import math
import sys
from pathlib import Path

KIG = Path(r"F:\KiguBench")
PULSAR = Path(r"F:\Pulsar_VSKAdapt")
sys.path.insert(0, str(KIG / "blender" / "shell_builder"))
sys.path.insert(0, str(PULSAR / "vsk" / "v2"))

import numpy as np  # noqa: E402
import sizing  # noqa: E402
import vsk_head_v2 as v2  # noqa: E402

SCHEMA = sizing.load_schema(KIG / "blender" / "params" / "schema.json")
FLAT = {p["key"]: p for p in SCHEMA["params"]}
OUT = []
E = []


def h(title):
    E.append("")
    E.append("=" * 78)
    E.append(f"## {title}")
    E.append("=" * 78)


def p(*args):
    E.append(" ".join(str(a) for a in args))


def norm(doc):
    return v2.normalize(doc)


def resolve_flat(flat):
    clean, warns = sizing.validate(SCHEMA, flat)
    return clean, sizing.resolve(SCHEMA, clean), warns


# ---------------------------------------------------------------- A. counts
h("A. 计数与字段覆盖")
p("v2.FIELDS:", len(v2.FIELDS), "| flat params:", len(SCHEMA["params"]),
  "| DIRECT:", len(v2.DIRECT), "| TIERS:", v2.TIERS)
groups = {}
for k in v2.FIELDS:
    groups.setdefault(k.split(".")[0], []).append(k)
p("v2 分组:", {g: len(v) for g, v in groups.items()})
p("DIRECT 目标是否都在 flat schema 中:",
  all(t in FLAT for t in v2.DIRECT.values()),
  "| DIRECT 目标是否有重复:", len(set(v2.DIRECT.values())) != len(v2.DIRECT))
uncovered = [k for k in FLAT if k not in set(v2.DIRECT.values())]
p("flat 中无 v2 直连的键 (%d):" % len(uncovered), uncovered)
v2_indirect = [k for k in v2.FIELDS if k not in v2.DIRECT]
p("v2 中非 1:1 字段 (%d):" % len(v2_indirect), v2_indirect)
d, w = norm({})
flat = v2.to_legacy(d)
p("to_legacy(默认) 输出键数:", len(flat))
p("from_legacy(flat 默认) 输出键数:", len(v2.from_legacy(sizing.defaults(SCHEMA))))
p("normalize(空文档) 输出键数:", len(d), "| warnings:", w)
p("v2 顶层组 (flatten 后):", sorted({k.split('.')[0] for k in d}))

# ---------------------------------------------------------------- B. envelope
h("B. vsk/data/envelope.json 与 FIELDS 范围一致性")
env = json.loads((PULSAR / "vsk" / "data" / "envelope.json").read_text(encoding="utf-8"))
p("envelope keys:", len(env))
mismatch, missing = {}, []
for k, (lo, hi) in env.items():
    if k not in v2.FIELDS:
        missing.append(k)
    elif [v2.FIELDS[k][1], v2.FIELDS[k][2]] != [lo, hi]:
        mismatch[k] = {"envelope": [lo, hi], "FIELDS": [v2.FIELDS[k][1], v2.FIELDS[k][2]]}
p("envelope 中不在 FIELDS 的键:", missing)
p("范围不一致:", mismatch)
shape_keys = [k for k in v2.FIELDS if k.split(".")[0] in ("face", "eye", "nose", "mouth")]
p("shape 字段:", len(shape_keys), "| envelope 覆盖:", len(env),
  "| 差值:", sorted(set(shape_keys) - set(env)))
p("envelope.py HARD 初始搜索界 (来自 flat 旧范围) 见 _work/envelope.py:10-14；"
  "二分 5 次后 round(2)，分辨率见 envelope.py:33-39")

# ---------------------------------------------------------------- C. schema artifact
h("C. 生成物 vsk-head.v2.schema.json 与当前 json_schema() 的一致性")
art = json.loads((PULSAR / "vsk" / "vsk-head.v2.schema.json").read_text(encoding="utf-8"))
gen = v2.json_schema()
p("artifact 与 gen 完全相等:", art == gen)
if art != gen:
    def walk(a, b, path=""):
        if type(a) is not type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
            E.append(f"  type diff at {path}: {type(a).__name__} vs {type(b).__name__}")
            return
        if isinstance(a, dict):
            for k in sorted(set(a) | set(b)):
                if k not in a or k not in b:
                    E.append(f"  key diff at {path}/{k}: only in {'gen' if k in b else 'artifact'}")
                else:
                    walk(a[k], b[k], f"{path}/{k}")
        elif isinstance(a, list):
            if a != b:
                E.append(f"  list diff at {path}: {a} vs {b}")
        elif a != b:
            E.append(f"  value diff at {path}: {a!r} vs {b!r}")
    walk(art, gen)


def leaves(node, prefix=""):
    out = []
    for k, v in node.get("properties", {}).items():
        if k in ("format", "version", "id", "label", "notes", "provenance"):
            continue
        path = f"{prefix}{k}"
        if "properties" in v:
            out += leaves(v, path + ".")
        else:
            out.append(path)
    return out


art_leaves = leaves(art)
p("artifact 叶子(含 format 元数据排除后):", len(art_leaves), "| FIELDS:", len(v2.FIELDS),
  "| 差集:", sorted(set(art_leaves) ^ set(v2.FIELDS)))


def jtype(node):
    if "oneOf" in node:
        return "oneOf"
    return node.get("type")


type_diffs = []
for path in v2.FIELDS:
    node = gen
    for part in path.split("."):
        node = node["properties"][part]
    type_diffs.append((path, jtype(node)))
p("json_schema 类型分布:", {str(t): sum(1 for _, x in type_diffs if str(x) == str(t))
                           for _, t in type_diffs})
int_lax = [(k2, FLAT[k1]["type"], t) for k2, t in type_diffs
           if (k1 := v2.DIRECT.get(k2)) and FLAT[k1]["type"] == "int" and t != "integer"]
p("flat 为 int 但生成的 JSON Schema 不是 integer 的 v2 字段:", int_lax)

# ---------------------------------------------------------------- D. size modes
h("D. size 三模式与 s 推导")
p("REF (flat schema reference_mm):", SCHEMA["reference_mm"])
p("TIERS:", v2.TIERS, "| scale_range:", SCHEMA["scale_range"])


def s_from_flat(flat, label=""):
    clean, derived, warns = resolve_flat(flat)
    return derived, clean, warns


# D1 tier
for tier in ("lite", "standard", "extra"):
    d, _ = norm({"size": {"mode": "tier", "tier": tier}})
    fl = v2.to_legacy(d)
    der, _, warns = s_from_flat(fl)
    p(f"mode=tier tier={tier}: flat size_tier={fl['base.size_tier']} s={der['s']} "
      f"actual_mm={der['actual_mm']} s_req={der['s_req']} warns={warns}")

# D2 scale sweep
h("D2. mode=scale 精确性（base.scale_step 被 flat schema 夹到 0.01；s<1 还会被 required 回退吃掉）")
p("to_legacy 写入 base.scale_step=0.0001 (vsk_head_v2.py:240)，flat schema min=0.01 -> validate 夹取")
sweep = [0.85, 0.92, 0.99, 1.0, 1.0001, 1.0137, 1.0376, 1.05, 1.0876, 1.1234, 1.2967, 1.30]
errs_up, errs_down = [], []
for s in sweep:
    d, _ = norm({"size": {"mode": "scale", "scale": s}})
    fl = v2.to_legacy(d)
    der, clean, warns = s_from_flat(fl)
    err = der["s"] - s
    (errs_up if s >= 1.0 else errs_down).append(abs(err))
    p(f"  want s={s:<7} -> flat width={fl['base.face_width_mm']:<10} step={fl['base.scale_step']} "
      f"req={der['required_mm']} -> validated step={clean['base.scale_step']} s={der['s']:<7} "
      f"err={err:+.4f} warn={warns}")
p("s>=1.0 的最大误差:", round(max(errs_up), 4), "（ceil 到 0.01：s=1.0001 -> 1.01，误差 0.0099 = 上界）")
p("s<1.0 的最大误差:", round(max(errs_down), 4), "（s 被 resolve 抬回 1.0）")
p("s<1.0 原因: to_legacy 只写 base.face_width_mm、把 base.head_depth_mm/base.face_height_mm 置 None "
  "(vsk_head_v2.py:241-243)；sizing.resolve 对 None 的手动下限回退 REF "
  "(sizing.py:153-155)，于是 s_req=max(s,1.0,1.0)=1.0 (sizing.py:157-158)")
d, _ = norm({"size": {"mode": "scale", "scale": 0.85}})
fl = v2.to_legacy(d)
p("mode=scale 0.85 的 flat 关键键:", {k: fl[k] for k in
                                       ("base.size_tier", "base.scale_step", "base.face_width_mm",
                                        "base.head_depth_mm", "base.face_height_mm")})
p("旧文档 docs/vsk-head-v2.md:78 声称「保证 s 完全等于给定值」——实测不成立 ⚠️")

# D3 wearer worked example
h("D3. mode=wearer 算例（含 Ramanujan 椭圆周长反解裸头深）")
wearer = {"mode": "wearer", "wearer": {
    "head_circumference_mm": 640, "head_width_mm": 180, "head_height_mm": 235,
    "ipd_mm": 70, "pad_side_mm": 30, "pad_top_mm": 35, "pad_back_mm": 25,
    "chin_gap_mm": 10, "face_clearance_mm": 8}}
p("v2 wearer 输入:", json.dumps(wearer, ensure_ascii=False))
depth_bare = sizing.head_depth_from_circumference(640, 180)
p("head_depth_from_circumference(640,180) =", round(depth_bare, 4), "mm")
wall = 2.62
req = (180 + 30 * 2 + wall * 2, depth_bare + 25 + wall + 8, 235 + 35 + wall + 10)
p("required =", [round(x, 3) for x in req])
p("s_req = max(required/REF) =",
  round(max(r / b for r, b in zip(req, (236.9, 243.3, 284.7))), 6))
d, _ = norm({"size": wearer})
fl = v2.to_legacy(d)
der, clean, warns = s_from_flat(fl)
p("-> flat: size_tier=%s step=%s circ=%s w=%s h=%s ipd=%s" % (
    fl["base.size_tier"], fl["base.scale_step"], fl["fit.head_circumference_mm"],
    fl["fit.head_width_mm"], fl["fit.head_height_mm"], fl["fit.ipd_mm"]))
p("-> derived:", json.dumps({k: der[k] for k in
                             ("s", "s_req", "tier", "step", "required_mm", "actual_mm",
                              "meets", "recommended_tier", "tightest_axis", "view_spacing_mm",
                              "view_spacing_source")}, ensure_ascii=False))
p("warnings:", warns)
# D3b step effect
d, _ = norm({"size": {"mode": "wearer", "step": 0.05, "wearer": wearer["wearer"]}})
der2, _, _ = s_from_flat(v2.to_legacy(d))
p("同 wearer step=0.05 -> s =", der2["s"], "（ceil(s_req/0.05)*0.05）")
# D3c wearer incomplete
d, _ = norm({"size": {"mode": "wearer", "wearer": {"head_width_mm": 180}}})
der3, _, warns3 = s_from_flat(v2.to_legacy(d))
p("wearer 仅填头宽（不完整）: mode 仍通过 normalize，s =", der3["s"],
  "notes:", der3["notes"], "warn:", warns3)

# ---------------------------------------------------------------- E. view spacing
h("E. view_slit_spacing 三级回退与 FIELDS 描述不符")
cases = [
    ("default", {}),
    ("explicit 64", {"parts": {"view_slit_spacing_mm": 64}}),
    ("wearer ipd=70", {"size": {"mode": "wearer", "wearer": {"head_circumference_mm": 640,
                                                             "head_width_mm": 180, "head_height_mm": 235,
                                                             "ipd_mm": 70}}}),
    ("explicit 64 + wearer ipd", {"size": {"mode": "wearer", "wearer": {
        "head_circumference_mm": 640, "head_width_mm": 180, "head_height_mm": 235, "ipd_mm": 70}},
        "parts": {"view_slit_spacing_mm": 64}}),
]
for label, doc in cases:
    d, _ = norm(doc)
    fl = v2.to_legacy(d)
    der, _, _ = s_from_flat(fl)
    p(f"  {label:28} -> to_legacy view.spacing_mm={fl['view.spacing_mm']!r:6} "
      f"ipd={fl['fit.ipd_mm']!r:6} -> spacing={der['view_spacing_mm']} source={der['view_spacing_source']}")
p("FIELDS 描述:", repr(v2.FIELDS["parts.view_slit_spacing_mm"][4]))
p("sizing.DEFAULT_VIEW_SPACING_MM =", sizing.DEFAULT_VIEW_SPACING_MM, "(sizing.py:14)")
p("回退实现 sizing.py:174-180；flat schema view.spacing_mm 描述："
  + repr(FLAT["view.spacing_mm"]["description"]))

# ---------------------------------------------------------------- F. shoulder/wig
h("F. shoulder_width / wig 在 v2 中无对应：信息丢失")
legacy_defaults = sizing.defaults(SCHEMA)
legacy_defaults["fit.shoulder_width_mm"] = 420
legacy_defaults["fit.wig_mm"] = 30
der, clean, warns = s_from_flat(legacy_defaults)
p("flat(带肩宽/假发) derived shoulder_ratio:", der.get("shoulder_ratio"),
  "| actual_mm[0]:", der["actual_mm"][0])
v2doc = v2.from_legacy(legacy_defaults)
back = v2.to_legacy(v2.normalize(v2.document(v2doc))[0])
der2, clean2, _ = s_from_flat(back)
p("flat -> v2 -> flat: shoulder_width_mm 是否还出现:", "fit.shoulder_width_mm" in back,
  "| wig_mm:", back.get("fit.wig_mm"), "| shoulder_ratio:", der2.get("shoulder_ratio"))
p("v2 FIELDS 中含 shoulder/wig 的键:",
  [k for k in v2.FIELDS if "shoulder" in k or "wig" in k])
p("sizing.resolve 肩宽比公式: shoulder / (actual[0] + wig*2) (sizing.py:199-202)")

# ---------------------------------------------------------------- G. range conflicts
h("G. flat 合法值 -> v2 包络夹取 -> 回写 flat 的实际损失")
pairs = [(k2, k1) for k2, k1 in v2.DIRECT.items()
         if k2 in v2.FIELDS and v2.FIELDS[k2][1] is not None
         and FLAT[k1].get("min") is not None]
rows = []
for k2, k1 in pairs:
    lo2, hi2 = v2.FIELDS[k2][1], v2.FIELDS[k2][2]
    flo, fhi = FLAT[k1]["min"], FLAT[k1]["max"]
    if abs(flo - lo2) < 1e-9 and abs(fhi - hi2) < 1e-9:
        continue
    rows.append((k1, k2, flo, fhi, lo2, hi2))
for k1, k2, flo, fhi, lo2, hi2 in rows:
    vals = []
    for val in (flo, fhi):
        fl = dict(legacy_defaults)
        fl[k1] = val
        v2d = v2.from_legacy(fl)
        v2n, wn = v2.normalize(v2.document(v2d))
        back = v2.to_legacy(v2n)
        vals.append((val, round(float(v2d[k2]), 4), round(float(v2n[k2]), 4),
                     round(float(back[k1]), 4), wn))
    p(f"  {k1:26} flat=[{flo},{fhi}] v2=[{lo2},{hi2}]")
    for val, raw, clamped, backval, wn in vals:
        p(f"      flat {val:<8} -> from_legacy {raw:<9} -> normalize {clamped:<9} "
          f"-> to_legacy {backval:<9} warn={wn}")
# mouth width_scale <-> mouth.width_mm
p("mouth.width_scale <-> mouth.width_mm: 1 + Δ/24.7 (vsk_head_v2.py:246/281, MOUTH_W0=24.7:126)")
for ws in (0.6, 0.6105, 2.0):
    fl = dict(legacy_defaults)
    fl["mouth.width_scale"] = ws
    v2d = v2.from_legacy(fl)
    v2n, wn = v2.normalize(v2.document(v2d))
    back = v2.to_legacy(v2n)
    p(f"      flat mouth.width_scale {ws} -> v2 mouth.width_mm {round(v2d['mouth.width_mm'],4)} "
      f"-> normalize {v2n['mouth.width_mm']} -> flat {round(back['mouth.width_scale'],4)} warn={wn}")
# eye sockets legal flat -> v2 landmark clamp
for k1, val in (("eye.offset_x_mm", 20), ("eye.offset_z_mm", 20), ("eye.width_scale", 1.6),
                ("eye.height_scale", 1.6), ("eye.tilt_deg", 15)):
    fl = dict(legacy_defaults)
    fl[k1] = val
    v2d = v2.from_legacy(fl)
    v2n, wn = v2.normalize(v2.document(v2d))
    back = v2.to_legacy(v2n)
    changed = {k: (round(v2d[k], 3), v2n[k]) for k in v2.EYE_V2 if v2d[k] != v2n[k]}
    p(f"  flat {k1}={val} -> v2 landmarks clamp {changed} -> flat back {k1}="
      f"{round(back[k1], 3)} warn={wn}")

# ---------------------------------------------------------------- H. roundtrip
h("H. 往返误差实测")
# H1 samples
samples = sorted((PULSAR / "samples").glob("s*/*.vsk.json"))
bad = {}
for path in samples:
    doc = json.loads(path.read_text(encoding="utf-8"))
    d, w = norm(doc)
    fl = v2.to_legacy(d)
    back, w2 = norm(v2.document(v2.from_legacy(fl)))
    diffs = {k: (round(float(back[k]), 6), round(float(d[k]), 6)) for k in v2.FIELDS
             if isinstance(back[k], (int, float)) and not isinstance(back[k], bool)
             and isinstance(d[k], (int, float)) and not isinstance(d[k], bool)
             and abs(float(back[k]) - float(d[k])) > 1e-6}
    if diffs:
        bad[path.parent.name] = diffs
p("样例数:", len(samples), "| v2->flat->v2 数值差 >1e-6 的样例:", bad or "无")
# H2 samples: also flat-level doc equality through flat schema validate
bad2 = {}
for path in samples:
    doc = json.loads(path.read_text(encoding="utf-8"))
    d, _ = norm(doc)
    fl = v2.to_legacy(d)
    clean, _, warns = resolve_flat(fl)
    if warns:
        bad2[path.parent.name] = warns
p("样例 to_legacy 后 flat validate 警告:", bad2 or "无")
# H3 synthetic mid-envelope doc (every shape field, size.mode=scale 1.08 so size.scale is exercised)
syn = {}
for k, (dflt, lo, hi, unit, desc) in v2.FIELDS.items():
    if isinstance(dflt, bool) or unit in ("str", "list", "enum"):
        continue
    if lo is not None and hi is not None:
        syn[k] = round((lo + hi) / 2, 3)
    elif dflt is not None:
        syn[k] = dflt
syn["size.mode"] = "scale"
syn["size.scale"] = 1.08
syn = v2.nest(syn)
d, w = norm(syn)
fl = v2.to_legacy(d)
back, _ = norm(v2.document(v2.from_legacy(fl)))
diffs = {k: (round(float(back[k]), 6), round(float(d[k]), 6)) for k in v2.FIELDS
         if k != "size.step"  # mode=scale 会覆盖为 0.0001，见下
         and isinstance(back[k], (int, float)) and not isinstance(back[k], bool)
         and isinstance(d[k], (int, float)) and not isinstance(d[k], bool)
         and abs(float(back[k]) - float(d[k])) > 1e-6}
p("全字段取包络中点 + size.mode=scale 1.08 的合成文档: v2->flat->v2 差 >1e-6:", diffs or "无")
p("size.step: 除 mode=scale 外可往返；mode=scale 时 to_legacy 强制覆盖为 0.0001 "
  "(vsk_head_v2.py:239-240)，roundtrip 回到 0.01（原值 0.03）")
p("（眼部 3 位小数舍入 + 8 socket 线性求解，见 vsk_head_v2.py:250-258, 283-288）")
# H4 flat defaults roundtrip
defaults = sizing.defaults(SCHEMA)
flat2 = v2.to_legacy(v2.normalize(v2.document(v2.from_legacy(defaults)))[0])
changed = {k: (defaults[k], flat2.get(k)) for k in defaults if k in flat2 and flat2[k] != defaults[k]}
extra = sorted(set(flat2) - set(defaults))
dropped = sorted(set(defaults) - set(flat2))
p("flat 默认 -> v2 -> flat: 值变化:", changed, "| 新增键:", extra, "| 丢失键:", dropped)
# H5 id/label/provenance preserved by document()
d, _ = norm({"id": "x", "label": "y", "provenance": {"a": 1}, "face": {"slide": 0.5}})
doc = v2.document(d, id="x", label="y", provenance={"a": 1})
p("document() 保留 meta:", {k: doc.get(k) for k in ("id", "label", "provenance")})
p("shape_delta 只留非默认:", v2.shape_delta(d))

# ---------------------------------------------------------------- I. normalize
h("I. normalize 行为逐项实测（返回 flat v2 dict + warnings，只对 3 处抛错）")


def tryn(label, doc):
    try:
        out, warns = norm(doc)
        p(f"  {label}: OK warnings={warns}")
        return out
    except Exception as exc:
        p(f"  {label}: RAISE {type(exc).__name__}: {exc}")
        return None


tryn("format 错误", {"format": "vsk-head", "version": 1})
tryn("format 缺失/version 缺失", {})
o = tryn("size.mode 非法", {"size": {"mode": "huge"}})
tryn("size.tier 非法 (mode=tier)", {"size": {"mode": "tier", "tier": "xl"}})
tryn("size.tier 非法 (mode=scale)", {"size": {"mode": "scale", "tier": "xl"}})
o = tryn("超包络夹取", {"face": {"slide": 9}})
p("    -> face.slide:", o["face.slide"])
o = tryn("null 覆盖非空默认", {"build": {"wall_mm": None}})
p("    -> build.wall_mm:", o["build.wall_mm"], "（normalize 将显式 null 原样保存，不回填默认）")
o = tryn("bool 写入数值字段", {"build": {"split": True}})
p("    -> build.split:", o["build.split"], type(o["build.split"]).__name__)
o = tryn("字符串写入数值字段", {"face": {"cheek": "0.5"}})
p("    -> face.cheek:", o["face.cheek"], type(o["face.cheek"]).__name__)
o = tryn("lock_type 任意值", {"build": {"lock_type": "spoon"}})
p("    -> build.lock_type:", o["build.lock_type"])
o = tryn("output.parts 非法选项", {"output": {"parts": ["nose"]}})
p("    -> output.parts:", o["output.parts"])
o = tryn("unknown key", {"facee": {"slide": 1}, "size": {"mode": "tier"}, "foo": 1})
p("    -> 输出中是否保留未知键:", any("facee" in k or k == "foo" for k in o))
o = tryn("provenance 任意嵌套", {"provenance": {"anything": {"deep": 1}}})
p("    -> 输出中是否包含 provenance:", [k for k in o if k.startswith("provenance")])
o = tryn("lash_style 超范围", {"parts": {"lash_style": 99}})
p("    -> parts.lash_style:", o["parts.lash_style"], "（有 lo/hi，数值夹取）")
o = tryn("view_slit_dz 数字超范围", {"parts": {"view_slit_dz_mm": 99}})
p("    -> parts.view_slit_dz_mm:", o["parts.view_slit_dz_mm"])

# ---------------------------------------------------------------- J. API requirements
h("J. to_legacy / from_legacy 调用前置条件与模式推断")
try:
    v2.to_legacy({"size.mode": "tier"})
except Exception as exc:
    p("to_legacy 传入未 normalize 的不完整 dict:", type(exc).__name__, str(exc)[:60])
fl = sizing.defaults(SCHEMA)
v2d = v2.from_legacy(fl)
p("flat 默认 -> v2: size.mode=", v2d["size.mode"], "size.tier=", v2d["size.tier"])
fl2 = dict(fl)
fl2.update({"base.size_tier": "custom", "fit.head_circumference_mm": 640,
            "fit.head_width_mm": 180, "fit.head_height_mm": 235})
v2d = v2.from_legacy(fl2)
p("flat custom + 三项 fit 齐全 -> v2: mode=", v2d["size.mode"])
fl3 = dict(fl)
fl3.update({"base.size_tier": "custom", "base.face_width_mm": 245.8074,
            "base.scale_step": 0.0001})
v2d = v2.from_legacy(fl3)
p("flat custom + 仅 face_width + step 0.0001 -> v2: mode=", v2d["size.mode"],
  "scale=", v2d["size.scale"])
fl4 = dict(fl)
fl4.update({"base.size_tier": "custom", "base.face_width_mm": 245.8074,
            "base.scale_step": 0.01})  # 已被 validate 夹取后的真实快照
v2d = v2.from_legacy(fl4)
p("flat custom + 仅 face_width + step 0.01（经 validate 的真实快照）-> v2: mode=",
  v2d["size.mode"], "scale=", v2d["size.scale"])
p("from_legacy 对缺失 flat 键的默认: eye/mouth -> _neutral_legacy, 其余 -> FIELDS 默认 "
  "(vsk_head_v2.py:264-265)")

# ---------------------------------------------------------------- K. eye solver detail
h("K. 眼部 8 socket 雅可比求解细节")
A = v2._A_SOLVE
p("_A_SOLVE 形状:", A.shape, "| 条件数:", round(float(np.linalg.cond(A)), 4))
p("EYE_SOCKETS_SOLVE:", v2.EYE_SOCKETS_SOLVE)
p("EYE_V2:", v2.EYE_V2)
p("MOUTH_W0:", v2.MOUTH_W0, "| EYE_OPEN0:", v2.EYE_OPEN0)
p("_H_CORNERS (眼孔高倍率附带眼角位移):", v2._H_CORNERS.tolist(),
  "-> 1 单位 height_scale 额外抬内/外眼角 (mm): Ix,Iz,Ox,Oz")
p("上/下眼睑在 v2 中按实测斜率归一: 0.859 / 0.853 (vsk_head_v2.py:146-148)")
hs = 0.5
d, _ = norm({"eye": {"opening_mm": 5.0}})
sp = v2.to_legacy(d)
p("eye.opening_mm=5.0 -> eye.height_scale =", sp["eye.height_scale"],
  "(= 1 + 5/32.909 = %s)" % (1 + 5.0 / v2.EYE_OPEN0))
# verify landmark solve: choose v2 landmarks, check to_legacy -> from_legacy returns them
d, _ = norm({"eye": {"inner_dx_mm": 2.5, "inner_dz_mm": 1.5, "outer_dx_mm": -1.0,
                     "outer_dz_mm": 2.0, "opening_mm": 3.0, "upper_lid_mm": -4.0,
                     "lower_lid_mm": 2.0, "upper_peak_mm": 1.0, "lower_peak_mm": -1.5,
                     "outer_sharp": 0.4, "inner_sharp": 0.2}})
sp = v2.to_legacy(d)
got = v2.from_legacy(sp)
p("眼部求解验证: 目标 -> to_legacy -> from_legacy:",
  {k: (round(float(got[k]), 4), round(float(d[k]), 4)) for k in v2.EYE_V2})

# ---------------------------------------------------------------- L. misc interface traps
h("L. 其它接口陷阱与常量核验")
# L1 view_slit_dz 非法字符串：normalize 放行、to_legacy 崩溃
o = tryn("parts.view_slit_dz_mm 非法字符串", {"parts": {"view_slit_dz_mm": "manual"}})
p("    -> 值:", o["parts.view_slit_dz_mm"])
try:
    flat = v2.to_legacy(o)
    p("    -> to_legacy OK:", flat["view.auto_fit"], flat["view.offset_z_mm"])
except Exception as exc:
    p(f"    -> to_legacy RAISE {type(exc).__name__}: {exc}")
p("    （vsk_head_v2.py:247-249 只区分 =='auto' 与 float()，normalize 对字符串不做类型检查）")
# L2 把扁平点号 dict 传给 normalize
o = tryn("扁平点号 dict 传给 normalize", {"face.slide": 0.5})
p("    -> face.slide:", o["face.slide"], "（_get 要求嵌套 dict，vsk_head_v2.py:163-169）")
# L3 结构类型错误静默回退
o = tryn("face 不是 dict", {"face": 5})
p("    -> face.slide:", o["face.slide"], "（结构错误报 unknown key，回退默认）")
# L4 version 错误
tryn("format 缺失但 version=3", {"version": 3})
# L5 to_legacy 输出键构成
d, _ = norm({})
fl = v2.to_legacy(d)
cat = {"DIRECT": len(v2.DIRECT),
       "额外(尺寸/眼/嘴/视孔)": len(set(fl) - set(v2.DIRECT.values()))}
p("to_legacy 输出键数:", len(fl), "=", cat, "-> 合计", sum(cat.values()))
p("额外键:", sorted(set(fl) - set(v2.DIRECT.values())))
# L6 DIRECT 数值字段的 flat scales_with_shell 分布（供 2.3 表「是否随 s」判定）
yes, no = [], []
for k2, k1 in v2.DIRECT.items():
    fp = FLAT[k1]
    if fp["type"] not in ("float", "int"):
        continue
    (yes if fp.get("scales_with_shell") else no).append(k2)
p("DIRECT 数值字段 scales_with_shell=true (%d):" % len(yes), sorted(yes))
p("DIRECT 数值字段 scales_with_shell=false (%d):" % len(no), sorted(no))
p("无 DIRECT 的数值字段（按语义判定）: eye 8 landmarks + eye.opening_mm + mouth.width_mm + size.*")
# L7 常量与雅可比实测行
jac = json.loads((PULSAR / "vsk" / "v2" / "vsk_eye_jacobian.json").read_text(encoding="utf-8"))
hs_row = jac["J"]["eye.height_scale"]
p("EYE_OPEN0=32.909 vs 雅可比 eye.height_scale 上/下睑响应和 =",
  hs_row[4], "+", hs_row[5], "=", round(hs_row[4] + hs_row[5], 4))
p("MOUTH_W0=24.7 vs 雅可比 mouth.width_scale 的 mouth_w 响应 =",
  jac["J"]["mouth.width_scale"][8])
p("眼睑斜率归一 0.859/0.853: 雅可比上睑 0.8594、下睑 0.8533 (vsk_eye_jacobian.json:153-181)")
# L8 生成物中 enum 字段的 options 来源
p("FIELDS 自带 options 的 enum 只有 size.mode/size.tier（normalize 校验，vsk_head_v2.py:214-217）；"
  "lock_type/lash_style 的合法值来自 flat 枚举，v2 normalize 不校验")


report = "\n".join(E)
out_path = Path(__file__).with_suffix(".out.txt")
out_path.write_text(report, encoding="utf-8")
print(report.encode("ascii", "backslashreplace").decode("ascii"))
print("\n[written]", out_path, "lines:", len(E))
