"""24절기 날짜 계산 (태양 황경 기준, KST).

2차 생성기(`SOLAR_TERMS_24`)는 월/일 고정값이었지만 실제 절기는 해마다 하루 안팎으로 움직인다.
여기서는 태양 겉보기 황경이 15° 배수를 지나는 시각을 계산해 연도별 실제 날짜를 쓴다.
(Meeus 『Astronomical Algorithms』 25장 저정밀 공식 — 오차 약 0.01°, 날짜 기준으로는 충분)
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

# 입춘(황경 315°)부터 15° 간격 — 2차 문서의 "입춘~대한" 순서와 같다
TERM_NAMES = [
    "입춘", "우수", "경칩", "춘분", "청명", "곡우",
    "입하", "소만", "망종", "하지", "소서", "대서",
    "입추", "처서", "백로", "추분", "한로", "상강",
    "입동", "소설", "대설", "동지", "소한", "대한",
]
TERM_LONGITUDES = [(315 + 15 * i) % 360 for i in range(24)]

OFFICIAL_DATES = Path(__file__).parent / "data" / "kma_term_dates.csv"
KST = timedelta(hours=9)
_J2000 = datetime(2000, 1, 1, 12)  # JD 2451545.0 (UT)


def sun_longitude(dt_utc: datetime) -> float:
    """태양 겉보기 황경(도, 0~360)."""
    t = (dt_utc - _J2000).total_seconds() / 86400 / 36525
    l0 = 280.46646 + 36000.76983 * t + 0.0003032 * t * t
    m = math.radians(357.52911 + 35999.05029 * t - 0.0001537 * t * t)
    c = (
        (1.914602 - 0.004817 * t - 0.000014 * t * t) * math.sin(m)
        + (0.019993 - 0.000101 * t) * math.sin(2 * m)
        + 0.000289 * math.sin(3 * m)
    )
    omega = math.radians(125.04 - 1934.136 * t)
    return (l0 + c - 0.00569 - 0.00478 * math.sin(omega)) % 360


def _crossing(target: float, lo: datetime, hi: datetime) -> datetime:
    """[lo, hi] 안에서 황경이 target을 지나는 시각(UTC) — 이분법."""
    def diff(dt: datetime) -> float:
        return (sun_longitude(dt) - target + 180) % 360 - 180

    for _ in range(40):
        mid = lo + (hi - lo) / 2
        if diff(mid) < 0:
            lo = mid
        else:
            hi = mid
    return hi


def terms_for_year(year: int) -> list[tuple[str, date]]:
    """그 해(양력)의 24절기 — (이름, KST 날짜), 날짜순(소한 → 동지)."""
    out = []
    for name, lon in zip(TERM_NAMES, TERM_LONGITUDES):
        # 황경은 춘분(0°, 3/20경)부터 하루 평균 0.9856° — 대략 위치를 잡고 ±6일에서 찾는다
        # (공전 속도가 일정하지 않아 평균 위치와 며칠 어긋난다. 절기 간격이 15일이라 ±6일은 안전)
        # 소한 · 대한(285° · 300°)만 춘분 이전, 나머지는 같은 해 춘분 이후
        approx = datetime(year, 3, 20, 12) + timedelta(days=((lon + 89) % 360 - 89) / 0.98565)
        hit = _crossing(lon, approx - timedelta(days=6), approx + timedelta(days=6))
        out.append((name, (hit + KST).date()))
    return sorted(out, key=lambda x: x[1])


def term_table(start_year: int, end_year: int) -> pd.DataFrame:
    """절기 시작일 표: year, term, term_idx(입춘=0), start.

    기상청 절기 날짜 파일(data/kma_term_dates.csv: 연도, 절기순번, 절기, 날짜)이 있으면 그 날짜를 쓴다.
    계산값은 1980~2030년 1,224개 중 4개가 하루 차이 난다(절기 시각이 자정 근처인 경우).
    """
    if OFFICIAL_DATES.exists():
        kma = pd.read_csv(OFFICIAL_DATES, parse_dates=["날짜"])
        kma = kma[kma["연도"].between(start_year, end_year)]
        if set(range(start_year, end_year + 1)) <= set(kma["연도"]):
            return pd.DataFrame({
                "year": kma["연도"].values, "term": kma["절기"].str[:2].values,
                "term_idx": kma["절기순번"].values - 1, "start": kma["날짜"].values,
            }).sort_values("start").reset_index(drop=True)
    rows = [
        {"year": y, "term": name, "term_idx": TERM_NAMES.index(name), "start": pd.Timestamp(d)}
        for y in range(start_year, end_year + 1)
        for name, d in terms_for_year(y)
    ]
    return pd.DataFrame(rows).sort_values("start").reset_index(drop=True)


def assign_terms(dates: pd.Series | pd.DatetimeIndex, shift_days: int = 0) -> pd.DataFrame:
    """날짜마다 속한 절기를 붙인다.

    shift_days: 절기 경계를 통째로 며칠 민 "가짜 절기"(위약 검정용). 0이면 실제 절기.
    반환 컬럼: term, term_idx, term_start, day_in_term
    """
    dates = pd.to_datetime(pd.Series(dates).reset_index(drop=True))
    table = term_table(dates.min().year - 1, dates.max().year + 1)
    table["start"] = table["start"] + pd.Timedelta(days=shift_days)
    merged = pd.merge_asof(
        pd.DataFrame({"date": dates, "_order": range(len(dates))}).sort_values("date"),
        table[["start", "term", "term_idx"]],
        left_on="date",
        right_on="start",
    ).sort_values("_order")
    merged["day_in_term"] = (merged["date"] - merged["start"]).dt.days
    return merged.rename(columns={"start": "term_start"})[
        ["term", "term_idx", "term_start", "day_in_term"]
    ].reset_index(drop=True)


if __name__ == "__main__":
    import sys

    year = int(sys.argv[1]) if len(sys.argv) > 1 else date.today().year
    for name, d in terms_for_year(year):
        print(f"{d}  {name}")
