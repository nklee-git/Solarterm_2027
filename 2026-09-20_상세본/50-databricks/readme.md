# 50-databricks

ML·모델링 롤 실행 폴더. Databricks 노트북(피처 엔지니어링~학습), risk_score 계산 로직, 예측-실측 오차율 스크립트를 여기 담습니다.

## 📌 작업 현황 — 임현제 (2026-09-20 갱신)
> 출처: 임현제 작성 「재고 리플레니시먼트 작업요약」(구글드라이브 `50-databricks/재고리플레니시먼트작업요약.docx`, 9/16 17:04경 업로드) + 9/17·9/18 팀즈 공유([[2026-09-17]]·[[2026-09-18]]). **자기보고 기준**이라 노트북·Job 실물은 나경이 직접 확인하지 못함.

**파이프라인**: Blob CSV 로드 → 데이터 마트 구성 → 기존 재고정책 재현/검증 → HUB 기준 발주 추천 생성 → Dataverse API 적재. 소스는 Blob `nqnq-db` 컨테이너 5개 파일(product, sku, inventory, orders, order_item).

| 단계 | 내용 | 상태 |
| --- | --- | --- |
| 발주 대상 선별 | 재고는 매장(STORE-01~04)+중앙창고(HUB) 합산해 파악하되, **팩토리 재발주 판단은 HUB 가용재고만** 기준(매장 부족은 공장 발주가 아니라 HUB 이관으로 해결). 조건: `HUB 가용재고 <= HUB 재주문점 AND line == BASIC`(TREND는 자동발주 제외). `tier_ratio` = 티어 기본 가중치(HERO 3.0/STEADY 1.0/NICHE 0.3) ÷ 카테고리 평균 가중치 | ✅ |
| 재고정책 재현·검증 | 리드타임 52일, 재주문점 버퍼 1.3, 파레벨 버퍼 3.0, 안전재고=재주문점의 50%로 생성 스크립트 계산식을 Databricks에서 재현. 2026-08-20 기준 목표 판매속도 적용 시 **520개 SKU 전체 `reorder_point`가 원본과 100% 일치** — 공식은 [[61-entity-dictionary]] | ✅ |
| 위험도·추천 | 실주문 이력 기반 `daily_velocity` 별도 산출 → 리드타임 수요 → `stockout_urgency × 인기도 가중치`를 100점 스케일 정수화(HERO 최대 150/STEADY 100/NICHE 70 — [[24-alert-rules]] 공식과 일치). 추천수량=`par_level − HUB 가용재고`, **총 96개 후보**(파레벨 버퍼 3.0 때문에 대량 발주건 포함) | ✅ |
| Dataverse 적재 | Entra ID Client Credentials OAuth 토큰 → Dataverse Web API(`cr65a_reorderrecommendations`). 고위험 DRS SKU 3건(NQ-DRS-001 계열) 적재 테스트 전부 HTTP 201, 상태 Pending(941380000) | ✅ 3건(9/17) |
| Job 자동화 | 위험재고 감지 Job 구성 — 신규 Pending 추천만 적재(기존 Pending SKU 제외 = 중복 적재 방지), bricks 10분 스케줄 대상 | ✅ 9/18 |
| RAG 프로토타입 | 구조화 데이터 기반 자연어 질의(발주근거·위험도 상위·추천발주량 상위), Azure AI Foundry 모델 + API Key 호출 | ✅ 9/17 보고 |

**남은 과제 (작업요약서 「향후 과제」 + 9/18 이슈)**
- ⚠️ Blob 대용량 파일(`orders.csv`/`order_item.csv`) Spark action 시 SAS 기반 `wasbs` 인증이 executor에 전달 안 되는 `FileReadException`(9/18) — Storage Credential/External Location 또는 Azure SQL JDBC 전환 결정 필요
- 자격 증명(현재 Entra ID 클라이언트 자격증명)을 Databricks Secret Scope 또는 Key Vault로 이전
- ✅ (작업요약서상 미해결이었던) 동일 SKU Pending 중복 생성 방지 — 9/18 Job에 반영됨
- Held-out 기간(2026-08-21~09-20) 예측 오차 평가(MAE/MAPE) — WBS "예측-실측 오차율 계산"(9/26~28)과 동일 작업
- LLM RAG용 재고정책·추천결과 지식베이스(KB) 구축

**확인 필요 (문서 간 수치·소스 불일치 가능성)**
- 추천 후보 **96건**(작업요약서) vs 9/18 팀즈 "기존 2건 + 신규 95건 적재"([[2026-09-18]]) — 합이 97건이라 1건 차이. 기준 시점 차이인지 확인
- 요약서 소스에 `inventory` 파일이 있는데, [[61-entity-dictionary]]는 `inventory` 테이블에 합계 오류 이력이 있어 위치별 재고(`inventory_by_location`) 사용을 권장함 — Databricks가 실제로 어느 쪽을 읽는지 확인

## 참고 문서 (2026-09-10 보강 — Dataverse 적재 대기 중 자료조사용)

### risk_score / 스코어링 공식 — 제일 먼저 볼 것
- [[24-alert-rules]] — risk_score 산출 공식(재고소진임박도 × 인기도가중치)의 SSOT. "학술적 근거" 절에 안전재고/재주문점 이론 참고문헌도 있음
- ✅ [[42-work-order-choimin]] 1절 — 한때 위 공식과 대시보드 구현이 서로 달랐던 문제, 2026-09-14 [[24-alert-rules]] 공식(고정 가중치)으로 통일 확정(대시보드의 랜덤 구간 구현은 폐기)

### Databricks 착수 전 필수
- [[23-cost-plan]] — 클러스터 소형 구성 + 짧은 자동종료(15~30분) 필수, Burn Rate 알림 2단계. 클러스터 켜기 전에 꼭 한 번 볼 것

### 피처 엔지니어링 — 실제 데이터 로직 참고
- `30.DATA/32. nqnq_data/generate_v4.py`(Team GitHub repo, 볼트 밖) — reorder_point/par_level/safety_stock 공식, SKU 선택 가중치(날씨×사이즈×인기도 티어), 카테고리별 반품율 등 원본 로직
- [[61-entity-dictionary]] — 전체 테이블 스키마, 재고정책 공식
- [[64-real-world-grounding]] — 계절/체형 민감도 계수 근거자료
- `30.DATA/32. nqnq_data/README.md`(Team GitHub repo, 볼트 밖) — 지금 데이터 규모 확인용. 볼트 안 요약본은 [[30-data-overview]]

### RAG 자동발주 프로토타입 (임현제 제안 아이디어)
- [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/00-wbs/03-meetings/2026-09-07-kickoff-call]] 1부 — 본인이 제안한 원안("과거 최적값 기반 발주, 발주이력 데이터 없어서 임의생성 필요")
- [[4-differentiation-ideas]] 논의 5(GenAI 활용처)·6(24절기 계절 ML)·8(K3 Ratio Curves)

### GenAI 예측근거 자연어 설명 (2026-09-10 채택)
- [[21-system-model]] 부록 A — ReAct 축소판 파이프라인(탐색→생성→검증) 기술 설계 초안, Structured Output 스키마까지 제안돼있음
- **✅ 2026-09-17 밤 — 임현제 실제 착수**: Azure AI Foundry에서 모델 배포 후 API Key로 직접 호출하는 방식으로 본인 RAG 프로토타입에 이미 연결함. 팀 차원 "호출 위치" 결정([[25-execution-design]] 2-2절)과는 별개로 진행된 개인 작업이라 공용화 여부는 미확정 — [[23-cost-plan]]에 비용도 아직 미반영

### 2026-09-10 새로 결정된 것
- [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/00-wbs/03-meetings/2026-09-10-townhall]] C·D·F절 — recommended_qty(재발주는 SKU 독립계산·판매현황 기반, 신규출시만 K3 비율배분), 예측대조 데이터 저장방식(미정, 작업하면서 판단), GenAI 예측근거 설명 채택

### 기타
- [[22-feature-spec]] — Databricks가 기술 핵심, 예측 결과를 Dataverse에 직접 적재
- [[72-dashboard-spec]] 2절·5절 — 예측대조 뷰가 필요로 하는 데이터 형태(예측치 vs held-out 실측치)
- [[5-dataverse-guide]] — ML 결과가 어떤 필드 형태로 Dataverse에 적재되는지

## 📌 2026-09-14 전달사항 — 임현제님 신규 작업: `auto_decidable` 판정 로직

임현제님이 제안하신 "담당자 부재 시 자동 의사결정" 아이디어를 채택 — 다만 완전자동화가 아니라 저위험 건만 안전하게 처리하는 스트레치로 스코프를 좁혔음([[21-system-model]] 서론 Human-in-the-loop 원칙과 안 부딪히게). 상세 설계는 [[25-execution-design]] 2-5절 참고.

- 노트북 `04_risk_score` 단계에서 `auto_decidable`(Boolean) 플래그도 같이 계산해서 Dataverse에 적재 — risk_score·recommended_qty가 낮아 "잘못돼도 손실이 작은" 건만 true
- 이 플래그를 Power Automate(나경)가 SLA 타임아웃 시 Condition으로만 읽음 — 복잡한 판정 로직을 로우코드로 짤 필요 없음
- 착수 시점: 코어 루프(1~5단계 노트북) 배포·9/23 체크포인트 통과 이후에만
- SLA 시간·임계값 구체 수치는 9/14 회의에서 확정
