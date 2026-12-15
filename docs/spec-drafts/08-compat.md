## 8. 版本、兼容与迁移

### 8.1 版本标识

本链路没有单一全局版本号，交付/排障时必须同时记录四个标识：

| 标识 | 当前值 | 位置 |
| --- | --- | --- |
| flat 参数标准 | `schema_version = 1`（`schema.json`） | `blender/params/schema.json` |
| v2 文档标准 | `"format": "vsk-head"`, `"version": 2`（字段数 56） | `vsk/v2/vsk_head_v2.py`、`vsk-head.v2.schema.json` |
| base `.blend` 补丁级 | `ProjectPulsar_Base.blend` 2026-11-05（含 mouthZ/eyeSharp/lashPanels 补丁） | `BLENDER_SHELL_BLEND` 指向的文件 |
| KiguBench 代码 | git HEAD `1da63a0`（2026-11-07） | 仓库 |

`schema_version` 只用于**提示**：快照版本与当前不一致时，服务端在 `warnings[0]` 给出固定文案并继续按当前 schema 校验（`sizing.schema_version_warning`）——不会拒绝，也不会迁移。预设则相反：`schema_version` 不匹配的预设被**跳过**（`backend/app/blender/schema.py:56-71`）。

### 8.2 事件线与当前口径

| 日期 | 事件 |
| --- | --- |
| 2026-11-03 | 样例复现 + 参数压缩 + vsk-head v2 定稿（Pulsar `docs/vsk-head-v2.md`） |
| 2026-11-05 | 眼角锐度补丁；v2 字段/包络最后一轮更新 |
| 2026-11-07 | KiguBench `c72b2f8` 删除 `vsk_head_v2.py` 与 `vsk_eye_jacobian.json`，`build_shell.py` 去掉 `"format": "vsk-head"` 分支，理由"只保留一套参数契约" |
| 2026-11-12 | Pulsar 把两个文件恢复到 `vsk/v2/`（与删除前逐字节一致），`vsk/spec.py` 改本地导入；HANDOFF 记录流水线恢复 |
| 2026-11-15 | `samples/REPORT.md` 更新，20/20 样例通过（s05/s14 例外） |
| 2026-11-16 | 本次接口导出：base `.blend` 91 对象 / 26 节点组 / 21 属性场；参数标准成文 |

**当前口径**：flat 是运行时唯一契约；v2 是创作层标准，但**转换器当前只存在于 Pulsar 侧**（`vsk.spec`），KiguBench 不识别 v2。这属于"双标准 + 单侧适配器"的过渡态，不是最终形态（§8.7 D1）。

### 8.3 两套范围的冲突（几何包络 vs 运行时夹取）

v2 范围来自几何门控实测（`vsk/data/envelope.json`）；flat 范围是 UI/历史兼容范围，通常更宽。冲突项如下（实测 2026-11-16）：

| 参数 | flat 运行范围 | v2 合法包络 | 影响 |
| --- | --- | --- | --- |
| `face.slide` | −1.5 … 2.0 | −1.5 … **1.2** | flat 允许但 v2 认为 >1.2 会雕出眼下凹陷 |
| `face.lower_length_mm` | −20 … 30 | **−6.25 … 8.44** | 大范围缩短会折转/走形 |
| `face.lower_recede_mm` | −10 … 20 | −10 … **8.75** | 后收过大 |
| `face.jaw_width_mm` | **−20** … 10 | **−3.12 … 2.19** | flat 负值可达 v2 的 6 倍 |
| `eye.outer_sharp` | 0 … 1 | **0 … 0.9** | >0.9 出现折叠三角形 |
| `eye.inner_sharp` | 0 … 1 | **0 … 0.55** | >0.55 正侧过渡比值跌破 0.75 |
| `nose.tip_height_mm` | −10 … 10 | **−7.19 … 8.75** | |
| `nose.tip_protrusion_mm` | −10 … 10 | −10 … **7.81** | |
| `mouth.smile_deg` | −20 … 20 | **−6.25 … 8.75** | 大笑容产生嘴周鼓包 |

处置规则：

1. **v2 → flat 是安全方向**：转换结果天然落在 flat 范围内（个别字段需要四舍五入）。
2. **flat → v2 可能超出包络**：`from_legacy` 不夹取；若再 `normalize` 会被夹取，属于**数据丢失**。旧预设迁移时必须报告回差（`from_legacy` 后与原始 v2 的差）。
3. 服务端 `validate` 只按 flat 范围夹取，**不做几何门控**——API 认为合法的参数仍可能生成不合格几何。几何合法性只在 Pulsar 的拟合/验收流程（`vsk/geom.py`，§2.5）保证。

### 8.4 已删除 / 合并的参数（旧接口 → 当前）

v2 压缩前的旧接口是 62 个扁平键；历史设计稿（`docs/plans/blender-procedural.md`）里的很多参数从未实现。当前实际差异：

| 旧键/旧设计 | 现状 | 说明 |
| --- | --- | --- |
| `structure.neck_opening_mm` | **已删除** | 从未写入 blend；`backend/tests/test_blender.py:80` 显式断言不存在 |
| 8 个眼部"位置"参数（`eye.offset_x/z`、`width_scale`、`tilt`、内外眼角 X/Z、上下眼睑…） | 保留为 flat socket，但在 v2 中合并为 4 个眼角位移 + 4 个眼睑/峰位 + 眼高 | 8 个自由度彼此 R² 0.98–0.998（Lux/adapt 分析） |
| 15 个尺寸输入 | v2 合并为 `size` 块（tier/scale/wearer）；flat 仍保留全部 | 全部收敛到单一 `s` |
| 旧设计稿中的 `base.profile_*`、`eye.hole_width_mm`、`structure.split` 等 | **从未实现** | 以 `schema.json` 为准 |
| v2 新增 | `mouth.dz_mm`（嘴Z位移）、`eye.outer_sharp/inner_sharp`（眼角锐度） | 分别在 11-03 / 11-05 加补丁 |

### 8.5 迁移规则

**A. v2 文档 → KiguBench 构建**

```python
from vsk import spec
v2doc, warns = spec.normalize(json.load(open("presets/xxx.vsk.json", encoding="utf-8")))
flat = spec.to_legacy(v2doc)                       # 目标：flat schema_version 1
# POST /api/blender/validate 或 /jobs：{"schema_version": 1, "params": flat, "source": "manual"}
```

- 必须先在调用方完成转换；直接提交 v2 文档会静默构建默认头（§6.6、§10）。
- `size.mode = "scale"` 当前**不精确**：`to_legacy` 写 `base.scale_step = 0.0001`，但 flat schema 下限是 0.01，`validate` 夹取后 `s` 被 0.01 网格取整（1.0376 → 1.04）。需要精确 `s` 时：改用 `tier`/`wearer`，或暂用 `base.size_tier="custom"` + 取整后步长（⚠️ 待修复，见 §8.7 D2）。
- `view_slit_spacing` 留空时：v2 文档注释写 "ipd or 64"，实际回退 `DEFAULT_VIEW_SPACING_MM = 68.3`（`sizing.py:14`）。以 68.3 为准。

**B. flat 快照 → v2**

```python
v2doc = spec.from_legacy(flat)   # 补默认、眼部经雅可比换算
v2doc, warns = spec.normalize(v2doc)  # 需要时：夹到合法包络（可能丢失超界值）
```

- `fit.shoulder_width_mm` / `fit.wig_mm` / `base.face_width_mm` 等手动下限在 v2 中没有对应字段，转换后丢失（肩宽比不再可复算）。
- flat 超包络值经 `normalize` 会被夹取；转换报告必须显式列出回差。

**C. base `.blend` 升级**

- 沿用"幂等补丁 + 补丁前备份 + 补丁后逐参数对比"的流程（`F:\Pulsar_VSKAdapt\tools\patch_*.py`）；补丁必须默认值下与原几何逐位一致。
- 新增 socket 后，`schema.json` / `apply.py` / 本标准的 §4/§7/§9.1 必须同批更新；只改一侧会导致构建报错或参数静默失效。
- 不允许在无备份、未验证"默认值下逐位一致"的情况下直接改主 `.blend`。

**D. 换底膜 / 换宿主（Europa）**

按 §4.9 的资产契约搭 VSK 层，再做参数验证。已在 2026-11-15/16 验证过的最小可行路径（Lux Luane → 厂长文件）：

1. 迁移 21 个属性场（9 个形态权重场必须先转成"相对 rest 的位移"再叠加，不能直接拷绝对位置）；
2. append 节点组 `捏脸`、`VSK_五官`、`.Deform`、`VSK_等比缩放`；
3. 单位桥：宿主毫米进 → ×0.001 进 VSK 米制 → 出口 ×1000 回宿主；
4. 修改器链插在宿主原有 镜像/实体化/细分/切割 之前；
5. 验证参数活性时注意：无头脚本改几何节点输入后 `depsgraph.update()` 不会重新求值，需要**保存变体 → 重开**再求值（这是 Blender IDProperty 的行为，不是管线 bug）；
6. 35 个新增顶点没有对应场，目前是最近点近似——正式迁移前要重建这些点的场或统一拓扑。

### 8.7 待决事项（需要用户/两仓库共同决定）

| 编号 | 决策 | 选项 | 建议 |
| --- | --- | --- | --- |
| D1 | v2 与 flat 的关系 | (a) KiguBench 恢复 v2 适配器，v2 成为唯一创作接口；(b) 保持 flat 权威 + 转换器放调用方；(c) API 同时接受两种形态 | **建议 (a) 或 (c)**：当前 (b) 有静默丢参数风险，且 KiguBench 删层的理由（"只保留一套契约"）与 v2 的实际使用冲突 |
| D2 | `size.mode=scale` 精度 | (a) flat `base.scale_step` 下限放宽到 0.0001；(b) flat 增加显式 `base.scale_override`；(c) v2 scale 模式只承诺 0.01 网格 | 建议 (b)：不破坏现有 UI/预设，且 `s` 语义显式 |
| D3 | 肩宽/假发厚度是否进 v2 | (a) 加入 `size.wearer.shoulder_width_mm` / `wig_mm`；(b) 明确 v2 不承担肩宽校验 | 建议 (a)（只影响报告，成本低） |
| D4 | 服务端范围 vs 几何包络 | (a) flat 收紧到 v2 包络；(b) 保持宽范围 + 前端提示"可能不合格"；(c) validate 返回包络警告 | 建议 (c)：不破坏旧预设，又能提示 |
| D5 | 资产指纹 | 把 `.blend` sha256 / 接口导出 sha256 / 补丁清单写进 `result.json` | 建议做，排查"同参数不同结果"必需 |
| D6 | 内嵌 `VSK_尺寸计算.py` | (a) 保留并标注落后；(b) 同步到当前参数；(c) 删除 | 建议 (a) 或 (c)；当前脚本与 headless 语义已有差异（§4.8/§5.7） |
| D7 | v2 文档小错 | `view_slit_spacing` 注释 64→68.3；字段数 54→56；补 `shoulder/wig` | 随 D3 一起修 |
