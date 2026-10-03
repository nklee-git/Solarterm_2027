"""볼트 링크 점검 — 깨진 [[링크]] · 이름이 겹치는 문서 · 깨진 상대 경로 이미지를 찾는다.

사용: python tools/check_links.py        (저장소 루트에서)
종료 코드 0 = 문제 없음, 1 = 문제 있음.
점검에서 제외: _아카이브/ · _공통/(양식의 자리표시자) · 코드 블록 · 인라인 코드
"""
import os, re, sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = ("_아카이브", "_공통", ".git", ".obsidian", ".claude", "tools")

def walk():
    for dp, dn, fn in os.walk(ROOT):
        rel = os.path.relpath(dp, ROOT).replace("\\", "/")
        dn[:] = [d for d in dn if d not in (".git", ".obsidian", ".claude")]
        yield rel, fn, dp

def strip_code(text):
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    return re.sub(r"`[^`\n]*`", "", text)

stems = defaultdict(list)
names_all = set()
files = {}
for rel, fn, dp in walk():
    for f in fn:
        p = os.path.join(dp, f)
        names_all.add(f)
        stems[os.path.splitext(f)[0]].append(os.path.relpath(p, ROOT).replace("\\", "/"))
        if f.endswith(".md") and not any(s in rel.split("/") for s in SKIP_DIRS):
            files[p] = rel

broken, images = defaultdict(list), []
fanout, indeg = {}, defaultdict(int)
for p, rel in files.items():
    text = strip_code(open(p, encoding="utf-8").read())
    targets = set()
    for m in re.findall(r"\[\[([^\]|#]+)", text):
        name = m.strip().rstrip("\\").strip().split("/")[-1]   # 표 안의 \| 이스케이프 처리
        if name in stems:
            targets.add(name)
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", name):
            continue   # 아직 없는 날짜 노트로 가는 이전/다음 링크는 허용
        if name not in stems and name not in names_all:
            broken[name].append(os.path.relpath(p, ROOT).replace("\\", "/"))
    fanout[os.path.relpath(p, ROOT).replace("\\", "/")] = targets
    for t in targets:
        indeg[t] += 1
    for m in re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", text):
        if m.startswith(("http", "data:")):
            continue
        if not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(p), m))):
            images.append((os.path.relpath(p, ROOT).replace("\\", "/"), m))

dups = {k: v for k, v in stems.items()
        if len([x for x in v if x.endswith(".md") and "_아카이브" not in x and "/archive/" not in x and "/_공통/" not in x]) > 1}
dups = {k: [x for x in v if x.endswith(".md") and "_아카이브" not in x and "/archive/" not in x] for k, v in dups.items()}

print(f"문서 {len(files)}개 점검")
print(f"깨진 링크 {len(broken)}종")
for k, v in sorted(broken.items()):
    print(f"  [[{k}]] <- {v[0]}" + (f" 외 {len(v)-1}곳" if len(v) > 1 else ""))
print(f"이름이 겹치는 문서 {len(dups)}종")
for k, v in sorted(dups.items()):
    print(f"  {k}: {', '.join(v)}")
print(f"깨진 이미지 경로 {len(images)}개")
for f, m in images:
    print(f"  {f} -> {m}")
LIMIT = 8
heavy = sorted(((len(t), f) for f, t in fanout.items() if len(t) > LIMIT and "/13_회의록/" not in f and "/14_데일리로그/" not in f), reverse=True)
total = sum(len(t) for t in fanout.values())
print(f"링크 {total}개(문서당 평균 {total/max(len(fanout),1):.1f}개) — 참고용, 통과 여부에는 영향 없음")
print(f"  가리키는 문서가 {LIMIT}개를 넘는 문서 {len(heavy)}개 (README 3-7)")
for n, f in heavy[:10]:
    print(f"    {n:3d}  {f}")
sys.exit(1 if (broken or dups or images) else 0)
