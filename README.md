# CiteSage 🧭

## `kriss-chem` 브랜치: KRISS 화학·측정 쇼케이스

이 브랜치의 현재 인스턴스는 **KRISS 연구자 시드 문헌 7,970편 + 계량·분석화학 배경 문헌
10,882편 = 18,852편**을 OpenAlex 제목·초록 단위로 검색합니다. “KRISS 기관 전체 문헌”이나
“PDF 본문 코퍼스”로 해석하면 안 됩니다.

> **데이터 품질 상태 · 2026-08-12:** OpenAlex에서 《Metro》 교통 잡지 문헌 일부가
> 《Metrologia》로 연결된 source identity 오류를 확인했습니다. 따라서 18,852편과 이를 사용한
> 코퍼스 전체 시각화는 현재 `SOURCE_IDENTITY=FAIL`, `CLEAN_DATA_REBUILD=NOT_RUN`이며, 확정된
> KRISS 연구 지도로 해석하면 안 됩니다. 수집·검증 계층·모니터링 지표·릴리스 규칙은
> [`docs/KRISS_METHOD_AND_MONITORING.md`](docs/KRISS_METHOD_AND_MONITORING.md)에 공개합니다.

```mermaid
flowchart LR
    OA[OpenAlex 제목·초록<br/>KRISS 시드 7,970 + 배경 10,882] --> HYB[bge-m3 dense + BM25]
    Q[질문] --> HYB
    HYB --> RR[bge-reranker-v2-m3]
    RR --> LLM[로컬/OpenAI 호환 LLM]
    LLM --> A[인용 답변 W...]
    A --> REVIEW[인용 ID 검사 + 출처 초록 지지 검토]
```

- 공개 정적 답변: `artifacts/demo_static.html` — 3건, 인용 ID 11개, 출처 초록 지지 검토 `PASS`
- 검토 계약과 제외 5건: `experiments/kriss_chem_demo/review_manifest.json`
- 코퍼스 방법론·알려진 오류·모니터링 계약: `docs/KRISS_METHOD_AND_MONITORING.md`
- 공개 화면 문구 원칙: `docs/KRISS_PUBLIC_WRITING_GUIDE.md`
- 코퍼스 전체 탐색: `artifacts/cluster_map.html`, `artifacts/theme_alluvial.html`,
  `artifacts/knowledge_sankey.html` — 테마 지도·시기별 상위 주제와 세부 군집·후속 시기별 선행 인용 구성
- 질의 조건부 심화 탐색: `artifacts/knowledge_flow.html`, `artifacts/research_timeline.html`,
  `artifacts/flow_dossier.html` — “중량법 표준가스 조제 불확도 흡착 안정성” 13편 서브그래프의
  논문 흐름·연속 구간 타임라인·논문 dossier. 한국어 요약과 범위 메모는 로컬 OpenAlex 제목·초록
  지지 범위를 검토한 `CURATED_ABSTRACT_REVIEW`, 인용 관계는 `STRUCTURAL_LINKS`
- Colab 백업: `colab_run.ipynb` — `kriss-chem` 브랜치를 명시적으로 clone
- source identity 검토: `FAIL` · data clean rebuild: `NOT_RUN` · public render: `PASS` · 측정·화학 분야 전문가 검토: `NOT_RUN`

통합 정적 검토 화면은 저장소 루트 `index.html`에서 7개 결과와 방법론을 함께 보여줍니다.
각 생성기는 공통 HTML·글꼴 계약을 적용하며, 재생성 뒤 아래 검사를 통과해야 합니다.

```bash
make build-public-artifacts  # 추적 JSON에서 공개 HTML 7개 재렌더링
make verify-artifacts
make preview                 # 내부망 포함 http://<host>:8767/
```

public render는 현재 검토 스냅샷의 표시를 재현하는 단계입니다. OpenAlex 수집부터 다시 수행하는
데이터 clean rebuild나 `SOURCE_IDENTITY` 승격을 뜻하지 않습니다.

행사 공개 저장소에는 `scripts/export_event_demo.py --destination <repo>/demo --write`로
정본을 내보냅니다. 이어서 같은 명령의 `--check`로 20개 파일과 기존 딥링크의 동기화를 확인합니다.
manifest는 정본 커밋·worktree 상태와 각 빌더·추적 입력 SHA-256을 기록하며, 허용 목록 밖 파일도
오래된 공개본으로 간주해 실패시킵니다.

선행 시기 인용 구성의 기본 막대는 후속 시기별 유효한 문헌 집합 내부 시기 간 인용을 100%로 놓습니다.
시기별 상위 주제 화면의 블록 막대는 각 열의 총논문을 100%로 둔 시기 내 구성비이며,
서로 길이가 다른 시기의 절대 연구량 증감을 뜻하지 않습니다. 블록을 선택하면 그 블록에 직접
닿은 인접 시기 경로와 방향별 표시용 인용 구성을 정렬 막대로 확인합니다.
보조 원시 흐름의 왼쪽→오른쪽은 **인용된 선행 시기 → 인용한 후속 시기**이며 실제 인용 행위는 반대입니다.
`data/viz/disruption_*`는 기본 프로젝트에서 이어진 역사적 파일명일 뿐,
이 브랜치의 현재 내용은 위 KRISS 표준가스 질의 서브그래프입니다.

아래 내용은 CiteSage **기본 Science-of-Science 프로젝트의 설계·평가 기록**을 보존한
참고 문서입니다. 아래의 8.4k 논문, PDF 2,626편, 평가 점수는 이 KRISS 인스턴스의 현황이
아닙니다.

## 기본 프로젝트 참고 문서

**인용에 근거한(citation-grounded) 개인 연구비서** — 최소 비용, 최소 크기, 최대 구조.

*A citation-grounded personal research assistant for the Science of Science: hybrid RAG
(bge-m3 + BM25 + reranker + PDF chunks) over 8.4k papers, a 4B LLM, behavior-only LoRA
fine-tuning, and six knowledge-flow visualizations — every claim anchored to real citation
records. Docs are in Korean; the pipeline is language-agnostic.*

![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![LLM: any OpenAI-compatible](https://img.shields.io/badge/LLM-any%20OpenAI--compatible-orange)

도메인: **Science of Science** (Dashun Wang, James Evans 그룹 중심).
설계 원칙: **지능은 최소, 구조는 최대** — 지식·탐색은 외부 인덱스(벡터+BM25+인용그래프+청크)에
두고, 소형 LLM(4B)은 합성만 담당. 그래서 논문이 추가되어도 재학습이 필요 없다.

| 테마 계보 (Leiden + 인용 계보) | 시대 간 인용 흐름 |
|---|---|
| ![theme alluvial](docs/img/theme_alluvial.png) | ![knowledge sankey](docs/img/knowledge_sankey.png) |

![cluster map](docs/img/cluster_map.png)

## 빠른 시작

**요구사항**: Python 3.12+ · [uv](https://docs.astral.sh/uv/) · OpenAI 호환 LLM 엔드포인트
아무거나 (Ollama/vLLM/OpenAI — 기본값은 `localhost:11434`의 Ollama + `qwen3:4b`) ·
GPU 권장(임베딩·리랭커, CPU도 동작).

```bash
cp .env.example .env          # LLM 엔드포인트·모델·이메일을 내 환경에 맞게 편집
make setup                    # uv sync + 환경 진단(doctor)
make update                   # 첫 실행: 코퍼스 수집 + 인덱스 빌드 (~15-20분, 1회)
make ask Q="why do small teams disrupt science?"   # CLI 단발 질의
make serve                    # 로컬 웹 UI → http://localhost:8020
```

> 대용량 데이터(코퍼스·인덱스·PDF)는 git에 없습니다 — `make update`가 처음부터 만들어줍니다.
> PDF 본문 청크까지 원하면 `data/README.md` 참고 (없어도 자동 강등으로 동작).

**로컬 GPU가 없다면**: [`colab_run.ipynb`](colab_run.ipynb)를 Colab(T4)에 올리면
Ollama-in-Colab + 코퍼스/인덱스 + 웹 UI(포트 프록시)까지 부트스트랩됩니다 (~25분).

**웹 UI** (`scisci/serve.py`, 의존성 0/stdlib): 질의창 → 인용 달린 답변 → 인용[W]·출처를
클릭하면 그 논문의 **근거 기반 dossier가 온디맨드 생성**(딛고 선 것/기여/이어짐). 루프를 한 화면에.

## 아키텍처

```mermaid
flowchart LR
    subgraph 지식은 인덱스에["지식 (인덱스가 담당 — 논문 추가 시 make update면 끝)"]
        OA[OpenAlex<br/>8,449편] --> IDX[dense bge-m3<br/>+ BM25 + 인용그래프]
        PDF[PDF 2,626편] --> CH[본문 청크 135k<br/>+ IMRaD 섹션 태그]
    end
    Q[질문] --> IDX & CH
    IDX -- RRF 융합 --> RR[리랭커<br/>bge-reranker-v2-m3]
    CH --> RR
    RR --> LLM[소형 LLM 4B<br/>+ RAFT LoRA]
    LLM --> A["인용 달린 답변 [W...]"]
    subgraph 행동은 FT에["행동 (LoRA가 담당 — 인용 습관·거부 정직성·문체)"]
        LLM
    end
```

모든 설정은 `scisci/scisci_config.py`에 중앙화, `SCISCI_*` 환경변수로 오버라이드
(`.env.example` 참고) — LLM 엔드포인트·모델·경로를 코드 수정 없이 교체.

## 코퍼스

`data/corpus/openalex_scisci.jsonl` — **8,449편** (OpenAlex).
- 토픽 T10102(scientometrics) 인용≥50 + 최신 보강(2022+는 인용 문턱 완화)
- 시드 저자: Dashun Wang, James A. Evans — **논문별 소속기관 검증**으로 동명이인 제거
  (맨체스터 지리학자 James Evans 등 459편 제외; 검증 240편만 시드로)
- 본문 PDF **2,626편** (`data/pdfs/`, S2 contexts + 자체 파싱), 청크 135,205개

> ⚠️ 교훈: OpenAlex 저자 프로필은 동명이인이 섞이므로 시드 코퍼스는 논문 단위 소속 검증 필수.

## 평가 결과 (핵심)

**모델 크기 × RAG** (40문항, gpt-oss:120b 심판, 교차검증 94%, `data/eval/results.jsonl`):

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
그래프 커플링(악화), 온톨로지 필터/MMR/질의분해(무효~소폭). 그래서 기본값 = 리랭커+청크 ON,
나머지 전부 OFF (`SCISCI_RERANK=0` 등으로 개별 해제 가능).

**GraphRAG 판정**: 실수요의 3%만 corpus-global(진짜 GraphRAG 필요), 79%는 topic-synthesis
(검색+요약으로 충분) → 전면 GraphRAG 구축 no-go. 근거와 메커니즘: [`docs/LESSONS.md`](docs/LESSONS.md) A1-A2.

## 지식 시각화 (6종, `artifacts/`)

같은 인용 데이터를 거시→미시로 표현한 자체완결 HTML입니다. 인용 ID의 데이터 존재는 검사하지만,
생성 서사의 주장 지지는 별도 검토 대상입니다. 브라우저로 열면 끝이며 서버·CDN은 불필요합니다.

| 아티팩트 | 내용 |
|---|---|
| `cluster_map.html` 🗺️ | 40 micro-cluster 주제 지도 (주제/시간축/임팩트 토글) |
| `theme_alluvial.html` 🌿 | 상위 주제군 7개 개요와 98/148개 세부 군집 탐색 |
| `knowledge_sankey.html` 🌊 | 후속 시기별 선행 인용 구성비와 10개 원시 시기쌍 흐름 |
| `research_timeline.html` 🕰️ | SPC 중심경로 기반 시대 서사 |
| `knowledge_flow.html` 🧬 | 논문 단위 인용 계보 |
| `flow_dossier.html` 📖 | 논문 클릭 → 근거 기반 dossier |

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

## 워크샵 (Colab T4, 한국어)

| 노트북 | 시간 | 내용 |
|---|---|---|
| [`workshop/scisci_rag_workshop.ipynb`](workshop/scisci_rag_workshop.ipynb) | 1시간 | RAG 파이프라인을 밑바닥부터: 임베딩→하이브리드→리랭커→평가 + 실패 박물관 |
| [`workshop/scisci_finetune_workshop.ipynb`](workshop/scisci_finetune_workshop.ipynb) | 30분 | QLoRA 행동 파인튜닝: before/after A/B + 프롬프트 vs FT + 정직성 세금 |
| [`colab_run.ipynb`](colab_run.ipynb) | ~25분 | 패키지 전체 부트스트랩 (실습이 아니라 실사용) |

둘 다 headless 실행으로 검증됨. 30분 QLoRA가 풀런과 동급인 이유(LoRA 조기 포화)까지
노트북 안에서 실측합니다.

## 프로젝트 여정과 배움

이 레포의 절반은 "안 되는 걸 확인한 기록"이고, 그게 최종 설계를 만들었습니다:

- [`docs/JOURNEY.md`](docs/JOURNEY.md) — 만들어진 과정 (질문→검증→기각/채택의 결정 저널, 9 Phase)
- [`docs/LESSONS.md`](docs/LESSONS.md) — **실패에서 배운 것들**: 기각된 기법(가설→실측→메커니즘),
  데이터·검토·엔지니어링 함정
- `experiments/` — 기각을 뒷받침하는 일회성 probe·음성결과 (결론은 `experiments/README.md`)

## 저장소 구조

- `scisci/` — 재현 파이프라인 (핵심만 30개 모듈)
- `experiments/` — 최종 설계를 만든 probe·음성결과·폐기 버전 (증거 보존, 배포 대상 아님)
- `artifacts/` — 6개 시각화 HTML · `data/eval`·`data/viz` — 재현 결과 (나머지 data는
  gitignore, `data/README.md`로 재생성) · `docs/` — 여정·교훈 · `workshop/` — 실습

## 라이선스

MIT — [`LICENSE`](LICENSE). 코퍼스 메타데이터는 OpenAlex(CC0), 인용 문맥은
Semantic Scholar API 약관을 따릅니다.
