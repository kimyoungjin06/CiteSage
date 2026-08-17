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
| `viz/` | **yes** | flow/timeline/cluster/period-theme/citation-composition JSON (`build_flow_graph.py`, `make temporal-artifacts` etc.) |

## Rebuild from zero

```bash
make setup                                   # deps + doctor
uv run python scisci/fetch_openalex_corpus.py
uv run python scisci/build_index.py
uv run python scisci/build_chunk_index.py    # needs PDFs; optional
uv run python scisci/ask.py "your question"
```

`kriss-chem`의 현재 fetch 스크립트는 기존 JSONL이 있으면 그 레코드를 먼저 읽고 신규 ID만
추가한다. 따라서 필터 수정 후 같은 파일에 재실행하는 것은 **clean rebuild가 아니다**. 알려진
source identity 오류를 교정할 때는 기존 스냅샷을 보존하고 별도 clean data root에서 새로 수집한
뒤, [`KRISS_METHOD_AND_MONITORING.md`](../docs/KRISS_METHOD_AND_MONITORING.md)의 게이트를
통과한 스냅샷만 승격한다.

`viz/`의 추적 JSON만으로 원 코퍼스 없이 공개 `artifacts/` HTML 7개를 다시 그릴 수 있다.
이는 **public render 재현**이며 분석 데이터의 clean rebuild가 아니다.

```bash
make build-public-artifacts   # 추적 JSON → 공개 HTML 7개
make verify-artifacts         # 문서·데이터·public build 계약 검사
```

원자료에서 추적 계약 자체를 갱신하는 명령은 별도이며 로컬 코퍼스가 없으면 실패한다.

```bash
make refresh-alluvial-hierarchy      # 원 코퍼스·임베딩 → 시기별 상위 주제 계층 JSON
make refresh-period-citation-data   # 원 코퍼스 → 시기 인용 JSON v3
make refresh-reviewed-demo-data     # 원 코퍼스 대조 → 검토 답변 JSON v1
```

시기 기반 공개 화면은 다음 두 계약 파일을 사용한다.

- `alluvial_hierarchy.json`: 기본 98개·세분 148개 시기별 군집을 검토한 상위 주제군 7개에
  전수 매핑하고, 각 열의 실제 관측 연도 범위와 시기별 총논문을 구성비 분모로 고정한
  화면 탐색용 계층. 현재 기준 군집은 교정 전 스냅샷에 고정되어 있으므로 clean
  rebuild 뒤에는 앵커와 명칭을 다시 검토해야 한다.
- `period_citation_composition.json`: 후속 시기별 선행 시기 구성비와 10개 원시 시기쌍.
  v3는 정확한 연도와 시기 구간 관계를 분리해 시기 간·과거 연도, 같은 시기·과거 연도,
  같은 연도, 문헌 집합 밖, 같은 시기·미래 연도, 뒤 시기·미래 연도, 연도 누락의 일곱
  상호 배타적 분모를 보존한다.

```bash
make temporal-artifacts
make verify-artifacts
```
