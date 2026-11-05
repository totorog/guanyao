"""Reindex curated JSON and all printed charts without re-extracting sources.

Use after diagram extraction / rule curation. Keep date-block contexts and
individual printed charts separate; never invent a calendar for a recast.
"""
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    return json.loads((ROOT / 'knowledge' / name).read_text(encoding='utf-8'))


def main_context(context):
    """Keep immutable date-block raw data, but exclude appendix from consumers."""
    if all(p <= 201 for p in context['pdf_pages']):
        return context['raw_text']
    parts = []
    for page in (p for p in context['pdf_pages'] if p <= 201):
        lines = (ROOT / f'source/text/page-{page:03d}.txt').read_text(encoding='utf-8').splitlines()
        if page == context['pdf_pages'][0]:
            first = next(i for i, line in enumerate(lines) if line.strip() == context['date_line'])
            lines = lines[first:]
        parts.append('\n'.join(lines))
    return '\n'.join(parts)


def printed_excerpt(chart, charts):
    start = chart['header_source']
    loc = (start['pdf_page'], start['line_no'])
    following = sorted((c['header_source']['pdf_page'], c['header_source']['line_no'])
                       for c in charts if (c['header_source']['pdf_page'], c['header_source']['line_no']) > loc)
    stop = following[0] if following else (min(202, loc[0] + 3), 1)
    parts, used_pages = [], []
    for page in range(loc[0], min(stop[0], loc[0] + 2, 201) + 1):
        lines = (ROOT / f'source/text/page-{page:03d}.txt').read_text(encoding='utf-8').splitlines()
        first = loc[1] - 1 if page == loc[0] else 0
        last = stop[1] - 1 if page == stop[0] else len(lines)
        # A following independent date starts the next question, not this case.
        found_date = False
        for i in range(first, last):
            if i > first and '干支：' in lines[i]:
                last = i
                found_date = True
                break
        if last > first:
            parts.append(f'【PDF {page}】\n' + '\n'.join(lines[first:last]))
            used_pages.append(page)
        if found_date:
            break
    return '\n'.join(parts)[:4200], used_pages


def make_cards():
    contexts = load('cases.json')
    charts = load('secondary_cases.json')['charts']
    dates = {c['id']: c for c in contexts}
    cards = []
    provenance_labels = {'explicit_printed_date': '原文明列日期',
                         'explicit_same_day_or_repeat': '原文明示同日或再占，日期承接并标来源',
                         'hypothetical_no_calendar': '教学假设盘，无实际起卦日期',
                         'no_clear_date': '原文不能明确承接日期'}
    for ch in charts:
        linked = ch['original_case_ids']
        cal = ch['calendar']
        date_note = provenance_labels.get(cal['provenance'], cal['provenance'])
        if linked:
            context = dates[linked[0]]
            source_text = main_context(context)[:4200]
            excerpt_pages = [p for p in context['pdf_pages'] if p <= 201]
        else:
            source_text, excerpt_pages = printed_excerpt(ch, charts)
        missing = [k for k, v in ch['missing_fields'].items() if v]
        conditions = (f"月建：{cal['month_branch'] or '缺项'}；日干支：{cal['day_ganzhi'] or '缺项'}。"
                      f"{date_note}。六爻初到上：{ch['lines']}。")
        if cal.get('inherited_from'):
            conditions += f" 日期承接 {cal['inherited_from']}，原文：{cal['source']['text']}。"
        cards.append(dict(id=ch['id'], title=' → '.join(ch['labels']) + ' · 印刷卦盘',
                          kind='case', role='adopted', automation='原盘已知项可计算，断语需结合语境',
                          rule=source_text, conditions=conditions,
                          exceptions='原文上下文可能含下一段评注，须回查原页；不把教学假设当实际占验。'
                                     + (' 缺项保留：' + '、'.join(missing) + '。' if missing else ''),
                          sources=[dict(pdf_page=p, book_page=p-1) for p in sorted(set(ch['pdf_pages'] + excerpt_pages))],
                          related_cases=linked, chart=ch, context_before=ch['context_before'][-1000:],
                          tags=ch['labels'], raw_text=source_text))
    chart_links = {c['id']: [] for c in contexts}
    for ch in charts:
        for identifier in ch['original_case_ids']:
            chart_links[identifier].append(ch['id'])
    date_cards = []
    for c in contexts:
        date_cards.append(dict(id=c['id'], title=' → '.join(c['hexagram_labels']) + ' · 卦例日期语境',
                               kind='case', role='adopted', automation='原文语境与首盘资料', rule=main_context(c),
                               conditions=c['date_line'], exceptions=c['context_note'] + ' 附录只由独立附录条目提供。',
                               sources=[dict(pdf_page=p, book_page=p-1) for p in c['pdf_pages'] if p <= 201],
                               related_cases=chart_links[c['id']], context=c))
    return cards, date_cards


def sync():
    bundle = load('entries.json')
    printed, contexts = make_cards()
    target = ROOT / 'knowledge/search_cases.json'
    target.write_text(json.dumps(dict(version=bundle['version'], printed_charts=printed,
                                     date_contexts=contexts), ensure_ascii=False, indent=2), encoding='utf-8')
    con = sqlite3.connect(ROOT / 'knowledge/knowledge.sqlite3')
    with con:
        con.executescript('''
        DROP TABLE IF EXISTS entries; DROP TABLE IF EXISTS entries_fts;
        DROP TABLE IF EXISTS cases; DROP TABLE IF EXISTS cases_fts;
        DROP TABLE IF EXISTS printed_charts; DROP TABLE IF EXISTS charts_fts;
        CREATE TABLE entries(id TEXT PRIMARY KEY,title TEXT,role TEXT,kind TEXT,data TEXT);
        CREATE VIRTUAL TABLE entries_fts USING fts5(id UNINDEXED,title,body,tokenize="trigram");
        CREATE TABLE cases(id TEXT PRIMARY KEY,data TEXT);
        CREATE VIRTUAL TABLE cases_fts USING fts5(id UNINDEXED,body,tokenize="trigram");
        CREATE TABLE printed_charts(id TEXT PRIMARY KEY,title TEXT,data TEXT);
        CREATE VIRTUAL TABLE charts_fts USING fts5(id UNINDEXED,title,body,tokenize="trigram");
        ''')
        for r in bundle['cards']:
            raw = json.dumps(r, ensure_ascii=False)
            con.execute('INSERT INTO entries VALUES(?,?,?,?,?)', (r['id'], r['title'], r['role'], r['kind'], raw))
            con.execute('INSERT INTO entries_fts VALUES(?,?,?)', (r['id'], r['title'], ' '.join([r['rule'], r['conditions'], r['exceptions'], *r['tags']])))
        # Date contexts retain the original full object including extracted diagram.
        for c in load('cases.json'):
            con.execute('INSERT INTO cases VALUES(?,?)', (c['id'], json.dumps(c, ensure_ascii=False)))
            con.execute('INSERT INTO cases_fts VALUES(?,?)', (c['id'], c['raw_text']))
        for c in printed:
            con.execute('INSERT INTO printed_charts VALUES(?,?,?)', (c['id'], c['title'], json.dumps(c, ensure_ascii=False)))
            con.execute('INSERT INTO charts_fts VALUES(?,?,?)', (c['id'], c['title'], c['rule'] + '\n' + c['context_before'] + '\n' + c['conditions']))
    con.close()
    report = dict(version=bundle['version'], checked_at=datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),
                  rules=sum(c['kind']=='rule' for c in bundle['cards']),
                  chapters=sum(c['kind']=='chapter' for c in bundle['cards']),
                  date_contexts=len(contexts), printed_charts=len(printed),
                  source_diagrams_preserved=True)
    (ROOT / 'output').mkdir(exist_ok=True)
    (ROOT / 'output/知识库索引同步.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    stage_path = ROOT / 'output/第一阶段交付.json'
    if stage_path.exists():
        stage = json.loads(stage_path.read_text(encoding='utf-8'))
        stage.update(rules=report['rules'], chapters=report['chapters'], printed_charts=len(printed),
                     appendix_separate=True, case_contexts=len(contexts))
        stage_path.write_text(json.dumps(stage, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    sync()
