"""No-key handoff/import is real file flow; test responses are explicit mocks."""
import json
import stat
import pytest
from fastapi.testclient import TestClient
from app import storage,ai,codex_session,main

CAST=dict(lines=[7]*6,question='测试：本人求财',category='money',relationship='自己',month_branch='寅',day_ganzhi='甲子')

@pytest.fixture
def local_store(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DATA',tmp_path)
    monkeypatch.setattr(storage,'SETTINGS',tmp_path/'settings.json')
    monkeypatch.setattr(storage,'HISTORY',tmp_path/'history.sqlite3')
    return tmp_path

def mock_result(record):
    c=record['chart'];ids=record['evidence']['mandatory_rule_ids']
    return dict(summary='模拟格式检查 [R001]',use_reason='仅格式模拟 [R006]',use_relative=c['use_context']['use_relative'],use_positions=c['use_context']['candidates'],
                favorable=[],unfavorable=[],movement=[],timing=[],uncertainty=['并非真实预测'],citations=list(ids),appendix_citations=[],
                chart_identity=dict(base=c['base']['name'],changed=c['changed']['name'],values=[r['value'] for r in c['lines']]),
                rule_checks=[dict(id=x,application='仅检查导入字段',exception_check='仅模拟，未验证语义') for x in ids])

def test_prepare_needs_no_key_and_never_calls_provider(local_store,monkeypatch):
    def forbidden(*_):raise AssertionError('Should not read provider settings or call cloud')
    monkeypatch.setattr(ai,'interpret',forbidden)
    monkeypatch.setattr(ai,'settings_internal',forbidden)
    with TestClient(main.app,base_url='http://127.0.0.1:8766') as c:
        response=c.post('/api/codex/prepare',json=dict(CAST,api_key='DO_NOT_STORE'),headers={'X-Local-Client':'zsby'})
    assert response.status_code==200
    record=response.json();assert record['status']=='awaiting_codex' and record['ai'] is None
    assert 'DO_NOT_STORE' not in response.text
    packet=local_store/'codex_requests'/(record['id']+'.json')
    assert stat.S_IMODE(packet.stat().st_mode)==0o600
    assert json.loads(packet.read_text(encoding='utf-8'))==record
    assert not storage.SETTINGS.exists()

def test_missing_context_does_not_create_request_file(local_store):
    record=codex_session.prepare(dict(lines=[7]*6))
    assert record['status']=='needs_input'
    assert not (local_store/'codex_requests').exists()

def test_completed_interpretation_links_request_and_exports(local_store):
    draft=codex_session.prepare(CAST);result=mock_result(draft)
    final=codex_session.complete(draft['id'],result,review_note='explicit mock import test')
    assert final['status']=='complete' and final['ai']==result and final['request_id']==draft['id']
    assert final['interpretation_origin']=='codex_session'
    assert storage.get_history(draft['id'])['completed_record_id']==final['id']
    assert storage.get_history(draft['id'])['status']=='codex_completed'
    assert '模拟格式检查' in storage.markdown(final)
    with pytest.raises(ValueError):codex_session.complete(draft['id'],result)

def test_import_rejects_fabricated_reference_and_version_drift(local_store):
    draft=codex_session.prepare(CAST);result=mock_result(draft);result['citations'].append('R999')
    with pytest.raises(ai.AIError):codex_session.complete(draft['id'],result)
    assert storage.get_history(draft['id'])['status']=='awaiting_codex'
    c=storage.db();draft['kb_version']='outdated'
    with c:c.execute('UPDATE history SET data=? WHERE id=?',(json.dumps(draft),draft['id']))
    c.close()
    with pytest.raises(ValueError,match='知识库'):codex_session.complete(draft['id'],mock_result(draft))
