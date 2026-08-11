#!/usr/bin/env python3
"""Build the KRISS-chem Colab backup: clone the pinned branch, build its
title/abstract corpus and index, ask a KRISS demo question, and open the UI."""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "colab_run.ipynb"
cells = []


def md(src):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": src})


def code(src):
    cells.append({"cell_type": "code", "metadata": {}, "source": src,
                  "outputs": [], "execution_count": None})


md("""# CiteSage KRISS 화학·측정판 — Colab 백업

무료 **T4 GPU**로 `kriss-chem` 브랜치의 제목·초록 코퍼스 수집→인덱스→질의→웹 UI를 부트스트랩합니다.

| 단계 | 시간 | 내용 |
|---|---|---|
| 1. 준비 | 환경 의존 | `kriss-chem` 브랜치 + 의존성 + **Ollama(로컬 LLM 서버)** |
| 2. 데이터 | 환경 의존 | OpenAlex 혼합 코퍼스 수집 + 인덱스 빌드 (1회, 이후 Drive 캐시 가능) |
| 3. 사용 | 즉시 | CLI 질의 · **웹 UI(프록시)** · 시각화 인라인 |

> 런타임 유형 = **T4 GPU**. 실행 시간은 Colab 자원과 OpenAlex 응답 속도에 따라 달라지므로
> 행사 현장에서는 사전 실행한 인덱스나 정적 HTML 데모를 사용하세요. 이 KRISS 인스턴스의
> 검색 단위는 OpenAlex 제목·초록이며 PDF 본문을 수집했다고 가정하지 않습니다.
""")

code("""# 0) GPU 확인
import torch
assert torch.cuda.is_available(), "런타임 유형을 T4 GPU로 변경하세요!"
print(torch.cuda.get_device_name(0))""")

code("""# 1) KRISS 브랜치 가져오기 — GitHub URL을 채우거나, 없으면 branch zip 업로드로 폴백
REPO_URL = "https://github.com/kimyoungjin06/CiteSage.git"

import os
if REPO_URL:
    !git clone -q --branch kriss-chem --single-branch {REPO_URL} citesage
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

code("""# 4) KRISS 시드 + 배경 문헌 코퍼스 수집과 인덱스 빌드 (Drive 캐시가 있으면 건너뛰기)
!python scisci/fetch_openalex_corpus.py 2>&1 | tail -2
!python scisci/build_index.py 2>&1 | tail -2
# (선택) Drive에 캐시해 다음 세션에서 재사용:
# from google.colab import drive; drive.mount('/content/drive')
# !cp -r data/index data/corpus /content/drive/MyDrive/scisci-cache/""")

code("""# 5) 환경 진단 — 전부 초록불이어야 정상
!python scisci/doctor.py""")

code("""# 6) CLI 질의 — KRISS 화학·측정 예시
!SCISCI_MAX_TOKENS=4000 python scisci/ask.py "중량법 표준가스 조제에서 불확도 요인을 어떻게 분류하고 평가해야 하나요?" 2>/dev/null""")

code("""# 7) 웹 UI — Colab 프록시로 브라우저에서 사용 (다운로드 불필요!)
import subprocess, time
subprocess.Popen(["python","scisci/serve.py","--port","8020"])
time.sleep(25)   # 인덱스 로딩 대기
from google.colab.output import eval_js
url = eval_js("google.colab.kernel.proxyPort(8020)")
print("웹 UI (본인 계정 인증 터널):", url)""")

code("""# 8) KRISS 혼합 코퍼스 시각화 인라인 — 자체완결 HTML
from IPython.display import HTML, display
display(HTML(f'<iframe srcdoc="{open("artifacts/theme_alluvial.html").read().replace(chr(34),"&quot;")}" width="100%" height="700" style="border:none"></iframe>'))
# 다른 뷰: artifacts/cluster_map.html, artifacts/demo_static.html""")

md("""## 참고

- **파인튜닝까지**: `workshop/scisci_finetune_workshop.ipynb` (30분 QLoRA, T4 검증)
- **RAG 개념 실습**: `workshop/scisci_rag_workshop.ipynb` (1시간)
- 현재 코퍼스 계약: KRISS 연구자 시드 7,970편 + 계량·분석화학 배경 10,882편
- 공개 데모 검토 계약: `experiments/kriss_chem_demo/review_manifest.json`
- PDF 본문 청크·LoRA 어댑터는 이 KRISS 백업 범위 밖
- **이 설계에 도달하기까지 기각된 것들** (GraphRAG·에이전트·MMR 등 — 가설→실측→메커니즘): `docs/LESSONS.md`
""")

nb = {"cells": cells,
      "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                   "language_info": {"name": "python"},
                   "accelerator": "GPU", "colab": {"gpuType": "T4", "provenance": []}},
      "nbformat": 4, "nbformat_minor": 4}
OUT.write_text(json.dumps(nb, ensure_ascii=False, indent=1))
print(f"built {OUT} ({len(cells)} cells)")
