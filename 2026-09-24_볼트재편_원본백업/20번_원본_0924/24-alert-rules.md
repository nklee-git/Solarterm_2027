> **스코프 노트**: 아래 트리거 중 2차 프로젝트 MVP 코어에서 실제로 쓰는 건 **1번(SKU 재고 리오더포인트)뿐** — 이게 [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/20-architecture/22-feature-spec]]의 Dataverse `ReorderRecommendation` 레코드를 만드는 조건. **2번(절기 기반 사전예고)은 Tier 1 스트레치로 2026-09-11 채택 확정** — 코어 완성 후 시간 남으면 구현([[22.2-로직]]). 나머지(반품율/마진율/매출/CVR/재고회전율/리뷰키워드/쇼룸반품)는 NQNQ 브랜드 시뮬레이션 전체의 알림 체계 참고용이고, "부서별 다중 KPI 대시보드"로 확정 제외된 영역이라 이번 스코프 밖.

## 🔔 알림 트리거 규칙
| 트리거 조건 | 알림 내용 | 우선순위 | 수신자 | 연결 업무 |
| --- | --- | --- | --- | --- |
| **① SKU의 HUB 가용재고가 리오더포인트(예: 60장) 도달 — BASIC 라인만, TREND 제외** (2차 MVP 코어 사용, 2026-09-20 구현 기준 명확화, [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/20-architecture/22-feature-spec]] 1-5절) | "OO SKU 재고 60장 이하, 리드타임 52일 고려 시 재발주 필요" | 긴급 | 이서연(MD) | 발주요청 ([[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/50-org-workflow/54-approval-workflow]]) |
| **② 다음 절기 진입이 리드타임(52일+여유) 이내로 근접** (Tier 1 스트레치, 2026-09-11 확정) | "OO 카테고리, 시즌 전환 절기까지 리드타임 이내 — 사전 발주 검토 권장" | 주의 | 이서연(MD) | 발주요청 사전검토 ([[22.2-로직]]-②) |
| 카테고리 반품율이 임계치 초과 (TOP 22%/PANTS 28%/COLOR 15%) | "OO 카테고리 반품율 임계치 초과, R01 비중 확인 필요" | 주의 | 이서연(MD), 박지민(디자이너) | 샘플수정요청 |
| 마진율이 20% 미만으로 하락 | "이번 달 마진율 목표(25%) 미달, 원가구조 점검 필요" | 긴급 | 강수진(회계), 한동훈(경영기획) | 가격변경 검토 |
| 월간 매출 목표 미달 | "이번 달 매출이 목표 대비 OO% 미달" | 참고 | 김민준(Brand Lead), 한동훈(경영기획) | 주간 리포트 반영 |
| CVR이 1.5% 미만으로 하락 | "전환율 목표(2~3%) 미달, 상세페이지·마케팅 점검 필요" | 주의 | 최유진(마케터), 정현우(디자이너) | 프로모션기획 |
| 재고회전율이 3회전 미만 | "재고 소진 속도 저하, 프로모션 검토 필요" | 주의 | 이서연(MD) | 프로모션기획 |
| 리뷰 부정 키워드 급증 | "OO 키워드 리뷰 급증 감지" | 주의 | 박지민(디자이너), 최유진(마케터) | 샘플수정요청 |
| 쇼룸 체험 후 반품 요청(R05) 접수 | "쇼룸 연계 반품, 최우선 처리 필요" | 긴급 | 이서연(MD) | 반품정책 예외승인 ([[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/30-supply-chain/33-returns-process]]) |

## 🚦 우선순위 정의
- **긴급**: 당일~1일 내 대응 필요, 대시보드 최상단 고정 알림 + 담당자 개인 알림 발송
- **주의**: 2~3일 내 검토, 대시보드 알림존에 표시
- **참고**: 주간/월간 리포트에 포함, 즉시 대응 불필요

## 🧠 AI 판단 로직 메모
- 대부분의 트리거는 [[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/40-sales-finance/44-kpi-definitions]]의 "경고임계치" 컬럼 값을 그대로 사용 → KPI 정의가 바뀌면 이 알림 규칙도 함께 갱신 필요
- 재고 관련 트리거는 [[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/30-supply-chain/_archive/32-inventory-policy]]의 안전재고/리오더포인트를 SSOT(Single Source of Truth)로 사용
- **(2026-09-20 구현 반영)** 재발주 판단은 매장이 아니라 **HUB 행의 가용재고 ≤ HUB 리오더포인트**만 사용하고 BASIC 라인만 대상(TREND 자동발주 제외). 매장 재고 부족은 HUB→매장 이관으로 해결 — 임현제 Databricks 구현·520 SKU 검증 기준, 상세 [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/20-architecture/22-feature-spec]] 1-5절

## 📐 risk_score 산출 공식 (신규 — 토스플레이스 PANDA 스코어링 패턴 참고, 2026-08-26 확정)
[[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/20-architecture/21-system-model]]·[[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/20-architecture/22-feature-spec]]의 Dataverse `ReorderRecommendation.risk_score` 필드는 지금까지 "품절위험 스코어"로만 정의돼 있고 계산식이 없었음. 토스플레이스 [PANDA](https://toss.tech/article/da-assistant-panda)의 "유사도 점수 × 계층 가중치" 스코어링 구조를 참고해 아래와 같이 확정.

**risk_score = 재고소진임박도 × 인기도가중치**

| 요소 | 계산 | 근거 |
| --- | --- | --- |
| 재고소진임박도 | `max(0, 1 - (available_qty / (일평균판매속도 × lead_time_days)))` | 리드타임(52일) 동안 버틸 재고가 없을수록 1에 수렴 |
| 인기도가중치 | HERO 1.5 / STEADY 1.0 / NICHE 0.7 | [[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/60-data-model/61-entity-dictionary]] `popularity_tier` — HERO 품절은 매출 임팩트가 더 크므로 가중 |

- 계산 주체: ML·모델링 롤 (예측 파이프라인 산출물에 포함) — [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/00-wbs/01-docs/2-schedule]] ML·모델링 행에 반영
- 이 스코어가 [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/20-architecture/22-feature-spec]] `risk_score` 필드의 실제 산출 근거이며, [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/20-architecture/21-system-model]] 부록 A(예측근거 자연어 설명)의 `key_factor` 대조에도 재사용
- **(2026-09-20 구현 반영) Dataverse 저장 스케일**: 위 공식 결과를 **×100 정수**로 저장(HERO 최대 150 / STEADY 100 / NICHE 70 수준). 대시보드 그라데이션 바([[_archive_2026-09-23_22.MS_2nd_Project/70-frontend/72-dashboard-spec]])·Teams 카드·긴급 임계값([[_archive_2026-09-23_22.MS_2nd_Project/60-rag/61-readme]] 2-6절)은 0~150 기준으로 맞출 것. `일평균판매속도`는 실주문 이력 기반. 재고소진임박도의 재고 기준(HUB 가용재고 vs 전 위치 합산)은 요약서에 명시가 없어 확인 필요

### 학술적 근거 (2026-08-28 추가)
위 공식은 사실 오퍼레이션스 리서치의 고전 분야인 **안전재고/재주문점 이론**을 우리 데이터에 맞게 단순화한 것 — "그냥 만든 공식"이 아니라 검증된 재고이론 위에 있다는 근거로 발표에 인용 가능.
- [Inventory Control and Optimization of Reorder Point: A Case Study](https://www.researchgate.net/publication/379333236_INVENTORY_CONTROL_AND_OPTIMIZATION_OF_REORDER_POINT_A_CASE_STUDY)
- [Inventory control systems with safety stock and reorder point approach](https://ieeexplore.ieee.org/document/8350766/) (IEEE)
- [A Novel Monte-Carlo Simulation Approach for Inventory Management with Stochastic Demand](https://arxiv.org/pdf/2310.01079) (arXiv) — 수요 불확실성을 재주문점에 반영하는 방식, `재고소진임박도` 항을 더 정교화하고 싶을 때 참고

## 🎯 임계치 재보정 원칙 (무신사 O4O SLO 사례 참고, 2026-08-26 추가)
현재 위 표의 임계치(재고 60장, 마진율 20%, CVR 1.5% 등)는 전부 **설계 시점의 가정값**이다. 무신사 O4O팀이 "감이 아닌 90일 실측 데이터"로 SLO 임계치를 재산정한 것처럼, 이 프로젝트도 이미 생성된 가상데이터가 있으므로:
- 위 임계치들을 **nqnq.db ~124만 건 주문 데이터의 실제 분포**(2026-09-11 재생성판)와 대조해 타당성을 재확인하는 절차를 대시보드·프론트/ML 롤 인수인계 전에 1회 수행 권장(예: 마진율 20% 미만 SKU가 실제로 몇 %인지, 그 SKU들이 진짜 "위기"로 볼 만한지)
- 실제 서비스라면 이 재보정을 주기적으로(예: 분기별) 반복 — 지금은 실질 2.5주 프로젝트라 1회성이지만, 발표 시 "정적 임계치의 한계를 알고 있다"는 점을 어필 포인트로 사용 가능

## ✅ 절기 기반 사전예고 알림 — 채택 확정 (2026-09-11)
위 표 ①은 반응형(임계치 도달 후 감지), ②는 유일한 예고형(사전) 알림 — 24절기+발주 리드타임(52일) 기반으로 "다음 절기 진입까지 리드타임 이내"를 미리 감지한다. 상세 설계·산출 로직은 [[22.2-로직]] 참고. Tier 1 스트레치이므로 코어(트리거 ①) 완성·검증 전에는 착수하지 않음.

---
*관련 문서: [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/20-architecture/21-system-model]] · [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/20-architecture/22-feature-spec]] · [[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/40-sales-finance/44-kpi-definitions]] · [[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/30-supply-chain/_archive/32-inventory-policy]] · [[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/30-supply-chain/33-returns-process]] · [[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/50-org-workflow/54-approval-workflow]]*
