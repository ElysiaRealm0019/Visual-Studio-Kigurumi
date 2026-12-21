# Visual Studio Kigurumi (V.S.K)

[中文](README.md) | English

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/logo-dark-mode.png" />
    <img src="docs/logo.png" alt="Visual Studio Kigurumi" width="160" />
  </picture>
</p>

V.S.K is a web tool for designing kigurumi head shells. Upload character references, talk to the design assistant, and get a 2D character design, then a finished head-shell product view and a four-view sheet. Every image can also be adjusted by hand in a built-in editor, and every result is kept in the project's version history.

V.S.K is an independent project based on [KigCraft](https://kigcraft.com) by SeaRabbit / 海兔 (user group QQ 934715528). The conversational workflow, workspace and generation pipeline come from KigCraft; V.S.K adds pluggable model backends, a settings page, editor improvements and prompt tuning.

## How it works

Each character is a project. The assistant on the right drives a two-stage flow and stops for your approval before each paid step:

1. **Character design**: it analyses the references and generates a 2D design (front view, optionally four views). If something essential is missing or contradictory, such as which character is meant or hidden ears, it asks one short question first.
2. **Head shell**: once you approve a design, it generates the head-shell front view (product photo style). After you approve that, it generates the head-shell four-view sheet.

You can ask for changes in chat at any step, or edit the image yourself and save it as a new version. The assistant sees those versions too.

## Features

- **IDE-style workspace**: an explorer with references and the version tree, a tabbed canvas, the assistant panel and a status bar. Dark and light themes.
- **Manual editor** with live mesh deformation in the browser (no AI call):
  - proportion, face shape, eyes (size, lids, iris, tail), brows and mouth sliders, with draggable landmarks;
  - liquify and annotation;
  - local regeneration of a masked area.
  - Saving creates a new version (Ctrl+S).
- **Local drafts**: unsaved edits are kept per version in the browser (IndexedDB) and restored when you switch back or reload.
- **Automatic eye symmetry**: when the reference or a draft has uneven eyes (one higher, lower or larger), every generation stage is told to build one mirrored, level pair instead; once an image is generated, the app also measures the eye landmarks in the browser and deterministically corrects the pixels into a derived version (its source reads "Auto symmetry"), which the next stage and the editor then use. That pass costs no image generation and never rewrites a version you saved by hand.
- **Settings page** (`/settings`):
  - choose the chat assistant LLM, the reference-analysis LLM and the image backend;
  - fill in API keys, endpoints and model names without editing `.env`.
- **Cost guards**: approval checkpoints between stages, plus a per-message generation cap (`AGENT_MAX_GENERATIONS_PER_TURN`).
- **Languages**: Chinese, English and Japanese UI.

## Quick start (Windows, no Docker)

Local development needs no Docker. The backend is a single FastAPI process: generation jobs run inside it (there is no separate worker), state lives in SQLite and JSON files, and outputs go to `runtime/`.

```powershell
Copy-Item .env.example .env
.\scripts\start-local.ps1
```

The script:

- creates `backend\.venv` and installs frontend dependencies on first run;
- starts the API on `127.0.0.1:18000` and the app on <http://localhost:5173>;
- `-Lan` makes the app reachable from other devices on your network;
- Ctrl+C stops both.

Then open **Settings** (gear icon, top right), pick your backends and enter their API keys.

## Backends

There are three roles, each configured separately on the settings page or in `.env`:

| Role | Setting | Options |
| --- | --- | --- |
| Chat assistant (calls the tools) | `AGENT_LLM_PROVIDER` | `openai_compatible` (any OpenAI-compatible API with tool calling; default Volcengine Ark `doubao-seed-2-0-pro`), `claude_code` |
| Reference analysis (safety check + details) | `LLM_PROVIDER` | `openai_compatible` (needs a vision model), `codex`, `claude_code` |
| Image generation | `IMAGE_PROVIDER` | `ark` (Seedream), `siliconflow` (Qwen-Image-Edit), `codex`, `codex_bridge` |

A setup with only one Volcengine Ark Agent Plan key:

```dotenv
AGENT_LLM_PROVIDER=openai_compatible
LLM_PROVIDER=openai_compatible
IMAGE_PROVIDER=ark
ARK_API_KEY=your-agent-plan-key
```

Empty analysis and assistant keys fall back to the Ark key when they use the Ark endpoint.

### Where settings are stored

- Settings are saved to `settings-overrides.json` and take precedence over `.env`. The macOS app uses `~/Library/Application Support/Visual Studio Kigurumi/Studio/runtime/`. Profiles and guide photos are excluded from app builds and `.vkp` exports.
- Source installations use `Visual Studio Kigurumi/` under `%LOCALAPPDATA%` on Windows, `~/Library/Application Support/` on macOS or `${XDG_CONFIG_HOME:-~/.config}` on Linux. Docker Compose uses the `vsk-settings` volume.
- A custom `RUNTIME_SETTINGS_PATH` still takes precedence for source installations. To switch from a legacy path, stop the service, move the file to the directory above and clear the variable. Resetting the defaults deselects profiles but retains saved connections.
- API keys are write-only: the page only shows whether a key is set and its last four characters.
- Keys are stored in plain text on this machine. `runtime/` is gitignored.
- With `APP_ENV=production` the settings page is read-only.

### Hot-reloadable prompts

All prompt texts (the per-stage image prompts, the reference-analysis and safety prompts, the per-mode generation
constraints, and the chat assistant's system prompt) have in-code defaults and support sparse overrides: edit
`runtime/prompts.json` (path configurable via `PROMPTS_FILE`) and only write the keys you want to change - every
other key keeps its built-in default. Saving the file takes effect on the next generation, no restart needed;
deleting a key or emptying it reverts to the default.

- The built-in default and current value of every key are listed by `GET /api/settings/prompts` (including an
  overridden flag); the full key list lives in `backend/app/prompts/registry.py`.
- Values are strings; the five `constraints.*` keys are arrays of strings. A broken file (invalid JSON, wrong
  types) only logs a warning and falls back to the defaults entirely - generation keeps working.
- The eye-symmetry rule is `eye_symmetry_line`; each stage also repeats it as a non-negotiable entry inside its
  `constraints.*` list.

### Backend notes

- **Volcengine Ark**: needs the Agent Plan dedicated key; other Ark keys do not work.
  - Up to `ARK_MAX_REFERENCE_IMAGES` references are sent per request (default 4); the rest are merged into one contact sheet.
  - Four-view sheets request `1920x1280` by default.
- **SiliconFlow**: sends at most three images per request.
  - Local revision only edits the masked crop and composites it back.
  - Try the API with `tools\siliconflow_probe.py`.
- **Codex / Claude Code**: use the logged-in CLI on the host, so no API key is needed but each step is slower.
  - `codex_bridge` runs Codex outside the backend container; start it with `tools\start_codex_bridge.ps1` and set `CODEX_BRIDGE_TOKEN`.
  - Claude cannot generate images, so it only serves the LLM roles.
- All generated images carry V.S.K's own "AI generated" watermark. Platform watermarks are turned off.

### 3D head-shell builds (optional)

The `/blender` page turns parameter sliders into a printable head shell. It writes `params.json`, then runs `blender/build_shell.py` as a headless Blender subprocess started by the API process (no separate service), producing preview renders and parts (front shell, back shell, eyeline) in `runtime/blender/<job id>/`.

It stays disabled until both of these are reachable:

| Setting | Meaning |
| --- | --- |
| `BLENDER_PATH` | Blender executable (default: `blender` on `PATH`) |
| `BLENDER_SHELL_BLEND` | base `.blend` file; leave it empty to keep the page disabled |

Each build is capped by `BLENDER_TIMEOUT_SECONDS` (default 600) and runs at most `BLENDER_PARALLELISM` at a time (default 1); it can be cancelled from the page. The API Docker image does not include Blender, so in a container deployment leave `BLENDER_SHELL_BLEND` empty and the page reports why it is unavailable; a local run uses the Blender installed on your machine.

### Product reference images (optional)

The repository does not ship product photos. To constrain the finished head-shell style (background, shell material, wig texture, lighting), put your own PNGs in `ref/` (gitignored):

| File | Used for |
| --- | --- |
| `ref/product-reference.png` | head-shell front view |
| `ref/turnaround-reference.png` | head-shell four-view sheet |

The photo only sets the finished-product look (matte shell, lens eyes, wig, lighting); the character comes entirely from the design. Use a front close-up of a head shell with its wig on a plain background, without stands, text or watermarks (`CODEX_PRODUCT_REFERENCE_PATH` sets the path). With `HEAD_SHELL_EDIT_STYLE_PHOTO=true` the front is made by editing this photo into your character instead: more photographic, but the face drifts toward the photo's character.

## Docker

```powershell
Copy-Item .env.example .env   # then fill in your API keys, endpoints and models, and replace the placeholder secrets
docker compose up --build
```

Compose runs two services and nothing else:

- `api`: the FastAPI process itself, which runs generation jobs in-process and manages head-shell builds as headless Blender subprocesses;
- `frontend`: nginx serving the built app and proxying `/api` to the API.

There is no separate worker, Postgres, Redis or object store. Job state and generated files live in SQLite and the filesystem under `runtime/`, which compose bind-mounts. The app runs at <http://localhost:15173> and the API at <http://localhost:18000/health>.

To use the CLI backends, mount logged-in config directories:

- Codex: copy `%USERPROFILE%\.codex` to `runtime\codex-home`, or set `CODEX_CONFIG_DIR` on Linux.
- Claude Code: copy `%USERPROFILE%\.claude` to `runtime\claude-home`. On macOS the login lives in the Keychain, so copy the directory from a Linux or Windows host instead.

## Deployment

On the server, create a production `.env` with at least:

- `APP_ENV=production` (this also makes the settings page read-only)
- `ALLOW_FIXTURE_GENERATION=false`
- a strong `ADMIN_AUDIT_PASSWORD`
- `CORS_ALLOWED_ORIGINS`
- the backends and API keys you actually use
- `API_BIND_HOST` and `FRONTEND_BIND_HOST` if the app must be reachable from outside the host (they default to `127.0.0.1`), or put a reverse proxy in front

Then deploy the current commit:

```powershell
.\scripts\deploy-ssh.ps1 -KeyPath "$env:USERPROFILE\.ssh\id_ed25519" -SshTarget "deploy@example.com" -RemoteAppDir "/opt/vsk"
```

The script requires a clean working tree and an existing production `.env` on the server, uploads a `git archive`, refuses fixture or mock generation providers, and rebuilds only the `api` and `frontend` containers. State and outputs stay in `runtime/` next to the compose file.

Never commit `.env` or `settings-overrides.json`; both may contain keys.

## Development

```powershell
# frontend
cd frontend; npm install; npm run dev; npm test

# backend
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -e .[dev]
.\.venv\Scripts\python -m pytest
```

Design notes are in [docs/plans](docs/plans/). Current status and implementation details are in [docs/handover.md](docs/handover.md).

## License

The application follows KigCraft’s [GPL-3.0-or-later](LICENSE), which permits commercial use. From v0.1.1, only the standalone tools, original prose and documentation artwork [listed here](LICENSING.md) use the [MIT-NC non-commercial license](LICENSE-MIT-NC). Third-party materials retain their own terms.
