"""위키 점검(CLAUDE.md 6.3). 사용: python scripts/lint.py
- 원문 4개 섹션이 raw/api XML과 같은지
- 현재 법리 문장의 각주 누락
- status: 변경됨 판례를 현재 법리 근거로 쓰는지
- Obsidian 기준 깨진 링크(경로 또는 고유 파일명으로만 해석)
- 고아 페이지, 판례·법리·공보 파일명 중복
- 공보 체크박스와 판례 페이지 불일치
"""
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_pages as B  # noqa: E402

WIKI = ROOT / "wiki"
LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")


def section(txt, name):
    m = re.search(rf"## {name}\n\n(.*?)\n\n(?:\*\*링크|## )", txt, re.S)
    return m.group(1).strip() if m else None


def main():
    probs = defaultdict(list)
    data = B.load()
    pages = [p for p in WIKI.rglob("*.md")]
    vault = pages + [ROOT / "CLAUDE.md"]
    names = Counter(p.stem for p in vault)
    rel = {p.relative_to(WIKI).with_suffix("").as_posix() for p in pages}

    # 1. 원문 대조
    for no, d in data.items():
        txt = (WIKI / "판례" / f"{no}.md").read_text(encoding="utf-8")
        for sec, key, sl in (("판시사항", "판시사항", False), ("판결요지", "판결요지", False),
                             ("참조조문", "참조조문", True), ("참조판례", "참조판례", True)):
            want = B.clean(d[key], sl) or "(없음)"
            if section(txt, sec) != want:
                probs["원문 불일치"].append(f"{no} {sec}")

    # 2·3. 법리 페이지
    for p in WIKI.glob("법리/*/*.md"):
        txt = p.read_text(encoding="utf-8")
        cur = txt.split("## 현재 법리", 1)[1].split("\n## ", 1)[0]
        for line in cur.splitlines():
            if re.match(r"^\d+\. ", line) and "[^" not in line:
                probs["각주 없음"].append(f"{p.stem}: {line[:40]}")
            for no in re.findall(r"\[\^([^\]]+)\]", line):
                q = WIKI / "판례" / f"{no}.md"
                if not q.exists():
                    probs["각주 근거 없음"].append(f"{p.stem}: {no}")
                elif "status: 변경됨" in q.read_text(encoding="utf-8"):
                    probs["변경된 판례를 현재 법리 근거로 사용"].append(f"{p.stem}: {no}")

    # 4·5. 링크
    linked = Counter()
    for p in vault:
        for t in LINK.findall(p.read_text(encoding="utf-8")):
            t = t.strip()
            if t in rel:
                linked[t] += 1
            elif names.get(t) == 1:
                tgt = next(x for x in vault if x.stem == t)
                if tgt != p:
                    linked[tgt.relative_to(WIKI).with_suffix("").as_posix() if tgt.is_relative_to(WIKI) else t] += 1
            elif names.get(t, 0) > 1:
                probs["모호한 링크(파일명 중복)"].append(f"{p.name}: [[{t}]]")
            elif p.parent.name == "공보" and re.match(r"^\d{2,4}[가-힣]{1,3}\d+$", t):
                pending = probs.setdefault("미수집(공보 체크 [ ])", [])
                pending.append(t)
            elif p.name not in ("CLAUDE.md", "log.md"):   # 규약 예시·작업 이력의 표기는 링크 점검 제외
                probs["깨진 링크"].append(f"{p.relative_to(ROOT)}: [[{t}]]")
    for r in sorted(rel):
        if r != "index" and r != "log" and not linked[r]:
            probs["고아 페이지"].append(r)
    for sub in ("판례", "법리", "공보"):
        c = Counter(p.stem for p in WIKI.glob(f"{sub}/**/*.md"))
        for k, v in c.items():
            if v > 1 or names[k] > 1:
                probs["파일명 중복"].append(f"{sub}: {k}")

    # 6. 공보 체크박스
    for p in WIKI.glob("공보/*.md"):
        for m in re.finditer(r"^\| \[(x| )\] \| (?:\d+|미확인) \| [^|]* \| \[\[([^\]]+)\]\]", p.read_text(encoding="utf-8"), re.M):
            if (m.group(1) == "x") != (m.group(2) in data):
                probs["공보 체크 불일치"].append(f"{p.stem}: {m.group(2)}")

    total = sum(len(v) for k, v in probs.items() if not k.startswith("미수집"))
    print(f"판례 {len(data)} · 페이지 {len(pages)} · 문제 {total}건")
    for k, v in probs.items():
        print(f"\n[{k}] {len(v)}건")
        for x in sorted(set(v))[:40]:
            print("  -", x)
    return total


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
