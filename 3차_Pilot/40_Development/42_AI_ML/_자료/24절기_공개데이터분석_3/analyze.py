"""24절기 × 공개 데이터 분석 (네이버 데이터랩 지수 + 기상청 서울 일별 기온).

사용:
    python analyze.py --series data/naver_search_f20.csv --weather data/weather_seoul.csv

분석 — 질문 · 비교 기준 · 판정 규칙은 설계서(2026-09-30-24절기-분석설계서_3)에서 실행 전에 고정한다.
  0 절기별 기온     절기 구간 평균기온과 연도 간 편차
  A 기온 반응 곡선  선행 논문 방법(기온 정렬 → 그룹 평균) — 모양 · 정점 기온 · 폭
  B 계절 방향 차이  같은 기온 구간의 상승기 vs 하강기, "기온" / "기온×방향" / "절기"로 빠진 해 맞히기
  C 절기 프로파일   키워드 × 24절기 평균 지수, 정점 절기
  D 상승 시작일     연도별 상승 시작일 → "달력 규칙(절기)" vs "기온 규칙" 중 어느 쪽이 더 잘 맞히는가
  E 위약 검정       실제 절기 경계 vs 며칠 민 가짜 절기 · 월 · 반월 — 절기 경계가 특별한가
  F 2~4주 앞 예측   "추세+최근값+기온" vs "+절기" vs "+월" · "+반월" · "+평년기온" · 전년 같은 주

검증은 전부 연도 단위 분리(한 해를 통째로 빼고 나머지로 학습).
지수는 판매량이 아니라 상대 관심도다 — 결과 해석에 그대로 밝힌다.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from solar_terms import TERM_NAMES, assign_terms

HERE = Path(__file__).parent
MIN_DAYS_PER_YEAR = 330   # 이보다 적게 관측된 해는 "온전한 해"로 보지 않는다
ONSET_FRACTION = 0.3      # 연중 저점 → 정점 구간의 30% 지점을 "상승 시작"으로 정의
SHIFTS = range(-7, 8)     # 위약 검정: 절기 경계를 -7 ~ +7일 민다
HORIZONS = (14, 21, 28)   # 예측 거리(일)
STEP = 7                  # 예측 표본 간격(일) — 7일 평균을 쓰므로 겹침을 줄인다
K_GROUPS = 30             # 기온 반응 곡선: 기온순으로 정렬한 날짜를 나누는 그룹 수
FLAT_RATIO = 1.3          # 곡선의 정점/저점이 이보다 작으면 "평탄"
MAX_ZERO_SHARE = 0.25     # 지수가 0인 날이 이 비율 이상인 키워드는 분석에서 제외
SECOND_PEAK_RATIO = 0.3   # 두 번째 정점이 첫 정점 높이의 이 비율 이상 솟으면 봄 · 가을 두 시즌으로 나눔
UNSTABLE_ONSET_DAYS = 30  # 시작일 표준편차가 이보다 크면 트리거 판단 보류


# ───────────────────────── 불러오기 ─────────────────────────
def load_series(path: Path) -> tuple[pd.DataFrame, pd.Series]:
    """(날짜 × 키워드 지수 표, 키워드 → 축)"""
    df = pd.read_csv(path, parse_dates=["date"])
    wide = df.pivot_table(index="date", columns="label", values="ratio", aggfunc="first").asfreq("D")
    return wide, df.drop_duplicates("label").set_index("label")["axis"]


def load_weather(path: Path) -> pd.Series:
    """일 평균기온. 기상자료개방포털 CSV(지점, 지점명, 일시, 평균기온(°C) …)나 date, tavg 두 컬럼 CSV."""
    for enc in ("utf-8-sig", "cp949"):
        try:
            raw = pd.read_csv(path, encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError(f"{path}: 인코딩을 읽을 수 없습니다.")
    raw.columns = [str(c).strip() for c in raw.columns]
    date_col = next(c for c in raw.columns if "일시" in c or c.lower() == "date")
    temp_col = next(c for c in raw.columns if "평균기온" in c or c.lower() in ("tavg", "temp"))
    s = pd.Series(pd.to_numeric(raw[temp_col], errors="coerce").values,
                  index=pd.to_datetime(raw[date_col].astype(str).str.strip()), name="tavg")
    return s.sort_index().asfreq("D").interpolate(limit=3)


# ───────────────────────── 공통 도구 ─────────────────────────
def year_normalize(wide: pd.DataFrame) -> pd.DataFrame:
    """온전한 해만 남기고 그 해 평균으로 나눈다 — 해마다 다른 수준(추세)을 없앤다."""
    by_year = wide.groupby(wide.index.year)
    idx = (wide / by_year.transform("mean")).where(by_year.transform("count") >= MIN_DAYS_PER_YEAR)
    return idx.replace([np.inf, -np.inf], np.nan)


def doy(index: pd.DatetimeIndex) -> np.ndarray:
    return np.minimum(index.dayofyear, 365)


def climatology(s: pd.Series, window: int = 31) -> pd.Series:
    """1~365일 평년값(원형 이동평균)."""
    clim = s.groupby(doy(s.index)).mean().reindex(range(1, 366)).interpolate(limit_direction="both")
    padded = pd.concat([clim.iloc[-window:], clim, clim.iloc[:window]])
    return padded.rolling(window, center=True).mean().iloc[window:-window]


def bin_schemes(index: pd.DatetimeIndex) -> dict[str, np.ndarray]:
    schemes = {f"절기{shift:+d}일" if shift else "절기": assign_terms(index, shift)["term_idx"].values
               for shift in SHIFTS}
    schemes["월"] = index.month.values
    schemes["반월"] = index.month.values * 2 + (index.day > 15)
    return schemes


# ───────────────────────── 0 절기별 기온 ─────────────────────────
def term_temperature(temp: pd.Series) -> pd.DataFrame:
    """절기 구간 평균기온과 연도 간 편차."""
    t = temp.dropna()
    terms = assign_terms(t.index)
    per_year = (pd.DataFrame({"temp": t.values, "term_idx": terms["term_idx"].values,
                              "start": terms["term_start"].values})
                .groupby(["term_idx", "start"])["temp"].agg(["mean", "count"]))
    per_year = per_year[per_year["count"] >= 13]["mean"]  # 온전히 관측된 절기 구간만
    out = per_year.groupby("term_idx").agg(["count", "mean", "std", "min", "max"]).round(1)
    out.index = [TERM_NAMES[i] for i in out.index]
    out.columns = ["연도수", "평균기온", "연도간_표준편차", "가장_추운_해", "가장_더운_해"]
    return out


# ───────────────────────── A · B 기온 반응 곡선 · 계절 방향 ─────────────────────────
def temp_response(idx: pd.DataFrame, temp: pd.Series):
    """A: 선행 논문 방법 — 날짜를 기온 오름차순으로 정렬해 같은 크기 K개 그룹으로 나누고 그룹 평균.
    B: 같은 기온 구간을 기온 상승기 · 하강기로 나눠 비교하고, 빠진 해를 세 가지 구간으로 맞혀 본다."""
    clim = climatology(temp.dropna())
    warming = pd.Series(np.roll(clim.values, -7) > np.roll(clim.values, 7), index=clim.index)
    curves, phases, summary = [], [], []
    for label in idx.columns:
        df = pd.DataFrame({"y": idx[label], "t": temp.reindex(idx.index)}).dropna()
        if len(df) < 3 * 365:
            continue
        df["warm"] = warming.reindex(doy(df.index)).values

        # A — 기온 정렬 → K개 그룹
        order = df["t"].rank(method="first").astype(int) - 1
        curve = df.groupby(order * K_GROUPS // len(df)).agg(기온=("t", "mean"), 지수=("y", "mean"))
        lo, hi, peak = curve["지수"].min(), curve["지수"].max(), curve["지수"].idxmax()
        above = curve.loc[curve["지수"] >= lo + (hi - lo) / 2, "기온"]
        if lo > 0 and hi / lo < FLAT_RATIO:
            shape = "평탄"
        elif peak <= 1:
            shape = "추울수록↑"
        elif peak >= K_GROUPS - 2:
            shape = "더울수록↑"
        else:
            shape = "종형"
        curves.append(curve.assign(label=label).reset_index(names="그룹"))

        # B — 2℃ 구간 × 상승기/하강기
        df["tb"] = (df["t"] // 2 * 2).astype(int)
        ph = df.groupby(["tb", "warm"])["y"].agg(["mean", "count"]).unstack()
        both = ph[(ph["count"] >= 20).all(axis=1)]
        gap = both["mean"][True] - both["mean"][False]
        phases.append(pd.DataFrame({"label": label, "기온구간": both.index,
                                    "상승기": both["mean"][True].values,
                                    "하강기": both["mean"][False].values}))
        mae_t = _loyo_bin_mae(df["y"], df["tb"].values)
        mae_tp = _loyo_bin_mae(df["y"], (df["tb"] * 10 + df["warm"]).values)
        mae_term = _loyo_bin_mae(df["y"], assign_terms(df.index)["term_idx"].values)
        summary.append({
            "label": label, "모양": shape, "정점기온(℃)": round(curve.at[peak, "기온"], 1),
            "반폭구간(℃)": f"{above.min():.0f}~{above.max():.0f}",
            "정점/저점": round(hi / lo, 2) if lo > 0 else np.nan,
            "기온상관": round(curve["기온"].corr(curve["지수"], method="spearman"), 2),
            "방향차(상승기-하강기)": round(gap.mean(), 3), "방향차_크기": round(gap.abs().mean(), 3),
            "오차_기온": round(mae_t, 4), "오차_기온×방향": round(mae_tp, 4), "오차_절기": round(mae_term, 4),
        })
    return (pd.concat(curves, ignore_index=True), pd.concat(phases, ignore_index=True),
            pd.DataFrame(summary).set_index("label"))


# ───────────────────────── C 절기 프로파일 ─────────────────────────
def term_profile(idx: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    terms = assign_terms(idx.index)["term_idx"].values
    prof = idx.groupby(terms).mean().T
    prof.columns = [TERM_NAMES[i] for i in prof.columns]
    summary = pd.DataFrame({
        "정점절기": prof.idxmax(axis=1),
        "저점절기": prof.idxmin(axis=1),
        "계절폭(정점/저점)": (prof.max(axis=1) / prof.min(axis=1).replace(0, np.nan)).round(2),
    })
    return prof.round(3), summary


# ───────────────────────── D 상승 시작일 ─────────────────────────
def find_seasons(idx: pd.Series) -> list[tuple[int, int]]:
    """평년 곡선에서 시즌 구간을 찾는다 — [(시작 연중일, 길이)].

    정점이 연 1회면 저점부터 365일 한 구간. 봄 · 가을 두 번 오르는 품목(트렌치코트 등)은
    두 번째 정점이 충분히 뚜렷할 때(첫 정점 높이의 SECOND_PEAK_RATIO 이상, 90일 이상 떨어짐)
    두 정점 사이의 저점에서 잘라 두 구간으로 나눈다.
    """
    clim = climatology(idx.dropna()).values  # 연중일 1~365 → 위치 0~364
    n = len(clim)
    p1, floor = int(clim.argmax()), clim.min()

    def arc_min(a: int, b: int) -> int:
        """a에서 b까지 앞으로 가는 구간의 저점 위치."""
        span = [(a + k) % n for k in range((b - a) % n + 1)]
        return span[int(np.argmin(clim[span]))]

    best = None
    for p2 in range(n):
        if min((p2 - p1) % n, (p1 - p2) % n) < 90:
            continue
        if clim[p2] < max(clim[(p2 + k) % n] for k in range(-30, 31)):
            continue  # ±30일 안에서 가장 높은 날만 정점 후보
        t_a, t_b = arc_min(p1, p2), arc_min(p2, p1)
        prominence = clim[p2] - max(clim[t_a], clim[t_b])
        if prominence >= SECOND_PEAK_RATIO * (clim[p1] - floor) and (best is None or prominence > best[0]):
            best = (prominence, t_a, t_b)
    if best is None:
        return [(int(clim.argmin()) + 1, 365)]
    _, t_a, t_b = best
    return [(t_b + 1, (t_a - t_b) % n), (t_a + 1, (t_b - t_a) % n)]


def find_onsets(s7: pd.Series, start_doy: int, length: int) -> pd.DataFrame:
    """시즌 구간 하나의 연도별 상승 시작일."""
    rows = []
    for year in range(s7.index.min().year - 1, s7.index.max().year + 1):
        start = pd.Timestamp(year, 1, 1) + pd.Timedelta(days=start_doy - 1)
        seg = s7.loc[start:start + pd.Timedelta(days=length - 1)].dropna()
        if len(seg) < 0.95 * length or seg.max() <= seg.min():
            continue
        peak = seg.idxmax()
        threshold = seg.min() + ONSET_FRACTION * (seg.max() - seg.min())
        below = seg.loc[:peak][seg.loc[:peak] < threshold]
        onset = below.index[-1] + pd.Timedelta(days=1) if len(below) else seg.index[0]
        rows.append({"cycle_start": start, "onset": onset, "offset": (onset - start).days, "peak": peak})
    return pd.DataFrame(rows)


def _first_sustained(cond: pd.Series, days: int = 5):
    run = cond.rolling(days).sum() == days
    return run.idxmax() - pd.Timedelta(days=days - 1) if run.any() else pd.NaT


def onset_analysis(wide: pd.DataFrame, idx: pd.DataFrame, temp: pd.Series | None):
    s7 = wide.rolling(7, min_periods=5).mean()
    temp7 = temp.rolling(7, min_periods=5).mean() if temp is not None else None
    temp_clim = climatology(temp.dropna()) if temp is not None else None
    detail, summary = [], []
    for label in wide.columns:
        if idx[label].notna().sum() < 3 * 365:
            continue
        seasons = find_seasons(idx[label])
        for start_doy, length in seasons:
            on = find_onsets(s7[label], start_doy, length)
            if len(on) < 3:
                continue
            on["label"] = label
            if temp7 is not None:
                on["temp7"] = on["onset"].map(temp7)

            # 한 해를 빼고 나머지 해로 규칙을 만든 뒤 그 해의 시작일을 맞힌다
            cal_err, temp_err = [], []
            for i in on.index:
                rest = on.drop(i)
                cal_pred = on.at[i, "cycle_start"] + pd.Timedelta(days=int(rest["offset"].median()))
                cal_err.append(abs((on.at[i, "onset"] - cal_pred).days))
                if temp7 is None or rest["temp7"].isna().all():
                    continue
                mid = int(doy(pd.DatetimeIndex([cal_pred]))[0])
                warming = temp_clim[(mid + 14) % 365 + 1] > temp_clim[(mid - 16) % 365 + 1]
                window = temp7.loc[cal_pred - pd.Timedelta(days=60):cal_pred + pd.Timedelta(days=60)].dropna()
                if window.empty:
                    continue
                cond = window >= rest["temp7"].median() if warming else window <= rest["temp7"].median()
                temp_pred = _first_sustained(cond)
                if pd.notna(temp_pred):
                    temp_err.append(abs((on.at[i, "onset"] - temp_pred).days))

            median_onset = on["cycle_start"].iloc[-1] + pd.Timedelta(days=int(on["offset"].median()))
            term = assign_terms(pd.DatetimeIndex([median_onset])).iloc[0]
            season = "연1회" if len(seasons) == 1 else ("봄" if median_onset.month <= 6 else "가을")
            on["시즌"] = season
            summary.append({
                "label": label, "시즌": season, "주기수": len(on),
                "시작일_중앙값": median_onset.strftime("%m-%d"),
                "해당절기": term["term"], "절기시작후_일": int(term["day_in_term"]),
                "시작일_표준편차(일)": round(on["offset"].std(), 1),
                "시작기온_중앙값(℃)": round(on["temp7"].median(), 1) if temp7 is not None else np.nan,
                "달력규칙_오차(일)": round(float(np.mean(cal_err)), 1),
                "기온규칙_오차(일)": round(float(np.mean(temp_err)), 1) if temp_err else np.nan,
            })
            detail.append(on)
    if not detail:
        return pd.DataFrame(), pd.DataFrame()
    return pd.concat(detail, ignore_index=True), pd.DataFrame(summary).set_index(["label", "시즌"])


def coefficient_table(resp: pd.DataFrame, prof_summary: pd.DataFrame, onset_summary: pd.DataFrame) -> pd.DataFrame:
    """절기 캘린더 계수표 — 분석 A · B · C · D 요약을 품목 × 시즌 한 줄로 합친다."""
    t = onset_summary.reset_index().set_index("label")
    ab = resp.reindex(t.index)
    # 두 시즌 품목은 label이 두 번 나오므로 값 배열로 합친다
    out = pd.DataFrame({
        "축": ab["축"].values, "시즌": t["시즌"].values,
        "기온반응": np.where(ab["기온상관"] <= -0.8, "추울수록↑",
                    np.where(ab["기온상관"] >= 0.8, "더울수록↑",
                    np.where(ab["정점/저점"] < FLAT_RATIO, "평탄", "중간기온 정점"))),
        "정점기온(℃)": ab["정점기온(℃)"].values, "반폭구간(℃)": ab["반폭구간(℃)"].values,
        "정점절기": prof_summary["정점절기"].reindex(t.index).values,
        "상승시작_중앙값": t["시작일_중앙값"].values,
        "상승시작_절기": (t["해당절기"] + "+" + t["절기시작후_일"].astype(str) + "일").values,
        "시작일_표준편차(일)": t["시작일_표준편차(일)"].values, "시작기온(℃)": t["시작기온_중앙값(℃)"].values,
        "달력규칙_오차(일)": t["달력규칙_오차(일)"].values, "기온규칙_오차(일)": t["기온규칙_오차(일)"].values,
    }, index=t.index)
    out["권장트리거"] = np.where(out["시작일_표준편차(일)"] > UNSTABLE_ONSET_DAYS, "판단 보류(시작일 불안정)",
                        np.where(out["달력규칙_오차(일)"] <= out["기온규칙_오차(일)"].fillna(np.inf),
                                 "달력(절기)", "기온"))
    return out.sort_values("상승시작_중앙값")


# ───────────────────────── E 위약 검정 ─────────────────────────
def _loyo_bin_mae(y: pd.Series, bins: np.ndarray) -> float:
    df = pd.DataFrame({"y": y.values, "bin": bins, "year": y.index.year}).dropna()
    cell = df.groupby(["year", "bin"])["y"].agg(["sum", "count"])
    total = cell.groupby("bin").sum()
    errs = []
    for year, part in df.groupby("year"):
        rest = total.loc[cell.loc[year].index] - cell.loc[year]
        pred = part["bin"].map(rest["sum"] / rest["count"].replace(0, np.nan))
        errs.append((part["y"] - pred).abs().mean())
    return float(np.mean(errs))


def placebo_test(idx: pd.DataFrame) -> pd.DataFrame:
    """구간 평균만으로 빠진 해를 맞힐 때의 오차(MAE). 실제 절기가 가짜 절기보다 낫지 않으면
    절기는 "15일 단위 구간" 이상의 의미가 없다."""
    schemes = bin_schemes(idx.index)
    out = pd.DataFrame({name: {label: _loyo_bin_mae(idx[label], bins) for label in idx.columns
                               if idx[label].notna().sum() >= 3 * 365}
                        for name, bins in schemes.items()})
    shifted = [c for c in out.columns if c.startswith("절기")]
    out.insert(0, "실제절기_순위(15개 중)", out[shifted].rank(axis=1)["절기"].astype(int))
    return out.round(4)


# ───────────────────────── F 2~4주 앞 예측 ─────────────────────────
def _onehot(values: np.ndarray) -> np.ndarray:
    cats = np.unique(values)
    return (values[:, None] == cats[None, :]).astype(float)


def _loyo_ridge(num: np.ndarray, cal: np.ndarray | None, y: np.ndarray, years: np.ndarray) -> np.ndarray:
    pred = np.full(len(y), np.nan)
    for year in np.unique(years):
        test = years == year
        train = ~test
        if test.sum() < 20 or train.sum() < 100:
            continue
        mu, sd = num[train].mean(0), num[train].std(0) + 1e-9
        x = (num - mu) / sd
        if cal is not None:
            x = np.hstack([x, cal])
        pred[test] = Ridge(alpha=1.0).fit(x[train], y[train]).predict(x[test])
    return pred


def forecast_compare(wide: pd.DataFrame, temp: pd.Series | None) -> pd.DataFrame:
    s7 = wide.rolling(7, min_periods=5).mean()
    temp7 = temp.rolling(7, min_periods=5).mean() if temp is not None else None
    rows = []
    for label in wide.columns:
        s = s7[label]
        for h in HORIZONS:
            t = s.index[7::STEP]
            target = t + pd.Timedelta(days=h)
            frame = pd.DataFrame({
                "y": s.reindex(target).values,
                "lag0": s.reindex(t).values,
                "lag7": s.reindex(t - pd.Timedelta(days=7)).values,
                "naive": s.reindex(target - pd.Timedelta(days=364)).values,
                "trend": (target - s.index[0]).days / 365.25,
            }, index=target)
            if temp7 is not None:
                frame["temp"] = temp7.reindex(t).values
            frame = frame.dropna()
            if frame.index.year.nunique() < 4:
                continue
            years = frame.index.year.values
            y_log = np.log1p(frame["y"].values)
            num_cols = ["lag0", "lag7", "trend"] + (["temp"] if temp7 is not None else [])
            num = frame[num_cols].values.copy()
            num[:, :2] = np.log1p(num[:, :2])

            cal = {"기준": None,
                   "+월": _onehot(frame.index.month.values),
                   "+반월": _onehot(frame.index.month.values * 2 + (frame.index.day > 15)),
                   "+절기": _onehot(assign_terms(frame.index)["term_idx"].values)}
            preds = {name: np.expm1(_loyo_ridge(num, c, y_log, years)) for name, c in cal.items()}
            if temp is not None:
                # 평년기온은 빠진 해를 제외하고 계산해 예측 대상일의 값으로 넣는다
                clim_feat = np.full(len(frame), np.nan)
                for year in np.unique(years):
                    clim = climatology(temp[temp.index.year != year].dropna())
                    mask = years == year
                    clim_feat[mask] = clim.reindex(doy(frame.index[mask])).values
                preds["+평년기온"] = np.expm1(
                    _loyo_ridge(np.column_stack([num, clim_feat]), None, y_log, years))
            preds["전년 같은 주"] = frame["naive"].values

            scored = ~np.isnan(preds["기준"])
            scale = frame["y"].values[scored].mean()
            for name, p in preds.items():
                mae = np.abs(frame["y"].values[scored] - p[scored]).mean()
                rows.append({"label": label, "h": h, "model": name, "nMAE": mae / scale if scale else np.nan})
    return pd.DataFrame(rows)


# ───────────────────────── 실행 ─────────────────────────
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", type=Path, required=True)
    ap.add_argument("--weather", type=Path)
    ap.add_argument("--out-dir", type=Path, default=HERE / "out")
    args = ap.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 200, "display.max_columns", 30, "display.unicode.east_asian_width", True)

    wide, axis = load_series(args.series)
    # 지수가 0인 날이 너무 많은 키워드는 표본이 작아 제외한다(기준은 결과를 보기 전에 고정)
    zero_share = (wide == 0).mean()
    sparse = zero_share[zero_share >= MAX_ZERO_SHARE]
    if len(sparse):
        print(f"※ 제외(0인 날 {MAX_ZERO_SHARE:.0%} 이상): "
              + ", ".join(f"{k}({v:.0%})" for k, v in sparse.items()) + "\n")
        wide = wide.drop(columns=sparse.index)
    full_temp = load_weather(args.weather) if args.weather else None
    temp = full_temp.reindex(wide.index) if full_temp is not None else None
    if temp is None:
        print("※ 기온 파일 없음 — 기온이 필요한 분석(0 · A · B, D의 기온 규칙, F의 기온 항)은 건너뜁니다.\n")
    idx = year_normalize(wide)
    print(f"키워드 {wide.shape[1]}개 · {wide.index.min():%Y-%m-%d} ~ {wide.index.max():%Y-%m-%d} · "
          f"온전한 해 {idx.dropna(how='all').index.year.nunique()}개\n")

    def save(df: pd.DataFrame, name: str) -> None:
        df.to_csv(args.out_dir / f"{args.series.stem}__{name}.csv", encoding="utf-8-sig")

    if temp is not None:
        term_temp = term_temperature(full_temp)
        save(term_temp, "0_절기별기온")
        print("0 절기별 기온 (절기 구간 평균, ℃)\n", term_temp, "\n")

        curves, phases, resp = temp_response(idx, temp)
        resp.insert(0, "축", axis)
        save(curves.set_index(["label", "그룹"]), "A_기온반응곡선")
        save(phases.set_index(["label", "기온구간"]), "B_계절방향_구간별")
        save(resp, "AB_기온반응_요약")
        print("A · B 기온 반응 곡선 · 계절 방향 (오차는 MAE, 낮을수록 좋음)\n", resp, "\n")

    prof, prof_summary = term_profile(idx)
    prof_summary.insert(0, "축", axis)
    save(prof, "C_절기프로파일")
    save(prof_summary, "C_절기프로파일_요약")
    print("C 절기 프로파일 요약\n", prof_summary, "\n")

    onsets, onset_summary = onset_analysis(wide, idx, temp)
    if len(onset_summary):
        save(onsets, "D_상승시작일_연도별")
        save(onset_summary, "D_상승시작일_요약")
        print("D 상승 시작일 — 달력 규칙 vs 기온 규칙\n", onset_summary, "\n")
        if temp is not None:
            coef = coefficient_table(resp, prof_summary, onset_summary)
            save(coef, "절기캘린더_계수표")
            print("절기 캘린더 계수표\n", coef.drop(columns=["반폭구간(℃)", "정점절기"]), "\n")

    placebo = placebo_test(idx)
    save(placebo, "E_위약검정")
    print("E 위약 검정 (MAE, 낮을수록 좋음)\n", placebo[["실제절기_순위(15개 중)", "절기", "반월", "월"]], "\n")

    fc = forecast_compare(wide, temp)
    if len(fc):
        save(fc.set_index(["label", "h", "model"]), "F_예측비교_키워드별")
        table = fc.pivot_table(index="model", columns="h", values="nMAE", aggfunc="mean").round(4)
        base = fc[fc["model"] == "기준"].set_index(["label", "h"])["nMAE"]
        wins = (fc[fc["model"] != "기준"].set_index(["label", "h"])
                .assign(win=lambda d: d["nMAE"] < base.reindex(d.index).values)
                .groupby("model")["win"].mean().round(2))
        table["기준보다 나은 비율"] = wins
        save(table, "F_예측비교_요약")
        print("F 2~4주 앞 예측 (nMAE 평균, 낮을수록 좋음)\n", table, "\n")

    print(f"결과 저장: {args.out_dir}")


if __name__ == "__main__":
    main()
