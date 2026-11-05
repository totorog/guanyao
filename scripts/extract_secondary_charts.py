"""Additive index of every complete labelled chart and the unlabelled PDF18 demo.

Source glyphs/words remain unchanged. A repeated chart receives inherited calendar
facts only when its nearby question text explicitly says 同日/本日/再占 and the
source sentence is stored. Hypothetical charts and unclear dates remain missing.
The existing 394 date-block records are never overwritten.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.engine import calculate  # noqa: E402
from scripts.validate_charts import CHART_ROW, FIELDS, compare  # noqa: E402

PALACE_HEADER = re.compile(r"([乾坎艮震巽離离坤兌兑])宫[：:]\s*([\u4e00-\u9fff]{2,8}?)(?=\s|（|\(|$)")
MOVE = re.compile(r"^\s*([世应]?)\s*([○〇Ｏ×╳]?)")
DATE_DAY = re.compile(r"([甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥])日")
DATE_MONTH = re.compile(r"(?<![子丑寅卯辰巳午未申酉戌亥])([子丑寅卯辰巳午未申酉戌亥])月")
REPEAT = re.compile(r"同日|本日|是日|再占.*(?:得|又)|(?:命|令|请|嘱).*再占")


def compact(text):
    return re.sub(r"\s+", "", text.replace("▄", "▅"))


def source_lines():
    return [dict(pdf_page=p, book_page=p - 1 if p > 1 else None, line_no=n, text=t)
            for p in range(1, 206)
            for n, t in enumerate((ROOT / f"source/text/page-{p:03d}.txt").read_text(encoding='utf-8').splitlines(), 1)]


def ignored(line):
    text = line["text"].strip()
    return not text or bool(re.fullmatch(r"\d+", text)) or "中国六爻同盟" in text or "六神" in text or "【本" in text


def parse_row(line):
    matches = list(CHART_ROW.finditer(line["text"].replace("▄", "▅")))
    if not matches:
        return None
    m = matches[0]
    tail = line["text"][m.end():]
    move = MOVE.search(tail)
    # CHART_ROW already consumes the 世/应 marker; motion is in the following text.
    moving = bool(move and move[2])
    result = dict(yang=int("▅▅▅▅▅" in m[1]), relative=m[2], stem=m[3], branch=m[4], element=m[5], mark=m[6], moving=moving,
                  raw=line["text"], pdf_page=line["pdf_page"], book_page=line["book_page"], line_no=line["line_no"])
    if len(matches) == 2:
        t = matches[1]
        result["printed_change"] = dict(yang=int("▅▅▅▅▅" in t[1]), relative=t[2], stem=t[3], branch=t[4], element=t[5], mark=t[6])
    return result


def explicit_date(context):
    # Printed 干支 is unambiguous; otherwise require an actual question sentence.
    for line in reversed(context):
        t = line["text"]
        # Dates embedded in an explanation (e.g. "必雨于己酉日，予曰再占")
        # are predicted timing, not a new casting date. Require a question's
        # initial date phrase if no printed 干支 line is present.
        starts_date = re.match(r"^\s*(?:又如|如|又|于|乃于|假令|假如)?\s*(?:[子丑寅卯辰巳午未申酉戌亥]月\s*)?[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]日", t)
        if "干支" in t or (starts_date and re.search(r"占|得[“\"「]|卦", t)):
            day = DATE_DAY.search(t)
            month = DATE_MONTH.search(t)
            if day:
                return dict(month_branch=month[1] if month else None, day_ganzhi=day[1], provenance="explicit_printed_date",
                            source=dict(line), inherited_from=None)
    return None


def classify_primary(chart, original_cases):
    printed_rows = [compact(r["raw"]) for r in chart["rows_bottom_up"]]
    matches = []
    for case in original_cases:
        if chart["header_source"]["pdf_page"] not in case["pdf_pages"]:
            continue
        if chart["labels"] != case["diagram"]["labels"]:
            continue
        if printed_rows == [compact(r["raw"]) for r in case["diagram"]["rows_bottom_up"]]:
            matches.append(case["id"])
    return matches


def extract():
    lines = source_lines()
    headers = [(i, list(PALACE_HEADER.finditer(l["text"]))) for i, l in enumerate(lines) if PALACE_HEADER.search(l["text"])]
    original_cases = json.loads((ROOT / "knowledge/cases.json").read_text(encoding='utf-8'))
    result, incomplete = [], []
    last_chart_end = 0
    for ordinal, (index, labels) in enumerate(headers, 1):
        rows, end_index = [], index
        for j in range(index + 1, min(index + 40, len(lines))):
            line = lines[j]
            if PALACE_HEADER.search(line["text"]):
                break
            row = parse_row(line)
            if row:
                rows.append(row)
                end_index = j
                if len(rows) == 6:
                    break
            elif rows and not ignored(line):
                break
            elif not rows and not ignored(line):
                break
        if len(rows) != 6:
            incomplete.append(dict(header_source=lines[index], found_rows=len(rows), raw_rows=rows))
            continue
        context = lines[max(last_chart_end + 1, index - 50):index]
        calendar = explicit_date(context)
        nearby = [l for l in context if not ignored(l)][-5:]
        repeat_line = next((l for l in reversed(nearby) if REPEAT.search(l["text"])), None)
        if not calendar and repeat_line and result and lines[index]["pdf_page"] - result[-1]["header_source"]["pdf_page"] <= 2:
            prev = result[-1]
            calendar = dict(month_branch=prev["calendar"]["month_branch"], day_ganzhi=prev["calendar"]["day_ganzhi"],
                            provenance="explicit_same_day_or_repeat", source=dict(repeat_line), inherited_from=prev["id"])
        calendar = calendar or dict(month_branch=None, day_ganzhi=None, provenance="not_explicit_missing", source=None, inherited_from=None)
        bottom = list(reversed(rows))
        names = [m[2] for m in labels]
        chart = dict(id=f"P{ordinal:04d}", labels=names, printed_palaces=[m[1] for m in labels], header_source=lines[index],
                     pdf_pages=sorted({r["pdf_page"] for r in rows} | {lines[index]["pdf_page"]}), rows_bottom_up=bottom,
                     lines=[(9 if r["moving"] else 7) if r["yang"] else (6 if r["moving"] else 8) for r in bottom],
                     calendar=calendar, context_before="\n".join(l["text"] for l in context),
                     source_role="printed_chart", original_case_ids=[])
        chart["original_case_ids"] = classify_primary(chart, original_cases)
        chart["scope"] = "date_block_primary" if chart["original_case_ids"] else "additional_or_hypothetical_chart"
        chart["missing_fields"] = {"month_branch": calendar["month_branch"] is None, "day_ganzhi": calendar["day_ganzhi"] is None,
                                   "stems": any(not r["stem"] for r in rows)}
        result.append(chart)
        last_chart_end = end_index
    # PDF18's 动变 teaching example has a sentence instead of a 宫 header.
    demo_rows = [parse_row(l) for l in lines if l["pdf_page"] == 18]
    demo_rows = [r for r in demo_rows if r]
    assert len(demo_rows) == 6
    result.append(dict(id="D0018", labels=["泽天夬", "天风姤"], printed_palaces=[],
                       header_source=next(l for l in lines if l["pdf_page"] == 18 and "令占得泽天夬" in l["text"]),
                       pdf_pages=[18], rows_bottom_up=list(reversed(demo_rows)),
                       lines=[(9 if r["moving"] else 7) if r["yang"] else (6 if r["moving"] else 8) for r in reversed(demo_rows)],
                       calendar=dict(month_branch=None, day_ganzhi=None, provenance="hypothetical_no_calendar", source=None, inherited_from=None),
                       context_before="动变假设示范：泽天夬变天风姤。", source_role="hypothetical_demo", original_case_ids=[], scope="additional_or_hypothetical_chart",
                       missing_fields={"month_branch": True, "day_ganzhi": True, "stems": False}))
    # Locate any other complete glyph rows outside labelled charts. The two
    # 飞伏 demonstrations on PDF50–51 have prose names but no 宫 header.
    covered = {(r["pdf_page"], r["line_no"]) for chart in result for r in chart["rows_bottom_up"]}
    fixture_names = {h["name"] for h in json.loads((ROOT / "knowledge/64卦原图对照.json").read_text(encoding='utf-8'))["hexagrams"]}
    unlabelled_incomplete = []
    for i, line in enumerate(lines):
        if line["pdf_page"] < 18 or (line["pdf_page"], line["line_no"]) in covered or not parse_row(line):
            continue
        rows = []
        for j in range(i, min(i + 30, len(lines))):
            candidate = lines[j]
            if (candidate["pdf_page"], candidate["line_no"]) in covered:
                break
            row = parse_row(candidate)
            if row:
                rows.append(row)
                if len(rows) == 6:
                    break
            elif not ignored(candidate):
                break
        if len(rows) != 6:
            unlabelled_incomplete.append(dict(first_source=line, found_rows=len(rows)))
            continue
        preceding = lines[max(0, i - 12):i]
        name_source = next((l for l in reversed(preceding) if any(n in l["text"] for n in fixture_names)), None)
        printed_names = [n for n in fixture_names if name_source and n in name_source["text"]]
        chart = dict(id=f"D{line['pdf_page']:04d}", labels=printed_names, printed_palaces=[], header_source=name_source or line,
                     pdf_pages=sorted({r["pdf_page"] for r in rows}), rows_bottom_up=list(reversed(rows)),
                     lines=[(9 if r["moving"] else 7) if r["yang"] else (6 if r["moving"] else 8) for r in reversed(rows)],
                     calendar=dict(month_branch=None, day_ganzhi=None, provenance="hypothetical_no_calendar", source=None, inherited_from=None),
                     context_before="\n".join(l["text"] for l in preceding), source_role="hypothetical_demo", original_case_ids=[], scope="additional_or_hypothetical_chart",
                     missing_fields={"month_branch": True, "day_ganzhi": True, "stems": any(not r["stem"] for r in rows)})
        result.append(chart)
        covered.update((r["pdf_page"], r["line_no"]) for r in rows)
    return dict(provenance="逐行扫描同一PDF页文本，宫标题后每一个完整六行盘；PDF18无宫标题教学盘另录。既有日期块及其raw原字未改写。", charts=result,
                incomplete_headers=incomplete, unlabelled_incomplete=unlabelled_incomplete, original_64_fixture="knowledge/64卦原图对照.json", glyph_source="原PDF文字层阴阳及动爻符号，原页图像由视觉核验流程另审")


def validate(index):
    differences, missing, total_changed = [], [], 0
    for chart in index["charts"]:
        calendar = chart["calendar"]
        actual = calculate(dict(lines=chart["lines"], month_branch=calendar["month_branch"], day_ganzhi=calendar["day_ganzhi"]))
        context = dict(id=chart["id"], pdf_pages=chart["pdf_pages"], header_line=chart["header_source"]["line_no"], scope=chart["scope"])
        for side, printed_name in zip(("base", "changed"), chart["labels"]):
            compare(differences, dict(context, side=side), actual[side], {"name": printed_name}, ("name",))
        for position, (computed, printed) in enumerate(zip(actual["lines"], chart["rows_bottom_up"]), 1):
            fields = (*FIELDS, "stem") if printed["stem"] else FIELDS
            compare(differences, dict(context, position=position, side="本爻"), computed, printed, fields)
            if printed["mark"]:
                key = "shi" if printed["mark"] == "世" else "ying"
                compare(differences, dict(context, position=position, side="本卦世应"), actual["base"], {key: position}, (key,))
            changed = printed.get("printed_change")
            if changed:
                total_changed += 1
                compare(differences, dict(context, position=position, side="变爻"), computed["change"], changed, (*FIELDS, "stem") if changed["stem"] else FIELDS)
        if any(chart["missing_fields"].values()):
            missing.append(dict(context, calendar=calendar, missing_fields=chart["missing_fields"]))
    return dict(total_complete_charts=len(index["charts"]), existing_primary=sum(c["scope"] == "date_block_primary" for c in index["charts"]),
                additional_charts=sum(c["scope"] != "date_block_primary" for c in index["charts"]), changed_rows_compared=total_changed,
                incomplete_headers=index["incomplete_headers"], unlabelled_incomplete=index["unlabelled_incomplete"], differences=differences, charts_with_missing_fields=missing,
                calendar_provenance_counts={p:sum(c["calendar"]["provenance"]==p for c in index["charts"]) for p in {c["calendar"]["provenance"] for c in index["charts"]}})


def main():
    index = extract()
    report = validate(index)
    (ROOT / "output").mkdir(exist_ok=True)
    (ROOT / "knowledge/secondary_cases.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding='utf-8')
    (ROOT / "output/全部卦盘补充核验.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ("charts_with_missing_fields", "differences", "incomplete_headers")}, ensure_ascii=False, indent=2))
    print("不完整标题", len(report["incomplete_headers"]), "原字差异", len(report["differences"]))
    print(json.dumps(report["differences"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
