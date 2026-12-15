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

合计 **12** 个分组、**64** 个参数。注意 `group` 是 UI 折叠分组的字段，不一定等于 key 前缀所在的语义域（例：`base.chin_gap_mm` 的 group 是 `fit`，schema.json:236-260）。

**表 3-2 注册表字段覆盖统计（由 schema.json 实时计算）**

| 统计项 | 值 |
| --- | --- |
| 参数总数 | 64 |
| 类型分布 | `bool` 2、`enum` 3、`float` 51、`int` 2、`multi` 3、`string` 3 |
| `nullable: true` | 9 个：`base.face_width_mm`、`base.head_depth_mm`、`base.face_height_mm`、`fit.head_circumference_mm`、`fit.head_width_mm`、`fit.head_height_mm`、`fit.shoulder_width_mm`、`fit.ipd_mm`、`view.spacing_mm` |
| `readonly: true` | 0 个（当前注册表无只读参数，sizing.py:33/55-56 的分支保留但未命中） |
| 缺省 `default` | 0 个 |
| 省略 `scales_with_shell` | 15 个（所在分组：`fit`、`output`）；其余 49 个显式声明 true/false |

**表 3-3 全参数总表（64 行，按 schema.json 声明顺序）**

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

共 **64** 行。`unit` 为空字符串表示无量纲（`eye.outer_sharp` / `eye.inner_sharp`，schema.json:577-603）；`max_length` 只对 `string` 类型声明。

**表 3-6 预设目录快照（blender/params/presets/*.json）**

| 文件 | id（= stem） | name | schema_version | params 键 |
| --- | --- | --- | ---: | --- |
| `example-wearer.json` | `example-wearer` | 示例佩戴者（源计划 §4.1，按需求下限连续取整） | 1 | `base.size_tier`、`base.scale_step`、`fit.head_circumference_mm`、`fit.head_width_mm`、`fit.head_height_mm`、`fit.pad_side_mm`、`fit.pad_top_mm`、`fit.pad_back_mm`、`base.chin_gap_mm`、`fit.shoulder_width_mm`、`fit.wig_mm`、`fit.ipd_mm` |
| `extra.json` | `extra` | Extra（s = 1.09） | 1 | `base.size_tier` |
| `lite.json` | `lite` | Lite（s = 0.92） | 1 | `base.size_tier` |
| `standard.json` | `standard` | Standard（基准 s = 1.00） | 1 | `base.size_tier` |

