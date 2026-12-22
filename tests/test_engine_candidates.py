"""Regression cases for conditional chart facts and category-specific input."""
import pytest

from app.engine import calculate
from app.knowledge import retrieve


def test_month_supplies_third_branch_for_one_explicit_and_one_possible_dark_move():
    # PDF 33, 三合。一爻明动，一爻暗动，亦作两爻动。以下为构造的复例。
    data = dict(lines=[7, 7, 7, 7, 8, 9], month_branch="丑", day_ganzhi="丁卯")
    chart = calculate(data)
    assert chart["base"]["name"] == "火天大有"
    assert chart["moving_positions"] == [6]
    assert chart["lines"][3]["day_clash_status"].startswith("暗动候选")
    assert not chart["lines"][3]["change"]["effective"]
    candidate, = chart["triple_candidates"]
    assert candidate["group"] == "巳酉丑"
    assert candidate["kind"] == "两动日月补局候选"
    assert candidate["positions"] == [4, 6]
    assert candidate["supplement"] == {"branch": "丑", "by": "月建"}
    assert "暗动" in candidate["candidate_note"]
    assert "R019" in retrieve(data, chart)["mandatory_rule_ids"]


def test_day_clash_without_support_is_not_counted_as_dark_move():
    data = dict(input_mode="hexagram", hexagram="乾为天", moving=[2],
                month_branch="戌", day_ganzhi="甲子")
    chart = calculate(data)
    assert chart["lines"][3]["day_clash_status"].startswith("日破候选")
    assert not chart["triple_candidates"]
    assert "R019" not in retrieve(data, chart)["mandatory_rule_ids"]


def test_dark_move_without_the_missing_branch_does_not_complete_the_group():
    chart = calculate(dict(lines=[7, 7, 7, 7, 8, 9], month_branch="申", day_ganzhi="丁卯"))
    assert chart["lines"][3]["day_clash_status"].startswith("暗动候选")
    assert not chart["triple_candidates"]


def test_supplied_branch_does_not_cancel_void_condition():
    chart = calculate(dict(input_mode="hexagram", hexagram="天风姤", moving=[6],
                           month_branch="寅", day_ganzhi="甲子"))
    candidate, = chart["triple_candidates"]
    assert candidate["group"] == "寅午戌"
    assert chart["lines"][5]["void"]
    assert candidate["pending"] == [6]


def test_illness_phase_only_enters_illness_context():
    data = dict(lines=[7, 7, 7, 7, 8, 9], relationship="自己", illness_phase="久病")
    money = calculate(dict(data, category="money"))
    assert money["use_context"]["contextual_roles"]["illness_phase"] is None
    illness = calculate(dict(data, category="illness"))
    assert illness["use_context"]["contextual_roles"]["illness_phase"] == "久病"


def test_old_pending_chart_keeps_blank_placeholders_but_not_unrelated_study_purpose():
    data = dict(lines=[7, 7, 7, 7, 8, 9], category="money", illness_phase="", study_purpose="")
    roles = calculate(data)["use_context"]["contextual_roles"]
    assert roles["illness_phase"] == roles["study_purpose"] == ""
    assert calculate(dict(data, study_purpose="儒学"))["use_context"]["contextual_roles"]["study_purpose"] is None


def travel_context(question, use_relative=""):
    data = dict(lines=[7, 7, 7, 7, 8, 9], category="travel",
                question=question, use_relative=use_relative,
                month_branch="丑", day_ganzhi="丁卯")
    return calculate(data)["use_context"]


@pytest.mark.parametrize("question", ["舟行风阻，何日得顺风？", "走水路明日有顺风吗？", "乘船何时能遇顺风？"])
def test_travel_asking_for_sailing_wind_references_specific_rule(question):
    context = travel_context(question)
    assert context["use_relative"] == "子孙"
    assert "顺风" in context["reason"]
    assert "R058" in context["rule_ids"]
    assert context["source_references"] == [{"pdf_page": 170, "book_page": 169, "chapter": "舟行"}]
    assert not context["missing"]


@pytest.mark.parametrize("question", [
    "自驾能一路顺风吗？", "乘船能否一路顺风？", "乘船何时到？", "何时有顺风？",
    "搭顺风车去坐船，能否赶上？", "去舟山能遇顺风吗？", "乘船只问平安，不问顺风。",
])
def test_generic_travel_does_not_select_sailing_wind(question):
    context = travel_context(question)
    assert context["use_relative"] == "世"
    assert not context["source_references"]


@pytest.mark.parametrize("choice", ["子孙", "兄弟", "世"])
def test_sailing_wind_respects_manual_choice_and_flags_only_conflicts(choice):
    context = travel_context("乘船何日得顺风？", choice)
    assert context["use_relative"] == choice
    assert "用户明确指定" in context["reason"]
    assert bool(context["notices"]) == (choice != "子孙")
    assert "R058" in context["rule_ids"]
