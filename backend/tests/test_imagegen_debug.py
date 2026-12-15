import base64
import importlib.util
import json
from pathlib import Path

import httpx

SCRIPT_PATH = Path(__file__).parents[1] / "scripts" / "imagegen_debug.py"
SCRIPT_SPEC = importlib.util.spec_from_file_location("imagegen_debug", SCRIPT_PATH)
assert SCRIPT_SPEC and SCRIPT_SPEC.loader
imagegen_debug = importlib.util.module_from_spec(SCRIPT_SPEC)
SCRIPT_SPEC.loader.exec_module(imagegen_debug)


def run_immediately(coroutine):
    """Drive a coroutine whose mocked awaits all complete synchronously."""
    try:
        coroutine.send(None)
    except StopIteration as done:
        return done.value
    raise AssertionError("mocked coroutine unexpectedly suspended")


class FakeClient:
    def __init__(self, response: httpx.Response):
        self.response = response
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response


def install_client(monkeypatch, response: httpx.Response):
    client = FakeClient(response)
    timeouts = []

    def factory(*, timeout):
        timeouts.append(timeout)
        return client

    monkeypatch.setattr(imagegen_debug.httpx, "AsyncClient", factory)
    return client, timeouts


def test_openai_generation_uses_json_and_saves_base64_image(tmp_path: Path, monkeypatch):
    encoded = base64.b64encode(b"fake-png").decode()
    response = httpx.Response(
        200,
        headers={"x-request-id": "req-generation"},
        json={
            "data": [{"b64_json": encoded}],
            "output_format": "png",
            "usage": {"total_tokens": 42},
        },
    )
    client, timeouts = install_client(monkeypatch, response)
    config = tmp_path / "openai.json"
    config.write_text(
        json.dumps({"base_url": "https://api.openai.test/v1/", "api_key": "openai-test-key"}),
        encoding="utf-8",
    )
    out = tmp_path / "out"
    out.mkdir()
    job = {
        "prompt": "Draw a plush fox",
        "images": [],
        "openai": {
            "config_file": str(config),
            "quality": "high",
            "size": "1024x1536",
        },
    }

    result = run_immediately(imagegen_debug.run_openai(job, out, dry_run=False))

    assert result == {
        "status": "ok",
        "files": ["output-0.png"],
        "request_id": "req-generation",
        "usage": {"total_tokens": 42},
    }
    assert (out / "output-0.png").read_bytes() == b"fake-png"
    assert client.calls[0][0] == "https://api.openai.test/v1/images/generations"
    request = client.calls[0][1]
    assert request["headers"] == {"Authorization": "Bearer openai-test-key"}
    assert request["json"] == {
        "model": "gpt-image-2",
        "prompt": "Draw a plush fox",
        "size": "1024x1536",
        "quality": "high",
        "output_format": "png",
    }
    assert "data" not in json.loads((out / "response.json").read_text(encoding="utf-8"))
    assert "openai-test-key" not in (out / "request.json").read_text(encoding="utf-8")
    assert timeouts == [300.0]


def test_openai_references_use_multipart_edits_endpoint(tmp_path: Path, monkeypatch):
    encoded = base64.b64encode(b"fake-webp").decode()
    response = httpx.Response(200, json={"data": [{"b64_json": encoded}], "output_format": "webp"})
    client, _timeouts = install_client(monkeypatch, response)
    monkeypatch.setenv("CUSTOM_OPENAI_KEY", "openai-test-key")
    reference = tmp_path / "reference.webp"
    reference.write_bytes(b"reference-bytes")
    out = tmp_path / "out"
    out.mkdir()
    job = {
        "prompt": "Keep the character and change the pose",
        "images": [str(reference)],
        "openai": {
            "base_url": "https://api.openai.test/v1",
            "api_key_env": "CUSTOM_OPENAI_KEY",
            "model": "gpt-image-2.5-sunburst",
            "output_format": "webp",
            "extra": {"n": 1},
        },
    }

    result = run_immediately(imagegen_debug.run_openai(job, out, dry_run=False))

    assert result["status"] == "ok"
    assert result["files"] == ["output-0.webp"]
    assert (out / "output-0.webp").read_bytes() == b"fake-webp"
    assert client.calls[0][0] == "https://api.openai.test/v1/images/edits"
    request = client.calls[0][1]
    assert request["data"]["model"] == "gpt-image-2.5-sunburst"
    assert request["data"]["n"] == "1"
    assert request["files"] == [
        ("image[]", ("reference.webp", b"reference-bytes", "image/webp"))
    ]


def test_openai_dry_run_does_not_require_api_key(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("IMAGEGEN_OPENAI_API_KEY", raising=False)
    out = tmp_path / "out"
    out.mkdir()
    config = tmp_path / "openai.json"
    config.write_text(json.dumps({"base_url": "https://api.openai.test/v1"}), encoding="utf-8")
    job = {"prompt": "Draw a plush fox", "images": [], "openai": {"config_file": str(config)}}

    result = run_immediately(imagegen_debug.run_openai(job, out, dry_run=True))

    assert result == {"status": "dry-run", "endpoint": "images/generations"}
    request = json.loads((out / "request.json").read_text(encoding="utf-8"))
    assert request["model"] == "gpt-image-2"
    assert request["image"] is None
