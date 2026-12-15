"""Provider model discovery. Only return model identifiers and display names."""
import asyncio
from typing import Literal
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, Field, SecretStr

from app.core.config import Settings


class ModelSource(BaseModel):
    provider: Literal['openai_compatible', 'anthropic', 'ark']
    base_url: str = Field(max_length=512)
    profile_id: str = ''
    prefix: str = ''
    api_key: SecretStr | None = None

    def connection(self, settings: Settings) -> tuple[str, str]:
        base = self.base_url.strip().rstrip('/')
        try:
            url = urlsplit(base)
            if url.scheme not in ('https', 'http') or not url.hostname or url.username or url.query or url.fragment:
                raise ValueError
            url.port
        except ValueError as exc:
            raise HTTPException(400, 'invalid_url') from exc
        if self.api_key is not None:
            return base, self.api_key.get_secret_value().strip()
        if self.profile_id:
            profile = next((p for p in settings._library.profiles if p.id == self.profile_id), None)
            if profile and (base, self.provider) == (profile.base_url, profile.provider):
                return base, profile.api_key or ''
        else:
            defaults = settings._defaults or settings
            prefixes = {
                'openai_compatible': ('agent_llm', 'analysis_llm', 'openai_image'),
                'anthropic': ('agent_anthropic', 'analysis_anthropic'), 'ark': ('ark',),
            }
            if self.prefix in prefixes[self.provider]:
                prefix = self.prefix
                saved = getattr(defaults, prefix + '_base_url').strip().rstrip('/')
                if prefix.startswith('analysis_'):
                    assistant = prefix.replace('analysis_', 'agent_')
                    saved = saved or getattr(defaults, assistant + '_base_url').strip().rstrip('/')
                if saved == base:
                    key = getattr(defaults, prefix + '_api_key')
                    if not key and prefix.startswith('analysis_') and base == getattr(defaults, assistant + '_base_url').strip().rstrip('/'):
                        key = getattr(defaults, assistant + '_api_key')
                    if not key and prefix in ('analysis_llm', 'agent_llm') and base == defaults.ark_base_url.strip().rstrip('/'):
                        key = defaults.ark_api_key
                    return base, key.strip()
        raise HTTPException(400, 'new_key')


async def discover_models(source: ModelSource, settings: Settings) -> list[dict[str, str]]:
    base, key = source.connection(settings)
    anthropic = source.provider == 'anthropic'
    if anthropic:
        base = base.removesuffix('/messages')
        if not base.endswith('/v1'):
            base += '/v1'
    headers = {'anthropic-version': '2023-06-01'} if anthropic else {}
    if key:
        headers['x-api-key' if anthropic else 'Authorization'] = key if anthropic else f'Bearer {key}'
    found: dict[str, str] = {}
    params = {'limit': '100'} if anthropic else {}
    try:
        async with asyncio.timeout(20), httpx.AsyncClient(timeout=10, follow_redirects=False) as client:
            for _ in range(20):
                response = await client.get(base + '/models', headers=headers, params=params)
                if response.status_code in (401, 403):
                    raise HTTPException(400, 'auth')
                if response.status_code in (404, 405):
                    raise HTTPException(400, 'unsupported')
                response.raise_for_status()
                body = response.json()
                rows = body.get('data', body.get('models')) if isinstance(body, dict) else body
                if not isinstance(rows, list):
                    raise HTTPException(400, 'unsupported')
                for row in rows:
                    if isinstance(row, str):
                        row = {'id': row}
                    if not isinstance(row, dict):
                        continue
                    uid = row.get('id') or row.get('name')
                    if not isinstance(uid, str) or not uid.strip() or len(uid) > 300 or '\n' in uid:
                        continue
                    name = row.get('display_name') or row.get('name') or uid
                    found[uid.strip()] = str(name)[:300]
                cursor = body.get('last_id') if isinstance(body, dict) else None
                if not anthropic or not cursor or not body.get('has_more') or cursor == params.get('after_id'):
                    break
                params['after_id'] = cursor
    except (httpx.HTTPError, ValueError, TimeoutError) as exc:
        raise HTTPException(502, 'unavailable') from exc
    return [{'id': uid, 'name': found[uid]} for uid in sorted(found, key=str.casefold)]
