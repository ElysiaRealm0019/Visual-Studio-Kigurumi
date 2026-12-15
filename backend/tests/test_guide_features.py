import json
from io import BytesIO

from PIL import Image

from app.core.config import Settings
from app.generation.backends import common, guide_features, image_api
from app.generation.backends.openai_image import OpenAIImageBackend


async def test_all_guides_inform_prompt_only_three_are_visual_and_changes_reuse_cache(tmp_path, monkeypatch):
    for module in (common, guide_features):
        monkeypatch.setattr(module, 'resolve_repo_path', lambda name: tmp_path / name)
    folder = tmp_path / 'ref/guides'
    folder.mkdir(parents=True)
    for i in range(1, 6):
        Image.new('RGB', (16, 16), (i * 30, 0, 0)).save(folder / f'{i}.png')
    (folder / 'broken.png').write_bytes(b'bad image')
    refs = tmp_path / 'references/u'
    refs.mkdir(parents=True)
    Image.new('RGB', (40, 55), 'white').save(refs / 'front.png')
    settings = Settings(app_env='desktop', reference_upload_dir=str(refs.parent))
    payload = {'reference_keys': ['front:references/u/front.png']}
    calls = []

    async def analyze(prompt, images, **kwargs):
        if images:
            calls.extend(images)
            value = str(len(calls))
        else:
            rows = json.loads(prompt.splitlines()[-1])
            value = ','.join(row['features']['eyes'] for row in rows)
        return json.dumps({key: value for key in guide_features.FIELDS})

    monkeypatch.setattr(guide_features, 'complete_with_images', analyze)
    design = image_api.prepare_generation(payload, settings, 'character_front', 4)
    assert not design.guide_paths and len(design.images) == 1
    render = image_api.prepare_generation(payload, settings, 'front_design', 4)
    assert len(render.images) == 2
    samples = render.images[1]
    assert [samples.getpixel((i * samples.width // 6, 10))[0] for i in (1, 3, 5)] == [9, 18, 27]
    paths = list(render.guide_paths)
    summary = await guide_features.guide_prompt(paths, settings)
    assert '1,2,3,4,5' in summary and len(calls) == 5
    assert await guide_features.guide_prompt(paths, settings) == summary
    Image.new('RGB', (16, 16), 'blue').save(folder / '4.png')
    assert '1,2,3,6,5' in await guide_features.guide_prompt(paths, settings)
    assert len(calls) == 6
    paths.pop()
    assert '1,2,3,6"' in await guide_features.guide_prompt(paths, settings)
    assert len(calls) == 6


async def test_desktop_guides_reach_image_edit_even_when_analysis_fails(tmp_path, monkeypatch):
    for module in (common, guide_features, image_api):
        monkeypatch.setattr(module, 'resolve_repo_path', lambda name: tmp_path / name)
    folder = tmp_path / 'ref/guides'
    folder.mkdir(parents=True)
    for i in range(1, 5):
        Image.new('RGB', (400, 600), (i * 40, 0, 0)).save(folder / f'{i}.png')
    refs = tmp_path / 'references/u'
    refs.mkdir(parents=True)
    Image.new('RGB', (800, 1100), 'blue').save(refs / 'design.png')
    settings = Settings(app_env='desktop', image_provider='openai_compatible', openai_image_api_key='test',
                        reference_upload_dir=str(refs.parent))
    monkeypatch.setattr(image_api, 'get_settings', lambda: settings)
    monkeypatch.setattr(image_api, 'apply_kigcraft_watermark', lambda path: None)
    backend = OpenAIImageBackend()
    payload = {'character_session_id': 's', 'reference_keys': ['design:references/u/design.png'],
               'detail_lock': {'source_analysis_id': 'a', 'user_note': 'keep freckles', 'features': [
                   {'kind': 'expression', 'label': 'grin', 'description': 'wide grin showing white upper teeth'}]}}
    requests = []

    async def analyze(*args, **kwargs):
        if not requests:
            raise RuntimeError('no vision')
        return json.dumps({key: 'guide-summary' for key in guide_features.FIELDS})

    async def generate(client, settings, prompt, images, trace_id, mode):
        requests.append(backend.build_request(settings, prompt, images, trace_id, mode))
        result = Image.new('RGB', (400, 400), 'white')
        result.paste('red', (0, 180, 35, 220))
        data = BytesIO()
        result.save(data, 'PNG')
        return data.getvalue()

    monkeypatch.setattr(guide_features, 'complete_with_images', analyze)
    monkeypatch.setattr(backend, 'request_image', generate)
    for job in ('fallback', 'analyzed'):
        await backend.generate(job, payload)
        request = requests[-1]
        assert request.url.endswith('/images/edits') and request.payload['size'] == '1024x1536'
        design, samples = [Image.open(BytesIO(file[1])) for _, file in request.files]
        assert design.size == (800, 1100) and design.getpixel((8, 8)) == (0, 0, 255)
        assert max(samples.size) <= 576 and len(set(samples.getpixel((20, 20)))) == 1
        prompt = request.payload['prompt']
        assert 'Image 1 is the user-approved' in prompt and 'Image 2 is a grayscale material' in prompt
        assert 'style photo to edit' not in prompt
        assert 'wide grin showing white upper teeth' in prompt and 'keep freckles' in prompt
        assert ('guide-summary' in prompt) == (job == 'analyzed')
        workspace = tmp_path / 'runtime/openai-images/s' / job
        assert json.loads((workspace / 'product-guides.json').read_text())['summary_used'] == (job == 'analyzed')
        with Image.open(workspace / 'outputs/candidate-1.webp') as result:
            assert result.size == (800, 1100)
            assert result.getpixel((10, 550))[1] < 30
    for mode in ('front_revision', 'turnaround'):
        front = {'reference_keys': ['front:references/u/design.png']}
        prepared = image_api.prepare_generation(front, settings, mode, 16)
        image = prepared.images[0]
        assert image.getpixel((image.width // 2, image.height // 2)) == (0, 0, 255)
        assert 'Image 1 is the approved front-view' in prepared.prompt
    combined = image_api.prepare_generation(payload, settings, 'front_design', 1)
    assert len(combined.images) == 1 and 'leftmost panel' in combined.prompt
    assert combined.images[0].getpixel((20, 500)) == (0, 0, 255)
