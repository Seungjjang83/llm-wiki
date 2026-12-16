"""
판례공보 호별 민사 수록 목록 확정 스크립트 (대법원 판례속보 '판례공보 요약본').

    python scripts/gazette_list.py index            # 요약본 게시물 목록 → raw/yoyak/index.json (호수·발행일·seqnum)
    python scripts/gazette_list.py issue 650 651    # 해당 호 요약본 원문을 raw/yoyak/{호}.txt로 저장하고 민사 목록 출력
    python scripts/gazette_list.py entry 650        # build_pages.py ISSUES에 붙일 한 줄 출력

- 호수 계산: 1996-01-01 = 제1호, 매월 1일·15일 발행(연 24호). 2024-01-01 = 제673호.
- 2019년경 이후 요약본은 게시글 본문 텍스트, 2004-02-15 ~ 2018년경은 첨부 HWP/HWPX/PDF다.
  첨부는 게시글에 걸린 직접 링크(www.scourt.go.kr/sjudge/…)가 있으면 그 링크로, 없고 download() 방식이면
  file.scourt.go.kr에서 받는다(이때는 그 도메인이 허용돼 있어야 한다).
  HWP는 pyhwp(hwp5html)로 텍스트를 뽑는다. hwp5txt는 표 안의 부 머리글(민사·일반행정 등)을 빠뜨려 쓰지 않는다.
- 2004-02-01 이전 호는 요약본이 없다. 다른 출처로 목록을 확정해야 한다(이 스크립트는 '요약본 없음'을 알린다).
- raw/yoyak/ 아래 파일은 원자료다. 이미 있으면 다시 받지 않는다.
- scourt 목록 페이지는 쿼리 순서에 따라 연결이 끊기는 일이 있어 pageIndex를 맨 앞에 둔다.
"""
import html, json, re, subprocess, sys, time, urllib.parse, urllib.request, zipfile, io
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "raw" / "yoyak"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
SITE = "https://www.scourt.go.kr"
CASE = r"\d{2,4}[가-힣]{1,3}\d+"
SECTIONS = r"민\s*사|가\s*사|특\s*별|일반\s*행정|행\s*정|세\s*무|조\s*세|특\s*허|형\s*사|군\s*사|헌\s*법"


def get(url, data=None, tries=4):
    """scourt는 urllib 연결을 자주 끊는다. curl(HTTP/1.1)로 받고 실패하면 몇 번 다시 시도한다."""
    for k in range(tries):
        cmd = ["curl", "-s", "--http1.1", "--max-time", "90", "-A", UA, "-H", "Accept-Language: ko-KR", "-f", url]
        if data is not None:
            cmd[1:1] = ["--data-binary", data.decode() if isinstance(data, bytes) else data]
        r = subprocess.run(cmd, capture_output=True)
        if r.returncode == 0 and r.stdout:
            return r.stdout
        time.sleep(3 * (k + 1))
    raise RuntimeError(f"받기 실패: {url}")


def dec(b):
    for enc in ("utf-8", "euc-kr", "cp949"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode("utf-8", "ignore")


def text_of(h):
    h = re.sub(r"(?is)<(script|style).*?</\1>", "", h)
    h = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>", "\n", h)
    return html.unescape(re.sub(r"<[^>]+>", "", h))


def issue_no(y, m, d):
    return (y - 1996) * 24 + (m - 1) * 2 + (1 if d < 15 else 2)


def issue_date(no):
    no -= 1
    y, r = divmod(no, 24)
    return f"{1996 + y}-{r // 2 + 1:02d}-{1 if r % 2 == 0 else 15:02d}"


def volume(no):
    y = 1996 + (no - 1) // 24
    return f"공{y}{'상' if ((no - 1) % 24) < 12 else '하'}"


def list_page(page):
    """목록 한 쪽. scourt가 같은 주소를 연달아 끊는 일이 있어 쿼리 모양을 바꿔 가며 받는다."""
    forms = [f"pageIndex={page}&gubun=4&type=1", f"pageIndex={page}&searchWord=&searchOption=&gubun=4&type=1",
             f"pageIndex={page}&type=1&gubun=4"]
    for f in forms:
        try:
            return dec(get(f"{SITE}/portal/news/NewsListAction.work?{f}", tries=2))
        except RuntimeError:
            time.sleep(5)
    return None


def cmd_index():
    """요약본 게시물 목록을 모은다. 기존 index.json에 더하고, 실패한 쪽은 다시 시도한다(여러 번 돌려도 된다)."""
    DIR.mkdir(parents=True, exist_ok=True)
    ip = DIR / "index.json"
    out = json.loads(ip.read_text(encoding="utf-8")) if ip.exists() else {}
    first = list_page(1)
    nums = [int(x) for x in re.findall(r"pageIndex=(\d+)", first or "")]
    last = max(nums) if nums else 1
    todo, failed = list(range(1, last + 1)), []
    for rnd in range(3):
        failed = []
        for page in todo:
            t = first if (page == 1 and first) else list_page(page)
            if t is None:
                failed.append(page); continue
            for m in re.finditer(r"seqnum=(\d+)[^>]*>\s*([^<]*?)\s*</a>", t):
                title = re.sub(r"\s+", " ", m.group(2)).strip()
                if "판례공보 요약본" not in title or "각급" in title:
                    continue
                dm = re.search(r"(\d{2,4})\.\s*(\d{1,2})\s*\.\s*(\d{1,2})", title)
                if not dm:
                    continue
                y = int(dm.group(1)); y = y + 2000 if y < 100 else y
                no = issue_no(y, int(dm.group(2)), int(dm.group(3)))
                out.setdefault(str(no), {"seqnum": int(m.group(1)), "title": title, "date": issue_date(no), "vol": volume(no)})
            ip.write_text(json.dumps(dict(sorted(out.items(), key=lambda x: int(x[0]))), ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(0.7)
        if not failed:
            break
        todo = failed
        time.sleep(20)
    ks = sorted(map(int, out))
    print(f"요약본 {len(out)}건: 제{ks[0]}호({issue_date(ks[0])}) ~ 제{ks[-1]}호({issue_date(ks[-1])})")
    miss = [k for k in range(ks[0], ks[-1] + 1) if k not in ks]
    if miss:
        print("중간에 빠진 호:", miss)
    if failed:
        print("받지 못한 목록 쪽(다시 실행하면 이어서 받음):", failed)


def attachment_text(view_html):
    files = re.findall(r"download\('([^']+)'\s*,\s*'([^']+)'\)", view_html)
    direct = [html.unescape(u) for u in re.findall(r'href="(https://www\.scourt\.go\.kr/sjudge/[^"]+)"', view_html)]
    files = [(u, u.rsplit("/", 1)[-1]) for u in dict.fromkeys(direct)] + files
    order = {".hwpx": 0, ".hwp": 1, ".pdf": 2}
    files.sort(key=lambda f: order.get(Path(f[1].lower()).suffix, 9))
    for stored, name in files:
        ext = Path(name.lower()).suffix
        if ext not in order:
            continue
        data = get(stored) if stored.startswith("https://") else get("https://file.scourt.go.kr//AttachDownload",
                   urllib.parse.urlencode({"file": stored, "path": "001", "downFile": name}).encode())
        if ext == ".hwpx":
            z = zipfile.ZipFile(io.BytesIO(data))
            xs = sorted(n for n in z.namelist() if re.match(r"Contents/section\d+\.xml", n))
            return "\n".join(text_of(re.sub(r"</hp:p>", "\n", z.read(n).decode("utf-8"))) for n in xs), name
        tmp = Path("/tmp") / ("yoyak" + ext)
        tmp.write_bytes(data)
        if ext == ".hwp":
            out = tmp.with_suffix(".html")
            out.unlink(missing_ok=True)
            subprocess.run(["hwp5html", "--html", "--output", str(out), str(tmp)], capture_output=True)
            if out.exists() and out.stat().st_size:
                h = re.sub(r"(?is)<head.*?</head>", "", out.read_text(encoding="utf-8"))
                return text_of(re.sub(r"[\r\n]+", " ", h)), name
        if ext == ".pdf":
            r = subprocess.run(["pdftotext", "-layout", str(tmp), "-"], capture_output=True, text=True)
            if r.returncode == 0:
                return r.stdout, name
    return None, None


def raw_text(no):
    p = DIR / f"{no}.txt"
    if p.exists():
        return p.read_text(encoding="utf-8")
    idx = json.loads((DIR / "index.json").read_text(encoding="utf-8"))
    ent = idx.get(str(no))
    if not ent:
        raise SystemExit(f"제{no}호({issue_date(no)}): 판례속보 요약본 없음. 다른 출처로 목록을 확정해야 함.")
    url = f"{SITE}/portal/news/NewsViewAction.work?seqnum={ent['seqnum']}&gubun=4&type=1"
    h = dec(get(url))
    t = text_of(h)
    src = url
    if not re.search(r"[\[【]\s*민\s*사\s*[\]】]", t):
        at, name = attachment_text(h)
        if not at:
            raise SystemExit(f"제{no}호: 본문에 민사 목록이 없고 첨부에서도 텍스트를 뽑지 못함({url})")
        t, src = at, f"{url} 첨부 {name}"
    t = f"# 출처: {src}\n# 수집: {time.strftime('%Y-%m-%d')}\n\n" + t
    DIR.mkdir(parents=True, exist_ok=True)
    p.write_text(t, encoding="utf-8")
    return t


def civil(no):
    t = raw_text(no)
    m = re.search(r"(?m)^\s*[\[【〔<]?\s*민\s*사\s*[\]】〕>]?\s*$", t)
    if not m:
        raise SystemExit(f"제{no}호: 민사 머리글을 찾지 못함. raw/yoyak/{no}.txt를 직접 확인할 것")
    rest = t[m.end():]
    e = re.search(rf"(?m)^\s*[\[【〔<]?\s*(?:{SECTIONS})\s*[\]】〕>]?\s*$", rest)
    sec = rest[: e.start()] if e else rest
    items = []
    lines = [l.strip() for l in sec.splitlines() if l.strip()]
    for i, l in enumerate(lines):
        cm = re.search(rf"(?:선고|자)\s*({CASE})((?:\s*,\s*\d+)*)", l)
        if not cm:
            continue
        pg = re.search(r"[〕\]]\s*(\d{1,4})\s*$", l) or re.search(r"\s(\d{1,4})\s*$", l)
        if not pg and i + 1 < len(lines) and re.fullmatch(r"\d{1,4}", lines[i + 1]):
            pg = re.match(r"(\d+)", lines[i + 1])
        merged = re.findall(r"\d+", cm.group(2) or "")
        items.append((cm.group(1), int(pg.group(1)) if pg else None, merged))
    return items


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__); return
    if a[0] == "index":
        cmd_index()
    elif a[0] == "issue":
        for no in map(int, a[1:]):
            it = civil(no)
            print(f"{no}|{issue_date(no)}|" + " ".join(f"{c}:{p if p is not None else '?'}" + (f"(+{','.join(m)})" if m else "") for c, p, m in it))
    elif a[0] == "entry":
        for no in map(int, a[1:]):
            it = civil(no)
            body = ", ".join(f'("{c}", {p})' for c, p, _ in it)
            print(f'    "{no}": dict(date="{issue_date(no)}", vol="{volume(no)}", items=[{body}]),')


if __name__ == "__main__":
    main()
