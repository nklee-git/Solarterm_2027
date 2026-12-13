"""랭킹 화면 스크롤 캡처 (스파이크) — 스펙 ID별 화면을 열어 상위 N개까지 천천히 스크롤하며 스크린샷을 남긴다.

캡처 원본은 raw/<날짜>/ 아래에 저장한다(.gitignore 제외 대상). 화면당 하루 1회 · 느린 스크롤이 전제다.

    python capture.py C1 C2 C5 C6      # 지정한 스펙만
    python capture.py C1 --top 50
    python capture.py C1 C2 C5 C6 --slot s0900   # 시간대 파일럿: raw/<날짜>/s0900/ 아래에 저장
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
MUSINSA = "https://www.musinsa.com/main/musinsa/ranking"
C29 = "https://www.29cm.co.kr/store/best-items?category_large_code=268100100"   # 여성의류
ABLY = "https://m.a-bly.com/"

# 무신사: 성별(gf) · 연령(ageBand)은 주소의 쿼리값으로 먹지만, 카테고리는 주소값이 적용되지 않아(10/22 확인)
# 화면의 카테고리 탭을 눌러 지정한다.
SPECS = {
    "C1": {"platform": "무신사", "screen": "여성-전체-전체연령-실시간",
           "url": f"{MUSINSA}?gf=F&sectionId=200&ageBand=AGE_BAND_ALL"},
    "C2": {"platform": "무신사", "screen": "여성-아우터-전체연령-실시간",
           "url": f"{MUSINSA}?gf=F&sectionId=200&ageBand=AGE_BAND_ALL", "category": "아우터"},
    # 29CM: 여성의류 BEST는 주소의 category_large_code로 지정, 하위 카테고리 · 기간은 화면의 라디오 라벨을 누른다
    "C5": {"platform": "29CM", "site": "29cm", "screen": "여성의류-전체-실시간", "url": C29},
    "C6": {"platform": "29CM", "site": "29cm", "screen": "여성의류-아우터-실시간", "url": C29, "category": "아우터"},
    # 에이블리: 자동 브라우저에는 Cloudflare 사람 확인이 먼저 나온다(10/23). 우회하지 않고 막힘으로 기록한다.
    "C3": {"platform": "에이블리", "site": "ably", "screen": "패션-전체", "url": ABLY},
    "C4": {"platform": "에이블리", "site": "ably", "screen": "패션-아우터", "url": ABLY},
}

# 사이트별 설정: 상품 링크 · 카드(순위 순서) · 화면 위쪽에 가려지는 높이(고정 머리글)
SITES = {
    "musinsa": {"links": 'a[href*="/products/"]', "top_margin": 200},
    "29cm": {"links": 'a[href*="/product/catalog/"]', "top_margin": 130},
    "ably": {"links": 'a[href*="/goods/"]', "top_margin": 100},
}
BOT_CHECK_TEXTS = ("사람인지 확인", "에이블리에 연결하고 있습니다", "Just a moment", "Verify you are human")

VIEWPORT = {"width": 1280, "height": 1300}   # 좁으면 4열 중 한 열이 잘린다
STEP = 0.4            # 카드 한 줄(약 420px)이 어느 캡처엔가 통째로 들어오도록 화면 높이의 40%씩만 내린다
PAUSE = 1.6           # 스크롤 사이 대기(초)
MAX_STEPS = 60


def count_products(page, links: str) -> int:
    """화면에 올라온 서로 다른 상품 링크 수 — 중단 조건으로만 쓴다."""
    return page.evaluate(
        """(sel) => new Set([...document.querySelectorAll(sel)]
            .map(a => a.href.split('?')[0].split('#')[0])).size""", links)


def bottom_of_nth(page, links: str, n: int):
    """문서 기준으로 n번째 상품 링크의 아래쪽 좌표. 아직 그만큼 올라오지 않았으면 None."""
    return page.evaluate(
        """([sel, n]) => {
            const seen = new Set(), els = [];
            for (const a of document.querySelectorAll(sel)) {
                const k = a.href.split('?')[0].split('#')[0];
                if (!seen.has(k)) { seen.add(k); els.push(a); }
            }
            if (els.length < n) return null;
            return els[n - 1].getBoundingClientRect().bottom + window.scrollY;
        }""", [links, n])


def visible_cards(page, site: str, top_margin: int) -> list[dict]:
    """지금 화면에 들어온 카드의 순위 · 글자 — 읽기 정확도 대조용(수집 본선에는 쓰지 않음)."""
    if site == "musinsa":
        js = r"""(m) => [...document.querySelectorAll('div[class*="UIProductColumn__Wrap"][class*="gtm-view-item-list"]')]
            .map(d => ({r: d.getBoundingClientRect(), t: d.innerText}))
            .filter(x => x.r.bottom > 0 && x.r.top < window.innerHeight)
            .map(x => ({rank: x.t.split(/\n/)[0].trim(),
                        fully_visible: x.r.top >= m && x.r.bottom <= window.innerHeight - 60,
                        text: x.t.split(/\n/).map(s => s.trim()).filter(Boolean).slice(1)}))"""
    else:
        # 순위 숫자가 글자로 들어 있지 않은 화면 — 카드(li)가 순위 순서로 늘어선 것으로 보고 순번을 순위로 쓴다
        js = r"""(m) => { const seen = new Set(), cards = [];
            for (const a of document.querySelectorAll('a[href*="/product/catalog/"]')) {
                const li = a.closest('li'); if (li && !seen.has(li)) { seen.add(li); cards.push(li); } }
            return cards.map((d, i) => ({r: d.getBoundingClientRect(), t: d.innerText, rank: String(i + 1)}))
                .filter(x => x.r.bottom > 0 && x.r.top < window.innerHeight)
                .map(x => ({rank: x.rank, fully_visible: x.r.top >= m && x.r.bottom <= window.innerHeight - 20,
                            text: x.t.split(/\n/).map(s => s.trim()).filter(Boolean)})) }"""
    return page.evaluate(js, top_margin)


def capture(spec_id: str, top: int, out_root: Path, headless: bool) -> dict:
    spec = SPECS[spec_id]
    site = spec.get("site", "musinsa")
    links, top_margin = SITES[site]["links"], SITES[site]["top_margin"]
    out = out_root / spec_id
    out.mkdir(parents=True, exist_ok=True)
    result = {"spec_id": spec_id, **spec, "started": datetime.now().isoformat(timespec="seconds")}

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=headless)
        ctx = browser.new_context(viewport=VIEWPORT, device_scale_factor=1, locale="ko-KR")
        page = ctx.new_page()
        resp = page.goto(spec["url"], wait_until="domcontentloaded", timeout=45000)
        result["http_status"] = resp.status if resp else None
        page.wait_for_timeout(5000)
        body = page.inner_text("body") if page.query_selector("body") else ""
        if result["http_status"] in (403, 429, 503) or any(t in body or t in page.title() for t in BOT_CHECK_TEXTS):
            # 사람 확인 화면은 넘지 않는다 — 막힘으로 기록하고 끝낸다
            page.screenshot(path=str(out / "blocked.png"))
            result.update(blocked="bot-check", shots=0, products_seen=0, title=page.title(),
                          final_url=page.url, finished=datetime.now().isoformat(timespec="seconds"))
            browser.close()
            (out / "meta.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            return result
        if site == "musinsa":
            # 기본 칩은 "신상" — 사전예측 관측 규칙(7.1절)대로 "전체" 칩으로 고정한다
            page.locator('button[class*="UIThemeTab__Item"]:has-text("전체")').first.click()
            page.wait_for_timeout(3000)
            result["chip"] = "전체"
            if spec.get("category"):
                page.locator(f'button[class*="UICategoryTab__Item"]:has-text("{spec["category"]}")').first.click()
                page.wait_for_timeout(3000)
        elif site == "29cm":
            if spec.get("category"):
                page.get_by_text(spec["category"], exact=True).first.click()
                page.wait_for_timeout(3000)
            page.get_by_text("실시간", exact=True).first.click()
            page.wait_for_timeout(3000)
            result["period"] = "실시간"
        if spec.get("category"):
            result["category"] = spec["category"]
        result["final_url"] = page.url
        result["title"] = page.title()
        # 화면에 적힌 갱신 시각("N분 전" 등) — 시간대 파일럿에서 갱신 간격을 읽는 데 쓴다
        body = page.inner_text("body") if page.query_selector("body") else ""
        result["updated_hint"] = re.findall(r".{0,15}\d+\s*(?:초|분|시간)\s*전.{0,15}", body)[:3]

        shots, stalled, dom_by_shot = 0, 0, {}
        for i in range(MAX_STEPS):
            page.screenshot(path=str(out / f"{i:02d}.png"))
            shots += 1
            dom_by_shot[f"{i:02d}.png"] = visible_cards(page, site, top_margin)
            n = count_products(page, links)
            result["products_seen"] = n
            # 상위 N번째 카드의 가격 줄까지 화면에 들어온 뒤에 멈춘다(DOM에 올라온 것과 찍힌 것은 다르다)
            bottom = bottom_of_nth(page, links, top)
            if bottom is not None and page.evaluate("window.scrollY + window.innerHeight") >= bottom + 200:
                result["stopped"] = f"top{top}-captured"
                break
            before = page.evaluate("window.scrollY")
            page.mouse.wheel(0, int(VIEWPORT["height"] * STEP))
            page.wait_for_timeout(int(PAUSE * 1000))
            after = page.evaluate("window.scrollY")
            stalled = stalled + 1 if after == before else 0
            if stalled >= 2:
                result["stopped"] = "scroll-end"
                break

        (out / "shots_dom.json").write_text(json.dumps(dom_by_shot, ensure_ascii=False, indent=1), encoding="utf-8")
        result["shots"] = shots
        result["finished"] = datetime.now().isoformat(timespec="seconds")
        browser.close()

    (out / "meta.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("specs", nargs="+", choices=sorted(SPECS))
    ap.add_argument("--top", type=int, default=50)
    ap.add_argument("--slot", help="같은 날 여러 번 찍을 때 시각 이름(예: s0900) — raw/<날짜>/<slot>/ 아래에 저장")
    ap.add_argument("--headed", action="store_true", help="창을 띄워서 실행")
    args = ap.parse_args()

    out_root = HERE / "raw" / datetime.now().strftime("%Y-%m-%d")
    if args.slot:
        out_root = out_root / args.slot
    for sid in args.specs:
        r = capture(sid, args.top, out_root, headless=not args.headed)
        print(sid, json.dumps({k: r.get(k) for k in ("http_status", "blocked", "products_seen", "shots", "stopped")},
                              ensure_ascii=False))
        time.sleep(5)
    return 0


if __name__ == "__main__":
    sys.exit(main())
