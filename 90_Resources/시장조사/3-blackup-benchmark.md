---
type: 참고
status: 확정
owner: 나경
updated: 2026-09-24
related: ["[[32.0-개요]]"]
---

> **용도**: 실제 베이직 캐주얼 브랜드 "블랙업" 상품 데이터를 스크래핑(`scrape_blackup.py`, 코드 저장소)해서 얻은 원자료. [[1-hautelogic]]·[[2-k3-fashion]]이 "유사 SaaS 솔루션" 벤치마크라면, 이건 "실제 패션 브랜드의 색상·상품명 네이밍 관습" 벤치마크 — NQNQ 컬러/카테고리 체계를 잡을 때 참고용.

## 원자료

| 파일 (공개 여부 검토 중 — `00_Inbox/공개여부검토/블랙업원자료/`, 로컬 보관) | 내용 |
| --- | --- |
| `3-blackup-full.txt` | 스크래핑 원본 전체 텍스트 |
| `3-blackup-products.xlsx` | 상품 목록 정리본 |
| `3-blackup-color-analysis.txt` | 색상명 빈도 분석 — 예: 블랙 138회, 멜란지그레이 75회, 아이보리 65회 순 |
| `3-blackup-keyword-analysis.txt` | 정제된 상품명 키워드 목록 (예: "페이드스웨트 슬림 후드 집업", "골지 브이넥 랩 긴팔티") |

## 왜 참고하는가

색상명·상품명 네이밍이 실제 베이직 브랜드에서 어떻게 관습적으로 쓰이는지 확인해, NQNQ의 [[3-visual-tone|비주얼 톤]]과 [[22-sku-code-system|SKU 코드 체계]]가 현실감 있게 설계됐는지 대조하는 용도. 별도 분석 결론 문서는 아직 없음 — 필요해지면 이 문서에 추가.

---
*관련 문서: [[3-visual-tone]] · [[22-sku-code-system]] · [[1-hautelogic]] · [[2-k3-fashion]]*
