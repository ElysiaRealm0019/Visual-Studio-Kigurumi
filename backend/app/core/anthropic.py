"""Translate VSK's internal conversation format to Anthropic Messages and back."""
import json
from typing import Any

import httpx

from app.core.chat_api import ChatAPIError, ChatResult


def endpoint(settings: Any, *, analysis: bool = False) -> tuple[str, str, str]:
    base = settings.agent_anthropic_base_url.strip().rstrip('/')
    model = settings.agent_anthropic_model.strip()
    key = settings.agent_anthropic_api_key.strip()
    if analysis:
        url = settings.analysis_anthropic_base_url.strip().rstrip('/') or base
        key = settings.analysis_anthropic_api_key.strip() or (key if url == base else '')
        return url, key, settings.analysis_anthropic_model.strip() or model
    return base, key, model


def _block(part: dict) -> dict:
    if part['type'] != 'image_url':
        return part
    url = part['image_url']['url']
    if url.startswith('data:'):
        mime, _, data = url[5:].partition(';base64,')
        return {'type': 'image', 'source': {'type': 'base64', 'media_type': mime, 'data': data}}
    return {'type': 'image', 'source': {'type': 'url', 'url': url}}


def messages_body(payload: dict) -> dict:
    messages: list[dict] = []
    body = {'model': payload['model'], 'max_tokens': 8192, 'messages': messages}
    if effort := payload.get('reasoning_effort'):
        model = payload['model'].lower().replace('.', '-')
        if any(f'claude-{family}-4-{minor}' in model for family in ('opus', 'sonnet') for minor in range(6, 10)):
            body['thinking'] = {'type': 'adaptive'}
            if effort == 'xhigh':
                # Sonnet 4.6 supports high but not the Opus-only max setting.
                effort = 'max' if 'claude-opus-' in model else 'high'
                body['max_tokens'] = 24576
            body['output_config'] = {'effort': effort}
        else:
            budget = {'low': 1024, 'medium': 4096, 'high': 8192, 'xhigh': 16384}[effort]
            body['thinking'] = {'type': 'enabled', 'budget_tokens': budget}
            body['max_tokens'] += budget
    for item in payload['messages']:
        role, content = item['role'], item.get('content') or ''
        if role == 'system':
            body['system'] = content
            continue
        if role == 'tool':
            role = 'user'
            blocks = [{'type': 'tool_result', 'tool_use_id': item['tool_call_id'], 'content': content}]
        else:
            blocks = [_block(part) for part in content] if isinstance(content, list) else []
            if isinstance(content, str) and content.strip():
                blocks.append({'type': 'text', 'text': content})
            for call in item.get('tool_calls', []):
                fn = call['function']
                # Replay the exact signed response for tool results within this turn only.
                previous = payload.get('_tool_responses', {}).get(call['id'])
                if previous:
                    blocks = previous.copy()
                    break
                blocks.append({'type': 'tool_use', 'id': call['id'], 'name': fn['name'],
                               'input': json.loads(fn['arguments'])})
        if not blocks:
            continue
        if messages and messages[-1]['role'] == role:
            messages[-1]['content'].extend(blocks)
        else:
            messages.append({'role': role, 'content': blocks})
    if payload.get('tools'):
        body['tools'] = [{'name': fn['name'], 'description': fn['description'], 'input_schema': fn['parameters']}
                         for fn in (tool['function'] for tool in payload['tools'])]
    return body


async def post_messages(base_url: str, api_key: str, payload: dict, *, timeout: float) -> ChatResult:
    headers = {'x-api-key': api_key, 'anthropic-version': '2023-06-01'}
    url = base_url.rstrip('/')
    if not url.endswith('/messages'):
        url += '/messages' if url.endswith('/v1') else '/v1/messages'
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(url, headers=headers, json=messages_body(payload))
    except httpx.HTTPError as exc:
        raise ChatAPIError(f'Request failed: {exc}') from exc
    if response.status_code >= 400:
        raise ChatAPIError(f'HTTP {response.status_code}: {response.text[:500]}', response.status_code)
    try:
        blocks = response.json()['content']
        text = '\n'.join(b['text'] for b in blocks if b['type'] == 'text')
        calls = [{'id': b['id'], 'type': 'function',
                  'function': {'name': b['name'], 'arguments': json.dumps(b['input'])}}
                 for b in blocks if b['type'] == 'tool_use']
        if calls and '_tool_responses' in payload:
            payload['_tool_responses'][calls[0]['id']] = blocks
        if not text and not calls:
            raise ValueError('empty message')
    except (TypeError, ValueError, KeyError) as exc:
        raise ChatAPIError('Invalid Anthropic Messages response', response.status_code) from exc
    return ChatResult(message={'role': 'assistant', 'content': text, 'tool_calls': calls}, extra_body_dropped=False)
