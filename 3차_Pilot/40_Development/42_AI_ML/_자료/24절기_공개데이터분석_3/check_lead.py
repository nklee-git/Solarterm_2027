"""선행 구매 가설 점검: 사람들은 "며칠 뒤의 기온"에 맞춰 찾는가.

오늘의 관심 지수를 L일 뒤 최저기온(7일 평균)으로 설명했을 때, 빠진 해를 가장 잘 맞히는 L을 품목별로 찾는다.
L = 0 이면 오늘 기온에 반응, L > 0 이면 L일 앞서 찾는다는 뜻. (탐색용 — L 후보는 아래 상수로 고정)

    python check_lead.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

from analyze import MAX_ZERO_SHARE, _loyo_bin_mae, load_series, year_normalize
from solar_terms import assign_terms

HERE = Path(__file__).parent
LEADS = list(range(-14, 85, 7))   # 일. 음수 = 기온을 뒤따라감
BIN = 2                           # 기온 구간 폭(℃)
GROUPS = {
    "간절기 아우터": ["하프트렌치", "크롭자켓", "가디건", "바이커자켓", "바람막이", "후드집업", "트렌치코트", "블루종", "야상", "워크자켓", "야구점퍼", "항공점퍼"],
    "코트류": ["코트", "숏코트", "하프코트", "롱코트", "떡볶이코트", "발마칸코트", "케이프코트"],
    "경량패딩": ["경량패딩"],
    "패딩류": ["패딩", "숏패딩", "롱패딩", "패딩코트", "야상패딩"],
    "방한 · 겨울 소재": ["목도리", "기모", "무스탕", "퍼", "울", "캐시미어", "앙고라", "코듀로이", "벨벳", "니트", "플리스"],
    "여름": ["반팔", "민소매", "숏팬츠", "버뮤다", "린넨", "미니원피스", "롱원피스", "시스루"],
}

pd.set_option("display.width", 220, "display.unicode.east_asian_width", True, "display.max_rows", 100)
raw = pd.read_csv(next((HERE / "data" / "raw").glob("기온분석_*.csv")), encoding="cp949", skiprows=7)
raw.columns = ["date", "stn", "tavg", "tmin", "tmax"]
raw["date"] = pd.to_datetime(raw["date"].astype(str).str.strip(), errors="coerce")
tmin7 = raw.dropna(subset=["date"]).set_index("date")["tmin"].astype(float).rolling(7, center=True).mean()

wide, axis = load_series(HERE / "data" / "naver_search_f20.csv")
wide = wide.loc[:, (wide == 0).mean() < MAX_ZERO_SHARE]
idx = year_normalize(wide)
terms = assign_terms(idx.index)["term_idx"].values

rows = []
for label in idx.columns:
    y = idx[label]
    r = {"label": label, "축": axis[label]}
    for lead in LEADS:
        t = tmin7.shift(-lead).reindex(y.index)        # t일의 값 = t+lead일의 최저기온
        ok = y.notna() & t.notna()
        r[lead] = _loyo_bin_mae(y[ok], (t[ok] // BIN * BIN).astype(int).values)
    r["절기"] = _loyo_bin_mae(y, terms)
    rows.append(r)
res = pd.DataFrame(rows).set_index("label")
curve = res[LEADS]
best = curve.idxmin(axis=1)
out = pd.DataFrame({
    "축": res["축"], "최적_선행일": best, "오차_오늘기온(L=0)": curve[0].round(3),
    "오차_최적L": curve.min(axis=1).round(3), "개선율(%)": ((1 - curve.min(axis=1) / curve[0]) * 100).round(0),
    "오차_절기": res["절기"].round(3),
})
# 오차가 최솟값의 3% 이내인 L의 범위 — 최적 L이 얼마나 뚜렷한지
near = curve.le(curve.min(axis=1) * 1.03, axis=0)
out["3%이내_범위"] = [f"{min(c for c in LEADS if near.at[k, c])}~{max(c for c in LEADS if near.at[k, c])}" for k in out.index]
(HERE / "out").mkdir(exist_ok=True)
out.to_csv(HERE / "out" / "naver_search_f20__선행일_추정.csv", encoding="utf-8-sig")
curve.round(4).to_csv(HERE / "out" / "naver_search_f20__선행일_오차곡선.csv", encoding="utf-8-sig")

print("품목군별 (중앙값)")
for g, members in GROUPS.items():
    m = [x for x in members if x in out.index]
    o = out.loc[m]
    print(f"  {g:14s} {len(m):2d}개 | 최적 선행일 중앙값 {o['최적_선행일'].median():+.0f}일 (범위 {o['최적_선행일'].min():+d}~{o['최적_선행일'].max():+d}) "
          f"| 오차 오늘기온 {o['오차_오늘기온(L=0)'].mean():.3f} → 최적L {o['오차_최적L'].mean():.3f} (절기 {o['오차_절기'].mean():.3f})")
print("\n전체:", len(out), "개 | 최적 선행일 분포", out["최적_선행일"].value_counts().sort_index().to_dict())
print("  L>0 인 품목:", (out["최적_선행일"] > 0).sum(), "| 평균 개선율 %.0f%%" % out["개선율(%)"].mean(),
      "| 최적L 오차 < 절기 오차:", (out["오차_최적L"] < out["오차_절기"]).sum())
print("\n품목별\n", out.sort_values("최적_선행일").to_string())
