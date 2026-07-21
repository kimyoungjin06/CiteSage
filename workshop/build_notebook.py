#!/usr/bin/env python3
"""Build the 1-hour workshop notebook (Colab-ready, Korean)."""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent / "scisci_rag_workshop.ipynb"

cells = []


def md(src):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": src})


def code(src):
    cells.append({"cell_type": "code", "metadata": {}, "source": src,
                  "outputs": [], "execution_count": None})


md("""# 나만의 연구비서 만들기: 소형 LLM + RAG 1시간 실습

**Science of Science 문헌 데이터로 만드는 개인 연구 QA 시스템**

| 시간 | 내용 |
|---|---|
| 00–05분 | 개념: 왜 "작은 모델 + 좋은 구조"인가 |
| 05–15분 | Part 1. OpenAlex에서 도메인 코퍼스 수집 |
| 15–25분 | Part 2. 인덱스 3종: 벡터·BM25·인용그래프 |
| 25–40분 | Part 3. 하이브리드 검색 + 그래프 확장 |
| 40–50분 | Part 4. 소형 LLM으로 답변 생성 — RAG 유/무 비교 |
| 50–60분 | Part 5. 미니 평가 + 실제 실험 결과 + 확장 방향 |

**학습 목표**
1. 검색(RAG)과 파라메트릭 지식(fine-tuning)의 역할 분담을 실험으로 이해한다
2. LLM 없이도 메타데이터로 지식그래프를 공짜로 만드는 법을 익힌다
3. 실데이터의 함정(저자 동명이인, 평가셋 오염)을 직접 확인한다

> **실행 환경**: Google Colab, 런타임 유형을 **T4 GPU**로 설정하세요
> (런타임 → 런타임 유형 변경 → T4 GPU)
""")

md("""## 0. 개념: 지능은 최소, 구조는 최대 (5분)

**질문**: 논문 수천 편에 대해 답하는 비서를 만들 때, 그 지식은 어디에 있어야 할까?

| 지식의 종류 | 어디에 담나 | 왜 |
|---|---|---|
| 분야 용어, 추론 패턴, 답변 스타일 | 모델 weight (fine-tuning) | 매번 검색할 필요 없는 "체화된" 능력 |
| 개별 논문의 주장, 수치, 출처 | 외부 인덱스 (RAG) | weight는 한 번 본 사실을 암기하지 못하고, 출처 복원이 불가능 |

**문헌의 합의** (2024–2026):
- 개별 문서의 사실 → 모델 크기와 무관하게 검색 필수 ([Ovadia et al., EMNLP 2024](https://aclanthology.org/2024.emnlp-main.15/))
- 도메인 추론력 → fine-tuning이 효과적, 8B가 GPT-4o급 가능 ([AstroSage](https://pmc.ncbi.nlm.nih.gov/articles/PMC12012197/))
- 소형 모델은 언어능력이 약하므로 **그래프 구조가 탐색을 대신**해야 ([MiniRAG](https://arxiv.org/abs/2501.06713))
- 최선은 결합: 검색 결과를 잘 쓰도록 fine-tuning ([RAFT](https://arxiv.org/abs/2403.10131))

오늘 우리는 이 중 **RAG 파이프라인**을 바닥부터 만들고, 마지막에 fine-tuning 실험 결과를 살펴봅니다.
""")

code("""# 설치 (약 2분) — Colab 기본 환경 기준
%pip install -q sentence-transformers bm25s networkx

import torch
assert torch.cuda.is_available(), "런타임 유형을 T4 GPU로 변경하세요!"
print(f"GPU: {torch.cuda.get_device_name(0)}")""")

md("""## Part 1. 도메인 코퍼스 수집 (10분)

[OpenAlex](https://openalex.org)는 2.5억 편의 논문 메타데이터를 무료 API로 제공합니다.
Science of Science 분야의 코퍼스를 이렇게 설계합니다:

1. **토픽 슬라이스**: T10102 (scientometrics), 인용 100회 이상 → 분야의 정전(canon)
2. **시드 저자**: 다슌 왕(Dashun Wang), 제임스 에반스(James A. Evans) — 분야 대표 연구그룹

> ⚠️ **실전의 함정 — 동명이인**: OpenAlex의 "James Evans" 프로필에는 시카고대의
> 계산사회학자와 **맨체스터대의 도시지리학자**가 섞여 있습니다. 실제로 이 실습의
> 원본 프로젝트에서 시드 722편 중 **482편이 다른 사람의 논문**이었습니다 (1947년
> 통증의학 논문까지!). 해결책: 논문마다 저자의 **소속기관을 검증**합니다.
""")

code("""import json, time, urllib.parse, urllib.request

MAILTO = "your-email@example.com"  # OpenAlex polite pool — 본인 이메일로 바꾸세요

def openalex_works(filter_str, max_pages=10):
    \"\"\"OpenAlex works API를 cursor 페이징으로 순회\"\"\"
    results, cursor = [], "*"
    fields = "id,doi,title,display_name,publication_year,cited_by_count,authorships,primary_location,topics,abstract_inverted_index,referenced_works"
    for _ in range(max_pages):
        params = {"filter": filter_str, "per-page": "200", "cursor": cursor,
                  "select": fields, "mailto": MAILTO}
        url = f"https://api.openalex.org/works?{urllib.parse.urlencode(params)}"
        with urllib.request.urlopen(url, timeout=60) as r:
            data = json.load(r)
        results += data["results"]
        cursor = data["meta"].get("next_cursor")
        if not cursor:
            break
        time.sleep(0.15)
    return results

# 1) 토픽 슬라이스: scientometrics 정전 (~2,300편)
topic_works = openalex_works(
    "topics.id:T10102,cited_by_count:>99,from_publication_date:2000-01-01", max_pages=12)
print(f"토픽 슬라이스: {len(topic_works)}편")""")

code("""# 2) 시드 저자 — 논문별 소속기관 검증 (동명이인 방어!)
SEEDS = {"A5002041772": "Dashun Wang", "A5076633756": "James A. Evans",
         "A5043251311": "James Evans"}
OK_INST = ["northwestern", "northeastern", "ibm", "pennsylvania state",
           "university of chicago", "stanford", "santa fe", "harvard"]

seed_works_raw = openalex_works("author.id:" + "|".join(SEEDS), max_pages=5)

def is_verified(work):
    for a in work.get("authorships") or []:
        aid = ((a.get("author") or {}).get("id") or "").rsplit("/", 1)[-1]
        if aid in SEEDS:
            for inst in a.get("institutions") or []:
                if any(ok in inst["display_name"].lower() for ok in OK_INST):
                    return True
    return False

seed_works = [w for w in seed_works_raw if is_verified(w)]
print(f"시드 저자: {len(seed_works_raw)}편 중 소속 검증 통과 {len(seed_works)}편")
print("→ 나머지는 대부분 맨체스터의 지리학자 James Evans!")""")

code("""# 3) 병합 + 초록 복원
# OpenAlex는 초록을 '역색인(inverted index)'으로 제공합니다 (저작권 우회 목적).
# {"the": [0, 5], "science": [1]} → 위치별로 단어를 재배열하면 원문 복원
def reconstruct_abstract(inv):
    if not inv:
        return None
    pos = {i: w for w, idxs in inv.items() for i in idxs}
    return " ".join(pos[i] for i in sorted(pos))

corpus = {}
for w in seed_works + topic_works:
    wid = w["id"].rsplit("/", 1)[-1]
    if wid in corpus:
        continue
    src = (w.get("primary_location") or {}).get("source") or {}
    corpus[wid] = {
        "id": wid,
        "title": w.get("display_name"),
        "year": w.get("publication_year"),
        "cited": w.get("cited_by_count"),
        "venue": src.get("display_name"),
        "authors": [a["author"]["display_name"] for a in (w.get("authorships") or [])
                    if a.get("author")][:10],
        "abstract": reconstruct_abstract(w.get("abstract_inverted_index")),
        "refs": [r.rsplit("/", 1)[-1] for r in (w.get("referenced_works") or [])],
    }

docs = list(corpus.values())
n_abs = sum(1 for d in docs if d["abstract"])
print(f"코퍼스: {len(docs)}편 (초록 보유 {n_abs}편, {n_abs/len(docs):.0%})")""")

md("""## Part 2. 인덱스 3종 만들기 (10분)

소형 모델이 못 하는 일을 구조가 대신합니다. 세 인덱스는 서로 다른 질문에 강합니다:

| 인덱스 | 강한 질문 | 원리 |
|---|---|---|
| **벡터 (bge-m3)** | 의미가 비슷한 질문 ("팀 규모와 혁신") | 다국어 임베딩 유사도 |
| **BM25** | 정확한 용어 ("disruption index") | 어휘 매칭 |
| **인용그래프** | 관련 연구 확장 ("이 논문의 후속?") | 논문 간 인용 관계 |

**핵심 통찰**: GraphRAG는 보통 LLM으로 개체·관계를 추출하지만(비쌈!),
학술 데이터는 **저자·인용·토픽이 이미 메타데이터에 있어서 그래프가 공짜**입니다.
""")

code("""# 벡터 인덱스: bge-m3 (다국어 — 한국어 질문도 OK)
import numpy as np
from sentence_transformers import SentenceTransformer

encoder = SentenceTransformer("BAAI/bge-m3")
encoder.max_seq_length = 512

texts = [(d["title"] or "") + ". " + (d["abstract"] or "") for d in docs]
emb = encoder.encode(texts, batch_size=16, normalize_embeddings=True,
                     show_progress_bar=True)
ids = [d["id"] for d in docs]
print(f"임베딩: {emb.shape}")  # T4에서 약 1-2분""")

code("""# BM25 + 인용그래프
import bm25s, networkx as nx

bm25 = bm25s.BM25()
bm25.index(bm25s.tokenize(texts, stopwords="en"))

G = nx.Graph()
in_corpus = set(corpus)
for d in docs:
    G.add_node(d["id"])
    for ref in d["refs"]:
        if ref in in_corpus:          # 코퍼스 내부 인용만
            G.add_edge(d["id"], ref)
print(f"인용그래프: {G.number_of_nodes()} 노드, {G.number_of_edges()} 엣지")""")

md("""## Part 3. 하이브리드 검색 + 그래프 확장 (15분)

1. 벡터와 BM25가 각자 top-30을 내고
2. **RRF (Reciprocal Rank Fusion)** 로 순위를 융합한 뒤 — 점수 스케일이 달라도 안전
3. 상위 결과의 **인용 이웃**에게 점수 일부를 전파합니다 (질문과 직접 매칭 안 되지만 인용으로 연결된 논문 구조)
""")

code("""def rrf(rank_lists, k=60):
    scores = {}
    for ranks in rank_lists:
        for pos, doc_id in enumerate(ranks):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + pos + 1)
    return scores

def retrieve(query, top_k=8):
    qv = encoder.encode([query], normalize_embeddings=True)[0]
    dense_rank = [ids[i] for i in np.argsort(emb @ qv)[::-1][:30]]
    res, _ = bm25.retrieve(bm25s.tokenize([query], stopwords="en"), k=30)
    bm25_rank = [ids[i] for i in res[0]]

    scores = rrf([dense_rank, bm25_rank])
    for s in sorted(scores, key=scores.get, reverse=True)[:10]:  # 그래프 확장
        for nb in (G.neighbors(s) if s in G else []):
            scores[nb] = scores.get(nb, 0.0) + 0.3 * scores[s]
    return sorted(scores, key=scores.get, reverse=True)[:top_k]

# 체험해보세요 — 한국어도 됩니다!
for wid in retrieve("why do small teams disrupt science?"):
    d = corpus[wid]
    print(f"  ({d['year']}) {d['title'][:75]}")""")

code("""# 🖐️ 직접 해보기: 본인 연구 관심사로 질문을 바꿔보세요
my_query = "how does funding affect scientific novelty?"   # ← 수정
for wid in retrieve(my_query):
    d = corpus[wid]
    print(f"  ({d['year']}, 인용 {d['cited']}) {d['title'][:70]}")""")

md("""## Part 4. 소형 LLM으로 답변 생성 (10분)

Qwen3-4B — 40억 파라미터, fp16으로 8GB, T4에 딱 맞습니다.
같은 질문을 **RAG 있이/없이** 물어서 차이를 직접 봅니다.
""")

code("""from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL = "Qwen/Qwen3-4B-Instruct-2507"
tok = AutoTokenizer.from_pretrained(MODEL)
llm = AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.float16,
                                           device_map="cuda")  # 약 3-4분
print("모델 로드 완료")""")

code("""def generate(messages, max_new_tokens=350):
    text = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tok([text], return_tensors="pt").to(llm.device)
    with torch.no_grad():
        out = llm.generate(**inputs, max_new_tokens=max_new_tokens,
                           do_sample=False, pad_token_id=tok.eos_token_id)
    return tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)

def ask(question, use_rag=True):
    if not use_rag:
        return generate([
            {"role": "system", "content": "You are a research assistant for the Science of Science. Answer concisely."},
            {"role": "user", "content": question}])
    hits = retrieve(question)
    ctx = "\\n\\n".join(
        f"[{w}] {corpus[w]['title']} ({corpus[w]['year']})\\n{(corpus[w]['abstract'] or '')[:1000]}"
        for w in hits)
    return generate([
        {"role": "system", "content": "Answer using ONLY the provided papers. Cite as [W...]. Answer in the question's language."},
        {"role": "user", "content": f"Papers:\\n\\n{ctx}\\n\\nQuestion: {question}"}])

q = "What is the relationship between team size and disruptive innovation?"
print("=== RAG 없이 ===");  print(ask(q, use_rag=False))
print("\\n=== RAG 켜고 ==="); print(ask(q, use_rag=True))""")

md("""## Part 5. 평가는 어떻게? + 실제 실험 결과 (10분)

### 미니 평가: 검색이 정답 논문을 찾는가 (hit@8)

전체 평가는 LLM 심판까지 필요하지만, 여기선 핵심 지표 하나만 확인합니다.
""")

code("""# 유명 논문 5편으로 만든 미니 평가셋: (질문, 정답 논문 ID)
mini_eval = [
    ("How does team size relate to disruption in science and technology?", "W2913773162"),
    ("What model predicts the long-term citation dynamics of individual papers?", "W2124689612"),
    ("Do atypical combinations of prior work predict high-impact science?", "W2066752129"),
    ("How does intellectual prominence relate to a scientist's career stage?", "W2793071066"),
    ("Does the growth of online journal access narrow or broaden citation patterns?", "W2125660293"),
]
hits = 0
for q, gold in mini_eval:
    got = retrieve(q)
    ok = gold in got
    hits += ok
    print(f"  {'✅' if ok else '❌'} {q[:60]}")
print(f"\\nhit@8 = {hits}/{len(mini_eval)}")""")

md("""### 실제 실험 결과 (같은 파이프라인, 코퍼스 8,449편 + 40문항 + LLM 심판)

| 모델 | no-RAG 평균(/2) | no-RAG 완전정답 | RAG 평균 | RAG 완전정답 |
|---|---|---|---|---|
| **Qwen3-4B** (오늘 쓴 모델) | 0.62 | 20% | **1.75** | **88%** |
| Qwen3-4B + **RAFT fine-tuning** | 0.72 | 33% | 1.80 | 88% |
| gpt-oss:20b | 0.85 | 38% | 1.85 | 93% |
| qwen3-coder (~80B) | 0.82 | 35% | 1.85 | 93% |

**네 가지 교훈**

1. **개별 논문의 사실은 80B 모델도 모릅니다** (no-RAG 완전정답 35%). 검색은 선택이 아니라 필수.
2. **검색이 정답을 찾아주면(hit@8=0.95) 4B ≈ 80B.** 모델 크기 20배 차이가 0.1점 차이로 줄어듭니다.
3. **fine-tuning은 지식을 주입하지만 검색을 대체하진 못합니다.** 이 코퍼스로 합성 QA
   1,418쌍을 만들어 [RAFT](https://arxiv.org/abs/2403.10131)식 LoRA 학습(RTX 4080에서
   22분!)을 하니, 4B의 파라메트릭 지식이 80B급(no-RAG 33% vs 35%)으로 올라왔습니다.
   하지만 여전히 base+RAG(1.75)에 한참 못 미칩니다 — 역할이 다른 겁니다.
4. **평가를 의심하세요.** 이 수치는 재검토를 거친 것입니다 — 처음 평가셋은
   동명이인 논문에서 나온 질문과 "According to the abstract..." 같은 문서 참조
   표현 때문에 no-RAG에 불공정했습니다. 심판 채점도 2차 심판과 94% 일치를 확인했습니다.
""")

md("""## 실패 박물관 — 시도하기 전에 우리가 먼저 죽여본 것들

오늘 만든 파이프라인을 보면 "더 정교하게" 만들고 싶은 아이디어가 떠오를 겁니다.
그 대부분을 원본 프로젝트가 **A/B로 먼저 검증했고, 전부 기본을 못 넘었습니다**:

| 떠오르는 아이디어 | 실측 결과 | 왜 안 됐나 |
|---|---|---|
| "지식그래프(GraphRAG)를 쓰자" | 실수요의 **3%**만 해당 | 넓은 질문 ≠ 코퍼스 전역 질문 — 대부분 검색+요약으로 충분 |
| "인용 이웃으로 검색을 확장하자" | 검색률↑ 점수↓ (1.50→1.33) | 소형 모델엔 논문 추가가 zero-sum — 배경 인용이 노이즈 |
| "에이전트가 반복 검색하게 하자" | +0.08, 비용 5배 | 단발 검색이 이미 강하면 루프는 낭비 |
| "MMR로 다양한 논문을 뽑자" | 11-7 패배 | 임베딩이 비슷해도 논점은 다르다 — 유익한 중복을 죽임 |
| "논문을 더 많이(k=16) 넣자" | 무승부 | 같은 이유 — 컨텍스트는 공짜가 아니다 |

반대로 **통한 것은 전부 값싼 것들**이었습니다: 본문 청킹(0.1→1.1), 리랭커(한국어 0.8→1.2),
거부 학습(정직성 0→2.0). 교훈: **정교화 전에 측정** — 각 실패의 가설·메커니즘·수치는
원본 레포의 `docs/LESSONS.md`에 정리돼 있습니다.
""")

md("""## 정리 + 확장 과제 (5분)

**오늘 만든 것**: OpenAlex 코퍼스 (~2,500편) → 벡터+BM25+인용그래프 →
하이브리드 검색 → 소형 LLM 생성. **전부 무료, 노트북 한 대 분량.**

**확장 과제**
1. *자기 분야로*: Part 1의 토픽 ID와 시드 저자를 본인 분야로 바꿔보세요
   (토픽 찾기: `api.openalex.org/topics?search=키워드`)
2. *본문 청킹*: OA PDF를 받아 섹션 단위로 인덱싱하면 방법론 질문에 강해집니다
3. *RAFT fine-tuning*: 코퍼스에서 합성 QA를 만들어 LoRA 학습 (T4로는 부족, A100 권장)
4. *경량 GraphRAG 프레임워크*: [MiniRAG](https://github.com/HKUDS/MiniRAG),
   [LightRAG](https://github.com/HKUDS/LightRAG) — 오늘 만든 것의 정식 구현체

**참고문헌**
- Fortunato et al., *Science of science*, Science (2018)
- Wu, Wang & Evans, *Large teams develop and small teams disrupt*, Nature (2019)
- RAFT (arXiv:2403.10131) · MiniRAG (arXiv:2501.06713) · Ovadia et al. (EMNLP 2024)
- AstroSage-Llama-3.1-8B (2025) — 8B 특화모델이 GPT-4o와 동급이 된 사례
""")

nb = {
    "cells": cells,
    "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python",
                       "name": "python3"},
        "language_info": {"name": "python"},
        "accelerator": "GPU",
        "colab": {"gpuType": "T4", "provenance": []},
    },
    "nbformat": 4,
    "nbformat_minor": 4,
}
OUT.write_text(json.dumps(nb, ensure_ascii=False, indent=1))
print(f"built {OUT} ({len(cells)} cells)")
