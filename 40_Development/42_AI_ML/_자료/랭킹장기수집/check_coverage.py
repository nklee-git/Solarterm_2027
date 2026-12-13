"""캡처 범위 점검 — 스크린샷에 순위 1~N이 빠짐없이 완전히 들어왔는지 shots_dom.json으로 확인한다.

    python check_coverage.py raw/2026-10-23/C1 --top 50
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("--top", type=int, default=50)
    args = ap.parse_args()

    shots = json.loads((args.folder / "shots_dom.json").read_text(encoding="utf-8"))
    full, partial = set(), set()
    for cards in shots.values():
        for c in cards:
            if c["rank"].isdigit():
                (full if c["fully_visible"] else partial).add(int(c["rank"]))

    want = set(range(1, args.top + 1))
    missing = sorted(want - full)
    print(f"{args.folder.name}: 캡처 {len(shots)}장, 완전히 찍힌 순위 {len(full & want)}/{args.top}")
    print("빠진 순위:", missing or "없음", "| 걸쳐서만 찍힌 순위:", sorted(partial - full & want) or "없음")


if __name__ == "__main__":
    main()
