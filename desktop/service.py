"""Desktop transport: private Unix socket on macOS, authenticated loopback on Windows."""
import asyncio
import os
import secrets
import sys
import threading
from pathlib import Path

import uvicorn


def desktop_only(app, token: bytes):
    async def dispatch(scope, receive, send):
        if scope['type'] == 'http':
            headers = dict(scope['headers'])
            if not secrets.compare_digest(headers.pop(b'x-vsk-desktop', b''), token):
                await send({'type': 'http.response.start', 'status': 403, 'headers': []})
                await send({'type': 'http.response.body', 'body': b''})
                return
            scope = {**scope, 'headers': [(k, v) for k, v in scope['headers'] if k != b'x-vsk-desktop']}
        await app(scope, receive, send)
    return dispatch


async def serve():
    os.umask(0o077)
    resources = Path(sys.executable).resolve().parents[1]
    os.environ.update(APP_ENV="desktop", BLENDER_SCRIPTS_DIR=str(resources / "blender"))
    # Electron starts us in its per-user Studio folder. Preserve existing installations
    # and isolate desktop profiles from a development checkout or inherited .env.
    os.environ['RUNTIME_SETTINGS_PATH'] = str(Path.cwd() / 'runtime' / 'settings-overrides.json')
    os.environ.update(AGENT_LLM_PROVIDER="openai_compatible",
                      LLM_PROVIDER="openai_compatible", IMAGE_PROVIDER="ark")
    from app.main import app

    windows = sys.platform == 'win32'
    if windows:
        token = secrets.token_hex(32)
        app = desktop_only(app, token.encode('ascii'))
    server = uvicorn.Server(uvicorn.Config(
        app, host='127.0.0.1', port=0, uds=None if windows else sys.argv[1],
        access_log=False, ws='none', timeout_graceful_shutdown=3
    ))

    def watch_parent():
        try:
            os.read(0, 1)  # Electron keeps this pipe open until quit or parent exit.
        finally:
            server.should_exit = True

    # Windows' ProactorEventLoop does not implement add_reader for stdin.
    threading.Thread(target=watch_parent, daemon=True).start()
    task = asyncio.create_task(server.serve())
    while not server.started and not task.done():
        await asyncio.sleep(0.025)
    if server.started:
        if windows:
            port = server.servers[0].sockets[0].getsockname()[1]
            print(f'VSK_READY {port} {token}', flush=True)
        else:
            print('VSK_READY', flush=True)
    await task


if __name__ == "__main__":
    asyncio.run(serve())
