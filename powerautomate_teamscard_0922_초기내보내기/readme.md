# 박형준 — RAG/GenAI 카드 확장 플로우 (Power Automate)

> 상태: 구조 추정 — 일부 노드는 코드뷰 미확보로 이름·배치 기반 추정. 확정 필요 항목은 하단 "확인 필요" 참고.
> 캡처: 2026-09-22 (나경)

## 전체 흐름 요약

Dataverse 행 변경 → LLM 호출로 근거 설명 생성 → 카드 발송 → **응답이 승인/반려가 아니면 루프를 돌며 후속 질의에 LLM로 재응답** → 승인/반려가 실제로 들어오면 루프 종료 후 Dataverse 갱신.

## 단계별 상세

### 1. 트리거
- `When a row is added, modified or deleted` — Dataverse `ReorderRecommendation` 테이블 변경 감지 (확정, 기존 코어 플로우와 동일)

### 2. 초기 LLM 호출 — 예측근거 설명 생성 (확정, 기존 확인분과 동일 패턴)
- `HTTP` → Azure OpenAI/Foundry 호환 Chat Completions 엔드포인트 호출
- `Parse JSON` → 응답 파싱
- `Parse JSON 1` → `{summary, key_factor, confidence}` 구조화 출력 파싱

### 3. 루프 상태 변수 초기화 (추정)
- `Initialize variable`, `Initialize variable 1` — 루프 반복 상태를 추적하는 변수 2개 선언으로 추정(예: "대화 종료 여부" 플래그, "누적 응답" 등). 타입·초기값 미확인.

### 4. `Do until` 루프 — 반복 조건 미확인
루프 안에 아래 시퀀스가 들어있다:

**4-1. 카드 발송·응답 대기**
- `Post adaptive card and wait for a response` — 승인/반려 버튼(+ 근거 설명 TextBlock)이 포함된 카드를 발송하고 사용자 응답 대기

**4-2. 응답 분기 — `Condition`**
- **True 분기**(추정: 승인 또는 반려 응답이 온 경우)
  - `Update a row` — Dataverse 상태 갱신
  - `Add a new row` — 신규 레코드 추가(협업허브 알림 등으로 추정)
  - `Set variable` — 루프 종료 플래그 설정으로 추정(이게 참이 되면 `Do until` 조건 충족 → 루프 탈출)
- **False 분기**(추정: 승인/반려가 아닌 다른 응답 — 후속 질문 등)
  - `Condition 1` (중첩 조건, 분기 기준 미확인)
    - **True**: `HTTP1`(2차 LLM 호출 — 후속 질문에 대한 답변 생성으로 추정) → `Parse JSON 2` → `Parse JSON 3` → `Set variable 2`(응답 저장, 다음 루프에서 카드에 반영하는 용도로 추정)
    - **False**: 액션 3개(접힌 상태 — 내용 미확인, 예외/타임아웃 처리 가능성)

### 5. 루프 반복
`Do until` 조건이 참이 될 때까지(= 4-2 True 분기의 `Set variable`이 실행될 때까지로 추정) 4-1~4-2를 반복 — 즉 사용자가 승인/반려 대신 추가 질문을 입력하면 카드를 다시 띄우고 LLM이 답하는 대화형 구조로 추정된다.

## 이전 문서와의 관계

- [[64-work-order-genai-stretch]] Step 2(MAI 대화형 후속 질의, "더 물어보기" 버튼)에서 원래 설계한 `Action.ShowCard`+`Input.Text` 방식과는 다른 구현이다 — 대신 `Do until` 루프로 카드를 반복 재발송하며 대화를 이어가는 방식으로 보인다.
- 9/21 데일리로그에 보고된 "더 물어보기 버튼 추가"가 이 루프 구조를 가리킨 것이라면 보고 표현이 부정확했을 뿐 기능 자체는 존재하는 것일 수 있다 — 이전 캡처(단순 카드, 승인/반려 액션만)와 이 캡처(Do until 루프 포함) 중 **어느 게 실제 배포된 최신 버전인지 확인 필요**.

## 확인 필요 (형준님께 직접 질문)

- [ ] `Initialize variable` / `Initialize variable 1` 각각의 이름·타입·초기값
- [ ] `Condition`의 실제 식(어떤 필드로 승인/반려 vs 그 외를 구분하는지)
- [ ] `Condition 1`의 분기 기준
- [ ] `HTTP1`이 호출하는 대상과 프롬프트 — 2차 LLM 호출이 맞는지
- [ ] False 분기의 "3 Actions" 내용
- [ ] `Do until`의 종료 조건식과 반복 횟수 제한(무한루프 방지 장치 있는지)
- [ ] 이 루프 버전과 이전에 캡처한 단순 카드(승인/반려만) 버전 중 실제 운영 중인 게 어느 쪽인지