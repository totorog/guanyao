"""The expected mapping comes from PDF8 一背单、二背拆、三背重、纯字交."""
import json
import shutil
import subprocess
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app import storage,main
from app.engine import parse_values

ROOT=Path(__file__).resolve().parents[1]
TRIPLES=['正正正','正正反','正反正','反正正','正反反','反正反','反反正','反反反']
EXPECTED={'反':[6,7,7,7,8,8,8,9],'正':[9,8,8,8,7,7,7,6]}

@pytest.mark.parametrize('back',['反','正'])
def test_all_eight_physical_combinations_match_source(back):
    for result,value in zip(TRIPLES,EXPECTED[back]):
        assert parse_values(dict(lines=[value]*6,coin_cast=dict(results=[result]*6,back_face=back)))==[value]*6

@pytest.mark.parametrize('cast',[
    None,[],{},dict(results=['正正反']*5,back_face='反'),
    dict(results=['正反']*6,back_face='反'),dict(results=['正正反反']*6,back_face='反'),
    dict(results=['正正X']*6,back_face='反'),dict(results=[True]*6,back_face='反'),
    dict(results=['正正反']*6,back_face=True),dict(results=['正正反']*6,back_face='背'),
    dict(results=['正正反']*6,back_face='反',api_key='must-not-store'),
])
def test_invalid_or_untrusted_original_cast_rejected(cast):
    with pytest.raises(ValueError):parse_values(dict(lines=[7]*6,coin_cast=cast))

def test_contradictory_numeric_chart_and_faces_cannot_be_saved():
    with pytest.raises(ValueError,match='不一致'):
        parse_values(dict(lines=[8]*6,coin_cast=dict(results=['正正反']*6,back_face='反')))
    with pytest.raises(ValueError,match='不能附'):
        parse_values(dict(input_mode='hexagram',hexagram='乾为天',moving=[],coin_cast=dict(results=['反反反']*6,back_face='反')))

def test_browser_conversion_and_separators_against_independent_source_table():
    executable=shutil.which('node')
    if not executable:pytest.skip('Node unavailable; browser testing covers this layer')
    code="require('./web/coin-cast.js'); const t="+json.dumps(TRIPLES,ensure_ascii=False)+"; console.log(JSON.stringify({反:t.map(x=>CoinCast.valueOf(x,'反')),正:t.map(x=>CoinCast.valueOf(x,'正')),normalized:CoinCast.normalize(' 正，正 反 ')}));"
    result=json.loads(subprocess.run([executable,'-e',code],cwd=ROOT,capture_output=True,text=True,check=True).stdout)
    assert result==dict(EXPECTED,normalized='正正反')


def test_live_preview_all_states_against_printed_hexagrams():
    """Check the recorder independently of its own bit and motion logic."""
    import itertools
    from app.engine import BY_NAME
    from scripts.validate_charts import fixtures
    executable = shutil.which('node')
    if not executable:
        pytest.skip('Node unavailable for the recorder preview')
    _, by_bits = fixtures()
    lines = list(itertools.product(range(6, 10), repeat=6))
    script = """
    require('./web/coin-cast.js');
    const [charts, casts] = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
    console.log(JSON.stringify(casts.map(values => {
      const {base, changed, moving} = CoinCast.preview(values, charts);
      return [base.name, changed.name, moving];
    })));
    """
    data = json.dumps([list(BY_NAME.values()), lines])
    result = subprocess.run([executable, '-e', script], input=data, text=True,
                            capture_output=True, cwd=ROOT, check=True)
    pairs = json.loads(result.stdout)
    assert len(pairs) == 4096
    for values, pair in zip(lines, pairs):
        assert pair == [
            by_bits[tuple(v in (7, 9) for v in values)]['name'],
            by_bits[tuple(v in (6, 7) for v in values)]['name'],
            [i for i, v in enumerate(values, 1) if v in (6, 9)],
        ], values

def test_original_toss_order_and_convention_survive_save_read_export(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DATA',tmp_path);monkeypatch.setattr(storage,'HISTORY',tmp_path/'history.sqlite3');monkeypatch.setattr(storage,'SETTINGS',tmp_path/'settings.json')
    original=dict(results=['正正正','正正反','正反反','反反反','反正正','反反正'],back_face='反')
    data=dict(lines=[6,7,8,9,7,8],coin_cast=original,category='money',relationship='自己',question='隔离测试：本次求财',month_branch='辰',day_ganzhi='戊申')
    with TestClient(main.app,base_url='http://127.0.0.1:8766') as client:
        r=client.post('/api/codex/prepare',json=data,headers={'X-Local-Client':'zsby'});assert r.status_code==200
        record=r.json();assert record['status']=='awaiting_codex'
        stored=client.get('/api/history/'+record['id']).json();assert stored['input']['coin_cast']==original
        exported=client.get('/api/history/'+record['id']+'/export/json').json();assert exported['input']['coin_cast']==original
        md=client.get('/api/history/'+record['id']+'/export/md').text
        assert '原始投掷记录' in md and '反按原书的背计算' in md and '|1|正正正|6|' in md and '|6|反反正|8|' in md
        invalid=client.post('/api/codex/prepare',json=dict(data,lines=[7]*6),headers={'X-Local-Client':'zsby'})
        assert invalid.status_code==422 and len(storage.list_history())==1
    assert not storage.SETTINGS.exists()
