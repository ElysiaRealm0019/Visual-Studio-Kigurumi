## 3. KiguBench flat 参数注册表（schema_version 1）

本章规定 KiguBench 侧 flat 参数注册表的格式与运行时语义。它是 head-shell 构建链路（§5）、Blender HTTP API（§6）与预设（本章 3.5）共同依赖的参数契约，也是 UI 与 Agent 产出参数快照时必须遵守的唯一形状。

**事实源与本章引用约定**

| 简写 | 路径 | 角色 |
| --- | --- | --- |
| `schema.json` | `blender/params/schema.json` | 注册表唯一事实源（`schema_version: 1`，12 组、64 参数） |
| `sizing.py` | `blender/shell_builder/sizing.py` | validate / _coerce / defaults / resolve 的唯一实现（纯 Python，可无 bpy 导入） |
| `schema.py` | `backend/app/blender/schema.py` | pydantic 包装、按 `schema_version` 过滤预设、加载 sizing.py |
| `router.py` | `backend/app/blender/router.py` | `GET /api/blender/schema` 的组装 |
| `build_shell.py` | `blender/build_shell.py` | Blender 侧构建入口（import 同一份 sizing.py） |
| `test_blender.py` | `backend/tests/test_blender.py` | 契约断言 |
| `blenderApi.ts` / `BlenderPage.tsx` | `frontend/src/features/blender/` | 前端消费 |
| `presets/` | `blender/params/presets/` | 预设 JSON 目录 |

本章的 `path:line` 均为当前工作树行号；"实测"均由系统 Python 3.14 直接运行 `sizing.py`，无第三方依赖，命令见 3.2 与 3.4。

### 3.1 注册表顶层结构与字段语义

`schema.json` 顶层只有 6 个键：`schema_version`、`reference_mm`、`tiers`、`scale_range`、`groups`、`params`（schema.json:2-971）。注册表是纯数据：`sizing.load_schema()` 仅执行 `json.load`（sizing.py:20-22），不生成也不校验 JSON Schema，注册表内也不描述任何跨参数约束。

| 字段 | 类型 | 当前值 | 语义 | 消费方 / 证据 |
| --- | --- | --- | --- | --- |
| `schema_version` | int | `1` | 注册表版本。快照版本警告与预设过滤都只比较该整数 | schema.json:2；sizing.py:25-29；schema.py:57-64 |
| `reference_mm` | object | width `236.9` / depth `243.3` / height `284.7` | s=1 时的壳体外廓基准三维（mm）；`required_mm` 比例、`actual_mm`、`neck` 都以它为基准 | schema.json:3-7；sizing.py:132-133,157,182,196 |
| `tiers` | object | `lite: 0.92` / `standard: 1.0` / `extra: 1.09` | 命名档位到 s 的映射；`custom` 不在表内，由 3.4 连续取整计算 | schema.json:8-12；sizing.py:134,164,170 |
| `scale_range` | `[float, float]` | `[0.85, 1.3]` | s 的闭区间夹取上下限 | schema.json:13-16；sizing.py:135,165-167 |
| `groups` | array[12] | `{key, label, label_en}` | UI 折叠分组的顺序与中英文名；分组只决定展示归属，不参与校验 | schema.json:17-78；BlenderPage.tsx:105-111 |
| `params` | array[64] | 参数条目 | 参数注册表主体，条目字段见下表 | schema.json:79-971 |

`params[]` 条目字段（字段全集来自 schema.json 实际键；测试还固定禁止若干旧字段，见本节末）：

| 字段 | 出现条件 | 类型 | 语义与运行时行为 | 证据 |
| --- | --- | --- | --- | --- |
| `key` | 必选 | str | 参数唯一键，形如 `group.name`；即快照 `params` map 的键，不存在嵌套结构 | schema.json:81；sizing.py:47 |
| `group` | 必选 | str | 指向 `groups[].key` 的 UI 分组；不要求等于 key 前缀（3.1 末） | schema.json:82；BlenderPage.tsx:105-111 |
| `type` | 必选 | enum | 六种：`float` / `int` / `enum` / `bool` / `string` / `multi`，决定 `_coerce` 分支 | sizing.py:66,72-113 |
| `min` / `max` | 数值型必选（当前 53/53） | float | 闭区间夹取边界；`enum`/`multi` 用 `options` 而非区间 | sizing.py:80-86 |
| `step` | 数值型必选（当前 53/53） | float | 仅 UI 输入步进与档位粒度提示；**validate 不校验取值是否为 step 的整数倍**（实测 0.037 通过） | schema.json:100-102；BlenderPage.tsx:296,309；sizing.py:80-91 |
| `options` | `enum`/`multi` 必选 | array | 合法取值闭集；enum 的结果是其中某个**原值对象**，multi 按 options 顺序过滤 | sizing.py:92-102 |
| `default` | 必选（64/64 都有） | 任意 | 缺省填充值与非法输入回退值；`null` 仅出现在 nullable 参数上 | sizing.py:32-33,68-113 |
| `nullable` | 可选 | bool | `true` 时额外接受 JSON `null` 并原样保留（当前 9 个参数，见表 3-2） | sizing.py:68-71 |
| `unit` | 可选 | str | 仅语义/UI 单位（`mm`、`°`、空串表示无量纲），**不做单位换算** | BlenderPage.tsx:261 |
| `max_length` | `string` 必选 | int | 字符串截断长度（当前均为 24） | sizing.py:107-111 |
| `readonly` | 可选 | bool | `true` 时 validate 完全跳过该键、defaults 也不输出（当前 0 个） | sizing.py:33,55-56 |
| `scales_with_shell` | 除 `fit`/`output` 组外必选（当前 49 个声明） | bool | **纯声明字段**：标明值处于 s=1 参考空间/随壳缩放；运行时无代码读取，构建缩放由 `apply.py` 的 VSK 等比缩放节点组实现，测试只强制其存在性 | apply.py:20,75-78；test_blender.py:86-87 |
| `label` / `label_en` / `description` | 必选 | str | 展示与文档元数据；`description` 允许空串 | schema.json:91-93 等 |

**表 3-1 参数分组（schema.json:17-78）**

| # | group | 中文 label | label_en | 参数数 | 本组 key 前缀 |
| ---: | --- | --- | --- | ---: | --- |
| 1 | `size` | 尺寸档位 | Size | 5 | `base.` |
| 2 | `fit` | 佩戴者数据 | Wearer | 11 | `base.` / `fit.` / `structure.` |
| 3 | `face` | 捏脸 | Face shape | 7 | `face.` |
| 4 | `eyes` | 眼孔 | Eye holes | 15 | `eye.` |
| 5 | `nose` | 鼻子 | Nose | 2 | `nose.` |
| 6 | `mouth` | 嘴 | Mouth | 3 | `mouth.` |
| 7 | `view` | 视孔 | View holes | 3 | `view.` |
| 8 | `ears` | 耳朵 | Ears | 2 | `ears.` |
| 9 | `structure` | 结构 | Structure | 7 | `structure.` |
| 10 | `text` | 刻字 | Engraving | 4 | `text.` |
| 11 | `lashes` | 睫毛 | Lashes | 1 | `lashes.` |
| 12 | `output` | 输出 | Output | 4 | `output.` |

合计 **12** 个分组、**64** 个参数。`group` 是 UI 折叠分组的字段，不一定等于 key 前缀所在的语义域：`base.chin_gap_mm` 的 group 是 `fit`，`structure.face_clearance_mm` 也归 `fit`（schema.json:236-260）；`base.` 前缀的参数分散在 `size` 与 `fit` 两组。

**表 3-2 注册表字段覆盖统计（由 schema.json 实时计算）**

| 统计项 | 值 |
| --- | --- |
| 参数总数 | 64 |
| 类型分布 | `bool` 2、`enum` 3、`float` 51、`int` 2、`multi` 3、`string` 3 |
| `nullable: true` | 9 个：`base.face_width_mm`、`base.head_depth_mm`、`base.face_height_mm`、`fit.head_circumference_mm`、`fit.head_width_mm`、`fit.head_height_mm`、`fit.shoulder_width_mm`、`fit.ipd_mm`、`view.spacing_mm` |
| `readonly: true` | 0 个（sizing.py:33,55-56 的分支保留，当前不命中） |
| 缺省 `default` | 0 个（即所有参数都有 default） |
| 省略 `scales_with_shell` | 15 个（所在分组：`fit`、`output`）；其余 49 个显式声明 true/false |

跨层契约与固定性质：

- **同一实现**：后端按路径动态加载 `sizing.py`（schema.py:32-46，脚本目录由 `BLENDER_SCRIPTS_DIR` 配置，默认 `blender`，config.py:100），Blender 构建直接 import（build_shell.py:26）；因此 HTTP 与 Blender 两侧的夹取、派生逐位一致。
- **无旧注解字段**：注册表没有 `sources` / `affects` / `blender` 键，测试显式断言其不存在（test_blender.py:82-83）；参数取值来源记录在**快照级** `source: "manual"|"agent"`（schema.py:79）。
- **无 JSON Schema 生成物**：仓库中没有由 schema.json 生成的 JSON Schema 脚本或产物；机器可读形态就是 `GET /api/blender/schema` 原样返回的 schema.json（router.py:71-74），前端用 zod 在运行时解析（blenderApi.ts:5-28）。
- **顺序即 UI 顺序**：groups 顺序决定折叠面板顺序，组内按 params 声明顺序渲染（BlenderPage.tsx:105-111）。
- **测试钉死的契约**（test_blender.py:73-87）：`structure.neck_opening_mm` 必须不存在；条目不得含 `affects`/`sources`/`blender`；除 `fit`/`output` 组外的参数必须有 `scales_with_shell`；预设 id 必须包含 `standard`/`lite`/`extra`/`example-wearer` 且版本与注册表一致。

### 3.2 全参数总表（64 行）

表 3-3 由脚本从 `schema.json` 生成后原样嵌入，不是手抄；修改注册表后重跑即可同步。生成命令（仓库根目录，系统 Python 3.14 即可，无第三方依赖）：

```powershell
python docs/spec-drafts/gen_flat_table.py
# 产物：docs/spec-drafts/gen/flat-tables.md（表 3-1/3-2/3-3/3-6 均为其节选，按本节编号嵌入）
```

列语义：`范围 / options` 对数值型是闭区间 `min–max`，对 enum/multi 是合法取值集合；`step` 是 UI 步进提示（validate 不校验，见 3.3）；`nullable`/`unit`/`scales_with_shell` 的解释见 3.1 字段表；`description 关键语义` 为注册表原文（超过 96 字符的条目截断加 `…`）。

| key | group | type | 范围 / options | step | default | nullable | unit | max_length | scales_with_shell | 中文 label | description 关键语义 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `base.size_tier` | `size` | `enum` | `lite` / `standard` / `extra` / `custom` | — | `"standard"` | 否 | — | — | 否 | 尺寸档位 | lite 0.92 / standard 1.00 / extra 1.09；custom 按需求下限连续向上取整 |
| `base.scale_step` | `size` | `float` | 0.01–0.05 | `0.01` | `0.01` | 否 | — | — | 否 | 取整步长 | custom 档位时缩放系数 s 向上取整的步长 |
| `base.face_width_mm` | `size` | `float` | 180–320 | `0.5` | `null` | 是 | `mm` | — | 否 | 宽度需求下限 | 外壳宽度的需求下限；留空时由佩戴者数据推导，再空则取基准 236.9 |
| `base.head_depth_mm` | `size` | `float` | 180–320 | `0.5` | `null` | 是 | `mm` | — | 否 | 深度需求下限 | 外壳前后深度的需求下限；留空规则同上（基准 243.3） |
| `base.face_height_mm` | `size` | `float` | 220–360 | `0.5` | `null` | 是 | `mm` | — | 否 | 高度需求下限 | 壳底沿到壳顶的需求下限；留空规则同上（基准 284.7） |
| `fit.head_circumference_mm` | `fit` | `float` | 450–750 | `1` | `null` | 是 | `mm` | — | （省略） | 头围 | 与头宽、头高三项都填写后才推导需求下限 |
| `fit.head_width_mm` | `fit` | `float` | 130–230 | `1` | `null` | 是 | `mm` | — | （省略） | 裸头宽 | 裸头最宽处 |
| `fit.head_height_mm` | `fit` | `float` | 180–290 | `1` | `null` | 是 | `mm` | — | （省略） | 头高 | 下巴到头顶 |
| `fit.pad_side_mm` | `fit` | `float` | 20–40 | `1` | `30` | 否 | `mm` | — | （省略） | 左右海绵垫 | 单侧厚度 |
| `fit.pad_top_mm` | `fit` | `float` | 20–50 | `1` | `35` | 否 | `mm` | — | （省略） | 顶部垫层 | — |
| `fit.pad_back_mm` | `fit` | `float` | 15–40 | `1` | `25` | 否 | `mm` | — | （省略） | 后脑海绵垫 | — |
| `base.chin_gap_mm` | `fit` | `float` | 5–20 | `0.5` | `10` | 否 | `mm` | — | （省略） | 下巴间隙 | 壳底沿到下巴尖 |
| `structure.face_clearance_mm` | `fit` | `float` | 0–20 | `0.5` | `8` | 否 | `mm` | — | （省略） | 面部空间 | 深度方向的面部固有空间 |
| `fit.shoulder_width_mm` | `fit` | `float` | 300–600 | `1` | `null` | 是 | `mm` | — | （省略） | 肩宽 | 只用于肩宽比校验 |
| `fit.wig_mm` | `fit` | `float` | 10–40 | `1` | `25` | 否 | `mm` | — | （省略） | 假发厚度 | 每侧，只用于肩宽比校验 |
| `fit.ipd_mm` | `fit` | `float` | 54–74 | `0.5` | `null` | 是 | `mm` | — | （省略） | 瞳距 | 填写后作为视孔间距的默认值 |
| `face.slide` | `face` | `float` | -1.5–2.0 | `0.01` | `0` | 否 | — | — | 是 | 滑移脸型 | Pulsar 捏脸滑轨，0 为 Pulsar 原版脸型（作用范围已限制在面部，后脑不再形变） |
| `face.eye_close` | `face` | `float` | -0.2–1 | `0.01` | `0` | 否 | — | — | 是 | 闭眼程度 | Pulsar「睁眼大小」：0 睁眼，1 完全闭眼（睫毛跟随） |
| `face.cheek` | `face` | `float` | -0.2–1 | `0.01` | `0` | 否 | — | — | 是 | 腮帮子 | Pulsar 捏脸滑轨 |
| `face.lower_length_mm` | `face` | `float` | -20–30 | `0.5` | `0` | 否 | `mm` | — | 是 | 下半脸拉长 | 鼻尖以下平滑拉长，数值为下巴下移量（mm）。30 名近两年动漫游戏角色的 AI 参考：均值约 +18，标准差约 5；只作用于脸前部 |
| `face.lower_recede_mm` | `face` | `float` | -10–20 | `0.5` | `0` | 否 | `mm` | — | 是 | 下半脸后收 | 鼻尖以下向后收，数值为下巴后移量（mm）。30 名角色参考：均值约 +9，标准差约 3；只作用于脸前部 |
| `face.jaw_width_mm` | `face` | `float` | -20.0–10 | `0.5` | `0` | 否 | `mm` | — | 是 | 下颌宽度 | 下颌角和两侧向外（正）或向内（负）平移，单侧 mm；中线、嘴部和下巴尖不动，负值会把 U 形下颌收成 V 形。30 名角色参考约 +4；2026-10-16 下限 -10→-20（Miku … |
| `face.mouth_open` | `face` | `float` | 0–1.2 | `0.01` | `0` | 否 | — | — | 是 | 张嘴大小 | Pulsar 捏脸滑轨 |
| `eye.offset_x_mm` | `eyes` | `float` | -20–20 | `0.5` | `0` | 否 | `mm` | — | 是 | 眼孔横移 | 正值向中线（眼距减小），参考尺寸下的值 |
| `eye.offset_z_mm` | `eyes` | `float` | -20–20 | `0.5` | `0` | 否 | `mm` | — | 是 | 眼孔升降 | 正值向上 |
| `eye.width_scale` | `eyes` | `float` | 0.6–1.6 | `0.01` | `1` | 否 | — | — | 是 | 眼孔宽倍率 | 绕眼孔中心 |
| `eye.height_scale` | `eyes` | `float` | 0.6–1.6 | `0.01` | `1` | 否 | — | — | 是 | 眼孔高倍率 | 绕眼孔中心 |
| `eye.tilt_deg` | `eyes` | `float` | -15–15 | `0.5` | `0` | 否 | `°` | — | 是 | 眼孔倾角 | 吊梢/垂眼 |
| `eye.outer_corner_z_mm` | `eyes` | `float` | -10–10 | `0.5` | `0` | 否 | `mm` | — | 是 | 外眼角升降 | 只动外眼角：+ 上挑 / − 下垂；眼环中心到外角按 smoothstep 渐变，内眼角不动 |
| `eye.inner_corner_z_mm` | `eyes` | `float` | -10–10 | `0.5` | `0` | 否 | `mm` | — | 是 | 内眼角升降 | 只动内眼角：+ 升 / − 降；外眼角不动 |
| `eye.outer_corner_x_mm` | `eyes` | `float` | -10–10 | `0.5` | `0` | 否 | `mm` | — | 是 | 外眼角外延 | 外眼角水平移动：+ 向外拉长眼尾 / − 内收；内眼角不动 |
| `eye.upper_lid_arc_mm` | `eyes` | `float` | -10–10 | `0.5` | `0` | 否 | `mm` | — | 是 | 上眼睑弧度 | 上眼睑中段升降：+ 更圆 / − 更平；两个眼角不动 |
| `eye.lower_lid_arc_mm` | `eyes` | `float` | -10–10 | `0.5` | `0` | 否 | `mm` | — | 是 | 下眼睑弧度 | 下眼睑中段升降：+ 上抬更平 / − 下沉更深；两个眼角不动 |
| `eye.upper_peak_shift_mm` | `eyes` | `float` | -10–10 | `0.5` | `0` | 否 | `mm` | — | 是 | 上眼睑峰位 | 上眼睑最高点偏外(+)/偏内(−)：外侧抬、内侧压，数值为最大位移 |
| `eye.lower_peak_shift_mm` | `eyes` | `float` | -10–10 | `0.5` | `0` | 否 | `mm` | — | 是 | 下眼睑峰位 | 下眼睑最低点偏外(+)/偏内(−)：外侧压、内侧抬，数值为最大位移 |
| `eye.inner_corner_x_mm` | `eyes` | `float` | -10–10 | `0.5` | `0` | 否 | `mm` | — | 是 | 内眼角水平 | 内眼角水平移动：+ 向鼻侧拉长 / − 外收；外眼角不动 |
| `eye.outer_sharp` | `eyes` | `float` | 0–1 | `0.05` | `0` | 否 | （无量纲） | — | 否 | 外眼角锐度 | 外眼角变尖：0 = Pulsar 圆角，1 = 尖角（收拢 + 折痕） |
| `eye.inner_sharp` | `eyes` | `float` | 0–1 | `0.05` | `0` | 否 | （无量纲） | — | 否 | 内眼角锐度 | 内眼角变尖：0 = Pulsar 圆角，1 = 尖角（收拢 + 折痕） |
| `nose.tip_height_mm` | `nose` | `float` | -10–10 | `0.5` | `0` | 否 | `mm` | — | 是 | 鼻尖高度 | 整个鼻子沿脸面上移(+)/下移(−)，数值为细分后鼻尖实际位移；嘴和眼睛基本不动 |
| `nose.tip_protrusion_mm` | `nose` | `float` | -10–10 | `0.5` | `0` | 否 | `mm` | — | 是 | 鼻尖突出 | 鼻子更挺(+)/更平(−)：按鼻子起伏比例缩放，数值为鼻尖前后位移；鼻子起伏约 21 mm，−10 约减半 |
| `mouth.width_scale` | `mouth` | `float` | 0.6–2 | `0.01` | `1` | 否 | — | — | 是 | 嘴宽倍率 | 沿头壳曲面拉伸嘴线 |
| `mouth.smile_deg` | `mouth` | `float` | -20–20 | `0.5` | `0` | 否 | `°` | — | 是 | 嘴角上扬 | — |
| `mouth.offset_z_mm` | `mouth` | `float` | -10–10 | `0.5` | `0` | 否 | `mm` | — | 是 | 嘴Z位移 | 嘴（含唇部浮雕）沿脸面整体上移(+)/下移(-)，鼻子和下巴不动 |
| `view.spacing_mm` | `view` | `float` | 54–80 | `0.5` | `null` | 是 | `mm` | — | 否 | 视孔间距 | 绝对毫米，不随 s 缩放；留空时取瞳距，再空取 68.3 |
| `view.auto_fit` | `view` | `bool` | `true` / `false` | — | `true` | 否 | — | — | 否 | 视孔自动贴合 | 开：构建时把视孔贴到睫毛件上沿（开口 100%、藏在睫毛后）；关：使用下面的手动升降 |
| `view.offset_z_mm` | `view` | `float` | -10–10 | `0.1` | `0` | 否 | `mm` | — | 否 | 视孔升降 | 仅在关闭自动贴合时生效；真实毫米，正值向上，不随 s 缩放 |
| `ears.offset_z_mm` | `ears` | `float` | -20–20 | `0.5` | `0` | 否 | `mm` | — | 是 | 耳朵升降 | 相对 Pulsar 原位（参考尺寸） |
| `ears.tilt_deg` | `ears` | `float` | -30–30 | `0.5` | `0` | 否 | `°` | — | 是 | 耳朵外撇 | 正值外撇 |
| `structure.wall_thickness_mm` | `structure` | `float` | 1.5–5 | `0.05` | `2.62` | 否 | `mm` | — | 否 | 壁厚 | 真实毫米，不随 s |
| `structure.split_position` | `structure` | `float` | 0–0.85 | `0.01` | `0.78` | 否 | — | — | 是 | 前后分割位置 | Pulsar「前后基准值」，归一化位置 |
| `structure.lock_type` | `structure` | `enum` | `0` / `1` | — | `1` | 否 | — | — | 否 | 锁类型 | Pulsar 锁件样式 0 / 1 |
| `structure.lock_offset_mm` | `structure` | `float` | 0–30 | `0.5` | `11` | 否 | `mm` | — | 否 | 锁深度位移 | 锁件沿左右方向的位移 |
| `structure.back_fillet` | `structure` | `float` | 0–5 | `0.1` | `0` | 否 | — | — | 否 | 后壳圆角位置 | Pulsar「圆角位置」原参数 |
| `structure.drain_holes` | `structure` | `int` | 0–29 | `1` | `29` | 否 | — | — | 否 | 后壳散热孔数 | 后壳打洞孔数（按从上到下保留），29 = Pulsar 原样全部 |
| `structure.remesh_mm` | `structure` | `float` | 0.05–0.5 | `0.01` | `0.1` | 否 | `mm` | — | 否 | 视孔重构体素 | 真实毫米 |
| `text.front` | `text` | `string` | ≤24 字符 | — | `"E.N.S.O"` | 否 | — | `24` | 否 | 前壳文字 | — |
| `text.back` | `text` | `string` | ≤24 字符 | — | `"VER 1.0"` | 否 | — | `24` | 否 | 后壳文字 | — |
| `text.eyeline` | `text` | `string` | ≤24 字符 | — | `"xx"` | 否 | — | `24` | 否 | 眼线文字 | — |
| `text.eyeline_engrave` | `text` | `bool` | `true` / `false` | — | `false` | 否 | — | — | 否 | 眼线刻字 | — |
| `lashes.style` | `lashes` | `enum` | `0`–`15`（16 项） | — | `0` | 否 | — | — | 是 | 睫毛样式 | 0–2 为 Pulsar 原有三套；3–15 为预设 眼线1–13（按 眼线11→睫毛 的手调拟合放到本头壳上，绑定睫毛形变笼） |
| `output.views` | `output` | `multi` | `front` / `three_quarter` / `side` / `back` | — | `["front", "three_quarter", "side"]` | 否 | — | — | （省略） | 渲染视图 | — |
| `output.render_px` | `output` | `int` | 256–2048 | `64` | `1280` | 否 | — | — | （省略） | 渲染尺寸 | 正方形边长 |
| `output.export_formats` | `output` | `multi` | `glb` / `stl` | — | `["glb", "stl"]` | 否 | — | — | （省略） | 导出格式 | STL 为毫米单位 |
| `output.parts` | `output` | `multi` | `front_shell` / `back_shell` / `eyeline` | — | `["front_shell", "back_shell", "eyeline"]` | 否 | — | — | （省略） | 导出部件 | 前壳 / 后壳 / 眼线件（均为布尔后的可打印实体） |

共 **64** 行。`unit` 为空串的 `eye.outer_sharp` / `eye.inner_sharp` 表示无量纲（schema.json:577-603）；`max_length` 只对 `string` 声明。

⚠️ 参数集合与旧设计稿差异很大，详见 3.5 末尾的差异汇总表：旧稿 §4.2 的 46 个参数键中 30 个已不存在、16 个保留（其中 7 个范围/默认/语义已变）；当前注册表另有 48 个旧稿没有的键（对照 `docs/plans/blender-procedural.md` §4.2，该稿首行已声明"设计稿，未实施"）。

### 3.3 validate 与 _coerce 语义

`sizing.validate(schema, params)` 是唯一入口（sizing.py:40），契约是**永不因坏值抛异常**：越界夹取、非法 enum/类型回落到默认、未知 key 丢弃，每个改动都写入 warnings（sizing.py:41-45）。处理顺序如下：

1. `params = dict(params or {})`，None 视为空（:46）；以 `{p["key"]: p}` 建立索引（:47）。
2. `clean = defaults(schema)`：先填入**所有非只读参数**的 default，列表默认值做浅拷贝（:32-33,36-37,48）。
3. 按输入 map 的迭代顺序逐项处理（:50）：未知 key → 追加警告并丢弃（:51-54）；已知但 `readonly` → 静默跳过（:55-56）。
4. `_coerce(p, value)` 返回 `(ok, coerced, note)`（:57）；note 非空则追加 `f"{key}: {note}"`（:58-59）；只有 `ok=True` 才覆盖 clean（:60-61）。
5. warnings 顺序 = 输入顺序；后端在此后再把**快照版本警告插到 index 0**、把 resolve 的 `notes` 追加到尾部（schema.py:94-101；构建侧同序：build_shell.py:70-75）。

`_coerce` 的类型分派是**顺序敏感**的，必须按实现顺序理解（sizing.py:65-113）：

| # | 情形 | 处理逻辑 | 结果 | 精确警告文案（前缀 `{key}: ` 由 :59 追加） | 行号 |
| ---: | --- | --- | --- | --- | --- |
| 1 | `value is None` | 先于类型分派处理；nullable 才允许 | null 保留 / 否则 default | nullable：无；否则 `不可为空，已用默认值` | :68-71 |
| 2 | float/int，bool 或非数值 | bool 先进入"尝试 float()"分支：`True→1.0`、`False→0.0` **静默通过**；数值字符串 `"0.5"→0.5` 也静默通过 | 转成 float | 转换失败时 `非数字 {value!r}，已用默认值` | :73-77 |
| 3 | float/int，非有限数 | `NaN`/`Infinity` 不参与夹取 | default | `非有限数，已用默认值` | :78-79 |
| 4 | float/int，越界 | 闭区间夹取，先下界后上界 | 边界值 | `{value} 低于下限 {lo}，已夹取` / `{value} 高于上限 {hi}，已夹取` | :80-86 |
| 5 | int 取整 | `v != int(v)` 时提示，再 `int(round(v))`（Python 银行家舍入） | int | `{value} 非整数，已取整` | :87-90 |
| 6 | enum | `value == option or str(value) == str(option)`，命中即返回**原 option 对象** | option 原值 | `非法选项 {value!r}，已用默认值` | :92-96 |
| 7 | multi，非 list/tuple | 回落默认 | default | `应为列表，已用默认值` | :97-99 |
| 8 | multi，list | 只保留 options 中的值，结果按 **options 顺序**输出并去重；`dropped` 按输入顺序记录 | 过滤后的 list（空列表 `[]` 合法保留） | 有 dropped 时才 `已忽略非法选项 {dropped}` | :100-102 |
| 9 | bool | 只接受真正的 JSON bool；`0`/`1`/`"true"` 都不接受 | bool | `非布尔值 {value!r}，已用默认值` | :103-106 |
| 10 | string | 任意值 `str(value)` 后截断到 max_length | str | `超过 {limit} 字符，已截断` | :107-112 |
| 11 | 未知 type | 防御分支，当前 schema 不可达 | 保持 default | `未知类型 {kind}` | :113 |

实测陷阱（`python docs/spec-drafts/gen_flat_table.py --probe` 可复现；输入见每行 `input`）：

- **bool 在数值参数上被当数字**：`structure.drain_holes: true` → `1`，warnings 为空（:73-77 的 float() 转换成功）。
- **int 取整不是四舍五入**：`2.5 → 2`（`round(2.5)==2`）、`3.7 → 4`、`1280.6 → 1281`（:90）。
- **enum 用 `==` 与字符串双重比较**：`structure.lock_type: true`、`1.0`、`"1"` 都命中整型选项 `1` 且无警告（`True == 1`）；`lashes.style: "3"` → `3`；但字符串 enum 的 `base.size_tier: 1` 不命中 → `非法选项 1，已用默认值`（:93-96）。
- **multi 会重排并去重**：`["stl","front","front"]` → `["front"]`，仅对 `stl` 报警；`["front","front"]` → `["front"]` 无警告；`[]` → `[]` 合法（不回落默认）（:100-102）。
- **数字字符串静默通过**：`face.eye_close: "0.5"` → `0.5`，无警告；`"abc"` → `0` + `非数字 'abc'，已用默认值`（:73-77）。
- **step 不校验**：`base.scale_step: 0.037`（不在 0.01 网格上）通过，因为只做 min/max 夹取（:80-91）。
- **`fit.ipd_mm: 88`（旧稿默认值）→ 夹到 `74`**，说明当前范围已收窄（schema.json:289-301）。
- **readonly 当前无实例**：schema 中 0 个只读参数，因此 :33/:55-56 分支不会被命中；若未来加入，validate 输出**不含**该键。
- **`step`/`nullable`/`max_length` 之外的字段不参与校验**：注册表没有跨参数/组合合法性描述，"单参数合法 ≠ 组合合法"由 3.4 的 `meets` 与 `notes` 单独报告，而不是 `validate` 报错。

另外两点边界：`validate` 只保证单参数级容错，不校验 `step` 整数倍、不校验参数间关系（如壳宽是否满足佩戴者）；接口层的 `ParamSnapshot.params` 已由 pydantic 限定为 `dict[str, Any]`，非 map 的 params 在到达 `validate` 前即被 422 拒绝（schema.py:74-80；router.py:77-80）。

### 3.4 resolve 派生结果与算法

`sizing.resolve(schema, params)` 输入**已经 validate 的**参数 map，输出派生 dict（sizing.py:130-203）。契约：resolve 假设所有键存在，直接对原始 `{}` 调用会抛 `KeyError('base.size_tier')`（:159）；两条生产链路都先 validate 再 resolve（schema.py:90-97；build_shell.py:73-74）。后端把这个 dict 原样作为 `ValidatedParams.derived` 返回（schema.py:97-102），构建侧原样写入 `result.json` 的 `scale`（build_shell.py:78）。

**表 3-4 resolve 返回字段**

| 字段 | 类型 / 精度 | 生成方式 | 行号 |
| --- | --- | --- | --- |
| `tier` | str | 回显 `base.size_tier`（lite/standard/extra/custom） | :184 |
| `s_req` | float（4 位） | `max(required_mm[i] / REF[i])`，即满足需求下限所需的最小 s | :157-158,185 |
| `s` | float（4 位） | 档位 s 或 custom 连续取整值，夹取到 `scale_range` 后 `round(…,4)` | :160-168 |
| `step` | float \| null | 仅 custom 时为 `base.scale_step`，否则 null | :187 |
| `recommended_tier` | str | tiers 按 s 升序中第一个 `>= s_req-1e-9` 的档位；都不满足为 `"custom"` | :170,188 |
| `tightest_axis` | str | `s_req` 对应轴：`width` / `depth` / `height`（并列时取前序） | :157-158,189 |
| `required_mm` | [float×3]（1 位） | 每轴回退链：显式 `base.*` 需求 → 佩戴者推导值 → `reference_mm` | :153-156,190 |
| `derived_from_wearer` | [float×3] \| null | 佩戴者三项齐全时的推导结果（宽/深/高），否则 null | :138-149,191 |
| `actual_mm` | [float×3]（1 位） | `round(REF[i] * s, 1)`，s 后的实际外壳三维 | :182,192 |
| `meets` | bool | `s >= s_req - 1e-9`（用**取整后的 s** 比较） | :169,193 |
| `view_spacing_mm` | float（2 位） | 三级回退 `view.spacing_mm` → `fit.ipd_mm` → `68.3` | :174-180,194 |
| `view_spacing_source` | str | `"manual"` / `"ipd"` / `"default"`，对应上一行的回退级 | :175-180,195 |
| `neck` | object | `{minor_mm: round(130.1*s,1), major_mm: round(132.6*s,1)}`（s=1 基准见 :17） | :196 |
| `notes` | [str] | resolve 自己的提示：佩戴者数据不全 / s 超范围夹取 / 档位不满足需求下限 | :136,151,167,172,197 |
| `shoulder_ratio` | float（3 位） | 仅当 `fit.shoulder_width_mm` 为真值才出现：`肩宽 / (actual_mm[0] + 2*fit.wig_mm)`；**方向是"肩宽 ÷ 壳宽"** | :199-202 |

推导算法（按执行顺序）：

1. 读基准：`REF = (reference_mm.width, depth, height) = (236.9, 243.3, 284.7)`，tiers 与 `scale_range` 同取（:132-135）。
2. **佩戴者完整性**：头围、裸头宽、头高三项**全部非 null** 才算齐全（:138-139）。齐全时推导（:142-149）：
   - `W = fit.head_width_mm`
   - `depth_bare = head_depth_from_circumference(fit.head_circumference_mm, W)`
   - `derived = (W + 2*pad_side + 2*wall,  depth_bare + pad_back + wall + face_clearance,  head_height + pad_top + wall + chin_gap)`，其中 `wall = structure.wall_thickness_mm`。
   不全但有部分佩戴者数据 → `notes` 追加"佩戴者数据不全（头围/头宽/头高需同时填写），未推导需求下限"（:150-151），不参与推导。
3. `head_depth_from_circumference(c, width)`（:116-127）：半轴 `a = width/2`，在 `b ∈ [width/2, 2*width]` 上对 Ramanujan 椭圆周长公式二分 60 次，使周长逼近 `c`，返回直径 `2b`。实测 `head_depth_from_circumference(640, 180) = 226.1259`，`(750, 230) = 247.3079`。
4. **每轴需求回退**：`required[i] = 显式 base.* 需求值 if 非 null else derived[i] if 有推导 else REF[i]`（:153-156）。即手动值只覆盖它自己那一轴，其余轴仍按回退链。
5. `ratios = required[i] / REF[i]`，`s_req = max(ratios)`，`tightest_axis` 取最大比值所在轴（:157-158,189）。
6. **s 计算**：`tier == "custom"` 时 `s = ceil(round(s_req / base.scale_step, 6)) * base.scale_step`（连续向上取整，:160-162）；其他档位 `s = tiers[tier]`（:163-164），此时即使低于 `s_req` 也不改写 s，只记 `meets=false` 与推荐档位。
7. **夹取**：`s = min(max(s, 0.85), 1.3)`；若发生夹取，notes 追加 `缩放系数 {s:.3f} 超出 0.85–1.3，已夹取`（注意文案里的 s 是**夹取前**的值），最后 `s = round(s, 4)`（:165-168）。
8. `meets = (取整后的 s) >= s_req - 1e-9`；不满足时 notes 追加 `所选档位不满足需求下限（需要 s ≥ {s_req:.3f}），推荐 {recommended_tier}`（:169-172）。
9. `actual_mm = round(REF[i]*s, 1)`、`neck` 按 s 缩放、`view_spacing` 三级回退（:174-196），最后才追加条件字段 `shoulder_ratio`（:199-202）。

**实测样例 A：默认快照**（`POST /api/blender/validate {"params": {}}` 等价；warnings 为 `[]`，无 `shoulder_ratio` 键。JSON 仅调整排版，数值为实测原值）：

```json
{
  "tier": "standard", "s_req": 1.0, "s": 1.0, "step": null,
  "recommended_tier": "standard", "tightest_axis": "width",
  "required_mm": [236.9, 243.3, 284.7], "derived_from_wearer": null,
  "actual_mm": [236.9, 243.3, 284.7], "meets": true,
  "view_spacing_mm": 68.3, "view_spacing_source": "default",
  "neck": {"minor_mm": 130.1, "major_mm": 132.6}, "notes": []
}
```

解读：三项需求全部走 `REF` 回退（:153-156），`s_req = 1.0`；standard 档 s=1.0，`meets=true`；无 `view.spacing_mm` 与 `fit.ipd_mm`，视孔间距回退 68.3（:174-180）；无肩宽，故不产生 `shoulder_ratio`（:199-202）。

**实测样例 B：example-wearer 预设**（预设内容见 3.5；`sizing.validate` 后 `resolve`，warnings 为 `[]`）：

```json
{
  "tier": "custom", "s_req": 1.0758, "s": 1.08, "step": 0.01,
  "recommended_tier": "extra", "tightest_axis": "depth",
  "required_mm": [245.2, 261.7, 282.6],
  "derived_from_wearer": [245.2, 261.7, 282.6],
  "actual_mm": [255.9, 262.8, 307.5], "meets": true,
  "view_spacing_mm": 70.0, "view_spacing_source": "ipd",
  "neck": {"minor_mm": 140.5, "major_mm": 143.2}, "notes": [],
  "shoulder_ratio": 1.471
}
```

解读：佩戴者 640/180/235，三项齐全 → `derived` 为 `(180+30×2+2.62×2, 226.1259+25+2.62+8, 235+35+2.62+10) = (245.24, 261.75, 282.62)`，即 `required_mm` 四舍五入后 `[245.2, 261.7, 282.6]`（与后端契约断言 test_blender.py:136 一致）；最大比值为深度轴 `261.7/243.3 ≈ 1.0758`，custom 步长 0.01 向上取整得 `1.08`（:160-162），推荐档为 extra（:170）；`actual_mm = REF×1.08`；`fit.ipd_mm=70` 使视孔间距来源为 `ipd`；`shoulder_ratio = 450 / (255.852 + 25×2) = 1.471`（:199-202），注意**不是**它的倒数（旧稿 §4.1 的 "1:1.53" 是把大数写在前的另一种表述，见 3.5 ⚠️ 汇总）。

**实测样例 C：夹取上限**（佩戴者各项取 schema 上限：头围 750、头宽 230、头高 290、左右垫 40、顶部垫 50、后垫 40、下巴间隙 20、面部空间 20、壁厚 5，custom/0.01）：

```text
s_req=1.3508  s=1.3  recommended_tier=custom  tightest_axis=width  meets=false
notes = ["缩放系数 1.360 超出 0.85–1.3，已夹取",
         "所选档位不满足需求下限（需要 s ≥ 1.351），推荐 custom"]
```

此例说明两条规则：custom 先向上取整到 1.36，再被 `scale_range` 夹到 1.3；`meets` 按夹取后的 s 比较，因此为 false（:165-172）。

复现命令（同时打印样例 A/B/C 与辅助量）：

```powershell
python docs/spec-drafts/gen_flat_table.py --measure
```

### 3.5 预设标准

**文件格式**：`presets/*.json` 是普通 JSON 对象，字段为 `schema_version`（int）、`name`（str）、`params`（map，键为注册表 key）；`params` 是**增量**而非完整快照，只需写与默认不同的键。示例（`presets/standard.json`）：

```json
{"schema_version": 1, "name": "Standard（基准 s = 1.00）", "params": {"base.size_tier": "standard"}}
```

**加载与过滤规则**（后端唯一入口 `load_presets()`，schema.py:56-71）：

1. 取当前注册表版本 `current = load_schema()["schema_version"]`（schema.py:57）。
2. 遍历 `params/presets/*.json`（按文件名排序，schema.py:59），逐文件 `json.loads`（:60）。
3. 取 `version = data.get("schema_version")`；`version != current` 时**跳过**并通过 logger 记录 warning（:61-64）。缺失版本（`None`）同样会被跳过。实测 warning 文本为 `跳过过期预设 stale.json：schema_version=999，当前 1`，测试用 caplog 校验该日志存在且 stale 不出现在返回列表（test_blender.py:90-114）。
4. 返回项：`id = path.stem`（文件名去扩展名）、`name = data.get("name", path.stem)`、`schema_version`、`params = data.get("params", {})`（:65-70）。因此**id 由文件名决定**，改名即改 id；`name` 仅供展示。
5. 预设加载时**不做参数校验**：非法参数值不会被拒，只会在前端应用后由 `/validate` 夹取并给出 3.3 的警告。注意 `load_presets` 没有对 JSON 语法/结构做 try/except，损坏的预设会让 `GET /api/blender/schema` 直接 500（router.py:71-74 的 503 包装只覆盖 `load_schema`）。

**表 3-6 预设目录快照（blender/params/presets/*.json）**

| 文件 | id（= stem） | name | schema_version | params 键 |
| --- | --- | --- | ---: | --- |
| `example-wearer.json` | `example-wearer` | 示例佩戴者（源计划 §4.1，按需求下限连续取整） | 1 | `base.size_tier`、`base.scale_step`、`fit.head_circumference_mm`、`fit.head_width_mm`、`fit.head_height_mm`、`fit.pad_side_mm`、`fit.pad_top_mm`、`fit.pad_back_mm`、`base.chin_gap_mm`、`fit.shoulder_width_mm`、`fit.wig_mm`、`fit.ipd_mm` |
| `extra.json` | `extra` | Extra（s = 1.09） | 1 | `base.size_tier` |
| `lite.json` | `lite` | Lite（s = 0.92） | 1 | `base.size_tier` |
| `standard.json` | `standard` | Standard（基准 s = 1.00） | 1 | `base.size_tier` |

当前 4 个预设内容要点：`lite` / `standard` / `extra` 都只写 `base.size_tier` 一个键（等价于命名档位快捷方式）；`example-wearer` 写 12 个键（custom + 0.01 步长、佩戴者 640/180/235、垫层 30/35/25、下巴间隙 10、肩宽 450、假发 25、瞳距 70），是 3.4 样例 B 的输入来源。

**前端应用方式**：`GET /api/blender/schema` 返回 `{schema, presets}`（router.py:71-74），前端用 zod 解析（blenderApi.ts:137-140；其中 `presetSchema` 只取 id/name/params，schema_version 在类型层被丢弃，:30-34）。下拉框按 `preset.name` 展示、以 `preset.id` 为值（BlenderPage.tsx:167-182）；选中后执行 `setParams({ ...baseline(), ...preset.params })`（:117-120），其中 `baseline()` 来自后端 `POST /validate {}` 填好的默认参数（:40-48,67-71；失败时回退到 zod 默认值 `defaultParams`，blenderApi.ts:170-177）。随后防抖调用 `/validate` 重新夹取并刷新派生值（BlenderPage.tsx:73-90）。要点：预设以**默认基线 + 增量**的整体替换语义应用（切换预设会重置其余参数）；preset 不触发构建、不写服务端状态。

**⚠️ 与 `docs/plans/blender-procedural.md` 的差异汇总**（该稿首行声明"状态：设计稿，未实施"，:1-4；以下均为旧稿与当前实现不一致处）：

| ⚠️ 旧稿位置 | 旧稿说法 | 当前实现 | 证据 |
| --- | --- | --- | --- |
| :50-64 | 参数条目含 `sources` / `affects` 注解 | 两个字段都不存在，测试显式禁止 | schema.json:79-971；test_blender.py:82-83 |
| :47 | "UI 面板和 Agent 工具的 JSON Schema 都从它生成" | 无 JSON Schema 生成脚本/产物；前端 zod 运行时解析，后端原样返回 | blenderApi.ts:5-28；router.py:71-74 |
| :197 | "注册表的 pydantic 模型…与 schema.json 同源生成" | pydantic 模型是手写的通用包装（ParamSnapshot/ValidatedParams），校验在 sizing.py | schema.py:74-103；sizing.py:40-113 |
| :82-165 | §4.2 列 46 个参数键 | 30 个已删除、16 个保留（其中 7 个范围/默认/语义已变）；当前 64 键中 48 个是新增 | schema.json:79-971 |
| :144 | `structure.neck_opening_mm` float 120–220，default 180 | 参数已删除；neck 仅是按 s 缩放的**报告值** | test_blender.py:80；sizing.py:17,196 |
| :143/:150/:149 | wall 2.5 / remesh 0.5–4 default 1.5 / drain_holes 0–10 default 4 | wall default 2.62；remesh 0.05–0.5 default 0.1；drain_holes 0–29 default 29（改语义为后壳散热孔） | schema.json:741-753,821-834,808-820 |
| :146-148 | `structure.split` enum / `split_height_mm` / `reg_pins` | 改为 `structure.split_position` float 0–0.85 default 0.78，其余无对应 | schema.json:754-766 |
| :89-94 | `base.face_width_mm` 等 3 个外形值为具体默认（245/283/262） | 改为 nullable「需求下限」，默认 null，由佩戴者/基准推导 | schema.json:109-153；sizing.py:153-156 |
| :93-99 | `base.profile_*` / `relief_depth_mm` / `cross_section_roundness` | 全部不存在；造型改由 Pulsar 捏脸滑轨（face.*）与眼睑/眼角参数承担 | schema.json:302-603 |
| :105-112 | `eye.hole_width_mm` / `hole_height_mm` / `interpupillary_mm` / `center_height_mm` / `socket_*` / `dome_bulge_mm` | 均不存在；瞳距改 `fit.ipd_mm`(54–74, nullable) 且只用于视孔间距回退 | schema.json:289-301；sizing.py:174-180 |
| :77 | 瞳距 88（animegao 放大值） | 当前 `fit.ipd_mm` 上限 74，88 会被夹到 74；默认视孔间距回退 68.3 | 实测见 3.3；sizing.py:14,174-180 |
| :126-134 | `ears.style` / `position_z_mm` / `scale` / `thickness_mm` | 只剩 `ears.offset_z_mm`(±20) / `ears.tilt_deg`(±30)，default 均为 0 | schema.json:712-739 |
| :154-161 | `appearance.*` 4 个材质/贴图参数 | 不存在（注册表无 appearance 组） | schema.json:17-78 |
| :67-78 | 肩宽校验写成 "(壳外宽 245 + 假发 25×2) / 肩宽 450 ≈ 1:1.53" | resolve 输出 `肩宽 / (壳宽 + 2×假发)`：旧数值下 450/295≈1.521，example-wearer 实测 1.471；**大数在前，不是倒数** | sizing.py:199-202 |
| :68-78 | 推导结果 壳外宽 245 / 深 262 / 高 283（壁厚 2.5） | 公式同构但壁厚默认 2.62，example-wearer 实测 245.2 / 261.7 / 282.6 | sizing.py:145-149；3.4 样例 B |
| :152 | `fit.pad_*` / `base.chin_gap_mm` "运行时不做联动换算" | 当前 resolve 用它们参与需求下限推导（不直接改几何，但会改变 s） | sizing.py:145-149 |
| :41-42 | 不依赖仓库里的二进制 `.blend` 模板 | 当前构建必须打开 base `.blend`（详见 §5），本章只说明注册表本身不引用模板 | build_shell.py:64-65；config.py:99 |
| :195 | 预设示例为「标准美少女壳 / 圆脸壳」 | 当前为 lite / standard / extra / example-wearer 4 个 | 表 3-6；presets/ |

未标注项（与旧稿一致）：快照字段 `{schema_version, params, source, note}`（旧稿 :169 与 schema.py:74-80 一致）；`output.views` / `output.render_px` / `output.export_formats` 的默认值一致；`fit.pad_side_mm` / `fit.pad_top_mm` / `fit.pad_back_mm` / `base.chin_gap_mm` / `eye.tilt_deg` / `ears.tilt_deg` 的范围与默认值一致。
