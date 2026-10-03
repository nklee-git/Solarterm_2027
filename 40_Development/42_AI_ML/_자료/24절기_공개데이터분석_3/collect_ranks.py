"""데이터랩 쇼핑인사이트 — 절기 구간별 인기검색어 상위 100 (여성의류, 20대 여성).

가을 · 겨울 구간(입추~대설)만 모은다. 사전예측 문서의 K 예측이 이 구간만 다루기 때문.
응답 원본은 data/raw_ranks/에 남기고, 다시 돌리면 저장본을 쓴다(요청을 반복하지 않음).

    python collect_ranks.py                 # 2017~2025 수집 + 분류표 저장
    python collect_ranks.py --dry-run       # 요청할 구간 목록만 출력
    python collect_ranks.py --years 2026    # 특정 연도만(관측 회차용)
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import pandas as pd
import requests

from solar_terms import term_table

HERE = Path(__file__).parent
URL = "https://datalab.naver.com/shoppingInsight/getCategoryKeywordRank.naver"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Referer": "https://datalab.naver.com/shoppingInsight/sCategory.naver",
    "X-Requested-With": "XMLHttpRequest",
}
CATEGORY = "50000167"          # 패션의류 > 여성의류
AGE, GENDER = "20", "f"
PAGES = 5                      # 20개씩 5쪽 = 상위 100
FIRST_YEAR = 2017              # 쇼핑인사이트 제공 시작 2017-08-01
SEASON_TERMS = ["입추", "처서", "백로", "추분", "한로", "상강", "입동", "소설", "대설"]
SLEEP = 0.8

# 복종 분류 — 사전예측 문서 1절에서 고정한 순서. 위에서부터 먼저 맞는 것으로 정한다.
# "퍼"는 점퍼 · 퍼플 · 슈퍼에 섞이므로 단독어로 쓰지 않고 조합만 본다.
RULES = [
    ("패딩", r"패딩|다운|푸퍼|덕다운|구스다운"),
    ("퍼·무스탕", r"무스탕|퍼자켓|퍼재킷|퍼코트|퍼가디건|퍼베스트|페이크퍼|폭스퍼|라쿤퍼"),
    ("트렌치", r"트렌치"),
    ("코트", r"코트"),
    ("플리스", r"플리스|후리스|양털|뽀글이|덤블|테디"),
    ("간절기아우터", r"야상|블루종|바람막이|워크자켓|워크재킷|항공점퍼|봄버|야구점퍼|야구잠바|바시티|"
                    r"필드자켓|라이더자켓|바이커자켓|가죽자켓|레더자켓|스웨이드자켓|트위드자켓|블레이저|"
                    r"점퍼|잠바|자켓|재킷|아우터"),
    ("후드집업", r"후드집업|집업|후드티|후디|맨투맨|스웨트셔츠"),
    ("가디건", r"가디건"),
    ("니트", r"니트|스웨터|풀오버|터틀넥|목폴라|캐시미어|앙고라|울"),
    ("원피스", r"원피스|드레스"),
    ("기타의류", r"티셔츠|셔츠|블라우스|팬츠|바지|청바지|데님|스커트|치마|레깅스|조끼|베스트|나시|"
                 r"민소매|반팔|긴팔|칠부|7부|슬랙스|조거|한복"),
]
SUB_PADDING = [("경량패딩", r"경량|라이트다운|라이트 다운|에어"), ("롱패딩", r"롱패딩|롱 패딩"),
               ("숏패딩", r"숏패딩|숏 패딩|크롭패딩")]


def classify(keyword: str) -> tuple[str, str]:
    """(복종군, 세부) — 어디에도 안 걸리면 '브랜드·기타'."""
    k = keyword.replace(" ", "")
    for name, pattern in RULES:
        if re.search(pattern.replace(" ", ""), k):
            if name != "패딩":
                return name, ""
            for sub, sub_pattern in SUB_PADDING:
                if re.search(sub_pattern.replace(" ", ""), k):
                    return name, sub
            return name, "기타패딩"
    return "브랜드·기타", ""


def intervals(years: list[int]) -> list[dict]:
    """절기 구간 목록 — 시작일부터 다음 절기 전날까지."""
    table = term_table(min(years) - 1, max(years) + 1).reset_index(drop=True)
    out = []
    for i, row in table.iterrows():
        if row["term"] not in SEASON_TERMS or row["start"].year not in years:
            continue
        end = table.at[i + 1, "start"] - pd.Timedelta(days=1)
        out.append({"연도": row["start"].year, "절기": row["term"], "절기순번": row["term_idx"],
                    "시작": row["start"].date().isoformat(), "종료": end.date().isoformat()})
    return out


def fetch(start: str, end: str, cache: Path) -> list[str]:
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))["keywords"]
    keywords = []
    for page in range(1, PAGES + 1):
        resp = requests.post(URL, headers=HEADERS, timeout=20, data={
            "cid": CATEGORY, "timeUnit": "date", "startDate": start, "endDate": end,
            "age": AGE, "gender": GENDER, "device": "", "page": page, "count": 20})
        resp.raise_for_status()
        keywords += [x["keyword"] for x in json.loads(resp.text).get("ranks", [])]
        time.sleep(SLEEP)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"start": start, "end": end, "keywords": keywords},
                                ensure_ascii=False), encoding="utf-8")
    return keywords


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, nargs="+",
                    default=list(range(FIRST_YEAR, 2026)))
    ap.add_argument("--out-dir", type=Path, default=HERE / "data")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    items = intervals(args.years)
    print(f"구간 {len(items)}개 · 예상 요청 {len(items) * PAGES}회 "
          f"(저장본이 있으면 그만큼 줄어듦)\n")
    if args.dry_run:
        print(pd.DataFrame(items).to_string(index=False))
        return

    rows = []
    for n, it in enumerate(items, 1):
        cache = args.out_dir / "raw_ranks" / f"{it['연도']}_{it['절기순번']:02d}_{it['절기']}.json"
        hit = cache.exists()
        for rank, kw in enumerate(fetch(it["시작"], it["종료"], cache), 1):
            group, sub = classify(kw)
            rows.append({**it, "순위": rank, "키워드": kw, "복종군": group, "세부": sub})
        print(f"[{n}/{len(items)}] {it['연도']} {it['절기']} {it['시작']}~{it['종료']}"
              f"{' (저장본)' if hit else ''}")

    df = pd.DataFrame(rows)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    path = args.out_dir / "datalab_절기별_인기검색어.csv"
    df.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"\n저장: {path} ({len(df):,}행)\n")

    pd.set_option("display.width", 220, "display.unicode.east_asian_width", True, "display.max_rows", 60)
    pivot = (df[df["복종군"] != "브랜드·기타"]
             .pivot_table(index="절기", columns="연도", values="순위", aggfunc="count", fill_value=0)
             .reindex(SEASON_TERMS))
    print("절기별 의류 키워드 수(상위 100 중)\n", pivot.to_string())
    for group in ("패딩", "코트", "트렌치", "간절기아우터", "퍼·무스탕", "니트"):
        t = (df[df["복종군"] == group]
             .pivot_table(index="절기", columns="연도", values="순위", aggfunc="count", fill_value=0)
             .reindex(SEASON_TERMS, fill_value=0))
        print(f"\n[{group}]\n{t.to_string()}")


if __name__ == "__main__":
    main()
