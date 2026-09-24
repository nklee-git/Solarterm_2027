## 서론

이 문서는 **4개 롤이 서로 안 보고도 병렬 작업할 수 있게 해주는 유일한 접점**(크로스커팅 계약)이다 — 스키마·권한·데이터흐름 순서만 지키면 각자 담당 부분을 독립적으로 구현해도 나중에 맞물린다. 한 줄 시나리오: **품절위험 SKU를 AI가 예측 → Dataverse에 발주추천 생성 → Teams 카드로 승인요청 → 클릭 한 번으로 발주 확정**(2026-08-20을 "오늘"로 고정해 9월 held-out과 대조 검증).

---

## 본론

### 1. 크로스커팅 계약 (확정)

**1-1. Dataverse 테이블 `ReorderRecommendation`** — 핵심 7필드

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| sku_code | Text (PK) | 대상 SKU |
| predicted_demand | Number | 예측 수요량 |
| recommended_qty | Number | 추천 발주량 |
| risk_score | Number | 품절위험 스코어 |
| status | Choice | Pending / Approved / Rejected |
| created_at | DateTime | 생성 시각 |
| approved_by | Lookup(User) | 승인자 |

2026-09-14 확정된 확장 필드 5개(`resolved_at`/`rejection_reason`/`auto_decidable`/`auto_decided` 등)는 [[_archive_2026-09-23_22.MS_2nd_Project/10-planning/11-docs/5-dataverse-guide]] 3-2절. risk_score 공식은 [[23.2-로직-알림]]. 트리거 조건(리오더포인트 도달)도 [[23.2-로직-알림]]. **실제 산출 로직(HUB 기준·BASIC 라인만·추천수량 산식·risk_score 저장 스케일)은 아래 1-5절**(2026-09-20 임현제 구현 기준 반영).

**1-2. Security Role** — `Reorder Approver`(승인/반려) · `Viewer`(읽기전용) 2종만 확정, 세분화는 롤 담당자 판단.

**1-3. 데이터 흐름 순서** (2026-09-14 갱신)
`Blob Storage` → `Data Factory(오케스트레이션)` → `Databricks(ML 처리, 결과를 Dataverse에 직접 적재)` → `Dataverse ReorderRecommendation` → `Power Automate` → `Teams Adaptive Card` → `승인 시 Dataverse 상태 업데이트` → `C# API 서버(FashionAI.Api)가 조회` → `대시보드가 이 API 호출`. 별도 서빙 레이어 없이 Dataverse 단일 저장소, 대시보드는 API 서버 경유만 허용 — 근거: [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/20-architecture/21-system-model]] 2절 · [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/20-architecture/23-cost-plan]] · [[_archive_2026-09-23_22.MS_2nd_Project/10-planning/11-docs/5-dataverse-guide]].

**1-4. 9월 held-out 검증** — 학습 cutoff 2026-08-20, 검증 구간 08-21~09-20, `generate_v4.py` 확장으로 생성하되 모델 입력에서 제외.

**1-5. 발주추천 산출 로직 (2026-09-20 신설 — 임현제 Databricks 구현 기준)**
1-1~1-4가 롤 간 계약(스키마·흐름)이라면, 이 절은 그 계약을 채우는 **산출 로직의 구현 확정본**이다. 출처는 임현제 「재고 리플레니시먼트 작업요약」(9/16)과 9/17·9/18 보고이며 보고 기준이다. 구현 세부는 [[_archive_2026-09-23_22.MS_2nd_Project/50-databricks/readme]].

| 항목 | 내용 |
| --- | --- |
| 추천 대상 | `HUB 가용재고 <= HUB reorder_point` **AND** `line_type = BASIC`. 트렌드캡슐(TREND)은 자동발주 제외. 재고는 매장(STORE-01~04)+HUB를 합산해 파악하되 **재발주 판단은 HUB 행만** — 매장 부족은 공장 발주가 아니라 HUB→매장 이관으로 해결([[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/60-data-model/61-entity-dictionary]] INVENTORY) |
| 재고정책 변수 | 리드타임 52일 · 재주문점 버퍼 1.3 · 파레벨 버퍼 3.0 · 안전재고=재주문점×0.5 · `tier_ratio`=티어 가중치(HERO 3.0/STEADY 1.0/NICHE 0.3)÷카테고리 평균 가중치. 2026-08-20 기준 520개 SKU 전체 `reorder_point`가 원본과 100% 일치(검증 완료) |
| `recommended_qty` | `par_level − HUB 가용재고`. 파레벨 버퍼 3.0이 반영돼 대량 발주건이 포함됨(추천 후보 96건) |
| `risk_score` | 공식은 [[23.2-로직-알림]] 그대로(재고소진임박도 × 인기도가중치), 실주문 이력 기반 `daily_velocity` 사용. **Dataverse에는 ×100 정수 스케일로 저장** — HERO 최대 150 / STEADY 100 / NICHE 70 수준 |
| `status` 초기값 | Pending (Choice 값 941380000) |
| 중복 방지 | 동일 SKU에 Pending 추천이 이미 있으면 신규 적재 안 함 — 9/18 위험재고 감지 Job에 반영 |
| 적재 경로 | Databricks → Entra ID Client Credentials OAuth 토큰 → Dataverse Web API(`cr65a_reorderrecommendations`) 직접 POST, API 서버(`FashionAI.Api`) 미경유. Job은 10분 주기 스케줄 적용 대상 |

⚠️ **미확정 (확인 필요)**: ① `predicted_demand` — Dataverse에 빈 값 없이 적재 확인(2026-09-21). 산출 방식은 고정 공식 `ceil(9.469 × tier_ratio × 52)`(2026-09-22 확인). 학습 모델과의 비교 검증·오차율은 [[23.2-로직-수요예측모델]] 4절 ② `risk_score`의 재고 기준이 HUB 가용재고인지 전 위치 합산인지 ③ `auto_decidable`(스트레치) 판정 로직은 미착수

### 2. 롤별 TBD (담당자가 채울 것)
| 롤 | 채워야 할 것 |
| --- | --- |
| 데이터 파이프라인 | Data Factory 상세 구성, 배치 주기, held-out 생성 스크립트 |
| ML·모델링 | 피처 엔지니어링(24절기는 예측 피처가 아닌 해석·표현 단위로 확정 — [[22.2-로직]] 5절), 평가지표(held-out 8/21~9/20 주 × 전체 MAPE, SKU WAPE — [[23.2-로직-수요예측모델]] 3-4절). 발주 선별·추천수량·risk_score 저장 스케일은 1-5절에서 확정 |
| Azure 인프라 | Dataverse 필드 확장 |
| RAG·자동화 | Power Automate 상세, Teams 카드 레이아웃 |
| 대시보드·프론트 | 차트 라이브러리(Recharts→서버렌더링 대응), Power BI 연동 범위 |

### 3. 확정 제외 사항 (Out of Scope)
GenAI 콘텐츠 생성 · 부서별 다중 KPI 대시보드 · 실제 AppSource 등재 · 실제 Event Hub 스트리밍(배치 리플레이로 대체) · Cosmos DB 서빙 레이어 · 실시간 A/B테스트 인프라(마케터 산출물은 사후분석 차트로 대체).

---

## 결론

크로스커팅 계약(1절)은 확정, 롤별 TBD(2절)는 각 담당자가 계속 채워나가면 된다. 아래는 과거 열린 질문 중 이미 해결된 것 — 재논의 불필요.

- ~~Databricks 스트레치 vs AutoML~~ → **Databricks 기술 핵심 확정**(2026-09-03)
- ~~반려 사유 자유입력 vs 사전정의~~ → **드롭다운 4종 + 자유입력 병행**(2026-09-10, [[2026-09-10-타운홀-주제선정]] B절)
- ~~대시보드 프레임워크~~ → **ASP.NET Core MVC/Razor Pages 신규 구현**, React(v0.5.0) 폐기(2026-09-10)

---
*관련 문서: [[21.1-킥오프브리프]] · [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/20-architecture/21-system-model]] · [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/20-architecture/23-cost-plan]] · [[23.2-로직-알림]]*
