"""Generate the §3 tables for the flat parameter registry (schema_version 1).

The tables are not typed by hand: they are derived from the single source of truth
`blender/params/schema.json` (+ the current presets directory) so they cannot drift from
the implementation.

Usage (仓库根目录，系统 Python 3.14 即可，无需 backend/.venv)：

    python docs/spec-drafts/gen_flat_table.py              # 写 gen/flat-tables.md
    python docs/spec-drafts/gen_flat_table.py --measure    # 再打印实测 validate/resolve 结果
    python docs/spec-drafts/gen_flat_table.py --probe      # 再打印 _coerce 容错用例

`--measure` / `--probe` 通过 importlib 按路径加载 `blender/shell_builder/sizing.py`
（纯 Python、无需 bpy），跑的就是构建链路与后端使用的同一份实现。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]          # F:\KiguBench
SCHEMA_PATH = ROOT / "blender" / "params" / "schema.json"
SIZING_PATH = ROOT / "blender" / "shell_builder" / "sizing.py"
PRESET_DIR = ROOT / "blender" / "params" / "presets"
OUT_DIR = ROOT / "docs" / "spec-drafts" / "gen"
OUT = OUT_DIR / "flat-tables.md"


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_sizing():
    spec = importlib.util.spec_from_file_location("flat_table_sizing", SIZING_PATH)
    if spec is None or spec.loader is None:  # pragma: no cover - defensive
        raise SystemExit(f"无法加载 {SIZING_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cell(value: Any) -> str:
    """Markdown table cell: escape pipes and line breaks."""
    if value is None:
        return "—"
    text = str(value).replace("|", "\\|").replace("\n", " ")
    return text if text else "—"


def code(value: Any) -> str:
    return f"`{cell(value)}`"


def fmt_default(p: dict[str, Any]) -> str:
    if "default" not in p:
        return "（无）"
    default = p["default"]
    if default is None:
        return "`null`"
    if isinstance(default, bool):
        return f"`{'true' if default else 'false'}`"
    if isinstance(default, (int, float)):
        return code(default)
    if isinstance(default, str):
        return code(json.dumps(default, ensure_ascii=False))
    if isinstance(default, list):
        return code("[" + ", ".join(json.dumps(v, ensure_ascii=False) for v in default) + "]")
    return code(default)


def fmt_range(p: dict[str, Any]) -> str:
    kind = p["type"]
    if kind in ("float", "int"):
        lo, hi = p.get("min"), p.get("max")
        if lo is None and hi is None:
            return "（无约束）"
        return f"{cell(lo)}–{cell(hi)}"
    if kind in ("enum", "multi"):
        options = p.get("options", [])
        # 连续整数选项（如睫毛 0–15）压缩成区间，其余逐个列出。
        if len(options) > 3 and all(isinstance(o, int) for o in options) and options == list(range(options[0], options[0] + len(options))):
            return f"`{options[0]}`–`{options[-1]}`（{len(options)} 项）"
        return " / ".join(code(o) for o in options) or "—"
    if kind == "bool":
        return "`true` / `false`"
    if kind == "string":
        limit = p.get("max_length")
        return f"≤{limit} 字符" if limit else "字符串"
    return "—"


def fmt_step(p: dict[str, Any]) -> str:
    return code(p["step"]) if "step" in p else "—"


def fmt_nullable(p: dict[str, Any]) -> str:
    return "是" if p.get("nullable") else "否"


def fmt_unit(p: dict[str, Any]) -> str:
    unit = p.get("unit")
    if unit is None:
        return "—"
    return code(unit) if unit else "（无量纲）"


def fmt_scales(p: dict[str, Any]) -> str:
    if "scales_with_shell" in p:
        return "是" if p["scales_with_shell"] else "否"
    return "（省略）"


def describe(p: dict[str, Any], limit: int = 96) -> str:
    text = p.get("description") or ""
    if len(text) > limit:
        text = text[: limit - 1] + "…"
    return cell(text)


def generate(schema: dict[str, Any]) -> str:
    params = schema["params"]
    groups = schema["groups"]
    by_group: dict[str, list[dict[str, Any]]] = {g["key"]: [] for g in groups}
    for p in params:
        by_group.setdefault(p["group"], []).append(p)

    lines: list[str] = []

    def p(text: str = "") -> None:
        lines.append(text)

    # ---- 分组表（§3.1）
    p("**表 3-1 参数分组（schema.json:17-78）**")
    p()
    p("| # | group | 中文 label | label_en | 参数数 | 本组 key 前缀 |")
    p("| ---: | --- | --- | --- | ---: | --- |")
    for index, group in enumerate(groups, start=1):
        members = by_group.get(group["key"], [])
        prefixes = sorted({member["key"].split(".", 1)[0] + "." for member in members})
        p(f"| {index} | `{group['key']}` | {cell(group['label'])} | {cell(group['label_en'])} | {len(members)} | "
          f"{' / '.join(f'`{prefix}`' for prefix in prefixes) or '—'} |")
    p()
    p(f"合计 **{len(groups)}** 个分组、**{len(params)}** 个参数。注意 `group` 是 UI 折叠分组的字段，"
      "不一定等于 key 前缀所在的语义域（例：`base.chin_gap_mm` 的 group 是 `fit`，schema.json:236-260）。")
    p()

    # ---- 类型/字段统计
    kinds: dict[str, int] = {}
    for item in params:
        kinds[item["type"]] = kinds.get(item["type"], 0) + 1
    nullable = [item["key"] for item in params if item.get("nullable")]
    readonly = [item["key"] for item in params if item.get("readonly")]
    no_scales = [item for item in params if "scales_with_shell" not in item]
    no_default = [item["key"] for item in params if "default" not in item]
    p("**表 3-2 注册表字段覆盖统计（由 schema.json 实时计算）**")
    p()
    p("| 统计项 | 值 |")
    p("| --- | --- |")
    p(f"| 参数总数 | {len(params)} |")
    p(f"| 类型分布 | " + "、".join(f"`{kind}` {count}" for kind, count in sorted(kinds.items())) + " |")
    p(f"| `nullable: true` | {len(nullable)} 个：" + "、".join(f"`{key}`" for key in nullable) + " |")
    p(f"| `readonly: true` | {len(readonly) if readonly else '0 个（当前注册表无只读参数，sizing.py:33/55-56 的分支保留但未命中）'} |")
    p(f"| 缺省 `default` | {len(no_default) if no_default else '0 个'} |")
    missing = sorted({item['group'] for item in no_scales})
    p(f"| 省略 `scales_with_shell` | {len(no_scales)} 个（所在分组：{'、'.join(f'`{g}`' for g in missing)}）；"
      f"其余 {len(params) - len(no_scales)} 个显式声明 true/false |")
    p()

    # ---- 全参数总表（§3.2）
    p("**表 3-3 全参数总表（64 行，按 schema.json 声明顺序）**")
    p()
    p("| key | group | type | 范围 / options | step | default | nullable | unit | max_length | scales_with_shell | 中文 label | description 关键语义 |")
    p("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for item in params:
        p(
            f"| `{item['key']}` | `{item['group']}` | `{item['type']}` | {fmt_range(item)} | {fmt_step(item)} | "
            f"{fmt_default(item)} | {fmt_nullable(item)} | {fmt_unit(item)} | "
            f"{code(item['max_length']) if 'max_length' in item else '—'} | {fmt_scales(item)} | "
            f"{cell(item.get('label', ''))} | {describe(item)} |"
        )
    p()
    p(f"共 **{len(params)}** 行。`unit` 为空字符串表示无量纲（`eye.outer_sharp` / `eye.inner_sharp`，"
      "schema.json:577-603）；`max_length` 只对 `string` 类型声明。")
    p()

    # ---- 预设文件清单（§3.5，直接扫目录，避免手写漂移）
    p("**表 3-6 预设目录快照（blender/params/presets/*.json）**")
    p()
    p("| 文件 | id（= stem） | name | schema_version | params 键 |")
    p("| --- | --- | --- | ---: | --- |")
    for path in sorted(PRESET_DIR.glob("*.json")):
        data = load_json(path)
        keys = "、".join(f"`{key}`" for key in data.get("params", {})) or "—"
        p(f"| `{path.name}` | `{path.stem}` | {cell(data.get('name', ''))} | {cell(data.get('schema_version'))} | {keys} |")
    p()

    return "\n".join(lines)


def measure() -> None:
    sizing = load_sizing()
    schema = sizing.load_schema(SCHEMA_PATH)
    print("=" * 72)
    print("默认快照：POST /api/blender/validate {} 等价调用（sizing.validate(schema, {})）")
    params, warnings = sizing.validate(schema, {})
    derived = sizing.resolve(schema, params)
    print(json.dumps({"warnings": warnings, "derived": derived}, ensure_ascii=False, indent=2))

    preset = load_json(PRESET_DIR / "example-wearer.json")
    print("=" * 72)
    print("example-wearer 预设：validate 后 resolve")
    params, warnings = sizing.validate(schema, preset["params"])
    derived = sizing.resolve(schema, params)
    print(json.dumps({"warnings": warnings, "params_delta": {k: params[k] for k in preset["params"]},
                      "derived": derived}, ensure_ascii=False, indent=2))

    print("=" * 72)
    print("夹取上限样例：佩戴者取 schema 上限，custom 档位")
    extreme = {
        "base.size_tier": "custom", "base.scale_step": 0.01,
        "fit.head_circumference_mm": 750, "fit.head_width_mm": 230, "fit.head_height_mm": 290,
        "fit.pad_side_mm": 40, "fit.pad_top_mm": 50, "fit.pad_back_mm": 40,
        "base.chin_gap_mm": 20, "structure.face_clearance_mm": 20,
        "structure.wall_thickness_mm": 5,
    }
    params, warnings = sizing.validate(schema, extreme)
    derived = sizing.resolve(schema, params)
    print(json.dumps({"warnings": warnings, "derived": derived}, ensure_ascii=False, indent=2))

    print("=" * 72)
    print("辅助量：head_depth_from_circumference（椭圆周长 Ramanujan + 二分）")
    print(f"  head_depth_from_circumference(640, 180) = {sizing.head_depth_from_circumference(640, 180):.4f}")
    print(f"  head_depth_from_circumference(750, 230) = {sizing.head_depth_from_circumference(750, 230):.4f}")

    print("=" * 72)
    print("契约：validate 输出含全部非只读参数；resolve 必须在 validate 之后调用")
    params, warnings = sizing.validate(schema, None)
    print(f"  validate(schema, None) -> {len(params)} keys, warnings={warnings}")
    try:
        sizing.resolve(schema, {})
    except Exception as exc:  # noqa: BLE001 - 演示契约，不是错误处理
        print(f"  resolve(schema, {{}}) -> {type(exc).__name__}: {exc!r}")


def probe() -> None:
    sizing = load_sizing()
    schema = sizing.load_schema(SCHEMA_PATH)
    cases: list[dict[str, Any]] = [
        {"bogus.key": 1},
        {"base.face_width_mm": 999},
        {"base.face_width_mm": 100},
        {"structure.drain_holes": 3.7},
        {"structure.drain_holes": 29.7},
        {"structure.drain_holes": 2.5},
        {"structure.drain_holes": True},
        {"structure.lock_type": True},
        {"structure.lock_type": 1.0},
        {"structure.lock_type": "1"},
        {"lashes.style": "3"},
        {"base.size_tier": 1},
        {"lashes.style": 99},
        {"output.views": ["front", "bogus"]},
        {"output.views": ["stl", "front", "front"]},
        {"output.views": ["front", "front"]},
        {"output.views": []},
        {"output.views": "front"},
        {"view.auto_fit": 1},
        {"view.auto_fit": "true"},
        {"text.front": "x" * 30},
        {"view.spacing_mm": None},
        {"text.front": None},
        {"face.eye_close": "0.5"},
        {"face.eye_close": "abc"},
        {"base.scale_step": 0.037},
        {"output.render_px": 1280.6},
        {"fit.ipd_mm": 88},
        {"fit.head_circumference_mm": 640},
        {"base.size_tier": "tiny"},
    ]
    for case in cases:
        params, warnings = sizing.validate(schema, case)
        result = {key: params[key] for key in case if key in params}
        print(json.dumps({"input": case, "coerced": result, "warnings": warnings}, ensure_ascii=False))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measure", action="store_true", help="打印默认快照/预设/夹取上限的实测 derived")
    parser.add_argument("--probe", action="store_true", help="打印 _coerce 容错用例的实测结果")
    args = parser.parse_args()

    schema = load_json(SCHEMA_PATH)
    markdown = generate(schema)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT.write_text(markdown + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(markdown.splitlines())} lines)")

    if args.measure:
        measure()
    if args.probe:
        probe()
    return 0


if __name__ == "__main__":
    sys.exit(main())
