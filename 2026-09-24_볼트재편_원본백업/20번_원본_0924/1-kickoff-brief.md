> **용도**: 팀원 모집 완료 후 첫 회의에서 나경이 프로젝트 방향성을 설명할 때 쓰는 브리핑 자료. 팀원모집 피치덱(`Fashion_AI_Agent_Appservice_팀원모집_피치덱.pptx`)보다 구체적이고 내부 실행 중심.

> **2026-09-03 확인**: 공식 가이드라인에 따라 ML 기술 핵심을 Databricks로 전환(4·5·6절 갱신) — 근거·세부는 [[_archive_2026-09-23_22.MS_2nd_Project/20-architecture/23-cost-plan]] 참고(중복 설명 안 함).

## 1. 왜 이 프로젝트인가
1차 프로젝트는 10~14일 안에 주제선정→데이터수집→모델링→대시보드를 전부 새로 해야 하지만, 우리는 이미 브랜드·SKU·재고 등 설계문서 35개 + 기상청/체형 실측 데이터로 검증한 주문 데이터(당시 108만 건, 2026-09-11 재생성 후 ~124만 건)를 확보한 상태. 처음부터 구현에 집중할 수 있음.

## 2. 포지셔닝
**"카카오스타일 지그재그가 무신사 스탠다드를 겨냥해 PB 브랜드 NQNQ를 만든다면?"**이라는 가상 시나리오 — 실제로 지그재그가 2023년 PB '페어데일'을 낸 것과 같은 패턴이라 서사적으로도 근거가 있음. **NQNQ는 어디까지나 가상 고객사(데이터를 생성해준 시뮬레이션 브랜드)**이고, 우리가 만드는 제품은 **Fashion AI Agent Appservice**.
> **2026-08-29 갱신**: 카카오스타일이 SAP를 쓴다는 건 가정이 아니라 **확인된 사실**(2022년 SAP S/4HANA 정식 도입 보도). 그래서 "D365로 갈아탔다면"이라는 반사실적 가정은 걷어내고, **"SAP를 대체하는 게 아니라 그 옆에 붙는 AI 재고 리플레니시먼트(수요계획+발주승인) 포인트 솔루션"**으로 포지셔닝을 재정의함 — RELEX/o9 Solutions/Blue Yonder 같은 실제 포인트 솔루션 벤더가 SAP 쓰는 기업에도 팔리는 것과 같은 구조. 구현은 Power Platform(Dataverse/Teams) 기반 무료 PoC로 하되, 프로덕션이라면 SAP API 연동으로 확장 가능하다는 경로를 클로징에서 언급. ERP 세부분야는 "생산/제조"가 아니라 "재고관리·수요계획·구매" 서브도메인임을 명확히 — NQNQ는 외주 생산이라 공장 내부 생산계획은 스코프 밖. 실제로 D365 AppSource에도 유사 카테고리 ISV(HauteLogic, K3, Prodware 등)가 있는 검증된 틈새시장이라는 근거는 유지. 상세: [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/10-planning/11-docs/2-tech-research]]
> 최종 앱서비스 이름(브랜드명)은 팀원 합류 후 함께 정할 예정 — 현재는 작업용 프로젝트명 "Fashion AI Agent Appservice"로 통칭.

## 3. 핵심 데모 시나리오
품절위험 SKU를 AI가 예측 → Dataverse에 발주추천 레코드 생성 → Teams Adaptive Card로 승인 요청 → 클릭 한 번으로 발주 확정. **이 흐름이 핵심이며, 모든 롤의 작업은 이 흐름을 완성하는 데 수렴한다.

추가로 "커머스 전 과정을 예측할 수 있다"는 걸 증명하기 위해, **2026-08-20을 "오늘"로 고정**하고 9월 한 달을 예측 → 이미 만들어뒀지만 모델에는 숨긴 9월 held-out 데이터와 대조해 정확도를 라이브로 검증하는 시나리오도 준비 중. ([[_archive_2026-09-23_22.MS_2nd_Project/80-presentation/82-ppt-plan]] 참고)

## 4. MVP 범위
- **Must**: Data Factory(오케스트레이션) + **Databricks(ML/데이터처리 핵심)** 파이프라인, Dataverse 발주추천 테이블 + Security Role 2종(승인자/조회자), Power Automate + Teams Adaptive Card 승인 플로우, ASP.NET Core MVC/Razor Pages 대시보드(승인이력 + 예측대조 뷰)
- **Should**: Power BI 연동, Excel 리포트 export(1차 자산 재사용)
- **제외 확정**: GenAI 콘텐츠 생성(카피라이팅·룩북 이미지), 부서별 다중 KPI 대시보드, 실제 AppSource 등재, 진짜 상시 스트리밍(Event Hub)

## 5. 아키텍처 & 비용 원칙
Azure 기반이 기본이지만, 비용 문제가 있으면 다른 프로그램도 혼용 가능(과제 요건). **Databricks가 기술 핵심으로 승격됐지만, 상시 유료 컴퓨팅은 여전히 지양**:
- Databricks 클러스터는 소형 구성 + 짧은 자동 종료(15~30분) 필수, 작업 끝나면 직접 종료 확인
- 진짜 상시 스트리밍(Event Hub) 대신 Databricks 짧은 주기 micro-batch로 "준실시간" 구현
- Dataverse·Teams·Power Automate·Power BI는 **Microsoft 365 Developer Program 무료 테넌트**로 확보 (비용 0원)
- 자세한 내용: [[_archive_2026-09-23_22.MS_2nd_Project/20-architecture/23-cost-plan]]

## 6. 팀 구성 및 R&R
| 역할 | 핵심 R&R |
| --- | --- |
| 데이터 파이프라인 | Data Factory로 Databricks 노트북 오케스트레이션, 9월 held-out 데이터 생성 |
| ML·모델링 | **Databricks 기반** 피처엔지니어링·학습(기술 핵심), cutoff 8/20, 클러스터 비용 관리 |
| Azure 인프라 | Dataverse 테이블·Security Role 설계 (Cosmos DB 서빙 레이어는 제외 확정 — [[_archive_2026-09-23_22.MS_2nd_Project/20-architecture/23-cost-plan]]) |
| RAG·AI Copilot | Power Automate + Teams Adaptive Card 승인 워크플로우 |
| 대시보드·프론트 | ASP.NET Core MVC/Razor Pages 대시보드(승인이력 + 예측대조), Power BI 연동 |

## 7. 일정 (2026-08-24 학교 공식 공지 기준으로 갱신)

- **버퍼 기간 (9/2 팀 최종 확정 ~ 9/10 주제선정 타운홀)**: 공식 시작 전 준비 구간. 기능명세 리뷰, Dataverse 스키마·Teams Card 스펙 확정, 나경 스파이크 테스트·멘토링 결과 반영, 롤 배정 — 여기서 끝내둬야 9/11부터 바로 병렬 작업 가능
- **Week 1 (9/11 공식 시작 ~ 9/20)**: 각자 파트 뼈대 구축 (Mock 데이터 기준). 9/14 9시간 수업일 활용
- **Week 2 (9/21 ~ 9/23)**: 실데이터 연동 전환. 9/21·22 9시간 수업 + 9/23 4시간 수업에 집중 — **추석(9/24~25) 전에 E2E 최소 1회 통과가 목표**, 못 끝내면 통합할 시간이 거의 안 남음
- **Week 3 (9/26 ~ 9/28, 추석 이후)**: 최종 통합·발표 리허설. 9/28 9시간 수업이 마지막 준비일
- **발표 (9/29 화, 타운홀미팅)**: 팀별 **20분 발표 + 심사평 5분**, 시간 초과 시 중단될 수 있음. Q&A는 실시간이 아니라 게시판 운영

롤별 주차 초안과 병렬 작업 동기화 방법(체크포인트·일일 체크인·블로커 처리)은 [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/00-wbs/01-docs/1-execution-plan]] 참고.

## 8. 첫 회의 논의 안건
- [x] **테크리드 지정 — ✅ 2026-09-14 확정: 최민**. 백엔드(C# API 서버)·프론트 설계 방향을 이미 실질적으로 구현하며 이끌고 있어 사실상 동의된 상태였던 것을 공식화. 나경은 TPM(비개발) 역할 유지 (2026-08-29 첫 논의 → 2026-09-14 확정) #todo/week0
  > **역할 범위 — 명확화(2026-09-14)**: 테크리드는 "기술 방향에 대한 최종 결정권"을 갖는 역할이며, 구현 결과·일정에 대한 책임은 팀 전체가 나눠 진다. 이견이 갈릴 때 마지막에 정하는 역할로 명시해 둔다.
  > **기술스택 고정 원칙**: 9/10 회의록엔 "테크리드 지정 ✅"로 체크됐지만 이름이 기록되지 않아 9/13 아키텍처 진행 기준이 어긋난 일이 있었음. 이를 계기로 원칙 확정: **① 테크리드는 반드시 이름으로 기록한다(→ 최민), ② 확정된 아키텍처/기술스택 변경은 구두 지시가 아니라 관련 문서 개정으로만 한다.** — [[2026-09-14-정기-아키텍처재정렬]] 참고
- [x] Dataverse 권한 이슈 — 매니저 에스컬레이션 없이 자체 해결(개인 Developer 환경 생성), SharePoint 폴백 불필요로 확정. 상세: [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/00-wbs/01-docs/1-execution-plan]] 3-1절 (2026-08-29 추가, 2026-09-01 해결) #todo/week0
- [ ] 기능명세 v1 리뷰 및 피드백 #todo/week0
- [x] Databricks를 ML 기술 핵심으로 확정(공식 가이드라인 확인 결과, 2026-09-03, 스트레치 아님) — 클러스터 비용 관리 규칙은 [[_archive_2026-09-23_22.MS_2nd_Project/20-architecture/23-cost-plan]] 참고 #todo/week0
- [ ] Dataverse 스키마 초안 합의 #todo/week0
- [ ] M365 Developer Program 테넌트 접근 권한 공유 #todo/week0
- [ ] 각자 선호 롤 확인 및 배정 #todo/week0

## 9. 나경 개인 액션아이템 (팀 합류 전)
- [x] 기능명세서 1차 작성 (나경이 직접 작성 후 팀 리뷰) — [[_archive_2026-09-23_22.MS_2nd_Project/20-architecture/22-feature-spec]] #todo/now
- [x] 팀즈에 팀원모집 공고 게시 — `팀원모집.md`(모집 완료 후 삭제됨) #todo/now

---
*관련 문서: [[_archive_2026-09-23_22.MS_2nd_Project/20-architecture/23-cost-plan]] · [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/10-planning/11-docs/2-tech-research]] · [[_archive_2026-09-23_22.MS_2nd_Project/80-presentation/82-ppt-plan]] · [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/00-wbs/01-docs/1-execution-plan]]*
