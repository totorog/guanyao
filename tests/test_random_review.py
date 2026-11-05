"""Regression facts found through actual PDF review of a frozen random draw."""
import json
import random
from pathlib import Path
import pytest
from app.engine import calculate,BRANCHES,SEXAGENARY
from app.knowledge import retrieve

ROOT=Path(__file__).resolve().parents[1]
SAMPLES=json.loads((ROOT/'tests/fixtures/random-samples.json').read_text(encoding='utf-8'))
BY_ID={s['id']:s for s in SAMPLES['samples']}

def test_coin_draw_replays_without_postselection():
    rng=random.Random(int(SAMPLES['generation']['seed']))
    for s in SAMPLES['samples']:
        coins=[[rng.randrange(2) for _ in range(3)] for _ in range(6)]
        assert coins==s['coins_bottom_up']
        assert [6+sum(c) for c in coins]==s['input']['lines']
        assert rng.choice(BRANCHES)==s['input']['month_branch']
        assert rng.choice(SEXAGENARY)==s['input']['day_ganzhi']
    assert SAMPLES['generation']['redraw_or_selection'] is False

@pytest.mark.parametrize('identifier',['RD04','RD10','RD12'])
def test_month_and_changed_calendar_combinations_retrieve_pdf31_conditions(identifier):
    s=BY_ID[identifier];ch=calculate(s['input']);ev=retrieve(s['input'],ch)
    assert 'R018' in ev['mandatory_rule_ids']

@pytest.mark.parametrize('identifier,target,source,branch',[('RD01',3,1,'未'),('RD07',3,1,'未'),('RD07',6,1,'未'),('RD12',1,3,'辰'),('RD12',5,3,'辰')])
def test_cross_line_dynamic_tomb_facts_match_pdf47(identifier,target,source,branch):
    c=calculate(BY_ID[identifier]['input'])
    facts=c['lines'][target-1]['dynamic_life_candidates']
    assert any(f['source']==source and f['branch']==branch and f['life']=='墓' and f['conditional'] for f in facts)

def test_hidden_month_day_and_void_match_teacher_example_conditions():
    c=calculate(BY_ID['RD06']['input']);father=next(h for h in c['hidden'] if h['relative']=='父母');child=next(h for h in c['hidden'] if h['relative']=='子孙')
    assert father['branch']=='午' and father['void'] and father['month_relation']['same']
    assert child['branch']=='申' and child['day_life']=='帝旺'
    assert father['release_note'] and '不表示已经出伏' in father['release_note']

def test_six_clash_to_six_combine_source_exception_must_not_be_omitted():
    s=BY_ID['RD01'];ch=calculate(s['input']);ev=retrieve(s['input'],ch)
    assert ch['pattern']['base_six_clash'] and ch['pattern']['changed_six_combine']
    assert 'R072' in ev['mandatory_rule_ids']
    card=next(x for x in ev['rules'] if x['id']=='R072')
    assert card['role']=='disputed' and {31,32}=={x['pdf_page'] for x in card['sources']}
