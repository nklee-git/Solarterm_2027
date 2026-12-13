"""공급 지표 일 수집 — 네이버 쇼핑 검색 API로 키워드별 상품 수와 가격 분포를 하루 한 번 저장한다.

트렌드 물결 가설(카피 확산 → 공급 과잉)의 공급 쪽 관측이다. 쇼핑 상품 수 · 가격은 지난 시점 값을 되돌려 받을 수 없어서
**수집한 날만 남는다.** 상품 수(total)는 전체 일치 건수, 가격 분포는 관련도순 상위 100개 표본이다(표본 한계).

    python supply_snapshot.py --check            # 키 한 번만 확인(요청 1건)
    python supply_snapshot.py --limit 5          # 앞 5개 키워드만
    python supply_snapshot.py                    # 전체(하루 1회)
    python supply_snapshot.py --force            # 오늘 이미 받은 키워드도 다시

키는 파일에서 읽고 화면 · 문서에는 쓰지 않는다. 환경변수 NAVER_SEARCH_CLIENT_ID / NAVER_SEARCH_CLIENT_SECRET을 우선하고,
없으면 24절기_공개데이터분석_3/data/ 의 naver_search_key.txt, naver_key.txt 순으로 NAVER_CLIENT_ID · NAVER_CLIENT_SECRET 줄(이름=값)을 읽는다.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).parent
KEY_DIR = HERE.parent / "24절기_공개데이터분석_3" / "data"
KEYWORDS = HERE.parent / "24절기_공개데이터분석_3" / "keywords.csv"
OUT_DIR = HERE / "raw" / "supply"            # .gitignore 대상 — 월별 집계만 커밋한다
SUMMARY = OUT_DIR / "summary.csv"

URL = "https://openapi.naver.com/v1/search/shop.json"
DISPLAY = 100
SLEEP = 0.2
FASHION = {"패션의류", "패션잡화"}

FIELDS = ["date", "collected_at", "axis", "label", "keyword", "total", "sample_n", "fashion_n",
          "p0", "p10", "p25", "p50", "p75", "p90", "p100", "brands", "top_brand_share", "malls"]


def load_keys() -> tuple[str, str]:
    cid, secret = os.environ.get("NAVER_SEARCH_CLIENT_ID"), os.environ.get("NAVER_SEARCH_CLIENT_SECRET")
    if cid and secret:
        return cid, secret
    for name in ("naver_search_key.txt", "naver_key.txt"):
        f = KEY_DIR / name
        if not f.exists():
            continue
        vals = {}
        for line in f.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                vals[k.strip()] = v.strip()
        if {"NAVER_CLIENT_ID", "NAVER_CLIENT_SECRET"} <= vals.keys():
            return vals["NAVER_CLIENT_ID"], vals["NAVER_CLIENT_SECRET"]
    sys.exit("키가 없습니다 — NAVER_SEARCH_CLIENT_ID / NAVER_SEARCH_CLIENT_SECRET 환경변수 또는 data/naver_search_key.txt")


def search(session: requests.Session, query: str) -> dict:
    for attempt in range(4):
        r = session.get(URL, params={"query": query, "display": DISPLAY, "start": 1, "sort": "sim"}, timeout=20)
        if r.status_code == 200:
            return r.json()
        if r.status_code in (401, 403):
            # 키 종류가 맞지 않거나 검색 API 사용 신청이 안 된 경우 — 재시도해도 같다
            raise PermissionError(f"HTTP {r.status_code}: {r.text[:200]}")
        if r.status_code in (429, 500, 502, 503):
            time.sleep(2 ** attempt)
            continue
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
    raise RuntimeError("재시도 초과")


def summarize(resp: dict) -> dict:
    items = resp.get("items", [])
    fashion = [i for i in items if i.get("category1") in FASHION]
    prices = pd.Series([int(i["lprice"]) for i in fashion if str(i.get("lprice", "")).isdigit() and int(i["lprice"]) > 0])
    q = prices.quantile([0, .1, .25, .5, .75, .9, 1]).round().astype(int).tolist() if len(prices) else [None] * 7
    brands = [(i.get("brand") or i.get("maker") or "").strip() for i in fashion]
    brands = [b for b in brands if b]
    top = pd.Series(brands).value_counts().iloc[0] / len(brands) if brands else None
    return {
        "total": resp.get("total"), "sample_n": len(items), "fashion_n": len(fashion),
        "p0": q[0], "p10": q[1], "p25": q[2], "p50": q[3], "p75": q[4], "p90": q[5], "p100": q[6],
        "brands": len(set(brands)), "top_brand_share": round(top, 3) if top is not None else None,
        "malls": len({i.get("mallName") for i in fashion if i.get("mallName")}),
    }


def slim(resp: dict) -> dict:
    keep = ("title", "lprice", "mallName", "productId", "productType", "brand", "maker",
            "category1", "category2", "category3", "category4")
    return {"total": resp.get("total"),
            "items": [{k: re.sub(r"</?b>", "", str(i.get(k, ""))) for k in keep} for i in resp.get("items", [])]}


def keyword_rows(path: Path) -> list[tuple[str, str, str]]:
    df = pd.read_csv(path, encoding="utf-8-sig")
    rows = []
    for r in df.itertuples():
        for kw in str(r.keywords).split("|"):
            rows.append((r.axis, r.label, kw.strip()))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="요청 1건으로 키 확인")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    cid, secret = load_keys()
    session = requests.Session()
    session.headers.update({"X-Naver-Client-Id": cid, "X-Naver-Client-Secret": secret})

    if args.check:
        try:
            resp = search(session, "트렌치코트")
        except PermissionError as e:
            print("호출 실패(키 · 권한):", e)
            return 2
        print("호출 성공 — 트렌치코트 total =", resp.get("total"), "| 표본", len(resp.get("items", [])))
        return 0

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")
    done = set()
    if SUMMARY.exists():
        prev = pd.read_csv(SUMMARY, encoding="utf-8")
        done = set(prev.loc[prev["date"] == today, "keyword"])
    todo = [r for r in keyword_rows(KEYWORDS) if args.force or r[2] not in done]
    if args.limit:
        todo = todo[: args.limit]

    raw, new_file = {}, not SUMMARY.exists()
    with SUMMARY.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        for axis, label, kw in todo:
            try:
                resp = search(session, kw)
            except PermissionError as e:
                print("호출 실패(키 · 권한):", e)
                return 2
            row = {"date": today, "collected_at": datetime.now().isoformat(timespec="seconds"),
                   "axis": axis, "label": label, "keyword": kw, **summarize(resp)}
            w.writerow(row)
            f.flush()
            raw[kw] = slim(resp)
            time.sleep(SLEEP)

    if raw:
        part = OUT_DIR / f"{today}.json.gz"
        merged = {}
        if part.exists():
            merged = json.loads(gzip.open(part, "rt", encoding="utf-8").read())
        merged.update(raw)
        with gzip.open(part, "wt", encoding="utf-8") as g:
            json.dump(merged, g, ensure_ascii=False)
    print(f"{today}: {len(todo)}개 키워드 수집 → {SUMMARY.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
