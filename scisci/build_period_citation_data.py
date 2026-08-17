#!/usr/bin/env python3
"""Recompute the tracked exact-year citation contract from the local corpus.

This is the data-refresh step, not the public HTML renderer. The source corpus
is intentionally not tracked, so a clean checkout can render the reviewed JSON
snapshot but cannot claim to have rebuilt the scientific data from zero.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

from viz_periods import PERIOD_LABELS, PERIODS, period_of


ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data/corpus/openalex_scisci.jsonl"
OUT = ROOT / "data/viz/period_citation_composition.json"


def main() -> int:
    if not CORPUS.is_file():
        raise SystemExit(
            "period citation data refresh requires data/corpus/openalex_scisci.jsonl; "
            "use `make build-public-artifacts` to render the tracked public snapshot"
        )

    papers = {}
    with CORPUS.open(encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            papers[record["id"]] = record

    paper_counts = Counter()
    for record in papers.values():
        period = period_of(record.get("year"))
        if period is not None:
            paper_counts[period] += 1

    flows: Counter[tuple[int, int]] = Counter()
    examples: dict[tuple[int, int], list[dict]] = defaultdict(list)
    same_period_past_year_by_citing = Counter()
    same_year_by_citing = Counter()
    outside_by_citing = Counter()
    future_same_period_by_citing = Counter()
    future_later_period_by_citing = Counter()
    missing_year_by_citing = Counter()

    for citing_id, citing in papers.items():
        citing_year = citing.get("year")
        citing_period = period_of(citing_year)
        if citing_period is None:
            continue
        for cited_id in citing.get("referenced_works") or []:
            cited = papers.get(cited_id)
            if cited is None:
                outside_by_citing[citing_period] += 1
                continue
            cited_year = cited.get("year")
            cited_period = period_of(cited_year)
            if cited_period is None:
                missing_year_by_citing[citing_period] += 1
                continue
            if cited_year > citing_year:
                if cited_period == citing_period:
                    future_same_period_by_citing[citing_period] += 1
                elif cited_period > citing_period:
                    future_later_period_by_citing[citing_period] += 1
                else:
                    raise ValueError(
                        f"future cited year mapped to an earlier period: "
                        f"{citing_id} -> {cited_id}"
                    )
            elif cited_year == citing_year:
                same_year_by_citing[citing_period] += 1
            elif cited_period < citing_period:
                flows[(cited_period, citing_period)] += 1
                if len(examples[(cited_period, citing_period)]) < 5:
                    examples[(cited_period, citing_period)].append(
                        {
                            "citing_id": citing_id,
                            "citing_title": citing.get("title") or citing_id,
                            "citing_year": citing_year,
                            "cited_id": cited_id,
                            "cited_title": cited.get("title") or cited_id,
                            "cited_year": cited_year,
                        }
                    )
            elif cited_period == citing_period:
                same_period_past_year_by_citing[citing_period] += 1
            else:
                raise ValueError(
                    f"past cited year mapped to a later period: {citing_id} -> {cited_id}"
                )

    links = [
        {"s": source, "t": target, "v": value, "examples": examples[(source, target)]}
        for (source, target), value in sorted(flows.items())
    ]
    composition = []
    for target in range(1, len(PERIODS)):
        total = sum(flows[(source, target)] for source in range(target))
        segments = [
            {
                "s": source,
                "t": target,
                "v": flows[(source, target)],
                "share": flows[(source, target)] / total if total else 0,
            }
            for source in range(target)
            if flows[(source, target)]
        ]
        composition.append({"period": target, "total": total, "segments": segments})

    cross_period_past_year = sum(flows.values())
    same_period_past_year = sum(same_period_past_year_by_citing.values())
    same_year = sum(same_year_by_citing.values())
    outside_corpus = sum(outside_by_citing.values())
    future_same_period = sum(future_same_period_by_citing.values())
    future_later_period = sum(future_later_period_by_citing.values())
    future_year_anomaly = future_same_period + future_later_period
    missing_cited_year = sum(missing_year_by_citing.values())
    recorded_reference_ids = (
        cross_period_past_year
        + same_period_past_year
        + same_year
        + outside_corpus
        + future_same_period
        + future_later_period
        + missing_cited_year
    )
    chronological_same_period = same_period_past_year + same_year
    chronological_internal = cross_period_past_year + chronological_same_period

    data = {
        "contract": "citesage-period-citation-v3",
        "periods": [
            {
                "i": index,
                "label": label,
                "start": PERIODS[index][0],
                "end": PERIODS[index][1],
                "papers": paper_counts[index],
            }
            for index, label in enumerate(PERIOD_LABELS)
        ],
        "composition": composition,
        "links": links,
        "partitions_by_citing_period": [
            {
                "period": period,
                "cross_period_past_year": sum(
                    value for (source, target), value in flows.items() if target == period
                ),
                "same_period_past_year": same_period_past_year_by_citing[period],
                "same_year": same_year_by_citing[period],
                "outside_corpus": outside_by_citing[period],
                "future_same_period": future_same_period_by_citing[period],
                "future_later_period": future_later_period_by_citing[period],
                "missing_cited_year": missing_year_by_citing[period],
            }
            for period in range(len(PERIODS))
        ],
        "meta": {
            "papers": len(papers),
            "cross_period_past_year": cross_period_past_year,
            "same_period_past_year": same_period_past_year,
            "same_year": same_year,
            "chronological_same_period": chronological_same_period,
            "outside_corpus": outside_corpus,
            "future_same_period": future_same_period,
            "future_later_period": future_later_period,
            "future_year_anomaly": future_year_anomaly,
            "missing_cited_year": missing_cited_year,
            "recorded_reference_ids": recorded_reference_ids,
            "chronological_internal": chronological_internal,
            "chronological_internal_share": (
                chronological_internal / recorded_reference_ids if recorded_reference_ids else 0
            ),
            "period_contract": [list(period) for period in PERIODS],
            "exact_year_relation": "cited_year <, =, or > citing_year",
            "period_relation": "cited_period <, =, or > citing_period",
            "composition_denominator": (
                "in-corpus cross-period direct citations with cited_year < citing_year, "
                "grouped by citing period"
            ),
        },
    }
    temporary = OUT.with_suffix(OUT.suffix + ".tmp")
    temporary.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary.replace(OUT)
    print(
        f"wrote {OUT}: papers={len(papers):,}, references={recorded_reference_ids:,}, "
        f"future_year={future_year_anomaly:,}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
