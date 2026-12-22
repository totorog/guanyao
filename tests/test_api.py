"""Local API integration checks. All settings/history use temporary storage.

Cloud results below are explicit mocks: they do not establish a real provider E2E.
"""
import json
import stat
import pytest
from fastapi.testclient import TestClient
from app import ai, main, storage

HEADERS = {'X-Local-Client': 'zsby'}
CAST = dict(input_mode='lines', lines=[7, 7, 7, 7, 7, 9], question='测试：本次求财能否成？',
            category='money', month_branch='寅', day_ganzhi='甲子', relationship='自己')


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DATA', tmp_path)
    monkeypatch.setattr(storage, 'SETTINGS', tmp_path / 'settings.json')
    monkeypatch.setattr(storage, 'HISTORY', tmp_path / 'history.sqlite3')
    with TestClient(main.app, base_url='http://127.0.0.1:8765') as value:
        yield value


def post(client, path, data):
    return client.post(path, json=data, headers=HEADERS)


def test_read_routes_and_source_bounds(client):
    assert client.get('/').status_code == 200
    assert client.get('/settings').status_code == 200
    assert client.get('/').headers['cache-control'] == 'no-store'
    assert client.get('/settings').headers['cache-control'] == 'no-store'
    assert b'id="settings-form"' in client.get('/settings').content
    info = client.get('/api/meta').json()
    assert info['reading_pages'] == 205 and len(info['hexagrams']) == 64
    entries = client.get('/api/knowledge', params={'q': '月破'}).json()['entries']
    assert entries and any('月破' in json.dumps(e, ensure_ascii=False) for e in entries)
    card = client.get('/api/knowledge/R001').json()
    page = client.get('/api/page/' + str(card['sources'][0]['pdf_page'])).json()
    assert page['text'] and page['image'].startswith('/source/page/')
    image_response=client.get(page['image'])
    if page['image_available']:
        assert image_response.headers['content-type'] == 'image/png'
    else:
        assert image_response.status_code == 404 and page['text']
    assert isinstance(page['pdf_available'],bool)
    assert client.get('/api/page/206').status_code == 404
    assert client.get('/source/page/0.png').status_code == 404
    case=client.get('/api/knowledge/P0005').json()
    assert case['kind']=='case' and case['chart']['calendar']['inherited_from']=='P0004'
    assert client.get('/api/knowledge/E0001').json()['related_cases']==['P0001']
    assert client.get('/api/knowledge',params={'q':'乾为天','scope':'cases'}).json()['entries']


@pytest.mark.parametrize('field', ['question','category','relationship','study_purpose','illness_phase','hexagram'])
def test_invalid_background_scalar_never_crashes_or_calls_ai(client,field):
    assert post(client,'/api/chart',dict(CAST,**{field:None})).status_code==422
    assert post(client,'/api/interpret',dict(CAST,**{field:['bad']})).status_code==422
    assert post(client,'/api/codex/prepare',dict(CAST,**{field:['bad']})).status_code==422


@pytest.mark.parametrize('mode', ['lines', 'hexagram'])
def test_inactive_fields_removed_before_chart_model_history_and_codex(client, monkeypatch, mode):
    payload = dict(CAST, input_mode=mode, illness_phase='旧病程', study_purpose='旧学业',
                   api_key='PRIVATE_TEST_VALUE', hexagram='乾为天', moving=[6])
    expected = CAST.copy()
    if mode == 'lines':
        payload.update(hexagram='坤为地', moving=[1])
    else:
        payload['lines'] = [8] * 6
        expected.pop('lines')
        expected.update(input_mode=mode, hexagram='乾为天', moving=[6])

    chart = post(client, '/api/chart', payload).json()
    assert chart == post(client, '/api/chart', expected).json()
    captured = []

    async def capture(data, calculated, evidence):
        captured.append((data, calculated))
        raise ai.AIError('model_connection_failed', '模拟调用')

    monkeypatch.setattr(ai, 'interpret', capture)
    result = post(client, '/api/interpret', payload).json()
    assert captured == [(expected, chart)]
    pending = post(client, '/api/codex/prepare', payload).json()
    packet = storage.DATA / 'codex_requests' / (pending['id'] + '.json')
    assert json.loads(packet.read_text(encoding='utf-8')) == pending
    for record in (result, pending):
        assert record['input'] == expected
        assert record['chart'] == chart
        saved = storage.get_history(record['id'])
        assert saved['input'] == expected and saved['chart'] == chart


@pytest.mark.parametrize('category, field, value', [
    ('illness', 'illness_phase', '近病'),
    ('study', 'study_purpose', '儒学'),
])
def test_active_category_field_is_preserved(client, category, field, value):
    payload = dict(CAST, category=category, illness_phase='近病', study_purpose='儒学')
    record = post(client, '/api/codex/prepare', payload).json()
    assert record['input'] == dict(CAST, category=category, **{field: value})
    assert record['chart']['use_context']['contextual_roles'][field] == value


@pytest.mark.parametrize('mode', ['lines', 'hexagram'])
def test_coin_records_are_still_validated_before_any_save(client, mode):
    payload = dict(CAST, input_mode=mode, hexagram='乾为天', moving=[6],
                   coin_cast={'results': ['正正反'] * 6, 'back_face': '反'})
    for path in ('/api/chart', '/api/chart/sources', '/api/interpret', '/api/codex/prepare'):
        assert post(client, path, payload).status_code == 422
    assert not storage.HISTORY.exists() and not (storage.DATA / 'codex_requests').exists()


def test_unknown_origin_host_and_missing_local_token(client):
    assert client.post('/api/chart', json=CAST).status_code == 403
    assert client.post('/api/chart', json=CAST, headers=dict(HEADERS, Origin='https://foreign.example')).status_code == 403
    assert client.get('/api/settings', headers={'Host': 'foreign.example'}).status_code == 400
    response = post(client, '/api/chart', CAST)
    assert response.status_code == 200
    assert "script-src 'self'" in response.headers['content-security-policy']


def test_missing_background_never_calls_ai(client, monkeypatch):
    async def forbidden(*_):
        raise AssertionError('Missing-background request called the cloud layer.')
    monkeypatch.setattr(ai, 'interpret', forbidden)
    result = post(client, '/api/interpret', {'lines': [7] * 6, 'category': 'money'}).json()
    assert result['status'] == 'needs_input' and len(result['chart']['lines']) == 6
    assert result['ai'] is None and len(result['chart']['use_context']['missing']) >= 3


def test_unconfigured_keeps_chart_and_history_exports(client):
    result = post(client, '/api/interpret', dict(CAST, api_key='SHOULD_NOT_ENTER_HISTORY')).json()
    assert result['status'] == 'model_not_configured'
    assert result['chart']['base']['name'] == '乾为天'
    assert result['chart']['changed']['name'] == '泽天夬'
    identifier = result['id']
    rows = client.get('/api/history').json()
    assert rows[0]['id'] == identifier
    stored = client.get('/api/history/' + identifier).json()
    assert stored['chart'] == result['chart']
    for format in ('md', 'json'):
        exported = client.get(f'/api/history/{identifier}/export/{format}')
        assert exported.status_code == 200 and 'attachment' in exported.headers['content-disposition']
        assert 'SHOULD_NOT_ENTER_HISTORY' not in exported.text
        assert '乾为天' in exported.text
    assert client.get(f'/api/history/{identifier}/export/csv').status_code == 400


@pytest.mark.parametrize('status', ['model_connection_failed', 'model_response_invalid', 'citation_validation_failed'])
def test_cloud_failure_status_keeps_computed_facts(client, monkeypatch, status):
    async def failed(*_):
        raise ai.AIError(status, '模拟错误，卦盘保留。')
    monkeypatch.setattr(ai, 'interpret', failed)
    result = post(client, '/api/interpret', CAST).json()
    assert result['status'] == status and result['ai'] is None
    assert result['chart']['moving_positions'] == [6]
    assert client.get('/api/history/' + result['id']).json()['status'] == status


def test_settings_keep_key_server_side_and_use_private_mode(client):
    secret = 'TEST_ONLY_FAKE_KEY'
    saved = post(client, '/api/settings', {'base_url': 'https://provider.example.invalid/v1', 'model': 'mock-model', 'api_key': secret})
    assert saved.status_code == 200 and saved.json()['has_key']
    assert secret not in saved.text and secret not in client.get('/api/settings').text
    assert stat.S_IMODE(storage.SETTINGS.stat().st_mode) == 0o600
    assert storage.settings_internal()['api_key'] == secret
    post(client, '/api/settings', {'model': 'mock-model-2', 'api_key': ''})
    assert storage.settings_internal()['api_key'] == secret
    post(client, '/api/settings', {'clear_key': True})
    assert not client.get('/api/settings').json()['has_key']
    assert post(client, '/api/settings', {'base_url': 'https://provider.invalid/v1?key=bad'}).status_code == 422


def test_successful_mock_history_has_real_page_references(client, monkeypatch):
    async def mock_result(_data, chart, _evidence):
        result = dict(summary='模拟解读 [R001]', use_relative=chart['use_context']['use_relative'],
                      use_positions=chart['use_context']['candidates'], use_reason='模拟取用 [R001]',
                      favorable=[], unfavorable=[], movement=[], timing=[], uncertainty=['这是自动化mock'],
                      citations=['R001'], appendix_citations=[], rule_checks=[],
                      chart_identity={'base': chart['base']['name'], 'changed': chart['changed']['name'],
                                      'values': [r['value'] for r in chart['lines']]})
        return result, 'explicit-mock-only'
    monkeypatch.setattr(ai, 'interpret', mock_result)
    result = post(client, '/api/interpret', CAST).json()
    assert result['status'] == 'complete' and result['model'] == 'explicit-mock-only'
    ref = result['references'][0]
    assert ref['id'] == 'R001' and ref['sources'][0]['pdf_page'] == 48
    export = client.get('/api/history/' + result['id'] + '/export/json').json()
    assert export['ai']['summary'] == '模拟解读 [R001]'
