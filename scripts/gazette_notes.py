"""공보 페이지의 '이 호의 주목 판례'·'수집 메모' 섹션을 채운다.

    python scripts/gazette_notes.py 650 651 652          # 지정한 호
    python scripts/gazette_notes.py 650 --memo "추가 메모 한 줄"   # 호마다 붙일 메모(여러 번 가능)

- 주목 판례: 전원합의체 판결을 먼저, 나머지는 원심을 파기한 판결에서 골라 최대 3건.
- 수집 메모: 목록 출처(raw/yoyak/index.json의 seqnum·요약본 형태), 면수 확인 여부, API 미제공 사건, 판례 변경 반영 여부.
- build_pages.py를 다시 돌려도 이 두 섹션은 유지된다. 한 번 채운 뒤 build_pages.py를 다시 실행할 것.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_pages as B  # noqa: E402

args = sys.argv[1:]
extra = [args[i + 1] for i, a in enumerate(args) if a == "--memo"]
issues = [a for i, a in enumerate(args) if a.isdigit() and (i == 0 or args[i - 1] != "--memo")]
idx_path = ROOT / "raw" / "yoyak" / "index.json"
IDX = json.loads(idx_path.read_text(encoding="utf-8")) if idx_path.exists() else {}

for iss in issues:
    v = B.ISSUES[iss]
    p = B.WIKI / "공보" / f"{B.issue_page(iss)}.md"
    t = p.read_text(encoding="utf-8")
    nos = [no for no, _ in v["items"]]
    have = [no for no in nos if no in B.CASES]
    miss = [no for no in nos if no not in B.CASES]

    def doc(no):
        ds = []
        for row in B.CASES[no]["쟁점"]:
            if row[3] not in ds:
                ds.append(row[3])
        return " · ".join(f"[[{d}]]" for d in ds[:2])

    jh = [no for no in have if B.CASES[no].get("재판부") == "전원합의체"]
    pg = [no for no in have if no not in jh and "파기" in (B.CASES[no].get("결론") or B.CASES[no].get("원심", ""))]
    pick = jh + pg[:max(0, 3 - len(jh))] or have[:2]
    lines = []
    for no in pick:
        c = B.CASES[no]
        tag = []
        if c.get("재판부") == "전원합의체":
            tag.append("전원합의체")
        if c.get("변경"):
            tag.append("판례 변경: " + ", ".join(f"[[{x}]]" for x in c["변경"]))
        lines.append(f"- [[{no}]]{' (' + '; '.join(tag) + ')' if tag else ''} — {c['요약']} → {doc(no)}")
    if not lines:
        lines = ["- 없음(이 호 민사 판례 전부 API 미제공)"]
    if have:
        lines.append("- [LLM 메모] 전원합의체 판결을 먼저 싣고, 나머지는 원심을 파기한 판결 중에서 골랐다.")

    ent = IDX.get(iss, {})
    src = f"seqnum={ent['seqnum']}" if ent else "요약본 없음 — 다른 출처"
    raw = ROOT / "raw" / "yoyak" / f"{iss}.txt"
    form = ""
    if raw.exists():
        head = raw.read_text(encoding="utf-8").splitlines()[0]
        form = " 첨부 파일에서 텍스트를 뽑았다." if "첨부" in head else " 게시글 본문 텍스트."
    memo = [f"- 목록 출처: 판례속보 '판례공보 요약본'({src}) 민사 {len(nos)}건.{form} 원문 사본: raw/yoyak/{iss}.txt"
            + (f". XML은 raw/api/{iss}/에 저장." if have else "")]
    if any(pg_ is None for _, pg_ in v["items"]):
        memo.append("- 공보 면수: 일부 또는 전부를 요약본에서 확인하지 못해 '미확인'으로 두었다. 추측해 채우지 않았다.")
    else:
        memo.append("- 공보 면수: 요약본 목차에서 확인해 모든 건에 적었다.")
    if miss:
        memo.append(f"- API 미제공 {len(miss)}건: " + ", ".join(f"[[{m}]]" for m in miss)
                    + " — 법원명 '대법원'·사건번호 완전일치로 다시 찾아도 Open API에 없어 수집하지 못했다(체크박스 [ ]).")
    if any(B.CASES[no].get("변경") for no in have):
        memo.append("- 판례 변경 반영: 변경된 판례는 status를 '변경됨'으로 바꾸고 법리 페이지 '판례 변경 이력'과 '법리의 전개'에 기록했다.")
    memo += [f"- {m}" for m in extra]
    memo.append(f"- 정리 데이터: scripts/data_{iss}.py" if have else "- 정리 데이터 없음.")
    for sec, body in (("이 호의 주목 판례", lines), ("수집 메모", memo)):
        t = re.sub(rf"(## {sec}\n)(.*?)(?=\n## |\Z)", lambda m: m.group(1) + "\n".join(body) + "\n", t, flags=re.S)
    p.write_text(t, encoding="utf-8")
    print(f"제{iss}호 메모 갱신: 주목 {len(pick)}건, 미제공 {len(miss)}건")
