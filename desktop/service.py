"""VSK desktop entry point. The service is only reachable through a private Unix socket."""
import asyncio
import os
import sys
from pathlib import Path

import uvicorn


async def serve():
    os.umask(0o077)
    resources = Path(sys.executable).resolve().parents[2]
    os.environ.update(APP_ENV="desktop", BLENDER_SCRIPTS_DIR=str(resources / "blender"))
    # Electron starts us in its per-user Studio folder. Preserve existing installations
    # and isolate desktop profiles from a development checkout or inherited .env.
    os.environ['RUNTIME_SETTINGS_PATH'] = str(Path.cwd() / 'runtime' / 'settings-overrides.json')
    os.environ.update(AGENT_LLM_PROVIDER="openai_compatible",
                      LLM_PROVIDER="openai_compatible", IMAGE_PROVIDER="ark")
    from app.main import app

    server = uvicorn.Server(uvicorn.Config(
        app, uds=sys.argv[1], access_log=False, ws="none", timeout_graceful_shutdown=3
    ))
    loop = asyncio.get_running_loop()

    def watch_parent():
        if not os.read(0, 1):
            loop.remove_reader(0)
            server.should_exit = True

    loop.add_reader(0, watch_parent)
    task = asyncio.create_task(server.serve())
    while not server.started and not task.done():
        await asyncio.sleep(0.025)
    if server.started:
        print("VSK_READY", flush=True)
    await task


if __name__ == "__main__":
    asyncio.run(serve())
