## 4. Blender 资产接口（ProjectPulsar_Base.blend）

本章规定**程序化生成系统必须挂接的资产接口**：对象、修改器链、几何节点输入、网格属性场和驱动器。参数标准（第 2、3 章）只有落到这些 socket 上才会真正改变几何；换底膜 / 换宿主（如 Europa 迁移到 Lux Luane 或厂长文件）时，按本章的"资产契约"检查即可判断能不能接、缺什么。

> **本章数据的权威来源**：2026-11-16 用无头 Blender 5.1.2 对 `F:\Pulsar_VSKAdapt\ProjectPulsar_Base.blend`（2026-11-05，含 mouthZ / 眼角锐度补丁）做的只读接口导出。导出工具 `tools/vsk_blend_probe.py`，输出 `docs/spec-drafts/blend-interface-dump.json` 与摘要 `docs/spec-drafts/blend-summary.txt`。复现命令见 §9.1。

### 4.1 资产标识与场景基线

| 项 | 当前值 | 说明 |
| --- | --- | --- |
| 基座文件 | `ProjectPulsar_Base.blend` | 不在 git 仓库中，路径由 `BLENDER_SHELL_BLEND` 指定；构建只读打开、从不保存 |
| 文件位置（本机） | `F:\Pulsar_VSKAdapt\ProjectPulsar_Base.blend` | 约 7.45 MB |
| 资产日期 | 2026-11-05 | 对应补丁：嘴Z位移（11-03）、眼角锐度（11-05） |
| Blender 版本 | 5.1.2 | 几何节点输入按 5.1 的 `node_tree.interface` API 读写（3.x/4.x 不兼容） |
| 场景单位 | `METRIC`，`scale_length = 1.0`，长度单位显示为厘米 | 节点输入与对象坐标以**米**存储；参数标准以**毫米**表达，换算在脚本侧完成 |
| 对象 / 节点组 / 文本块 | 91 / 26 / 10 | 对象包含 7 个头壳变体、13 个眼线件、13 个睫毛件等未直接参与构建的资产 |
| 渲染引擎 | `BLENDER_WORKBENCH` | 无头渲染会再次设置 Workbench + 正交相机（`render.py`） |
| 场景相机 | `_d_lip`（构建会新建临时相机） | 与构建无关 |
| 构建入口依赖的对象 | 见 4.2 | 名称必须逐字匹配；`apply.py` 用 `bpy.data.objects.get(name)` 硬查找 |

**版本标识建议**：资产是二进制文件、无 git 版本号。交付/排障时至少记录三元组 `(blend 文件 sha256, Blender 版本, 补丁清单)`；建议后续把 `blend 文件 sha256 + 接口导出 sha256` 写进 `result.json`（当前没有，⚠️ 待实现）。

### 4.2 构建直接引用的对象

`apply.py` / `render.py` / `export.py` 按名引用下列对象。修改器链顺序是契约的一部分（按当前文件顺序抄录）：

| 对象 | 类型/顶点 | 修改器链（名称[类型]→节点组） | 被谁使用 |
| --- | --- | --- | --- |
| `头壳` | MESH / 235 | 几何节点[NODES]→**捏脸**、VSK五官[NODES]→**VSK_五官**、VSK缩放[NODES]→**VSK_等比缩放**、镜像[MIRROR]、焊接[WELD]、实体化[SOLIDIFY]、细分[SUBSURF]、自动平滑[NODES]→自动平滑 | 全部造型参数；渲染、导出、`measure_head` |
| `头壳低面封闭` | MESH / 235 | 几何节点.001[NODES]→获取捏脸、VSK五官→**VSK_五官**、VSK缩放→**VSK_等比缩放**、镜像、焊接、几何节点[NODES]→补洞、自动平滑 | 低面封闭体；后壳布尔实体；`头壳` 五官参数的驱动器跟随源 |
| `视孔` | MESH / 16 | 细分[SUBSURF]、几何节点[NODES]→视孔、VSK缩放→**VSK_等比缩放**、重构网格[REMESH]、镜像 | 视孔间距（参数）、视孔重构体素、视孔自动贴合 |
| `耳朵` | MESH / 197 | VSK耳朵[NODES]→**VSK_耳朵变换**、VSK缩放→**VSK_等比缩放**、细分、镜像、实体化 | 耳朵升降/外撇 |
| `后壳打洞` | MESH / 5896 | VSK孔数[NODES]→**VSK_孔数**、VSK缩放→**VSK_等比缩放**、镜像 | 后壳散热孔数（属性 `vsk_hole_rank`） |
| `前壳配置` | MESH / 8 | 几何节点[NODES]→**前壳配置**、按角度平滑→Smooth by Angle | 前壳文字、锁、分割位置、布尔；导出 `front_shell` |
| `后壳配置` | MESH / 8 | 几何节点[NODES]→**后壳配置** | 后壳文字、圆角位置、布尔；导出 `back_shell` |
| `眼线配置` | MESH / 8 | 几何节点[NODES]→**眼线配置** | 眼线文字/刻字、布尔；导出 `eyeline` |
| `睫毛` | MESH / 97 | 表面形变[SURFACE_DEFORM]、几何节点[NODES]→**睫毛**、VSK缩放→**VSK_等比缩放**、细分、镜像、自动平滑 | 睫毛类型 0–15；渲染与视孔贴合基准 |
| `眼白` / `眼珠` | MESH / 11、4 | VSK缩放→VSK_等比缩放、镜像、实体化、细分、自动平滑 / VSK缩放、镜像 | 平面眼贴片；`face.eye_close > 0.5` 时渲染隐藏（`render.EYE_DECALS`） |
| `开口嘴巴`、`开口牙齿`、`开口舌头`、`睫毛形变` | MESH | 见资产 | 张嘴形态与睫毛传递；不直接被参数标准写入 |

可选但影响渲染/导出的对象：`立方体`（参考球，hide_render）、`视孔备用`、13 个 `眼线*` 备注件、7 个 `头壳N*` 预设头、两个参考头（`中`、`加大`），以及 18 个挂 `VSK_位移跟随` 的工艺件（插销、锁、充电宝等）。**这些对象不参与参数映射，但必须保留**，否则 `VSK_位移跟随` 的宿主集合或预设检查会失败。

### 4.3 修改器与节点组的作用

| 节点组 | 节点/连线 | 宿主（修改器名） | 作用 |
| --- | --- | --- | --- |
| `捏脸` | 18 / 31 | `头壳`(几何节点) | Pulsar 原形态目标 + 通用滑轨：滑移脸型/睁眼大小/腮帮子/张嘴大小/下半脸拉长/下半脸后收/下颌宽度 |
| `VSK_五官` | 209 / 311 | `头壳`(VSK五官)、`头壳低面封闭`(VSK五官) | 20 个五官雕刻参数（见 4.4.2），读 12 个 `vsk_*` 场 |
| `VSK_等比缩放` | 20 / 28 | 17 个对象（`头壳`、`头壳低面封闭`、`视孔`、`耳朵`、`后壳打洞`、锁/连接件等） | 单旋钮 `缩放系数 s` + 视孔间距参数化 |
| `VSK_位移跟随` | 5 / 6 | 18 个工艺件 | 让非缩放部件跟随 `s` 平移 |
| `VSK_反缩放` | 8 / 10 | `睫毛形变` | 睫毛形变笼的反向补偿 |
| `VSK_耳朵变换` | 4 / 5 | `耳朵` | 耳朵平移/旋转（世界语义在脚本侧换算） |
| `VSK_孔数` | 5 / 5 | `后壳打洞` | 按 `vsk_hole_rank` 保留前 N 个散热孔 |
| `前壳配置` | 79 / 104 | `前壳配置` | 切出前壳、锁、文字、布尔 |
| `后壳配置` | 109 / 140 | `后壳配置` | 后壳、圆角、文字、布尔 |
| `眼线配置` | 37 / 49 | `眼线配置` | 眼线件、文字/刻字、布尔 |
| `睫毛` | 66 / 161 | `睫毛` | 16 套睫毛/眼线件的切换与每套位置补偿 |
| `视孔` | 29 / 40 | `视孔` | 视孔几何生成（资产内部参数） |
| `锁` / `切换锁类型` | 25/35、20/24 | 被前/后壳配置内部组合 | 锁型 0/1 与锁孔 |
| `自动平滑` / `Smooth by Angle` | 10/9、14/13 | 多数网格 | 仅法线平滑，与参数无关 |
| `补洞` / `获取捏脸` / `传递睫毛` / `实体文字.001/002` / `获取基准点` / `填充空间曲线` / `VSK_焊接清理` / `VSK_睫毛位置` / `.Deform` | — | 内部工具组 | 资产内部实现，不直接暴露给构建脚本 |

### 4.4 几何节点输入接口（内核参数表）

节点输入**按名称查找 identifier**（`apply._set_input`），不按 socket 序号；名称是中文，序号随 Blender 界面语言无关。读取方式：

```python
ids = {it.name: it.identifier for it in mod.node_group.interface.items_tree
       if it.item_type == "SOCKET" and it.in_out == "INPUT"}
mod[ids["眼孔宽倍率"]] = 1.0
```

#### 4.4.1 `捏脸`（7 个参数，宿主 `头壳` 的修改器"几何节点"）

| 输入名 | identifier | 类型 | 默认 | 对应 flat 参数 | 单位/语义 |
| --- | --- | --- | --- | --- | --- |
| 滑移脸型 | `Input_2` | Float | 0.0 | `face.slide` | 无量纲；0 = Pulsar 原版，正值幼态；作用范围限面部 |
| 睁眼大小 | `Input_3` | Float | 0.0 | `face.eye_close` | 0 睁眼，1 完全闭眼（睫毛跟随） |
| 腮帮子 | `Input_4` | Float | 0.0 | `face.cheek` | 无量纲 |
| 张嘴大小 | `Input_5` | Float | 0.0 | `face.mouth_open` | 0–1.2；张嘴是 Pulsar 原形态键 |
| 下半脸拉长 | `Socket_0` | Float | 0.0 | `face.lower_length_mm` | mm，参考空间，随 s |
| 下半脸后收 | `Socket_1` | Float | 0.0 | `face.lower_recede_mm` | mm，参考空间，随 s |
| 下颌宽度 | `Socket_2` | Float | 0.0 | `face.jaw_width_mm` | mm（单侧），参考空间，随 s |

> `头壳低面封闭` 的 `几何节点.001` 是 `获取捏脸`，从 `头壳` 读取同一组值，不是独立参数源。构建只写 `头壳` 的"几何节点"。

#### 4.4.2 `VSK_五官`（20 个参数，`头壳` 与 `头壳低面封闭` 双写）

序号按当前文件 interface 顺序（`Socket_2` … `Socket_21`）。**取值范围以第 3 章 flat 注册表为准**；括号内是旧版补丁/节点自带范围（可能更宽）。

| # | 输入名 | identifier | 类型 | 默认 | flat 参数 | 语义（参考空间，随 s） |
| ---: | --- | --- | --- | ---: | --- | --- |
| 1 | 眼孔X位移 | Socket_2 | Float | 0.0 | `eye.offset_x_mm` | 正值向中线（眼距减小），mm |
| 2 | 眼孔Z位移 | Socket_3 | Float | 0.0 | `eye.offset_z_mm` | 正值向上，mm |
| 3 | 眼孔宽倍率 | Socket_4 | Float | 1.0 | `eye.width_scale` | 绕眼孔中心，1 中性 |
| 4 | 眼孔高倍率 | Socket_5 | Float | 1.0 | `eye.height_scale` | 绕眼孔中心保形缩放，1 中性 |
| 5 | 眼孔倾斜角 | Socket_6 | Float | 0.0 | `eye.tilt_deg` | 度，吊梢/垂眼 |
| 6 | 嘴宽倍率 | Socket_7 | Float | 1.0 | `mouth.width_scale` | 沿壳面拉伸嘴线，1 中性 |
| 7 | 嘴角上扬角 | Socket_8 | Float | 0.0 | `mouth.smile_deg` | 度；角度→嘴角位移 ≈ tan(角)×13.0 mm |
| 8 | 外眼角Z位移 | Socket_9 | Float | 0.0 | `eye.outer_corner_z_mm` | mm，仅外眼角，+ 上挑 |
| 9 | 内眼角Z位移 | Socket_10 | Float | 0.0 | `eye.inner_corner_z_mm` | mm，仅内眼角 |
| 10 | 外眼角X外延 | Socket_11 | Float | 0.0 | `eye.outer_corner_x_mm` | mm，+ 向外拉长 |
| 11 | 上眼睑弧度 | Socket_12 | Float | 0.0 | `eye.upper_lid_arc_mm` | mm，+ 更圆 |
| 12 | 下眼睑弧度 | Socket_13 | Float | 0.0 | `eye.lower_lid_arc_mm` | mm，+ 上抬更平 |
| 13 | 上眼睑峰位 | Socket_14 | Float | 0.0 | `eye.upper_peak_shift_mm` | mm，+ 峰位外移 |
| 14 | 内眼角X位移 | Socket_15 | Float | 0.0 | `eye.inner_corner_x_mm` | mm，+ 向鼻侧 |
| 15 | 下眼睑峰位 | Socket_16 | Float | 0.0 | `eye.lower_peak_shift_mm` | mm，+ 峰位外移 |
| 16 | 鼻尖高度 | Socket_17 | Float | 0.0 | `nose.tip_height_mm` | mm，鼻子整体沿脸面上下 |
| 17 | 鼻尖突出 | Socket_18 | Float | 0.0 | `nose.tip_protrusion_mm` | mm，前后 |
| 18 | 嘴Z位移 | Socket_19 | Float | 0.0 | `mouth.offset_z_mm` | mm（节点范围 −20…20，flat 夹取 −10…10） |
| 19 | 外眼角锐度 | Socket_20 | Float | 0.0 | `eye.outer_sharp` | 0 = 圆角，1 = 尖角（收拢+折痕）；合法包络 ≤ 0.9 |
| 20 | 内眼角锐度 | Socket_21 | Float | 0.0 | `eye.inner_sharp` | 0 = 圆角，1 = 尖角；合法包络 ≤ 0.55 |

**vsk-head v2 的写入口**：第 2 章的 9 个眼部特征量不直接对应上面 12 个眼 socket。`spec.to_legacy` 先用实测雅可比解 8 个 socket（眼孔 X/Z、宽倍率、倾斜角、上/下眼睑弧度、上/下峰位），把眼角 socket（内/外 X/Z）固定为中性，再把 `eye.opening_mm` 转成眼孔高倍率；随后 `apply.py` 按上表写 socket。**不要绕过转换直接给 v2 眼部值找 socket。**

#### 4.4.3 `VSK_等比缩放`（宿主：17 个对象，`头壳` 上的实例是缩放主入口）

| 输入名 | identifier | 类型 | 默认 | 谁写 |
| --- | --- | --- | --- | --- |
| 缩放系数 s | Socket_2 | Float | 1.0 | 构建脚本：写入全部 `VSK_等比缩放` / `VSK_反缩放` / `VSK_位移跟随` 宿主（共 36 个修改器实例，含 17 + 1 + 18）；其余对象由驱动器跟随 |
| 缩放基准点 | Socket_3 | Vector | 资产表达式 | 资产校准值，构建不写 |
| 视孔基准半距 mm | Socket_4 | Float | 0.0（`视孔` 实例当前 34.15） | 资产校准值，构建不写；**必须等于参考视孔间距的一半（68.3/2 = 34.15）**，否则视孔间距换算错位 ⚠️ |
| 视孔目标间距 mm | Socket_5 | Float | 68.3 | 构建脚本只写 `视孔` 实例：`sizing.resolve().view_spacing_mm`（manual → ipd → 68.3） |

#### 4.4.4 其余被构建脚本写入的节点组

| 节点组（宿主） | 输入名 | identifier | 类型 | 默认 | flat 参数 | 换算/语义 |
| --- | --- | --- | --- | ---: | --- | --- |
| `VSK_耳朵变换`（`耳朵`） | 平移(m) | Socket_2 | Vector | (0,0,0) | `ears.offset_z_mm`、`ears.tilt_deg` | 脚本按世界语义算：绕世界 Y 过枢轴 `(-80.9, 3.9, -28.6) mm` 旋转 `-tilt`，再换算到对象局部（`apply._ear_transform`） |
| | 旋转欧拉(rad) | Socket_3 | Vector | (0,0,0) | 同上 | |
| `VSK_孔数`（`后壳打洞`） | 孔数 | Socket_1 | Int | 29 | `structure.drain_holes` | 0–29，按 `vsk_hole_rank` 从上到下保留 |
| `前壳配置`（`前壳配置`） | 前后基准值 | Socket_0 | Float | 0.0 | `structure.split_position` | 归一化位置 0–0.85 |
| | 锁类型 | `Input_19` | Int | 0 | `structure.lock_type` | 0 / 1 |
| | 锁深度位移 | `Input_15` | Float | 0.0 | `structure.lock_offset_mm` | 脚本传 `mm / 10`（节点侧厘米语义） |
| | 前壳文字 | `Input_17` | String | "" | `text.front` | 最长 24 字符 |
| | 是否布尔 | `Input_18` | Bool | false | — | 构建时 `final_booleans = not --no-export` |
| | 头壳 | `Input_2` | Object | — | 资产接线 | 必须指向 `头壳` |
| `后壳配置`（`后壳配置`） | 后壳文字 | `Input_19` | String | "" | `text.back` | 最长 24 字符 |
| | 圆角位置 | `Input_17` | Float | 0.0 | `structure.back_fillet` | 0–5 |
| | 是否布尔 | `Input_18` | Bool | false | — | 同上 |
| | 头壳 / 头壳布尔实体 / 后壳打洞 | `Input_2` / `Input_16` / `Input_20` | Object | — | 资产接线 | 分别指向 `头壳`、`头壳低面封闭`、`后壳打洞` |
| `眼线配置`（`眼线配置`） | 眼线文字 | `Input_3` | String | "" | `text.eyeline` | 最长 24 字符 |
| | 是否刻字 | `Socket_0` | Bool | false | `text.eyeline_engrave` | |
| | 是否布尔 | `Input_2` | Bool | false | — | 同 `final_booleans` |
| `睫毛`（`睫毛`） | 睫毛类型 | Socket_2 | Int | 0 | `lashes.style` | 0–15：0–2 为 Pulsar 原睫毛，3–15 为眼线 1–13 |
| | `类型N 左右/上下/前后 mm、旋转/俯仰 °` | 多 | Float | 0.0 | — | 16 个折叠面板；资产侧每套件的对齐校准值，构建不写 |

#### 4.4.5 资产内部参数（构建不写，但换底膜时必须保留正确值）

| 节点组（宿主） | 输入 | 说明 |
| --- | --- | --- |
| `视孔`（`视孔`） | 生成 / 反向 / 瞳距 | 视孔基础几何；当前 `瞳距 = 6.03`（节点侧单位），间距由 `VSK_等比缩放` 控制 |
| `VSK_位移跟随`（18 工艺件） | 缩放系数 s / 头壳原点局部 | 只写 s；原点向量是资产校准值 |
| `VSK_反缩放`（`睫毛形变`） | 缩放系数 s / 缩放基准点 | 只写 s |
| `锁` / `切换锁类型` | 锁位移深度 / 锁类型 / 物体接线 | 被前/后壳配置内部引用 |
| `实体文字.001/002` | 文本内容 / 文本尺寸cm / 最大宽度cm / 挤出厚度mm | 文字几何生成内部组 |
| `自动平滑` / `Smooth by Angle` | 角度（π/6 = 30°）/ Ignore Sharpness | 法线 |

### 4.5 网格属性场（21 个业务属性）

`头壳` 与 `头壳低面封闭` 必须携带同名同类型的顶点属性；它们既是节点组的输入场，也是换底膜时最难迁移的部分（Europa 报告 §1–2）：

| 类别 | 属性（域/类型） |
| --- | --- |
| Pulsar 形态权重（9） | `滑移脸型`、`睁眼大小`、`腮帮子`、`张嘴大小`、`滑移脸型.001`、`宽嘴`、`下半脸拉长`、`下半脸后收`、`下颌宽度`（均 POINT / FLOAT_VECTOR） |
| VSK 雕刻场（12） | `vsk_eye_w`(FLOAT)、`vsk_mouth_w`(FLOAT)、`vsk_mouth_dir`(FLOAT_VECTOR)、`vsk_mouth_arc`(FLOAT)、`vsk_mouth_curv`(FLOAT_VECTOR)、`vsk_nose_h`(FLOAT)、`vsk_nose_dir`(FLOAT_VECTOR)、`vsk_nose_p`(FLOAT)、`vsk_mouthz_w`(FLOAT)、`vsk_mouthz_dir`(FLOAT_VECTOR)、`vsk_corner_o`(FLOAT)、`vsk_corner_i`(FLOAT) |
| 技术属性 | `crease_vert`(POINT/FLOAT)、`crease_edge`(EDGE/FLOAT)、`vsk_hole_rank`（`后壳打洞` POINT）、`vsk_corner_o/i`（同时供锐度折痕使用） |

`vsk_corner_o` / `vsk_corner_i` / `crease_vert` 是眼角锐度补丁写入的：锐度值 `s` 与角点遮罩相乘后 `max()` 到 `crease_vert`，细分后保留尖点。

### 4.6 驱动器与缩放传导契约

- **单一缩放旋钮**：所有缩放都来自 `头壳` 的 `VSK缩放` 的 `Socket_2`（缩放系数 s）。`头壳低面封闭`、`睫毛形变` 及其余 34 个对象实例上的 `s` 均有驱动器 `s = 头壳.modifiers["VSK缩放"]["Socket_2"]`，所以即使只写 `头壳` 一处也会传导。
- **构建仍显式写全部**：`apply.apply_params` 遍历所有对象，把 `s` 显式写入 `VSK_等比缩放`/`VSK_反缩放`/`VSK_位移跟随` 的 `缩放系数 s`（36 个实例），并同步写 `头壳`/`头壳低面封闭` 的焊接 `merge_threshold = 0.001 * s`。原因：无头构建不依赖驱动器求值顺序（脚本注释 `apply.py:1-5`）。
- **低面封闭跟随五官**：`头壳低面封闭` 的 `VSK五官` 20 个输入各有驱动器 `v = 头壳.modifiers["VSK五官"][Socket_N]`；构建双写两份只是兜底。
- **焊接阈值**：`头壳`/`头壳低面封闭` 的 `焊接` 修改器阈值 = `0.001 * s`（米），由驱动器与脚本共同维护。
- **耳朵是世界语义**：`耳朵` 的修改器输入是对象局部值，脚本用世界枢轴 `(-80.9, 3.9, -28.6) mm` 把"升降 mm + 绕世界 Y 外撇角"换算成局部平移/旋转；资产侧不得改耳朵对象的世界变换基准，否则同一参数会得到不同姿态。
- **非节点修改器参数**（构建直接写）：`头壳`：实体化 `thickness = wall_mm/1000`、offset −1.0、细分 level 4/4；`视孔`：细分 3、重构网格 voxel `remesh_mm/1000`（VOXEL）；`耳朵`：细分 3、实体化 2 mm；`睫毛`：细分 4；`眼白`：实体化 2.6 mm、细分 4。这些数值是资产/标准的一部分，换底膜时要按同一语义保留。

### 4.7 补丁与版本兼容

主 blend 通过**幂等补丁脚本**加参数（脚本在 `F:\Pulsar_VSKAdapt\tools\`，补丁前均有 .blend 备份）：

| 补丁 | 新增 socket | identifier | 节点侧范围 | flat 标准 | 补丁脚本 / 备份 |
| --- | --- | --- | --- | --- | --- |
| 嘴Z位移（2026-11-03） | `嘴Z位移` | Socket_19 | −20…20 mm | `mouth.offset_z_mm` −10…10 | `patch_mouth_z.py`；`ProjectPulsar_Base.backup-pre-mouthz-20261103.blend`、`presets/_main_values_20261103-pre-mouthz.json` |
| 眼角锐度（2026-11-05） | `外眼角锐度` / `内眼角锐度` | Socket_20 / Socket_21 | 0…1 | `eye.outer_sharp` / `inner_sharp`；v2 合法包络 0…0.9 / 0…0.55 | `patch_eye_sharp.py`；`...backup-pre-eyesharp-20261105.blend`、`presets/_main_values_20261105-pre-eyesharp.json` |
| 睫毛面板（2026-10-16） | `类型0…类型15` 面板 ×5 float + `VSK_睫毛位置` 组 | 多 | 0 默认 | —（资产校准） | `add_lash_presets.py`、`lash_transform_panels.py`；`...backup-pre-lashpanels-20261016-2206.blend` |

兼容性规则：

1. **基座必须包含上表全部 socket**。旧基座（如 pre-mouthz 备份）缺 `嘴Z位移` 时，当前 flat 注册表仍会下发该键，`apply._set_input` 会抛 `「头壳/VSK五官」没有输入「嘴Z位移」`，构建在 40% 前失败——这是显式失败，不是降级。
2. `apply.py` 对 11-03 之后才加入的参数有"参数存在才写"的守卫（`if "mouth.offset_z_mm" in p`、`if key in p`），但 flat 注册表默认总会给出这些键，所以守卫只对"手工裁剪过的快照"有意义。
3. 新增参数必须同时更新：base .blend socket（补丁脚本 + 备份）、`schema.json`、`apply.py`、`sizing` 包络（v2 时）、`params` 预设、`backend/tests/test_blender.py`、本章与 §7 映射表。缺一环就会出现"API 接受但几何不变"或"构建报错"。
4. 资产文件的 `.blend1` 自动备份和 `_work/` 实验文件不参与接口；**不要从实验文件推导标准**。

### 4.8 内嵌文本块与 headless 执行器的关系

base .blend 内含 10 个文本块，其中 1 个脚本、1 个形态键转换工具、8 个 JSON 备份快照。`VSK_尺寸计算.py` 是**在 Blender GUI 里手动改参数的镜像实现**，headless 构建（`build_shell.py` + `apply.py`）不执行它。两者当前存在语义差异（详见 §5.7）：

- `VSK_尺寸计算.py` 的 `ear_position_z_mm` 是**绝对挂点高度**（默认 −28.6），flat 标准 `ears.offset_z_mm` 是**相对增量**（默认 0）——同一数值含义不同。
- 脚本的 `shoulder_ratio = (actual_w + 2*wig) / shoulder`，`sizing.resolve` 的是 `shoulder / (actual_w + 2*wig)`，互为倒数。
- 脚本只覆盖 Phase 1 的 7 个五官参数，不含眼角、眼睑、鼻、锐度、睫毛、文字等当前参数；视孔间距默认 68.3 固定值。
- 脚本的 `view_spacing_mm`、`wearer`、`required_mm` 语义与 flat 注册表相同，但不再接收 v2 文档。

**结论**：GUI 手工调参是辅助通道，**唯一权威执行器是 `build_shell.py` + `apply.py` + `sizing.py`**。如果保留脚本，应在文首标注"镜像 v3，字段可能落后于当前 schema"，或在后续清理时删除（⚠️ 待用户决定）。

### 4.9 资产契约自检（换底膜/新宿主的硬门槛）

一个 .blend 要能被当前标准驱动，必须同时满足：

1. 存在 `头壳`、`头壳低面封闭`、`视孔`、`耳朵`、`后壳打洞`、`前壳配置`、`后壳配置`、`眼线配置`、`睫毛` 九个对象，名称逐字一致；
2. `头壳` 有 `捏脸` + `VSK_五官` + `VSK_等比缩放` 三个节点修改器，且 `VSK_五官` 至少含 4.4.2 的 20 个输入名；
3. `头壳低面封闭` 有 `VSK_五官`（input 名称齐全）且 `头壳` 上的值能通过驱动器/双写传导；
4. `VSK_等比缩放` 有 `缩放系数 s`；`视孔` 实例的 `视孔基准半距 mm = 34.15`；
5. `前壳配置`/`后壳配置`/`眼线配置` 的输入名与 4.4.4 一致（尤其 `前后基准值`、`锁深度位移`、`圆角位置`、`是否刻字`）；
6. `睫毛` 的 `睫毛类型` 与 16 个类型面板齐全；
7. `头壳` 网格含 4.5 的 21 个业务属性；`后壳打洞` 含 `vsk_hole_rank`；
8. 对象/修改器的多级引用（`头壳` 对象输入、`头壳布尔实体`、`后壳打洞`）指向正确对象；
9. 场景单位 METRIC、坐标/朝向与 Pulsar 一致（面朝 +Y；`render.VIEWS` 假定此朝向）。

自检命令（只读）：

```powershell
& 'D:\游戏\steamapps\common\Blender\blender.exe' -b --factory-startup `
  'F:\Pulsar_VSKAdapt\ProjectPulsar_Base.blend' --python-exit-code 1 `
  -P tools\vsk_blend_probe.py -- --out docs\spec-drafts\blend-interface-dump.json
```

导出后按 §9.1 的断言清单核对（对象名、group/socket 名、属性名、驱动表达式）。对 Europa 类"换宿主"项目，先把宿主笼/壳的 VSK 层（`捏脸`、`VSK_五官`、`.Deform`、`VSK_等比缩放`、21 个属性场、单位桥）搭好，再接本标准的参数写入；详见 `F:\Pulsar_VSKAdapt\docs\Project Europa-03-VSK捏脸系统迁移可行性.md`。
