# VSK 尺寸计算（Pulsar 基座版 v3：+Phase1 五官参数）
# 佩戴者数据 → 需求下限 → 等比缩放系数 s；壁厚/视孔间距/耳朵/remesh 一并写入。
# 用法：改 PARAMS 后运行（Alt+P）。长度单位 mm。
#
# 单旋钮：头壳的「缩放系数 s」是全链唯一缩放入口（其余对象由驱动器跟随）。
# 参数语义：五官类=参考空间(随 s 缩放)；工艺类（壁厚/remesh）=真实毫米。
import bpy, math, json
from mathutils import Matrix, Vector

REF = (236.9, 243.3, 284.7)          # Pulsar 头壳基准外壳 宽/深/高 mm（s=1 实测）
TIERS = {"lite": 0.92, "standard": 1.00, "extra": 1.09}
OBJECTS = ["头壳", "头壳低面封闭", "视孔", "耳朵", "后壳打洞"]
Z0_EAR = -28.6                        # 耳朵挂点参考高度 mm（s=1 现状）
PIVOT_EAR = (-80.9, 3.9, -28.6)       # 耳朵倾斜枢轴（世界 mm，s=1）
VSK_SCALE = "VSK缩放"

PARAMS = {
    "tier": "standard",               # lite / standard / extra / custom
    "required_mm": None,              # 手输覆盖 (宽,深,高)；None → 按 wearer 推导；wearer 也为 None → REF
    "scale_step": 0.01,
    "wearer": None,                   # 佩戴者实测（None = 不推导）：
    #   {"head_circumference_mm": 640, "head_width_mm": 180, "head_height_mm": 235,
    #    "pad_side_mm": 30, "pad_top_mm": 35, "pad_back_mm": 25, "chin_gap_mm": 10,
    #    "shoulder_width_mm": 450, "wig_mm": 25}
    "structure": {"wall_thickness_mm": 2.62, "face_clearance_mm": 8},
    "view_spacing_mm": 68.3,          # 视孔孔心距（不随 s）；None → wearer.ipd_mm
    "ear_position_z_mm": -28.6,       # 耳朵挂点高度（头坐标 mm；默认 = 现状）
    "ear_tilt_deg": 0.0,              # 耳朵外撇角（正 = 外撇）
    "remesh_mm": 0.1,                 # 视孔重构网格体素
    # Phase 1 五官（参考空间 mm/倍率/度，随 s 缩放）
    "eye": {"dx_mm": 0.0, "dz_mm": 0.0, "scale_x": 1.0, "scale_y": 1.0, "tilt_deg": 0.0},
    #   dx: 左眼沿X位移(正=向中线→瞳距减小) dz: 正=向上；倍率绕眼环包围盒中心；tilt: XZ面旋转
    "mouth": {"width_scale": 1.0, "smile_deg": 0.0},
    #   嘴宽倍率绕中线x=0；smile: 嘴角上扬角(角落抬升≈tan(角)×13.0mm)
}

def head_depth_from_circumference(C, W):
    """椭圆周长（Ramanujan 近似）反推裸头深：C=f(W/2, D/2)"""
    a = W / 2.0
    lo, hi = W * 0.5, W * 2.0
    for _ in range(60):
        b = (lo + hi) / 2.0
        r = math.pi * (3*(a+b) - math.sqrt((3*a+b)*(a+3*b)))
        if r < C: lo = b
        else: hi = b
    return (lo + hi) / 2.0 * 2.0

def derive_required(wearer, structure):
    W = wearer["head_width_mm"]
    Hh = wearer["head_height_mm"]
    depth_bare = head_depth_from_circumference(wearer["head_circumference_mm"], W)
    wall = structure["wall_thickness_mm"]
    req = (W + wearer["pad_side_mm"]*2 + wall*2,
           depth_bare + wearer["pad_back_mm"] + wall + structure["face_clearance_mm"],
           Hh + wearer["pad_top_mm"] + wall + wearer["chin_gap_mm"])
    return req, depth_bare

def compute(p):
    wearer = p["wearer"]
    if p["required_mm"]:
        req = tuple(p["required_mm"]); derived = None
    elif wearer:
        req, depth_bare = derive_required(wearer, p["structure"]); derived = req
    else:
        req = REF; derived = None
    ratios = [r / b for r, b in zip(req, REF)]
    s_req = max(ratios)
    if p["tier"] == "custom":
        st = p["scale_step"]; s = math.ceil(round(s_req / st, 6)) * st
    else:
        s = TIERS[p["tier"]]
    rec = next((k for k, v in sorted(TIERS.items(), key=lambda kv: kv[1]) if v >= s_req), "custom")
    axis = ("width", "depth", "height")[ratios.index(s_req)]
    actual = [round(b * s, 1) for b in REF]
    r = dict(required_mm=[round(x, 1) for x in req], derived=derived,
             s_req=round(s_req, 4), s=round(min(max(s, 0.85), 1.30), 4),
             recommended_tier=rec, tightest_axis=axis, actual_mm=actual,
             meets=s >= s_req - 1e-9)
    if wearer and wearer.get("shoulder_width_mm"):
        wig = wearer.get("wig_mm", 25)
        r["shoulder_ratio"] = round((actual[0] + wig*2) / wearer["shoulder_width_mm"], 3)
    return r

def q(v):
    try:
        if isinstance(v, dict): return {k: q(x) for k, x in v.items()}
        if hasattr(v, 'to_list'): return v.to_list()
        if hasattr(v, '__len__') and not isinstance(v, (str, bytes)): return [q(x) for x in v]
        if isinstance(v, float): return round(v, 5)
        if isinstance(v, (int, bool, str)): return v
    except: pass
    return str(v)

def ear_write(ear_pos_z_mm, ear_tilt_deg):
    """耳朵姿态 → VSK耳朵 修改器的局部平移/旋转（世界语义：Z 升降 + 绕世界 Y 外撇）"""
    ob = bpy.data.objects["耳朵"]
    M = ob.matrix_world.copy()
    R_M = M.to_3x3()
    O_w = M.translation
    pivot = Vector(PIVOT_EAR) / 1000.0
    Z0 = Z0_EAR / 1000.0
    dz = Vector((0.0, 0.0, ((ear_pos_z_mm if ear_pos_z_mm is not None else Z0_EAR) - Z0_EAR) / 1000.0))
    th = math.radians(-(ear_tilt_deg or 0.0))   # 正=外撇（左耳源网格）
    Rw = Matrix.Rotation(th, 3, 'Y')
    R_loc = (R_M.inverted() @ Rw @ R_M)
    T_loc = R_M.inverted() @ (Rw @ (O_w - pivot) + pivot + dz - O_w)
    return T_loc, R_loc.to_euler()

r = compute(PARAMS)
ng = bpy.data.node_groups["VSK_等比缩放"]
ids = {it.name: it.identifier for it in ng.interface.items_tree if it.item_type == "SOCKET"}
for name in OBJECTS:
    ob = bpy.data.objects[name]
    m = ob.modifiers[VSK_SCALE]
    m[ids["缩放系数 s"]] = r["s"]
    ob.update_tag()

ob = bpy.data.objects["视孔"]
ob.modifiers[VSK_SCALE][ids["视孔目标间距 mm"]] = PARAMS["view_spacing_mm"]
ob.update_tag()

# 壁厚（真实毫米，不随 s）
wt = PARAMS["structure"]["wall_thickness_mm"] / 1000.0
h = bpy.data.objects["头壳"]
for m in h.modifiers:
    if m.type == 'SOLIDIFY' and abs(m.thickness - wt) > 1e-7:
        m.thickness = wt
        h.update_tag()

# 耳朵姿态（参考空间，随 s）
T_loc, R_eul = ear_write(PARAMS["ear_position_z_mm"], PARAMS["ear_tilt_deg"])
oe = bpy.data.objects["耳朵"]
me = oe.modifiers[VSK_SCALE]  # 平移/旋转在 VSK_耳朵 上
mea = oe.modifiers.get("VSK耳朵")
fids = {it.name: it.identifier for it in mea.node_group.interface.items_tree if it.item_type == 'SOCKET'}
cur_t = mea[fids["平移(m)"]]; cur_r = mea[fids["旋转欧拉(rad)"]]
if [round(x,6) for x in T_loc] != [round(x,6) for x in cur_t] or [round(x,6) for x in R_eul] != [round(x,6) for x in cur_r]:
    mea[fids["平移(m)"]] = [T_loc.x, T_loc.y, T_loc.z]
    mea[fids["旋转欧拉(rad)"]] = [R_eul.x, R_eul.y, R_eul.z]
    oe.update_tag()

# remesh（真实毫米）
rm = PARAMS["remesh_mm"] / 1000.0
ov = bpy.data.objects["视孔"]
for m in ov.modifiers:
    if m.type == 'REMESH' and abs(m.voxel_size - rm) > 1e-7:
        m.voxel_size = rm
        ov.update_tag()

# Phase 1 五官参数（头壳+低面封闭双写；低面封闭另有跨对象驱动器实时跟随）
ngw = bpy.data.node_groups.get("VSK_五官")
if ngw:
    wids = {it.name: it.identifier for it in ngw.interface.items_tree if it.item_type == "SOCKET"}
    wvals = {"眼孔X位移": PARAMS["eye"]["dx_mm"], "眼孔Z位移": PARAMS["eye"]["dz_mm"],
             "眼孔宽倍率": PARAMS["eye"]["scale_x"], "眼孔高倍率": PARAMS["eye"]["scale_y"],
             "眼孔倾斜角": PARAMS["eye"]["tilt_deg"],
             "嘴宽倍率": PARAMS["mouth"]["width_scale"], "嘴角上扬角": PARAMS["mouth"]["smile_deg"]}
    for wname in ("头壳", "头壳低面封闭"):
        ow = bpy.data.objects.get(wname)
        mw = ow.modifiers.get("VSK五官") if ow else None
        if mw:
            for k, v in wvals.items():
                if abs(mw[wids[k]] - v) > 1e-9:
                    mw[wids[k]] = v
            ow.update_tag()

bpy.context.view_layer.update()
bpy.context.evaluated_depsgraph_get().update()

head = bpy.data.objects["头壳"]
head["vsk_params"] = {**q(PARAMS), "required_mm": q(PARAMS["required_mm"])}
head["vsk_params"]["wearer"] = q(PARAMS["wearer"])
head["vsk_params"]["structure"] = q(PARAMS["structure"])
head["vsk_result"] = q(r)
head.update_tag()
print(json.dumps(r, ensure_ascii=False))
if not r["meets"]:
    print("警告：所选档位不满足需求下限，推荐档位 =", r["recommended_tier"])
