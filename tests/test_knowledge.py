"""Check the final searchable source boundary and individual recast coverage."""
import json
import sqlite3
from app.knowledge import ROOT, CARDS, CASE_CARDS, PRINTED_CASES, search, retrieve
from app.engine import calculate


def test_final_indexes_preserve_diagrams_and_recasts():
    assert len(PRINTED_CASES) == 452
    assert len(CASE_CARDS) == 452 + 394
    con = sqlite3.connect(ROOT / 'knowledge/knowledge.sqlite3')
    try:
        assert con.execute('SELECT count(*) FROM printed_charts').fetchone()[0] == 452
        stored = json.loads(con.execute('SELECT data FROM cases WHERE id=?', ('E0001',)).fetchone()[0])
        original = json.loads((ROOT / 'knowledge/cases.json').read_text(encoding='utf-8'))[0]
        assert stored == original and stored['diagram']['lines'] == [7,7,7,9,7,7]
    finally:
        con.close()
    # P0005 was formerly hidden inside a date block. Its date inheritance is
    # explicit source data, not an inferred date assigned to every recast.
    c = CASE_CARDS['P0005']
    assert c['chart']['calendar']['provenance'] == 'explicit_same_day_or_repeat'
    assert c['chart']['calendar']['inherited_from'] == 'P0004'
    assert '再占' in c['chart']['calendar']['source']['text']


def test_literal_short_chinese_search_and_id_lookup():
    assert search('月破', 'main')
    assert search('乾为天', 'cases')
    for identifier in ('E0001', 'P0005', 'D0051'):
        assert search(identifier, 'cases')[0] == CASE_CARDS[identifier]
    assert search('R071')[0] == CARDS['R071']


def test_default_body_consumers_never_include_appendix():
    assert all(s['pdf_page'] <= 201 for c in CARDS.values() if c['role'] != 'appendix' for s in c['sources'])
    assert all(s['pdf_page'] <= 201 for c in CASE_CARDS.values() for s in c['sources'])
    # The immutable raw E0394 date block extends into the appendix. The
    # consumer card is intentionally bounded to the main text instead.
    assert '戒例' not in CASE_CARDS['E0394']['rule']
    assert '系辞' not in CASE_CARDS['E0394']['rule']
    assert '新亡附葬祖墓' in CARDS['C144']['title']
    assert '附录《杂说附》开始' not in CARDS['C144']['rule']


def test_retrieval_combines_use_conditions_category_and_individual_examples():
    d = dict(lines=[7,7,7,7,7,9], category='money', question='求财', month_branch='寅', day_ganzhi='甲子')
    evidence = retrieve(d, calculate(d))
    assert evidence['examples'] and all(e['id'] in CASE_CARDS for e in evidence['examples'])
    assert all(e['id'].startswith(('P','D')) for e in evidence['examples'])
    assert {'R050','R051','R053','R017','R030'}.issubset({r['id'] for r in evidence['rules']})
    assert all(s['pdf_page'] <= 201 for e in evidence['examples'] for s in e['sources'])


def test_proxy_father_career_retrieves_its_specific_rule_and_source():
    d=dict(lines=[7]*6, category='career', relationship='父母', question='父亲起用', month_branch='卯', day_ganzhi='壬辰')
    ch=calculate(d);ev=retrieve(d,ch)
    assert ch['use_context']['use_relative']=='父母'
    assert {'R071','C080'}.issubset(ev['mandatory_rule_ids'])
    assert ev['source_excerpts'][0]['pdf_page']==152
    assert any(152 in [s['pdf_page'] for s in e['sources']] for e in ev['examples'])
