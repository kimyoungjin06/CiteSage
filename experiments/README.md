# experiments/

One-off probes and superseded artifacts, kept as the **evidence trail** behind
the final design — not part of the shipped pipeline (`scisci/`). 각 실패의 상세한 교훈(메커니즘·수치)은 [`docs/LESSONS.md`](../docs/LESSONS.md). They import
`scisci_config`, so to re-run one, copy it back into `scisci/` or add that dir
to `PYTHONPATH`. Each earned a decision:

| probe | question | finding (→ shaped the final design) |
|---|---|---|
| `demand_check.py` | what do researchers actually ask? | 79% topic-synthesis, only **3% corpus-global** → **GraphRAG build = no-go** |
| `eval_mmr.py` | does MMR diversity retrieval help synthesis? | **lost** 11–7 vs baseline → not adopted |
| `eval_decompose.py` | does query decomposition help? | wash 9–8 → not adopted |
| `eval_synthesis.py` | does k=8→16 retrieval help? | wash → k=8 kept |
| `compare_clustering.py` | is BC+emb better than emb-only? | citation-containment 45%→**59%** → **BC+emb adopted** |
| `test_sllm_cite_intent.py` | can a small LLM label citation intent? | 6-way 40% / binary 85%; disputes rare → typed-edge layer deprioritized |
| `cite_paragraph.py` | code-based citation-paragraph extraction? | 58% coverage (author-year) → S2 contexts preferred |
| `cite_intent.py` | PDF-based intent (deprecated) | 18% coverage → superseded by `scisci/fetch_s2_intents.py` |

## viz/ and eval/ (superseded data)
- `viz/alluvial_embonly.json`, `viz/alluvial_kmeans.json` — pre-Leiden clustering backups (kept for the compare above).
- `viz/alluvial.json` — orphan dup of the res1.0 view (shipped views are `data/viz/alluvial_res05.json` + `_res10.json`).
- `eval/*_v1_contaminated.jsonl` — the first eval set/results, contaminated by author-homonym papers (the lesson that led to per-paper affiliation verification).
| `kriss_umap_layout.py` | do paper-level UMAP medians beat centroid MDS for the cluster map? | semantic regions separate + off-domain isolates → **UMAP adopted** (kriss-chem) |
