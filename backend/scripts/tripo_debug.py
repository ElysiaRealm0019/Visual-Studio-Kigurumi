# SPDX-FileCopyrightText: 2026 Elysia (ElysiaRealm0019)
# SPDX-License-Identifier: LicenseRef-VSK-MIT-NC
"""Tripo v3 single-image and multi-view 3D test. Use --submit to generate."""
import argparse
import json
import os
from pathlib import Path
import time
from urllib.parse import quote, urlsplit
import uuid

import httpx
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
ENDPOINT = "/generation/multiview-to-model"
IMAGE_ENDPOINT = "/generation/image-to-model"
SEGMENT_ENDPOINT = "/mesh/segment"
DEFAULT_SPEC = ROOT / "runtime/tripo-nyx-shell.json"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def api(response):
    response.raise_for_status()
    result = response.json()
    if result.get("code") != 0:
        raise RuntimeError(f"Tripo {result.get('code')}: {result.get('message')}")
    return result["data"]


def generation_body(parameters, images, single):
    if single:
        return {**parameters, "input": images["front"]}
    return {**parameters, "inputs": [{view: value} for view, value in images.items()]}


def run(args, client):
    spec = read(args.spec)
    cfg = read(ROOT / spec["config_file"])
    base = cfg["base_url"].rstrip("/")
    paths = {}
    if not (args.resume or args.balance):
        single = "image" in spec
        if single == ("views" in spec):
            raise ValueError("Specify either image or views in the test configuration")
        endpoint = IMAGE_ENDPOINT if single else ENDPOINT
        sources = {"front": spec["image"]} if single else spec["views"]
        for view, filename in sources.items():
            path = (args.spec.parent / filename).resolve()
            if single and path.stat().st_size > 20 * 1024 * 1024:
                raise ValueError(f"Image exceeds 20 MB: {path}")
            with Image.open(path) as im:
                if im.format not in {"PNG", "JPEG"}:
                    raise ValueError(f"Expected PNG/JPEG: {path}")
                im.verify()
            paths[view] = path
        if not single and ("front" not in paths or len(paths) < 2 or paths.keys() - {"front", "left", "back", "right"}):
            raise ValueError("Specify front and at least one other named view")
        preview = generation_body(spec["parameters"], {view: str(p) for view, p in paths.items()}, single)
        segment = spec.get("segmentation")
        if segment is not None and (not isinstance(segment, dict) or "input" in segment):
            raise ValueError("segmentation must be an options object. Its input is the generated model.")
        if not args.submit:
            plan = {"url": base + endpoint, "body_before_upload": preview}
            if segment is not None:
                plan["after_success"] = {"url": base + SEGMENT_ENDPOINT, "body": {**segment, "input": "<generation task_id>"}}
            print(json.dumps(plan, ensure_ascii=False, indent=2))
            return 0

    key = os.getenv("TRIPO_API_KEY") or cfg.get("api_key")
    if not key:
        raise ValueError("Set TRIPO_API_KEY or api_key in runtime/tripo-config.json")
    headers = {"Authorization": f"Bearer {key}"}
    if args.balance:
        print(json.dumps(api(client.get(base + "/account/balance", headers=headers)), indent=2))
        return 0
    if args.resume:
        out = args.resume.resolve()
        state = read(out / "task.json")
        if state["base_url"] != base:
            raise ValueError("Resume using the original Tripo base URL")
    else:
        out = ROOT / "runtime/tripo-debug" / uuid.uuid4().hex
        out.mkdir(parents=True)
        save(out / "request.json", preview)
        tokens = {}
        for view, path in paths.items():
            with path.open("rb") as f:
                data = api(client.post(base + "/files", headers=headers, files={"file": (path.name, f)}))
            tokens[view] = data["file_token"]
        body = generation_body(spec["parameters"], tokens, single)
        data = api(client.post(base + endpoint, headers=headers, json=body))
        task_id = data["task_id"]
        state = {"base_url": base, "task_id": task_id, "segmentation": segment}
        save(out / "task.json", state)
    print(f"Task {state['task_id']}. Resume with --resume {out}", flush=True)
    deadline = time.monotonic() + args.wait_seconds
    segment_dir = out / "segmented"
    if not (segment_dir / "task.json").exists():
        code = wait_and_download(client, headers, base, state["task_id"], out, deadline)
        if code or state.get("segmentation") is None:
            return code
        # Exclusive creation prevents a second paid POST after an ambiguous response.
        if segment_dir.exists():
            raise RuntimeError(f"Check Tripo task history before retrying segmentation for {out}")
        segment_dir.mkdir()
        body = {**state["segmentation"], "input": state["task_id"]}
        save(segment_dir / "request.json", body)
        child = api(client.post(base + SEGMENT_ENDPOINT, headers=headers, json=body))
        save(segment_dir / "task.json", {"task_id": child["task_id"]})
    child_id = read(segment_dir / "task.json")["task_id"]
    print(f"Segmentation task {child_id}", flush=True)
    return wait_and_download(client, headers, base, child_id, segment_dir, deadline)


def wait_and_download(client, headers, base, task_id, out, deadline):
    while True:
        task = api(client.get(base + "/tasks/" + quote(task_id, safe=""), headers=headers))
        save(out / "response.json", task)
        status = task["status"]
        print(status, task.get("progress"), flush=True)
        if status == "success":
            url = task["output"]["model_url"]
            suffix = Path(urlsplit(url).path).suffix.lower()
            if urlsplit(url).scheme != "https":
                raise ValueError("Expected HTTPS model download")
            name = out / ("model" + (suffix if suffix in {".fbx", ".zip", ".glb", ".obj"} else ".bin"))
            partial = out / "model.part"
            with client.stream("GET", url, follow_redirects=True) as response:
                response.raise_for_status()
                with partial.open("wb") as f:
                    for block in response.iter_bytes():
                        f.write(block)
            partial.replace(name)
            print(name)
            return 0
        if status not in {"queued", "pending", "running", "processing"}:
            print(task.get("error") or status)
            return 1
        if time.monotonic() >= deadline:
            return 2
        time.sleep(min(5, max(0, deadline - time.monotonic())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", nargs="?", type=Path, default=DEFAULT_SPEC)
    modes = parser.add_mutually_exclusive_group()
    for flag in ("dry-run", "submit", "balance"):
        modes.add_argument("--" + flag, action="store_true")
    modes.add_argument("--resume", type=Path, metavar="RUN_DIR")
    parser.add_argument("--wait-seconds", type=float, default=1800)
    with httpx.Client(timeout=120) as client:
        return run(parser.parse_args(), client)


if __name__ == "__main__":
    raise SystemExit(main())
