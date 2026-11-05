"""Compare computed charts with independent source transcriptions, retaining every discrepancy.

The expected data is the PDF 9–12 table, not an invocation of the chart algorithm.
For transformed 六亲, the element-to-relative map comes from the original
palace's printed pure hexagram. Original-print discrepancies are kept separate
from comparisons against the PDF 17–18 source-internal editorial readings.
"""
from __future__ import annotations

import itertools
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.engine import calculate  # noqa: E402

FIELDS = ("yang", "branch", "element", "relative")
CHART_ROW = re.compile(
    r"(▅[▅\s]*▅)\s*(父母|兄弟|官鬼|妻财|子孙)"
    r"([甲乙丙丁戊己庚辛壬癸]?)([子丑寅卯辰巳午未申酉戌亥])([木火土金水])\s*([世应]?)"
)


def fixtures():
    source = json.loads((ROOT / "knowledge/64卦原图对照.json").read_text(encoding='utf-8'))
    return source, {tuple(h["bits"]): h for h in source["hexagrams"]}


def compare(differences, context, actual, expected, fields):
    for field in fields:
        if actual.get(field) != expected.get(field):
            differences.append(dict(context, field=field, expected=expected.get(field), actual=actual.get(field)))


def validate_64():
    source, _ = fixtures()
    raw_diffs, checked_diffs = [], []
    for expected in source["hexagrams"]:
        actual = calculate({"input_mode": "hexagram", "hexagram": expected["name"], "moving": []})
        context = {"hexagram": expected["name"], "source": "PDF9–12 八卦全图"}
        compare(checked_diffs, context, actual["base"], expected, ("name", "palace", "shi", "ying", "bits"))
        for position, (row, raw, checked) in enumerate(zip(actual["lines"], expected["rows_bottom_up"], expected["checked_rows_bottom_up"]), 1):
            ctx = dict(context, position=position, pdf_page=raw["pdf_page"])
            compare(raw_diffs, ctx, row, raw, FIELDS)
            compare(checked_diffs, ctx, row, checked, FIELDS)
            assert row["shi"] == (raw["mark"] == "世"), ctx
            assert row["ying"] == (raw["mark"] == "应"), ctx
    return {"total": 64, "raw_print_differences": raw_diffs, "source_internal_checked_differences": checked_diffs}


def validate_4096():
    source, by_bits = fixtures()
    pure = {h["palace"]: h for h in source["hexagrams"] if h["name"] in ("乾为天", "坎为水", "艮为山", "震为雷", "巽为风", "离为火", "坤为地", "兑为泽")}
    differences, total = [], 0
    # The independent printed fixture identifies BOTH base and changed hexagrams.
    # Direction reversal is explicit: 6 yin becomes yang, 9 yang becomes yin.
    for values in itertools.product((6, 7, 8, 9), repeat=6):
        total += 1
        original_bits = tuple(1 if v in (7, 9) else 0 for v in values)
        changed_bits = tuple(1 if v in (6, 7) else 0 for v in values)
        expected_base = by_bits[original_bits]
        expected_changed = by_bits[changed_bits]
        actual = calculate({"lines": list(values)})
        context = {"values_bottom_up": list(values)}
        compare(differences, dict(context, side="本卦"), actual["base"], expected_base, ("name", "palace", "shi", "ying", "bits"))
        compare(differences, dict(context, side="变卦"), actual["changed"], expected_changed, ("name", "palace", "shi", "ying", "bits"))
        expected_moving = [p for p, v in enumerate(values, 1) if v in (6, 9)]
        if actual["moving_positions"] != expected_moving:
            differences.append(dict(context, field="moving_positions", expected=expected_moving, actual=actual["moving_positions"]))
        palace_pure = pure[expected_base["palace"]]["checked_rows_bottom_up"]
        relative_by_element = {row["element"]: row["relative"] for row in palace_pure}
        assert len(relative_by_element) == 5
        for position, (row, base_row, changed_row) in enumerate(zip(actual["lines"], expected_base["checked_rows_bottom_up"], expected_changed["checked_rows_bottom_up"]), 1):
            compare(differences, dict(context, side="本爻", position=position), row, base_row, FIELDS)
            transformed = dict(changed_row, relative=relative_by_element[changed_row["element"]])
            compare(differences, dict(context, side="变爻从本宫", position=position), row["change"], transformed, FIELDS)
            if row["change"]["effective"] != (position in expected_moving):
                differences.append(dict(context, position=position, field="change.effective"))
        present = {r["relative"] for r in expected_base["checked_rows_bottom_up"]}
        expected_hidden = [{"position": p, **{k: r[k] for k in FIELDS}} for p, r in enumerate(palace_pure, 1) if r["relative"] not in present]
        actual_hidden = [{k: r[k] for k in ("position", *FIELDS)} for r in actual["hidden"]]
        if actual_hidden != expected_hidden:
            differences.append(dict(context, field="伏神", expected=expected_hidden, actual=actual_hidden))
    return {"total": total, "differences": differences, "expected_origin": "64独立原图校读；变爻六亲采用原宫首卦印刷五行六亲对应；伏神采用原宫首卦同位置"}


def validate_cases():
    cases = json.loads((ROOT / "knowledge/cases.json").read_text(encoding='utf-8'))
    differences, missing, transformed_count, original_stem_rows = [], [], 0, 0
    covered_hexagrams = set()
    for case in cases:
        diagram = case["diagram"]
        actual = calculate({"lines": diagram["lines"], "month_branch": diagram["month_branch"], "day_ganzhi": diagram["day_ganzhi"]})
        context = {"id": case["id"], "pdf_pages": case["pdf_pages"]}
        labels = diagram["labels"]
        if labels:
            covered_hexagrams.add(labels[0])
        if not labels:
            differences.append(dict(context, field="卦名提取缺项", expected="首张印刷盘标题", actual=labels))
        elif actual["base"]["name"] != labels[0]:
            differences.append(dict(context, field="本卦名称", expected=labels[0], actual=actual["base"]["name"]))
        if len(labels) > 1 and actual["changed"]["name"] != labels[1]:
            differences.append(dict(context, field="变卦名称", expected=labels[1], actual=actual["changed"]["name"]))
        for position, (row, printed) in enumerate(zip(actual["lines"], diagram["rows_bottom_up"]), 1):
            fields = (*FIELDS, "stem") if printed["stem"] else FIELDS
            original_stem_rows += bool(printed["stem"])
            compare(differences, dict(context, position=position, side="本爻"), row, printed, fields)
            if printed["mark"]:
                expected_position = actual["base"]["shi" if printed["mark"] == "世" else "ying"]
                if expected_position != position:
                    differences.append(dict(context, position=position, field=printed["mark"], expected=position, actual=expected_position))
            printed_matches = list(CHART_ROW.finditer(printed["raw"].replace("▄", "▅")))
            if len(printed_matches) == 2:
                m = printed_matches[1]
                transformed = dict(yang=int("▅▅▅▅▅" in m[1]), relative=m[2], stem=m[3], branch=m[4], element=m[5])
                compare(differences, dict(context, position=position, side="变爻印刷"), row["change"], transformed, (*FIELDS, "stem") if m[3] else FIELDS)
                transformed_count += 1
            elif len(printed_matches) > 2:
                differences.append(dict(context, position=position, field="原行拆分歧义", raw=printed["raw"]))
        missing_fields = [k for k, v in case["missing_fields"].items() if v]
        if missing_fields:
            missing.append(dict(context, missing_fields=missing_fields))
    return {"total": len(cases), "base_hexagrams_covered": sorted(covered_hexagrams), "original_stem_rows_compared": original_stem_rows, "changed_printed_rows_compared": transformed_count, "differences": differences, "retained_missing_fields": missing,
            "scope": "本报告独立核对394个日期块首张完整印刷盘；全部452盘（含58个后续/教学盘）的补充核验见全部卦盘补充核验.json。缺月或干的原盘仍核对已知项，未补猜。"}


def main():
    report = {"checked_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(), "64_hexagrams": validate_64(), "4096_states": validate_4096(), "book_cases": validate_cases()}
    output = ROOT / "output"
    output.mkdir(exist_ok=True)
    (output / "排盘测试报告.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    a, b, c = report["64_hexagrams"], report["4096_states"], report["book_cases"]
    summary = f"""# 排盘独立对照测试\n\n核验时间：{report['checked_at']}\n\n- 64 卦原图：原字差异 {len(a['raw_print_differences'])} 项；依本书 PDF17–18 校读后的差异 {len(a['source_internal_checked_differences'])} 项。原字及校读分开保存。\n- 全部 4,096 状态：本卦、变卦、六爻序、动爻、宫、世应、纳支、六亲、变爻从本宫与伏神共 {len(b['differences'])} 项差异。\n- 394 个日期块首张完整印刷卦盘：覆盖全部 {len(c['base_hexagrams_covered'])} 种本卦，核对有印刷纳干的本爻 {c['original_stem_rows_compared']} 行、变卦印刷爻 {c['changed_printed_rows_compared']} 行；原盘与计算差异 {len(c['differences'])} 项；缺项卦例 {len(c['retained_missing_fields'])} 个。\n\n预期值来自独立原图和原书卦例，未由排盘程序生成。原盘差异不自动改写源文或程序，须逐项检查原图与正文。所有具体差异及缺项见同目录 JSON。\n\n本报告范围为日期块首盘；全部452盘（含58个后续再占及教学盘）另见[全部卦盘补充核验](全部卦盘补充核验.md)。该核验证明计算和原盘的对应情况，不证明占验有效性，也不等于实际云端 AI 解读验证。\n"""
    (output / "排盘测试报告.md").write_text(summary, encoding='utf-8')
    print(summary)
    if a["source_internal_checked_differences"] or b["differences"] or c['differences']:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
