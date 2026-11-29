"""llm-wiki/wiki 마크다운 → 정적 웹사이트 데이터(meta.json + 유형별 본문 JSON)."""
import json, re, os, sys
from pathlib import Path

WIKI = Path("/home/claude/llm-wiki/wiki")
OUT = Path("/home/claude/site/out")
OUT.mkdir(parents=True, exist_ok=True)

TYPES = {"판례": "cases", "법리": "doctrines", "조문": "statutes", "공보": "issues"}
LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]")


def parse(text):
    fm, body = {}, text
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        raw, body = text[4:end], text[end + 4:].lstrip("\n")
        key = None
        for line in raw.split("\n"):
            m = re.match(r"^([^\s:#][^:]*):\s*(.*)$", line)
            if m:
                key, v = m.group(1).strip(), m.group(2)
                v = re.sub(r"\s+#.*$", "", v).strip()
                fm[key] = [] if v == "" else (v if v != "[]" else [])
            elif key and line.strip().startswith("- "):
                if not isinstance(fm.get(key), list):
                    fm[key] = []
                fm[key].append(line.strip()[2:].strip().strip('"'))
    return fm, body


pages = []
for p in sorted(WIKI.rglob("*.md")):
    rel = p.relative_to(WIKI).with_suffix("").as_posix()
    top = rel.split("/")[0]
    if top not in TYPES:
        continue
    fm, body = parse(p.read_text(encoding="utf-8"))
    pages.append((rel, top, fm, body))

# 이름 → 번호
idx = {}
for i, (rel, top, fm, body) in enumerate(pages):
    idx.setdefault(rel, i)
    idx.setdefault(rel.split("/")[-1], i)
for i, (rel, top, fm, body) in enumerate(pages):
    for a in fm.get("aliases", []) if isinstance(fm.get("aliases"), list) else []:
        idx.setdefault(a, i)


def resolve(t):
    t = t.strip()
    return idx.get(t, idx.get(t.split("/")[-1]))


back = [set() for _ in pages]
meta, chunks = [], {v: {} for v in TYPES.values()}


def s(v):
    return v if isinstance(v, str) else ""


for i, (rel, top, fm, body) in enumerate(pages):
    name = rel.split("/")[-1]
    for m in LINK.finditer(body + "\n" + json.dumps(fm, ensure_ascii=False)):
        j = resolve(m.group(1))
        if j is not None and j != i:
            back[j].add(i)
    rec = {"t": top, "n": name}
    if top == "판례":
        stub = s(fm.get("stub")) == "true"
        rec.update(k="s" if stub else "c", title=s(fm.get("사건명")), date=s(fm.get("선고일자")),
                   res=s(fm.get("결론")), st=s(fm.get("status")), vol=s(fm.get("공보")).split(",")[0].strip(),
                   jb=s(fm.get("재판부")))
        m = re.search(r"## 한 줄 요약\n+(.+)", body)
        if m:
            rec["sum"] = m.group(1).strip()
        rec["d"] = [x.strip("[]").split("|")[0] for x in fm.get("법리", []) if isinstance(fm.get("법리"), list)]
    elif top == "법리":
        rec.update(title=s(fm.get("법리명")) or name, f=s(fm.get("분야")), cnt=s(fm.get("판례수")),
                   al=fm.get("aliases", []) if isinstance(fm.get("aliases"), list) else [])
        m = re.search(r"## 한 줄 정의\n+(.+)", body)
        if m:
            rec["sum"] = m.group(1).strip()
    elif top == "조문":
        rec.update(title=f"{s(fm.get('법령'))} {s(fm.get('조문'))}".strip(), f=s(fm.get("법령")), cnt=s(fm.get("판례수")))
    elif top == "공보":
        rec.update(title=f"판례공보 제{s(fm.get('호'))}호", date=s(fm.get("발행일")), vol=s(fm.get("공보")),
                   no=s(fm.get("호")), cnt=s(fm.get("민사판례수")), done=s(fm.get("수집완료")))
    meta.append(rec)
    fmshow = {k: v for k, v in fm.items() if k not in ("aliases",) and v not in ("", [], None)}
    chunks[TYPES[top]][i] = {"fm": fmshow, "b": body}

for i in range(len(pages)):
    chunks[TYPES[pages[i][1]]][i]["bk"] = sorted(back[i])

# 이름 → 번호 표(브라우저 링크 해석용)
names = {k: v for k, v in idx.items()}

(OUT / "meta.json").write_text(json.dumps({"pages": meta, "names": names}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
for k, v in chunks.items():
    (OUT / f"{k}.json").write_text(json.dumps(v, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
for f in sorted(OUT.glob("*.json")):
    print(f.name, round(f.stat().st_size / 1e6, 2), "MB")
from collections import Counter
print(Counter(r.get("k", r["t"]) for r in meta))
