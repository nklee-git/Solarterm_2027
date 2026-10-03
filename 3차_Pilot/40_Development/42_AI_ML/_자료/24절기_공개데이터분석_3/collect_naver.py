"""네이버 데이터랩 수집 — 검색어 트렌드 + 쇼핑인사이트(분야 내 키워드 클릭).

키는 환경변수로만 받는다(저장소 · 문서에 적지 않는다).
    NAVER_CLIENT_ID, NAVER_CLIENT_SECRET

사용:
    python collect_naver.py --source search
    python collect_naver.py --source shopping
    python collect_naver.py --source search --dry-run     # 요청 본문만 출력, 호출 없음

결과: data/naver_{source}_{대상}.csv  (date, axis, label, ratio, rel, anchor_ratio, batch)
- ratio: API 원값. 한 요청 안에서 최댓값이 100인 상대 지수라 요청끼리는 바로 비교할 수 없다.
- rel:   같은 요청에 넣은 기준 키워드(anchor)의 기간 평균으로 나눈 값 — 요청 간 비교용.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).parent
# 네이버 클라우드 플랫폼 NAVER API HUB(종량제) — 옛 개발자센터 데이터랩 API와 요청 본문은 같고 주소 · 헤더만 다르다
API = {
    "search": "https://naverapihub.apigw.ntruss.com/search-trend/v1/search",
    "shopping": "https://naverapihub.apigw.ntruss.com/shopping/v1/category/keywords",
}
START = {"search": "2016-01-01", "shopping": "2017-08-01"}  # 각 API가 제공하는 가장 이른 날짜
# 한 요청에 5개까지 넣을 수 있지만, 일 단위 전체 기간(약 3,900일)은 5개면 400 오류가 난다
# (9/30 확인: 4개 · 약 14,600점은 성공, 5개 · 약 19,600점은 실패) → 여유를 두고 기준 1 + 대상 2
GROUPS_PER_CALL = 3

# 대상 고객층. 두 API의 연령 코드 체계가 다르다.
#   검색어 트렌드: "3"=19~24세, "4"=25~29세 / 쇼핑인사이트: "20"=20대
AUDIENCES = {
    "f20": {"gender": "f", "search_ages": ["3", "4"], "shopping_ages": ["20"]},
    "all": {"gender": "", "search_ages": [], "shopping_ages": []},
}
SHOPPING_CATEGORY = "50000167"  # 패션의류 > 여성의류 (확인 예정: 데이터랩 화면의 cid와 대조)


def load_keywords(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str).fillna("")
    df["keyword_list"] = df["keywords"].str.split("|")
    return df


def build_body(source: str, batch: pd.DataFrame, audience: dict, end: str) -> dict:
    # device · gender · ages는 선택 항목 — 전체 대상이면 아예 넣지 않는다
    body = {"startDate": START[source], "endDate": end, "timeUnit": "date"}
    if audience["gender"]:
        body["gender"] = audience["gender"]
    ages = audience[f"{source}_ages"]
    if ages:
        body["ages"] = ages
    if source == "search":
        body["keywordGroups"] = [
            {"groupName": r.label, "keywords": r.keyword_list[:20]} for r in batch.itertuples()
        ]
    else:
        # 쇼핑인사이트 키워드 API는 그룹당 검색어 1개 — 목록의 첫 번째(대표어)만 쓴다
        body["category"] = SHOPPING_CATEGORY
        body["keyword"] = [
            {"name": r.label, "param": r.keyword_list[:1]} for r in batch.itertuples()
        ]
    return body


def call(source: str, body: dict) -> dict:
    headers = {
        "X-NCP-APIGW-API-KEY-ID": os.environ["NAVER_CLIENT_ID"],
        "X-NCP-APIGW-API-KEY": os.environ["NAVER_CLIENT_SECRET"],
        "Content-Type": "application/json",
    }
    for attempt in range(3):
        resp = requests.post(API[source], headers=headers,
                             data=json.dumps(body, ensure_ascii=False).encode("utf-8"), timeout=30)
        if resp.status_code == 200:
            return resp.json()
        if resp.status_code in (429, 500, 503):
            time.sleep(2 * (attempt + 1))
            continue
        break
    raise RuntimeError(f"{source} API {resp.status_code}: {resp.text[:300]}")


def parse(result: dict, batch: pd.DataFrame, batch_no: int, anchor: str) -> pd.DataFrame:
    axis_of = dict(zip(batch["label"], batch["axis"]))
    rows = [
        {"date": p["period"], "label": g["title"], "ratio": p["ratio"]}
        for g in result["results"] for p in g["data"]
    ]
    # 지수가 0인 날은 응답에서 빠진다 — 0으로 채운다. 단, 아직 집계되지 않은 최근 날짜를
    # 0으로 만들지 않도록 응답에 실제로 나온 마지막 날짜까지만 채운다
    last = max((r["date"] for r in rows), default=result["endDate"])
    full = pd.MultiIndex.from_product(
        [pd.date_range(result["startDate"], last).strftime("%Y-%m-%d"),
         list(batch["label"])], names=["date", "label"])
    df = (pd.DataFrame(rows, columns=["date", "label", "ratio"])
          .set_index(["date", "label"]).reindex(full).reset_index())
    df["ratio"] = df["ratio"].fillna(0.0)
    df["axis"] = df["label"].map(axis_of)
    df["batch"] = batch_no

    anchor_series = df[df["label"] == anchor].set_index("date")["ratio"]
    df["anchor_ratio"] = df["date"].map(anchor_series)
    anchor_mean = anchor_series.mean()
    df["rel"] = df["ratio"] / anchor_mean if anchor_mean else float("nan")
    return df


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=list(API), required=True)
    ap.add_argument("--audience", choices=list(AUDIENCES), default="f20")
    ap.add_argument("--keywords", type=Path, default=HERE / "keywords.csv")
    ap.add_argument("--out-dir", type=Path, default=HERE / "data")
    ap.add_argument("--end", default=date.today().isoformat())
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    # 키 파일(data/naver_key.txt, .gitignore 대상)이 있으면 환경변수 대신 읽는다 — 줄마다 이름=값
    key_file = HERE / "data" / "naver_key.txt"
    if key_file.exists():
        for line in key_file.read_text(encoding="utf-8-sig").splitlines():
            name, sep, value = line.partition("=")
            if sep and name.strip() in ("NAVER_CLIENT_ID", "NAVER_CLIENT_SECRET"):
                os.environ.setdefault(name.strip(), value.strip().strip('"'))
    if not args.dry_run and not {"NAVER_CLIENT_ID", "NAVER_CLIENT_SECRET"} <= os.environ.keys():
        sys.exit("키가 없습니다 — data/naver_key.txt 또는 환경변수 NAVER_CLIENT_ID / NAVER_CLIENT_SECRET 을 설정하세요.")

    kw = load_keywords(args.keywords)
    anchor_row = kw[kw["axis"] == "기준"]
    if len(anchor_row) != 1:
        sys.exit("keywords.csv 에 axis=기준 행이 정확히 1개 있어야 합니다.")
    anchor = anchor_row.iloc[0]["label"]
    targets = kw[kw["axis"] != "기준"].reset_index(drop=True)
    if args.source == "shopping":
        # 재현 축(목도리 · 운동화 · 가방)은 여성의류 분야가 아니라 쇼핑 수집에서 뺀다
        targets = targets[targets["axis"] != "재현"].reset_index(drop=True)

    step = GROUPS_PER_CALL - 1
    frames = []
    for batch_no, i in enumerate(range(0, len(targets), step)):
        batch = pd.concat([anchor_row, targets.iloc[i:i + step]], ignore_index=True)
        body = build_body(args.source, batch, AUDIENCES[args.audience], args.end)
        if args.dry_run:
            print(json.dumps(body, ensure_ascii=False, indent=1))
            continue
        # 호출이 과금 대상이라 응답 원본을 남기고, 다시 돌릴 때는 저장본을 쓴다(키워드를 바꾸면 raw를 지울 것)
        cache = args.out_dir / "raw" / f"naver_{args.source}_{args.audience}_{batch_no:02d}.json"
        if cache.exists() and json.loads(cache.read_text(encoding="utf-8"))["_body"] == body:
            result = json.loads(cache.read_text(encoding="utf-8"))
        else:
            result = call(args.source, body)
            result["_body"] = body
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        df = parse(result, batch, batch_no, anchor)
        frames.append(df)
        print(f"[{batch_no}] {', '.join(batch['label'])} → {len(df):,}행")
        time.sleep(0.3)

    if args.dry_run:
        return
    out = pd.concat(frames, ignore_index=True)
    # 기준 키워드는 요청마다 중복되므로 첫 요청 것만 남긴다
    out = out[(out["label"] != anchor) | (out["batch"] == 0)]
    args.out_dir.mkdir(parents=True, exist_ok=True)
    path = args.out_dir / f"naver_{args.source}_{args.audience}.csv"
    out.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"저장: {path} ({len(out):,}행, {out['label'].nunique()}개 키워드)")


if __name__ == "__main__":
    main()
