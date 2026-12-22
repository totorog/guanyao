"""Source-page text checks and invariants for display-only original quotations."""
import json
import re
import subprocess
from copy import deepcopy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import chart_sources, storage, ai
from app.engine import calculate
from app.main import app

ROOT = Path(__file__).resolve().parents[1]


def data(lines, **kwargs):
    return dict(lines=lines, question='本次具体事情如何', category='money', month_branch='辰', day_ganzhi='戊申', **kwargs)


def compact(text):
    return re.sub(r'\s+', '', text)


def test_all_64_table_original_words_exist_on_real_source_pages():
    fixture=json.loads((ROOT/'knowledge/64卦原图对照.json').read_text(encoding='utf-8'))['hexagrams']
    for h in fixture:
        chart=calculate(data([7 if b else 8 for b in h['bits']]))
        source=chart_sources.for_chart(chart)
        assert len(source['tables'])==1
        t=source['tables'][0]
        assert t['name']==h['name'] and t['roles']==['本卦','变卦']
        assert len(t['raw_text'].splitlines())==6
        assert len(t['title_sources'])==1
        title=t['title_sources'][0]
        actual=(ROOT/f"source/text/page-{title['pdf_page']:03d}.txt").read_text(encoding='utf-8').splitlines()
        assert title['text']==actual[title['line_no']-1] and h['name'] in title['text'].split()
        for row in h['rows_bottom_up']:
            page=(ROOT/f"source/text/page-{row['pdf_page']:03d}.txt").read_text(encoding='utf-8')
            assert compact(row['raw']) in compact(page)
        assert t['raw_text'].splitlines()[0]==h['rows_bottom_up'][5]['raw'].rstrip()


@pytest.mark.parametrize('name,position,printed,checked',[
    ('山地剥',6,'妻财卯木','妻财寅木'),
    ('泽水困',1,'妻财卯木','妻财寅木'),
    ('天火同人',1,'父母寅木','父母卯木'),
])
def test_printer_differences_keep_original_and_explicit_correction(name,position,printed,checked):
    chart=calculate({'input_mode':'hexagram','hexagram':name,'moving':[]})
    table=chart_sources.for_chart(chart)['tables'][0]
    assert table['editorial_notes']
    assert {'position':position,'printed':printed,'checked':checked} in table['corrections']
    assert printed in table['raw_text']


def test_same_hexagram_but_different_moving_lines_is_not_an_exact_case():
    source=chart_sources.for_chart(calculate(data([6,8,8,8,8,9])))
    assert source['exact_case_count']==0 and source['examples']==[]
    assert '未检出' in source['no_match_message']
    assert [t['name'] for t in source['tables']]==['山地剥','地雷复']


def test_changed_table_uses_own_palace_but_current_chart_never_changes():
    chart=calculate(data([7,7,7,9,7,7]));before=deepcopy(chart)
    source=chart_sources.for_chart(chart)
    assert chart==before
    changed=source['tables'][1]
    assert changed['name']=='风天小畜' and '父母子水' in changed['raw_text']
    assert chart['lines'][0]['change']['relative']=='子孙'
    assert '本卦宫' in source['note']
    assert changed['title_sources'][0]['pdf_page']==10
    assert changed['row_pdf_pages']==[11]
    assert [s['pdf_page'] for s in changed['sources']]==[10,11]


def test_exact_case_calendar_priority_and_real_page_segment_values():
    source=chart_sources.for_chart(calculate(data([7,7,7,9,7,7])))
    assert source['exact_case_count']==3
    assert source['examples'][0]['id']=='P0001'
    assert source['examples'][0]['same_month_day']
    for c in source['examples']:
        assert c['lines']==[7,7,7,9,7,7]
        for segment in c['excerpts']:
            actual=(ROOT/f"source/text/page-{segment['pdf_page']:03d}.txt").read_text(encoding='utf-8').splitlines()
            assert segment['text']=='\n'.join(actual[segment['first_line']-1:segment['last_line']])
            assert segment['pdf_page']<=201


def test_identical_coin_state_with_other_calendar_does_not_inherit_case_verdict():
    source=chart_sources.for_chart(calculate(dict(lines=[6,7,8,7,7,8],category='money',question='求财',month_branch='卯',day_ganzhi='甲辰')))
    assert source['exact_case_count']==5 and len(source['examples'])==3
    assert not any(c['same_month_day'] for c in source['examples'])
    assert all('不能' in c['scope'] or '不据' in c['scope'] for c in source['examples'])
    assert source['display_only'] is True


def test_followup_recast_is_linked_and_not_claimed_same_chart():
    source=chart_sources.for_chart(calculate(data([9,8,7,7,9,7])))
    c=source['examples'][0]
    assert c['id']=='P0004'
    assert '请伊母再占' in '\n'.join(x['text'] for x in c['excerpts'])
    assert c['followups'][0]['id']=='P0005'
    assert '不能视为本次同盘' in c['followups'][0]['note']


def test_all_452_charts_match_only_exact_six_states_and_original_text():
    # Every printed state is reachable; no appendix or fabricated near-match.
    for card in chart_sources.CASES:
        state=card['chart']['lines']
        source=chart_sources.for_chart(calculate({'lines':state}))
        expected=sum(c['chart']['lines']==state for c in chart_sources.CASES)
        assert source['exact_case_count']==expected
        for example in source['examples']:
            assert example['lines']==state
            for segment in example['excerpts']+example['context_excerpts']:
                actual=chart_sources.page_lines(segment['pdf_page'])
                assert segment['text']=='\n'.join(actual[segment['first_line']-1:segment['last_line']])
                assert 17<=segment['pdf_page']<=201


def test_old_history_response_exports_add_quotes_without_rewriting_ai_or_storage(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DATA',tmp_path)
    monkeypatch.setattr(storage,'HISTORY',tmp_path/'history.sqlite3')
    monkeypatch.setattr(storage,'SETTINGS',tmp_path/'settings.json')
    def forbidden(*args,**kwargs):
        pytest.fail('A display-only source request must not invoke AI')
    monkeypatch.setattr(ai,'interpret',forbidden)
    original={'summary':'保留原解释全文','use_reason':'原取用理由','favorable':['条件甲','条件乙'],
              'unfavorable':[],'movement':['原动变'],'timing':['原应期'],'uncertainty':['原局限'],'citations':['R001']}
    inputs=data([7,7,7,9,7,7])
    saved=storage.save_history(dict(input=inputs,chart=calculate(inputs),status='complete',kb_version='zsby-205-v1.2',model='Codex 当前会话',ai=deepcopy(original),references=[]))
    before=storage.get_history(saved['id'])
    with TestClient(app,base_url='http://127.0.0.1') as client:
        response=client.get('/api/history/'+saved['id']).json()
        assert response['ai']==original and response['chart']==before['chart']
        assert response['chart_sources']['tables'][0]['name']=='乾为天'
        exported=client.get(f"/api/history/{saved['id']}/export/json").json()
        assert exported['ai']==original and exported['chart_sources']==response['chart_sources']
        md=client.get(f"/api/history/{saved['id']}/export/md").text
        assert '保留原解释全文' in md and '卦象对应的原书' in md and 'PDF 19' in md
        quote=client.post('/api/chart/sources',json=inputs,headers={'X-Local-Client':'zsby'})
        assert quote.status_code==200 and quote.json()==response['chart_sources']
        assert client.post('/api/chart/sources',json={'lines':[7]*5},headers={'X-Local-Client':'zsby'}).status_code==422
    assert storage.get_history(saved['id'])==before


def test_original_page_latest_click_wins_and_late_closed_request_is_ignored():
    source=(ROOT/'web/app.js').read_text(encoding='utf-8')
    first=source.index('async function openSource(p)')
    last=source.index('\nfunction originalSourcesContent',first)
    script=r"""
const assert=require('node:assert/strict');
let sourceRequest=0;
const meta={reading_pages:205};
const matchMedia=()=>({matches:false});
const elements={'source-prev':{},'source-next':{},'source-status':{},'source-title':{},'source-image':{removeAttribute(k){delete this[k]}},'source-text':{},'source-toggle':{},'source-transcript':{},'source-availability':{},'pdf-link':{removeAttribute(k){delete this[k]}},'source-dialog':{open:false,shows:0,showModal(){this.open=true;this.shows++}}};
const $=id=>elements[id];
const pending=new Map();
const api=url=>new Promise(resolve=>pending.set(url,resolve));
const alert=message=>{throw Error(message)};
"""+source[first:last]+r"""
(async()=>{
 const older=openSource(9),latest=openSource(17);
 pending.get('/api/page/17')({image:'/source/page/17.png',text:'第17页正文',pdf:'/source/book.pdf#page=17'});
 await latest;
 pending.get('/api/page/9')({image:'/source/page/9.png',text:'第9页正文',pdf:'/source/book.pdf#page=9'});
 await older;
 assert.equal(elements['source-title'].textContent,'原书 · PDF 第 17 页');
 assert.equal(elements['source-image'].src,'/source/page/17.png');
 assert.equal(elements['source-dialog'].shows,1);
 const newer=openSource(18);
 pending.get('/api/page/18')({image:'/source/page/18.png',text:'第18页正文',pdf:'/source/book.pdf#page=18'});
 await newer;
 assert.equal(elements['source-dialog'].shows,1);
 const closing=openSource(12);
 sourceRequest++;elements['source-dialog'].open=false;
 pending.get('/api/page/12')({image:'/source/page/12.png',text:'第12页正文',pdf:'/source/book.pdf#page=12'});
 await closing;
 assert.equal(elements['source-dialog'].open,false);
 assert.equal(elements['source-title'].textContent,'原书 · PDF 第 18 页');
 const textOnly=openSource(8);
 pending.get('/api/page/8')({image:'/source/page/8.png',text:'以钱代蓍正文',pdf:'/source/book.pdf#page=8',image_available:false,pdf_available:false});
 await textOnly;
 assert.equal(elements['source-image'].hidden,true);
 assert.equal(elements['source-image'].src,undefined);
 assert.equal(elements['pdf-link'].hidden,true);
 assert.equal(elements['pdf-link'].href,undefined);
 assert.equal(elements['source-availability'].hidden,false);
 assert.equal(elements['source-transcript'].hidden,false);
 assert.equal(elements['source-toggle'].hidden,true);
 assert.equal(elements['source-text'].textContent,'以钱代蓍正文');
 const next=elements['source-next'].onclick();
 pending.get('/api/page/9')({image:'/source/page/9.png',text:'第9页正文',pdf:'/source/book.pdf#page=9'});
 await next;
 assert.equal(elements['source-title'].textContent,'原书 · PDF 第 9 页');
 assert.equal(elements['source-toggle'].hidden,false);
 elements['source-toggle'].onclick();
 assert.equal(elements['source-image'].hidden,true);
 assert.equal(elements['source-transcript'].hidden,false);
 elements['source-toggle'].onclick();
 assert.equal(elements['source-image'].hidden,false);
 assert.equal(elements['source-transcript'].hidden,true);
 for(const p of [1,205]){
   const ready=openSource(p);
   pending.get('/api/page/'+p)({text:'正文',image_available:false,pdf_available:false});
   await ready;
   assert.equal(elements['source-prev'].disabled,p===1);
   assert.equal(elements['source-next'].disabled,p===205);
 }
})().catch(e=>{process.stderr.write(String(e));process.exitCode=1});
"""
    result=subprocess.run(['node','-e',script],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_reading_paragraph_links_only_verified_sources_as_text_nodes():
    source = (ROOT/'web/app.js').read_text(encoding='utf-8')
    fn = source[source.index('function readingParagraph('):source.index('function renderResult(')]
    script = """
const assert=require('node:assert/strict');
let pages=[];
function openSource(page){ pages.push(page); }
function node(tag,text,cls){
  return {tag,text,cls,children:[],append(x){this.children.push(x)},setAttribute(){}};
}
""" + fn + """
const refs=['R001','R005'].map((id,i)=>({id,title:id,sources:[{pdf_page:[48,18][i]}]}));
const p=readingParagraph('测试【R001、R005】及［Ｒ００５］[R999]<img>','answer',refs);
const buttons=p.children.filter(x=>x.tag==='button');
assert.equal(buttons.length,3);
buttons.forEach(b=>b.onclick());
assert.deepEqual(pages,[48,18,18]);
assert(p.children.includes('[R999]'));
assert(p.children.includes('<img>'));
assert.equal(readingParagraph('[R001]','',[]).children.join(''),'[R001]');
"""
    subprocess.run(['node','-e',script], check=True, capture_output=True, text=True)
