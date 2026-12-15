"""Lead reconnaissance: verify the current vsk-head v2 <-> KiguBench flat contract.

Run with a Python that has numpy (system Python is fine):
    python docs/spec-drafts/check_v2_flat.py
"""
import json
import sys
from pathlib import Path

KIG = Path(r"F:\KiguBench")
PULSAR = Path(r"F:\Pulsar_VSKAdapt")
sys.path.insert(0, str(KIG / "blender" / "shell_builder"))
sys.path.insert(0, str(PULSAR / "vsk" / "v2"))

import numpy as np  # noqa: E402
import sizing  # noqa: E402
import vsk_head_v2 as v2  # noqa: E402

schema = sizing.load_schema(KIG / "blender" / "params" / "schema.json")
print("=== counts ===")
print("flat params:", len(schema["params"]))
print("v2 FIELDS:", len(v2.FIELDS))
flat_keys = [p["key"] for p in schema["params"]]
v2_keys = list(v2.FIELDS)
by_flat = {}
for k in v2_keys:
    fk = v2.DIRECT.get(k)
    if fk:
        by_flat[fk] = k
print("flat keys covered by DIRECT:", len(by_flat))
print("flat keys not in DIRECT:", [k for k in flat_keys if k not in by_flat])


def run(flat_params, label):
    clean, warns = sizing.validate(schema, flat_params)
    derived = sizing.resolve(schema, clean)
    print(f"\n=== {label} ===")
    print("warnings:", warns)
    print("derived s:", derived["s"], "s_req:", derived["s_req"], "required:", derived["required_mm"])
    print("notes:", derived["notes"])
    return clean, derived


print("\n=== v2: default standard ===")
d, w = v2.normalize({"format": "vsk-head", "version": 2})
flat = v2.to_legacy(d)
print("v2 warnings:", w)
print("legacy tier/step/width:", {k: flat.get(k) for k in ("base.size_tier", "base.scale_step", "base.face_width_mm")})
run(flat, "default standard -> flat")

print("\n=== v2: size.mode=scale 1.0376 (exactness test) ===")
d, w = v2.normalize({"format": "vsk-head", "version": 2, "size": {"mode": "scale", "scale": 1.0376}})
flat = v2.to_legacy(d)
print("legacy:", {k: flat.get(k) for k in ("base.size_tier", "base.scale_step", "base.face_width_mm")})
clean, derived = run(flat, "mode=scale 1.0376 -> flat")
print("EXACT?", derived["s"] == 1.0376, "got", derived["s"])

print("\n=== v2: size.mode=wearer example ===")
d, w = v2.normalize({"format": "vsk-head", "version": 2, "size": {"mode": "wearer", "wearer": {
    "head_circumference_mm": 640, "head_width_mm": 180, "head_height_mm": 235,
    "ipd_mm": 70, "pad_side_mm": 30, "pad_top_mm": 35, "pad_back_mm": 25,
    "chin_gap_mm": 10, "face_clearance_mm": 8}}})
flat = v2.to_legacy(d)
clean, derived = run(flat, "mode=wearer -> flat")
print("view spacing:", derived["view_spacing_mm"], derived["view_spacing_source"])
print("shoulder_ratio present:", "shoulder_ratio" in derived)

print("\n=== v2: view spacing default fallback ===")
d, w = v2.normalize({"format": "vsk-head", "version": 2})
flat = v2.to_legacy(d)
clean, derived = run(flat, "default view spacing")
print("v2 FIELDS desc:", v2.FIELDS["parts.view_slit_spacing_mm"][4], "| derived source:", derived["view_spacing_source"])

print("\n=== sample v2 files ===")
samples = sorted((PULSAR / "samples").glob("s*/*.vsk.json"))
print("found", len(samples), "sample v2 docs")
for p in samples[:3]:
    doc = json.loads(p.read_text(encoding="utf-8"))
    d2, w2 = v2.normalize(doc)
    flat = v2.to_legacy(d2)
    clean, derived = run(flat, f"sample {p.parent.name}")
    back, w3 = v2.normalize(v2.document(v2.from_legacy(flat)))
    diffs = {k: (back[k], d2[k]) for k in v2.FIELDS if isinstance(back[k], (int, float)) and isinstance(d2[k], (int, float)) and abs(float(back[k]) - float(d2[k])) > 1e-6}
    print("roundtrip v2->flat->v2 numeric diffs >1e-6:", diffs)

print("\n=== v2 -> flat -> v2 default roundtrip ===")
d, _ = v2.normalize({"format": "vsk-head", "version": 2})
flat = v2.to_legacy(d)
v2back = v2.from_legacy(flat)
diffs = {k: (v2back[k], d[k]) for k in v2.FIELDS if isinstance(v2back[k], (int, float)) and isinstance(d[k], (int, float)) and abs(float(v2back[k]) - float(d[k])) > 1e-9}
print("diffs:", diffs)

print("\n=== flat default -> v2 -> flat ===")
defaults = sizing.defaults(schema)
v2d = v2.from_legacy(defaults)
flat2 = v2.to_legacy(v2d)
clean, derived = run(flat2, "flat defaults -> v2 -> flat")
for k in flat_keys:
    if k in flat2 and flat2[k] != defaults[k]:
        print("changed:", k, defaults[k], "->", flat2[k])
diff_keys = [k for k in flat_keys if k in flat2 and flat2[k] != defaults.get(k)]
print("changed count:", len(diff_keys))

print("\n=== range conflicts (flat schema vs v2 envelope) ===")
for p in schema["params"]:
    k1 = p["key"]
    matches = [k2 for k2, fk in v2.DIRECT.items() if fk == k1]
    if not matches or not isinstance(p.get("min"), (int, float)):
        continue
    k2 = matches[0]
    lo2, hi2 = v2.FIELDS[k2][1], v2.FIELDS[k2][2]
    flat_same = abs(float(p["min"]) - float(lo2)) < 1e-9 and abs(float(p["max"]) - float(hi2)) < 1e-9
    print(
        f"{k1:36} flat [{p['min']}, {p['max']}]  v2 [{lo2}, {hi2}]"
        + ("" if flat_same else "   <-- differs")
    )
