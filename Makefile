.PHONY: setup doctor index ask serve preview build-public-artifacts temporal-artifacts \
	refresh-alluvial-hierarchy refresh-period-citation-data refresh-reviewed-demo-data \
	verify-artifacts update workshop help

help:
	@echo "CiteSage — make targets:"
	@echo "  make setup    install deps (uv) + run environment doctor"
	@echo "  make doctor   check LLM endpoint, GPU, data artifacts"
	@echo "  make index    build corpus indexes (dense + bm25 + graph + chunks)"
	@echo "  make ask Q='your question'   run one query (CLI)"
	@echo "  make serve    local web UI at http://localhost:8020"
	@echo "  make preview  integrated static preview at http://localhost:8767"
	@echo "  make build-public-artifacts   render all 7 public HTML files from tracked data"
	@echo "  make temporal-artifacts   render temporal HTML from tracked period contracts"
	@echo "  make refresh-alluvial-hierarchy   recompute theme hierarchy from local corpus/index"
	@echo "  make refresh-period-citation-data   recompute tracked citation JSON from local corpus"
	@echo "  make refresh-reviewed-demo-data   revalidate reviewed Q&A JSON against local corpus"
	@echo "  make verify-artifacts   validate UTF-8, local font, and all static routes"
	@echo "  make update   after adding papers: fetch + reindex + chunk append"
	@echo ""
	@echo "Configure via env (see .env.example):"
	@echo "  SCISCI_LLM_BASE, SCISCI_GEN_MODEL, SCISCI_ANSWER_MODEL, ..."

setup:
	uv sync
	uv run python scisci/doctor.py

doctor:
	uv run python scisci/doctor.py

index:
	uv run python scisci/build_index.py
	uv run python scisci/build_chunk_index.py

ask:
	@uv run python scisci/ask.py "$(Q)"

serve:
	uv run python scisci/serve.py   # http://localhost:8020

preview:
	uv run python scripts/serve_preview.py --bind 0.0.0.0 --port 8767

build-public-artifacts:
	uv run python scisci/build_cluster_artifact.py
	uv run python experiments/kriss_chem_demo/build_static_demo.py
	uv run python scisci/build_flow_dossier_artifact.py
	uv run python scisci/build_flow_artifact.py
	uv run python scisci/build_sankey_artifact.py
	uv run python scisci/build_timeline_artifact.py
	uv run python scisci/build_alluvial_artifact.py

temporal-artifacts:
	uv run python scisci/build_alluvial_artifact.py
	uv run python scisci/build_sankey_artifact.py

refresh-alluvial-hierarchy:
	uv run python scisci/build_alluvial_hierarchy.py

refresh-period-citation-data:
	uv run python scisci/build_period_citation_data.py

refresh-reviewed-demo-data:
	uv run python experiments/kriss_chem_demo/build_static_demo.py --refresh-data

verify-artifacts:
	uv run python scripts/verify_artifact_html.py
	uv run python scripts/verify_public_build.py
	uv run python scripts/verify_public_copy.py
	uv run python scripts/verify_cluster_map.py
	uv run python scripts/verify_temporal_views.py

update:
	uv run python scisci/update.py   # new papers -> fetch + reindex + chunk append

workshop:
	@echo "Open workshop/scisci_rag_workshop.ipynb in Colab (T4 GPU)."
