"""시간대 파일럿 분석 — 같은 날 여러 시각(slot)에 찍은 상위 50을 비교한다.

    python analyze_slots.py 2026-10-30 2026-11-01

각 날짜의 raw/<날짜>/ranks.csv 에서 slot 이 있는 행만 읽는다(먼저 build_csv.py 를 돌려 둔다).
스펙별로 인접한 시각 사이의 상위 50 겹침(Jaccard)과 공통 상품의 순위 상관(Spearman)을 계산하고,
각 slot 의 meta.json 에 남은 갱신 시각 힌트("N분 전")를 함께 보여 준다.
판정 기준(설계): 인접 시각 Jaccard 0.8 이상이면 그 구간은 시각에 둔감하다고 본다.
결과는 raw/<날짜>/slot_summary.txt 에 저장한다.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
RAW = HERE / "raw"
THRESHOLD = 0.8


def spearman(a: dict, b: dict) -> float | None:
    common = [k for k in a if k in b]
    n = len(common)
    if n < 5:
        return None
    ra = {k: i for i, k in enumerate(sorted(common, key=lambda k: a[k]))}
    rb = {k: i for i, k in enumerate(sorted(common, key=lambda k: b[k]))}
    d2 = sum((ra[k] - rb[k]) ** 2 for k in common)
    return 1 - 6 * d2 / (n * (n * n - 1))


def hints(day: Path, slot: str, spec: str) -> str:
    meta = day / slot / spec / "meta.json"
    if not meta.exists():
        return ""
    return " / ".join(json.loads(meta.read_text(encoding="utf-8")).get("updated_hint") or [])[:80]


def analyze(day: Path) -> list[str]:
    path = day / "ranks.csv"
    if not path.exists():
        return [f"{day.name}: ranks.csv 없음(build_csv.py 먼저)"]
    data: dict[tuple, dict] = defaultdict(dict)   # (spec, slot) -> {상품키: 순위}
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        if r["slot"]:
            data[(r["spec_id"], r["slot"])][(r["brand"], r["product_name"])] = int(r["rank"])
    out = [f"## {day.name}"]
    for spec in sorted({s for s, _ in data}):
        slots = sorted(sl for s, sl in data if s == spec)
        out.append(f"\n### {spec}  (slot {len(slots)}개)")
        out.append("| 구간 | 겹침(Jaccard) | 순위상관 | 새로 진입 | 갱신 힌트(뒤 slot) |")
        out.append("| --- | --- | --- | --- | --- |")
        for a, b in zip(slots, slots[1:]):
            A, B = data[(spec, a)], data[(spec, b)]
            j = len(A.keys() & B.keys()) / len(A.keys() | B.keys())
            rho = spearman(A, B)
            flag = "" if j >= THRESHOLD else " ⚠"
            out.append(f"| {a}→{b} | {j:.2f}{flag} | {'' if rho is None else f'{rho:.2f}'} | "
                       f"{len(B.keys() - A.keys())} | {hints(day, b, spec)} |")
        if len(slots) > 2:
            A, B = data[(spec, slots[0])], data[(spec, slots[-1])]
            out.append(f"\n처음↔끝 겹침 {len(A.keys() & B.keys()) / len(A.keys() | B.keys()):.2f}")
    return out


def main():
    days = [RAW / a for a in sys.argv[1:]]
    if not days:
        sys.exit("사용법: python analyze_slots.py 2026-10-30 [2026-11-01 ...]")
    for day in days:
        lines = analyze(day)
        (day / "slot_summary.txt").write_text("\n".join(lines), encoding="utf-8")
        print("\n".join(lines))


if __name__ == "__main__":
    main()
