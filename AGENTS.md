# AGENTS.md — CiteSage (SciSci Mini Assistant)

이 파일은 **모든 코딩 에이전트**(Claude Code, Codex, Gemini CLI, Cursor 등)를 위한
프로젝트 지침입니다. CLAUDE.md·GEMINI.md는 이 파일의 심볼릭 링크입니다.

## 반드시 지킬 규약

### 1. 결정 저널 유지 (가장 중요)
이 프로젝트는 `docs/JOURNEY.md`를 결정 저널(위키)로 유지한다.
**의미 있는 실험 결과·설계 결정·방향 전환이 확정되면**, 작업 마무리 시점에
해당 Phase에 항목을 추가하거나 새 Phase를 만들어 갱신할 것.

- 형식: **사용자 질문 앵커 → 시도 → 수치 → 채택/기각**
- **기각된 시도도 반드시 기록** ("기각된 것들의 명예의 전당" 표)
- 큰 마일스톤이면 "최종 도달점" 표도 갱신
- **교훈이 될 실패**(기법 기각·데이터 함정·엔지니어링 버그)는 `docs/LESSONS.md`에도 추가

### 2. 근거(grounding) 원칙
모든 답변·서사·시각화는 **실제 인용 기록에 앵커링**한다. LLM이 관계·논문을
지어내게 하지 말 것. 서사 생성 시 "제공된 논문만 [Wxxx]로 인용, 없으면 없다고
말하라"를 프롬프트에 명시한다.

### 3. FT의 역할 경계
Fine-tuning(LoRA 어댑터)은 **행동 학습 전용**이다: 인용 습관·거부(정직성)·문체.
지식은 인덱스가 담당한다. **새 논문 추가 시 재학습 금지** — `make update`
(fetch→reindex→청크 증분)로 충분. 거부 데이터 없는 FT는 정직성을 파괴한다(실측 0.00).

### 4. 짓기 전에 검증
새 검색 기법·구조를 추가하기 전에 (a) 실수요 확인, (b) 값싼 베이스라인과 A/B.
현재 기본값(하이브리드+리랭커+청킹)은 hard-eval로 검증된 것 — 이를 넘는다는
증거 없이 바꾸지 말 것. 일회성 검증 스크립트는 `experiments/`에 두고
`experiments/README.md`에 결론을 기록한다.

## 프로젝트 개요

최소 비용 개인 연구비서 (Science of Science 도메인): 하이브리드 RAG(bge-m3+BM25+
리랭커+PDF청크) + 소형 LLM(4B) + 인용 기록 기반 지식 시각화 6종.
설계 원칙: **지능은 최소, 구조는 최대**.

## 실행 방법

```bash
make doctor                   # 환경 진단 (LLM 엔드포인트·GPU·데이터)
make ask Q="질문"             # CLI 단발 질의
make serve                    # 웹 UI (localhost:8020)
uv run python scisci/<script>.py   # 개별 파이프라인 스크립트
```

- 설정: `scisci/scisci_config.py` 중앙화, `SCISCI_*` 환경변수로 오버라이드
  (`.env.example` 참고). LLM은 OpenAI 호환 엔드포인트 아무거나.
- 대용량 데이터(data/pdfs, data/index, data/corpus, models)는 git 제외 —
  재생성 방법은 `data/README.md`.

## 구조

- `scisci/` — 재현 파이프라인 (핵심 30개 모듈)
- `experiments/` — 일회성 probe·음성결과 (증거 보존)
- `artifacts/` — 시각화 HTML 6종 · `docs/JOURNEY.md` — 결정 저널
- `workshop/` — Colab 실습 노트북

상세 배경·평가 수치·기각된 접근들: `README.md`와 `docs/JOURNEY.md`.
