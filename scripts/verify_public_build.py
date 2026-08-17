#!/usr/bin/env python3
"""Fail closed on the tracked-data public render and lineage contract."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from export_event_demo import ARTIFACT_LINEAGE, LINEAGE_CONTRACT  # noqa: E402
from scisci.artifact_html import PUBLIC_ARTIFACTS  # noqa: E402


def main() -> int:
    failures: list[str] = []
    if LINEAGE_CONTRACT != "citesage-public-lineage-v1":
        failures.append("public lineage contract version mismatch")
    if set(ARTIFACT_LINEAGE) != set(PUBLIC_ARTIFACTS):
        failures.append("every public artifact must have exactly one lineage record")

    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    if "build-public-artifacts:" not in makefile:
        failures.append("Makefile lacks the tracked-data public render target")
    for name, contract in ARTIFACT_LINEAGE.items():
        builder = ROOT / contract["builder"]
        if not builder.is_file():
            failures.append(f"{name}: missing renderer {contract['builder']}")
        elif f"uv run python {contract['builder']}" not in makefile:
            failures.append(f"{name}: renderer is absent from build-public-artifacts")
        for relative in contract["inputs"]:
            source = ROOT / relative
            if not source.is_file():
                failures.append(f"{name}: missing tracked render input {relative}")
            if relative.startswith("data/corpus/") or relative.startswith("data/index/"):
                failures.append(f"{name}: public renderer depends on an untracked source {relative}")

    sankey_renderer = (ROOT / "scisci/build_sankey_artifact.py").read_text(encoding="utf-8")
    if "data/corpus" in sankey_renderer or "CORPUS" in sankey_renderer:
        failures.append("Sankey renderer still reads the untracked source corpus")
    if "period_citation_composition.json" not in sankey_renderer:
        failures.append("Sankey renderer does not consume the tracked citation contract")

    period_refresh = (ROOT / "scisci/build_period_citation_data.py").read_text(encoding="utf-8")
    for marker in ("data/corpus/openalex_scisci.jsonl", "citesage-period-citation-v3"):
        if marker not in period_refresh:
            failures.append(f"period citation refresh is missing marker {marker!r}")
    if "refresh-alluvial-hierarchy:" not in makefile:
        failures.append("alluvial data refresh is not separated from temporal HTML rendering")
    temporal_target = makefile.split("temporal-artifacts:", 1)[1].split(
        "refresh-alluvial-hierarchy:", 1
    )[0]
    if "build_alluvial_hierarchy.py" in temporal_target:
        failures.append("temporal HTML renderer still recomputes untracked alluvial data")

    demo_builder = (ROOT / "experiments/kriss_chem_demo/build_static_demo.py").read_text(
        encoding="utf-8"
    )
    for marker in (
        "--refresh-data",
        "reviewed_demo.json",
        "citesage-reviewed-demo-v1",
        ".layout{grid-template-columns:1fr}",
    ):
        if marker not in demo_builder:
            failures.append(f"reviewed demo builder is missing split-build marker {marker!r}")
    reviewed_demo = json.loads((ROOT / "data/viz/reviewed_demo.json").read_text(encoding="utf-8"))
    if reviewed_demo.get("contract") != "citesage-reviewed-demo-v1":
        failures.append("reviewed demo data contract version mismatch")
    meta = reviewed_demo.get("meta", {})
    queries = reviewed_demo.get("queries", [])
    citation_count = sum(len(item.get("sources", {})) for item in queries)
    if len(queries) != 3 or citation_count != 11 or meta.get("citation_count") != citation_count:
        failures.append("reviewed demo must preserve 3 queries and 11 checked citation cards")
    if meta.get("citation_id_validation") != "PASS_AGAINST_LOCAL_CORPUS":
        failures.append("reviewed demo lacks its corpus citation-ID validation receipt")
    for index, item in enumerate(queries, start=1):
        cited = set(re.findall(r'data-w="(W\d+)"', item.get("answer_html", "")))
        sources = set(item.get("sources", {}))
        if cited != sources:
            failures.append(f"reviewed demo query {index}: answer citations and cards differ")

    if failures:
        print("PUBLIC_BUILD_CONTRACT=FAIL")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print(
        "PUBLIC_BUILD_CONTRACT=PASS "
        f"artifacts={len(PUBLIC_ARTIFACTS)} tracked_inputs=YES lineage={LINEAGE_CONTRACT}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
