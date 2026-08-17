#!/usr/bin/env python3
"""Fail closed on temporal-theme hierarchy and period-citation denominators."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
ATOMIC_REFERENCE_PARTITIONS = (
    "cross_period_past_year",
    "same_period_past_year",
    "same_year",
    "outside_corpus",
    "future_same_period",
    "future_later_period",
    "missing_cited_year",
)


def recompute_reference_partitions(citation: dict) -> Counter:
    """Independently reproduce the exact-year partition when the corpus is present."""
    corpus = ROOT / "data/corpus/openalex_scisci.jsonl"
    if not corpus.exists():
        return Counter()
    papers = {}
    with corpus.open(encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            papers[record["id"]] = record
    periods = citation["meta"]["period_contract"]

    def period_of(year):
        if year is None:
            return None
        for index, (start, end) in enumerate(periods):
            if start <= year <= end:
                return index
        return None

    observed = Counter()
    for citing in papers.values():
        citing_year = citing.get("year")
        citing_period = period_of(citing_year)
        if citing_period is None:
            continue
        for cited_id in citing.get("referenced_works") or []:
            cited = papers.get(cited_id)
            if cited is None:
                observed["outside_corpus"] += 1
                continue
            cited_year = cited.get("year")
            cited_period = period_of(cited_year)
            if cited_period is None:
                observed["missing_cited_year"] += 1
            elif cited_year > citing_year:
                observed[
                    "future_same_period" if cited_period == citing_period else "future_later_period"
                ] += 1
            elif cited_year == citing_year:
                observed["same_year"] += 1
            elif cited_period < citing_period:
                observed["cross_period_past_year"] += 1
            elif cited_period == citing_period:
                observed["same_period_past_year"] += 1
            else:
                raise AssertionError("exact-year and period relations are inconsistent")
    return observed


def main() -> int:
    failures: list[str] = []

    hierarchy = json.loads((ROOT / "data/viz/alluvial_hierarchy.json").read_text(encoding="utf-8"))
    if hierarchy.get("contract") != "citesage-alluvial-hierarchy-v1":
        failures.append("alluvial hierarchy contract version mismatch")
    families = hierarchy.get("families", [])
    if len(families) != 7:
        failures.append(f"alluvial overview must have 7 reviewed families, got {len(families)}")
    family_ids = {family["id"] for family in families}
    standard_level = hierarchy.get("levels", {}).get("standard", {})
    first_measurement_links = {
        link["t"]: link["v"]
        for link in standard_level.get("links", [])
        if link["s"] == "0:measurement"
    }
    expected_first_measurement_links = {
        "1:measurement": 676,
        "1:si_units": 379,
        "1:uncertainty": 345,
        "1:analysis": 115,
        "1:materials": 34,
        "1:comparison": 27,
    }
    if first_measurement_links != expected_first_measurement_links:
        failures.append("first-period measurement focus must preserve its six reviewed links")
    if sum(first_measurement_links.values()) != 1576:
        failures.append("first-period measurement focus denominator must remain 1,576")
    expected_nodes = {"standard": 98, "detailed": 148}
    for level_name, expected in expected_nodes.items():
        level = hierarchy.get("levels", {}).get(level_name)
        if not level:
            failures.append(f"missing alluvial hierarchy level: {level_name}")
            continue
        children = [child for node in level["nodes"] for child in node["children"]]
        child_keys = [child["key"] for child in children]
        if level["input_nodes"] != expected or len(child_keys) != expected:
            failures.append(
                f"{level_name}: expected {expected} mapped clusters, got "
                f"input={level['input_nodes']} mapped={len(child_keys)}"
            )
        if len(set(child_keys)) != len(child_keys):
            failures.append(f"{level_name}: a fine cluster maps to more than one parent")
        for node in level["nodes"]:
            if node["family"] not in family_ids:
                failures.append(f"{level_name}: unknown parent family {node['family']}")
            child_total = sum(child["size"] for child in node["children"])
            if child_total != node["size"] or len(node["children"]) != node["child_count"]:
                failures.append(f"{level_name}: parent total mismatch for {node['key']}")
        for period, expected_total in enumerate(level["period_totals"]):
            nodes = [node for node in level["nodes"] if node["period"] == period]
            if len(nodes) > 7:
                failures.append(f"{level_name}: period {period} has more than 7 overview families")
            if sum(node["size"] for node in nodes) != expected_total:
                failures.append(f"{level_name}: period {period} paper total is not conserved")
        if level.get("period_display_labels") != [
            "1933–2004",
            "2005–2009",
            "2010–2014",
            "2015–2019",
            "2020–2026",
        ]:
            failures.append(f"{level_name}: observed period labels do not match the corpus snapshot")
        if sum(link["v"] for link in level["links"]) != level["input_link_value"]:
            failures.append(f"{level_name}: aggregated link value is not conserved")

    citation = json.loads(
        (ROOT / "data/viz/period_citation_composition.json").read_text(encoding="utf-8")
    )
    if citation.get("contract") != "citesage-period-citation-v3":
        failures.append("period citation contract version mismatch")
    if len(citation.get("composition", [])) != 4:
        failures.append("period citation composition must have four later-period rows")
    for row in citation.get("composition", []):
        if sum(segment["v"] for segment in row["segments"]) != row["total"]:
            failures.append(f"period {row['period']}: segment counts do not match row denominator")
        if row["total"] and abs(sum(segment["share"] for segment in row["segments"]) - 1) > 1e-9:
            failures.append(f"period {row['period']}: segment shares do not sum to 100%")
    if len(citation.get("links", [])) != 10:
        failures.append(f"raw period flow must preserve all 10 pairs, got {len(citation.get('links', []))}")
    meta = citation["meta"]
    expected_reference_meta = {
        "cross_period_past_year": 24_377,
        "same_period_past_year": 14_779,
        "same_year": 2_596,
        "chronological_same_period": 17_375,
        "outside_corpus": 498_612,
        "future_same_period": 126,
        "future_later_period": 139,
        "future_year_anomaly": 265,
        "missing_cited_year": 0,
        "recorded_reference_ids": 540_629,
        "chronological_internal": 41_752,
    }
    for key, expected in expected_reference_meta.items():
        if meta.get(key) != expected:
            failures.append(f"period citation meta {key} must be {expected:,}, got {meta.get(key)!r}")
    if sum(link["v"] for link in citation["links"]) != meta["cross_period_past_year"]:
        failures.append("raw period links do not match cross-period total")
    partition_total = sum(meta[key] for key in ATOMIC_REFERENCE_PARTITIONS)
    if partition_total != meta["recorded_reference_ids"]:
        failures.append("reference-scope partitions do not reconcile to the observed denominator")
    if meta["future_same_period"] + meta["future_later_period"] != meta["future_year_anomaly"]:
        failures.append("future-year subpartitions do not reconcile to the anomaly total")
    if meta["same_period_past_year"] + meta["same_year"] != meta["chronological_same_period"]:
        failures.append("same-period exact-year subpartitions do not reconcile")
    if meta["cross_period_past_year"] + meta["chronological_same_period"] != meta["chronological_internal"]:
        failures.append("chronological internal partitions do not reconcile")
    expected_share = meta["chronological_internal"] / meta["recorded_reference_ids"]
    if abs(meta["chronological_internal_share"] - expected_share) > 1e-12:
        failures.append("chronological internal share does not match its disclosed denominator")
    by_period = citation.get("partitions_by_citing_period", [])
    if len(by_period) != 5:
        failures.append(f"expected five citing-period partition rows, got {len(by_period)}")
    for key in ATOMIC_REFERENCE_PARTITIONS:
        if sum(row.get(key, 0) for row in by_period) != meta[key]:
            failures.append(f"citing-period rows do not reconcile for {key}")
    if meta.get("exact_year_relation") != "cited_year <, =, or > citing_year":
        failures.append("exact-year relation contract is missing")
    if meta.get("period_relation") != "cited_period <, =, or > citing_period":
        failures.append("period relation contract is missing")
    recomputed = recompute_reference_partitions(citation)
    if recomputed:
        for key in ATOMIC_REFERENCE_PARTITIONS:
            if recomputed[key] != meta[key]:
                failures.append(
                    f"raw corpus recomputation mismatch for {key}: "
                    f"expected {meta[key]:,}, got {recomputed[key]:,}"
                )

    alluvial_html = (ROOT / "artifacts/theme_alluvial.html").read_text(encoding="utf-8")
    for token in (
        "상위 주제군 7개",
        "기본 군집 98개",
        "더 세분한 군집 148개",
        "출처 오류 교통 문헌",
        "논문 수와 해당 시기 안의 비중",
        "이 열 안에서 100%",
        "처음에는 시기별 주제 구성만 표시합니다",
        "selectedFamily=null",
        "weight-fill",
        "선택 블록의 인용 연결",
        "그 블록에 직접 닿은 인접 시기 연결만",
        "표시용 인접 시기 직접 인용",
        "l.s===selectedNode||l.t===selectedNode",
        "data-counterpart",
    ):
        if token not in alluvial_html:
            failures.append(f"theme alluvial is missing public hierarchy marker {token!r}")
    for stale in (
        "넓은 주제로 보기",
        "세부 주제로 보기",
        "render(D.views.detailed",
        "전체 블록 공통",
        "maxNodeSize",
        "블록 하단 눈금 = 논문 수",
        "nodeByKey[l.s]?.family===selectedFamily",
    ):
        if stale in alluvial_html:
            failures.append(f"theme alluvial retained stale density control {stale!r}")

    citation_html = (ROOT / "artifacts/knowledge_sankey.html").read_text(encoding="utf-8")
    for token in (
        "후속 시기별 선행 문헌 인용 구성",
        "원시 시기 간 흐름도 보기",
        "10개 시기쌍",
        "시기 막대 왼쪽 = 앞 시기에서 받음",
        "전체 시기 공통 선형 눈금",
        "scaleValue=1000",
        "41,752",
        "17,375",
        "미래 연도 265건 = 같은 시기 126건 + 뒤 시기 139건",
    ):
        if token not in citation_html:
            failures.append(f"period citation view is missing public marker {token!r}")
    if "인접 시기만 보기" in citation_html:
        failures.append("period citation view must not hide non-adjacent pairs in its default question")

    cluster_html = (ROOT / "artifacts/cluster_map.html").read_text(encoding="utf-8")
    for token in (
        "출판연도 순서를 보정하지 않은 기록된 직접 인용 집계",
        "인용된 문헌의 군집 → 인용한 문헌의 군집",
    ):
        if token not in cluster_html:
            failures.append(f"cluster map is missing citation-direction caveat {token!r}")
    for stale in ("인용된 쪽(과거)", "인용한 쪽(현재)", "인용된 선행 군집 → 인용한 후속 군집"):
        if stale in cluster_html:
            failures.append(f"cluster map retained unsupported chronology wording {stale!r}")

    if failures:
        print("TEMPORAL_VIEW_CONTRACT=FAIL")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print(
        "TEMPORAL_VIEW_CONTRACT=PASS "
        f"families={len(families)} fine_clusters=98/148 composition_rows=4 raw_pairs=10"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
