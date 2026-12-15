## 6. HTTP API 标准（/api/blender）

本章规定 KiguBench 后端对外的 HTTP 契约：端点、请求/响应模型、任务状态机、文件服务、可用性判定与持久化行为。它**不**规定 Blender 构建进程命令行与 `result.json` 全字段（§5）、flat 参数语义与派生算法（§3）、v2 文档格式与转换算法（§2）。

**证据与实测约定**：所有 `file:line` 均相对仓库根 `F:\KiguBench`。缩写：`router.py`/`schema.py`/`service.py` = `backend/app/blender/` 下同名文件；`config.py`=`backend/app/core/config.py`；`main.py`=`backend/app/main.py`；`sizing.py`=`blender/shell_builder/sizing.py`；`media.py`=`backend/app/images/media.py`；`test_blender.py`=`backend/tests/test_blender.py`。标 **【实测】** 的结论在 2026-11-16 用 `backend\.venv`（Python 3.12.11 / FastAPI 0.116.1 / pydantic 2.13.5）以 `httpx.ASGITransport` 直连 `app.main.create_app()` 验证（不经 uvicorn 网络层），或读取真实历史任务 `runtime/blender/f0208df4-3f89-47e8-bccf-3e6c2fb868c8/` 的落盘文件复现。`⚠️` 标记风险或与直觉不一致处。

### 6.1 端点总表

业务 router 声明 `prefix="/blender"`（`router.py:20`），在 `main.py:73` 以 `prefix="/api"` 挂载，因此对外完整路径是 `/api/blender/...`。所有端点无鉴权依赖（`router.py` 未使用 `Depends`/安全依赖），请求与响应均为 UTF-8 JSON（文件端点除外）。

| # | 方法 | 路径（省略 `/api/blender` 前缀） | 请求体 | 成功响应 | 成功码 | 主要错误 | 实现 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | GET | `/status` | 无 | `dict`：`available`/`reasons`/`blender`/`blend` | 200 | 无声明错误 | `router.py:66-68` |
| 2 | GET | `/schema` | 无 | `dict`：`schema`（注册表全文）+`presets`（预设数组） | 200 | 503 schema 不可用 | `router.py:71-74` |
| 3 | POST | `/validate` | `ParamSnapshot` | `ValidatedParams` | 200 | 422 请求体非法；503 schema 不可用 | `router.py:77-80` |
| 4 | POST | `/jobs` | `ParamSnapshot` | `BlenderJobOut` | 201 | 422 请求体非法；503 Blender 不可用或 schema 不可用 | `router.py:83-91` |
| 5 | GET | `/jobs?limit=20` | 无（query `limit`） | `list[BlenderJobOut]` | 200 | 422 `limit` 非整数 | `router.py:94-96` |
| 6 | GET | `/jobs/{job_id}` | 无 | `BlenderJobOut` | 200 | 404 任务不存在 | `router.py:99-104` |
| 7 | POST | `/jobs/{job_id}/cancel` | 无 | `BlenderJobOut`（可能仍是 running，见 §6.3） | 200 | 404 任务不存在 | `router.py:107-112` |
| 8 | GET | `/jobs/{job_id}/files/{name}` | 无 | 文件字节（`FileResponse`） | 200/206 | 404 文件不可服务 | `router.py:115-122` |
| 9 | HEAD | `/jobs/{job_id}/files/{name}` | 无 | 与 GET 相同响应头、无响应体 | 200 | 404 文件不可服务 | `router.py:115-122` |

**错误体约定**：`HTTPException` 返回 `{"detail": "<字符串>"}`；pydantic 请求体校验失败返回 FastAPI 标准 `422`，`detail` 为元素数组。实测 422 例：`source="robot"` → `{"type":"literal_error","loc":["body","source"],"msg":"Input should be 'manual' or 'agent'"}`；`note` 超 500 字符 → `string_too_long`。

| 状态码 | 触发条件 | `detail` 原文 | 证据 |
| --- | --- | --- | --- |
| 404 | 任务 id 未知、非 UUID、或目录已删除 | `Blender job not found` | `router.py:103,111` |
| 404 | 文件名不在白名单/不安全/后缀不可服务/文件不在盘上 | `File not found` | `router.py:119` |
| 404 | 路径形状不匹配路由（如 `..%2Fjob.json`） | `Not Found`（FastAPI 路由层，实测） | `router.py:115` |
| 422 | 请求体字段类型/长度/枚举不合法，或 `limit` 非整数 | FastAPI 标准数组 | `schema.py:74-87`；pydantic |
| 503 | Blender 不可用（仅 POST `/jobs`） | `reasons` 以 `；` 连接，如 `未设置 BLENDER_SHELL_BLEND（基座 .blend 路径）；找不到 Blender 可执行文件：blender`（实测） | `router.py:85-87` |
| 503 | `sizing.py`/`schema.json` 缺失或不可加载（`/schema`、`/validate`、`/jobs`） | `找不到 <路径>` 或 `无法加载 <路径>` | `router.py:59-63`；`schema.py:36,45,52` |
| 206 | 文件 GET 带 `Range` 头时由 Starlette `FileResponse` 支持（实测 `bytes 0-1/26467684` → 206） | — | `router.py:122` |

时间字段统一为 UTC ISO-8601，`utc_now().isoformat()` 产生带微秒、`+00:00` 后缀的字符串（`service.py:118,288`；`backend/app/core/time.py:4-5`）。

### 6.2 数据模型

#### 6.2.1 ParamSnapshot（请求体）

| 字段 | 类型 | 默认 | 约束/语义 | 证据 |
| --- | --- | --- | --- | --- |
| `schema_version` | `int \| null` | `null` | 生产该快照的注册表版本；与当前不一致只产生 warning，不改变校验规则 | `schema.py:77`；`sizing.py:25-29` |
| `params` | `dict[str, Any]` | `{}` | **flat 参数**（64 个 `group.name` 形式的键，§3）；未知键丢弃并记 warning，永不报错 | `schema.py:78`；`sizing.py:40-62` |
| `source` | `Literal["manual","agent"]` | `"manual"` | 仅这两个值；其它值 422 | `schema.py:79` |
| `note` | `str` | `""` | 最长 500 字符，超出 422；随 `params.json` 落盘并在 `BlenderJobOut` 回显 | `schema.py:80`；`service.py:127-128`；`router.py:54` |

补充事实：pydantic 默认忽略未知**顶层**字段，实测 `{"bogus_top":1}` 返回 200 且不影响校验【实测】。`schema_version` 只在 `validate_snapshot` 里用于生成提示（`schema.py:94-96`），落盘 `params.json` 的 `schema_version` 始终是服务器当前版本而非客户端提交值（`schema.py:99`；`service.py:126-130`）。

#### 6.2.2 ValidatedParams（`/validate` 响应）

| 字段 | 类型 | 语义 | 证据 |
| --- | --- | --- | --- |
| `schema_version` | `int` | 服务器当前注册表版本，当前为 `1` | `schema.py:84,99`；`blender/params/schema.json:2` |
| `params` | `dict[str, Any]` | 规范化后的**全量**参数（64 键，含默认值、夹取/取整后的值） | `sizing.py:40-62` |
| `warnings` | `list[str]` | 顺序：`schema_version` 不一致提示（如有）→ 参数级 warning（按入参迭代顺序）→ `derived.notes` | `schema.py:93-101`；`sizing.py:50-62,97-102` |
| `derived` | `dict[str, Any]` | 尺寸派生结果，字段与算法见 §3.4（`tier/s_req/s/step/recommended_tier/tightest_axis/required_mm/actual_mm/meets/view_spacing_mm/...`） | `sizing.py:130+` |

#### 6.2.3 BlenderJobOut（任务响应）

`response_model=BlenderJobOut`（`router.py:23-37`），由内存/磁盘任务对象经 `_out()` 投影（`router.py:40-56`）；任务对象中的 `snapshot` 字段**不在**响应里，而是摊平为 `note`/`source`。

| 字段 | 类型 | 语义 | 证据 |
| --- | --- | --- | --- |
| `id` | `str` | UUID4 字符串，同时是 job 目录名 | `service.py:114` |
| `status` | `str` | `queued`/`running`/`succeeded`/`failed`/`cancelled` | `service.py:29,113-123,166-177,275-293` |
| `progress` | `int` | 0=queued；运行中夹取 5–99；成功固定 100；失败/取消保留最后值（实测取消停在 5、失败停在 99） | `service.py:222,256,286` |
| `phase_label` | `str` | 中文阶段标签：`排队中`/`启动 Blender`/`VSK_PROGRESS` 行内 label/`构建完成`/`构建失败`/`已取消` | `service.py:117,222,255,282` |
| `created_at` | `str` | 创建时间（UTC ISO） | `service.py:118` |
| `finished_at` | `str \| null` | 终态写入时间；未终态为 `null` | `service.py:288` |
| `params` | `dict` | 创建时 `ValidatedParams.params` 快照 | `service.py:120` |
| `derived` | `dict` | 创建时派生结果快照 | `service.py:121` |
| `warnings` | `list[str]` | 创建时校验 warning ∪ 构建结束后的 `result.warnings`（去重保序） | `service.py:122,278-281` |
| `error` | `str \| null` | 失败原因（成功/取消为 `null`） | `service.py:235-236,266-272` |
| `result` | `dict \| null` | `result.json` 内容，**剔除 `traceback` 键**，并已合并 warnings | `service.py:263,279-281` |
| `log_tail` | `list[str]` | Blender stdout+stderr 合并后的最后 ≤40 行 | `service.py:36,244-248` |
| `note` | `str` | `snapshot.note` | `router.py:54` |
| `source` | `str` | `snapshot.source` | `router.py:55` |

#### 6.2.4 实测响应 A：POST /api/blender/validate

请求体：`{"schema_version":1,"params":{"base.size_tier":"custom","fit.head_circumference_mm":640,"fit.head_width_mm":180,"fit.head_height_mm":235,"fit.ipd_mm":70,"eye.width_scale":9,"bogus.key":1},"source":"agent","note":"probe"}`。**【实测】**（httpx ASGITransport）。为节省篇幅以下只保留 8 个 `params` 键（实际返回全部 64 键），`warnings`/`derived` 未删改：

```json
{
  "schema_version": 1,
  "params": {
    "base.size_tier": "custom",
    "fit.head_circumference_mm": 640.0,
    "fit.head_width_mm": 180.0,
    "fit.head_height_mm": 235.0,
    "fit.ipd_mm": 70.0,
    "eye.width_scale": 1.6,
    "view.spacing_mm": null,
    "output.export_formats": ["glb", "stl"]
  },
  "warnings": [
    "eye.width_scale: 9 高于上限 1.6，已夹取",
    "未知参数已忽略: bogus.key"
  ],
  "derived": {
    "tier": "custom", "s_req": 1.0758, "s": 1.08, "step": 0.01,
    "recommended_tier": "extra", "tightest_axis": "depth",
    "required_mm": [245.2, 261.7, 282.6],
    "derived_from_wearer": [245.2, 261.7, 282.6],
    "actual_mm": [255.9, 262.8, 307.5],
    "meets": true,
    "view_spacing_mm": 70.0, "view_spacing_source": "ipd",
    "neck": {"minor_mm": 140.5, "major_mm": 143.2},
    "notes": []
  }
}
```

#### 6.2.5 实测响应 B：BlenderJobOut

**【实测】** `GET /api/blender/jobs/f0208df4-3f89-47e8-bccf-3e6c2fb868c8`，由 `runtime/blender/f0208df4-…/job.json` 读盘重建（`service.py:139-155`），非 fixture、非 mock。该任务 2026-10-13T16:56Z（本地 10-14）用旧快照（46 个 flat 键）构建成功。以下 14 个顶层字段完整保留；`params` 节选 6 键（实际 46）、`result.files` 节选 2 项（实际 9）、`log_tail` 节选 3 行（实际 40）：

```json
{
  "id": "f0208df4-3f89-47e8-bccf-3e6c2fb868c8",
  "status": "succeeded",
  "progress": 100,
  "phase_label": "构建完成",
  "created_at": "2026-10-13T16:56:54.494782+00:00",
  "finished_at": "2026-10-13T16:57:13.138756+00:00",
  "params": {
    "base.size_tier": "custom",
    "fit.head_circumference_mm": 640.0,
    "fit.ipd_mm": 70.0,
    "face.slide": 1.29,
    "structure.wall_thickness_mm": 2.62,
    "output.views": ["front", "three_quarter", "side"]
  },
  "derived": {
    "tier": "custom", "s_req": 1.0758, "s": 1.08, "step": 0.01,
    "recommended_tier": "extra", "tightest_axis": "depth",
    "required_mm": [245.2, 261.7, 282.6],
    "derived_from_wearer": [245.2, 261.7, 282.6],
    "actual_mm": [255.9, 262.8, 307.5],
    "meets": true,
    "view_spacing_mm": 70.0, "view_spacing_source": "ipd",
    "neck": {"minor_mm": 140.5, "major_mm": 143.2},
    "notes": [], "shoulder_ratio": 1.471
  },
  "warnings": ["front_shell 有 8 条非流形边（打印前请检查）", "back_shell 有 12 条非流形边（打印前请检查）"],
  "error": null,
  "result": {
    "ok": true,
    "blender_version": "5.1.2",
    "blend_file": "F:\\Pulsar_VSKAdapt\\ProjectPulsar_Base.blend",
    "warnings": ["front_shell 有 8 条非流形边（打印前请检查）", "back_shell 有 12 条非流形边（打印前请检查）"],
    "files": [
      {"kind": "render", "view": "front", "format": "png", "name": "render_front.png", "bytes": 906064},
      {"kind": "model", "part": "front_shell", "format": "stl", "name": "front_shell.stl",
       "vertices": 264674, "faces": 529352, "non_manifold_edges": 8, "boundary_edges": 0,
       "manifold": false, "size_mm": [273.2, 174.8, 292.2], "bytes": 26467684}
    ],
    "schema_version": 1,
    "measured": {"width_mm": 255.6, "depth_mm": 263.7, "height_mm": 305.7,
                 "vertices": 216574, "wall_thickness_mm": 2.62},
    "timings_s": {"geometry": 5.19, "render": 11.09, "export": 1.4, "total": 17.68}
  },
  "log_tail": ["00:57:12 | INFO: Finished glTF 2.0 export in 0.04336714744567871 s", "VSK_PROGRESS 100 完成", "Timer 'STL Export' took 5.89 ms"],
  "note": "",
  "source": "manual"
}
```

注意该响应 `params` 只有 46 键：任务持久化了**创建当时**的参数快照，之后注册表新增的字段不会回填，读取历史任务时不要假设键数等于当前 64（§6.6.1）。

### 6.3 任务状态机

```text
POST /jobs ──201──> queued ──拿信号量──> running ──code==0 且 result.ok──> succeeded (progress=100, phase=构建完成)
                      │                    │
                      │ cancel（无子进程）   ├─ 显式 cancel ──────────────> cancelled (phase=已取消)
                      └──────> cancelled    ├─ 超时被 kill 且 code!=0 ───> failed "构建超时（>600s）"
                                            ├─ code!=0 或 result.ok=false ─> failed（error=result.error 或 "Blender 退出码 N"）
                                            └─ Popen 抛 OSError ──────────> failed "无法启动 Blender：…"
```

| 状态 | `progress` | `phase_label` | 进入条件 | 证据 |
| --- | --- | --- | --- | --- |
| `queued` | 0 | `排队中` | `create()` 建任务并落盘 params.json/job.json，返回 201【实测】 | `service.py:112-134`；`router.py:83-91` |
| `queued`（等并发槽） | 0 | `排队中` | 进程信号量 `max(1, BLENDER_PARALLELISM)` 被占满时 `run()` 阻塞；此期间被取消者不会再启动 | `service.py:192-198` |
| `running` | 5→ | `启动 Blender`→`VSK_PROGRESS` label | 工作线程启动 Blender 子进程 | `service.py:222,249-256` |
| `succeeded` | 100 | `构建完成` | `code==0` 且 `result.json.ok==true` | `service.py:268-269,282-286` |
| `failed` | 保留最后值 | `构建失败` | 启动失败/超时/退出码非 0/`ok=false` | `service.py:235-236,266-272,282,286` |
| `cancelled` | 保留最后值 | `已取消` | 显式取消（queued 立即；running kill 子进程） | `service.py:166-177,264-265` |

关键语义：

- **进度协议**：子进程在 stdout 打印 `VSK_PROGRESS <percent> [label]`，后端解析后写入 `min(99, max(5, percent))`，即 0–4 显示 5、≥99 显示 99；非法行/非整数 percent 忽略；label 可空（`service.py:244-256`）。实测打印 `VSK_PROGRESS 0` 时读到 5、打印 `VSK_PROGRESS 150` 时读到 99【实测】。成功时后端强制置 100（`service.py:286`）。
- **超时**：工作线程启动 `threading.Timer(BLENDER_TIMEOUT_SECONDS, proc.kill)`；当 `elapsed >= 超时` 且退出码非 0 时状态 `failed`、error 固定为 `构建超时（>{n}s）`（`service.py:240-241,266-267`）。默认 600 s（`config.py:102`）。
- **失败原因优先级**：显式取消优先于超时与退出码（`service.py:264-272`）；否则 `result.error`（Blender 写入的异常文本，实测 `RuntimeError: boom`）优先于兜底 `Blender 退出码 {code}`。
- **告警合并**：终态时 `job.warnings = 去重(创建时 warnings + result.warnings)`（`service.py:278-281`）；`result.traceback` 在 API 响应中被剔除（`service.py:281`），但 `result.json` **文件**仍保留 traceback（`blender/build_shell.py:114`），可从文件端点下载（§6.4）。
- **取消**：`cancel()` 对已终态任务是 no-op（原样返回）；`queued` 任务直接改 `cancelled`；`running` 任务加入取消集合并 `proc.kill()`，之后由工作线程收尾为 `cancelled`（`service.py:166-177,264-265`）。⚠️ **运行中任务的 cancel 响应体可能仍是 `running`**：`cancel()` 在触发 kill 后立即返回内存任务对象，此时工作线程尚未写入终态（实测 POST cancel → 200 `status="running"`，稍后轮询才变 `cancelled`）——消费者必须轮询到终态，不能以 cancel 响应判断结果。
- **服务重启恢复**：进程内 `_jobs` 是缓存；任务未命中缓存时从 `<job_dir>/job.json` 反序列化，若 `status` 非终态则**在内存中**改标 `failed` + `error="服务重启，任务中断"`（`service.py:139-155`）。实测：手写一个 `status="running"` 的 job.json，GET 返回 `failed`/`服务重启，任务中断`，而盘上 job.json 仍为 `running`——该标记不回写磁盘，后端再次重启还会重新标一次（无副作用）。
- **列表**：`GET /jobs` 扫描 `BLENDER_OUTPUT_DIR` 下所有含 `job.json` 的目录，逐个 `get()` 后按 `created_at` 降序、截断 `limit`（`service.py:157-164`）。`limit` 默认 20，夹取到 `[1,100]`（`router.py:94-96`）：实测 `limit=-3` → 返回 1 条、`limit=0` → 1 条、`limit=abc` → 422。损坏的 job.json 会被静默跳过（`service.py:147-150`），直接 GET 该 id 则 404。
- **消费者轮询范式**：POST /jobs 返回的 201 体固定为 `queued`（实测），应轮询 `GET /jobs/{id}` 至 `status ∈ {succeeded,failed,cancelled}`（前端同样以这三个为终态集合，`frontend/src/features/blender/blenderApi.ts:114`），再读 `result.files`/`error`。

### 6.4 文件服务

`GET|HEAD /jobs/{job_id}/files/{name}`（`router.py:115-122`）依次经过四道检查：任务存在 → 文件名安全 → 名字在允许集合且后缀可服务 → 磁盘文件存在。任一失败返回 404，不泄露磁盘路径：

1. **名字安全**：非空、不含 `/` 或 `\`、不是 `.`/`..`、不以 `.` 开头（`service.py:311-312`）。
2. **白名单**：固定 `params.json`、`result.json`，加上 `job.result.files[].name`（即构建产出的渲染图与模型）（`service.py:183-185`）。`job.json`、`secret.txt` 等一律不可下载（实测 404 `File not found`）。
3. **后缀**：`path.suffix.lower()` 必须在 `SERVED_SUFFIXES` 里，否则即使名字在白名单也 404（`service.py:186-189`）。

| 后缀 | MIME | `Content-Disposition` | 说明 | 证据 |
| --- | --- | --- | --- | --- |
| `.png` | `image/png` | 无（inline） | 渲染图 `render_<view>.png` | `media.py:15-20`；`service.py:30-35` |
| `.jpg`/`.jpeg` | `image/jpeg` | 无 | 构建当前不产出，仅继承图片媒体表 | 同上 |
| `.webp` | `image/webp` | 无 | 同上 | 同上 |
| `.glb` | `model/gltf-binary` | `attachment; filename="<name>"` | 模型附件下载 | `router.py:120-122` |
| `.stl` | `model/stl` | `attachment; filename="<name>"` | 模型附件下载（毫米网格，见 §5.4） | `router.py:120-122` |
| `.json` | `application/json` | 无 | 当前构建只登记 png/glb/stl，故实际可服务的 `.json` 只有 `params.json`/`result.json` | `service.py:30-35,183-185` |

实测响应头：`HEAD .../eyeline.glb` → 200、`content-type: model/gltf-binary`、`content-disposition: attachment; filename="eyeline.glb"`、`content-length: 1759836`；`GET .../front_shell.stl` 带 `Range: bytes=0-1` → 206、`content-range: bytes 0-1/26467684`；`GET .../render_front.png` → 200/206、`image/png`、无 disposition；`GET .../params.json` → 200/206、`application/json`、无 disposition【实测】。`GET .../..%2Fjob.json` → 404 `Not Found`（路由层不匹配）【实测】。

404 情形汇总：任务不存在/非 UUID（`service.py:179-181`）；名字不安全（`service.py:181,311-312`）；不在白名单（`service.py:183-185`）；后缀不可服务（`service.py:186`）；文件已被手工删除（`service.py:188-189`）。**`result.json` 可整文件下载**：这是拿到 API 中已剔除的 `traceback`、以及 `result.result.files` 之外字段的唯一途径。

### 6.5 可用性判定

`GET /status` 直接返回 `availability()`（`router.py:66-68`；`service.py:56-77`）：

| 字段 | 类型 | 语义 |
| --- | --- | --- |
| `available` | `bool` | `reasons` 为空即 `true` |
| `reasons` | `list[str]` | 不可用原因文本（下表 4 类，按 `blend → 可执行文件 → 构建脚本` 顺序追加） |
| `blender` | `str \| null` | 解析到的 Blender 可执行文件；先 `shutil.which(BLENDER_PATH)`，再判断该字符串是否为文件 |
| `blend` | `str \| null` | 解析后的基座 `.blend` 绝对路径；未配置时为 `null` |

| # | 条件 | `reasons` 原文 | 证据 |
| --- | --- | --- | --- |
| 1 | `BLENDER_SHELL_BLEND` 为空 | `未设置 BLENDER_SHELL_BLEND（基座 .blend 路径）` | `service.py:59-61` |
| 2 | 配置了路径但文件不存在 | `基座 .blend 不存在：<绝对路径>` | `service.py:62-63` |
| 3 | `BLENDER_PATH` 既不在 PATH 也不是文件 | `找不到 Blender 可执行文件：<BLENDER_PATH>` | `service.py:64-68` |
| 4 | `BLENDER_SCRIPTS_DIR/build_shell.py` 缺失 | `找不到构建脚本：<绝对路径>` | `service.py:69-71` |

**503 语义**：仅 `POST /jobs` 在入口检查 `available`，不可用时以 `；` 连接全部 reasons 作为 503 `detail`（`router.py:85-87`）。实测本机默认配置（无 `backend/.env`、`blender` 不在 PATH）`GET /status` 返回 `{"available":false,"reasons":["未设置 BLENDER_SHELL_BLEND（基座 .blend 路径）","找不到 Blender 可执行文件：blender"],"blender":null,"blend":null}`，`POST /jobs` 返回 503 且 `detail` 为这两条拼接【实测】。

**其它端点不受可用性影响**：`/status` 本身不做任何文件检查（只解析配置），`/schema`/`/validate` 只要求注册表可加载；`GET /jobs`、`GET /jobs/{id}`、文件端点不检查 Blender 是否存在——历史任务在 Blender 被卸载后仍可查看/下载（`router.py:66-122` 中仅 83-91 行调用 `availability`）。前端只消费 `available`/`reasons` 两个字段（`frontend/src/features/blender/blenderApi.ts:100-103`），`blender`/`blend` 会被 zod 剥掉。

⚠️ 可用性只在创建任务时检查：任务创建后若 `.blend` 被删除/Blender 被卸载，已有任务仍会尝试运行并失败于子进程侧（`service.py:200-236`）。

### 6.6 持久化、关键配置与消费者陷阱

#### 6.6.1 磁盘布局与生命周期

任务根目录 = `resolve_repo_path(BLENDER_OUTPUT_DIR)`，默认仓库根下 `runtime/blender`（`service.py:90-94`；`config.py:101`；`backend/app/core/paths.py:8-11`）。每个任务一个 UUID 子目录，`job.json` 是唯一持久事实源：

| 文件 | 写入者/时机 | 格式 | 内容 | 证据 |
| --- | --- | --- | --- | --- |
| `params.json` | 后端 `create()`（POST /jobs 时一次） | JSON、`indent=2`、中文不转义 | 服务器当前 `schema_version` + 规范化后 64 键 `params` + `source` + `note` | `service.py:124-130` |
| `job.json` | 后端 `_save()`（创建 + 每次状态变更） | 单行紧凑 JSON、`ensure_ascii=False` | `BlenderJob` 全字段 `asdict`（含 `snapshot`，比 API 多这个字段） | `service.py:96-99,131-133,101-109` |
| `result.json` | Blender 构建脚本 | JSON | `ok/blender_version/blend_file/warnings/files/schema_version/params/scale/measured/timings_s`（成功）或 `ok:false/error/traceback`（失败） | `service.py:263`；`blender/build_shell.py:114`；§5.3 |
| 产物 | Blender 构建脚本 | PNG / STL / GLB | `render_<view>.png`、`<part>.stl|.glb`，名字登记在 `result.files[].name` | §5.4；`service.py:183-185` |

真实样例 `runtime/blender/f0208df4-3f89-47e8-bccf-3e6c2fb868c8/` 实测包含 12 个文件：`job.json`、`params.json`、`result.json`、3 张 PNG、3 个部件 × (STL+GLB)【实测】。任务对象的重建只依赖 `job.json`（`BlenderJob(**json.loads(...))`，`service.py:144-150`）——进程内 `_jobs` 只是缓存，缓存未命中时由磁盘反序列化（`service.py:139-155`）；`GET /jobs` 直接扫描磁盘目录（`service.py:157-164`），因此重启不丢历史。

⚠️ **无清理策略**：`backend/app/blender/` 中不存在删除任务目录/过期清理/TTL/容量上限的代码（grep `rmtree|unlink|cleanup|retention` 无命中），也没有 DELETE 端点。每个任务永久占用磁盘（真实样例 12 个文件加总 ≈ 65 MB，主要为大尺寸 STL/GLB），只能靠运维手工删除 `runtime/blender/<id>/`；目录被手工删除后任务即不可见，`GET /jobs/{id}` 返回 404。持久化也导致历史任务保留**创建当时**的 schema：旧任务返回的 `params` 键数/派生字段可能与当前注册表不同（§6.2.5）。

#### 6.6.2 关键配置

`Settings` 通过 pydantic-settings 读取环境变量（大写字段名）与后端工作目录下的 `.env`（`config.py:9-11`）。本仓库当前**没有** `backend/.env`，下列默认值即实际生效值【实测】：

| 环境变量 | 默认值 | 语义 | 证据 |
| --- | --- | --- | --- |
| `BLENDER_PATH` | `blender` | Blender 可执行文件；先按 PATH 解析，再按路径判断 | `config.py:98`；`service.py:64-66` |
| `BLENDER_SHELL_BLEND` | `""`（空） | 基座 `.blend`；为空时 POST /jobs 恒 503 | `config.py:99`；`service.py:59-61` |
| `BLENDER_SCRIPTS_DIR` | `blender` | 脚本目录（仓库相对），需含 `build_shell.py`、`params/schema.json`、`shell_builder/sizing.py` | `config.py:100`；`schema.py:28-53`；`service.py:69-71` |
| `BLENDER_OUTPUT_DIR` | `runtime/blender` | 任务根目录（仓库相对） | `config.py:101`；`service.py:90-94` |
| `BLENDER_TIMEOUT_SECONDS` | `600` | 单次构建硬超时（Timer kill） | `config.py:102`；`service.py:240-241,266-267` |
| `BLENDER_PARALLELISM` | `1` | 进程内构建并发上限（信号量 `max(1, 值)`） | `config.py:103`；`service.py:192-194` |

相对路径以**仓库根**为基准：先取 `repo_root()`（`backend/app/core/paths.py:4-5`），再拼接相对值（`paths.py:8-11`），与后端进程 cwd 无关。`get_settings()` 带 `lru_cache`（`config.py:171-175`），修改环境变量/`.env` 后需重启后端进程才生效；`runtime/settings-overrides.json` 只能覆盖 `EDITABLE_SETTINGS` 中的键，**不含任何 `blender_*`**（`config.py:107-127,157-168`），即 Blender 相关配置只能走环境变量/`.env`，设置页无法修改。

#### 6.6.3 ⚠️ 消费者陷阱：v2 文档不能直接塞进 `params`

`ParamSnapshot.params` 只接受 **flat 键**（形如 `fit.head_circumference_mm`，注册表共 64 个，`schema_version` 见 `blender/params/schema.json:2`，§3）。`sizing.validate` 对每个入参键查注册表：命中则校验/夹取，未命中则丢弃并只追加一条 `未知参数已忽略: <key>` 警告——**该函数从不因坏值或未知键抛错**（`sizing.py:40-62`，函数注释明确 "Never raises on bad values"）。而 vsk-head v2 文档是嵌套结构，顶层键为 `format/version/id/label/notes/provenance/size/face/eye/nose/mouth/expression/parts/build/output`（`F:\Pulsar_VSKAdapt\vsk\vsk-head.v2.schema.json` 的 `properties`），**不含 `.`，与任何 flat 键都不同名**，因此整个文档塞进 `params` 会被逐键丢光：

```text
POST /api/blender/validate
{"params": {"format": "vsk-head", "version": 2, "id": "demo",
            "size": {"mode": "scale", "scale": 1.0376},
            "face": {"slide": 1.2, "eye_close": 0.3}}}
→ 200，warnings = ["未知参数已忽略: format", "未知参数已忽略: version",
                   "未知参数已忽略: id", "未知参数已忽略: size", "未知参数已忽略: face"]
→ params = 64 个默认值，derived.s = 1.0（默认 standard 头壳），无 4xx
```

上例为【实测】。同理，在 Blender 可用的部署里直接 `POST /jobs`，会返回 201 并**静默构建一个标准默认头壳**（`s=1.0`），唯一信号是 `BlenderJobOut.warnings`/`result.warnings` 里的 `未知参数已忽略: …`；不读 warnings 的消费者会把"构建成功"当成本次输入生效。正确路径：先按 §2.7 做 **v2 → flat 转换**（`to_legacy()`），只把转换后的 flat 键放进 `params`；提交前用 `POST /validate` 自检 `warnings` 不含 `未知参数已忽略`。注意两个相近但不同的字段：`schema_version=2` 只产生 `快照 schema_version=2 与当前 1 不一致，按当前 schema 校验` 警告（实测），参数仍按 flat 规则处理；`version`/`format` 则是被丢弃的未知参数键。

### 6.7 验证记录与已知风险

**pytest 实测**（在 `F:\KiguBench\backend` 下用 venv 的 python，2026-11-16 多次运行结果一致）：

```text
> backend\.venv\Scripts\python.exe -m pytest tests/test_blender.py -q
..........s                                                              [100%]
10 passed, 1 skipped in 0.94s

（加 -rs 复跑以取 skip 原因）
SKIPPED [1] tests\test_blender.py:213: set VSK_BLENDER_E2E=1 plus BLENDER_PATH / BLENDER_SHELL_BLEND
```

- pass/skip：**10 passed，1 skipped**。skip 的是真实 Blender 端到端用例（`test_blender.py:213-227`），因未设置 `VSK_BLENDER_E2E=1`（以及 `BLENDER_PATH`/`BLENDER_SHELL_BLEND`）而跳过；本章未执行真实 Blender E2E，真实构建链路由 §5 负责。
- 其余 10 个用例用假 Blender 脚本（`test_blender.py:15-39`、`42-61` 的 manager/command/monkeypatch）覆盖：schema/presets 契约（`test_blender.py:73-87`）、过期预设过滤（90-114）、schema_version 警告原文（117-120）、validate 夹取与派生（123-138）、空请求默认值（141-146）、档位不满足警告（149-156）、不可用 503（159-168）、建任务/列任务/文件白名单/附件/穿越（171-189）、失败错误透传（192-197）、取消（200-210）。
- 补充实测（本章）：三个 HTTP 探针覆盖了测试未断言的部分——201 创建体为 `queued`、运行中进度 5→99 夹取、取消响应体仍为 `running` 而最终为 `cancelled`、失败任务 `error="RuntimeError: boom"`、重启后非终态标 `failed` 且不回写、`limit` 夹取/422、503 reasons 拼接、文件响应头与 Range、真实历史任务读盘重建。

**已知风险/偏差清单**：

1. ⚠️ **取消响应非终态**：运行中任务的 `POST /cancel` 返回体可能仍是 `running`（§6.3，实测）。消费者必须轮询终态。
2. ⚠️ **重启标记不回写**：`服务重启，任务中断` 只存在于内存，`job.json` 仍是 `running`（实测，`service.py:151-154` 未调用 `_save`）。
3. ⚠️ **后端退出不回收 Blender 子进程**：`app/blender` 未注册 shutdown 钩子，后端死亡时正在构建的子进程可能变孤儿继续跑，而重启后的 API 会把任务标 `failed`（行为为代码缺失推断，非实测）。
4. ⚠️ **多 worker 部署不一致**：任务缓存、取消集合、信号量都是进程内的（`service.py:80-86`）；若以多个 uvicorn worker 运行，创建与取消可能落到不同进程——取消只会 `kill` 本进程的 `_procs`（`service.py:170-174`），另一个 worker 里的构建会继续跑完。应单 worker 部署或引入外部协调。
5. ⚠️ **无鉴权 + 无清理**：任何能访问 API 的客户端都可触发昂贵的 Blender 构建（POST /jobs 无鉴权，`router.py:83-91`）；任务与模型永久占盘（§6.6.1）。生产部署必须依赖网络边界/反向代理，并制定人工清理策略。
6. ⚠️ **warnings 是唯一软失败信号**：参数夹取、未知键、不满足佩戴者下限都只体现为 warnings，HTTP 仍 2xx（§6.2.1、§6.6.3）；集成方应把"warnings 含 `未知参数已忽略`/`已夹取`"纳入验收断言（§9）。
