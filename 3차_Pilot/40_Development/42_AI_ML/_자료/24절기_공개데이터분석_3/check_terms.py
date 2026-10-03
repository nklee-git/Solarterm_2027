"""24절기 전체 점검: 절기 전후 7일의 기온 변화와 품목별 관심 변화 + 겨울 절기(입동 · 소설 · 대설 · 동지) 상세.
탐색용 — 기준은 아래 상수로 실행 전에 고정."""
import sys

import numpy as np
import pandas as pd

base = sys.argv[1]
sys.path.insert(0, base)
from solar_terms import TERM_NAMES, term_table  # noqa: E402

pd.set_option("display.width", 260, "display.unicode.east_asian_width", True, "display.max_columns", 40,
              "display.max_rows", 200, "display.max_colwidth", 90)
RISE, FALL, CONSIST, LEVEL = 1.2, 0.85, 0.8, 0.5   # 상승 · 하락 배율, 같은 방향인 해의 비율, 최소 지수 수준(연평균=1)
EXCLUDE = ["시어서커", "벨티드패딩"]
GROUPS = {
    "코트류": ["코트", "숏코트", "하프코트", "롱코트", "떡볶이코트", "발마칸코트", "케이프코트"],
    "패딩류": ["패딩", "숏패딩", "패딩코트", "야상패딩"],
    "롱패딩": ["롱패딩"],
    "경량패딩": ["경량패딩"],
    "방한(목도리·기모·무스탕·퍼)": ["목도리", "기모", "무스탕", "퍼"],
}

raw = pd.read_csv(f"{base}/data/raw/기온분석_서울108_20160101-20260929.csv", encoding="cp949", skiprows=7)
raw.columns = ["date", "stn", "tavg", "tmin", "tmax"]
raw["date"] = pd.to_datetime(raw["date"].astype(str).str.strip(), errors="coerce")
w = raw.dropna(subset=["date"]).set_index("date")[["tavg", "tmin", "tmax"]].astype(float)

s = pd.read_csv(f"{base}/data/naver_search_f20.csv", parse_dates=["date"])
wide = s.pivot_table(index="date", columns="label", values="ratio").asfreq("D").drop(columns=EXCLUDE)
cnt = wide.groupby(wide.index.year).transform("count")
idx = (wide / wide.groupby(wide.index.year).transform("mean")).where(cnt >= 330)   # 온전한 해(2016~2025)만
peak_term = pd.read_csv(f"{base}/out/naver_search_f20__C_절기프로파일_요약.csv", index_col=0)["정점절기"]

terms = term_table(2016, 2025)
D7, D1 = pd.Timedelta(days=7), pd.Timedelta(days=1)

# ───────── 1. 24절기 전체 ─────────
rows, detail = [], []
for ti, name in enumerate(TERM_NAMES):
    dates = terms.loc[terms["term"] == name, "start"]
    dT, dTmin, mult, lvl_after, lvl_before = [], [], [], [], []
    for d in dates:
        b, a = slice(d - D7, d - D1), slice(d, d + D7 - D1)
        if idx.loc[b].dropna(how="all").empty or idx.loc[a].dropna(how="all").empty:
            continue
        dT.append(w.loc[a, "tavg"].mean() - w.loc[b, "tavg"].mean())
        dTmin.append(w.loc[a, "tmin"].mean() - w.loc[b, "tmin"].mean())
        mult.append(idx.loc[a].mean() / idx.loc[b].mean())
        lvl_after.append(idx.loc[a].mean())
        lvl_before.append(idx.loc[b].mean())
    m = pd.DataFrame(mult)
    med, up, down = m.median(), (m > 1).mean(), (m < 1).mean()
    la, lb = pd.DataFrame(lvl_after).mean(), pd.DataFrame(lvl_before).mean()
    rise = med[(med >= RISE) & (up >= CONSIST) & (la >= LEVEL)].sort_values(ascending=False)
    fall = med[(med <= FALL) & (down >= CONSIST) & (lb >= LEVEL)].sort_values()
    d0 = dates.iloc[-1]
    span = w.loc[[x for d in dates for x in pd.date_range(d, d + pd.Timedelta(days=14))if x in w.index]]
    rows.append({
        "절기": name, "날짜": f"{d0:%m-%d}", "구간평균기온": round(span["tavg"].mean(), 1), "구간최저기온": round(span["tmin"].mean(), 1),
        "전후7일_기온변화": round(np.mean(dT), 1), "기온↓해": f"{sum(x < 0 for x in dT)}/{len(dT)}",
        "오르는 품목(배율)": ", ".join(f"{k} {v:.1f}" for k, v in rise.head(7).items()) or "—",
        "내리는 품목(배율)": ", ".join(f"{k} {v:.2f}" for k, v in fall.head(5).items()) or "—",
        "정점 품목": ", ".join(peak_term[peak_term == name].index) or "—",
    })
    for k in med.index:
        detail.append({"절기": name, "label": k, "배율_중앙값": round(med[k], 3), "오른해비율": round(up[k], 2),
                       "전_지수": round(lb[k], 3), "후_지수": round(la[k], 3)})
t = pd.DataFrame(rows).sort_values("날짜").set_index("절기")
t.to_csv(f"{base}/out/naver_search_f20__절기별_전후점검.csv", encoding="utf-8-sig")
pd.DataFrame(detail).to_csv(f"{base}/out/naver_search_f20__절기별_전후점검_품목별.csv", index=False, encoding="utf-8-sig")
print("1. 24절기 전후 7일 (2016~2025)\n")
for name, r in t.iterrows():
    print(f"[{name} {r['날짜']}] 구간 {r['구간평균기온']}℃(최저 {r['구간최저기온']}℃) · 전후 {r['전후7일_기온변화']:+.1f}℃(기온↓ {r['기온↓해']})")
    print(f"    ↑ {r['오르는 품목(배율)']}\n    ↓ {r['내리는 품목(배율)']}\n    정점 {r['정점 품목']}")

# ───────── 2. 겨울 상세 ─────────
comp = pd.DataFrame({g: idx[m].mean(axis=1) for g, m in GROUPS.items()})
print("\n2. 겨울 품목군 주간 흐름 (2016~2025 평균, 지수는 연평균=1)")
c = comp.join(w[["tavg", "tmin"]]).loc["2016":"2025"]
season_day = (c.index - pd.to_datetime((c.index.year - (c.index.month < 7)).astype(str) + "-09-25")).days
c = c[(season_day >= 0) & (season_day < 7 * 17)].copy()
c["주"] = season_day[(season_day >= 0) & (season_day < 7 * 17)] // 7
g = c.groupby("주").mean().round(2)
g.insert(0, "주 시작", [(pd.Timestamp("2021-09-25") + pd.Timedelta(days=7 * int(k))).strftime("%m-%d") for k in g.index])
print(g.to_string())

print("\n3. 겨울 절기 전후 7일 — 품목군 배율 중앙값(오른 해 수)")
out = {}
for name in ["한로", "상강", "입동", "소설", "대설", "동지", "소한", "대한"]:
    r = {}
    for gname in GROUPS:
        ms = []
        for d in terms.loc[terms["term"] == name, "start"]:
            b, a = comp.loc[d - D7:d - D1, gname].mean(), comp.loc[d:d + D7 - D1, gname].mean()
            if np.isfinite(a) and np.isfinite(b) and b > 0:
                ms.append(a / b)
        r[gname] = f"{np.median(ms):.2f} ({sum(x > 1 for x in ms)}/{len(ms)})"
    out[name] = r
print(pd.DataFrame(out).T.to_string())

print("\n4. 정점 시기 — 7일 평균이 가장 높은 날(연도별)의 중앙값과 범위")
s7 = comp.rolling(7).mean()
for gname in GROUPS:
    pk = []
    for y in range(2016, 2025):
        seg = s7.loc[f"{y}-09-01":f"{y + 1}-02-28", gname].dropna()
        if len(seg) > 150:
            pk.append(seg.idxmax())
    off = pd.Series([(p - pd.Timestamp(p.year if p.month > 6 else p.year - 1, 9, 1)).days for p in pk])
    md = pd.Timestamp("2021-09-01") + pd.Timedelta(days=int(off.median()))
    print(f"   {gname}: {md:%m-%d} (가장 이른 해 {(pd.Timestamp('2021-09-01') + pd.Timedelta(days=int(off.min()))):%m-%d} ~ "
          f"가장 늦은 해 {(pd.Timestamp('2021-09-01') + pd.Timedelta(days=int(off.max()))):%m-%d}, 표준편차 {off.std():.0f}일)")

print("\n5. 갑자기 추워지면 더 찾는가 — 10/1~12/15, 3일 새 2℃ 이상 하락 뒤 7일 증가율 vs 하락 없는 날 뒤")
dT3 = w["tavg"].rolling(3).mean().diff(3)
for gname in GROUPS:
    g7 = np.log(comp[gname].rolling(7).mean()).diff(7).shift(-7)
    d = pd.DataFrame({"dT3": dT3, "g7": g7}).dropna()
    md = d.index.strftime("%m-%d")
    d = d[(md >= "10-01") & (md <= "12-15")]
    cold, warm = d[d["dT3"] <= -2], d[d["dT3"] >= 0]
    dm = d - d.groupby(d.index.year).transform("mean")
    print(f"   {gname}: 하락 뒤 {(np.exp(cold['g7'].mean()) - 1) * 100:+.0f}% (n={len(cold)}) vs 하락 없음 {(np.exp(warm['g7'].mean()) - 1) * 100:+.0f}% "
          f"(n={len(warm)}) · 상관 {dm['dT3'].corr(dm['g7']):.2f}")

print("\n6. 해마다 시작일이 실제 추워지는 날을 따라가는가 — 시작일 vs '최저기온 X℃ 이하 첫날' (순위상관, 시작일−첫날 중앙값)")
on = pd.read_csv(f"{base}/out/naver_search_f20__D_상승시작일_연도별.csv", parse_dates=["onset"])
first = {}
for thr in (15, 10, 5, 0):
    first[thr] = pd.Series({y: (lambda x: x.index[0] if len(x) else pd.NaT)(w.loc[f"{y}-08-15":f"{y}-12-31", "tmin"][lambda x: x <= thr])
                            for y in range(2016, 2026)})
for gname, members in GROUPS.items():
    o = on[on["label"].isin(members) & (on["onset"].dt.month >= 8)]
    o = o.groupby(o["onset"].dt.year)["onset"].apply(lambda x: x.sort_values().iloc[len(x) // 2])
    parts = []
    for thr, f in first.items():
        j = pd.DataFrame({"o": o, "f": f}).dropna()
        lag = (j["o"] - j["f"]).dt.days
        parts.append(f"{thr}℃: {j['o'].dt.dayofyear.corr(j['f'].dt.dayofyear, method='spearman'):+.2f}, {lag.median():+.0f}일")
    print(f"   {gname} (시작일 {o.dt.strftime('%m-%d').min()}~{o.dt.strftime('%m-%d').max()}): " + " | ".join(parts))
print("   참고 — 첫날 중앙값:", {thr: (pd.Timestamp("2021-01-01") + pd.Timedelta(days=int(f.dt.dayofyear.median()) - 1)).strftime("%m-%d") for thr, f in first.items()})
