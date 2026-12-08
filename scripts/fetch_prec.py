"""
판례 원문 수집 스크립트 (국가법령정보 공동활용 Open API)

공보 페이지(wiki/공보/*.md)의 체크리스트에서 사건번호를 읽어
판례 본문 XML을 raw/api/{호}/{판례정보일련번호}.xml 로 자동 저장한다(호별 폴더).
CLAUDE.md 6.1의 1단계만 담당한다. 이미 있는 파일은 덮어쓰지 않는다(raw 불변 원칙).

사용법 (llm-wiki 폴더에서 실행):
    set LAW_OC=본인OC                         (Windows cmd)
    $env:LAW_OC="본인OC"                      (PowerShell)

    python scripts/fetch_prec.py --test            # 241995(2023다311160) 1건 호출 테스트
    python scripts/fetch_prec.py 2023다311160      # 사건번호 지정
    python scripts/fetch_prec.py --issue 701       # 공보 제701호의 미완료 사건 전부 → raw/api/701/
    python scripts/fetch_prec.py --gongbo wiki/공보/2025-01-01_제697호.md   # 공보 페이지 경로로 지정(같은 동작)
    python scripts/fetch_prec.py 2023다311160 --issue 697   # 사건번호 지정(호를 주지 않으면 raw/api/_미분류/)

외부 라이브러리 없이 Python 3.8 이상 표준 라이브러리만 쓴다.
"""
import argparse
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = "https://www.law.go.kr/DRF"
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw" / "api"
CASE_RE = re.compile(r"^\d{2,4}[가-힣]{1,3}\d+$")
DELAY = 1.0  # 호출 간격(초). 서버 부담을 줄이기 위해 유지한다.


def get(url: str, tries: int = 4) -> bytes:
    """law.go.kr 연결이 가끔 끊기므로(Connection reset) 몇 번 다시 시도한다."""
    req = urllib.request.Request(url, headers={"User-Agent": "precedent-wiki-fetcher/0.1"})
    for k in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except OSError:
            if k == tries - 1:
                raise
            time.sleep(3 * (k + 1))


def check_error(data: bytes, what: str) -> None:
    text = data.decode("utf-8", errors="replace")
    if text.lstrip().startswith("<!DOCTYPE") or "<html" in text[:500].lower():
        raise RuntimeError(f"{what}: XML 대신 HTML이 왔습니다. OC 승인 여부, 등록 IP, 신청한 API 종류를 확인하세요.\n{text[:300]}")
    if not text.lstrip().startswith("<"):
        raise RuntimeError(f"{what}: 인증 오류로 보입니다.\n{text[:300]}")


def search_ids(oc: str, case_no: str) -> list[dict]:
    """사건번호로 판례 목록을 검색해 대법원 판결의 일련번호를 찾는다."""
    # 사건번호가 짧으면(예: 2018다879) 2018다8790 같은 부분일치가 많아 첫 쪽(20건) 밖으로 밀린다. 쪽을 넘겨 가며 찾는다.
    hits = []
    for page in range(1, 11):
        q = urllib.parse.urlencode({
            "OC": oc, "target": "prec", "type": "XML",
            "search": 1, "query": case_no, "display": 100, "page": page,
        })
        data = get(f"{BASE}/lawSearch.do?{q}")
        check_error(data, f"목록 검색({case_no})")
        root = ET.fromstring(data)
        precs = list(root.iter("prec"))
        for p in precs:
            f = {c.tag: (c.text or "").strip() for c in p}
            no = re.sub(r"\s", "", f.get("사건번호", ""))
            # 국세법령정보시스템 사본(법원명 공란, 사건번호 '대법원-2021-다-...')은 본문이 없다. 대법원·사건번호 완전일치만 고른다.
            if f.get("법원명", "") == "대법원" and case_no in no.split(","):
                hits.append(f)
        total = int(root.findtext("totalCnt") or 0)
        if hits or page * 100 >= total or not precs:
            break
    return hits


def fetch_body(oc: str, seq: str) -> bytes:
    q = urllib.parse.urlencode({"OC": oc, "target": "prec", "ID": seq, "type": "XML"})
    data = get(f"{BASE}/lawService.do?{q}")
    check_error(data, f"본문 조회({seq})")
    return data


def save(seq: str, data: bytes, issue: str) -> str:
    folder = RAW / (issue or "_미분류")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{seq}.xml"
    if path.exists():
        return "건너뜀(이미 있음)"
    path.write_bytes(data)
    return "저장"


def cases_from_gongbo(md_path: Path) -> list[str]:
    """공보 페이지 표에서 미완료([ ]) 행의 사건번호를 읽는다. 법원도서관 표기 그대로 [[사건번호]]."""
    out = []
    for line in md_path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| [ ]"):
            continue
        m = re.search(r"\[\[([^\]]+)\]\]", line)
        if m and CASE_RE.match(m.group(1)):
            out.append(m.group(1))
    return out


def summarize(data: bytes) -> str:
    root = ET.fromstring(data)
    tags = [c.tag for c in root]
    pick = {t: (root.findtext(t) or "").strip() for t in ("사건번호", "선고일자", "사건명", "법원명", "판결유형")}
    return f"필드: {', '.join(tags)}\n" + "\n".join(f"  {k}: {v}" for k, v in pick.items())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cases", nargs="*", help="사건번호 (예: 2023다311160)")
    ap.add_argument("--gongbo", type=Path, help="공보 페이지 경로. 미완료 사건을 모두 수집")
    ap.add_argument("--issue", help="공보 호수(예: 701). 해당 공보 페이지의 미완료 사건을 수집하고 raw/api/{호}/에 저장")
    ap.add_argument("--test", action="store_true", help="241995 한 건 호출해 필드 목록 출력(저장 안 함)")
    a = ap.parse_args()

    oc = os.environ.get("LAW_OC")
    if not oc:
        print("환경변수 LAW_OC 를 설정하세요 (가입 이메일의 @ 앞부분).")
        return 1

    if a.test:
        print(summarize(fetch_body(oc, "241995")))
        return 0

    cases = list(a.cases)
    issue = a.issue or ""
    if a.issue and not a.gongbo and not cases:
        found = sorted((ROOT / "wiki" / "공보").glob(f"*_제{a.issue}호.md"))
        if not found:
            print(f"wiki/공보/에 제{a.issue}호 페이지가 없습니다. 판례속보 요약본 목록으로 먼저 만드세요.")
            return 1
        a.gongbo = found[0]
    if a.gongbo:
        m = re.search(r"제(\d+)호", a.gongbo.name)
        issue = issue or (m.group(1) if m else "")
        cases += cases_from_gongbo(a.gongbo)
    if not cases:
        ap.print_help()
        return 1

    problems = []
    for no in cases:
        try:
            hits = search_ids(oc, no)
            time.sleep(DELAY)
            if not hits:
                problems.append(f"{no}: 검색 결과 없음")
                continue
            if len(hits) > 1:
                problems.append(f"{no}: 결과 {len(hits)}건 — 재상고 등 확인 필요. 전부 저장함 "
                                + ", ".join(f"{h.get('판례일련번호')}({h.get('선고일자')})" for h in hits))
            for h in hits:
                seq = h.get("판례일련번호", "")
                status = save(seq, fetch_body(oc, seq), issue)
                time.sleep(DELAY)
                print(f"{no}\t{seq}\t{h.get('선고일자', '')}\t{status}")
        except Exception as e:  # 한 건 실패가 전체를 멈추지 않게 한다
            problems.append(f"{no}: {e}")

    if problems:
        print("\n[확인 필요] 공보 페이지 '수집 메모'에 옮겨 적으세요.")
        for p in problems:
            print(" -", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
