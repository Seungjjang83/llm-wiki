import sys,re,xml.etree.ElementTree as ET
from pathlib import Path
nos=sys.argv[2:]; field=sys.argv[1]
for f in Path('raw/api').glob('*/*.xml'):
    d={x.tag:(x.text or '') for x in ET.parse(f).getroot()}
    if d.get('사건번호','').split(',')[0] in nos:
        print(d['사건번호'],'::',re.sub(r"\s+"," ",re.sub(r"<br\s*/?>"," ",d[field]))[:2500]);print()
