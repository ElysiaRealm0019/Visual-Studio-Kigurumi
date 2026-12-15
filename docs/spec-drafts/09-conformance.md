## 9. 一致性验收标准

任何"符合本标准"的实现都要通过下面三级验收。级别可独立声明：新底膜先过 L1，新事件/参数实现过 L1+L2，接入产品过 L1+L2+L3。

### 9.1 L1：资产契约（base `.blend`）

**工具**：`tools/vsk_blend_probe.py`（只读导出，不保存 `.blend`）。

```powershell
& 'D:\游戏\steamapps\common\Blender\blender.exe' -b --factory-startup `
  'F:\Pulsar_VSKAdapt\ProjectPulsar_Base.blend' --python-exit-code 1 `
  -P tools\vsk_blend_probe.py -- --out docs\spec-drafts\blend-interface-dump.json
```

对导出的 JSON 断言（当前基准值）：

| # | 断言 | 当前基准 |
| ---: | --- | --- |
| 1 | Blender 版本 | `5.1.2`（主版本 5.1） |
| 2 | 必需对象存在且名称一致 | `头壳`、`头壳低面封闭`、`视孔`、`耳朵`、`后壳打洞`、`前壳配置`、`后壳配置`、`眼线配置`、`睫毛` |
| 3 | `头壳` 修改器含 `捏脸`、`VSK_五官`、`VSK_等比缩放`、`镜像`、`焊接`、`实体化`、`细分` | 顺序见 §4.2 |
| 4 | `VSK_五官` 的 20 个输入名齐全 | 见 §4.4.2；标识符 Socket_2…Socket_21 |
| 5 | `捏脸` 的 7 个输入名齐全 | 滑移脸型/睁眼大小/腮帮子/张嘴大小/下半脸拉长/下半脸后收/下颌宽度 |
| 6 | `VSK_等比缩放` 含 `缩放系数 s`、`视孔基准半距 mm`、`视孔目标间距 mm` | 视孔实例基准半距 = **34.15** |
| 7 | 前/后/眼线配置输入名齐全 | §4.4.4 |
| 8 | `睫毛` 含 `睫毛类型` + 16 个 `类型N` 面板 ×5 | 16×5 + 1 |
| 9 | `头壳` 含 21 个业务属性 | §4.5（9 形态权重 + 12 vsk_*） |
| 10 | `后壳打洞` 含 `vsk_hole_rank` | POINT |
| 11 | 至少 36 个缩放/跟随修改器实例可写 `缩放系数 s` | 17（等比）+1（反）+18（位移） |
| 12 | 21 个低面封闭/头壳驱动器表达式符合预期（`s`、`v`、`s * 0.001`） | §4.6 |
| 13 | 场景单位 METRIC、面朝 +Y | `scene.unit_system = METRIC` |

建议把"接口导出 JSON 的 sha256"作为资产的二级指纹（补丁级版本之外），用于 L3 的构建记录（D5）。

### 9.2 L2：参数契约（纯 Python，无 Blender）

在 `F:\KiguBench\backend` 下（`sizing.py` 是纯 Python，可用系统 Python 或 backend venv 直接 import）：

| # | 用例 | 期望（当前实测） |
| ---: | --- | --- |
| 1 | `POST /api/blender/validate` 空快照 | `derived.s = 1.0`、`meets = true`、`warnings = []` |
| 2 | 示例佩戴者（`example-wearer` 预设） | `required_mm = [245.2, 261.7, 282.6]`、`s_req = 1.0758`、`s = 1.08`、`recommended_tier = extra`、`tightest_axis = depth`、`view_spacing_mm = 70.0`（source `ipd`）、`shoulder_ratio = 1.471` |
| 3 | 夹取/丢弃 | `eye.width_scale: 9 → 1.6` 并产生含 key 的 warning；`bogus.key` 被丢弃并 warning |
| 4 | `schema_version` 不匹配 | `warnings[0] == "快照 schema_version=99 与当前 1 不一致，按当前 schema 校验"` |
| 5 | standard 档 + 大佩戴者 | `meets = false` 且 warning 含"不满足需求下限" |
| 6 | 默认 flat → v2 → flat | 64 个键值零变化（往返基线） |
| 7 | v2 样例 → flat → v2 | 数值差 0（25 个样例，容差 1e-6）；眼部回差 ≤ 0.001 |
| 8 | 预设过滤 | `schema_version` 不匹配的预设不出现，日志含文件名与版本 |

命令参考：`backend\.venv\Scripts\python.exe -m pytest tests\test_blender.py -q` 覆盖 1–5 的 HTTP 形态；6–7 见 `docs/spec-drafts/check_v2_flat.py`。

### 9.3 L3：构建/产品契约

**真实 Blender E2E**（需要本机 Blender + base `.blend`）：

```powershell
$env:VSK_BLENDER_E2E = '1'
$env:BLENDER_PATH = 'D:\游戏\steamapps\common\Blender\blender.exe'
$env:BLENDER_SHELL_BLEND = 'F:\Pulsar_VSKAdapt\ProjectPulsar_Base.blend'
cd F:\KiguBench\backend
.\.venv\Scripts\python.exe -m pytest tests\test_blender.py -q
```

`test_real_blender_build` 的断言可作为最小验收：缩小参数（`output.views=[front]`、`render_px=512`、`export_formats=[stl]`、`parts=[eyeline]`）后，产物集合恰为 `{render_front.png, eyeline.stl}`，`measured.wall_thickness_mm == 2.62`。

**完整默认构建**（人工 smoke，约 20–40 s）的断言：

1. 退出码 0，`result.json.ok == true`；`result.blender_version` 以 `5.1` 开头；`result.blend_file` 指向配置的 base `.blend`；
2. 每个 `output.views` 都有 `render_<view>.png`（`kind=render`, `format=png`, `bytes>0`）；
3. 每个 `output.parts × output.export_formats` 都有 `<part>.<fmt>`（`kind=model`），`bytes>0`；STL 是毫米真实尺度、GLB 是米制；
4. `files[].vertices/faces > 0`；`manifold` 字段与 `non_manifold_edges` 一致；非流形只产生 warning，不阻断构建（当前基准构建 front/back 壳有 8/12 条非流形边，打印前需检查）；
5. `scale.actual_mm` 与 `measured.{width,depth,height}_mm` 同量级（差几个 mm 属正常，`measured` 是细分后实际包围盒）；
6. `timings_s.total > 0`；`view_slit.offset_z_mm` 在 ±10 内，auto 模式偏移 >5 mm 时 warning 存在；
7. `warnings` 只包含可解释项（非流形、视孔偏移、参数夹取/未知键），不允许 `error`/`traceback` 字段出现在成功结果里。

**HTTP 层**：`GET /api/blender/jobs/{id}` 的 `status` 按 `queued→running→succeeded`；`progress` 最终 100；`files` 可通过 `/files/{name}` 下载且 MIME 正确；未列出的文件 404（§6.4）。

### 9.4 换宿主 / 新底膜验收清单

1. L1 全部断言通过（对象/节点组/属性/驱动器按 §4.9 对照）；
2. 单位桥可逆：宿主单位 → VSK 米制 → 宿主单位，往返误差 < 1e-6 mm；
3. 参数活性：任取 `eye.width_scale: 1.0 → 1.6`，保存变体并**重开**求值，笼顶点位移 p95 / max 与 Pulsar 基准同量级（Europa PoC：44/260 顶点移动、p95 15.5 mm、max 23.2 mm）；
4. 21 个属性场按"相对 rest 位移"迁移；新增顶点有显式近似策略与误差记录；
5. 修改器链顺序与 §4.3 一致，且默认参数下与未插入 VSK 层的宿主几何逐位一致（no-op）；逐个参数扫描确认无崩溃；
6. 视孔/眼线/锁/切割等宿主产线组件与 VSK 组件的归属已书面决定（脸型可换、切割保持宿主等）；
7. 结果能导出 STL 并检查流形；1:1 打印件抽检。

### 9.5 创作层验收（v2 特有，可选）

如果参数是 Pulsar 拟合/门控产出的，还应过 `vsk/geom.py` 的门控（参照 `docs/vsk-head-v2.md` §2.2 与 `samples/REPORT.md`）：

- 折叠三角形（法线相对中性 >60°）0 个；新硬边（二面角 >40° 且中性 <15°）0 条；
- 高频形变 `|L(V) − s·L(V0)| ≤ 0.6 mm`；
- 视孔开口率 1.00、自动贴合不触发 ±10 mm 截断；
- 眼眶正面投影凸闭、凹陷 ≤0.5 mm；脸颊/下颌/嘴周新增谷深 ≤0.4 mm（眼下 ≤0.6）；正侧过渡 `side_ratio ≥ 0.75`；
- 单参数合法不代表组合合法：最终参数必须在 Blender 实际求值后跑一次门控（`vsk/verify.py`）。
