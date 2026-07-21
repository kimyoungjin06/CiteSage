.PHONY: setup doctor index ask serve update workshop help

help:
	@echo "CiteSage — make targets:"
	@echo "  make setup    install deps (uv) + run environment doctor"
	@echo "  make doctor   check LLM endpoint, GPU, data artifacts"
	@echo "  make index    build corpus indexes (dense + bm25 + graph + chunks)"
	@echo "  make ask Q='your question'   run one query (CLI)"
	@echo "  make serve    local web UI at http://localhost:8020"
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

update:
	uv run python scisci/update.py   # new papers -> fetch + reindex + chunk append

workshop:
	@echo "Open workshop/scisci_rag_workshop.ipynb in Colab (T4 GPU)."
