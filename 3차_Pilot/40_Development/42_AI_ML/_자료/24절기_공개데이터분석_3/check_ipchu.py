"""가설 점검: 입추 무렵 갑자기 선선해지면 간절기 아우터를 미리 찾는가 (탐색용, 연도 10개)."""
import sys

import numpy as np
import pandas as pd

base = sys.argv[1]
sys.path.insert(0, base)
from solar_terms import term_table  # noqa: E402

pd.set_option("display.width", 250, "display.unicode.east_asian_width", True, "display.max_columns", 30)
GROUP = ["하프트렌치", "크롭자켓", "가디건", "바이커자켓", "바람막이", "후드집업", "트렌치코트", "블루종", "야상", "워크자켓", "야구점퍼"]

# 기온(평균 · 최저 · 최고)
raw = pd.read_csv(f"{base}/data/raw/기온분석_서울108_20160101-20260929.csv", encoding="cp949", skiprows=7)
raw.columns = ["date", "stn", "tavg", "tmin", "tmax"]
raw["date"] = pd.to_datetime(raw["date"].astype(str).str.strip(), errors="coerce")
w = raw.dropna(subset=["date"]).set_index("date")[["tavg", "tmin", "tmax"]].astype(float)

# 검색 지수(연도 평균으로 나눈 값) — 간절기 아우터 묶음 평균
s = pd.read_csv(f"{base}/data/naver_search_f20.csv", parse_dates=["date"])
wide = s[s["label"].isin(GROUP)].pivot_table(index="date", columns="label", values="ratio").asfreq("D")
idx = wide / wide.groupby(wide.index.year).transform("mean")
comp = idx.mean(axis=1)

on = pd.read_csv(f"{base}/out/naver_search_f20__D_상승시작일_연도별.csv", parse_dates=["onset"])
on = on[on["label"].isin(GROUP) & (on["시즌"] == "가을")]
onset = on.groupby(on["onset"].dt.year)["onset"].apply(lambda x: x.sort_values().iloc[len(x) // 2])

terms = term_table(2016, 2026)
rows = []
for y in range(2016, 2026):
    tt = terms[terms["year"] == y].set_index("term")["start"]
    r = {"연도": y, "입추": tt["입추"], "처서": tt["처서"], "아우터_시작": onset.get(y)}
    for name in ("입추", "처서", "백로"):
        d = tt[name]
        before = slice(d - pd.Timedelta(days=7), d - pd.Timedelta(days=1))
        after = slice(d, d + pd.Timedelta(days=6))
        r[f"{name}_평균기온변화"] = round(w.loc[after, "tavg"].mean() - w.loc[before, "tavg"].mean(), 1)
        r[f"{name}_최저기온변화"] = round(w.loc[after, "tmin"].mean() - w.loc[before, "tmin"].mean(), 1)
        r[f"{name}_지수배율"] = round(comp.loc[after].mean() / comp.loc[before].mean(), 2)
    aug = w.loc[f"{y}-08-01":f"{y}-10-15"]
    # 선선해진 날 (사전 정의 두 가지)
    a = aug.index[aug["tmin"] <= 20.0]
    r["최저20도이하_첫날"] = a[0] if len(a) else pd.NaT
    drop = w["tavg"].rolling(3).mean() - w["tavg"].shift(3).rolling(14).mean()
    b = drop.loc[f"{y}-08-01":f"{y}-10-15"]
    b = b.index[b <= -3.0]
    r["3도급락_첫날"] = b[0] if len(b) else pd.NaT
    rows.append(r)
t = pd.DataFrame(rows).set_index("연도")

fmt = lambda c: t[c].dt.strftime("%m-%d")
show = pd.DataFrame({"입추": fmt("입추"), "처서": fmt("처서"), "아우터_시작": fmt("아우터_시작"),
                     "시작−입추(일)": (t["아우터_시작"] - t["입추"]).dt.days, "시작−처서(일)": (t["아우터_시작"] - t["처서"]).dt.days,
                     "최저20℃이하 첫날": fmt("최저20도이하_첫날"), "시작−최저20(일)": (t["아우터_시작"] - t["최저20도이하_첫날"]).dt.days,
                     "3℃급락 첫날": fmt("3도급락_첫날"), "시작−급락(일)": (t["아우터_시작"] - t["3도급락_첫날"]).dt.days})
print("① 연도별 시작일과 기준일\n", show.to_string())
print("\n   표준편차(일): 시작−입추 %.1f | 시작−처서 %.1f | 시작−최저20 %.1f | 시작−급락 %.1f" % tuple(
    show[c].std() for c in ["시작−입추(일)", "시작−처서(일)", "시작−최저20(일)", "시작−급락(일)"]))
doy = lambda c: t[c].dt.dayofyear
for c in ("최저20도이하_첫날", "3도급락_첫날"):
    print(f"   시작일과 {c}의 순위상관: %.2f" % doy("아우터_시작").corr(doy(c), method="spearman"))

cols = [c for c in t.columns if "변화" in c or "배율" in c]
print("\n② 절기 전후 7일 비교 (연도별)\n", t[cols].to_string())
print("\n   평균:", t[cols].mean().round(2).to_dict())

# ③ 평년: 7월 말~9월 말 주간 기온과 지수
clim = pd.DataFrame({"tavg": w["tavg"], "tmin": w["tmin"], "지수": comp}).loc["2016":"2025"]
clim["md"] = clim.index.strftime("%m-%d")
wk = clim[(clim["md"] >= "07-24") & (clim["md"] <= "10-01")].copy()
wk["주"] = ((wk.index.dayofyear - pd.Timestamp("2021-07-24").dayofyear) // 7)
g = wk.groupby("주").agg(시작=("md", "min"), 평균기온=("tavg", "mean"), 최저기온=("tmin", "mean"), 지수=("지수", "mean")).round(2)
g["기온_전주대비"] = g["평균기온"].diff().round(2)
g["지수_전주대비(%)"] = (g["지수"].pct_change() * 100).round(0)
print("\n③ 평년 주간 흐름 (2016~2025 평균, 간절기 아우터 11개 묶음)\n", g.to_string())

# ④ 일 단위: 8/10~9/30, 전날보다 선선해진 날 다음에 지수가 더 오르는가
d = pd.DataFrame({"dT3": w["tavg"].rolling(3).mean().diff(3), "g7": np.log(comp.rolling(7).mean()).diff(7).shift(-7)})
d = d[(d.index.strftime("%m-%d") >= "08-10") & (d.index.strftime("%m-%d") <= "09-30")].dropna()
d["year"] = d.index.year
d["dT3_dm"] = d["dT3"] - d.groupby("year")["dT3"].transform("mean")
d["g7_dm"] = d["g7"] - d.groupby("year")["g7"].transform("mean")
print("\n④ 3일 기온변화 vs 이후 7일 지수 증가(연도 평균 제거) 상관: %.2f (n=%d)" % (d["dT3_dm"].corr(d["g7_dm"]), len(d)))
cold = d[d["dT3"] <= -2]
warm = d[d["dT3"] >= 0]
print("   3일 새 2℃ 이상 떨어진 날 이후 7일 증가율 평균 %.1f%% (n=%d) vs 안 떨어진 날 %.1f%% (n=%d)" % (
    (np.exp(cold["g7"].mean()) - 1) * 100, len(cold), (np.exp(warm["g7"].mean()) - 1) * 100, len(warm)))
