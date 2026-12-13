"""capture.py가 남긴 raw/<날짜>/<스펙>/ 의 shots_dom.json + meta.json 을 읽어 상위 50 순위표(CSV)로 만든다.

    python build_csv.py                 # raw/ 아래 shots_dom.json 이 있는 모든 날짜
    python build_csv.py 2026-10-27      # 지정한 날짜만

결과는 raw/<날짜>/ranks.csv (로컬 전용, .gitignore 대상). 월별 집계 CSV는 이 파일들에서 따로 만든다.
복종군은 규칙 사전이 생기기 전까지 비워 둔다.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
RAW = HERE / "raw"
TOP = 50

COLUMNS = ["date", "time_slot", "slot", "spec_id", "platform", "gender", "age_band", "category", "period_option",
           "rank", "brand", "product_name", "price", "discount_flag", "badge", "복종군", "분류_출처", "비고",
           "list_price", "discount_pct", "viewers", "buyers", "likes", "reviews"]

AGE = {"무신사": "전체연령"}
NUM = re.compile(r"^[\d,]+$")


def to_int(s: str | None):
    return int(s.replace(",", "")) if s else ""


def parse_musinsa(t: list[str]) -> dict:
    """[배지?, 브랜드, 상품명, 할인율?, 가격원, N명이 보는 중, N명이 구매 중, 도착보장?]"""
    p = next((i for i, x in enumerate(t) if x.endswith("원")), None)
    if p is None or p < 2:
        return {}
    pct = ""
    name_i = p - 1
    if t[name_i].endswith("%"):
        pct = t[name_i].rstrip("%")
        name_i -= 1
    if name_i < 1:
        return {}
    badges = t[:name_i - 1]
    rest = t[p + 1:]
    delivery = [x for x in rest if "도착보장" in x or "무료배송" in x or x.startswith("무신사")]
    return {
        "brand": t[name_i - 1], "product_name": t[name_i], "price": to_int(t[p][:-1]),
        "discount_pct": pct, "discount_flag": "Y" if pct else "N",
        "badge": "|".join(badges + delivery),
        "viewers": next((x for x in rest if x.endswith("보는 중")), "").replace("명이 보는 중", ""),
        "buyers": next((x for x in rest if x.endswith("구매 중")), "").replace("명이 구매 중", ""),
    }


def parse_29cm(t: list[str]) -> dict:
    """[브랜드, 상품명, 정가, 'N%판매가'?, 쿠폰/무료배송/신상품…, 좋아요, 리뷰]"""
    if len(t) < 3:
        return {}
    list_price = t[2]
    pct, price, i = "", list_price, 3
    m = re.match(r"^(\d+)%([\d,]+)$", t[3]) if len(t) > 3 else None
    if m:
        pct, price, i = m.group(1), m.group(2), 4
    flags = [x for x in t[i:] if not NUM.match(x)]
    nums = [x for x in t[i:] if NUM.match(x)]
    return {
        "brand": t[0], "product_name": t[1], "price": to_int(price), "list_price": to_int(list_price),
        "discount_pct": pct, "discount_flag": "Y" if pct else "N", "badge": "|".join(flags),
        "likes": to_int(nums[0]) if len(nums) > 0 else "", "reviews": to_int(nums[1]) if len(nums) > 1 else "",
    }


PARSERS = {"무신사": parse_musinsa, "29CM": parse_29cm}


def build_day(day: Path) -> tuple[int, list[str]]:
    rows, notes = [], []
    # raw/<날짜>/<스펙>/ (일 1회) 와 raw/<날짜>/<slot>/<스펙>/ (시간대 파일럿) 둘 다 읽는다
    for dom in sorted(day.rglob("shots_dom.json")):
        spec_dir = dom.parent
        meta = spec_dir / "meta.json"
        if not meta.exists():
            continue
        slot = spec_dir.parent.name if spec_dir.parent != day else ""
        m = json.loads(meta.read_text(encoding="utf-8"))
        parse = PARSERS.get(m["platform"])
        if not parse:
            continue
        best: dict[int, dict] = {}   # 같은 순위가 여러 장에 찍히면 카드가 통째로 보인 쪽을 쓴다
        for cards in json.loads(dom.read_text(encoding="utf-8")).values():
            for c in cards:
                r = int(c["rank"])
                if r <= TOP and (r not in best or (c["fully_visible"] and not best[r]["fully_visible"])):
                    best[r] = c
        category = "아우터" if "아우터" in m["screen"] else "전체"
        started = m["started"]
        for r in range(1, TOP + 1):
            c = best.get(r)
            if not c:
                continue
            d = parse(c["text"])
            if not d:
                continue
            memo = []
            if not c["fully_visible"]:
                memo.append("카드 일부만 보임")
            if d["product_name"].endswith("…"):
                memo.append("상품명 말줄임")
            rows.append({"date": started[:10], "time_slot": started[11:13] + "시대", "slot": slot, "spec_id": m["spec_id"],
                         "platform": m["platform"], "gender": "여성", "age_band": AGE.get(m["platform"], ""),
                         "category": category, "period_option": "실시간", "rank": r, "복종군": "", "분류_출처": "",
                         "비고": "; ".join(memo), **d})
        missing = [r for r in range(1, TOP + 1) if r not in best]
        notes.append(f"{day.name} {slot} {m['spec_id']}: {sum(1 for r in rows if r['spec_id'] == m['spec_id'] and r['slot'] == slot)}/{TOP}행"
                     + (f", 빠진 순위 {missing}" if missing else ""))
    if rows:
        with open(day / "ranks.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS)
            w.writeheader()
            w.writerows({k: r.get(k, "") for k in COLUMNS} for r in rows)
    return len(rows), notes


def main():
    days = [RAW / a for a in sys.argv[1:]] or sorted(p for p in RAW.iterdir() if p.is_dir())
    for day in days:
        n, notes = build_day(day)
        if n:
            print(f"{day.name}: ranks.csv {n}행")
            for x in notes:
                print("  ", x)


if __name__ == "__main__":
    main()
