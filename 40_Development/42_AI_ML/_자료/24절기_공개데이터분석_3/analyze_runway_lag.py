"""패션위크 일정과 복종별 관심 상승 시작일의 시차 (Q2 검증)

상승 시작일(분석 D, out/naver_search_f20__D_상승시작일_연도별.csv)을 가장 가까운 앞선 패션위크에 연결해 시차를 잰다.
- 가을 · 겨울 품목(시즌 = 가을, 또는 연 1회이면서 시작이 8~12월) → 같은 해 2~3월 F/W 쇼
- 봄 · 여름 품목(시즌 = 봄, 또는 연 1회이면서 시작이 1~7월) → 직전 9~10월 S/S 쇼. 봄 품목의 시작이 12월이면 같은 해 9~10월 쇼
- 기준일은 파리 폐막일(그 시즌 마지막 도시)과 뉴욕 개막일(시즌 첫 도시) 두 가지
패션위크 날짜가 해마다 거의 고정이라(파리 폐막일이 3월 3~11일 안) 달력과 구분이 어렵다 — 상관은 순열 검정으로 본다.

    python analyze_runway_lag.py → out/runway_*.csv · runway_summary.txt
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
OUT = HERE / "out"
RNG = np.random.default_rng(42)


def md_doy(s: pd.Series) -> pd.Series:
    """윤년의 영향을 없애려고 월 · 일만 평년(2001년)에 옮겨 1월 1일부터 센 일수."""
    fixed = s.apply(lambda t: t.replace(year=2001, day=28) if (t.month == 2 and t.day == 29) else t.replace(year=2001))
    return (fixed - pd.Timestamp("2001-01-01")).dt.days.astype(float)


def load() -> pd.DataFrame:
    d = pd.read_csv(OUT / "naver_search_f20__D_상승시작일_연도별.csv", encoding="utf-8-sig")
    d.columns = ["i", "cycle_start", "onset", "offset", "peak", "label", "temp7", "season"]
    d["onset"] = pd.to_datetime(d["onset"])
    w = pd.read_csv(HERE / "fashion_weeks.csv", parse_dates=["ny_start", "paris_start", "paris_end"])
    show = {(r.season, r.show_year): r for r in w.itertuples()}

    rows = []
    for r in d.itertuples():
        y, m = r.onset.year, r.onset.month
        if r.season == "가을" or (r.season == "연1회" and 8 <= m <= 12):
            key = ("FW", y)
        elif r.season == "봄" and m == 12:
            key = ("SS", y)
        else:
            key = ("SS", y - 1)
        s = show.get(key)
        if s is None:
            continue
        rows.append({
            "label": r.label, "season": r.season, "onset": r.onset, "show": key[0], "show_year": key[1],
            "lag_end": (r.onset - s.paris_end).days, "lag_start": (r.onset - s.ny_start).days,
            "paris_end": s.paris_end, "ny_start": s.ny_start,
        })
    return pd.DataFrame(rows)


def main() -> None:
    df = load()
    df.to_csv(OUT / "runway_lags.csv", index=False, encoding="utf-8-sig")
    lines = [f"연결된 시작일 {len(df)}건, 품목 {df['label'].nunique()}개, 쇼 {sorted(df['show'].unique())}"]

    # 1) 시차 요약 — 시즌 종류별(FW 연결 / SS 연결)
    for show, g in df.groupby("show"):
        lines.append(f"\n## {show} 연결 — 폐막일 기준 시차(일) 중앙값 {g['lag_end'].median():.0f} · 개시일 기준 {g['lag_start'].median():.0f}"
                     f" · 시작일 달력상 표준편차 {g.groupby('label')['onset'].apply(lambda s: md_doy(s).std()).median():.1f}일(품목 중앙값)")

    # 2) 품목 × 쇼 종류별 — 시차의 표준편차 vs 시작일(달력) 표준편차. 쇼 날짜가 시작일 변동을 설명하면 시차 편차가 더 작다
    per = []
    for (label, show_k), g in df.groupby(["label", "show"]):
        if len(g) < 8:
            continue
        doy = md_doy(g["onset"])
        # 겨울을 넘기는 봄 품목(12월 시작)은 연말 기준으로 이어 붙인다
        if (doy > 300).any() and (doy < 100).any():
            doy = doy.where(doy > 200, doy + 365)
        lag = g["lag_end"].astype(float)
        sd_doy, sd_lag = doy.std(), lag.std()
        # 쇼 날짜(파리 폐막, 해마다 다름)와 시작일의 상관 — 해별 값이 10개 안팎이라 참고용
        show_doy = md_doy(g["paris_end"])
        c = np.corrcoef(show_doy, doy)[0, 1] if show_doy.std() > 0 else np.nan
        per.append({"label": label, "show": show_k, "n": len(g),
                    "lag_end_median": lag.median(), "lag_end_sd": sd_lag, "onset_doy_sd": sd_doy,
                    "sd_ratio(lag/onset)": sd_lag / sd_doy, "corr(show,onset)": c})
    per = pd.DataFrame(per).sort_values(["show", "lag_end_median"])
    per.to_csv(OUT / "runway_by_label.csv", index=False, encoding="utf-8-sig")
    lines.append(f"\n## 품목별(시작 {len(per)}개) — 시차 편차 / 달력 편차 비율 중앙값 {per['sd_ratio(lag/onset)'].median():.2f}"
                 f" (1보다 작으면 패션위크 날짜가 시작일 흔들림 일부를 설명)")
    lines.append(f"비율 < 1인 품목 {(per['sd_ratio(lag/onset)'] < 1).sum()}/{len(per)}, 상관(쇼 날짜, 시작일) 중앙값 {per['corr(show,onset)'].median():.2f}")

    # 3) 순열 검정 — 같은 시즌 종류 안에서 해별 쇼 날짜를 섞어 상관이 우연보다 큰지(풀링, 품목 평균 제거)
    def pooled(frame: pd.DataFrame, show_col: str) -> float:
        x = md_doy(frame[show_col])
        y = md_doy(frame["onset"])
        x = x - x.groupby([frame["label"], frame["show"]]).transform("mean")
        y = y - y.groupby([frame["label"], frame["show"]]).transform("mean")
        return float(np.corrcoef(x, y)[0, 1])

    for show, g in df.groupby("show"):
        g = g.copy()
        obs = pooled(g, "paris_end")
        years = g["show_year"].unique()
        dates = g.drop_duplicates("show_year").set_index("show_year")["paris_end"]
        null = []
        for _ in range(5000):
            perm = dict(zip(years, RNG.permutation(dates.values)))
            h = g.copy()
            h["paris_end"] = h["show_year"].map(perm)
            null.append(pooled(h, "paris_end"))
        null = np.array(null)
        p = float((np.abs(null) >= abs(obs)).mean())
        lines.append(f"\n## {show} 연결 풀링 상관(파리 폐막일 × 시작일, 품목 평균 제거) r = {obs:.3f}, 순열 p = {p:.3f}"
                     f" (해 {len(years)}개, 파리 폐막일 범위 {md_doy(dates).min():.0f}~{md_doy(dates).max():.0f}일째 = {(pd.Timestamp('2001-01-01') + pd.Timedelta(days=md_doy(dates).min())).strftime('%m-%d')}~{(pd.Timestamp('2001-01-01') + pd.Timedelta(days=md_doy(dates).max())).strftime('%m-%d')})")

    (OUT / "runway_summary.txt").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
