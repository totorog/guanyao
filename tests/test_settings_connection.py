"""Saved-provider probe tests. Every provider response is a mock, storage is isolated."""
import logging

import httpx
import pytest
from fastapi.testclient import TestClient

from app import ai, main, storage

HEADERS={'X-Local-Client':'zsby'}
SECRET='FAKE_TEST_KEY_DO_NOT_EXPOSE'


@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DATA',tmp_path)
    monkeypatch.setattr(storage,'SETTINGS',tmp_path/'settings.json')
    monkeypatch.setattr(storage,'HISTORY',tmp_path/'history.sqlite3')
    with TestClient(main.app,base_url='http://127.0.0.1:8765') as client:
        yield client


def configure(client,base_url='https://mock.invalid/v1'):
    response=client.post('/api/settings',headers=HEADERS,json=dict(base_url=base_url,model='mock-model',api_key=SECRET))
    assert response.status_code==200 and SECRET not in response.text


@pytest.mark.parametrize('endpoint',[
    'https://other.invalid/v1','http://mock.invalid/v1',
    'https://mock.invalid:9443/v1','https://mock.invalid/team-2/v1',
])
@pytest.mark.parametrize('fields',[{},dict(api_key='  ')])
def test_change_target_needs_explicit_key_decision(client,endpoint,fields):
    configure(client)
    before=storage.SETTINGS.read_bytes()
    response=client.post('/api/settings',headers=HEADERS,json=dict(base_url=endpoint,model='other',**fields))
    assert response.status_code==422
    assert '清除' in response.json()['detail'] and SECRET not in response.text
    assert storage.SETTINGS.read_bytes()==before


@pytest.mark.parametrize('endpoint',[
    'https://mock.invalid','https://mock.invalid/v1/','HTTPS://MOCK.INVALID:443/v1/chat/completions/',
])
def test_blank_key_preserved_for_equivalent_endpoints(client,endpoint):
    configure(client)
    response=client.post('/api/settings',headers=HEADERS,json=dict(base_url=endpoint,model='new',api_key=''))
    assert response.status_code==200 and response.json()['model']=='new'
    assert storage.settings_internal()['api_key']==SECRET and SECRET not in response.text


@pytest.mark.parametrize('fields,expected',[
    (dict(api_key='NEW_FAKE_KEY'),'NEW_FAKE_KEY'),(dict(clear_key=True),''),
])
def test_change_target_with_replacement_or_clear(client,fields,expected):
    configure(client)
    endpoint='https://other.invalid/v1'
    response=client.post('/api/settings',headers=HEADERS,json=dict(base_url=endpoint,**fields))
    assert response.status_code==200 and response.json()['base_url']==endpoint
    assert storage.settings_internal()['api_key']==expected
    assert SECRET not in response.text and 'NEW_FAKE_KEY' not in response.text


@pytest.mark.parametrize('fields',[
    dict(api_key=None),dict(clear_key='false'),dict(api_key=SECRET+'\nsecond'),dict(api_key=SECRET+'…'),
])
def test_invalid_key_data_never_replaces_saved_configuration(client,fields):
    configure(client)
    before=storage.SETTINGS.read_bytes()
    response=client.post('/api/settings',headers=HEADERS,json=fields)
    assert response.status_code==422 and SECRET not in response.text
    assert storage.SETTINGS.read_bytes()==before


def provider_mock(monkeypatch,result,captured):
    class MockClient:
        def __init__(self,**kwargs):
            assert kwargs['follow_redirects'] is False
            assert kwargs['timeout'].connect<=10
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def post(self,url,json,headers):
            captured.update(url=url,payload=json,headers=headers)
            if isinstance(result,Exception):raise result
            return result
    monkeypatch.setattr(ai.httpx,'AsyncClient',MockClient)


@pytest.mark.parametrize('base,endpoint',[
    ('https://mock.invalid','https://mock.invalid/v1/chat/completions'),
    ('https://mock.invalid/v1/','https://mock.invalid/v1/chat/completions'),
    ('https://mock.invalid/v1/chat/completions','https://mock.invalid/v1/chat/completions'),
    ('https://mock.invalid/custom/api/v1','https://mock.invalid/custom/api/v1/chat/completions'),
])
def test_saved_connection_success_sends_no_cast_history_or_returned_secret(client,monkeypatch,caplog,base,endpoint):
    configure(client,base)
    before=storage.SETTINGS.read_bytes()
    captured={}
    provider_mock(monkeypatch,httpx.Response(200,json={'choices':[{'message':{'content':'OK '+SECRET}}]}),captured)
    with caplog.at_level(logging.DEBUG):
        response=client.post('/api/settings/test',headers=HEADERS,json={'api_key':'UNSAVED_SECRET','base_url':'https://wrong.invalid','question':'PRIVATE_CAST','history':'PRIVATE_HISTORY'})
    assert response.status_code==200
    result=response.json()
    assert result['ok'] is True and result['status']=='model_connection_ok'
    assert result['model']=='mock-model'
    assert captured['url']==endpoint
    assert captured['headers']=={'Authorization':'Bearer '+SECRET}
    assert captured['payload']=={'model':'mock-model','messages':[{'role':'user','content':'Connection test. Reply with exactly OK.'}]}
    assert SECRET not in response.text and SECRET not in caplog.text
    assert 'UNSAVED_SECRET' not in str(captured) and 'PRIVATE_CAST' not in str(captured) and 'PRIVATE_HISTORY' not in str(captured)
    assert storage.SETTINGS.read_bytes()==before
    assert not storage.HISTORY.exists()


@pytest.mark.parametrize('status',[401,429,500,302])
def test_provider_http_error_body_and_redirect_are_not_exposed(client,monkeypatch,caplog,status):
    configure(client)
    captured={}
    provider_mock(monkeypatch,httpx.Response(status,text=SECRET+' private provider error',headers={'Location':'https://wrong.invalid'}),captured)
    with caplog.at_level(logging.DEBUG):
        response=client.post('/api/settings/test',headers=HEADERS)
    result=response.json()
    assert result['ok'] is False and result['status']=='model_http_error'
    assert result['http_status']==status
    assert SECRET not in response.text and SECRET not in caplog.text
    assert 'private provider error' not in response.text and 'wrong.invalid' not in response.text
    assert not storage.HISTORY.exists()


@pytest.mark.parametrize('error,status',[
    (httpx.ReadTimeout(SECRET+' timeout detail'),'model_timeout'),
    (httpx.ConnectError(SECRET+' connection detail'),'model_connection_failed'),
])
def test_network_failure_and_timeout_have_sanitized_status(client,monkeypatch,caplog,error,status):
    configure(client)
    provider_mock(monkeypatch,error,{})
    with caplog.at_level(logging.DEBUG):
        response=client.post('/api/settings/test',headers=HEADERS)
    assert response.status_code==200
    assert response.json()['status']==status and response.json()['ok'] is False
    assert SECRET not in response.text and SECRET not in caplog.text
    assert not storage.HISTORY.exists()


@pytest.mark.parametrize('error',[httpx.InvalidURL(SECRET),OSError(SECRET),UnicodeError(SECRET),ValueError(SECRET)])
def test_client_failure_retains_chart_and_sanitized_history(client,monkeypatch,caplog,error):
    configure(client)
    def invalid_client(**kwargs):
        raise error
    monkeypatch.setattr(ai.httpx,'AsyncClient',invalid_client)
    cast=dict(lines=[7,7,7,7,7,9],question='求财',category='money',
              month_branch='寅',day_ganzhi='甲子',relationship='自己')
    with caplog.at_level(logging.DEBUG):
        probe=client.post('/api/settings/test',headers=HEADERS)
        assert probe.json()['status']=='model_connection_failed'
        assert not storage.HISTORY.exists()
        response=client.post('/api/interpret',headers=HEADERS,json=cast)
    assert response.status_code==200
    result=response.json()
    assert result['status']=='model_connection_failed' and result['ai'] is None
    assert result['chart']['moving_positions']==[6]
    stored=client.get('/api/history/'+result['id'])
    assert stored.json()['chart']==result['chart']
    assert SECRET not in probe.text+response.text+stored.text+caplog.text


@pytest.mark.parametrize('body',[{'choices':[]},{'choices':[{'message':{'content':None}}]}, {'error':SECRET}])
def test_reachable_wrong_protocol_is_not_connection_success(client,monkeypatch,body):
    configure(client)
    provider_mock(monkeypatch,httpx.Response(200,json=body),{})
    result=client.post('/api/settings/test',headers=HEADERS)
    assert result.json()['ok'] is False and result.json()['status']=='model_response_invalid'
    assert SECRET not in result.text


def test_unconfigured_probe_uses_no_network_and_keeps_local_request_guard(client,monkeypatch):
    def forbidden(**kwargs):raise AssertionError('unconfigured probe attempted network')
    monkeypatch.setattr(ai.httpx,'AsyncClient',forbidden)
    response=client.post('/api/settings/test',headers=HEADERS)
    assert response.json()['status']=='model_not_configured' and response.json()['ok'] is False
    assert client.post('/api/settings/test').status_code==403
    assert not storage.SETTINGS.exists() and not storage.HISTORY.exists()


@pytest.mark.parametrize('url',[
    'https://user:'+SECRET+'@mock.invalid/v1',
    'https://mock.invalid/v1?key='+SECRET,
    'https://mock.invalid:wrong/v1',
])
def test_unsafe_endpoint_configuration_is_rejected_without_echoing_key(client,url):
    response=client.post('/api/settings',headers=HEADERS,json=dict(base_url=url,model='mock',api_key=SECRET))
    assert response.status_code==422
    assert SECRET not in response.text


def test_text_only_share_source_routes_have_availability_flags_and_friendly_404(client,monkeypatch,tmp_path):
    source=tmp_path/'share'
    text_dir=source/'source/text'
    text_dir.mkdir(parents=True)
    (text_dir/'page-018.txt').write_text('分享包中的第十八页正文。',encoding='utf-8')
    monkeypatch.setattr(main,'ROOT',source)
    result=client.get('/api/page/18')
    assert result.status_code==200
    page=result.json()
    assert page['text']=='分享包中的第十八页正文。'
    assert page['image_available'] is False and page['pdf_available'] is False
    assert page['image']=='/source/page/18.png' and page['pdf']=='/source/book.pdf#page=18'
    meta=client.get('/api/meta').json()
    assert meta['public_api_default'] is True
    assert meta['source_pdf_available'] is False and meta['source_images_available'] is False
    for path in ['/api/page/19','/source/page/18.png','/source/book.pdf']:
        missing=client.get(path)
        assert missing.status_code==404 and missing.json()['detail']


def test_source_flags_reflect_available_files(client,monkeypatch,tmp_path):
    source=tmp_path/'complete'
    (source/'source/text').mkdir(parents=True)
    (source/'source/pages').mkdir()
    (source/'source/text/page-018.txt').write_text('正文',encoding='utf-8')
    (source/'source/增删卜易.pdf').write_bytes(b'%PDF-test')
    (source/'source/pages/page-018.png').write_bytes(b'png-test')
    monkeypatch.setattr(main,'ROOT',source)
    page=client.get('/api/page/18').json()
    assert page['pdf_available'] is True and page['image_available'] is True
    assert client.get('/source/book.pdf').status_code==200
    assert client.get('/source/page/18.png').status_code==200
    assert client.get('/api/meta').json()['source_pdf_available'] is True

@pytest.mark.parametrize('base,trust_env',[
    ('http://127.0.0.1:8769/v1',False),
    ('http://127.0.0.2:8769/v1',False),
    ('http://localhost:8769/v1',False),
    ('http://[::1]:8769/v1',False),
    ('https://provider.example/v1',True),
    ('http://localhost.example/v1',True),
    ('http://192.168.1.2:8769/v1',True),
])
def test_connection_and_interpretation_proxy_policy(monkeypatch,base,trust_env):
    import asyncio
    captured=[]
    class MockClient:
        def __init__(self,**kwargs):captured.append(kwargs['trust_env'])
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def post(self,*args,**kwargs):
            return httpx.Response(200,json={'choices':[{'message':{'content':'OK'}}]})
    monkeypatch.setattr(ai.httpx,'AsyncClient',MockClient)
    monkeypatch.setattr(ai,'settings_internal',lambda:dict(base_url=base,model='mock-model',api_key=SECRET))
    monkeypatch.setattr(ai,'validate_result',lambda *_:{'transport_test_only':True})
    assert asyncio.run(ai.test_connection())['ok']
    result,model=asyncio.run(ai.interpret({}, {}, {}))
    assert result=={'transport_test_only':True} and model=='mock-model'
    assert captured==[trust_env,trust_env]
