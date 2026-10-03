/**
 * 매장 이용 고객 설문 — 구글폼 자동 생성 (초안: 고객설문_3.md 3절)
 * 사용법: script.google.com → 새 프로젝트 → 이 코드 붙여넣기 → createCustomerSurvey 실행 → 권한 허용
 *         실행 로그에 편집 링크 · 응답 링크가 찍힘
 */
function createCustomerSurvey() {
  var form = FormApp.create('매장에서 원하는 사이즈가 없었던 경험 설문');
  form.setDescription(
    '안녕하세요. 마이크로소프트 데이터스쿨 5기에서 오프라인 매장 재고관리 서비스를 기획하고 있는 팀의 팀장 이나경입니다.\n' +
    '옷을 사러 매장에 갔는데 원하는 사이즈 · 컬러가 없었던 경험을 여쭙고자 합니다.\n\n' +
    '· 약 2분, 익명이며 개인정보는 묻지 않습니다.\n' +
    '· 결과는 교육 과정 발표에서 전체 집계로만 사용합니다.'
  );
  form.setCollectEmail(false);
  form.setProgressBar(false);
  form.setAllowResponseEdits(false);
  form.setConfirmationMessage('참여해 주셔서 감사합니다. 결과 요약이 궁금하시면 설문을 전달한 사람에게 메시지 주세요.');

  mc(form, '1. 옷을 사러 오프라인 매장(SPA · 브랜드 매장 등)에 얼마나 자주 가시나요?',
     ['거의 안 감', '몇 달에 한 번', '한 달에 한 번', '한 달에 여러 번'], true);
  mc(form, '2. 매장에서 원하는 상품의 사이즈 · 컬러가 없었던 경험은?',
     ['거의 없음', '가끔', '자주', '갈 때마다'], true);
  cb(form, '3. 그때 주로 어떻게 하셨나요? (복수 선택)',
     ['다른 사이즈 · 컬러로 구매', '비슷한 다른 상품 구매', '같은 브랜드 다른 매장 방문', '같은 브랜드 온라인으로 주문',
      '다른 브랜드에서 구매', '그냥 사지 않음', '입고될 때까지 기다림'], true, true);
  mc(form, '4. 직원이 다른 매장 재고를 확인해 준 적이 있나요?',
     ['있고 도움이 됨', '있지만 오래 걸림', '요청했지만 확인이 안 됨', '없음'], true);
  mc(form, '5. 원하는 상품이 없을 때 기다릴 수 있는 기간은?',
     ['당일', '1~2일', '3~5일', '일주일', '기다리지 않음'], true);
  cb(form, '6. 이런 서비스가 있다면 쓰시겠어요? (복수 선택)',
     ['앱에서 매장별 재고 확인', '다른 매장 재고를 가까운 매장으로 옮겨 받아 픽업', '매장에서 주문하고 집으로 배송', '재입고 알림', '필요 없음'], true, false);
  mc(form, '7. 시즌 말 · 대형 할인 행사 때 매장에서 원하는 사이즈가 없어 못 산 경험은?',
     ['거의 없음', '가끔', '자주'], true);
  form.addParagraphTextItem()
    .setTitle('8. (선택) 매장에서 재고 때문에 아쉬웠던 경험이 있다면 한 줄로 적어 주세요.');

  Logger.log('편집 링크: ' + form.getEditUrl());
  Logger.log('응답 링크: ' + form.getPublishedUrl());
}

function mc(form, title, choices, required, other) {
  var item = form.addMultipleChoiceItem().setTitle(title).setChoiceValues(choices).setRequired(required);
  if (other) item.showOtherOption(true);
  return item;
}

function cb(form, title, choices, required, other) {
  var item = form.addCheckboxItem().setTitle(title).setChoiceValues(choices).setRequired(required);
  if (other) item.showOtherOption(true);
  return item;
}
