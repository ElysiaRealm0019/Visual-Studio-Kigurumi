from io import BytesIO
from typing import Any

from PIL import Image

from app.generation.backends.image_api import ApiRequest, HttpImageBackend, downscale
from app.generation.modes import is_turnaround_mode


class OpenAIImageBackend(HttpImageBackend):
    name = "openai_compatible"
    display_name = "OpenAI Images"

    def api_key(self, settings):
        return settings.openai_image_api_key

    def api_key_env_name(self):
        return "OPENAI_IMAGE_API_KEY"

    def workspace_dir(self, settings):
        return "runtime/openai-images"

    def timeout_seconds(self, settings):
        return 300.0

    def max_retries(self, settings):
        return 1

    def model_name(self, settings):
        return settings.openai_image_model

    def reference_limit(self, settings):
        return 16

    def build_request(self, settings: Any, prompt: str, images: list[Image.Image],
                      trace_id: str, generation_mode: str) -> ApiRequest:
        base = settings.openai_image_base_url.strip().rstrip('/')
        size = '1536x1024' if is_turnaround_mode(generation_mode) else '1024x1536'
        if generation_mode == 'front_local_revision':
            size = '1024x1024'
        payload = {"model": self.model_name(settings), "prompt": prompt, "size": size}
        files = []
        for index, image in enumerate(images):
            output = BytesIO()
            downscale(image, 2048).save(output, format="PNG")
            files.append(("image[]" if len(images) > 1 else "image",
                          (f"ref-{index}.png", output.getvalue(), "image/png")))
        return ApiRequest(
            url=base + ("/images/edits" if files else "/images/generations"),
            headers={"Authorization": f"Bearer {self.api_key(settings).strip()}"},
            payload=payload, files=files or None,
        )

    def extract_image(self, body):
        item = body["data"][0]
        return ("url", item["url"]) if item.get("url") else ("b64", item["b64_json"])
