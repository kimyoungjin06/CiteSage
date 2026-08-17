#!/usr/bin/env python3
"""Fail closed on the cluster-map overview and source-error visibility contract."""

from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    failures: list[str] = []
    viz = json.loads((ROOT / "data/viz/clusters_viz.json").read_text(encoding="utf-8"))
    full = json.loads((ROOT / "data/viz/clusters.json").read_text(encoding="utf-8"))
    html = (ROOT / "artifacts/cluster_map.html").read_text(encoding="utf-8")

    if len(viz.get("clusters", [])) != 40:
        failures.append(f"expected 40 observed clusters, got {len(viz.get('clusters', []))}")
    if len(viz.get("links", [])) != 170:
        failures.append(f"expected 170 display links, got {len(viz.get('links', []))}")
    if len(full.get("links", [])) != 501:
        failures.append(f"expected 501 full matrix links, got {len(full.get('links', []))}")

    error_cluster = next((cluster for cluster in viz["clusters"] if cluster["c"] == 0), None)
    expected_error = {
        "label": "대중교통 시스템 개선",
        "size": 478,
        "top_id": "W591077760",
    }
    if error_cluster is None:
        failures.append("reviewed source-error cluster 0 is missing")
    else:
        top_ids = {paper["id"] for paper in error_cluster.get("top", [])}
        if error_cluster.get("label") != expected_error["label"]:
            failures.append("source-error cluster label changed; review the rebuilt corpus")
        if error_cluster.get("size") != expected_error["size"]:
            failures.append("source-error cluster size changed; review the rebuilt corpus")
        if expected_error["top_id"] not in top_ids:
            failures.append("source-error cluster anchor paper changed; review the rebuilt corpus")

    required = (
        '"source_status": "SOURCE_IDENTITY_ERROR"',
        '"sourceErrorClusterIds": [0]',
        "출처 식별 오류 발견",
        "지도에서 숨기지 않습니다",
        "slice(0,12)",
        "e.style.display=rel?'':'none'",
        '<section class="panel" id="panel" hidden',
        'class="matrix-view"',
        "panel.hidden=false",
        "panel.hidden=true",
        "서지 출처 오류가 발견된 군집",
        "선택한 군집에 직접 닿은 표시용 인용",
        'id="theme-picker"',
        "min-height:48px",
        "출처 오류가 발견된 테마를 먼저 표시합니다",
        "pickerClusters=[...CL].sort",
        "themePicker.value=String(c)",
    )
    for marker in required:
        if marker not in html:
            failures.append(f"cluster map is missing contract marker {marker!r}")

    forbidden = (
        "기타 군집 제외",
        "ftoggle",
        "CORE_ONLY",
        "etoggle",
        "SHOW_ALL",
        "TOP_N",
        "flowShare",
        '<div class="layout">',
    )
    for marker in forbidden:
        if marker in html:
            failures.append(f"cluster map retained stale overview control {marker!r}")

    primary = re.search(r'<div class="primary-tools">(.*?)</div>\s*</div>', html, re.DOTALL)
    if primary is None:
        failures.append("cluster map primary controls are missing")
    else:
        n_buttons = primary.group(1).count("<button")
        if n_buttons != 3:
            failures.append(f"overview must expose exactly 3 primary buttons, got {n_buttons}")

    if failures:
        print("CLUSTER_MAP_CONTRACT=FAIL")
        for failure in failures:
            print(f"- {failure}")
        return 1

    print(
        "CLUSTER_MAP_CONTRACT=PASS "
        "clusters=40 overview_labels=12+errors primary_buttons=3 "
        "initial_paths=0 display_links=170 full_links=501 source_errors=1"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
