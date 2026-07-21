# 1시간 실습: 소형 LLM + RAG 연구비서 (강사용 노트)

`scisci_rag_workshop.ipynb` — Google Colab (T4 GPU) 대상, 한국어, 연구자/대학원생용.

**Part 2**: `scisci_finetune_workshop.ipynb` — 30분 QLoRA 파인튜닝 실습 (T4, 12셀,
로컬 헤드리스 전량 실행 검증). 필요 파일: `sft_workshop.jsonl`(600쌍, 동봉).
데모 질문은 실측에서 선별(base 0점→FT 2점 사례). MAX_STEPS=58(30분) 권장, 빠듯하면 30.

## 사전 준비 (강사)

1. 노트북을 Colab에 업로드하고 **처음부터 끝까지 한 번 실행**해서 소요시간 확인
   (전체 런타임 약 12~15분; 나머지는 설명과 실습 시간)
2. 참가자 배포: GitHub나 Drive 링크로 노트북 공유 → "런타임 유형 = T4 GPU" 안내
3. OpenAlex는 API 키가 필요 없지만, `MAILTO` 변수를 본인 이메일로 바꾸라고 안내
   (polite pool — 속도 제한 완화)

## 시간 배분과 진행 팁

| 구간 | 시간 | 진행 팁 |
|---|---|---|
| 개념 | 5분 | "여러분 논문 1만 편을 모델에 암기시킬 수 있을까?"로 시작 |
| Part 1 수집 | 10분 | **동명이인 사고 사례가 하이라이트** — 셀 실행 결과에서 검증 탈락 수를 같이 확인 |
| Part 2 인덱스 | 10분 | 임베딩 도는 동안(1-2분) "그래프가 공짜"인 이유 설명 |
| Part 3 검색 | 15분 | 참가자가 자기 질문 넣는 시간을 충분히. 한국어 질문 시연 필수 |
| Part 4 생성 | 10분 | 모델 로드(3-4분) 동안 RAG 유/무 예상을 먼저 물어보기 |
| Part 5 평가 | 10분 | 실제 실험 수치 테이블이 메시지의 핵심: "4B+RAG ≈ 80B+RAG" |

## 자주 나오는 질문

- **"내 분야로 바꾸려면?"** → `api.openalex.org/topics?search=키워드`로 토픽 ID 찾고,
  Part 1의 필터만 교체. 시드 저자 검증 기관 리스트도 함께 수정
- **"한국어 논문은?"** → OpenAlex가 KCI를 일부 수록. bge-m3는 한국어 지원.
  다만 초록 보유율이 낮아 본문 확보 전략 필요
- **"Colab 없이 로컬에서?"** → GPU 8GB면 가능(Qwen3-4B fp16). CPU만이면
  생성 모델을 Qwen3-1.7B로 교체 권장
- **"fine-tuning도 해보고 싶다"** → 원본 프로젝트의 `scisci/make_train_data.py`,
  `train_lora.py` 참고 (RAFT식 합성 QA + LoRA). **T4에서는 `--qlora` 플래그로 가능**
  (4-bit QLoRA, peak 5.2GB 실측, 예상 ~1.5시간; **30분/58 steps만 해도 full과 동급 효과 실측** — 실습은 30분 권장). bf16 GPU(L4/A100/RTX40xx)는 기본 모드

## 원본 프로젝트

실습에서 언급되는 실패 사례들(동명이인·정직성 세금 등)의 전체 목록: [`docs/LESSONS.md`](../docs/LESSONS.md)

이 실습은 `1.4.1.1.RAG-mLLM` 프로젝트의 축소판입니다:
- 실제 코퍼스 8,449편 (실습은 ~2,500편)
- 실제 평가: 40문항, LLM 심판, 오염 재검토 1회 (실습은 hit@8 5문항)
- 진행 중: RAFT식 LoRA fine-tuning 4원 비교

노트북 수정 후 재생성: `python3 workshop/build_notebook.py`
