### 构建直接引用的对象

| 对象 | 类型 | 顶点 | hide_render | 父级 | 修改器链（名称[类型]→节点组） |
| --- | --- | ---: | --- | --- | --- |
| `头壳` | MESH | 235 | False | — | 几何节点[NODES]→捏脸、VSK五官[NODES]→VSK_五官、VSK缩放[NODES]→VSK_等比缩放、镜像[MIRROR]、焊接[WELD]、实体化[SOLIDIFY]、细分[SUBSURF]、自动平滑[NODES]→自动平滑 |
| `头壳低面封闭` | MESH | 235 | True | — | 几何节点.001[NODES]→获取捏脸、VSK五官[NODES]→VSK_五官、VSK缩放[NODES]→VSK_等比缩放、镜像[MIRROR]、焊接[WELD]、几何节点[NODES]→补洞、自动平滑[NODES]→自动平滑 |
| `视孔` | MESH | 16 | True | — | 细分[SUBSURF]、几何节点[NODES]→视孔、VSK缩放[NODES]→VSK_等比缩放、重构网格[REMESH]、镜像[MIRROR] |
| `耳朵` | MESH | 197 | False | — | VSK耳朵[NODES]→VSK_耳朵变换、VSK缩放[NODES]→VSK_等比缩放、细分[SUBSURF]、镜像[MIRROR]、实体化[SOLIDIFY] |
| `后壳打洞` | MESH | 5896 | True | — | VSK孔数[NODES]→VSK_孔数、VSK缩放[NODES]→VSK_等比缩放、镜像[MIRROR] |
| `前壳配置` | MESH | 8 | True | — | 几何节点[NODES]→前壳配置、按角度平滑[NODES]→Smooth by Angle |
| `后壳配置` | MESH | 8 | True | — | 几何节点[NODES]→后壳配置 |
| `眼线配置` | MESH | 8 | True | — | 几何节点[NODES]→眼线配置 |
| `睫毛` | MESH | 97 | False | — | 表面形变[SURFACE_DEFORM]、几何节点[NODES]→睫毛、VSK缩放[NODES]→VSK_等比缩放、细分[SUBSURF]、镜像[MIRROR]、自动平滑[NODES]→自动平滑 |
| `眼白` | MESH | 11 | False | — | VSK缩放[NODES]→VSK_等比缩放、镜像[MIRROR]、实体化[SOLIDIFY]、细分[SUBSURF]、自动平滑[NODES]→自动平滑 |
| `眼珠` | MESH | 4 | False | — | VSK缩放[NODES]→VSK_等比缩放、镜像[MIRROR] |
| `开口嘴巴` | MESH | 24 | False | — | 镜像[MIRROR]、实体化[SOLIDIFY]、细分[SUBSURF]、布尔[BOOLEAN]、VSK跟随[NODES]→VSK_位移跟随 |
| `开口牙齿` | MESH | 14 | True | — | 镜像[MIRROR]、细分[SUBSURF]、VSK跟随[NODES]→VSK_位移跟随 |
| `开口舌头` | MESH | 26 | True | — | 细分[SUBSURF]、VSK跟随[NODES]→VSK_位移跟随 |
| `睫毛形变` | MESH | 9 | True | — | 几何节点[NODES]→传递睫毛、VSK反缩放[NODES]→VSK_反缩放、自动平滑[NODES]→自动平滑 |

### 渲染可见对象（render_views 的包围盒/画面输入）

`头壳`、`睫毛`、`耳朵`

### 关键修改器参数（非节点修改器与节点修改器存储值）

| 对象 | 修改器 | 关键参数 |
| --- | --- | --- |
| `头壳` | 几何节点 [NODES] | node_group=捏脸; stored={'Input_2': 0.10999999940395355, 'Input_3': 0.0, 'Input_4': 0.10000000149011612, 'Input_5': 0.0, 'Socket_0': 4.5, 'Socket_1': 3.5, 'Socket_2': 0.0} |
| `头壳` | VSK五官 [NODES] | node_group=VSK_五官; stored={'Socket_2': -2.190000057220459, 'Socket_3': 0.7899998426437378, 'Socket_4': 1.0, 'Socket_5': 0.8399999737739563, 'Socket_6': 0.0, 'Socket_7': 1.0600000619888306, 'Socket_8': -4.0, 'Socket_9': 1.600000023841858, 'Socket_10': -0.6200000047683716, 'Socket_11': 2.369999885559082, 'Socket_12': -0.6399999856948853, 'Socket_13': -0.2799999713897705, 'Socket_14': 0.6100000143051 |
| `头壳` | VSK缩放 [NODES] | node_group=VSK_等比缩放; stored={'Socket_2': 1.100000023841858, 'Socket_3': '<bpy id property array [3]>', 'Socket_4': 0.0, 'Socket_5': 68.30000305175781} |
| `头壳` | 镜像 [MIRROR] | use_axis=bpy.data.objects['头壳'].modifiers["镜像"].use_axis |
| `头壳` | 焊接 [WELD] | merge_threshold=0.0011 m |
| `头壳` | 实体化 [SOLIDIFY] | thickness=0.0026 m, offset=-1.0 |
| `头壳` | 细分 [SUBSURF] | levels=4, render_levels=4 |
| `头壳` | 自动平滑 [NODES] | node_group=自动平滑; stored={'Socket_2': 0.5235987901687622} |
| `头壳低面封闭` | 几何节点.001 [NODES] | node_group=获取捏脸; stored={} |
| `头壳低面封闭` | VSK五官 [NODES] | node_group=VSK_五官; stored={'Socket_2': -2.190000057220459, 'Socket_3': 0.7899998426437378, 'Socket_4': 1.0, 'Socket_5': 0.8399999737739563, 'Socket_6': 0.0, 'Socket_7': 1.0600000619888306, 'Socket_8': -4.0, 'Socket_9': 1.600000023841858, 'Socket_10': -0.6200000047683716, 'Socket_11': 2.369999885559082, 'Socket_12': -0.6399999856948853, 'Socket_13': -0.2799999713897705, 'Socket_14': 0.6100000143051 |
| `头壳低面封闭` | VSK缩放 [NODES] | node_group=VSK_等比缩放; stored={'Socket_2': 1.100000023841858, 'Socket_3': '<bpy id property array [3]>', 'Socket_4': 0.0, 'Socket_5': 68.30000305175781} |
| `头壳低面封闭` | 镜像 [MIRROR] | use_axis=bpy.data.objects['头壳低面封闭'].modifiers["镜像"].use_axis |
| `头壳低面封闭` | 焊接 [WELD] | merge_threshold=0.0011 m |
| `头壳低面封闭` | 几何节点 [NODES] | node_group=补洞; stored={} |
| `头壳低面封闭` | 自动平滑 [NODES] | node_group=自动平滑; stored={'Socket_2': 0.5235987901687622} |
| `视孔` | 细分 [SUBSURF] | levels=3, render_levels=3 |
| `视孔` | 几何节点 [NODES] | node_group=视孔; stored={'Input_4': False, 'Input_2': False, 'Input_3': 6.03000020980835} |
| `视孔` | VSK缩放 [NODES] | node_group=VSK_等比缩放; stored={'Socket_2': 1.100000023841858, 'Socket_3': '<bpy id property array [3]>', 'Socket_4': 34.150001525878906, 'Socket_5': 68.30000305175781} |
| `视孔` | 重构网格 [REMESH] | mode=VOXEL, voxel_size=0.0001 m |
| `视孔` | 镜像 [MIRROR] | use_axis=bpy.data.objects['视孔'].modifiers["镜像"].use_axis |
| `耳朵` | VSK耳朵 [NODES] | node_group=VSK_耳朵变换; stored={'Socket_2': '<bpy id property array [3]>', 'Socket_3': '<bpy id property array [3]>'} |
| `耳朵` | VSK缩放 [NODES] | node_group=VSK_等比缩放; stored={'Socket_2': 1.100000023841858, 'Socket_3': '<bpy id property array [3]>', 'Socket_4': 0.0, 'Socket_5': 68.30000305175781} |
| `耳朵` | 细分 [SUBSURF] | levels=3, render_levels=3 |
| `耳朵` | 镜像 [MIRROR] | use_axis=bpy.data.objects['耳朵'].modifiers["镜像"].use_axis |
| `耳朵` | 实体化 [SOLIDIFY] | thickness=0.002 m, offset=1.0 |
| `睫毛` | 表面形变 [SURFACE_DEFORM] | SURFACE_DEFORM |
| `睫毛` | 几何节点 [NODES] | node_group=睫毛; stored={'Socket_2': 7, 'Socket_4': 0.0, 'Socket_5': 0.0, 'Socket_6': 0.0, 'Socket_7': 0.0, 'Socket_8': 0.0, 'Socket_10': 0.0, 'Socket_11': 0.0, 'Socket_12': 0.0, 'Socket_13': 0.0, 'Socket_14': 0.0, 'Socket_16': 0.0, 'Socket_17': 0.0, 'Socket_18': 0.0, 'Socket_19': 0.0, 'Socket_20': 0.0, 'Socket_22': 0.0, 'Socket_23': 0.0, 'Socket_24': 0.0, 'Socket_25': 0.0, 'Socket_26': 0.0, 'Socket |
| `睫毛` | VSK缩放 [NODES] | node_group=VSK_等比缩放; stored={'Socket_2': 1.100000023841858, 'Socket_3': '<bpy id property array [3]>', 'Socket_4': 0.0, 'Socket_5': 68.30000305175781} |
| `睫毛` | 细分 [SUBSURF] | levels=4, render_levels=4 |
| `睫毛` | 镜像 [MIRROR] | use_axis=bpy.data.objects['睫毛'].modifiers["镜像"].use_axis |
| `睫毛` | 自动平滑 [NODES] | node_group=自动平滑; stored={'Socket_2': 0.5235987901687622} |
| `眼白` | VSK缩放 [NODES] | node_group=VSK_等比缩放; stored={'Socket_2': 1.100000023841858, 'Socket_3': '<bpy id property array [3]>', 'Socket_4': 0.0, 'Socket_5': 68.30000305175781} |
| `眼白` | 镜像 [MIRROR] | use_axis=bpy.data.objects['眼白'].modifiers["镜像"].use_axis |
| `眼白` | 实体化 [SOLIDIFY] | thickness=0.0026 m, offset=-1.0 |
| `眼白` | 细分 [SUBSURF] | levels=4, render_levels=4 |
| `眼白` | 自动平滑 [NODES] | node_group=自动平滑; stored={'Socket_2': 0.5235987901687622} |
| `开口嘴巴` | 镜像 [MIRROR] | use_axis=bpy.data.objects['开口嘴巴'].modifiers["镜像"].use_axis |
| `开口嘴巴` | 实体化 [SOLIDIFY] | thickness=0.002 m, offset=-1.0 |
| `开口嘴巴` | 细分 [SUBSURF] | levels=3, render_levels=2 |
| `开口嘴巴` | 布尔 [BOOLEAN] | BOOLEAN |
| `开口嘴巴` | VSK跟随 [NODES] | node_group=VSK_位移跟随; stored={'Socket_2': 1.100000023841858, 'Socket_3': '<bpy id property array [3]>'} |

### 驱动器变量（跨对象缩放/参数传导）

- `头壳低面封闭` `modifiers["焊接"].merge_threshold[0]` = `s * 0.001`
  - var `s` (SINGLE_PROP): 头壳:modifiers["VSK缩放"]["Socket_2"]
- `头壳低面封闭` `modifiers["VSK缩放"]["Socket_2"][0]` = `s`
  - var `s` (SINGLE_PROP): 头壳:modifiers["VSK缩放"]["Socket_2"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_2"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_2"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_3"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_3"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_4"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_4"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_5"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_5"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_6"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_6"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_7"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_7"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_8"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_8"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_9"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_9"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_10"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_10"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_11"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_11"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_12"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_12"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_13"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_13"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_14"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_14"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_15"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_15"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_16"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_16"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_17"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_17"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_18"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_18"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_19"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_19"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_20"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_20"]
- `头壳低面封闭` `modifiers["VSK五官"]["Socket_21"][0]` = `v`
  - var `v` (SINGLE_PROP): 头壳:modifiers["VSK五官"]["Socket_21"]
- `头壳` `modifiers["焊接"].merge_threshold[0]` = `s * 0.001`
  - var `s` (SINGLE_PROP): 头壳低面封闭:modifiers["VSK缩放"]["Socket_2"]
- `睫毛形变` `modifiers["VSK反缩放"]["Socket_2"][0]` = `s`
  - var `s` (SINGLE_PROP): 头壳:modifiers["VSK缩放"]["Socket_2"]

### 节点组与宿主对象

| 节点组 | 节点/连线 | 宿主对象（修改器名） |
| --- | --- | --- |
| `.Deform` | 7/8 | — |
| `Smooth by Angle` | 14/13 | `前壳配置`(按角度平滑) |
| `VSK_五官` | 209/311 | `头壳`(VSK五官)、`头壳低面封闭`(VSK五官) |
| `VSK_位移跟随` | 5/6 | `r插销`(VSK跟随)、`充电宝布尔`(VSK跟随)、`充电宝结构`(VSK跟随)、`啪啪扣`(VSK跟随)、`嘴巴打洞`(VSK跟随)、`嘴巴插入`(VSK跟随)、`固定件`(VSK跟随)、`小锁布尔源`(VSK跟随)、`小锁结构源`(VSK跟随)、`开口嘴巴`(VSK跟随)、`开口牙齿`(VSK跟随)、`开口舌头`(VSK跟随)、`按钮布尔`(VSK跟随)、`旋转固定`(VSK跟随)、`旋转布尔`(VSK跟随)、`柱体.001`(VSK跟随)、`立方体`(VSK跟随)、`风扇按钮`(VSK跟随) |
| `VSK_反缩放` | 8/10 | `睫毛形变`(VSK反缩放) |
| `VSK_孔数` | 5/5 | `后壳打洞`(VSK孔数) |
| `VSK_焊接清理` | 3/2 | `后壳连接件`(VSK焊接)、`小锁布尔`(VSK焊接)、`小锁结构`(VSK焊接) |
| `VSK_睫毛位置` | 26/38 | — |
| `VSK_等比缩放` | 20/28 | `前壳布尔`(VSK缩放)、`前壳连接件`(VSK缩放)、`后壳布尔`(VSK缩放)、`后壳打洞`(VSK缩放)、`后壳连接件`(VSK缩放)、`大锁布尔`(VSK缩放)、`大锁结构`(VSK缩放)、`头壳`(VSK缩放)、`头壳低面封闭`(VSK缩放)、`小锁布尔`(VSK缩放)、`小锁结构`(VSK缩放)、`插扣`(VSK缩放)、`眼珠`(VSK缩放)、`眼白`(VSK缩放)、`睫毛`(VSK缩放)、`耳朵`(VSK缩放)、`视孔`(VSK缩放) |
| `VSK_耳朵变换` | 4/5 | `耳朵`(VSK耳朵) |
| `传递睫毛` | 6/4 | `睫毛形变`(几何节点) |
| `切换锁类型` | 20/24 | — |
| `前壳配置` | 79/104 | `前壳配置`(几何节点) |
| `后壳配置` | 109/140 | `后壳配置`(几何节点) |
| `填充空间曲线` | 18/21 | — |
| `实体文字.001` | 13/16 | — |
| `实体文字.002` | 14/17 | — |
| `捏脸` | 18/31 | `头壳`(几何节点) |
| `眼线配置` | 37/49 | `眼线配置`(几何节点) |
| `睫毛` | 66/161 | `睫毛`(几何节点) |
| `自动平滑` | 10/9 | `中`(自动平滑)、`充电宝布尔`(自动平滑)、`充电宝结构`(自动平滑)、`加大`(自动平滑)、`头壳`(自动平滑)、`头壳2萝开嘴`(自动平滑)、`头壳3御闭嘴`(自动平滑)、`头壳4少女闭嘴偏写实`(自动平滑)、`头壳低面封闭`(自动平滑)、`眼白`(自动平滑)、`眼线1`(自动平滑)、`眼线10`(自动平滑)、`眼线11`(自动平滑)、`眼线12`(自动平滑)、`眼线13`(自动平滑)、`眼线2`(自动平滑)、`眼线3`(自动平滑)、`眼线4`(自动平滑)、`眼线5`(自动平滑)、`眼线6`(自动平滑)、`眼线7`(自动平滑)、`眼线8`(自动平滑)、`眼线9`(自动平滑)、`睫毛`(自动平滑)、`睫毛1`(自动平滑)、`睫毛2`(自动平滑)、`睫毛_眼线1`(自动平滑)、`睫毛_眼线10`(自动平滑)、`睫毛_眼线11`(自动平滑)、`睫毛_眼线12`(自动平滑)、`睫毛_眼线13`(自动平滑)、`睫毛_眼线2`(自动平滑)、`睫毛_眼线3`(自动平滑)、`睫毛_眼线4`(自动平滑)、`睫毛_眼线5`(自动平滑)、`睫毛_眼线6`(自动平滑)、`睫毛_眼线7`(自动平滑)、`睫毛_眼线8`(自动平滑)、`睫毛_眼线9`(自动平滑)、`睫毛形变`(自动平滑) |
| `获取基准点` | 10/10 | — |
| `获取捏脸` | 35/33 | `头壳低面封闭`(几何节点.001) |
| `补洞` | 29/31 | `头壳低面封闭`(几何节点) |
| `视孔` | 29/40 | `视孔`(几何节点) |
| `锁` | 25/35 | — |

### 头壳网格属性场

- `头壳`：22 个业务属性：`crease_vert`、`滑移脸型`、`睁眼大小`、`腮帮子`、`张嘴大小`、`滑移脸型.001`、`vsk_eye_w`、`vsk_mouth_w`、`vsk_mouth_dir`、`vsk_mouth_arc`、`宽嘴`、`vsk_mouth_curv`、`下半脸拉长`、`下半脸后收`、`下颌宽度`、`vsk_nose_h`、`vsk_nose_dir`、`vsk_nose_p`、`vsk_mouthz_w`、`vsk_mouthz_dir`、`vsk_corner_o`、`vsk_corner_i`
- `头壳低面封闭`：22 个业务属性：`crease_vert`、`滑移脸型`、`睁眼大小`、`腮帮子`、`张嘴大小`、`滑移脸型.001`、`vsk_eye_w`、`vsk_mouth_w`、`vsk_mouth_dir`、`vsk_mouth_arc`、`宽嘴`、`vsk_mouth_curv`、`下半脸拉长`、`下半脸后收`、`下颌宽度`、`vsk_nose_h`、`vsk_nose_dir`、`vsk_nose_p`、`vsk_mouthz_w`、`vsk_mouthz_dir`、`vsk_corner_o`、`vsk_corner_i`

### 场景集合结构

- 几何节点与结构：4 个直接对象
  - 充电宝：5 个直接对象
  - 锁结构：8 个直接对象
  - 附加固定件：4 个直接对象
  - 用于节点的物体：5 个直接对象
- 渲染：7 个直接对象
- 实体：25 个直接对象
  - 开口嘴巴：5 个直接对象
  - 预设：20 个直接对象
- 参考：2 个直接对象
