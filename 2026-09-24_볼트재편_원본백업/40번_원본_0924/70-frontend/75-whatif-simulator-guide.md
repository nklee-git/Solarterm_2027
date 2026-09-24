> **상태**: 🌱 제안 — 팀 합의 전. 9/23 게이트 통과 후(9/26~27) 착수 전제. 앱 본체(MAUI)와 별개인 **보조 데모용 캔버스 앱**이며 Dataverse를 읽거나 쓰지 않는다.

## 1. 무엇을 만드나
SKU 하나를 고르고 슬라이더(리드타임·수요 배율·버퍼)를 움직이면 **재주문점 / 추천 발주량 / risk_score가 즉시 다시 계산**되는 Power Apps 캔버스 앱. 현재 Databricks 산출값과 나란히 보여줘서 "조건이 바뀌면 추천이 어떻게 달라지나"에 앱으로 바로 답한다.

- 용도: 심사 Q&A 대응, 24절기 리드타임 사전알림(Tier 1 스트레치)의 논리를 눈으로 보여주기
- 하지 않는 것: Dataverse 쓰기, 승인 처리, MAUI 화면 대체 — 계산과 비교만 한다

## 2. 계산식 (원본 그대로 옮김)
출처: [[61-entity-dictionary]] 재고정책 공식, [[23.2-로직-알림]] risk_score, [[_archive_2026-09-23_22.MS_2nd_Project/50-databricks/readme]] (520 SKU `reorder_point` 100% 일치 검증분)

| 항목 | 식 |
| --- | --- |
| 재주문점 | `velocity × tier_ratio × 리드타임 × 재주문점버퍼(1.3)` |
| 파레벨 | `velocity × tier_ratio × 리드타임 × 파레벨버퍼(3.0)` |
| 안전재고 | `재주문점 × 0.5` |
| 추천 발주량 | `max(0, 파레벨 − HUB 가용재고)` |
| 발주 트리거 | `HUB 가용재고 ≤ 재주문점` (BASIC 라인만 대상) |
| 재고소진임박도 | `max(0, 1 − HUB 가용재고 / (daily_velocity × 리드타임))` |
| risk_score | `재고소진임박도 × 인기도가중치 × 100` (HERO 1.5 / STEADY 1.0 / NICHE 0.7) |

- `velocity`(목표 판매속도, 재주문점용)와 `daily_velocity`(실주문 이력 기반, risk용)는 **서로 다른 값**이다. 둘 다 입력 데이터에 있어야 한다.
- `tier_ratio` = 티어 기본 가중치(HERO 3.0/STEADY 1.0/NICHE 0.3) ÷ 카테고리 평균 가중치. 카테고리마다 값이 달라 SKU별 값으로 받는 게 안전하다.

## 3. 입력 데이터 — 먼저 받아야 할 것
Dataverse `ReorderRecommendation`에는 위 입력값(velocity·재고 등)이 없어 앱이 스스로 계산할 수 없다. **Databricks 산출값을 CSV로 한 번 내보내는 것**이 유일한 선행 조건이다. (담당: 임현제 — 이미 520 SKU 검증에 쓴 값이라 추가 계산은 없음)

| 컬럼 | 용도 |
| --- | --- |
| `sku_code`, `product_name`, `category`, `line_type`, `popularity_tier` | 선택·표시·트리거 조건 |
| `target_velocity`, `tier_ratio` | 재주문점·파레벨 |
| `daily_velocity` | risk_score |
| `hub_avail_qty` | 추천량·트리거·risk |
| `reorder_point`, `par_level`, `recommended_qty`, `risk_score` | **기준값**(Databricks/Dataverse 실측) — 앱 계산 검증과 "현재" 열 표시용 |

행 범위: 520 SKU 전체 권장(어느 SKU를 골라도 동작). 최소 추천 후보 96건.

확인 필요(회의 안건에도 있는 항목): 재고소진임박도의 재고 기준이 **HUB 가용재고인지 전 위치 합산인지** 요약서에 명시가 없다([[23.2-로직-알림]] 38행). 이 값에 따라 `hub_avail_qty` 컬럼 정의가 바뀐다.

> 저장소가 Public이므로 CSV는 가상 SKU 데이터뿐이라 문제없지만, 앱 공유 링크·환경 URL은 문서에 남기지 않는다.

## 4. 데이터 연결 방식 (라이선스 회피)
- **권장**: CSV를 Excel 표로 만들어 앱에 내장(Add data → Excel, 또는 `Table()`로 정적 포함). 표준 커넥터라 **프리미엄 라이선스 불필요** → 팀원 누구나 실행 가능.
- Dataverse에 직접 붙이면 프리미엄 커넥터 + 계정 제한 문제가 생기고, "Dataverse는 결과·조회 저장소만" 원칙([[31.2-시스템구성]])과도 거리가 생긴다. 붙이지 않는다.
- 스냅샷 데이터라 발표 시점에 실데이터와 어긋나면 CSV만 교체하면 된다.

## 5. 화면 구성 (한 화면)
```
┌ SKU 선택(드롭다운) ─ 라인/티어 배지 ─────────────────┐
│ 슬라이더  리드타임 [30────52────90]일                │
│           수요 배율 [0.5───1.0───2.0]                │
│           재주문점 버퍼 [1.0─1.3─2.0]  파레벨 버퍼 [2.0─3.0─4.0] │
│ 프리셋 버튼: 기본 | 공급지연 | 프로모션 | 절기 앞당김   │
├──────────────┬──────────────┬──────────────┤
│ 항목          │ 현재(실측)    │ 시뮬레이션   │ Δ
│ 재주문점       │ 기준값        │ 계산값       │
│ 추천 발주량    │ …            │ …            │
│ risk_score    │ …            │ …            │
│ 발주 트리거    │ 예/아니오     │ 예/아니오    │
└──────────────┴──────────────┴──────────────┘
```
- Δ가 양수면 붉게, 트리거가 아니오→예로 바뀌면 배지 강조. 그게 데모의 포인트다.
- 프리셋은 슬라이더 값을 한 번에 세팅(아래 §6).

## 6. Power Fx 뼈대
```powerfx
// App.OnStart — 슬라이더 기본값
Set(varLT, 52); Set(varMult, 1); Set(varBufRP, 1.3); Set(varBufPar, 3.0);

// 선택 SKU 레코드
Set(varSku, LookUp(SkuInput, sku_code = ddSku.Selected.sku_code));

// 시뮬레이션 계산 (label/컬렉션에 사용)
Set(simRP,  Round(varSku.target_velocity * varSku.tier_ratio * varMult * varLT * varBufRP, 0));
Set(simPar, Round(varSku.target_velocity * varSku.tier_ratio * varMult * varLT * varBufPar, 0));
Set(simRec, Max(0, simPar - varSku.hub_avail_qty));
Set(simTrigger, varSku.hub_avail_qty <= simRP && varSku.line_type = "BASIC");
Set(simUrgency, Max(0, 1 - varSku.hub_avail_qty / (varSku.daily_velocity * varMult * varLT)));
Set(simRisk, Round(simUrgency *
    Switch(varSku.popularity_tier, "HERO", 1.5, "STEADY", 1.0, "NICHE", 0.7, 1) * 100, 0));

// 프리셋 버튼 예
// 공급지연:  Set(varLT, 70)
// 프로모션:  Set(varMult, 1.5)
// 절기 앞당김: Set(varLT, 52 + 14)   // 다음 절기 진입 전 여유일수 반영
// 기본:     Set(varLT,52); Set(varMult,1); Set(varBufRP,1.3); Set(varBufPar,3.0)
```
- `daily_velocity`가 0이면 0으로 나눔 → `IfError`/`If(… = 0, 0, …)`로 방어.
- 수요 배율은 두 velocity에 함께 곱한다(가정). 발표에서 "수요가 N배가 되면"으로 설명.

## 7. 검증 (이게 통과해야 데모에 쓴다)
1. 슬라이더를 기본값(52 / 1.0 / 1.3 / 3.0)에 두면 **모든 SKU에서 시뮬 값 = 기준값**이어야 한다. 무작위 20개 SKU 이상 확인.
2. 반올림이 원본과 다르면 ±1 차이가 난다 — `Round` 대신 정수 버림/올림 중 원본 방식을 임현제에게 확인해 맞춘다.
3. 기본값에서 `simRec`이 Dataverse 실적재 행(NQ-DRS-001 계열 등)의 `recommended_qty`와 같은지 대조.
4. 검증 실패 시 앱은 데모에 쓰지 않는다(다른 값이 뜨면 신뢰 손실이 이득보다 크다).

## 8. 시연 각본 (약 40초, 시나리오 삽입 위치는 Q&A 또는 시나리오 2 뒤)
1. "기본 조건에서 이 SKU는 재주문점 아래라 96건 후보에 포함됩니다."
2. 프리셋 "공급지연"(리드타임 52→70) → 추천량·risk 증가, 트리거 배지 변화.
3. 프리셋 "프로모션"(수요 ×1.5) → 추천량 재산정.
4. "이 계산은 Databricks 산출과 520 SKU 전수 일치를 확인한 공식 그대로입니다." ([[_archive_2026-09-23_22.MS_2nd_Project/50-databricks/readme]])

## 9. 일정·역할 제안
| 단계 | 담당 | 시점 | 소요 |
| --- | --- | --- | --- |
| CSV 추출(§3 컬럼) | 임현제 | 9/23 이후 | 30분 |
| 앱 제작·§7 검증 | 나경 | 9/26~27 | 반나절 |
| 발표 각본 반영 | 나경 | 9/27 | 30분 |
- 9/23 게이트 전에는 착수하지 않는다. CSV 요청만 게이트 통과 직후 넣어도 충분하다.
- 검증(§7)이 9/27까지 안 끝나면 폐기 — 앱은 있으면 좋은 보강이지 발표 의존 요소가 아니다.

## 10. 열린 질문
- [ ] 재고소진임박도 재고 기준(HUB vs 합산) — 임현제
- [ ] 원본 반올림 방식 — 임현제
- [ ] 발표에서 앱 시연 공유 화면 전환을 누가 어떻게 하나(리허설 9/28에 포함할지)

---
*관련 문서: [[61-entity-dictionary]] · [[23.2-로직-알림]] · [[_archive_2026-09-23_22.MS_2nd_Project/50-databricks/readme]] · [[29.0-개요]] · [[83-demo-scenarios]]*
