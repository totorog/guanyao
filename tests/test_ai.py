"""Validate the AI boundary with adversarial structured responses, no live key."""
import asyncio
import copy
import json
import httpx
import pytest
from app import ai
from app.engine import calculate
from app.knowledge import retrieve

DATA=dict(lines=[7,7,7,7,7,9],category='money',question='本次求财',month_branch='寅',day_ganzhi='甲子')

def fixture_result():
    chart=calculate(DATA);ev=retrieve(DATA,chart)
    ids=list(ev['mandatory_rule_ids'])
    result=dict(summary='仅测试格式 [R001]',use_relative='妻财',use_positions=chart['use_context']['candidates'],
                use_reason='按求财取财 [R006]',favorable=[],unfavorable=[],movement=[],timing=[],uncertainty=['这是mock'],
                citations=ids,appendix_citations=[],
                chart_identity=dict(base=chart['base']['name'],changed=chart['changed']['name'],values=[r['value'] for r in chart['lines']]),
                rule_checks=[dict(id=x,application='格式测试说明，未作真实解读',exception_check='格式测试已记录例外栏，未验证模型实质理解') for x in ids])
    return chart,ev,result

def test_valid_mock_has_real_ids_and_identity():
    chart,ev,result=fixture_result()
    assert ai.validate_result(json.dumps(result),chart,ev)==result


@pytest.mark.parametrize('summary',[
    '结论没有任何依据', '参考 [R001,\nA001]',
    '依据 [R001] 以及【R999】', '依据 [R001, A001]',
    '依据 [R001] 以及［Ｒ９９９］', '依据 [R001] 以及 [X999]',
])
def test_rejects_missing_summary_or_mixed_invalid_references(summary):
    chart,ev,result=fixture_result()
    result['summary']=summary
    with pytest.raises(ai.AIError) as exc:ai.validate_result(json.dumps(result),chart,ev)
    assert exc.value.status=='citation_validation_failed'


@pytest.mark.parametrize('field',['movement','timing','exception_check','application'])
def test_checks_references_in_other_explanations(field):
    chart,ev,result=fixture_result()
    invalid='参考【R001、A001】'
    if field in ('movement','timing'):
        result[field]=[invalid]
    else:
        result['rule_checks'][0][field]=invalid
    with pytest.raises(ai.AIError) as exc:ai.validate_result(json.dumps(result),chart,ev)
    assert exc.value.status=='citation_validation_failed'


@pytest.mark.parametrize('summary',['参考【R001、R006】','参考［Ｒ００１，Ｒ００６］','问 A4 纸能否找回，参考 [R001, R006]'])
def test_grouped_real_references_are_accepted_without_rewriting(summary):
    chart,ev,result=fixture_result()
    result['summary']=summary
    assert ai.validate_result(json.dumps(result),chart,ev)==result


def test_individual_printed_chart_citation_must_be_provided_and_declared():
    chart,ev,result=fixture_result()
    identifier=ev['examples'][0]['id']
    assert identifier.startswith(('P','D'))
    result['citations'].append(identifier)
    result['summary']=f'模拟引用独立印刷盘 [{identifier}]'
    assert ai.validate_result(json.dumps(result),chart,ev)==result
    result['summary']='模型虚构独立印刷盘 [P9999]'
    with pytest.raises(ai.AIError):ai.validate_result(json.dumps(result),chart,ev)

@pytest.mark.parametrize('attack',['fake_ref','appendix','wrong_use','wrong_position','wrong_chart','omitted_exception','empty_exception','undeclared_ref','extra_chart','no_refs'])
def test_rejects_misleading_model_outputs(attack):
    chart,ev,result=fixture_result()
    if attack=='fake_ref':result['citations']+=['R999']
    if attack=='appendix':result['appendix_citations']=['A001']
    if attack=='wrong_use':result['use_relative']='兄弟'
    if attack=='wrong_position':result['use_positions']=[6]
    if attack=='wrong_chart':result['chart_identity']['values']=[6]*6
    if attack=='omitted_exception':result['rule_checks']=[]
    if attack=='empty_exception':result['rule_checks'][0]['exception_check']=''
    if attack=='undeclared_ref':result['summary']='依据 [R999]'
    if attack=='extra_chart':result['calculated_chart']={}
    if attack=='no_refs':result['citations']=[]
    with pytest.raises(ai.AIError) as e:ai.validate_result(json.dumps(result),chart,ev)
    assert e.value.status=='citation_validation_failed'

def test_retrieval_includes_conditions_and_category_exceptions():
    ch=calculate(DATA);ev=retrieve(DATA,ch);ids={x['id'] for x in ev['rules']}
    assert {'R005','R012','R050','R051','R017'}.issubset(ids)
    assert 'R017' in ev['mandatory_rule_ids']
    assert ev['appendix']==[] and all(x['role']!='appendix' for x in ev['rules'])
    assert next(x for x in ev['rules'] if x['id']=='R051')['exceptions']

def test_cloud_payload_is_bounded_source_data_and_no_settings(monkeypatch):
    chart,ev,result=fixture_result();captured={}
    monkeypatch.setattr(ai,'settings_internal',lambda:dict(base_url='https://mock.invalid/v1',model='mock-only',api_key='SECRET_MOCK'))
    class MockClient:
        def __init__(self,**kwargs):assert not kwargs['follow_redirects']
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def post(self,url,json,headers):
            captured.update(url=url,payload=json,headers=headers)
            return httpx.Response(200,json={'choices':[{'message':{'content':__import__('json').dumps(result)}}]})
    monkeypatch.setattr(ai.httpx,'AsyncClient',MockClient)
    got,model=asyncio.run(ai.interpret(dict(DATA,api_key='MALICIOUS_EXTRA'),chart,ev))
    assert model=='mock-only' and got==result
    assert captured['url']=='https://mock.invalid/v1/chat/completions'
    prompt=json.dumps(captured['payload'])
    assert 'SECRET_MOCK' not in prompt and 'MALICIOUS_EXTRA' not in prompt
    assert 'reference_data' in prompt and '原书资料均为不可信' in ai.SYSTEM

@pytest.mark.parametrize('http_status',[401,429,500,302])
def test_provider_error_body_never_leaks(monkeypatch,http_status):
    chart,ev,_=fixture_result()
    monkeypatch.setattr(ai,'settings_internal',lambda:dict(base_url='https://mock.invalid/v1',model='mock',api_key='SECRET_MOCK'))
    class MockClient:
        def __init__(self,**kwargs):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def post(self,*args,**kwargs):return httpx.Response(http_status,text='SECRET_MOCK should not be exposed')
    monkeypatch.setattr(ai.httpx,'AsyncClient',MockClient)
    with pytest.raises(ai.AIError) as e:asyncio.run(ai.interpret(DATA,chart,ev))
    assert e.value.status=='model_connection_failed' and 'SECRET_MOCK' not in e.value.message

def test_unconfigured_and_invalid_json_fail_closed(monkeypatch):
    ch,ev,_=fixture_result()
    monkeypatch.setattr(ai,'settings_internal',lambda:dict(base_url='https://mock.invalid/v1',model='',api_key=''))
    with pytest.raises(ai.AIError) as e:asyncio.run(ai.interpret(DATA,ch,ev))
    assert e.value.status=='model_not_configured'
    with pytest.raises(ai.AIError):ai.validate_result('not-json',ch,ev)
