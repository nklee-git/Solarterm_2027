"""발주 트리거 절기 역산: "절기 K에 발주하면 리드타임 뒤 도착이 상승 시작보다 앞서는가"를 해마다 확인한다.

품목군마다 "해마다 같은 절기에 발주"하는 고정 규칙을 24개 절기 전부에 대해 돌려 보고,
도착일(절기 시작일 + 리드타임)이 그 해 상승 시작일 이전인 해가 90% 이상인 절기 중 가장 늦은 것을
"발주 트리거 절기"로 잡는다. (탐색용 — 리드타임은 2차 공장 마스터의 52일 가정)

    python check_trigger.py
"""
from pathlib import Path

import pandas as pd

from solar_terms import TERM_NAMES, term_table

HERE = Path(__file__).parent
LEAD_DAYS = 52        # 발주 → 입고
COVER = 0.9           # 도착이 상승 시작보다 앞서야 하는 해의 비율
GROUPS = {
    "간절기 아우터(가을)": (["하프트렌치", "크롭자켓", "가디건", "바이커자켓", "바람막이", "후드집업", "트렌치코트", "블루종", "야상", "워크자켓", "야구점퍼"], "가을"),
    "코트류": (["코트", "숏코트", "하프코트", "롱코트", "떡볶이코트", "발마칸코트", "케이프코트"], "연1회"),
    "경량패딩": (["경량패딩"], "연1회"),
    "패딩류": (["패딩", "숏패딩", "패딩코트", "야상패딩"], "연1회"),
    "롱패딩": (["롱패딩"], "연1회"),
    "간절기 아우터(봄)": (["트렌치코트", "하프트렌치", "바람막이", "블루종", "야상", "바이커자켓", "워크자켓", "크롭자켓"], "봄"),
    "여름(반팔 · 린넨 · 민소매 · 숏팬츠)": (["반팔", "린넨", "민소매", "숏팬츠"], "연1회"),
}

pd.set_option("display.width", 220, "display.unicode.east_asian_width", True)
on = pd.read_csv(HERE / "out" / "naver_search_f20__D_상승시작일_연도별.csv", parse_dates=["onset"])
terms = term_table(2014, 2026)

rows = []
for g, (members, season) in GROUPS.items():
    o = on[on["label"].isin(members) & (on["시즌"] == season)]
    # 연도별 묶음 시작일 = 구성 품목 시작일의 중앙값
    onset = o.groupby(o["onset"].dt.year)["onset"].apply(lambda x: x.sort_values().iloc[len(x) // 2])
    base = pd.Series([terms[terms["start"] <= d]["term"].iloc[-1] for d in onset]).mode()[0]
    # 해마다 같은 이름의 절기에 발주하는 고정 규칙 — 그 해 시작일 직전에 온 해당 절기의 시작일을 발주일로 본다
    cands = []
    for name in TERM_NAMES:
        margins = []
        for d in onset:
            trig = terms[(terms["term"] == name) & (terms["start"] <= d)]["start"].iloc[-1]
            margins.append((d - (trig + pd.Timedelta(days=LEAD_DAYS))).days)   # 양수 = 도착이 시작보다 앞섬
        m = pd.Series(margins)
        cands.append((name, (m >= 0).mean(), m.median(), sorted(margins)))
    # 조건을 만족하는 절기 중 가장 늦게 발주하는(여유일 중앙값이 가장 작은) 절기
    name, cover, med, margins = min((c for c in cands if c[1] >= COVER), key=lambda c: c[2])
    back = (TERM_NAMES.index(base) - TERM_NAMES.index(name)) % 24
    rows.append({
        "품목군": g, "상승 시작(범위)": f"{onset.dt.strftime('%m-%d').min()}~{onset.dt.strftime('%m-%d').max()}",
        "시작 절기": base, "발주 트리거 절기": name, "몇 절기 앞": back,
        "도착이 앞선 해": f"{int(round(cover * len(onset)))}/{len(onset)}",
        "여유일(최소~중앙~최대)": f"{margins[0]}~{margins[len(margins) // 2]}~{margins[-1]}",
    })
print(pd.DataFrame(rows).set_index("품목군").to_string())
