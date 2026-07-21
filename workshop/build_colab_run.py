#!/usr/bin/env python3
"""Build colab_run.ipynb — one-notebook bootstrap that runs the FULL package on
free Colab T4: clone -> deps -> Ollama-in-Colab -> corpus+index -> ask ->
web UI via Colab port proxy -> inline visualizations. Output at repo root."""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "colab_run.ipynb"
cells = []


def md(src):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": src})


def code(src):
    cells.append({"cell_type": "code", "metadata": {}, "source": src,
                  "outputs": [], "execution_count": None})


md("""# SciSci Mini Assistant — Colab에서 전체 실행

무료 **T4 GPU**로 패키지 전체(수집→인덱스→질의→웹 UI→시각화)를 부트스트랩합니다.

| 단계 | 시간 | 내용 |
|---|---|---|
| 1. 준비 | ~5분 | 레포 + 의존성 + **Ollama(로컬 LLM 서버)** |
| 2. 데이터 | ~15분 | OpenAlex 코퍼스 수집 + 인덱스 빌드 (1회, 이후 Drive 캐시 가능) |
| 3. 사용 | 즉시 | CLI 질의 · **웹 UI(프록시)** · 시각화 인라인 |

> 런타임 유형 = **T4 GPU** 필수. 콜드 스타트 총 ~25분, 이후 세션은 Drive 캐시로 ~5분.
> PDF 본문 청크는 시간상 생략(수 시간) — 없어도 자동 강등(graceful fallback)으로 동작.
""")

code("""# 0) GPU 확인
import torch
assert torch.cuda.is_available(), "런타임 유형을 T4 GPU로 변경하세요!"
print(torch.cuda.get_device_name(0))""")

code("""# 1) 레포 가져오기 — GitHub URL을 채우거나, 없으면 zip 업로드로 폴백
REPO_URL = ""   # 예: "https://github.com/<user>/citesage.git"  ← 퍼블리시 후 채우세요

import os
if REPO_URL:
    !git clone -q {REPO_URL} citesage
elif not os.path.exists("citesage"):
    print("REPO_URL이 비어 있음 → 레포 zip을 업로드하세요 (레포 루트에서 `git archive -o repo.zip HEAD`)")
    from google.colab import files
    up = files.upload()
    zipname = list(up)[0]
    !mkdir -p citesage && unzip -q -o {zipname} -d citesage
%cd citesage
!ls scisci/ | head -5""")

code("""# 2) 의존성 (ask/serve 경로에 필요한 것만, ~2분)
%pip install -q sentence-transformers bm25s networkx numpy pypdf

# 설정: 이메일(OpenAlex polite pool)과 Colab용 모델을 .env로
MAILTO = "you@example.org"   # ← 본인 이메일로 (권장)
open(".env","w").write(f\"\"\"SCISCI_LLM_BASE=http://localhost:11434/v1
SCISCI_ANSWER_MODEL=qwen3:4b
SCISCI_MAILTO={MAILTO}
\"\"\")
print("config: localhost Ollama + qwen3:4b")""")

code("""# 3) Ollama-in-Colab: 같은 VM 안에 LLM 서버 (~5분)
!curl -fsSL https://ollama.com/install.sh | sh > /dev/null 2>&1
import subprocess, time, urllib.request, json
subprocess.Popen(["ollama","serve"], stdout=open("/tmp/ollama.log","w"), stderr=subprocess.STDOUT)
time.sleep(4)
!ollama pull qwen3:4b 2>&1 | tail -1
print(json.load(urllib.request.urlopen("http://localhost:11434/api/version"))["version"], "— 서버 OK")""")

code("""# 4) 코퍼스 수집 + 인덱스 빌드 (콜드 스타트 ~15-20분; Drive 캐시 있으면 이 셀 건너뛰기)
!python scisci/fetch_openalex_corpus.py 2>&1 | tail -2
!python scisci/build_index.py 2>&1 | tail -2
# (선택) Drive에 캐시해 다음 세션에서 재사용:
# from google.colab import drive; drive.mount('/content/drive')
# !cp -r data/index data/corpus /content/drive/MyDrive/scisci-cache/""")

code("""# 5) 환경 진단 — 전부 초록불이어야 정상
!python scisci/doctor.py""")

code("""# 6) CLI 질의 — 인용 달린 답변
!python scisci/ask.py "why do small teams disrupt science?" 2>/dev/null""")

code("""# 7) 웹 UI — Colab 프록시로 브라우저에서 사용 (다운로드 불필요!)
import subprocess, time
subprocess.Popen(["python","scisci/serve.py","--port","8020"])
time.sleep(25)   # 인덱스 로딩 대기
from google.colab.output import eval_js
url = eval_js("google.colab.kernel.proxyPort(8020)")
print("웹 UI (본인 계정 인증 터널):", url)""")

code("""# 8) 시각화 인라인 — 자체완결 HTML이라 노트북 안에서 바로 렌더
from IPython.display import HTML, display
display(HTML(f'<iframe srcdoc="{open("artifacts/theme_alluvial.html").read().replace(chr(34),"&quot;")}" width="100%" height="700" style="border:none"></iframe>'))
# 다른 뷰: artifacts/cluster_map.html, knowledge_sankey.html, research_timeline.html, flow_dossier.html""")

md("""## 참고

- **파인튜닝까지**: `workshop/scisci_finetune_workshop.ipynb` (30분 QLoRA, T4 검증)
- **RAG 개념 실습**: `workshop/scisci_rag_workshop.ipynb` (1시간)
- 새 논문 반영: `python scisci/update.py` · 설정 변경: `.env` (SCISCI_* 변수)
- PDF 본문 청크·LoRA 어댑터는 이 부트스트랩 범위 밖 (data/README.md 참고)
- **이 설계에 도달하기까지 기각된 것들** (GraphRAG·에이전트·MMR 등 — 가설→실측→메커니즘): `docs/LESSONS.md`
""")

nb = {"cells": cells,
      "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                   "language_info": {"name": "python"},
                   "accelerator": "GPU", "colab": {"gpuType": "T4", "provenance": []}},
      "nbformat": 4, "nbformat_minor": 4}
OUT.write_text(json.dumps(nb, ensure_ascii=False, indent=1))
print(f"built {OUT} ({len(cells)} cells)")
