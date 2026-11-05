"""Source-independent chart and conditional-rule regression tests."""
import json
from pathlib import Path

import pytest

from app.engine import PROGRESS, calculate, parse_values, resolve_calendar
from scripts.validate_charts import validate_64, validate_4096, validate_cases
from scripts.extract_secondary_charts import extract as extract_all_charts, validate as validate_all_charts, source_lines, parse_row

ROOT = Path(__file__).resolve().parents[1]
CASES = {x["id"]: x for x in json.loads((ROOT / "knowledge/cases.json").read_text(encoding='utf-8'))}


def book_case(identifier, **context):
    d = CASES[identifier]["diagram"]
    return calculate({"lines": d["lines"], "month_branch": d["month_branch"], "day_ganzhi": d["day_ganzhi"], **context})


def test_all_64_against_independent_printed_table():
    result = validate_64()
    assert result["total"] == 64
    assert not result["source_internal_checked_differences"], result["source_internal_checked_differences"]
    # Printer's original values remain different; no silent normalization.
    assert result["raw_print_differences"]


def test_all_4096_states_from_independent_64_table():
    result = validate_4096()
    assert result["total"] == 4096
    assert not result["differences"], result["differences"][:20]


def test_book_diagrams_and_missing_dates_remain_visible():
    result = validate_cases()
    assert result["total"] == 394
    assert not result["differences"], result["differences"]
    assert len(result["base_hexagrams_covered"]) == 64
    assert result["original_stem_rows_compared"] == 2352
    assert result["changed_printed_rows_compared"] > 1900
    assert len(result["retained_missing_fields"]) == 7
    for case in result["retained_missing_fields"]:
        if "month_branch" in case["missing_fields"]:
            actual = book_case(case["id"])
            assert actual["calendar"]["month_branch"] is None
            assert any("月建" in m for m in actual["use_context"]["missing"])


def test_all_secondary_and_unlabelled_demo_charts_against_printed_rows():
    index = extract_all_charts()
    result = validate_all_charts(index)
    assert result["total_complete_charts"] == 452
    assert result["existing_primary"] == 394
    assert result["additional_charts"] == 58
    assert result["changed_rows_compared"] == 2190
    assert result["incomplete_headers"] == []
    assert result["unlabelled_incomplete"] == []
    assert result["differences"] == [], result["differences"]
    # Every parseable row after the independent 八卦全图 is assigned to a chart.
    covered = {(r["pdf_page"], r["line_no"]) for c in index["charts"] for r in c["rows_bottom_up"]}
    assert all((l["pdf_page"], l["line_no"]) in covered for l in source_lines() if l["pdf_page"] >= 18 and parse_row(l))


def test_repeated_chart_calendar_inheritance_has_explicit_source():
    charts = {c["id"]: c for c in extract_all_charts()["charts"]}
    # PDF21 母再占“离之大有”；明确同一再占过程，保留触发句及来源。
    repeated = charts["P0005"]
    assert repeated["calendar"]["provenance"] == "explicit_same_day_or_repeat"
    assert "请伊母再占" in repeated["calendar"]["source"]["text"]
    assert repeated["calendar"]["inherited_from"] == "P0004"
    assert (repeated["calendar"]["month_branch"], repeated["calendar"]["day_ganzhi"]) == ("丑", "戊子")
    # PDF97 再占艮之谦，前文“必雨于己酉日”是应期，不是新起卦日。
    timing = charts["P0204"]
    assert timing["calendar"]["provenance"] == "explicit_same_day_or_repeat"
    assert timing["calendar"]["day_ganzhi"] != "己酉"
    for chart in charts.values():
        if chart["calendar"]["provenance"] in ("not_explicit_missing", "hypothetical_no_calendar"):
            assert chart["calendar"]["month_branch"] is None
            assert chart["calendar"]["day_ganzhi"] is None
            assert chart["missing_fields"]["day_ganzhi"]


@pytest.mark.parametrize("day,expected", [("甲子", ["戌", "亥"]), ("甲戌", ["申", "酉"]), ("甲申", ["午", "未"]), ("甲午", ["辰", "巳"]), ("甲辰", ["寅", "卯"]), ("甲寅", ["子", "丑"]), ("戊申", ["寅", "卯"])])
def test_xunkong_source_table(day, expected):
    assert resolve_calendar({"day_ganzhi": day})["void_branches"] == expected


def test_book_void_progress_and_changed_month_break_are_not_deleted():
    # PDF55: 酉月庚戌 屯之节。寅木动、卯木空破仍有条件可进。
    chart = book_case("E0071", question="问子嗣", category="family", relationship="子女")
    row = chart["lines"][1]
    assert row["moving"] and row["void"]
    assert (row["branch"], row["change"]["branch"]) == ("寅", "卯")
    assert row["change"]["effective"]
    assert row["change"]["relation_to_owner"]["progress"] == "进神"
    assert row["change"]["relation_to_owner"]["void"]
    assert row["change"]["relation_to_owner"]["month_broken"]


def test_book_month_break_keeps_no_root_warning_conditions():
    # PDF20: 巳月乙未 大过之鼎。亥世月破，日土克。
    chart = book_case("E0003")
    row = chart["lines"][3]
    assert row["shi"] and row["branch"] == "亥"
    assert row["month_broken"]
    assert row["day_relation"]["element"] == "克"
    assert chart["moving_positions"] == [5, 6]


def test_book_an_dong_and_own_change_combine():
    # PDF19: 辰月戊申 乾之小畜，寅木静日冲，午火动化未合。
    chart = book_case("E0001", category="family", relationship="父母", question="问父病")
    assert chart["lines"][1]["day_clash_status"].startswith("暗动候选")
    assert chart["lines"][3]["change"]["relation_to_owner"]["combine"]
    assert chart["lines"][3]["change"]["branch"] == "未"
    # 父母辰戌两现必须保留，综合时再说明取旺者，不能空破过滤。
    assert chart["use_context"]["candidates"] == [3, 6]
    assert set(i["source"] for i in chart["interactions"]) == {2, 4}


def test_ri_po_candidate_is_not_a_moving_interaction_source():
    chart = calculate({"input_mode": "hexagram", "hexagram": "乾为天", "moving": [], "month_branch": "酉", "day_ganzhi": "甲申"})
    assert chart["lines"][1]["day_clash_status"].startswith("日破候选")
    assert not any(i["source"] == 2 for i in chart["interactions"])


def test_back_generation_and_back_control_book_examples():
    # PDF21: 复之震，丑兄变午回生；同人之旅初卯变辰不横克申金。
    generated = book_case("E0005")["lines"][3]
    assert (generated["branch"], generated["change"]["branch"]) == ("丑", "午")
    assert generated["change"]["relation_to_owner"]["element"] == "生"
    controlled = book_case("E0004")["lines"][0]
    assert (controlled["branch"], controlled["change"]["branch"]) == ("卯", "辰")
    assert controlled["change"]["relation_to_owner"]["element"] == "被克"
    assert controlled["change"]["effective"]
    assert all(i["relation"] for i in book_case("E0004")["interactions"])


def test_original_palace_transformed_relative_not_changed_palace():
    # PDF19 乾（金）之小畜（木）：变卦上爻卯为妻财，非兄弟。
    chart = book_case("E0001")
    assert chart["base"]["palace"] == "乾"
    assert chart["changed"]["palace"] == "巽"
    assert chart["lines"][5]["change"]["relative"] == "妻财"
    assert not chart["lines"][5]["change"]["effective"]


def test_hidden_god_stays_at_original_pure_palace_position():
    # PDF51 贲卦午火父母伏于二爻丑下，申金子孙伏三爻。
    chart = book_case("E0063", category="family", relationship="父母", question="问文书")
    hidden = {r["relative"]: r for r in chart["hidden"]}
    assert (hidden["父母"]["position"], hidden["父母"]["branch"], hidden["父母"]["fly"]["branch"]) == (2, "午", "丑")
    assert (hidden["子孙"]["position"], hidden["子孙"]["branch"]) == (3, "申")
    assert chart["use_context"]["candidates"] == []
    assert chart["use_context"]["hidden_candidates"][0]["position"] == 2


def test_source_seven_progress_pairs_no_earth_cycle_wrap():
    # PDF54 明文七组，并无戌化丑一项。
    assert PROGRESS == {("亥", "子"), ("寅", "卯"), ("巳", "午"), ("申", "酉"), ("丑", "辰"), ("辰", "未"), ("未", "戌")}
    assert book_case("E0070")["lines"][4]["change"]["relation_to_owner"]["progress"] == "进神"
    assert book_case("E0077")["lines"][4]["change"]["relation_to_owner"]["progress"] == "退神"


def test_fan_yin_is_branch_clash_and_fu_yin_same_branch():
    # 巽内丑亥酉化坤内未巳卯，三支相冲；不是六个阴阳全反。
    reversed_inner = calculate({"input_mode": "hexagram", "hexagram": "天风姤", "moving": [2, 3]})
    assert reversed_inner["changed"]["name"] == "天地否"
    assert reversed_inner["trigram_changes"] == [{"side": "内卦", "type": "反吟", "rule_ids": ["R029"]}]
    # 乾内子寅辰化震内子寅辰，纳支相同但纳干不同，属伏吟。
    repeated_inner = calculate({"input_mode": "hexagram", "hexagram": "乾为天", "moving": [2, 3]})
    assert repeated_inner["changed"]["name"] == "天雷无妄"
    assert repeated_inner["trigram_changes"] == [{"side": "内卦", "type": "伏吟", "rule_ids": ["R029"]}]
    bit_reversal = calculate({"input_mode": "hexagram", "hexagram": "乾为天", "moving": [1, 2, 3, 4, 5, 6]})
    assert bit_reversal["changed"]["name"] == "坤为地"
    assert all(g["type"] == "普通动变" for g in bit_reversal["trigram_changes"])


def test_liu_shen_follow_day_stem_and_bottom_up_order():
    chart = calculate({"input_mode": "hexagram", "hexagram": "乾为天", "moving": [], "day_ganzhi": "甲子"})
    assert [r["spirit"] for r in chart["lines"]] == ["青龙", "朱雀", "勾陈", "螣蛇", "白虎", "玄武"]
    seventh_day = calculate({"input_mode": "hexagram", "hexagram": "乾为天", "moving": [], "day_ganzhi": "庚午"})
    assert [r["spirit"] for r in seventh_day["lines"]] == ["白虎", "玄武", "青龙", "朱雀", "勾陈", "螣蛇"]


def test_multimoving_inner_outer_triples_and_void_wait():
    # PDF33–34 离之坤，内木外金，以指定初三/四六动变成局。
    chart = book_case("E0030")
    assert chart["moving_positions"] == [1, 3, 4, 6]
    candidates = {(g["group"], tuple(g.get("positions", [])), g["kind"]) for g in chart["triple_candidates"]}
    assert ("亥卯未", (1, 3), "初三或四六动变候选，须核对空破") in candidates
    assert ("巳酉丑", (4, 6), "初三或四六动变候选，须核对空破") in candidates
    # 原局丑旬空候实：不能把候选直接表述为无条件已成。
    assert any(g.get("pending") for g in chart["triple_candidates"])


def test_book_triple_static_branch_wait_and_month_supply_are_distinct():
    # PDF34乾之需：静寅还须待寅日；下一例寅月乾之小畜借月建补寅。
    waiting = book_case("E0031")
    fire_wait = next(g for g in waiting["triple_candidates"] if g["group"] == "寅午戌")
    assert [(p["position"], p["branch"]) for p in fire_wait["static_trigger_pending"]] == [(2, "寅")]
    assert fire_wait["static_trigger_supplied"] == []
    supplied = book_case("E0032")
    fire_supplied = next(g for g in supplied["triple_candidates"] if g["group"] == "寅午戌")
    assert fire_supplied["static_trigger_pending"] == []
    assert fire_supplied["static_trigger_supplied"] == [{"position": 2, "branch": "寅", "by": "月建"}]
    assert "不能据候选直接断已成局" in fire_supplied["candidate_note"]


def test_static_three_branches_do_not_automatically_form_triple():
    chart = calculate({"input_mode": "hexagram", "hexagram": "乾为天", "moving": []})
    assert {r["branch"] for r in chart["lines"]}.issuperset(set("申子辰"))
    assert chart["triple_candidates"] == []


def test_arbitrary_transformed_columns_cannot_be_spliced_into_triple():
    # 乾四爻独动之小畜；本/变全列可拼亥卯未等，不代表三爻发动。
    chart = calculate({"input_mode": "hexagram", "hexagram": "乾为天", "moving": [4]})
    assert chart["triple_candidates"] == []
    assert all(not r["change"]["effective"] for r in chart["lines"] if not r["moving"])


@pytest.mark.parametrize("dt,month,day", [
    ("2005-12-23T08:37:00+08:00", "子", "辛巳"),
    ("2022-08-28T01:50:00+08:00", "申", "癸丑"),
    ("1988-02-15T23:30:00+08:00", "寅", "庚子"),
])
def test_calendar_official_library_independent_fixtures(dt, month, day):
    # Expected values from the upstream official tests, verified 2026-10-13.
    # https://github.com/6tail/lunar-python/blob/master/test/EightCharTest.py
    result = resolve_calendar({"datetime": dt})
    assert (result["month_branch"], result["day_ganzhi"]) == (month, day)


def test_solar_term_month_and_midnight_day_not_lunar_month_or_23h():
    # Upstream LunarTest.py test28/29: 1990-10-08 00:00 remains 酉,
    # 1990-10-09 00:00 is 戌; ordinary month method differs on 10-08.
    before = resolve_calendar({"datetime": "1990-10-08T00:00:00"})
    after = resolve_calendar({"datetime": "1990-10-09T00:00:00"})
    assert (before["month_branch"], after["month_branch"]) == ("酉", "戌")
    evening = resolve_calendar({"datetime": "1988-02-15T22:59:59+08:00"})
    late = resolve_calendar({"datetime": "1988-02-15T23:59:59+08:00"})
    next_day = resolve_calendar({"datetime": "1988-02-16T00:00:00+08:00"})
    assert evening["day_ganzhi"] == late["day_ganzhi"] == "庚子"
    assert next_day["day_ganzhi"] == "辛丑"


def test_solar_term_exact_instant_not_whole_solar_term_date():
    # Official JieQiTest.py gives 芒种 2025-06-05 17:56:32 Shanghai time.
    # https://github.com/6tail/lunar-python/blob/master/test/JieQiTest.py
    before = resolve_calendar({"datetime": "2025-06-05T17:56:31+08:00"})
    after = resolve_calendar({"datetime": "2025-06-05T17:56:32+08:00"})
    assert (before["month_branch"], after["month_branch"]) == ("巳", "午")


@pytest.mark.parametrize("month", ["子丑", "寅月", 1, True, ["子"]])
def test_reject_non_single_branch_month(month):
    with pytest.raises(ValueError):
        resolve_calendar({"month_branch": month})


@pytest.mark.parametrize("date", [True, 123, ["2025-01-01"], "bad-date"])
def test_reject_invalid_datetime_type_and_format(date):
    with pytest.raises(ValueError):
        resolve_calendar({"datetime": date})


def test_timezone_and_manual_calendar_override():
    local = resolve_calendar({"datetime": "2022-08-28T01:50:00+08:00"})
    utc = resolve_calendar({"datetime": "2022-08-27T17:50:00Z"})
    assert local == utc
    manual = resolve_calendar({"datetime": "2022-08-28T01:50:00+08:00", "month_branch": "辰", "day_ganzhi": "戊申"})
    assert (manual["month_branch"], manual["day_ganzhi"]) == ("辰", "戊申")
    assert manual["converted"] == {"month_branch": "申", "day_ganzhi": "癸丑"}


@pytest.mark.parametrize("data", [{"lines": [6, 7, 8]}, {"lines": [True, 7, 8, 9, 7, 8]}, {"lines": [6, 7, 8, 9, 7, 10]}, {"input_mode": "hexagram", "hexagram": "乾为天", "moving": [1, 1]}, {"input_mode": "hexagram", "hexagram": "乾为天", "moving": [0]}])
def test_reject_invalid_charts_without_silent_coercion(data):
    with pytest.raises(ValueError):
        parse_values(data)


def test_missing_context_does_not_invent_usegod_or_calendar():
    chart = calculate({"lines": [7, 7, 7, 7, 7, 7], "category": "marriage", "question": "这段婚姻如何？"})
    assert chart["use_context"]["use_relative"] is None
    assert any("关系" in m for m in chart["use_context"]["missing"])
    assert chart["calendar"]["month_branch"] is None
    assert chart["calendar"]["day_ganzhi"] is None


def complete_context(**extra):
    return {"lines": [7, 7, 7, 7, 7, 7], "question": "问此事是否可成", "month_branch": "辰", "day_ganzhi": "戊申", **extra}


def test_child_asking_father_career_uses_parent_and_auxiliary_official():
    # PDF152 卯月壬辰涣之夬：寅卯父母两现，不把官默认成主用。
    chart = book_case("E0307", category="career", relationship="父母", question="问父何时起用")
    context = chart["use_context"]
    assert context["use_relative"] == "父母"
    assert context["candidates"] == [1, 6]
    assert context["auxiliary_relatives"] == ["官鬼"]
    assert context["source_references"] == [{"pdf_page": 152, "book_page": 151, "chapter": "子占父功名"}]
    assert "R071" in context["rule_ids"]
    assert not context["missing"]


def test_self_career_is_distinct_and_career_missing_person_not_invented():
    own = calculate(complete_context(category="career", relationship="自己"))
    assert own["use_context"]["use_relative"] == "官鬼"
    assert own["use_context"]["candidates"] == [4]
    assert not own["use_context"]["missing"]
    missing = calculate(complete_context(category="career"))
    assert missing["base"]["name"] == "乾为天"
    assert missing["use_context"]["use_relative"] is None
    assert any("关系" in m for m in missing["use_context"]["missing"])
    unsupported_proxy = calculate(complete_context(category="career", relationship="子女"))
    assert unsupported_proxy["use_context"]["use_relative"] is None
    assert any("代占功名" in m for m in unsupported_proxy["use_context"]["missing"])


@pytest.mark.parametrize("purpose,use,positions,auxiliary,pdf", [
    ("儒学", "父母", [3, 6], ["世", "官鬼"], 132),
    ("百工技艺", "妻财", [2], ["子孙", "世"], 133),
    ("医道技艺", "子孙", [1], ["世"], 151),
    ("医道求官", "官鬼", [4], ["父母", "世"], 151),
    ("延师", "父母", [3, 6], ["世", "官鬼"], 134),
])
def test_study_purpose_changes_role_without_changing_chart(purpose, use, positions, auxiliary, pdf):
    chart = calculate(complete_context(category="study", relationship="自己", study_purpose=purpose))
    context = chart["use_context"]
    assert chart["base"]["name"] == "乾为天"
    assert context["use_relative"] == use
    assert context["candidates"] == positions
    assert context["auxiliary_relatives"] == auxiliary
    assert context["source_references"][0]["pdf_page"] == pdf
    assert context["contextual_roles"]["study_purpose"] == purpose
    assert not context["missing"]


def test_study_missing_purpose_and_unknown_proxy_keep_preview_but_block_full_reading():
    missing = calculate(complete_context(category="study", relationship="自己"))
    assert missing["base"]["name"] == "乾为天"
    assert missing["use_context"]["use_relative"] is None
    assert any("学业目的" in m for m in missing["use_context"]["missing"])
    proxy = calculate(complete_context(category="study", relationship="父母", study_purpose="百工技艺"))
    assert proxy["use_context"]["use_relative"] is None
    assert any("代占学业" in m for m in proxy["use_context"]["missing"])


def test_parent_hiring_teacher_for_child_uses_ying_and_keeps_parent_child_auxiliaries():
    chart = calculate(complete_context(category="study", relationship="子女", study_purpose="延师", question="为子延请某师是否有益？"))
    context = chart["use_context"]
    assert context["use_relative"] == "应"
    assert context["candidates"] == [3]
    assert context["auxiliary_relatives"] == ["世", "父母", "子孙"]
    assert context["source_references"][0]["pdf_page"] == 134
    assert not context["missing"]


@pytest.mark.parametrize("relationship", ["自己", "他人", "子女", "父母"])
def test_marriage_relation_alone_cannot_infer_gender_side_or_generic_shi_ying(relationship):
    chart = calculate(complete_context(category="marriage", relationship=relationship))
    assert chart["use_context"]["use_relative"] is None
    assert chart["use_context"]["candidates"] == []
    assert any("婚姻须明确" in m for m in chart["use_context"]["missing"])
    assert chart["use_context"]["source_references"][0]["pdf_page"] == 163


@pytest.mark.parametrize("relationship,use", [("妻子", "妻财"), ("丈夫", "官鬼")])
def test_explicit_spouse_relation_allows_marriage_use(relationship, use):
    chart = calculate(complete_context(category="marriage", relationship=relationship))
    assert chart["use_context"]["use_relative"] == use
    assert chart["use_context"]["auxiliary_relatives"] == ["世", "应"]
    assert not chart["use_context"]["missing"]


@pytest.mark.parametrize("extra,manual", [
    ({"category": "career", "relationship": "父母"}, "官鬼"),
    ({"category": "study", "relationship": "自己", "study_purpose": "百工技艺"}, "子孙"),
    ({"category": "study", "relationship": "子女", "study_purpose": "延师"}, "子孙"),
    ({"category": "marriage", "relationship": "自己"}, "妻财"),
    ({"category": "marriage", "relationship": "他人"}, "官鬼"),
])
def test_manual_use_kept_even_if_automatic_rule_would_choose_differently(extra, manual):
    chart = calculate(complete_context(**extra, use_relative=manual))
    assert chart["use_context"]["use_relative"] == manual
    assert chart["use_context"]["reason"] == "用户明确指定主取用神"
    assert not chart["use_context"]["missing"]


def test_manual_study_use_does_not_hide_missing_purpose():
    chart = calculate(complete_context(category="study", relationship="自己", use_relative="妻财"))
    assert chart["use_context"]["use_relative"] == "妻财"
    assert any("学业目的" in m for m in chart["use_context"]["missing"])


@pytest.mark.parametrize("purpose", ["所有学业", True, ["儒学"]])
def test_invalid_study_purpose_is_rejected(purpose):
    with pytest.raises(ValueError):
        calculate(complete_context(category="study", relationship="自己", study_purpose=purpose))
