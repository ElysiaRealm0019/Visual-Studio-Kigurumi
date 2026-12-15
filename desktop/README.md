# Visual Studio Kigurumi · 桌面版

## Windows x64

在 Windows 10/11 x64 上安装 Node.js x64 22.12+（含 npm）、uv 和 PowerShell 5.1+。首次构建需要联网。在仓库根目录执行：

```powershell
npm --prefix desktop run build:win64
```

也可以直接运行 `./desktop/build-win64.ps1`。脚本自动准备独立的 Python 3.12 构建环境、安装依赖并构建前后端，最终通过 `win64.cjs` 生成 NSIS 安装包 `desktop/release/VSK-<版本>-win-x64-setup.exe`。不会自动发布。

- `./desktop/build-win64.ps1 -Unpacked`：只生成 `desktop/release/win-unpacked/`，分发时需保留整个目录。
- `./desktop/build-win64.ps1 -SkipInstall`：依赖已安装且锁文件未变化时跳过安装。可与 `-Unpacked` 组合。
- 构建后运行 `npm --prefix desktop test`，用隔离目录测试启动、配置、导入导出和重启。

Windows 版使用 `%LOCALAPPDATA%\Visual Studio Kigurumi\Studio\` 存放本机配置、项目和引导图，可从「项目 → 打开数据目录」访问。`Ctrl+,` 打开设置，`Ctrl+Shift+P` 返回项目列表。关闭主窗口即退出。内置服务仅监听本机回环地址的动态端口，每次启动生成独立的会话凭据。

## macOS

双击 `release/mac-arm64/Visual Studio Kigurumi.app` 启动。用 `⌘,` 选择模型和填写 API 配置，`⇧⌘P` 返回项目列表。关闭窗口后，点击 Dock 图标恢复；`⌘Q` 退出应用及内置服务。

在「项目 → 在 Finder 中显示数据目录」中可以找到 `~/Library/Application Support/Visual Studio Kigurumi/Studio/`。其中 `runtime/` 保存项目和图片，`runtime/settings-overrides.json` 保存本机连接和明文密钥，`ref/guides/` 保存本机引导图。应用包和 `.vkp` 项目导出均不包含该配置文件和引导图库。换机后需要自行配置。使用外部 CLI 或 Blender 时需另行安装并配置相应程序。

在「设置 → 效果图引导图」打开 `Studio/ref/guides/`。参考图分析模型会逐张分析所有有效 PNG、JPEG、WebP 成品照，提取共同特征。可在设置中提前分析，也可在首次生成效果图时自动分析，可能产生 API 费用。分析结果保存在 `Studio/runtime/guide-features/`，同一模型会复用未变动的图片分析。头壳正视图、修订与四视图使用汇总特征，并附上按文件名排序的前 3 张（建议用 `01.jpg`、`02.jpg`、`03.jpg` 排序，图片槽位不足时合并）。2D 设定稿不使用这些图片。移走全部照片后恢复原有 `ref/` 参考图或文字风格要求。

图片 API 生成头壳正视图时，第一张输入是主参考。前 3 张引导照仅取局部灰度材质，合并为一张辅助图，避免混入其他角色的外形和配色。修订和四视图仍以已确认的头壳为底图。自动提取失败时仍会使用图片引导，可在设置中重试提取。任务目录的 `product-guides.json` 记录引导图数量、实际选用的文件名和是否使用了特征摘要。

### 从源码构建 macOS 版

在仓库根目录使用 Node.js 22.12+、uv 和 macOS 命令行工具：

```sh
uv venv --python 3.12 backend/.venv
uv pip install --python backend/.venv/bin/python -r backend/pyproject.toml pyinstaller==6.22.3
npm --prefix frontend ci
npm --prefix desktop ci
npm --prefix desktop run build:mac
npm --prefix desktop test
```

构建脚本生成当前架构的本地签名应用。测试会启动打包后的应用，使用临时数据目录验证新建项目、上传、界面交互、重启、导出与导入。
