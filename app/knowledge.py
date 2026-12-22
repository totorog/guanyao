import json
import sqlite3
from itertools import zip_longest
from pathlib import Path

from .runtime import resource_root
ROOT=resource_root()
BUNDLE=json.loads((ROOT/'knowledge/entries.json').read_text(encoding='utf-8'))
VERSION=BUNDLE['version']
CARDS={r['id']:r for r in BUNDLE['cards']}
CASE_BUNDLE=json.loads((ROOT/'knowledge/search_cases.json').read_text(encoding='utf-8'))
PRINTED_CASES=CASE_BUNDLE['printed_charts']
CASE_CARDS={r['id']:r for r in PRINTED_CASES+CASE_BUNDLE['date_contexts']}
CATEGORY_RULES={'general':['R001','R006'],'self':['R041','R042'],'money':['R050','R051','R053'],'business':['R050','R051','R052'],
 'career':['R046','R047','R048'],'resign':['R049'],'study':['R045','R046'],'marriage':['R055','R056'],
 'family':['R044'],'pregnancy':['R057'],'maternal':['R057'],'travel':['R058'],'traveler':['R059'],
 'weather':['R039','R040'],'avoid':['R043','R060'],'lawsuit':['R060'],'illness':['R061','R062','R063','R064'],
 'doctor':['R062','R065'],'home':['R066','R067'],'animal':['R068','R053'],'grave':['R069','R070'],'game':['R054']}

def _in_scope(card, scope):
    if scope == 'all':
        return True
    if card['kind'] == 'case':
        return scope == 'cases'
    if scope == 'main':
        return card['role'] != 'appendix'
    return card['role'] == scope


def _search_index(conn, q, scope, limit):
    if scope == 'cases':
        table, fts, order, cards = 'printed_charts', 'charts_fts', 'e.id', CASE_CARDS
        where = '1=1'
    else:
        table, fts, order, cards = 'entries', 'entries_fts', "CASE WHEN e.role='appendix' THEN 1 ELSE 0 END,e.kind DESC,e.id", CARDS
        where = {'all':'1=1', 'main':"e.role!='appendix'", 'appendix':"e.role='appendix'",
                 'rejected':"e.role='rejected'"}[scope]
    rows = []
    # Trigram MATCH needs three characters. Shorter terms use literal LIKE.
    if len(q) >= 3:
        quoted = '"' + q.replace('"', '""') + '"'
        rows = conn.execute(
            f'SELECT e.id FROM {table} e JOIN {fts} f ON e.id=f.id '
            f'WHERE {fts} MATCH ? AND {where} ORDER BY rank,e.id LIMIT ?', (quoted, limit)
        ).fetchall()
    if not rows:
        pattern = '%' + q.replace('!', '!!').replace('%', '!%').replace('_', '!_') + '%'
        rows = conn.execute(
            f"SELECT e.id FROM {table} e WHERE {where} AND "
            f"(e.title LIKE ? ESCAPE '!' OR e.data LIKE ? ESCAPE '!') ORDER BY {order} LIMIT ?",
            (pattern, pattern, limit)
        ).fetchall()
    results = [cards[identifier] for identifier, in rows]
    if scope == 'cases' and len(results) < limit:
        # Raw cases_fts extends into the appendix. Search only bounded date cards.
        for card in CASE_BUNDLE['date_contexts']:
            if q in card['title'] or q in card['rule']:
                results.append(card)
                if len(results) == limit:
                    break
    return results


def search(query='', scope='all', limit=30):
    if scope not in ('all', 'main', 'appendix', 'rejected', 'cases'):
        raise ValueError('检索范围无效。')
    if limit <= 0:
        return []
    q = query.strip()[:120]
    exact = CARDS.get(q.upper()) or CASE_CARDS.get(q.upper())
    if exact:
        return [exact] if _in_scope(exact, scope) else []
    conn = sqlite3.connect((ROOT/'knowledge/knowledge.sqlite3').as_uri()+'?mode=ro', uri=True)
    try:
        results = _search_index(conn, q, scope, limit)
        if scope != 'all':
            return results
        # The two FTS ranks are local to each index. Preserve both orderings.
        cases = _search_index(conn, q, 'cases', limit)
        return [card for pair in zip_longest(results, cases) for card in pair if card][:limit]
    finally:
        conn.close()

def retrieve(data,chart):
    ids=['R001','R005','R006','R007','R008','R010','R011','R012','R034']
    ids+=CATEGORY_RULES.get(data.get('category','general'),[])
    ids+=chart['use_context'].get('rule_ids',[])
    use=chart['use_context']['use_relative']
    if use in ('世','应'):ids+=['R037']
    if len(chart['use_context']['candidates'])>1:ids+=['R007']
    for r in chart['lines']:
        if r['void']:ids+=['R016','R017']
        if r['month_broken']:ids+=['R015']
        if r['day_clash_status']:ids+=['R014']
        if (r['month_relation'] and r['month_relation']['combine']) or (r['day_relation'] and r['day_relation']['combine']):ids+=['R018']
        if r['day_life'] in ('墓','绝'):ids+=['R023','R024']
        if r.get('month_life') in ('墓','绝') or any(x['life'] in ('墓','绝') for x in r.get('dynamic_life_candidates',[])):ids+=['R023','R024']
        if r['moving']:
            rel=r['change']['relation_to_owner'];ids+=['R028']
            if rel['progress']:ids+=['R027']
            if rel['combine']:ids+=['R018']
            if any(rel.get(k) and rel[k]['combine'] for k in ('month_relation','day_relation')):ids+=['R018']
            if rel['void']:ids+=['R017']
            if rel['month_broken']:ids+=['R015']
            if rel['life'] in ('墓','绝'):ids+=['R023','R024']
            if rel.get('changed_month_life') in ('墓','绝') or rel.get('changed_day_life') in ('墓','绝'):ids+=['R023','R024']
    if chart['hidden']:ids+=['R025','R026']
    for h in chart['hidden']:
        if h.get('void'):ids+=['R016','R017']
        if h.get('month_broken'):ids+=['R015']
        if any(h.get(k) and h[k]['combine'] for k in ('month_relation','day_relation')):ids+=['R018']
        if h.get('month_life') in ('墓','绝') or h.get('day_life') in ('墓','绝'):ids+=['R023','R024']
    if len(chart['moving_positions'])>1:ids+=['R009']
    if len(chart['moving_positions']) in (1,5):ids+=['R030']
    if any(r.get('day_relation',{}).get('combine') if r.get('day_relation') else False for r in chart['lines']):ids+=['R018']
    if chart['triple_candidates']:ids+=['R019']
    if any(chart['pattern'].values()):ids+=['R020']
    if chart['pattern']['base_six_clash'] and chart['pattern']['changed_six_combine']:ids+=['R072']
    if any(x['type']!='普通动变' for x in chart['trigram_changes']):ids+=['R029']
    ids=list(dict.fromkeys(ids))
    # Rule conditions and exceptions stay together even for rejected/disputed data.
    entries=[CARDS[x] for x in ids]
    base=chart['base']['name']
    specific_sources=chart['use_context'].get('source_references',[])
    cat_page=specific_sources[0]['pdf_page'] if specific_sources else chart['use_context']['category']['pdf_page']
    condition_words=[]
    if any(r['void'] for r in chart['lines']):condition_words.append('空')
    if any(r['month_broken'] for r in chart['lines']):condition_words.append('月破')
    if chart['hidden']:condition_words.append('伏')
    if chart['triple_candidates']:condition_words.append('三合')
    if len(chart['moving_positions'])>1:condition_words.append('同动')
    if any(r['day_clash_status'] for r in chart['lines']):condition_words.append('暗动')
    def relevance(c):
        text=c['raw_text']+c['context_before']
        distance=min(abs(s['pdf_page']-cat_page) for s in c['sources'])
        # Retrieval rank is not a divination score. Category, use and conditions
        # choose source examples; no numeric rank is sent as a judgement.
        match=8*(base in c['tags'])+3*bool(use and use in text)+sum(w in text for w in condition_words)
        specific_distance=abs(c['chart']['header_source']['pdf_page']-cat_page)
        specific_priority=0 if specific_sources and specific_distance<=1 else 1 if specific_sources else 0
        return (specific_priority, distance//8, -match, distance, c['id'])
    ranked=sorted(PRINTED_CASES,key=relevance)
    examples=[dict(id=c['id'],sources=c['sources'][:4],raw_text=c['raw_text'][:3800],
                   preceding_context=c['context_before'],calendar=c['chart']['calendar'],
                   original_case_ids=c['related_cases'],context_note=c['exceptions']) for c in ranked[:3]]
    excerpts=[]
    source_pages=list(dict.fromkeys([cat_page]+[s['pdf_page'] for s in specific_sources]
                     +[s['pdf_page'] for c in examples for s in c['sources']]
                     +sorted({s['pdf_page'] for r in entries for s in r['sources']})))
    for p in source_pages:
        if len(excerpts)>=6:break
        # Full original accessible in UI; bounded source excerpts are explicitly data.
        excerpts.append(dict(pdf_page=p,text=(ROOT/f'source/text/page-{p:03d}.txt').read_text(encoding='utf-8')[:1600]))
    mandatory=['R001','R005','R006','R012']+CATEGORY_RULES.get(data.get('category','general'),[])
    mandatory+=chart['use_context'].get('rule_ids',[])
    mandatory += [x for x in ('R014','R015','R017','R018','R019','R023','R024','R025','R026','R027','R029','R072') if x in ids]
    return dict(version=VERSION,rules=entries,examples=examples,source_excerpts=excerpts,
                mandatory_rule_ids=list(dict.fromkeys(mandatory)),appendix=[])
