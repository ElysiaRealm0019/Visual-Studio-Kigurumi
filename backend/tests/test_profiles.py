from app.agent.llm import agent_endpoint
from app.core.config import get_settings
from app.generation.backends.openai_compatible import resolve_analysis_endpoint


async def test_named_connections_survive_switching_and_keep_defaults(async_client):
    first = dict(id='a', name='A', kind='llm', provider='openai_compatible',
                 base_url='https://a.test/v1', model='model-a', api_key='test-only-key-a')
    second = dict(first, id='b', name='B', base_url='https://b.test/v1', model='model-b', api_key='test-only-key-b')
    image = dict(second, id='c', name='Image', kind='image', api_key='test-only-image-key')
    library = dict(profiles=[first, second, image], selected={'agent': 'a', 'analysis': 'b', 'image': 'c'})
    response = await async_client.put('/api/settings', json={'values': {'agent_llm_model': 'original'}, 'library': library})
    assert response.status_code == 200 and 'test-only' not in response.text
    assert response.json()['values']['agent_llm_model'] == 'original'
    get_settings.cache_clear()
    assert agent_endpoint(get_settings()) == ('https://a.test/v1', 'test-only-key-a', 'model-a')
    assert resolve_analysis_endpoint(get_settings()) == ('https://b.test/v1', 'test-only-key-b', 'model-b')
    assert get_settings().openai_image_api_key == 'test-only-image-key'
    for p in library['profiles']:
        p.pop('api_key')
    library['selected']['analysis'] = 'a'
    first['name'] = 'renamed'
    assert (await async_client.put('/api/settings', json={'library': library})).status_code == 200
    assert agent_endpoint(get_settings()) == resolve_analysis_endpoint(get_settings())
    assert agent_endpoint(get_settings())[1] == 'test-only-key-a'
    first['base_url'] = 'https://changed.test'
    assert (await async_client.put('/api/settings', json={'library': library})).status_code == 400
    first['api_key'] = ''
    assert (await async_client.put('/api/settings', json={'library': library})).status_code == 200
    assert not agent_endpoint(get_settings())[1]
    assert not resolve_analysis_endpoint(get_settings())[1]
    library.update(profiles=[second], selected={})
    assert (await async_client.put('/api/settings', json={'library': library})).status_code == 200
    assert get_settings().agent_llm_model == 'original'
    reset = (await async_client.delete('/api/settings')).json()
    assert [p['id'] for p in reset['library']['profiles']] == ['b']


async def test_invalid_assignment_or_duplicate_name_rejected(async_client):
    profile = dict(id='a', name='Test', kind='image', provider='ark', base_url='https://example.test', model='m')
    for library in [dict(profiles=[profile], selected={'analysis': 'a'}),
                    dict(profiles=[profile, dict(profile, id='b', name='test')]),
                    dict(profiles=[profile], selected={'image': 'unknown'})]:
        assert (await async_client.put('/api/settings', json={'library': library})).status_code == 400
