"""받은 판례 XML을 raw/api/{호}/{판례정보일련번호}.xml로 자동 정리한다.

사용:
  python scripts/sort_raw.py                 # raw/api 루트에 있는 XML 정리
  python scripts/sort_raw.py 받은폴더 [...]   # 다른 폴더(예: 다운로드)의 XML·묶음(JSON)도 함께 정리

- 파일 이름은 상관없다(.xml, .tmp, 이름 없는 다운로드 모두 가능). 내용이 PrecService XML이면 처리한다.
- 묶음 파일: {"issue": "701", "items": [{"seq": "...", "xml": "<PrecService>..."}]} 형식의 .json도 풀어서 저장한다.
- 호는 build_pages.py의 ISSUES 목록(사건번호 → 호)으로 정한다. 목록에 없으면 raw/api/_미분류/에 둔다.
- raw는 불변: 같은 경로에 이미 파일이 있으면 덮어쓰지 않는다(내용이 다르면 경고).
- 원본(받은 폴더의 파일)은 지우지 않는다. 옮긴 목록만 출력한다.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw" / "api"


def issue_map():
    src = (ROOT / "scripts" / "build_pages.py").read_text(encoding="utf-8")
    block = src.split("ISSUES = {", 1)[1].split("\nCASE_ISSUE", 1)[0]
    out, cur = {}, None
    for line in block.splitlines():
        m = re.match(r'\s*"(\d+)": dict', line)
        if m:
            cur = m.group(1)
        for no in re.findall(r'\("([^"]+)",\s*(?:\d+|None)\)', line):
            out[no] = cur
    return out


def parse(text):
    text = text.lstrip("﻿").strip()
    if not text.startswith("<"):
        return None
    try:
        r = ET.fromstring(text.encode("utf-8"))
    except ET.ParseError:
        return None
    if r.tag != "PrecService":
        return None
    d = {c.tag: (c.text or "") for c in r}
    return d.get("판례정보일련번호"), d.get("사건번호", "").split(",")[0].strip(), text


def candidates(paths):
    for p in paths:
        p = Path(p)
        files = [p] if p.is_file() else [f for f in p.iterdir() if f.is_file()]
        for f in files:
            try:
                t = f.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            r = parse(t)
            if r:
                yield f, r
                continue
            try:
                j = json.loads(t)
            except ValueError:
                continue
            if isinstance(j, dict) and "items" in j:
                for it in j["items"]:
                    r = parse(it.get("xml", ""))
                    if r:
                        yield f, r


def main(args):
    imap = issue_map()
    srcs = [RAW] + [Path(a) for a in args]
    moved = skipped = 0
    for f, (seq, no, text) in candidates(srcs):
        iss = imap.get(no, "_미분류")
        dst = RAW / iss / f"{seq}.xml"
        if dst.exists():
            if dst.read_text(encoding="utf-8").strip() != text.strip():
                print(f"경고: {dst} 이미 있음(내용 다름) — 덮어쓰지 않고 원본도 그대로 둠")
                continue
            skipped += 1
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(text, encoding="utf-8")
            print(f"{no} → raw/api/{iss}/{seq}.xml")
            moved += 1
        if f.parent == RAW and f.suffix == ".xml":   # raw/api 루트의 평평한 파일은 하위 폴더로 옮겼으므로 정리
            f.unlink()
    print(f"새로 저장 {moved}건, 이미 있음 {skipped}건")


if __name__ == "__main__":
    main(sys.argv[1:])
