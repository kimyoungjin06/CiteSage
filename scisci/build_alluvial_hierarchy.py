#!/usr/bin/env python3
"""Build a reviewed navigation hierarchy over period-specific theme clusters.

The period clusters remain the evidence-bearing units.  This file adds a
seven-family presentation layer so the public overview can be read without
discarding the 98/148 underlying clusters.  Family assignment uses the mean
embedding of each cluster's representative papers; family names are anchored
to reviewed clusters and are therefore fail-closed when the corpus changes.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import normalize
from viz_periods import PERIODS


ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "data/index"
VIZ = ROOT / "data/viz"
CORPUS = ROOT / "data/corpus/openalex_scisci.jsonl"
OUT = VIZ / "alluvial_hierarchy.json"
N_FAMILIES = 7

LEVEL_FILES = {
    "standard": "alluvial_res05.json",
    "detailed": "alluvial_res10.json",
}

# Each anchor is a reviewed period-cluster in the current pre-clean snapshot.
# A clean rebuild must deliberately replace these anchors rather than silently
# inheriting labels from a different corpus.
FAMILIES = (
    {"id": "measurement", "label": "측정·교정·표준", "anchor": "0:2", "color": "#39758a"},
    {"id": "analysis", "label": "분석화학·질량분석", "anchor": "0:0", "color": "#c8792e"},
    {"id": "materials", "label": "나노·전자소재", "anchor": "0:5", "color": "#4f8a6d"},
    {"id": "comparison", "label": "국제 비교·품질평가", "anchor": "4:1", "color": "#987244"},
    {"id": "uncertainty", "label": "불확실성 평가", "anchor": "1:2", "color": "#7965a3"},
    {"id": "si_units", "label": "SI 단위·기초상수", "anchor": "2:6", "color": "#4c66a0"},
    {"id": "source_error", "label": "출처 오류 교통 문헌", "anchor": "0:7", "color": "#b34d47"},
)


def load_level(name: str) -> dict:
    return json.loads((VIZ / LEVEL_FILES[name]).read_text(encoding="utf-8"))


def observed_period_labels() -> list[str]:
    """Return the actual observed year span inside each fixed period bin."""

    years = []
    with CORPUS.open(encoding="utf-8") as corpus:
        for line in corpus:
            year = json.loads(line).get("year")
            if isinstance(year, int):
                years.append(year)
    if not years:
        raise ValueError("corpus has no observed publication years")
    if min(years) < PERIODS[0][0] or max(years) > PERIODS[-1][1]:
        raise ValueError("observed publication year falls outside the shared period contract")
    labels = []
    for start, end in PERIODS:
        period_years = [year for year in years if start <= year <= end]
        if not period_years:
            raise ValueError(f"period {start}–{end} has no observed publication years")
        labels.append(f"{min(period_years)}–{max(period_years)}")
    return labels


def node_vectors(nodes: list[dict], positions: dict[str, int], embeddings: np.ndarray) -> np.ndarray:
    vectors = []
    for node in nodes:
        indices = [positions[paper["id"]] for paper in node.get("top", []) if paper["id"] in positions]
        if not indices:
            raise ValueError(f"theme cluster has no representative-paper embedding: {node['key']}")
        centroid = np.asarray(embeddings[indices], dtype=np.float32).mean(axis=0)
        centroid /= np.linalg.norm(centroid) + 1e-9
        vectors.append(centroid)
    return np.asarray(vectors, dtype=np.float32)


def reviewed_family_map(nodes: list[dict], labels: np.ndarray) -> dict[int, str]:
    by_key = {node["key"]: index for index, node in enumerate(nodes)}
    cluster_to_family: dict[int, str] = {}
    for family in FAMILIES:
        anchor = family["anchor"]
        if anchor not in by_key:
            raise ValueError(f"reviewed hierarchy anchor missing after data change: {anchor}")
        cluster = int(labels[by_key[anchor]])
        if cluster in cluster_to_family:
            raise ValueError(
                f"reviewed hierarchy anchors collapsed into one family: {anchor} and "
                f"{cluster_to_family[cluster]}"
            )
        cluster_to_family[cluster] = family["id"]
    if len(cluster_to_family) != N_FAMILIES:
        raise ValueError("reviewed hierarchy did not resolve all seven families")
    return cluster_to_family


def aggregate_level(
    source: dict, assignments: dict[str, str], period_display_labels: list[str]
) -> dict:
    children: dict[tuple[int, str], list[dict]] = defaultdict(list)
    for node in source["nodes"]:
        family = assignments[node["key"]]
        children[(node["period"], family)].append(node)

    parent_nodes = []
    for period in range(len(source["period_labels"])):
        for family in FAMILIES:
            family_children = children.get((period, family["id"]), [])
            if not family_children:
                continue
            papers: dict[str, dict] = {}
            for child in family_children:
                for paper in child.get("top", []):
                    current = papers.get(paper["id"])
                    if current is None or paper.get("cc", 0) > current.get("cc", 0):
                        papers[paper["id"]] = paper
            parent_nodes.append(
                {
                    "key": f"{period}:{family['id']}",
                    "period": period,
                    "family": family["id"],
                    "label": family["label"],
                    "size": sum(child["size"] for child in family_children),
                    "child_count": len(family_children),
                    "children": sorted(family_children, key=lambda child: (-child["size"], child["key"])),
                    "top": sorted(papers.values(), key=lambda paper: (-paper.get("cc", 0), paper["id"]))[:6],
                }
            )

    child_to_parent = {
        node["key"]: f"{node['period']}:{assignments[node['key']]}" for node in source["nodes"]
    }
    link_totals: Counter[tuple[str, str]] = Counter()
    link_counts: Counter[tuple[str, str]] = Counter()
    for link in source["links"]:
        pair = (child_to_parent[link["s"]], child_to_parent[link["t"]])
        link_totals[pair] += link["v"]
        link_counts[pair] += 1
    parent_links = [
        {"s": source_key, "t": target_key, "v": value, "child_links": link_counts[(source_key, target_key)]}
        for (source_key, target_key), value in sorted(link_totals.items())
    ]

    period_totals = [
        sum(node["size"] for node in source["nodes"] if node["period"] == period)
        for period in range(len(source["period_labels"]))
    ]
    parent_period_totals = [
        sum(node["size"] for node in parent_nodes if node["period"] == period)
        for period in range(len(source["period_labels"]))
    ]
    if period_totals != parent_period_totals:
        raise ValueError("parent theme paper totals do not conserve period-cluster totals")
    if sum(link["v"] for link in source["links"]) != sum(link["v"] for link in parent_links):
        raise ValueError("parent theme links do not conserve input link weights")
    if len(assignments) != len(source["nodes"]):
        raise ValueError("not every period cluster was assigned to one parent family")

    family_totals = Counter()
    family_clusters = Counter()
    for node in source["nodes"]:
        family_totals[assignments[node["key"]]] += node["size"]
        family_clusters[assignments[node["key"]]] += 1

    return {
        "period_labels": source["period_labels"],
        "period_display_labels": period_display_labels,
        "nodes": parent_nodes,
        "links": parent_links,
        "period_totals": period_totals,
        "family_totals": dict(family_totals),
        "family_clusters": dict(family_clusters),
        "input_nodes": len(source["nodes"]),
        "input_links": len(source["links"]),
        "input_link_value": sum(link["v"] for link in source["links"]),
    }


def main() -> None:
    source_levels = {name: load_level(name) for name in LEVEL_FILES}
    period_display_labels = observed_period_labels()
    ids = json.loads((INDEX / "ids.json").read_text(encoding="utf-8"))
    positions = {work_id: index for index, work_id in enumerate(ids)}
    embeddings = np.load(INDEX / "embeddings.npy", mmap_mode="r")

    standard = source_levels["standard"]
    standard_vectors = node_vectors(standard["nodes"], positions, embeddings)
    model = KMeans(n_clusters=N_FAMILIES, random_state=42, n_init=20)
    standard_labels = model.fit_predict(
        standard_vectors,
        sample_weight=np.asarray([node["size"] for node in standard["nodes"]], dtype=np.float64),
    )
    cluster_to_family = reviewed_family_map(standard["nodes"], standard_labels)
    standard_assignments = {
        node["key"]: cluster_to_family[int(label)]
        for node, label in zip(standard["nodes"], standard_labels, strict=True)
    }

    levels = {
        "standard": aggregate_level(standard, standard_assignments, period_display_labels)
    }
    for name, source in source_levels.items():
        if name == "standard":
            continue
        vectors = node_vectors(source["nodes"], positions, embeddings)
        labels = model.predict(vectors)
        assignments = {
            node["key"]: cluster_to_family[int(label)]
            for node, label in zip(source["nodes"], labels, strict=True)
        }
        levels[name] = aggregate_level(source, assignments, period_display_labels)

    output = {
        "contract": "citesage-alluvial-hierarchy-v1",
        "status": {
            "source_identity": "FAIL",
            "clean_rebuild": "NOT_RUN",
            "interpretation": "presentation hierarchy over an uncorrected snapshot",
        },
        "method": {
            "family_count": N_FAMILIES,
            "feature": "mean embedding of each period cluster's representative papers",
            "algorithm": "weighted k-means, random_state=42, n_init=20",
            "labels": "reviewed anchor clusters; must be re-reviewed after a clean rebuild",
        },
        "families": [
            {"id": family["id"], "label": family["label"], "color": family["color"]}
            for family in FAMILIES
        ],
        "levels": levels,
    }
    OUT.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"wrote {OUT}: families={N_FAMILIES}, "
        + ", ".join(f"{name}={level['input_nodes']} clusters" for name, level in levels.items())
    )


if __name__ == "__main__":
    main()
