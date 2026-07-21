# CiteSage 🧭

**인용에 근거한(citation-grounded) 개인 연구비서** — SciSci Mini Assistant (RAG-mLLM)

최소 비용·최소 크기의 개인 연구비서 + 지식 시각화. 도메인: **Science of Science**
(Dashun Wang, James Evans 그룹 중심). 설계 원칙: **지능은 최소, 구조는 최대** —
지식·탐색은 외부 인덱스(벡터+BM25+인용그래프+청크)에 두고, 소형 LLM(4B)은 합성만 담당.

## 빠른 시작

```bash
cp .env.example .env          # LLM 엔드포인트·모델을 내 환경에 맞게 편집
make setup                    # uv sync + 환경 진단(doctor)
make doctor                   # 엔드포인트/GPU/데이터 상태 점검
make index                    # (데이터 있으면 생략) 인덱스 빌드
make ask Q="why do small teams disrupt science?"   # CLI 단발 질의
make serve                     # 로컬 웹 UI → http://localhost:8020
```

**웹 UI (`scisci/serve.py`, 의존성 0/stdlib)**: 질의창 → 인용 달린 답변 → 인용[W]·출처를
클릭하면 그 논문의 **근거 기반 dossier가 온디맨드 생성**(딛고 선 것/기여/이어짐). 루프를 한 화면에.

**Colab에서 전체 실행**: 로컬 GPU가 없어도 [`colab_run.ipynb`](colab_run.ipynb)를 Colab(T4)에
올리면 Ollama-in-Colab + 코퍼스/인덱스 빌드 + 웹 UI(포트 프록시)까지 부트스트랩됩니다 (~25분).

**이식성**: 모든 설정은 `scisci/scisci_config.py`에 중앙화돼 `SCISCI_*` 환경변수로
덮어씁니다 — LLM 엔드포인트(OpenAI 호환 아무거나: Ollama/vLLM/OpenAI), 모델, 경로를
코드 수정 없이 교체. `make doctor`로 새 환경 준비 상태를 먼저 확인하세요.

## 코퍼스

`data/corpus/openalex_scisci.jsonl` — **8,449편** (OpenAlex).
- 토픽 T10102(scientometrics) 인용≥50 + 최신 보강(2022+는 인용 문턱 완화)
- 시드 저자: Dashun Wang, James A. Evans — **논문별 소속기관 검증**으로 동명이인 제거
  (맨체스터 지리학자 James Evans 등 459편 제외; 검증 240편만 시드로)
- 본문 PDF **2,626편** (`data/pdfs/`, S2 contexts + 자체 파싱), 청크 135,205개

> ⚠️ 교훈: OpenAlex 저자 프로필은 동명이인이 섞이므로 시드 코퍼스는 논문 단위 소속 검증 필수.

## RAG 파이프라인 (`scisci/ask.py`)

하이브리드 검색(dense bge-m3 + BM25) → RRF 융합 → 리랭커(bge-reranker-v2-m3) →
PDF 본문 청크 병합 → 소형 LLM 생성(설정된 OpenAI 호환 엔드포인트).

```bash
uv run python scisci/ask.py "why do small teams disrupt science?"
```

**기본값 = 검증된 최선**: 리랭커 + 청크 ON (env `SCISCI_RERANK=0`/`SCISCI_CHUNKS=0`로 해제).
`SCISCI_GRAPH`/`SCISCI_MMR`는 평가에서 기본을 못 넘어 기본 OFF.

## 평가 결과 (핵심)

**모델 크기 × RAG** (40문항, gpt-oss:120b 심판, `data/eval/results.jsonl`):

| 모델 | no-RAG | RAG |
|---|---|---|
| Qwen3-4B | 0.62 | **1.75** |
| Qwen3-4B + RAFT LoRA | 0.72 | 1.80 |
| gpt-oss:20b | 0.85 | 1.85 |
| qwen3-coder(~80B) | 0.82 | 1.85 |

→ **검색이 지식을 담당하면 4B+RAG ≈ 80B+RAG.** Fine-tuning은 파라메트릭 지식을 80B급으로
올리지만 검색을 대체하진 못함. (오염 사고 → 클린 재평가 → 어려운 평가셋 v3 3단계 검증)

> **FT의 목적 (명시)**: 이 프로젝트에서 fine-tuning은 **지식 주입이 아니라 행동 학습**이
> 목적이다 — ① 검색 문서를 인용하며 답하기(RAFT) ② 모르면 거부하기(정직성, 거부 데이터
> 필수 — 없으면 정직성 0.00) ③ 출처 표기 습관. 새 논문의 **사실은 검색(인덱스)이 담당**하므로,
> 논문이 추가되어도 **재학습은 필요 없다** (`make update`면 끝).

**어려운 평가셋 v3** (multi-hop/본문/거부/한국어)에서 통한 개선: **PDF 청킹**(본문 0.1→1.1),
**리랭커**(한국어 0.8→1.2), **거부 학습**(정직성 0→2.0). 안 통한 것: 에이전트(비용↑ 이득0),
그래프 커플링(악화), 온톨로지 필터/MMR/질의분해(무효~소폭).

**GraphRAG 판정**: 실수요의 3%만 corpus-global(진짜 GraphRAG 필요), 79%는 topic-synthesis
(검색+요약으로 충분). → 전면 GraphRAG 구축 no-go. (`memory/graphrag-when-it-wins.md`)

## 지식 시각화 (6종, `artifacts/`)

같은 인용 데이터를 거시→미시로, 전부 인용 기록에 근거(환각 0 검증):

| 아티팩트 | 내용 |
|---|---|
| `cluster_map.html` 🗺️ | 40 micro-cluster 주제 지도 (주제/시간축/임팩트 토글) |
| `theme_alluvial.html` 🌿 | 시기별 클러스터를 인용 계보로 이은 alluvial (해상도 토글) |
| `knowledge_sankey.html` 🌊 | 시대 간 인용 흐름 (띠 폭=인용수) |
| `research_timeline.html` 🕰️ | SPC 중심경로 기반 시대 서사 |
| `knowledge_flow.html` 🧬 | 논문 단위 인용 계보 |
| `flow_dossier.html` 📖 | 논문 클릭 → 근거 기반 dossier |

로컬/오프라인: `data/viz/sankey_plotly.html` (Plotly, plotly.js 인라인).

### 클러스터링 방법 (검증됨)
구간 내 클러스터링은 직접 인용이 지연으로 성기므로(1.2엣지/논문), **BC(서지결합)+임베딩 융합특징**에
**Leiden**(k-NN 그래프 커뮤니티 검출). 구간 간 링크는 직접 인용 계보. 측정 결과 BC 추가로
**인용 담김률 45%→59%**(+14%p, silhouette 소폭↓ 트레이드오프). `experiments/compare_clustering.py`.

## 파이프라인 (재현)

```
fetch_openalex_corpus.py → build_index.py → build_chunk_index.py     # 코퍼스+인덱스
make update  (= fetch + reindex + chunk --incremental)                 # 새 논문 추가 시
make_eval_set.py / make_hard_eval.py → evaluate.py / evaluate_hard.py # 평가
make_train_data.py → train_lora.py                                    # RAFT fine-tune
build_flow_graph.py "질의" → build_timeline.py / build_dossiers.py    # 시각화 데이터
  / build_clusters.py / build_alluvial.py
→ build_*_artifact.py                                                  # 아티팩트 렌더
```

## 워크샵

`workshop/scisci_rag_workshop.ipynb` — Colab T4용 1시간 실습 (한국어, headless 실행 검증됨).

## 프로젝트 여정과 배움

- [`docs/JOURNEY.md`](docs/JOURNEY.md) — 만들어진 과정 (질문→검증→기각/채택의 결정 저널)
- [`docs/LESSONS.md`](docs/LESSONS.md) — **실패에서 배운 것들**: 기각된 기법 10개(가설→실측→메커니즘),
  데이터 함정 5개(동명이인·인용지연 등), 엔지니어링 함정 8개. 성공만이 아니라 실패가 참고자료입니다

## 저장소 구조

- `scisci/` — 재현 파이프라인 (핵심만 30개 모듈)
- `experiments/` — 최종 설계를 만든 일회성 probe·음성결과·폐기 버전 (증거 보존, 배포 대상 아님). 각 probe의 결론은 `experiments/README.md`
- `artifacts/` — 6개 시각화 HTML · `data/eval`·`data/viz` — 재현 결과 (나머지 data는 gitignore, `data/README.md`로 재생성)

## 벤치마크

`jehyunlee/paper-curation` 대비: 그들은 관계를 LLM 추론, 우리는 인용 기록 근거 +
통제 평가. 상세: `memory/benchmark-paper-curation.md`.
