import httpx


async def test_fetch_saved_models_and_paginate(async_client, monkeypatch):
    profile = dict(id='test', name='Test', kind='llm', provider='anthropic', model='existing',
                   base_url='https://example.test/v1', api_key='sample-key')
    await async_client.put('/api/settings', json={'library': {'profiles': [profile]}})
    requests = []

    def catalog(request):
        requests.append(request)
        assert request.url.path == '/v1/models'
        assert request.headers['x-api-key'] == 'sample-key'
        if request.url.params.get('after_id') == 'alpha':
            return httpx.Response(200, json={'data': [{'id': 'beta', 'display_name': 'Beta'}]})
        return httpx.Response(200, json={'data': [{'id': 'alpha'}], 'has_more': True, 'last_id': 'alpha'})

    client = httpx.AsyncClient
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: client(transport=httpx.MockTransport(catalog), **kw))
    source = dict(provider='anthropic', base_url=profile['base_url'], profile_id='test')
    response = await async_client.post('/api/settings/models', json=source)
    assert response.json() == [{'id': 'alpha', 'name': 'alpha'}, {'id': 'beta', 'name': 'Beta'}]
    source['base_url'] = 'https://different.test/v1'
    assert (await async_client.post('/api/settings/models', json=source)).status_code == 400
    assert len(requests) == 2


async def test_openai_draft_models_and_errors(async_client, monkeypatch):
    def catalog(request):
        assert request.url.path == '/custom/models'
        if request.headers.get('authorization') != 'Bearer sample':
            return httpx.Response(401, text='private error')
        return httpx.Response(200, json={'data': [{'id': 'b'}, {'id': 'a'}, {'id': 'b'}, None]})

    client = httpx.AsyncClient
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: client(transport=httpx.MockTransport(catalog), **kw))
    source = dict(provider='openai_compatible', base_url='https://example.test/custom/', api_key='sample')
    response = await async_client.post('/api/settings/models', json=source)
    assert [m['id'] for m in response.json()] == ['a', 'b']
    source['api_key'] = 'wrong'
    assert (await async_client.post('/api/settings/models', json=source)).json() == {'detail': 'auth'}
