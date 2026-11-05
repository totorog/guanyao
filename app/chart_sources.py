"""Display-only original-PDF citations; never change chart facts or AI evidence."""
import json
from functools import lru_cache
from pathlib import Path

from .runtime import resource_root
ROOT = resource_root()
TABLE = json.loads((ROOT / 'knowledge/64卦原图对照.json').read_text(encoding='utf-8'))
TABLE_BY_NAME = {h['name']: h for h in TABLE['hexagrams']}
CASES = json.loads((ROOT / 'knowledge/search_cases.json').read_text(encoding='utf-8'))['printed_charts']
HEADERS = sorted((c['chart']['header_source']['pdf_page'], c['chart']['header_source']['line_no']) for c in CASES)
SOURCE_VERSION = 'zsby-chart-quotes-v1'


@lru_cache(maxsize=205)
def page_lines(page):
    return tuple((ROOT / f'source/text/page-{page:03d}.txt').read_text(encoding='utf-8').splitlines())


def table_quote(name, roles):
    h = TABLE_BY_NAME[name]
    rows = h['rows_bottom_up']
    row_pages = sorted({r['pdf_page'] for r in rows})
    titles = [dict(pdf_page=p, book_page=p-1, line_no=i, text=line)
              for p in range(9, 13) for i, line in enumerate(page_lines(p), 1)
              if name in line.split() and len(line.split()) == 4
              and all(word in TABLE_BY_NAME for word in line.split())]
    title_pages = sorted({s['pdf_page'] for s in titles})
    pages = sorted(set(row_pages) | set(title_pages))
    corrections = []
    for position, (printed, checked) in enumerate(zip(rows, h['checked_rows_bottom_up']), 1):
        original = ''.join(printed[k] for k in ('relative', 'branch', 'element'))
        adopted = ''.join(checked[k] for k in ('relative', 'branch', 'element'))
        if original != adopted:
            corrections.append(dict(position=position, printed=original, checked=adopted))
    return dict(id='H-' + name, name=name, roles=roles, palace=h['palace'],
                sources=[dict(pdf_page=p, book_page=p-1) for p in pages],
                title_sources=titles, row_pdf_pages=row_pages,
                raw_text='\n'.join(r['raw'].rstrip() for r in reversed(rows)),
                row_order='上爻到初爻', editorial_notes=h['editorial_notes'], corrections=corrections,
                scope='八卦全图中的原印卦图；六亲按该图自身所属宫列出。')


def case_excerpt(card):
    """Quote a located page segment, without relabelling all nearby prose as a verdict."""
    start = card['chart']['header_source']
    loc = (start['pdf_page'], start['line_no'])
    following = next((h for h in HEADERS if h > loc), (202, 1))
    segments = []
    for page in range(loc[0], min(following[0], loc[0] + 2, 201) + 1):
        lines = page_lines(page)
        first = loc[1] - 1 if page == loc[0] else 0
        last = following[1] - 1 if page == following[0] else len(lines)
        # An independently printed date begins the next question.
        stop = next((i for i in range(first + 1, last) if '干支：' in lines[i]), last)
        selected = []
        for i in range(first, stop):
            # Keep whole original lines and a precise location, within a compact UI excerpt.
            if selected and sum(len(t)+1 for t in selected) + len(lines[i]) > 1500:
                break
            selected.append(lines[i])
        if selected:
            segments.append(dict(pdf_page=page, book_page=page-1, first_line=first+1,
                                 last_line=first+len(selected), text='\n'.join(selected),
                                 truncated=first+len(selected) < last))
        if stop < last or (selected and first+len(selected) < stop):
            break
    return segments


def preceding_excerpt(card):
    """Located nearby prose, including an explicit preceding-page citation."""
    start = card['chart']['header_source']
    collected, used, stopped = [], 0, False
    for page in range(start['pdf_page'], max(1, start['pdf_page']-1)-1, -1):
        lines = page_lines(page)
        last = start['line_no']-2 if page == start['pdf_page'] else len(lines)-1
        for i in range(last, -1, -1):
            if len(collected) >= 25 or (collected and used+len(lines[i])+1 > 800):
                stopped = True
                break
            collected.append((page, i+1, lines[i]));used += len(lines[i])+1
        if stopped:
            break
    ordered = list(reversed(collected))
    segments = []
    for page in sorted({r[0] for r in ordered}):
        group = [r for r in ordered if r[0] == page]
        segments.append(dict(pdf_page=page, book_page=page-1, first_line=group[0][1],
                             last_line=group[-1][1], text='\n'.join(r[2] for r in group)))
    return segments


def for_chart(chart):
    base, changed = chart['base']['name'], chart['changed']['name']
    tables = [table_quote(base, ['本卦', '变卦'] if base == changed else ['本卦'])]
    if base != changed:
        tables.append(table_quote(changed, ['变卦']))
    values = [r['value'] for r in chart['lines']]
    matching = [c for c in CASES if c['chart']['lines'] == values]
    calendar = chart['calendar']
    page = chart['use_context']['category']['pdf_page']
    def rank(card):
        cal = card['chart']['calendar']
        known = bool(cal['month_branch'] and cal['day_ganzhi'])
        same = known and all(cal[k] == calendar[k] for k in ('month_branch', 'day_ganzhi'))
        return (not same, abs(card['chart']['header_source']['pdf_page'] - page), card['id'])
    examples = []
    for card in sorted(matching, key=rank)[:3]:
        segments = case_excerpt(card)
        context = preceding_excerpt(card)
        cal = card['chart']['calendar']
        same = bool(cal['month_branch'] and cal['day_ganzhi']) and all(cal[k] == calendar[k] for k in ('month_branch', 'day_ganzhi'))
        followups = [dict(id=c['id'], title=c['title'], sources=c['sources'],
                          note='原文明确承接本例日期的后续占卦，卦象另列，不能视为本次同盘。')
                     for c in CASES if c['chart']['calendar'].get('inherited_from') == card['id']]
        examples.append(dict(id=card['id'], title=card['title'], match='六爻阴阳与动爻完全相同',
                             lines=card['chart']['lines'], calendar=cal, same_month_day=same,
                             context_before='\n'.join(s['text'] for s in context), context_excerpts=context,
                             excerpts=segments,
                             sources=[dict(pdf_page=p, book_page=p-1) for p in sorted({s['pdf_page'] for s in segments+context}
                                      | ({cal['source']['pdf_page']} if cal.get('source') else set()))],
                             followups=followups,
                             scope='同盘书例的原页节选，可能含后续评注；原占事与日月另列，不据同盘照搬断语。'))
    return dict(version=SOURCE_VERSION, book='用户提供的《增删卜易》PDF', display_only=True,
                tables=tables, exact_case_count=len(matching), examples=examples,
                note='原图用于核对卦形、纳甲与世应。当前变爻六亲仍按本卦宫确定；原书同盘卦例须结合各自占事、日月与用神阅读。',
                no_match_message='原书未检出六爻阴阳与动爻均完全相同的书例；上方原图仍可核对本卦和变卦。' if not matching else '')


def attach(record):
    """Enrich a response/export without rewriting historical records or AI text."""
    result = dict(record)
    result['chart_sources'] = for_chart(record['chart'])
    return result
