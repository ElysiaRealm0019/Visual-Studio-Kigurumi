import json

import httpx
from PIL import Image

from app.core.anthropic import messages_body
from app.core.config import Settings
from app.agent.runner import agent_runner
from app.core import chat_api
from app.generation.backends.openai_image import OpenAIImageBackend


async def test_chat_selection_scoped_to_turn_and_regeneration(async_client, monkeypatch):
    calls = []

    async def complete(url, key, payload, **kwargs):
        calls.append((url, payload['model'], payload.get('reasoning_effort')))
        return chat_api.ChatResult(message={'content': 'ok'}, extra_body_dropped=False)

    monkeypatch.setattr(chat_api, 'stream_chat_completion', complete)
    profile = dict(id='profile', kind='llm', name='test', provider='openai_compatible',
                   base_url='https://example.test/v1', model='first', models=['second'])
    response = await async_client.put('/api/settings', json={'library': {'profiles': [profile]}})
    assert response.status_code == 200
    uid = (await async_client.post('/api/agent/conversations', json={'locale': 'en'})).json()['id']
    base = f'/api/agent/conversations/{uid}'
    choice = {'profile_id': 'profile', 'model': 'second', 'effort': 'overdrive'}
    assert (await async_client.post(base + '/messages', data={**choice, 'text': 'hi'})).status_code == 200
    await agent_runner.wait(uid)
    assert (await async_client.post(base + '/regenerate', data={**choice, 'model': 'invalid'})).status_code == 400
    assert (await async_client.post(base + '/regenerate', data={**choice, 'model': 'first', 'effort': 'auto'})).status_code == 200
    await agent_runner.wait(uid)
    assert calls == [('https://example.test/v1', 'second', 'xhigh'), ('https://example.test/v1', 'first', None)]


def test_messages_effort():
    payload = {'model': 'claude-sonnet-4-6', 'messages': [], 'reasoning_effort': 'medium'}
    assert messages_body(payload)['output_config'] == {'effort': 'medium'}
    assert messages_body({**payload, 'model': 'claude-sonnet-4-5'})['thinking']['budget_tokens'] == 4096
    boosted = {**payload, 'reasoning_effort': 'xhigh'}
    assert messages_body(boosted)['output_config']['effort'] == 'high'
    assert messages_body({**boosted, 'model': 'claude-opus-4-6'})['output_config']['effort'] == 'max'
    assert messages_body({**boosted, 'model': 'claude-sonnet-4-5'})['thinking']['budget_tokens'] == 16384


async def test_anthropic_connection_checks_and_key_isolation(async_client, monkeypatch):
    saved = await async_client.put('/api/settings', json={'values': {
        'agent_llm_provider': 'anthropic', 'llm_provider': 'anthropic',
        'agent_anthropic_api_key': 'test-only-anthropic-key',
        'agent_llm_api_key': 'separate-test-key',
    }})
    assert saved.status_code == 200
    assert 'test-only-anthropic-key' not in saved.text

    def handle(request):
        assert request.url.path == '/v1/messages'
        assert request.headers['x-api-key'] == 'test-only-anthropic-key'
        assert 'authorization' not in request.headers
        body = json.loads(request.content)
        assert 'thinking' not in body
        if 'tools' in body:
            assert body['tools'][0]['input_schema']['required'] == ['ok']
            block = {'type': 'tool_use', 'id': 't1', 'name': 'ping', 'input': {'ok': True}}
        else:
            image = body['messages'][0]['content'][1]
            assert image['source']['media_type'] == 'image/png'
            block = {'type': 'text', 'text': 'red'}
        return httpx.Response(200, json={'content': [block]})

    client = httpx.AsyncClient
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: client(transport=httpx.MockTransport(handle), **kw))
    for role in ('agent', 'analysis'):
        result = await async_client.post('/api/settings/probe/' + role)
        assert result.json()['ok']


def test_anthropic_transcript_groups_tool_results():
    calls = [{'id': key, 'function': {'name': 'ping', 'arguments': '{}'}} for key in ('a', 'b')]
    body = messages_body({'model': 'test', 'messages': [
        {'role': 'system', 'content': 'instructions'}, {'role': 'user', 'content': 'go'},
        {'role': 'assistant', 'tool_calls': calls},
        {'role': 'tool', 'tool_call_id': 'a', 'content': 'ok'},
        {'role': 'tool', 'tool_call_id': 'b', 'content': 'ok'},
    ]})
    assert body['system'] == 'instructions'
    assert [part['tool_use_id'] for part in body['messages'][-1]['content']] == ['a', 'b']


async def test_image_api_uses_multipart_for_references_and_json_without():
    def handle(request):
        if request.url.path.endswith('/edits'):
            assert request.headers['content-type'].startswith('multipart/form-data')
            assert request.content.count(b'name="image[]"') == 2
        else:
            assert request.url.path.endswith('/generations')
            assert json.loads(request.content)['prompt'] == 'test'
        return httpx.Response(200, json={'data': [{'b64_json': 'b2s='}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        for images in ([], [Image.new('RGB', (8, 8))] * 2):
            output = await OpenAIImageBackend().request_image(
                client, Settings(openai_image_api_key='test'), 'test', images, 'trace', 'front_design')
            assert output == b'ok'
