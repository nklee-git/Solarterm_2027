> **상태**: 🌱 논의용 — 결정된 스펙이 아니라 팀이 함께 논의할 아이디어 모음. `21.MS_1st_Project` 코드베이스 분석 기반.

## 1차 프로젝트 요약 (MD Dashboard)
- Next.js(프론트) + FastAPI(백엔드) + Azure SQL, **단일 MD(상품기획자) 전용** 대시보드
- 탭 4개(현황/HUB재고/상품재고/수요예측)가 전부 하나의 React 앱 안에 하드코딩 — 모듈이 아니라 한 덩어리 구조
- `forecasting.py`(날씨기반 수요예측)·`reorder_ai.py`(재발주 추천)는 `db` 파라미터를 받아놓고 안 쓰고 하드코딩된 더미 값을 그대로 리턴함 — 실제로 동작하지 않는 로직이라 라우터에도 등록돼 있지 않음
- RAG(`rag_service.py`)는 반대로 **실제로 탄탄하게 짜여 있음**: 의도분류(CHAT/REPORT), 자연어 기간파싱+모호하면 되묻기, DB 실데이터 범위 검증, LLM에 실제 DB 집계값을 강제 주입하는 프롬프트까지 있음. 다만 대상은 MD 한 명, 리포트 생성(읽기전용)까지가 끝 — 액션(발주 등)으로 안 이어짐

---

## 논의 1 — 대시보드 모듈화
1차는 탭을 하드코딩한 단일 React 앱이라 "모듈"이 아니었음. 2차는 애초에 Dataverse+Power Platform 위에서 짓기 때문에 모듈화가 구조적으로 따라옴:
- **아이디어 A**: 부서/기능별로 별도 Dataverse 테이블 + 별도 화면(또는 Teams 탭)으로 쪼개서, "새 모듈 추가 = 새 테이블+화면 추가"라는 걸 데모에서 직접 보여주기
- **아이디어 B**: ASP.NET Core MVC 대시보드도 승인이력/예측대조를 각각 독립 배포 가능한 위젯처럼 구성해서, Teams 앱 탭으로 개별 등록 가능하게 만들기
- 모듈화를 채택하면 A/B 중 하나를 고르는 것만으로는 부족하고, 모듈 경계를 어디서 끊을지·모듈간 데이터 계약을 어떻게 정의할지까지 구체화 필요

## 논의 2 — MD 단독 vs 다중 이해관계자
- 1차는 MD 한 명만 대상. 이미 [[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/50-org-workflow/53-virtual-team-profiles]]에 CFO/CTO/SCM 등 다른 이해관계자 페르소나가 정의돼 있어서 소재는 있음
- 트레이드오프: 다중 이해관계자로 넓히면 "부서간 협업"이라는 원래 비전에 가까워지지만, "부서별 다중 KPI 대시보드"를 스코프 제외했던 이유(시간 부족)가 그대로 다시 걸림

==**결정 — 절충안 채택 (2026-09-11 확정)**==
"승인 화면이 MD만 볼 수 있는 툴"이 되는 건 유관부서 협업이라는 프로젝트 핵심 가치와 어긋난다는 판단으로, 아래 절충안을 채택한다 — 9-10 타운홀의 "MD 단독" 잠정 방향을 대체:
- 화면·워크플로우는 MD 중심 1개로 유지(다중 의사결정 유형 자동화까지 넓히지 않음 — 그건 여전히 스코프 밖, [[_archive_2026-09-23_22.MS_2nd_Project/20-architecture/21-system-model]] 부록 B 백로그)
- 대신 **Security Role을 승인자(MD) + 조회자(유관부서 다중)로 확장** — 같은 `ReorderRecommendation` 데이터를 이해관계자마다 권한만큼 다르게 보는 경험을 데모에서 보여줌
- 어느 부서에 조회자 권한을 줄지는 [[_archive_2026-09-23_22.MS_2nd_Project/20-architecture/24-alert-rules]] 알림 표의 수신자 컬럼(재무=마진 영향, 생산/SCM=발주 이행)을 기준으로 결정 — 새로 설계할 필요 없이 이미 있는 매핑 재사용
- 실행 단위: WBS "Security Role 세팅"(데이터·인프라, 최민) 작업 범위에 조회자 다중화를 포함 — 별도 신규 작업 아님

## 논의 3 — K3 대비 차별점
K3/HauteLogic은 커스텀 화면이 아니라 표준 D365 화면을 그대로 씀. 대신 이 방향을 차별점으로 밀 수 있음:
- "Solution 파일 하나로 몇 분 만에 설치되는 진짜 애드온 경험" — 설치형 배포 자체가 데모 포인트 (경쟁사 마케팅 자료에도 없던 것)
- ML 정확도뿐 아니라 인프라 완성도도 스포트라이트를 받는 구조

## 논의 4 — 1차 대비 "진짜" 업그레이드 포인트
1차의 핵심 문제는 AI 로직 일부가 실제로 동작하지 않았다는 것. RAG는 잘 만들었지만 리포트 생성에서 끝나고 액션으로 안 이어졌음. 여기서 나오는 차별점 후보:

- **① 검증 가능한 예측** — 1차는 더미값을 리턴해도 검증할 방법이 없는 구조였음. 2차는 [[_archive_2026-09-23_22.MS_2nd_Project/80-presentation/82-ppt-plan]]에 설계된 "9월 held-out 실측 대조" 덕분에 예측이 틀리면 라이브 데모에서 바로 드러남 — 명시적 세일즈 포인트로 활용
- **② RAG를 읽기전용 리포트 → 실제 액션(승인/발주)으로 연결** — 1차 RAG는 리포트를 보여주는 데서 끝났음. 2차 핵심 시나리오(예측→Dataverse→Teams 승인→발주확정)는 그 다음 단계(제안이 실제 액션으로 이어짐)까지 완성하는 것
- **③ RAG 소스 확장** — 1차는 정체불명 정책문서 몇 개가 소스였음. 2차는 이미 만들어둔 실제 정책 문서([[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/30-supply-chain/_archive/32-inventory-policy]], [[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/30-supply-chain/33-returns-process]], [[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/50-org-workflow/54-approval-workflow]] 등)를 인덱싱 소스로 재사용 가능
- **④ 웹 위젯 → Teams 네이티브** — 1차 RAG 챗봇은 대시보드 안 팝업 위젯에 갇혀 있었음. 2차는 Teams 안에서 로그인 없이 클릭 한 번으로 동작
- **⑤ 정적 알림 → 대화형 의사결정 코파일럿 (2026-08-27 추가, MATCH/MAI 벤치마킹)** — 1차 RAG는 "질문→리포트 생성"에서 끝나 대화가 일회성이었음. 무신사 MATCH(고객 접점마다 최적 의사결정을 연결하는 레이어)·MAI(그 위의 ReAct 기반 대화형 어시스턴트) 사례처럼, 승인 카드에 "왜 위험한지/얼마나 시켜야 하는지" 되물을 수 있는 후속 질의 레이어를 얹으면 ②(액션 연결)에서 한 단계 더 나아가 "액션으로 이어지는 대화형 코파일럿"이 됨. 기술 설계는 [[_archive_2026-09-23_22.MS_2nd_Project/20-architecture/21-system-model]] 부록 A(MAI 후속질의) — 코어 MVP와 분리된 독립 스트레치로만 진행

## 논의 5 — GenAI 활용처
GenAI 콘텐츠 생성(카피라이팅·룩북 이미지)은 스코프 제외 확정([[_archive_2026-09-23_22.MS_2nd_Project/20-architecture/22-feature-spec]]). SCM 자동화 본체에 붙는 활용처는 별도:

- **① 예측근거 자연어 설명 생성** — "왜 이 SKU가 위험한지"를 모델 피처 기반으로 LLM이 한 문장 요약해서 Teams 카드에 붙이기
- **② 정책 Q&A 코파일럿** — 1차의 정책문서 RAG를 Teams 봇으로 부활, 소스는 이미 만든 실제 정책 문서로 교체
- **③ 반려 사유 후보 자동 제안** — 반려 시 LLM이 상황(재고/리드타임/예산)을 보고 후보를 미리 제안
- **④ 정기 자동 리포트 (pull → push 전환)** — 1차는 물어봐야 나오는 방식이었음. 2차는 주기적으로 Teams 채널에 자동 푸시

## ⭐논의 6 — 24절기 기반 계절 ML
현재 `generate_v4.py`에 `SOLAR_TERMS_24`(24절기 날짜표)가 있지만 문서화용일 뿐, 실제 수요 가중치는 월평균기온 일 단위 보간만 사용함(절기 미반영).
 --> 현제님아이디어 : 3-5년 날씨데이터 + 판매데이터 상관관계분석해서 예측하는식으로 옷 재질에 따른~
**① ML 피처로 승격**
- 절기는 기온과 다른 축의 신호 — 기온은 "실제로 얼마나 추운가", 절기는 "계절 전환을 인지하는 캘린더 시점". 절기 순번을 sin/cos cyclical 인코딩해서 피처로 추가하면 설명력이 올라갈 수 있음
- 매년 날짜가 거의 고정이라 완전 결정론적 — API 연동 없이 사용 가능
- nqnq.db 3개년 데이터로 절기 전후 카테고리별 판매 비중 변화율을 바로 검증 가능(신규 데이터 불필요)

**② 절기+리드타임 기반 사전예고 알림**
- 절기는 약 15일 간격, 발주→입고 리드타임은 52일([[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/30-supply-chain/31-factory-master]]). "다음 절기 D-9"에 알림을 주면 이미 늦음
- 올바른 로직: 오늘부터 리드타임(52일+여유) 만큼 뒤에 오는 절기를 찾아서 미리 알림
- 기존 Teams Adaptive Card 파이프라인을 그대로 재사용, 트리거 소스만 추가하면 됨 — 지금 알림은 전부 반응형(사후 감지)인데 이건 유일한 예고형(사전) 알림이 됨

**③ 학술적 근거 (2026-08-28 추가)**
날씨/기온이 의류 판매에 미치는 영향은 실제로 학술 연구가 있는 분야 — "그냥 날씨 넣어봤다"가 아니라 근거 있는 피처 설계로 제시 가능.
- [The effect of anomalous weather on the seasonal clothing market in New York](https://rmets.onlinelibrary.wiley.com/doi/full/10.1002/met.1982) (Wiley, *Meteorological Applications*) — 피어리뷰 저널
- [Clothing Sales Forecast Considering Weather Information: An Empirical Study by Machine-Learning](https://www.researchgate.net/publication/368327952_Clothing_Sales_Forecast_Considering_Weather_Information_An_Empirical_Study_in_Brick-and-Mortar_Stores_by_Machine-Learning)
- 핵심 발견: **니트류는 기온 15~20℃에서 판매 정점, 그 이상/이하로는 감소** — 우리 카테고리별 계절 민감도 계수([[_archive_2026-09-23_22.MS_2nd_Project/20-architecture/21-system-model]] 부록 A에서 참조)를 이런 구간형 임계값으로 세분화하는 근거로 쓸 수 있음(단순 선형 상관이 아니라 구간별 비선형 관계라는 것)

**④ 시간 해상도 프레임 & 채택 확정 (2026-09-11 추가)**
①②를 개별 피처·알림으로 각각 따로 두기보다, 절기를 **수요 변화를 관측하는 시간 해상도**로 명시적으로 정의하면 데이터 집계 체계가 깔끔해짐:

```
일별 → 주별 → 1절기(약 2주) → 6절기(약 3개월, 계절 단위) → 24절기(연간)
```

이 프로젝트에서 절기의 역할은 "실제 업계 시즌 구분"이 아니라 **분석 집계 단위**다 — 6절기를 1시즌(봄/여름/가을/겨울) 프레임으로 채택할 뿐, 실제 업계 시즌 정의(브랜드마다 상이)와 동일시하지 않음.

- **결정**: ①(ML 피처 cyclical 인코딩)·②(절기+리드타임 사전예고 알림) 채택 확정. 코어 MVP(SKU 리오더포인트 트리거)와는 분리된 **Tier 1 스트레치**로 진행 — 트리거 상세는 [[_archive_2026-09-23_22.MS_2nd_Project/20-architecture/24-alert-rules]] 참고
- **범위 밖으로 유보**: 절기를 "6절기=시즌기획 / 1절기=판매관리 / 주단위=이벤트대응"의 3개 의사결정 레이어로 확장하고, 레이어마다 디자인·생산·마케팅·재무 등 부서별 이해관계자 매트릭스를 붙이는 안은 논의 2("MD 단독" 잠정 방향, [[2026-09-10-타운홀-주제선정]] 최종 결정 아님)와 방향이 반대 — 2차 프로젝트엔 반영하지 않고 [[_archive_2026-09-23_22.MS_2nd_Project/20-architecture/21-system-model]] 부록 B 백로그(Year 2/3 로드맵)로 보존

## 논의 7 — 소재·컬러 데이터로 SKU 피처 정교화 (2026-09-02 추가)
나경 개인 자료(패션 소재연구 리포트 — Acne Studios/thisisneverthat/Andar 실제 컬렉션의 소재 혼용률·톤/컬러 분석, [출처: Google Drive](https://drive.google.com/file/d/1ZHeJjDKy9qSxFGAaDoUwn3V6ugDoZSO7/view?usp=drive_link))를 참고해, 지금 `products.csv`에 없는 두 축을 SKU에 추가하는 아이디어.

> ⚠️ **저작권 주의**: 리포트 안의 실제 브랜드 제품 사진은 브랜드 소유 상업 이미지라 프로젝트 산출물(대시보드·피치덱)에 그대로 쓰면 안 됨. 가져다 쓸 것은 **분석 방법론과 데이터 패턴**(소재 혼용률 %, 톤/컬러 분류 체계)뿐 — 이건 나경이 직접 작성한 분석이라 문제없음.

**① 소재 구성(material composition) 필드 추가**
- 지금 SKU는 카테고리(TOP/OUT/PNT 등)만 있고 소재 정보가 없음. 리포트의 실제 소재 % 패턴(예: 울 85%+알파카 15%=보온성, 린넨+나일론=시원함)을 참고해 SKU별 소재 구성을 부여
- **논의 6의 "니트류 15~20℃ 판매 정점" 날씨-판매 비선형관계 근거를 카테고리명이 아니라 실제 소재 기반으로 정교화**할 수 있음 — ML 피처로 "카테고리"보다 "소재"가 날씨 민감도를 더 정확히 설명
- 실행: `products.csv`에 `material_composition` 컬럼 추가, [[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/60-data-model/64-real-world-grounding]]에 소재↔계절민감도 매핑 근거로 반영

**② 톤/컬러 분류 체계**
- `products.csv`에 이미 `body_tone_code`로 **WRM/COOL/MUT**(퍼스널컬러) 태그가 있는 SKU(`NQ-CLR-*`)들이 있는데, 왜 그 컬러가 그 퍼스널컬러에 맞는지 설명이 없음
- 리포트의 톤 분석(light/bright/dark/grayish/deep) + 컬러 분석 방법론을 그대로 적용해, 컬러웨이-퍼스널컬러 매핑에 실제 컬러이론 근거를 붙일 수 있음
- 실행: [[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/20-catalog/22-sku-code-system]] 또는 신규 문서에 톤/컬러 분류표 추가

**우선순위**: 발주 로직(`recommended_qty` 공식, ML 모델링)이 아직 없는 상태라 이건 그보다 급하지 않음 — 코어 완성 후 시간 남으면 착수.

## 논의 8 —⭐ K3 "Ratio Curves"를 recommended_qty에 적용 (2026-09-02 추가)
K3 Fashion 상세 기능 조사([[_archive_2026-09-23_22.MS_2nd_Project/10-planning/12-market-research/2-k3-fashion]], [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/10-planning/11-docs/2-tech-research]] 참고) 중 **Ratio Curves**(사이즈별 배분 비율 템플릿 — 총수량이 정해지면 과거 비율로 사이즈별 수량 자동 분할)가 우리 `recommended_qty` 로직에 참고할 만함.

**배경**: NQNQ SKU 코드 체계가 이미 사이즈를 포함함([[_archive_2026-09-23_22.MS_2nd_Project/30-data/31-nqnq-frame/20-catalog/22-sku-code-system]] — `[브랜드]-[카테고리]-[체형/톤코드]-[일련번호]-[사이즈]-[컬러]`).

**적용 방식 두 가지**
- **(A) SKU(사이즈)별 독립 계산** — 지금 설계대로, risk_score·recommended_qty를 사이즈 포함 SKU 단위로 각각 계산. 단순하고 이미 설계 끝남
- **(B) K3식 비율 배분** — 스타일 단위로 총 `predicted_demand`를 먼저 계산하고, nqnq.db의 과거 실측 사이즈 분포로 비율 배분. 실무 ERP 패턴에 더 가깝지만 구현 복잡도 증가

**우선순위**: (A)로 코어 먼저 완성. 시간 남으면 (B)를 "실제 리테일 ERP(K3)의 검증된 패턴을 반영했다"는 발표 근거로 스트레치 추가 — build-vs-buy 논거에도 도움(우리도 성숙한 ERP 패턴을 알고 의도적으로 단순화했다는 인상).

## 다음 논의 안건 (Week 0)
- [ ] 예측(ML) 로직 담당자 및 진행 방식 정하기 #todo/week0
- [ ] 논의 4(①~④) 중 발표·데모에 실제로 녹일 것 우선순위 정하기 #todo/week0
- [ ] 대시보드 모듈화 아이디어 A/B 중 채택 여부 #todo/week0
- [x] MD 단독 vs 다중 이해관계자(Security Role 확장안) 결정 #todo/week0 → **확정(2026-09-11): 화면은 MD 단독 유지 + Security Role은 승인자(MD)/조회자(유관부서 다중)로 확장**
- [ ] 논의 5(GenAI 활용처 ①~④) 중 2주 스코프에 넣을 것 선별 #todo/week0
- [x] 논의 6: 절기 인덱스를 실제 ML 피처·알림에 반영할지 결정 #todo/week0 → **확정(2026-09-11): ①②는 Tier 1 스트레치로 채택, 3층 의사결정/이해관계자 확장안은 미채택**
- [ ] 논의 7: 소재/톤·컬러 데이터 추가를 코어 완성 후 스트레치로 진행할지 결정 #todo/week1-3
- [ ] 논의 8: recommended_qty를 (A)SKU별 독립계산 vs (B)K3식 비율배분 중 뭘로 시작할지 결정(기본은 A) #todo/week0

---
*관련 문서: [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/10-planning/11-docs/1-kickoff-brief]] · [[_archive_2026-09-23_22.MS_2nd_Project/20-architecture/21-system-model]] · [[_archive_2026-09-23_22.MS_2nd_Project/20-architecture/22-feature-spec]] · [[04.MS-DataSchool/20.PROJECT/22.MS_2nd_Project/INBOX/10-planning/11-docs/2-tech-research]]*
