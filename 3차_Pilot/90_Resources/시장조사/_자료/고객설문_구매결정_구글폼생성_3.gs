/**
 * 고객 설문 2 — 옷을 어떻게 고르고 언제 사나 (초안: 고객설문_3.md 2절)
 * 사용법: script.google.com → 새 프로젝트 → 이 코드 붙여넣기 → createPurchaseSurvey 실행 → 권한 허용
 *         실행 로그에 편집 링크 · 응답 링크가 찍힘
 * 주의: 고객설문 · 점장설문 스크립트와 같은 프로젝트에 붙여 넣지 말 것(함수 이름 mc · cb가 겹침)
 */
function createPurchaseSurvey() {
  var form = FormApp.create('가을 · 겨울 옷을 언제, 어떻게 고르시나요? (3분 설문)');
  form.setDescription(
    '안녕하세요. 마이크로소프트 데이터스쿨 5기에서 오프라인 매장 재고관리 서비스를 기획하고 있는 팀의 팀장 이나경입니다. ' +
    '사람들이 가을 · 겨울 옷을 언제, 어떻게 고르는지 여쭙고자 합니다.\n\n' +
    '· 약 3분, 익명이며 개인정보는 묻지 않습니다.\n' +
    '· 결과는 교육 과정 발표에서 전체 집계로만 사용합니다.'
  );
  form.setCollectEmail(false);
  form.setProgressBar(true);
  form.setAllowResponseEdits(false);
  form.setConfirmationMessage('참여해 주셔서 감사합니다. 결과 요약이 궁금하시면 설문을 전달한 사람에게 메시지 주세요.');

  var timing = ['8월', '9월 초', '9월 말', '10월 초(한로 전후)', '10월 말(상강 전후)',
                '11월 초(입동 전후)', '11월 중순 이후(소설 전후)', '12월 이후', '기억 안 남'];

  // ---- A. 기본 ----
  mc(form, '0. 연령대는?', ['10대', '20대 초반', '20대 후반', '30대', '40대 이상'], true);
  mc(form, '0-1. (선택) 성별은?', ['여성', '남성', '응답하지 않음'], false);
  var q1 = form.addMultipleChoiceItem()
    .setTitle('1. 지난 1년 사이 가을 · 겨울 아우터(패딩 · 코트 · 자켓 등)를 산 적이 있나요?')
    .setRequired(true);

  // ---- B. 가장 최근 산 아우터 ----
  var pageB = form.addPageBreakItem().setTitle('B. 가장 최근에 산 아우터를 떠올려 주세요');
  mc(form, '2. 어떤 종류였나요?',
     ['경량패딩', '숏패딩 · 패딩', '롱패딩', '코트', '트렌치 · 간절기 자켓', '플리스 · 후리스'], true, true);
  mc(form, '3. 그 아우터를 처음 찾아보기 시작한 시기는?', timing, true);
  mc(form, '4. 실제로 구매한 시기는?', timing, true);
  cb(form, '5. 찾아보기 시작한 계기는? (복수 선택)',
     ['날씨가 쌀쌀해져서', '매장 · 앱에 새 상품이 눈에 띄어서', 'SNS · 광고에서 봐서', '주변에서 입는 걸 보고',
      '행사 · 할인 소식', '입던 옷이 맞지 않거나 낡아서'], true, true);
  var pick2 = FormApp.createCheckboxValidation()
    .setHelpText('최대 2개까지 골라 주세요.').requireSelectAtMost(2).build();
  form.addCheckboxItem()
    .setTitle('6. 구매를 결정하는 데 가장 영향을 준 것은? (최대 2개)')
    .setChoiceValues(['후기 · 리뷰', '랭킹 · 인기순위', 'SNS · 영상', '직접 입어 봄', '가격 · 할인', '브랜드',
                      '주변 추천', '재고 · 사이즈가 곧 없어질 것 같아서'])
    .setValidation(pick2)
    .setRequired(true);

  // ---- C. 채널 · 정보 · 행사 ----
  var pageC = form.addPageBreakItem().setTitle('C. 쇼핑 습관');
  mc(form, '7. 옷을 주로 어떻게 사나요?',
     ['온라인(앱 · 사이트)만', '온라인에서 보고 매장에서 구매', '매장에서 보고 온라인으로 구매', '매장만', '상황에 따라 다름'], true);
  mc(form, '8. 쇼핑 앱에서 랭킹 · 인기순위를 얼마나 참고하나요?',
     ['거의 안 봄', '가끔', '자주', '항상'], true);
  mc(form, '9. 대형 할인 행사(블랙프라이데이 등)를 기다렸다가 산 적이 있나요?',
     ['없음', '가끔', '자주', '행사 시기를 잘 모름'], true);
  mc(form, '10. 행사를 기다리다가 원하던 상품이 품절돼 못 산 적이 있나요?',
     ['없음', '가끔', '자주'], true);

  // ---- D. 마무리 ----
  form.addPageBreakItem().setTitle('D. 마무리');
  mc(form, '11. 아우터 한 벌을 살 때 고민하는 기간은?', ['당일', '2~3일', '일주일', '2주 이상'], true);
  form.addParagraphTextItem()
    .setTitle('12. (선택) 계절이 바뀔 때 옷을 고르는 기준이나 습관을 한 줄로 적어 주세요.')
    .setHelpText('개인이나 특정 매장이 드러나는 내용은 적지 않아도 됩니다.');

  // 1번 분기: 샀음 → B, 안 샀음 → C(아우터 구매 질문 건너뜀)
  q1.setChoices([q1.createChoice('샀음', pageB), q1.createChoice('안 샀음', pageC)]);

  Logger.log('편집 링크: ' + form.getEditUrl());
  Logger.log('응답 링크: ' + form.getPublishedUrl());
}

// 객관식(하나 선택)
function mc(form, title, choices, required, other) {
  var item = form.addMultipleChoiceItem().setTitle(title).setChoiceValues(choices).setRequired(required);
  if (other) item.showOtherOption(true);
  return item;
}

// 체크박스(복수 선택)
function cb(form, title, choices, required, other) {
  var item = form.addCheckboxItem().setTitle(title).setChoiceValues(choices).setRequired(required);
  if (other) item.showOtherOption(true);
  return item;
}
