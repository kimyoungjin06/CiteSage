# kriss_chem_demo — 화학본부 데모 질의 검토 (2026-08-11)

`kriss-chem` 브랜치의 공개 정적 데모 원본입니다. 코퍼스 18,852편은
KRISS 연구자 시드 문헌 7,970편과 계량·분석화학 배경 문헌 10,882편의 혼합입니다.
현재 검색·검토 단위는 OpenAlex 제목·초록입니다.

> **코퍼스 상태 분리:** 2026-08-12 확인된 Metro/Metrologia source identity 오류로 전체
> 스냅샷은 `SOURCE_IDENTITY=FAIL`, clean rebuild는 `NOT_RUN`입니다. 아래 3건의
> `SOURCE_SUPPORT=PASS`는 각 답변과 사용된 초록의 범위에만 적용되며 코퍼스 전체 품질을
> 승인하지 않습니다. 방법론과 모니터링 계약은
> [`../../docs/KRISS_METHOD_AND_MONITORING.md`](../../docs/KRISS_METHOD_AND_MONITORING.md)를
> 참조하세요.

## 공개 선별본

| 파일 | 질문 | 상태 |
|---|---|---|
| `demo_q2.out` | 중량법 표준가스의 불확도 요인 | `INCLUDE` · source support `PASS` |
| `demo_q4.out` | qNMR과 질량수지의 선택·교차확인 | `INCLUDE` · source support `PASS` |
| `demo_q7.out` | 혈청 페닐알라닌 후보 기준측정절차 사례 | `INCLUDE` · source support `PASS` |

세 답변은 인용 ID 11개를 사용합니다. 빌더는 각 ID의 코퍼스 존재, 본문 사용,
출처 카드 대응을 자동 검사합니다. 별도의 사람이 각 주장 범위를 출처 초록과 대조했지만,
측정·화학 분야 전문가 검토는 `NOT_RUN`입니다.

## 제외·보류본

`demo_q1.out`, `demo_q3.out`, `demo_q5.out`, `demo_q6.out`, `demo_q8.out`은 원출력을
보존하되 공개본에서는 제외합니다. 잘못된 정의나 기여 귀속은 `FAIL`, 초록만으로 충분히
판정하지 못한 것은 `PENDING`입니다. 질의별 상태와 사유의 단일 출처는
[`review_manifest.json`](review_manifest.json)입니다.

## 재생성

```bash
make refresh-reviewed-demo-data  # 로컬 코퍼스와 인용 ID를 다시 대조해 추적 JSON 갱신
make build-public-artifacts      # 추적 JSON에서 공개 HTML 재렌더링
```

데이터 갱신 단계는 잘린 답변, `source_support_status != PASS`, 무인용 답변, 코퍼스에 없는 ID,
본문에 없는 출처 카드, 출처 카드가 없는 본문 인용을 fail-closed로 거부하고
`data/viz/reviewed_demo.json`에 검증 영수증을 남깁니다. 공개 렌더 단계는 이 추적 계약을 사용하므로
원 코퍼스가 없는 clean checkout에서도 같은 HTML을 만들 수 있습니다.
상세 결정 기록은 `docs/JOURNEY.md` Phase 9와 `docs/LESSONS.md`를 참조하세요.
