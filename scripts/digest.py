import sys,re,xml.etree.ElementTree as ET
from pathlib import Path
def c(s): return re.sub(r"\s+"," ",re.sub(r"<br\s*/?>"," ",s or "")).strip()
def items(s,n,tail=170):
    out=[]
    for p in re.split(r"(?=\[\d+\] )",c(s)):
        if not p: continue
        if "사안에서" in p and len(p)>n: p=p[:70]+" … "+p[-tail:]
        out.append(p[:n]+("…" if len(p)>n else ""))
    return " ".join(out)
for iss in sys.argv[1:]:
  for f in sorted(Path(f'raw/api/{iss}').glob('*.xml')):
    d={x.tag:(x.text or '') for x in ET.parse(f).getroot()}
    body=c(d['판례내용'])
    ju=re.search(r"【주\s*문】(.*?)【이\s*유】",body); wo=re.search(r"【원심(?:판결|결정)】([^【]*)",body)
    i=body.find('【이 유】')
    print(f"=== {iss} {d['사건번호']} | {d['사건명'][:30]} | {d['선고일자']} | {d['판결유형']}")
    print("주문:",c(ju.group(1))[:110] if ju else '', "| 원심:", c(wo.group(1))[:40] if wo else '')
    print("[판시]",items(d['판시사항'],380,200))
    print("[요지]",items(d['판결요지'],260,110))
    print("[조문]",c(d['참조조문'])[:160])
