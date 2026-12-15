## 10. 已知限制、偏差与开发陷阱

### 10.1 偏差清单（2026-11-16 实测）

严重度：🔴 高（会导致静默错误或构建失败）、🟡 中（结果不符合预期/有风险）、🟢 低（文档/体验问题）。

| # | 级别 | 现象 | 影响 | 当前处置/建议 |
| ---: | --- | --- | --- | --- |
| K1 | 🔴 | KiguBench 不识别 `"format": "vsk-head"`；把 v2 文档塞进 `ParamSnapshot.params` 时，嵌套的 `size/face/eye/...` 被当未知键丢弃，构建出默认中性头（仅 warnings 提示未知参数） | 参数"看起来生效了"但模型没变，且任务成功 | 接入方必须 `spec.to_legacy()` 先转 flat；建议 D1 在服务端加 v2 归一化或明确拒绝 |
| K2 | 🔴 | base `.blend` 是二进制、不入库、无版本号；补丁与 `schema.json` 强耦合 | 换机器/回滚备份后，参数可能报缺失 socket 或静默失效；无法复现"同参数不同结果" | 记录 `(blend sha256, Blender 版本, 补丁清单)`；考虑 D5 写入 `result.json`；资产升级走幂等补丁 + 备份 |
| K3 | 🟡 | v2 `size.mode = "scale"` 不精确：`base.scale_step=0.0001` 被 flat 下限 0.01 夹取，`s` 被 0.01 网格取整（1.0376 → 1.04） | 以 v2 精确 s 反推的尺寸/比例会偏最多 0.005 | 需要精确 s 时改用 tier/wearer 或取整步长；建议 D2 |
| K4 | 🟡 | flat 范围普遍宽于 v2 几何包络（§8.3）；服务端只做数值夹取，不做门控 | API 接受但几何可能折叠/起棱/凹陷；Agent 可直接产出不合格参数 | 前端/Agent 对超包络值提示；D4 让 validate 返回包络警告；最终以 Pulsar 门控验收 |
| K5 | 🟡 | v2 无 `fit.shoulder_width_mm` / `fit.wig_mm` | flat→v2→flat 后肩宽比报告丢失，两个仓库对"肩宽比"语义不完全一致 | 建议 D3 补字段；报告中使用 flat 原始值 |
| K6 | 🟡 | 真实构建的 `front_shell` / `back_shell` 存在 8 / 12 条非流形边（历史样例 2026-10-14） | 3D 打印切片可能报警或需要修复；不影响渲染/展示 | 构建只发 warning 不阻断；打印前在切片软件检查；眼线件当前是流形 |
| K7 | 🟡 | v2 兼容层在两仓库间"删除又本地恢复"，且没有约定归属 | 升级/部署 Pulsar 工具链时可能再次 import 失败（`ModuleNotFoundError: shell_builder.vsk_head_v2`） | 用户/两仓库共同决定 D1 的落点；在 Pulsar 内固定 `vsk/v2/` 并记录来源 |
| K8 | 🟢 | v2 文档注释 `view_slit_spacing`: "None = wearer ipd or 64"，实际回退 68.3 | 读者按 64 估算会偏差 4.3 mm | 以 `sizing.DEFAULT_VIEW_SPACING_MM = 68.3` 为准；D7 修文档 |
| K9 | 🟢 | base `.blend` 内嵌 `VSK_尺寸计算.py` 与 headless 语义漂移（耳朵绝对/相对、肩宽比互为倒数、缺当前参数） | GUI 手工调参与 API/构建结果不一致，易误判 | 仅把 headless 当权威（§4.8）；建议 D6 标注或删除 |
| K10 | 🟢 | `docs/plans/blender-procedural.md` 是未实施的设计稿，其中 `base.profile_*`、`eye.hole_width_mm`、`structure.neck_opening_mm` 等均不存在于当前 schema | 新读者照着旧文档开发会走空 | 以本标准为准；旧文档保留仅作背景（其文首已声明"设计稿"） |
| K11 | 🟢 | 渲染是 Workbench 单色 + 空腔描影，不是材质预览；`眼白/眼珠` 是平面贴片，闭眼 >0.5 时隐藏 | 渲染图不能当成品效果图；闭眼渲染看不到眼片是预期行为 | 仅用于几何预览/对比；成品风格图走生图管线 |
| K12 | 🟢 | 字体依赖：base `.blend` 的实体文字节点引用 `VFHarmonyOS Sans SC Bold`，在 `--factory-startup` 下若本机缺字体，导出探针会报 `Could not find op_from` | 文字几何可能回退/缺失（当前构建仍成功） | 构建机安装对应字体，或在资产中打包字体；打包后验证文字件 |
| K13 | 设计 | 视孔自动贴合 ±10 mm 截断；auto 偏移 >5 mm 只警告 | 眼位特别高/低的佩戴者需要手动 `view.offset_z_mm` 或改垫层 | 按 warning 调 `pad_top_mm` 或改手动模式（§5.5） |
| K14 | 设计 | 参数边界：`lashes.style` 0–15、`structure.drain_holes` 0–29、文字 ≤24 字符、`render_px` 256–2048、`output.views` 仅 4 视角 | 超界被夹取/截断；未知视角会让构建抛错 | 参数元数据由 `/schema` 驱动 UI；Agent 只能从 options 选 |
| K15 | 设计 | `/api/blender/*` 无鉴权；Blender 可执行文件与 base `.blend` 必须在本机；Docker 镜像不含 Blender 时 `/status` 不可用（设计如此）；任务目录无清理策略、并发默认 1、无断点续跑 | 仅适合本机/受信网络；磁盘会增长；重启会丢运行中任务 | 部署时置于反向代理/内网；定期清理 `runtime/blender/`；`BLENDER_PARALLELISM`/`BLENDER_TIMEOUT_SECONDS` 调优 |

### 10.2 开发陷阱（按"最容易踩"排序）

1. **不要绕过转换层**：v2 文档必须 `to_legacy → validate` 后提交；直接把 v2 JSON 当 `params` 是 K1。
2. **不要按 Socket 序号写**：`Socket_19/20/21` 是补丁产物，名称才是契约（`apply._set_input` 按名称查 identifier）。新增输入应走补丁脚本并记录备份。
3. **`apply.py` 会双写 `头壳` 与 `头壳低面封闭`**：只改一份会让低面封闭/后壳布尔/睫毛笼与主壳错位。低面封闭还有驱动器跟随，但构建侧仍显式双写。
4. **驱动器有求值滞后**：跨对象 chained driver 需要 `apply.refresh(2)` 两次 `update()` 才稳定；自己写 Blender 脚本时，改节点输入后不要只调一次 `depsgraph.update()`（Europa 报告也记录了"改 IDProperty 求值不更新"的坑）。
5. **几何节点输入是 IDProperty，不是常规动画属性**：保存/重开才能保证求值；无头验证参数活性时保存变体再重开（§8.5-D）。
6. **不要给"只影响 sizing" 的参数找 socket**：§7.4 列出的尺寸/报告/job 参数不写资产，改了它们只会通过 `s` 间接改变几何。
7. **不要假设材质/贴图**：当前 GLB 导出 `export_materials="NONE"`，STL 无颜色；外观由生图管线负责，不在本接口内。
8. **STL 没有单位**：导出用 `global_scale=1000` 写成"数值即毫米"；下游切片/导入必须按毫米解释，否则 1:1000 尺寸错误。
9. **不要依赖预设自动生效**：预设只是 `/schema` 返回的"部分参数补丁"，应用时要与 server defaults 合并；`schema_version` 不匹配的预设会被跳过。
10. **不要用 `--no-export` 的构建验证导出一致性**：`final_booleans` 随 `--no-export` 变化，渲染/导出几何与布尔状态相关；验收用完整构建。
11. **任务成功 ≠ 打印可用**：`result.json.ok` 只代表构建流程成功；流形、尺寸、视孔开口、眼位合理性仍需按 §9 检查。
12. **文本/字体**：刻字走实体文字节点，缺字体会静默回退（K12）；跨机器构建要固定字体环境。

### 10.3 不在本标准范围内

- 2D 设计图/头壳效果图的生图与对话 Agent（见 `README.md` 与后端 generation/agent 模块）；
- 材质、贴图投影、成品风格（本链路只输出几何与单色预览）；
- 布料/假发/骨骼绑定/动画；
- 常驻 Blender RPC 实时预览（当前是"提交参数→后台任务→产物"模式）；
- 切片/打印工艺参数、3MF 多件导出；
- 跨 Blender 版本兼容（仅承诺 Blender 5.1.x；3.x/4.x 的 `interface` API 不同）。

### 10.4 演进建议（按性价比）

1. **把 v2 适配放回 KiguBench 后端**：`ParamSnapshot` 增加可选 `format/version`，服务端调用同一份 `vsk_head_v2`（或内置等价转换）后校验；或明确 400 拒绝 v2 文档，避免 K1。
2. **机器可读的映射单一来源**：当前 §3/§7/§4 的表格由脚本生成；进一步把 `flat ↔ v2 ↔ socket` 映射写成 JSON/YAML（如 `blender/params/binding.json`），由 `apply.py`、文档和测试共同消费，消除三处手写。
3. **资产指纹与构建可复现**：D5；同时在 `result.json` 记录 `blender executable version`（已有）、`blend sha256`、`interface sha256`、`schema_version`、`preset/config hash`。
4. **一致性 CI**：L2 纯 Python 用例 + L1 资产探针（没有 Blender 的机器只跑 L2 和静态断言）+ 有 Blender 的机器跑 L3 E2E；文档中的表格由脚本重生成并 diff。
5. **包络警告**：`validate` 在 flat 夹取之外，再按 v2 包络返回 `warnings`（不拒绝），让前端/Agent 提前收敛（D4）。
6. **参数元数据补全**：给 flat 参数增加 `blender_target`、`v2_key` 等只读注解（现在没有，靠本标准 §7 表），前端可显示"这个参数只影响尺寸/这个参数写哪个 socket"。
7. **清理过时资产**：内嵌 `VSK_尺寸计算.py`（D6）、旧设计稿文档（K10）、`runtime/blender/` 清理策略（K15）。
