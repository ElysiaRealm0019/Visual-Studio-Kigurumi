## 1. 系统边界与调用链

### 1.1 本标准解决什么问题

V.S.K 的 Blender 程序化生成链路横跨两个仓库、四层接口。开发新的几何生成器、换底膜、接 Agent、或排查"参数改了但模型没变"时，需要一份**当前实现**的权威参数契约。本标准把所有层级的名字、类型、范围、单位、换算、产物与错误语义固定下来，作为开发与验收依据。

- 应用仓库：`F:\KiguBench`（本仓库，Web 工具；下文简称 **KiguBench**）。
- Blender 工作仓库：`F:\Pulsar_VSKAdapt`（base `.blend`、补丁脚本、v2 参数标准、拟合/门控工具、样例；下文简称 **Pulsar**）。
- 参数流向：**创作/拟合**在 Pulsar 侧产出 `vsk-head v2` 文档或 flat 快照 → **运行时**在 KiguBench 侧统一转成 flat 参数 → `sizing.validate/resolve` → 无头 Blender 写入 base `.blend` 的几何节点 socket → 渲染/导出 → `result.json`。

本标准的读者与建议入口：

| 角色 | 先读 |
| --- | --- |
| Blender 程序化生成器开发者（做几何/底膜/新宿主） | §2（v2 参数语义）、§4（资产 socket 契约）、§7（端到端映射） |
| 后端 / API 集成开发者 | §3（flat 注册表与派生）、§5（构建执行）、§6（HTTP API） |
| 前端 / Agent 工具开发者 | §3.2（参数元数据）、§6.2（模型）、§8（版本与迁移） |
| 交付/运维/验收 | §8、§9、§10 |

### 1.2 权威来源与优先级

发生冲突时按以下顺序取信；**任何文档（包括本标准）与代码/资产实测不一致时，以代码/资产为准并回写文档**：

1. 运行代码：`KiguBench` 当前 HEAD 的 `blender/params/schema.json`、`blender/shell_builder/sizing.py`、`blender/shell_builder/apply.py`、`backend/app/blender/*`；
2. 资产实测：`ProjectPulsar_Base.blend` 的接口导出（§4，工具 `tools/vsk_blend_probe.py`）；
3. v2 标准实现：Pulsar 的 `vsk/v2/vsk_head_v2.py` + `vsk-head.v2.schema.json` + `vsk/data/envelope.json`（KiguBench 已删除同名文件，本地副本与 `git c72b2f8^` 版本逐字节一致）；
4. 本仓库旧文档（⚠️ 多为历史设计稿，仅作背景）：`docs/plans/blender-procedural.md`（明确"设计稿，未实施"）、`docs/integration-guide.md`（阶段记录）；
5. Pulsar 侧报告：`docs/vsk-head-v2.md`（2026-11-03 定稿）、`docs/HANDOFF-20261112.md`、`samples/REPORT.md`、`docs/Project Europa-*.md`。

### 1.3 分层接口

```text
L3 运行时接口   KiguBench HTTP /api/blender/* + 无头构建进程协议、result.json、产物文件   → §5 §6
L2 参数标准     flat 注册表 schema_version 1（64 键，后端/构建共用）                      → §3 §7
                vsk-head v2 文档（56 字段，创作/拟合侧统一接口，需转换后进入 L2）          → §2 §7
L1 资产接口     ProjectPulsar_Base.blend：对象 / 修改器链 / 节点组 socket / 属性场 / 驱动器 → §4
L0 几何与语义   Pulsar 中性头、参考空间、s、门控包络、单位与坐标约定                       → §2 §4
```

关键设计事实：

- **只有一个缩放旋钮**：头壳的 `缩放系数 s` 是整条链唯一的等比缩放入口；尺寸档位、佩戴者推导、自定义步长最终都只决定 `s`（`sizing.resolve`，§3.4）。
- **两套参数标准并存**：v2 是"压缩重复参数 + 可跨引擎表达"的创作接口；flat 是"KiguBench 当前运行时"接口。两者字段并非一一对应，转换规则是 §2.7，端到端映射是 §7。
- **几何节点按名称绑定**：构建脚本通过中文输入名找 socket（`apply._set_input`），所以 socket 改名属于破坏性变更。

### 1.4 当前状态快照（2026-11-16）

| 项 | 状态 |
| --- | --- |
| KiguBench 代码 | HEAD `1da63a0`（2026-11-07 合并 Integration）；工作区干净 |
| flat 参数注册表 | `schema_version = 1`，64 个参数、12 个分组；无 `structure.neck_opening_mm`（已删除） |
| vsk-head v2 | 56 字段；KiguBench 在 `c72b2f8` 删除了 v2 兼容层，Pulsar 已把实现恢复到 `vsk/v2/`；**当前 KiguBench 的 `build_shell.py` / HTTP API 都不识别 `"format": "vsk-head"`**，v2 文档必须先 `spec.to_legacy()` 转 flat 再提交（⚠️ 静默丢参数的陷阱见 §6.6） |
| base `.blend` | `ProjectPulsar_Base.blend`，2026-11-05，含嘴Z位移（Socket_19）与眼角锐度（Socket_20/21）补丁；91 对象 / 26 节点组 / 21 个业务属性场 |
| 样例验收 | Pulsar 20/20 样例通过（s05/s14 为已知不对称例外，阈值放宽到 3 mm）；`samples/REPORT.md` 日期 2026-11-15 |
| 历史真实构建 | `runtime/blender/f0208df4-…/`（2026-10-14）：Blender 5.1.2，3 张 PNG + 3 部件 STL/GLB，用时 17.68 s（几何 5.19 / 渲染 11.09 / 导出 1.40） |
| 未决事项 | v2 是否成为唯一接口、KiguBench 是否恢复 v2 适配器、base `.blend` 指纹是否进 `result.json`、内嵌 `VSK_尺寸计算.py` 是否保留（§8.5、§10） |

### 1.5 约定

- **长度单位**：参数以毫米（mm）表达；Blender 内部米制（1 unit = 1 m）。涉及换算的只有壁厚、remesh、耳朵平移、锁深度等，逐项见 §7。
- **角度单位**：度（°）；耳朵旋转欧拉等 Blender 输入用弧度，由脚本换算。
- **参考空间**：所有造型参数都是"相对 Pulsar 中性头（s = 1）的增量"，默认 0（倍率类默认 1）；`scales_with_shell = true` 的字段随 `s` 缩放，工艺字段（壁厚/remesh/视孔间距等）是真实毫米、不随 `s`。
- **坐标与朝向**：Pulsar 头壳面朝 +Y，X 为左右（镜像修改器沿 X），Z 向上；`render.VIEWS` 与视孔贴合算法都基于此朝向。左右眼按镜像对称处理，v2 只描述左眼特征点再镜像。
- **命名**：`flat key` 形如 `group.name`（如 `eye.width_scale`）；`v2 key` 形如 `group.name`（如 `eye.opening_mm`）；`Socket_N` 是 Blender 节点组的 identifier（由 Blender 生成，不应当作稳定序号使用，**按名称查**）。
- **规范词**：本文用"必须 / 应当 / 可以 / 不应"表达约束强度；"⚠️"标记当前实现与文档/预期不一致的地方。
- **快照**：一次构建的完整输入 `{schema_version, params, source: "manual"|"agent", note}`；v2 文档是另一种输入形态 `{"format":"vsk-head","version":2,...}`（可带 `id/label/notes/provenance`）。

### 1.6 端到端调用链

```text
[创作侧] Pulsar: 样例拟合 / 门控 / 预设          vsk-head v2 JSON（§2）
      │  spec.to_legacy()
      ▼
[KiguBench API] POST /api/blender/validate 或 /jobs
      │  ParamSnapshot{params: flat 键}            （§6）
      ▼
[校验/派生] sizing.validate → sizing.resolve（纯 Python，§3）
      │  params.json 落盘 runtime/blender/<job>/
      ▼
[Blender 子进程] blender -b --factory-startup <base.blend> -P build_shell.py -- --params … --out …
      │  apply.apply_params：写 §4 的节点组 socket / 修改器参数
      │  render.render_views：PNG；export.export_parts：STL/GLB
      ▼
[产物] result.json + render_*.png + <part>.stl/.glb          （§5）
      │  GET /api/blender/jobs/{id} 读进度/结果；GET …/files/{name} 下载
      ▼
[消费侧] /blender 页面：参数面板（schema 自动生成）、校验摘要、历史、预览/下载（§6）
```

图中的 `vsk-head v2 → flat` 转换当前在**调用方**完成（Pulsar 的 `vsk.spec.to_legacy`）；KiguBench 侧没有 v2 分支。若在 KiguBench 直接提交 v2 文档，顶层 `size/face/eye/...` 会被当作未知参数全部丢弃，构建结果是"默认中性头 + 警告"，属于**静默错误**——接入时必须先转换。
