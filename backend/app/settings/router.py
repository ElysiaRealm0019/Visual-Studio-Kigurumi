"""Settings page: switch the agent LLM, the analysis LLM and the image backend, and fill in their API keys.

Changes are stored in RUNTIME_SETTINGS_PATH and layered over .env by get_settings(). API keys are write-only:
responses only say whether a key is set, where it comes from and its last four characters.
"""

import asyncio
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.agent.llm import resolve_agent_api_key
from app.core.config import (
    EDITABLE_SETTINGS,
    LLM_PROTOCOLS,
    SECRET_SETTINGS,
    Settings,
    get_settings,
    load_runtime_overrides,
    runtime_settings_file,
    valid_setting,
)
from app.generation.backends.openai_compatible import resolve_analysis_endpoint
from app.generation.backends.common import product_guides
from app.generation.backends.guide_features import collection, guide_status, summarize
from app.core.profiles import ProfileLibrary
from app.generation.provider import resolve_backend_names
from app.prompts.registry import prompt_inventory
from app.settings.probe import ProbeOut, probe_agent, probe_analysis
from app.settings.models import ModelSource, discover_models

router = APIRouter(prefix="/settings", tags=["settings"])


class SecretOut(BaseModel):
    set: bool
    source: str  # "override" (saved on the settings page), "env" or ""
    hint: str


class SettingsOut(BaseModel):
    writable: bool
    values: dict[str, str]
    secrets: dict[str, SecretOut]
    overridden: list[str]
    options: dict[str, list[str]]
    status: dict[str, bool]
    library: dict[str, Any]


class SettingsUpdate(BaseModel):
    # A null value drops the override, so the .env value applies again.
    values: dict[str, str | None] = Field(default_factory=dict)
    library: dict[str, Any] | None = None


def _writable(settings: Settings) -> bool:
    return settings.app_env.strip().lower() != "production"


def _persist(settings: Settings, overrides: dict[str, Any], library: ProfileLibrary) -> SettingsOut:
    if library.profiles:
        overrides['library'] = library.model_dump(exclude_none=True)
    path = runtime_settings_file(settings)
    if not overrides:
        path.unlink(missing_ok=True)
    else:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        stream = tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False)
        temporary = Path(stream.name)
        try:
            with stream:
                json.dump(overrides, stream, ensure_ascii=False, indent=2)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
    get_settings.cache_clear()
    return _describe(get_settings())


def _secret(settings: Settings, overrides: dict[str, str], key: str) -> SecretOut:
    value = str(getattr(settings, key)).strip()
    if not value:
        return SecretOut(set=False, source="", hint="")
    return SecretOut(
        set=True,
        source="override" if key in overrides else "env",
        hint=f"…{value[-4:]}" if len(value) >= 12 else "",
    )


def _describe(settings: Settings) -> SettingsOut:
    library = settings._library
    settings = settings._defaults or settings
    overrides = load_runtime_overrides(settings)
    values = {key: str(getattr(settings, key)) for key in EDITABLE_SETTINGS if key not in SECRET_SETTINGS}
    try:
        values["llm_provider"], values["image_provider"] = resolve_backend_names(settings)
    except ValueError:
        pass
    options = {
        key: list(allowed)
        for key, allowed in EDITABLE_SETTINGS.items()
        if allowed is not None
    }
    status = {
        "codex_cli": shutil.which(settings.codex_path) is not None,
        "openai_image_key": bool(settings.openai_image_api_key.strip()),
        "ark_key": bool(settings.ark_api_key.strip()),
        "agent_llm_key": bool(resolve_agent_api_key(settings)),
        "analysis_llm_key": bool(resolve_analysis_endpoint(settings)[1]),
    }
    return SettingsOut(
        writable=_writable(settings),
        values=values,
        secrets={key: _secret(settings, overrides, key) for key in sorted(SECRET_SETTINGS)},
        overridden=sorted(overrides),
        options=options,
        status=status,
        library={'profiles': [p.public() for p in library.profiles], 'selected': library.selected},
    )


@router.get("", response_model=SettingsOut)
async def read_settings() -> SettingsOut:
    return _describe(get_settings())


@router.get('/product-guides')
def list_product_guides() -> dict:
    settings = get_settings()
    if settings.app_env != 'desktop':
        raise HTTPException(status_code=404)
    return guide_status(collection(product_guides(), settings))


@router.post('/product-guides/analyze')
async def analyze_product_guides() -> dict:
    settings = get_settings()
    if settings.app_env != 'desktop':
        raise HTTPException(status_code=404)
    try:
        group = await asyncio.to_thread(lambda: collection(product_guides(), settings))
        await summarize(group, settings)
        return guide_status(group)
    except (OSError, RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail='guide_analysis_failed') from exc


@router.get("/prompts")
async def list_prompts() -> dict[str, Any]:
    """Read-only inventory of the hot-reloadable prompt keys (built-in defaults vs. PROMPTS_FILE overrides)."""
    return prompt_inventory()


@router.put("", response_model=SettingsOut)
async def update_settings(request: SettingsUpdate) -> SettingsOut:
    settings = get_settings()
    if not _writable(settings):
        raise HTTPException(status_code=403, detail="settings_read_only_in_production")
    overrides: dict[str, Any] = load_runtime_overrides(settings)
    for key, value in request.values.items():
        if value is None:
            overrides.pop(key, None)
            continue
        value = value.strip()
        if not valid_setting(key, value):
            raise HTTPException(status_code=400, detail=f"invalid_setting:{key}")
        overrides[key] = value
    library = settings._library
    if request.library is not None:
        try:
            library = ProfileLibrary.model_validate(request.library)
            library.retain_keys(settings._library)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail='invalid_provider_profile') from exc
    return _persist(settings, overrides, library)


@router.post('/models')
async def model_list(source: ModelSource) -> list[dict[str, str]]:
    settings = get_settings()
    if not _writable(settings):
        raise HTTPException(403, 'settings_read_only_in_production')
    return await discover_models(source, settings)


@router.post("/probe/{role}", response_model=ProbeOut)
async def probe_backend(role: str) -> ProbeOut:
    """Send one small test request with the saved settings (costs a few tokens)."""
    settings = get_settings()
    if not _writable(settings):
        raise HTTPException(status_code=403, detail="settings_read_only_in_production")
    if role == "agent" and settings.agent_llm_provider in LLM_PROTOCOLS:
        return await probe_agent(settings)
    if role == "analysis" and _analysis_provider(settings) in LLM_PROTOCOLS:
        return await probe_analysis(settings)
    raise HTTPException(status_code=400, detail="probe_unsupported")


def _analysis_provider(settings: Settings) -> str:
    try:
        return resolve_backend_names(settings)[0]
    except ValueError:
        return ""


@router.delete("", response_model=SettingsOut)
async def reset_settings() -> SettingsOut:
    settings = get_settings()
    if not _writable(settings):
        raise HTTPException(status_code=403, detail="settings_read_only_in_production")
    # Restore defaults without deleting saved providers.
    return _persist(settings, {}, settings._library.model_copy(update={'selected': {}}))
