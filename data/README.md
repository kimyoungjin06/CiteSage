# data/

Most of this directory is **git-ignored** because it is large and fully
regeneratable from the pipeline. Only `eval/` and `viz/` (small, reproducible
results) are committed.

| subdir | in git? | how to regenerate |
|---|---|---|
| `corpus/` | no (~19MB) | `uv run python scisci/fetch_openalex_corpus.py` |
| `pdfs/` | no (~4GB) | `download_oa_pdfs.py` then `recover_pdfs.py` |
| `index/` | no (~720MB) | `build_index.py` + `build_chunk_index.py` (+ `fetch_s2_intents.py` for edge intents) |
| `train/` | no | `make_train_data.py` |
| `eval/` | **yes** | QA sets + judged results (`make_eval_set.py`, `make_hard_eval.py`, `evaluate*.py`) |
| `viz/` | **yes** | flow/timeline/cluster/alluvial JSON (`build_flow_graph.py` etc.) |

## Rebuild from zero

```bash
make setup                                   # deps + doctor
uv run python scisci/fetch_openalex_corpus.py
uv run python scisci/build_index.py
uv run python scisci/build_chunk_index.py    # needs PDFs; optional
uv run python scisci/ask.py "your question"
```

`viz/` JSON is enough to re-render the `artifacts/` HTML without the full corpus,
since each artifact embeds its own data.
