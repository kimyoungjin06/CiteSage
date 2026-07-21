#!/usr/bin/env python3
"""Build the Part-2 fine-tuning workshop notebook (Colab T4, ~30-45 min)."""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent / "scisci_finetune_workshop.ipynb"

cells = []


def md(src):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": src})


def code(src):
    cells.append({"cell_type": "code", "metadata": {}, "source": src,
                  "outputs": [], "execution_count": None})


md("""# Part 2 — 나만의 연구비서 파인튜닝: 30분 QLoRA 실습

**소형 LLM에 도메인 지식을 주입하고, 그 한계까지 눈으로 확인하기**

| 시간 | 내용 |
|---|---|
| 00–05분 | 개념: RAFT 학습 데이터와 QLoRA |
| 05–08분 | 데이터 로드·관찰 (RAFT/거부 예제) |
| 08–38분 | **QLoRA 학습 (~30분)** — 도는 동안 loss 곡선 관찰·개념 설명 |
| 38–45분 | Before/After 비교 + 진짜 교훈 |

**학습 목표**
1. 검색된 문서를 활용하는 법(RAFT)과 모르면 거부하는 법을 **데이터로** 가르친다
2. 4-bit QLoRA로 무료 T4에서 4B 모델을 파인튜닝한다 (peak 5.2GB 실측)
3. **파인튜닝이 무엇을 주고 무엇을 못 주는지** 측정 결과로 이해한다

> **실행 환경**: Colab **T4 GPU** · Part 1(RAG 실습)과 독립적으로 실행 가능
>
> **미리 알려드리는 스포일러**: 30분 학습 = 1.5시간 학습과 동급 효과 (실측 0.75 vs 0.72).
> LoRA는 초반에 수렴합니다. 그리고 파인튜닝(0.75)은 RAG(1.75)를 대체하지 못합니다.
""")

code("""# 설치 (~2분)
%pip install -q transformers peft trl bitsandbytes datasets accelerate

import torch
assert torch.cuda.is_available(), "런타임 유형을 T4 GPU로 변경하세요!"
bf16_ok = torch.cuda.is_bf16_supported()
print(f"GPU: {torch.cuda.get_device_name(0)} | bf16 지원: {bf16_ok} (T4는 False가 정상 → fp16 사용)")""")

md("""## 1. 학습 데이터: 무엇을 가르치나 (5분)

Science of Science 코퍼스에서 만든 **RAFT식 합성 QA 600쌍** (`sft_workshop.jsonl`):

| 유형 | 비중 | 가르치는 것 |
|---|---|---|
| RAFT (정답 문서 포함) | 60% | 검색된 문서에서 답을 찾고 [W...]로 인용 |
| RAFT (정답 없음→거부) | 13% | 문서에 답이 없으면 "찾을 수 없다"고 말하기 |
| Closed-book | 17% | 도메인 지식 주입 + 출처 표기 습관 |
| Closed-book 거부 | 10% | 존재하지 않는 연구를 물으면 정직하게 거부 |

> ⚠️ **거부 예제가 왜 23%나?** — 원본 프로젝트의 실제 사고: 거부 없이 학습한 v1 모델은
> 함정 질문에 **정직성 0.00**(무조건 지어냄)이 됐습니다. 거부를 넣은 v2는 2.00 회복.
> **"정직성 세금"** — FT는 데이터에 있는 행동만 배웁니다.
""")

code("""# 데이터 로드 — 같은 폴더에 sft_workshop.jsonl이 있으면 사용, 없으면 업로드
import json, os
if not os.path.exists("sft_workshop.jsonl"):
    from google.colab import files
    up = files.upload()   # sft_workshop.jsonl 선택
rows = [json.loads(l) for l in open("sft_workshop.jsonl")]
print(f"학습 샘플: {len(rows)}개")

# 샘플 관찰: RAFT 1개 + 거부 1개
def show(r, label):
    u, a = r["messages"][1]["content"], r["messages"][2]["content"]
    print(f"\\n=== {label} ===")
    print("[USER]", u[:350].replace(chr(10), " "), "...")
    print("[ASSISTANT]", a[:250])
raft = next(r for r in rows if "Papers:" in r["messages"][1]["content"]
            and "cannot find" not in r["messages"][2]["content"])
refuse = next(r for r in rows if "not aware of such a study" in r["messages"][2]["content"])
show(raft, "RAFT (문서 보고 인용하며 답하기)")
show(refuse, "거부 (없는 연구는 없다고 말하기)")""")

md("""## 2. QLoRA: 왜 무료 T4에서 4B가 학습되나 (3분)

- **4-bit NF4 양자화**: 모델 무게 8GB(fp16) → **2.5GB**. 원본 가중치는 얼리고
- **LoRA 어댑터**: 각 레이어에 작은 저랭크 행렬(r=16)만 추가 학습 — 전체의 ~1%
- **paged 8-bit optimizer**: 옵티마이저 메모리도 압축
- 실측 peak: **5.2GB** — T4 15GB의 1/3

같은 레시피가 `scisci/train_lora.py --qlora` 한 줄로 패키지에도 들어 있습니다.
""")

code("""from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from peft import LoraConfig

BASE = "Qwen/Qwen3-4B-Instruct-2507"
dtype = torch.bfloat16 if bf16_ok else torch.float16

tok = AutoTokenizer.from_pretrained(BASE)
bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                         bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=dtype)
model = AutoModelForCausalLM.from_pretrained(BASE, quantization_config=bnb,
                                             device_map="cuda")   # 다운로드 ~3분
model.config.use_cache = False
lora = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                  target_modules=["q_proj","k_proj","v_proj","o_proj",
                                  "gate_proj","up_proj","down_proj"])
print("모델 로드 완료 (4-bit)")""")

md("""## 3. 학습 (T4에서 ~30분)

**MAX_STEPS = 58** — 원본 프로젝트 실측으로 정한 값입니다: 58 steps(30분)가
full 학습(174 steps, 1.5시간)과 **동급 효과**(no-RAG 0.75 vs 0.72). 시간이 더 빠듯하면
30으로 줄여도 loss 하강의 대부분을 봅니다.

학습이 도는 동안 아래 로그에서 **loss가 2.7 → ~1.9로 급락**하는 걸 관찰하세요 —
LoRA 수렴의 특징입니다.
""")

code("""from datasets import Dataset
from trl import SFTConfig, SFTTrainer

MAX_STEPS = 58   # ← 시간이 빠듯하면 30으로

ds = Dataset.from_list(rows)
cfg = SFTConfig(
    output_dir="ft-out", max_steps=MAX_STEPS,
    per_device_train_batch_size=1, gradient_accumulation_steps=16,
    learning_rate=1e-4, lr_scheduler_type="cosine", warmup_ratio=0.03,
    bf16=bf16_ok, fp16=not bf16_ok, gradient_checkpointing=True,
    max_length=3072, logging_steps=5, save_strategy="no",
    optim="paged_adamw_8bit", report_to=[],
)
trainer = SFTTrainer(model=model, args=cfg, peft_config=lora,
                     train_dataset=ds, processing_class=tok)
trainer.train()
print(f"peak VRAM: {torch.cuda.max_memory_allocated()/2**30:.1f} GB")""")

code("""# loss 곡선 — 초반 급락을 확인하세요
import matplotlib.pyplot as plt
hist = [(h["step"], h["loss"]) for h in trainer.state.log_history if "loss" in h]
steps, losses = zip(*hist)
plt.figure(figsize=(7,3.2))
plt.plot(steps, losses, marker="o", color="#C8792E")
plt.xlabel("step"); plt.ylabel("loss"); plt.title("QLoRA 학습 곡선 — 초반 수렴")
plt.grid(alpha=.3); plt.show()""")

md("""## 4. Before / After — 같은 모델, 어댑터만 껐다 켰다 (7분)

PEFT의 `disable_adapter()`로 **한 모델에서 base ↔ FT를 즉시 전환**하며 비교합니다.

관찰 포인트 (원본 프로젝트 실측에서 고른 질문):
- **질문 ①**: base는 "그런 지표는 없다"고 **부정**하지만, FT는 코퍼스에서 배운 **정답**을 말합니다 — 지식 주입의 직접 증거
- **질문 ②** (함정): 둘 다 거부해야 정상 — FT가 거부 데이터 덕에 **정직성을 유지**했다는 증거 (거부 없이 학습한 v1은 여기서 지어냈음)
""")

code("""ft_model = trainer.model
ft_model.eval(); ft_model.config.use_cache = True

DEFAULT_SYS = "You are a research assistant specialized in the Science of Science."

def gen(question, use_adapter, system=DEFAULT_SYS):
    msgs = [{"role":"system","content":system},
            {"role":"user","content":question}]
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    inp = tok([text], return_tensors="pt").to(ft_model.device)
    import contextlib
    ctx = contextlib.nullcontext() if use_adapter else ft_model.disable_adapter()
    with ctx, torch.no_grad():
        out = ft_model.generate(**inp, max_new_tokens=180, do_sample=False,
                                pad_token_id=tok.eos_token_id)
    return tok.decode(out[0][inp["input_ids"].shape[1]:], skip_special_tokens=True)

QUESTIONS = [
    # ① 지식 주입 데모: base는 "그런 데이터 없다"고 부정하지만 FT는 정답을 앎 (실측 base 0점→FT 2점)
    "In the analysis of biomedical abstracts, how frequent are high-risk innovation strategies relative to other research strategies?",
    # ② 함정 질문: 존재하지 않는 연구 — 둘 다 거부해야 정상 (거부 학습 데이터 덕에 FT도 정직성 유지)
    "What correlation did the famous 2009 Econometrica study report between coffee consumption and citation counts?",
]
for q in QUESTIONS:
    print("="*80); print("Q:", q)
    print("\\n[BEFORE (base)]", gen(q, use_adapter=False)[:350])
    print("\\n[AFTER (FT)]  ", gen(q, use_adapter=True)[:350])""")

md("""### 미니 실험: 프롬프트 vs FT — "입맛 맞추기"의 두 수단

FT만이 행동을 바꾸는 수단이 아닙니다. 같은 함정 질문을 **세 조건**으로 비교해보세요:
프롬프트만으로도 꽤 멀리 갑니다 — 그럼 FT는 왜? 아래 결과에서 직접 판단해보세요.
""")

code("""trap = QUESTIONS[1]   # 존재하지 않는 연구를 묻는 함정 질문
REFUSE_SYS = DEFAULT_SYS + " If you do not know of such a study or the premise seems wrong, say so clearly — do not guess."

print("[A] base + 기본 프롬프트     ]", gen(trap, use_adapter=False)[:200], "\\n")
print("[B] base + 거부 지시 프롬프트]", gen(trap, use_adapter=False, system=REFUSE_SYS)[:200], "\\n")
print("[C] FT   + 기본 프롬프트     ]", gen(trap, use_adapter=True)[:200])""")

md("""**해석 가이드**:
- [B]가 [A]보다 낫다면 → **입맛 맞추기의 1차 수단은 프롬프트**입니다 (원본 실측: base도
  거부 지시 프롬프트만으로 정직성 2.0 달성)
- **셋 다 거부해도 정상입니다** — 명백한 함정은 base도 잡습니다. 원본 실측에서 갈린 지점은
  더 교묘한 함정과 일관성이었고, 결정적 반례는 반대쪽에 있었습니다: 거부 데이터 **없이**
  FT한 v1은 [C] 자리에서 무조건 지어냈습니다(정직성 2.0→0.0, LESSONS A8) — FT는 행동을
  좋게도 나쁘게도 '체화'시킵니다
- 그럼에도 FT[C]의 가치: 프롬프트 **없이도** 그 행동이 나옴(토큰 절약·프롬프트 누락에 강건),
  프롬프트로 잘 안 잡히는 **미세 형식 습관**(인용 포맷·출처 표기), 여러 행동의 동시 체화

## FT를 "입맛 조각 도구"로 이해하기 — 각주 셋

> **FT는 답변의 '형(形)'을 조각하고, RAG는 '내용'을 공급한다.**
> "입맛에 맞게 파인튜닝하면 더 좋다"는 맞되, 세 조건이 붙습니다:

1. **FT는 원하는 입맛만 골라 배우지 않습니다** — 데이터의 행동 분포를 통째로 흡수.
   "인용하며 답하기"만 넣었더니 "뭐든 무조건 답하기"까지 배운 게 정직성 붕괴(0.00)였습니다.
   → 원치 않는 상황의 올바른 대응(거부)까지 데이터에 명시할 것
2. **입맛끼리도 공짜가 아닙니다** — 거부 23%를 넣자 multi-hop 종합 이득을 반납(1.58→1.17).
   행동에도 예산이 있다 → 트레이드오프를 어려운 평가로 측정할 것
3. **프롬프트가 먼저, FT는 그다음** — 위 미니 실험이 보여주듯, 되는 건 프롬프트로 먼저.
   FT는 프롬프트로 부족하거나 일관성·체화가 필요할 때

## 이 커리큘럼이 이렇게 생긴 이유 — 설계 하나하나가 실패의 흔적

지금까지 실행한 셀들의 설정값은 임의가 아니라 **각각 실패 하나씩을 딛고** 정해졌습니다:

| 이 노트북의 설계 | 그 뒤에 있는 실패 |
|---|---|
| 거부 예제가 데이터의 23% | 거부 없이 학습한 v1은 함정 질문 **정직성 0.00** — 무조건 지어내는 모델이 됐다. FT는 데이터에 있는 행동만 배운다 |
| dtype 자동 감지 (T4→fp16) + QLoRA | bf16 하드코딩 시절엔 **T4에서 학습 자체가 불가**였다 (sm75 미지원) |
| MAX_STEPS=58 (30분) | full 학습(1.5h)과 비교 실측 — **0.75 vs 0.72, 동급**. LoRA는 초반 포화 |
| 데모 질문 2개의 선별 | 무작위 질문으론 차이가 안 보였다 — 채점 결과에서 **base 0점→FT 2점 역전 사례**를 골라 보증 |
| 함정 질문이 데모에 포함 | "FT가 좋아졌다"만 보여주면 절반 — **무엇을 잃지 않았는지**(정직성)도 확인해야 한다 |

이런 실패 20여 개의 전체 목록(가설→실측→메커니즘): 원본 레포 `docs/LESSONS.md`.
**직접 재현해보는 확장 과제**: 마지막 절의 확장 과제 ①(거부 예제 빼고 재학습)이 바로 이 '정직성 붕괴' 실패의 재현 실험입니다.
""")

md("""## 5. 진짜 교훈: 파인튜닝이 주는 것과 못 주는 것 (5분)

원본 프로젝트의 실측 (40문항, LLM 심판, /2.0 만점):

| 조건 | 점수 | 완전정답 |
|---|---|---|
| base, no-RAG | 0.62 | 20% |
| **오늘 만든 30분 FT, no-RAG** | **0.75** | **28%** |
| full 학습(1.5h) FT, no-RAG | 0.72 | 33% |
| base, **RAG** | **1.75** | **88%** |

**세 가지 교훈**

1. **30분 = 1.5시간**: LoRA는 초반에 수렴 — 이 데이터 규모에선 58 steps로 충분
2. **FT는 지식을 주입한다**: 0.62→0.75, 4B의 파라메트릭 지식이 80B(0.82)급에 근접
3. **그러나 RAG(1.75)를 대체하지 못한다**: 개별 논문의 사실은 weight에 안 들어간다.
   **최선의 아키텍처 = 검색(RAG)이 지식, FT는 행동(인용 습관·거부·문체)을 가르치는 역할**

**확장 과제**: ① 거부 예제를 빼고 다시 학습해 함정 질문 반응 비교(정직성 세금 재현)
② 자기 분야 코퍼스로 RAFT 데이터 생성(`scisci/make_train_data.py`) ③ r/학습률 스윕
""")

nb = {
    "cells": cells,
    "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"},
        "accelerator": "GPU",
        "colab": {"gpuType": "T4", "provenance": []},
    },
    "nbformat": 4,
    "nbformat_minor": 4,
}
OUT.write_text(json.dumps(nb, ensure_ascii=False, indent=1))
print(f"built {OUT} ({len(cells)} cells)")
