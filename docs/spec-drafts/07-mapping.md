## 7. 端到端参数映射（v2 ↔ flat ↔ Blender）

### 7.1 映射原则

一次构建的参数在三个坐标系之间转换，必须只走一条路：

```text
vsk-head v2 文档             flat 参数（schema_version 1）               Blender 资产
（创作/拟合层，56 字段）      （运行时层，64 键，唯一权威）                 （对象/socket/修改器）
        │  spec.to_legacy() →            │  sizing.validate/resolve →              │  apply.apply_params
        └────────────────────────────────┴─────────────────────────────────────────┘
```

三类 flat 参数的落点不同，验收时必须分开看：

| 类别 | 例子 | 落点 | 是否改变几何 |
| --- | --- | --- | --- |
| **尺寸参数** | `base.*`、`fit.*`、`structure.face_clearance_mm` | 只进入 `sizing.resolve`，最终只决定 `s`（及派生的视孔间距/颈部报告） | 间接：整壳等比缩放 |
| **形态参数** | `face.*`、`eye.*`、`nose.*`、`mouth.*`、`ears.*`、`structure.split_position`、`lashes.style` | §4 的节点组 socket / 对象变换 | 是（参考空间，随 s 缩放；倍率类中性 1） |
| **工艺/输出参数** | `structure.wall_thickness_mm`、`structure.remesh_mm`、`text.*`、`structure.*_lock*`、`output.*` | 修改器真实参数、文字 socket、构建脚本选项 | 是（真实 mm，不随 s）；`output.*` 只影响产物 |

**转换方向**：v2 → flat 是生产路径（`vsk.spec.to_legacy`）；flat → v2 只用于旧预设迁移/对比（`from_legacy`），且可能超出 v2 合法包络（§2.7、§8.3）。**不存在**"v2 直接写 Blender"的路径。

### 7.2 flat 参数 → v2 字段 → Blender 目标（全量 64 键）

<!--GEN:mapping-->

> 表格由脚本从 `blender/params/schema.json` + `vsk/v2/vsk_head_v2.py` 生成（`python docs/spec-drafts/gen_mapping.py`），不是手抄。`随 s` 列来自 schema 的 `scales_with_shell`；fit/output 组无此字段（显示为 "—"）。

### 7.3 眼部：v2 的 9 个特征量如何落到 12 个眼 socket

v2 只给左眼的 9 个特征量（`inner_dx/dz`、`outer_dx/dz`、`opening`、`upper_lid`、`lower_lid`、`upper_peak`、`lower_peak`），flat 运行时却有 12 个眼 socket（8 个"整体+眼睑+峰位"+ 4 个眼角）。转换是**线性求解**，不是逐字段映射：

1. `eye.opening_mm` → `eye.height_scale = 1 + opening_mm / 32.909`（`EYE_OPEN0`，中性眼高 32.909 mm）。眼孔高倍率带来的眼角附带位移先从目标里扣除（`_H_CORNERS`）。
2. 其余 8 个特征量组成目标向量，用 8×8 实测雅可比 `vsk_eye_jacobian.json` 解出 8 个 socket：`eye.offset_x_mm`、`offset_z_mm`、`width_scale`、`tilt_deg`、`upper_lid_arc_mm`、`lower_lid_arc_mm`、`upper_peak_shift_mm`、`lower_peak_shift_mm`；
3. 4 个眼角 socket（内/外眼角 X/Z）在转换中**固定为中性 0**——v2 用"眼角特征点位移"表达同样的自由度，不让两种表达叠加；
4. 求解后 `eye.width_scale` 加回中性值 1.0；`eye.height_scale` 已在第 1 步给出。

符号约定：v2 的 `dx` 正值指向中线、`dz` 正值向上；眼睑 `upper_lid` 正值更圆、`lower_lid` 正值上抬；峰位正值向外。flat 的 `eye.offset_x_mm` 同为"正值向中线"。

**往返精度**（2026-11-16 实测）：样例 v2 文档 `to_legacy → from_legacy` 的数值回差为 0（25 个样例逐一验证，四舍五入到 0.001 的字段无差异）；但"v2→flat"只能保证特征量落在 socket 指令上，**不能保证 flat 侧其他自由度可回读**——眼角 socket 归中性后不可从 flat 反推 v2 眼角。

### 7.4 写 Blender 时不消费的参数（不要误判为"参数坏了"）

以下参数不会出现在任何 socket 写入里，但仍影响构建或报告：

| 参数 | 实际作用 |
| --- | --- |
| `base.face_width_mm` / `base.head_depth_mm` / `base.face_height_mm` | 手动需求下限，只参与 `s_req`；最终只改变 `s`（整壳缩放） |
| `base.size_tier` / `base.scale_step` | 只决定 `s`（档位或 custom 向上取整） |
| `fit.head_circumference_mm` / `head_width_mm` / `head_height_mm` / `pad_*` / `base.chin_gap_mm` / `structure.face_clearance_mm` | 佩戴者数据 → 需求下限 → `s` |
| `fit.shoulder_width_mm` / `fit.wig_mm` | 只生成 `derived.shoulder_ratio` 报告（**不改变几何**） |
| `fit.ipd_mm` / `view.spacing_mm` | 先决定 `derived.view_spacing_mm`，再写入视孔间距 socket |
| `output.views` / `render_px` / `export_formats` / `parts` | 构建脚本的渲染/导出选项，不写 assets |
| 快照的 `source` / `note` / `schema_version` | 任务元数据；`schema_version` 不匹配只产生警告（§3.3/6.2） |

### 7.5 映射变更的联动清单

任何一层改动都必须同步另一层，否则出现"参数接受但几何不变"或"旧快照静默失真"：

1. 新增/改名 flat 参数 → `schema.json`（type/min/max/default/unit/scales_with_shell）+ §3 表 + §7 表 + `apply.py` 绑定 + `backend/tests/test_blender.py`；
2. 新增/改名 Blender socket → 补丁脚本 + 备份 + `apply.py` 名称 + §4 表 + §9.1 断言；
3. 改 v2 字段/范围 → `vsk_head_v2.py` FIELDS + `envelope.json` + JSON Schema 生成物 + §2 表 + §8 冲突表；
4. 改默认值 → 同时改 `schema.json` 默认与 v2 默认（两套默认必须一致；当前默认快照经 flat→v2→flat 往返 0 变化，是回归基线）。
