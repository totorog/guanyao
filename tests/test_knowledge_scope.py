"""Public knowledge search must respect the selected collection."""
import pytest

from app.knowledge import search


def test_open_library_leads_with_main_rules():
    cards = search('', scope='all', limit=6)
    assert cards[0]['id'] == 'R001'
    assert any(c['kind'] == 'case' for c in cards)
    assert search('', scope='appendix')[0]['role'] == 'appendix'


@pytest.mark.parametrize(('identifier', 'allowed'), [
    ('A001', {'all', 'appendix'}),
    ('C145', {'all', 'appendix'}),
    ('R001', {'all', 'main'}),
    ('R022', {'all', 'main', 'rejected'}),
    ('P0005', {'all', 'cases'}),
    ('D0051', {'all', 'cases'}),
    ('E0001', {'all', 'cases'}),
])
def test_exact_id_obeys_scope(identifier, allowed):
    for scope in ('all', 'main', 'appendix', 'rejected', 'cases'):
        expected = [identifier] if scope in allowed else []
        assert [card['id'] for card in search(identifier, scope)] == expected
        assert [card['id'] for card in search(f' {identifier.lower()} ', scope)] == expected


def test_all_finds_hexagrams_and_date_contexts():
    diagrams = search('乾为天')
    assert diagrams and diagrams == search('乾为天', 'cases')
    assert all(card['kind'] == 'case' for card in diagrams)
    assert search('卦例日期语境')[0]['id'] == 'E0001'
    # The last raw date block contains appendix text. The search cards end earlier.
    assert search('系辞', 'appendix')
    assert not search('系辞', 'cases')


def test_all_preserves_both_rankings_under_one_limit():
    mixed = search('月破', limit=5)
    assert len(mixed) == len({c['id'] for c in mixed}) == 5
    assert [c for c in mixed if c['kind'] == 'case'] == search('月破', 'cases', limit=2)
    assert [c for c in mixed if c['kind'] != 'case'] == search('月破', 'main', limit=3)
    assert len(search('乾为天', limit=3)) == 3
    assert not search('R001', limit=0)
    assert not search('%')
    with pytest.raises(ValueError, match='检索范围无效'):
        search('R001', 'invalid')
