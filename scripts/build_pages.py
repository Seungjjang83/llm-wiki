"""raw/api XML + data_*.py로 판례·법리·조문·스텁·공보·index 페이지를 만든다.
원문 섹션은 XML에서 그대로 옮기고, 허용된 표시 변환(CLAUDE.md 5.1)만 한다.
2023다311160(시험 수집)은 손으로 쓴 페이지를 유지하고, 조문·스텁 연결에만 쓴다.
"""
import importlib
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

RAW = ROOT / "raw" / "api"
WIKI = ROOT / "wiki"
TODAY = "2026-11-07"
DATA_MODULES = sorted(p.stem for p in (ROOT / "scripts").glob("data_*.py"))   # 호별 정리 데이터 자동 인식

# 공보 호 정보와 수록 판례(요약본 목차 순서, 면). 출처: 대법원 판례속보 '판례공보 요약본'
ISSUES = {
    # 2024년 공보(제673~696호). 목록·면수: 판례속보 '판례공보 요약본'(seqnum 9644~10196)
    "673": dict(date="2024-01-01", vol="공2024상", items=[("2023그591", 1), ("2023마7064", 4), ("2018다288662", 6), ("2023다256577", 12), ("2023다257600", 15), ("2023마6427", 17), ("2023마6582", 20), ("2018다283049", 23), ("2020다292671", 28), ("2022다231403", 31), ("2022다265994", 33), ("2023다253790", 40), ("2023다266390", 43)]),
    "674": dict(date="2024-01-15", vol="공2024상", items=[("2019다203286", 85), ("2019다224238", 90), ("2022다280283", 97), ("2023다229827", 101), ("2023다259743", 104), ("2020다225138", 108), ("2022다279795", 110), ("2023다246600", 114), ("2023다269139", 117), ("2023다273206", 121)]),
    "675": dict(date="2024-02-01", vol="공2024상", items=[("2022다208649", 175), ("2022다210093", 179), ("2023다226866", 182), ("2023다248903", 185), ("2023다270047", 189), ("2023마6934", 192), ("2017다249929", 196), ("2018다303653", 204), ("2023다221144", 208), ("2023다265731", 213), ("2023다275424", 218), ("2023마6918", 222)]),
    "676": dict(date="2024-02-15", vol="공2024상", items=[("2019다300866", 267), ("2022다209079", 270), ("2022마5373", 274), ("2023다268686", 278), ("2023다278829", 282)]),
    "677": dict(date="2024-03-01", vol="공2024상", items=[("2021다169", 331), ("2022다256624", 338), ("2022다284513", 341), ("2022다285097", 345), ("2022다286335", 349), ("2022다291313", 351), ("2023다225580", 354), ("2023다237460", 360), ("2023다244499", 364), ("2023다252162", 366), ("2023다263537", 370), ("2023다258672", 373), ("2023마7122", 375)]),
    "678": dict(date="2024-03-15", vol="공2024상", items=[("2020다206472", 455), ("2022다215784", 460), ("2022다229615", 464), ("2023다275998", 466), ("2023다283913", 469), ("2023마7238", 475)]),
    "679": dict(date="2024-04-01", vol="공2024상", items=[("2021다206356", 500), ("2023다259262", 504), ("2019다208724", 507), ("2019다238640", 514), ("2019다272404", 518), ("2023다272883", 521), ("2023다295442", 528), ("2023마7226", 534)]),
    "680": dict(date="2024-04-15", vol="공2024상", items=[("2023다280778", 553), ("2023다289720", 557), ("2023다294470", 561), ("2023다294791", 564), ("2023다295213", 568)]),
    "681": dict(date="2024-05-01", vol="공2024상", items=[("2020다290569", 618), ("2021다224408", 625), ("2021다262189", 630), ("2021다309927", 636), ("2023다240879", 640), ("2023다288772", 645), ("2023다290485", 648), ("2023다301682", 652), ("2023다301712", 655), ("2023마6044", 660)]),
    "682": dict(date="2024-05-15", vol="공2024상", items=[("2019다253700", 709), ("2023다252209", 717), ("2023다265700", 719), ("2023다308911", 721), ("2022다239131", 724), ("2023다298670", 727)]),
    "683": dict(date="2024-06-01", vol="공2024상", items=[("2023마7896", 759), ("2023다300559", 764), ("2023다309020", 765), ("2023다313241", 769), ("2023다315155", 772), ("2022다307294", 776)]),
    "684": dict(date="2024-06-15", vol="공2024상", items=[("2024마5007", 831), ("2019다261558", 834), ("2020다271650", 838), ("2022다254024", 841), ("2023다300146", 842), ("2023다310471", 846), ("2023마8009", 850), ("2023그887", 852)]),
    "685": dict(date="2024-07-01", vol="공2024하", items=[("2020다202616", 869), ("2020다250561", 874), ("2021다270654", 880), ("2021다297352", 885), ("2021다297529", 888), ("2022다290648", 893), ("2023다256294", 896), ("2023다290492", 901), ("2023다311665", 905), ("2024마5321", 912), ("2018다262103", 915), ("2023다308270", 918)]),
    "686": dict(date="2024-07-15", vol="공2024하", items=[("2019다47387", 971), ("2022다224290", 977), ("2022다290914", 984), ("2023다279402", 986), ("2023다313968", 992), ("2023마6319", 997), ("2024다208315", 1004), ("2024마5324", 1006)]),
    "687": dict(date="2024-08-01", vol="공2024하", items=[("2024마5496", 1069), ("2018다261322", 1071), ("2020다258893", 1077), ("2023다304568", 1080), ("2024다210783", 1084), ("2024다213157", 1088), ("2024다215542", 1091), ("2024다231391", 1097), ("2020다291531", 1099), ("2021다299594", 1104)]),
    "688": dict(date="2024-08-15", vol="공2024하", items=[("2021다261704", 1153), ("2022다302022", 1158), ("2023다254984", 1162), ("2023다275530", 1164), ("2023다302920", 1169), ("2023다307024", 1172), ("2024다216187", 1176), ("2024다219766", 1180), ("2024마5813", 1184), ("2024마5904", 1186)]),
    "689": dict(date="2024-09-01", vol="공2024하", items=[("2021다216872", 1229), ("2021다272001", 1234), ("2021다274069", 1240), ("2021다305437", 1245), ("2021다308900", 1248), ("2022다252936", 1251), ("2023다216302", 1254), ("2023다217312", 1258), ("2023다301941", 1261), ("2023다314022", 1264), ("2024그613", 1267), ("2024다209769", 1269), ("2024다211762", 1274), ("2024다214396", 1279), ("2024다222861", 1290), ("2024다223949", 1291)]),
    "690": dict(date="2024-09-15", vol="공2024하", items=[("2019다256501", 1435), ("2020다273403", 1442), ("2020다287921", 1444), ("2021다239905", 1446), ("2021다246545", 1449), ("2021다269418", 1452), ("2022다204333", 1463), ("2022다233874", 1468), ("2023다223744", 1471), ("2023다316790", 1476), ("2024다211908", 1479), ("2024다229343", 1483), ("2024다230251", 1487), ("2024다236211", 1490)]),
    "691": dict(date="2024-10-01", vol="공2024하", items=[("2023다266420", 1559), ("2023다318857", 1561), ("2024다204696", 1567), ("2024다206760", 1570), ("2024다227699", 1574)]),
    "692": dict(date="2024-10-15", vol="공2024하", items=[("2024마6239", 1593), ("2024마6339", 1596), ("2024마6102", 1598)]),
    "693": dict(date="2024-11-01", vol="공2024하", items=[("2022다294084", 1617), ("2024다239364", 1623), ("2024다250873", 1626), ("2020다245552", 1629), ("2024다234239", 1632), ("2024다256116", 1637)]),
    "694": dict(date="2024-11-15", vol="공2024하", items=[("2020다267491", 1695), ("2023다287861", 1699), ("2024다224645", 1701), ("2024다249729", 1708)]),
    "695": dict(date="2024-12-01", vol="공2024하", items=[("2021다304779", 1739), ("2022다217056", 1742), ("2022다251650", 1747), ("2023다210991", 1752), ("2023다236337", 1757), ("2024다241510", 1759), ("2024다254820", 1764), ("2024다257362", 1766), ("2024다258921", 1773)]),
    "696": dict(date="2024-12-15", vol="공2024하", items=[("2020다273007", 1809), ("2022다243550", 1815), ("2023다206138", 1821), ("2023다280358", 1828), ("2024다232066", 1838), ("2024다233212", 1846), ("2024다252305", 1848), ("2022다250626", 1851), ("2023다240916", 1854), ("2023다310198", 1858), ("2024다202317", 1864), ("2024다232523", 1867), ("2024다255328", 1871), ("2024다257812", 1874)]),
    "697": dict(date="2025-01-01", vol="공2025상", items=[
        ("2024카기172", 1), ("2019다292750", 3), ("2021다215060", 11), ("2021다220062", 13),
        ("2022다281378", 20), ("2023다272289", 25), ("2023다311160", 29), ("2024다238392", 32),
        ("2024다251470", 36), ("2024다251876", 42), ("2024다254523", 47), ("2024다267871", 50),
        ("2024다268997", 53), ("2024마7117", 55), ("2021다220864", 57), ("2021다278931", 61),
        ("2024다263091", 65)]),
    "698": dict(date="2025-01-15", vol="공2025상", items=[
        ("2021다255853", 113), ("2021다308030", 120), ("2022다238633", 125), ("2023다245287", 130),
        ("2023마6248", 131), ("2024다271825", 142)]),
    "699": dict(date="2025-02-01", vol="공2025상", items=[
        ("2021다300173", 201), ("2022다200317", 207), ("2022다274028", 214), ("2023다266031", 221),
        ("2024다232721", 224), ("2024다260405", 229), ("2024다261989", 231), ("2024다267994", 233),
        ("2024다273869", 237), ("2019다255416", 239), ("2020다247190", 267), ("2022다289051", 280),
        ("2023다302838", 307)]),
    "700": dict(date="2025-02-15", vol="공2025상", items=[
        ("2020다275744", 363), ("2023다205487", 366), ("2024다274398", 370), ("2024마6760", 375),
        ("2020다300299", 381), ("2023다200314", 387), ("2024다250286", 392), ("2024마6789", 398)]),
    # 703호부터는 판례속보 요약본 목차에 면수가 없다(None = 면수 미확인)
    "701": dict(date="2025-03-01", vol="공2025상", items=[("2023다209403", 451), ("2024다272941", 454)]),
    "702": dict(date="2025-03-15", vol="공2025상", items=[("2019다204876", 485), ("2023다300436", 493), ("2024다243172", 499), ("2024다277885", 504)]),
    "703": dict(date="2025-04-01", vol="공2025상", items=[("2020다258657", None), ("2021다245542", None), ("2022다233164", None), ("2024다249040", None), ("2024마7294", None)]),
    "704": dict(date="2025-04-15", vol="공2025상", items=[("2023다287168", None), ("2023다237514", None), ("2022다282746", None), ("2022다306048", None), ("2023다233895", None)]),
    "705": dict(date="2025-05-01", vol="공2025상", items=[("2023다250746", None), ("2024다215375", None), ("2024다238217", None), ("2024다310102", None), ("2024다315046", None)]),
    "706": dict(date="2025-05-15", vol="공2025상", items=[("2021다242185", None), ("2021다245528", None), ("2023다283401", None), ("2024다291102", None), ("2024다302217", None), ("2024다306691", None)]),
    "707": dict(date="2025-06-01", vol="공2025상", items=[("2021다273592", None), ("2022다288836", None), ("2023다245058", None), ("2024다262197", None), ("2024다312566", None), ("2024다326398", None)]),
    "708": dict(date="2025-06-15", vol="공2025상", items=[("2024다221455", None), ("2024다248290", None), ("2024다295852", None), ("2024다295876", None), ("2024다293580", None)]),
    "709": dict(date="2025-07-01", vol="공2025하", items=[("2020다296604", None), ("2022다235009", None), ("2022다246146", None), ("2022다256327", None), ("2022다268016", None), ("2023다306014", None), ("2024다310980", None), ("2024다317332", None), ("2024다317783", None), ("2025다202598", None), ("2025다202970", None)]),
    "710": dict(date="2025-07-15", vol="공2025하", items=[("2025그514", None), ("2022다220014", None), ("2023다240466", None), ("2024다294705", None)]),
    "711": dict(date="2025-08-01", vol="공2025하", items=[("2023다232526", None), ("2024다202652", None), ("2024다296763", None), ("2020다219577", None), ("2024다216743", None), ("2021다256696", None), ("2022다247378", None), ("2022다279788", None), ("2024다288915", None), ("2024다315527", None), ("2024마8320", None), ("2025그523", None), ("2025다209645", None)]),
    "712": dict(date="2025-08-15", vol="공2025하", items=[("2022다242649", None), ("2023다297141", None), ("2024다243592", None), ("2024다326541", None), ("2025다205399", None), ("2025다209673", None), ("2025다209893", None)]),
    "713": dict(date="2025-09-01", vol="공2025하", items=[("2021다220741", None), ("2023다251718", None), ("2023다299635", None), ("2025다200813", None), ("2025다209384", None), ("2025다210042", None), ("2025마5442", None), ("2022다277188", None), ("2024다293313", None), ("2024다308079", None), ("2025다211133", None)]),
    "714": dict(date="2025-09-15", vol="공2025하", items=[("2021다308108", None), ("2023다318420", None), ("2024다209783", None), ("2024다282498", None), ("2022다257238", None), ("2022다311736", None), ("2024다210554", None), ("2025다210676", None), ("2021마6542", None), ("2023다240299", None)]),
    "715": dict(date="2025-10-01", vol="공2025하", items=[("2021다220628", None), ("2022다291153", None), ("2023다216777", None), ("2023다271033", None), ("2023다294180", None), ("2023다316363", None), ("2024다236754", None), ("2024다242223", None), ("2024다270860", None), ("2024다289680", None), ("2024다292679", None), ("2024다305384", None), ("2025다209932", None), ("2025다212297", None)]),
    "716": dict(date="2025-10-15", vol="공2025하", items=[("2021다239134", None), ("2022다284520", None), ("2025다211104", None), ("2025다211932", None), ("2025다212812", None)]),
    "717": dict(date="2025-11-01", vol="공2025하", items=[("2022다283633", None), ("2024다284418", None), ("2025다211120", None), ("2025다212338", None), ("2023다221885", None)]),
    "718": dict(date="2025-11-15", vol="공2025하", items=[("2024다207923", None), ("2024다254387", None), ("2025다212005", None), ("2025다212464", None), ("2025다212804", None), ("2025다213846", None), ("2022다276369", None), ("2024다321232", None), ("2025마6304", None)]),
    "719": dict(date="2025-12-01", vol="공2025하", items=[("2019다236385", None), ("2020다225848", None), ("2022다212044", None), ("2022다225897", None), ("2023다226170", None), ("2024다215955", None), ("2024다221042", None), ("2025다204730", None), ("2025다211105", None), ("2025다212847", None), ("2025다213056", None)]),
    "720": dict(date="2025-12-15", vol="공2025하", items=[("2021다252977", None), ("2021다225074", None), ("2025다212444", None)]),
    "721": dict(date="2026-01-01", vol="공2026상", items=[("2024다272835", None), ("2022다240681", None), ("2024다293016", None), ("2024다298448", None), ("2025다211111", None)]),
    "722": dict(date="2026-01-15", vol="공2026상", items=[("2024다286933", None), ("2025마7333", None), ("2023다209984", None), ("2024다305605", None), ("2024다324200", None), ("2025다209941", None), ("2025다210104", None), ("2025다211190", None), ("2022다299829", None), ("2023다271798", None), ("2023다306885", None), ("2023다311184", None), ("2024다228630", None), ("2024다283668", None), ("2024다305087", None), ("2025다211379", None), ("2025다213134", None)]),
    "723": dict(date="2026-02-01", vol="공2026상", items=[("2021다248190", None), ("2023다239756", None), ("2023다261302", None), ("2025다211430", None), ("2025다212863", None), ("2025다214605", None), ("2025다216025", None)]),
    "724": dict(date="2026-02-15", vol="공2026상", items=[("2025다216444", None)]),
    "725": dict(date="2026-03-01", vol="공2026상", items=[("2022다233713", None), ("2025다209990", None), ("2025다210092", None), ("2025다211003", None), ("2025다211537", None), ("2025다213466", None), ("2025다213608", None), ("2025마7576", None), ("2024다275070", None), ("2024다294033", None)]),
    "726": dict(date="2026-03-15", vol="공2026상", items=[("2022다214040", None), ("2023다285162", None), ("2021다248299", None), ("2022다255454", None), ("2022다287284", None), ("2023다316387", None), ("2024다203655", None), ("2024다236327", None), ("2024다292464", None), ("2025다217179", None), ("2025다218322", None)]),
    "727": dict(date="2026-04-01", vol="공2026상", items=[("2022다284711", None), ("2023다249449", None), ("2023다285438", None), ("2024다229053", None), ("2024다295135", None), ("2025다212052", None), ("2025다217253", None)]),
    "728": dict(date="2026-04-15", vol="공2026상", items=[("2023다280945", None), ("2024다228661", None), ("2024다311181", None), ("2025다210305", None), ("2025다213795", None), ("2025다213906", None), ("2025다215212", None), ("2025다215255", None), ("2025다218465", None), ("2025마8671", None), ("2025마9010", None)]),
    "729": dict(date="2026-05-01", vol="공2026상", items=[("2020다288436", None), ("2023다255130", None), ("2024다297254", None), ("2025다207326", None), ("2025다214123", None), ("2025다217707", None), ("2025다217883", None)]),
    "730": dict(date="2026-05-15", vol="공2026상", items=[("2023다267355", None), ("2024다221141", None), ("2024다309430", None), ("2025다211789", None), ("2025다214169", None), ("2025다218671", None), ("2025다219495", None), ("2025다219649", None), ("2025다219931", None), ("2025마6793", None)]),
    "731": dict(date="2026-06-01", vol="공2026상", items=[("2023다307116", None), ("2024다324972", None), ("2025다210218", None), ("2025다211106", None), ("2024그834", None), ("2025마9429", None), ("2022다225606", None), ("2025다220034", None), ("2025다220126", None), ("2025다220131", None), ("2025마8934", None)]),
    "732": dict(date="2026-06-15", vol="공2026상", items=[("2023다216388", None), ("2023다295978", None), ("2024다222212", None), ("2025다210837", None), ("2025다213488", None), ("2025다217580", None), ("2025다219757", None), ("2025다220178", None), ("2025다220458", None)]),
    "733": dict(date="2026-07-01", vol="공2026하", items=[("2024다321829", None), ("2025다220329", None), ("2025다220617", None), ("2025다220651", None), ("2025다220761", None), ("2026다200201", None), ("2024마6174", None), ("2025그1024", None), ("2023다228244", None), ("2025다202901", None), ("2025다211405", None), ("2025다220815", None), ("2026다200867", None)]),
"734": dict(date="2026-07-15", vol="공2026하", items=[("2023다287663", None), ("2025다210073", None), ("2018다296229", None), ("2024다208261", None), ("2025다219520", None), ("2026다200365", None)]),
"735": dict(date="2026-08-01", vol="공2026하", items=[("2026다201517", None), ("2025다221009", None), ("2025마7365", None), ("2024그775", None)]),
"736": dict(date="2026-08-15", vol="공2026하", items=[("2024다260146", None), ("2024다320215", None), ("2025다219742", None), ("2026다201978", None), ("2025다215010", None), ("2025다219693", None), ("2025다220404", None), ("2026다200335", None), ("2026다201494", None), ("2026다201948", None)]),
"737": dict(date="2026-09-01", vol="공2026하", items=[("2023다290355", None), ("2025다215725", None)]),
"738": dict(date="2026-09-15", vol="공2026하", items=[("2023다217428", None), ("2025다212617", None), ("2026다201325", None), ("2026다201337", None), ("2026다202091", None), ("2026다202468", None), ("2026다202519", None), ("2026다202526", None)]),
"739": dict(date="2026-10-01", vol="공2026하", items=[("2023다282927", None), ("2025다212067", None), ("2026다200535", None), ("2026다202594", None), ("2026다202857", None), ("2026다203274", None), ("2026마6750", None)]),
"740": dict(date="2026-10-15", vol="공2026하", items=[("2024다208865", None), ("2025다217842", None), ("2025다218240", None), ("2026다200569", None), ("2026다201223", None), ("2026다202155", None), ("2026다202771", None), ("2025마7481", None)]),
"741": dict(date="2026-11-01", vol="공2026하", items=[("2026다203412", None), ("2022다203507", None), ("2024다206043", None), ("2024다297384", None), ("2024다322068", None), ("2025다212572", None), ("2026다202915", None)]),
}
CASE_ISSUE = {no: (iss, page) for iss, v in ISSUES.items() for no, page in v["items"]}


def issue_page(iss):
    return f"{ISSUES[iss]['date']}_제{iss}호"


LAW_ABBR = {
    "민법": "민법", "민사소송법": "민사소송법", "민사집행법": "민사집행법", "상법": "상법",
    "부동산등기법": "부동산등기법", "헌법": "헌법", "광업법": "광업법",
    "공익사업을 위한 토지 등의 취득 및 보상에 관한 법률": "토지보상법",
    "부정경쟁방지 및 영업비밀보호에 관한 법률": "부정경쟁방지법",
    "국민건강보험법": "국민건강보험법", "자동차손해배상 보장법": "자동차손배법",
    "자본시장과 금융투자업에 관한 법률": "자본시장법",
    "관광진흥법": "관광진흥법", "관광진흥법 시행령": "관광진흥법 시행령",
    "이자제한법": "이자제한법", "근로기준법": "근로기준법", "근로기준법 시행령": "근로기준법 시행령",
    "주택법": "주택법", "주택법 시행령": "주택법 시행령",
    "민사소송 등 인지법": "민사소송 등 인지법", "민사소송 등 인지규칙": "민사소송 등 인지규칙",
    "사립학교교직원 연금법": "사학연금법", "공무원연금법": "공무원연금법", "공무원 재해보상법": "공무원재해보상법",
    "약관의 규제에 관한 법률": "약관법", "중재법": "중재법",
    "외국 중재판정의 승인 및 집행에 관한 협약": "뉴욕협약",
    "금융소비자 보호에 관한 법률": "금융소비자보호법", "보험업법": "보험업법",
    "공공주택 특별법": "공공주택특별법", "국토의 계획 및 이용에 관한 법률": "국토계획법",
    "채무자 회생 및 파산에 관한 법률": "채무자회생법",
    "도시 및 주거환경정비법": "도시정비법", "도시 및 주거환경정비법 시행령": "도시정비법 시행령",
    "친일반민족행위자 재산의 국가귀속에 관한 특별법": "친일재산귀속법",
    "일제강점하 반민족행위 진상규명에 관한 특별법": "반민족행위진상규명법",
    "행정소송법": "행정소송법", "국가배상법": "국가배상법",
    "장애인·노인·임산부 등의 편의증진 보장에 관한 법률": "장애인등편의증진법",
    "장애인·노인·임산부 등의 편의증진 보장에 관한 법률 시행령": "장애인등편의증진법 시행령",
    "장애인차별금지 및 권리구제 등에 관한 법률": "장애인차별금지법",
    "장애인차별금지 및 권리구제 등에 관한 법률 시행령": "장애인차별금지법 시행령",
    "장애인의 권리에 관한 협약": "장애인권리협약",
    "국민건강보험 요양급여의 기준에 관한 규칙": "요양급여규칙",
    "노동조합 및 노동관계조정법": "노동조합법",
    "최저임금법": "최저임금법", "최저임금법 시행령": "최저임금법 시행령", "최저임금법 시행규칙": "최저임금법 시행규칙",
    "신탁법": "신탁법", "파견근로자 보호 등에 관한 법률": "파견법", "소송촉진 등에 관한 특례법": "소송촉진법",
    "회사정리법": "회사정리법",
    "가등기담보 등에 관한 법률": "가등기담보법", "부동산 실권리자명의 등기에 관한 법률": "부동산실명법",
    "집합건물의 소유 및 관리에 관한 법률": "집합건물법",
    "자본시장과 금융투자업에 관한 법률 시행령": "자본시장법 시행령",
    "금융소비자 보호에 관한 법률 시행령": "금융소비자보호법 시행령",
    "공공주택 특별법 시행령": "공공주택특별법 시행령", "공공주택 특별법 시행규칙": "공공주택특별법 시행규칙",
    "자동차손해배상 보장법 시행령": "자동차손배법 시행령", "자동차손해배상 보장법 시행규칙": "자동차손배법 시행규칙",
    "주택공급에 관한 규칙": "주택공급규칙",
    "재난 및 안전관리 기본법": "재난안전법", "재난 및 안전관리 기본법 시행령": "재난안전법 시행령",
}
OLD_LAW_NOTE = {"자본시장법": "구 자본시장법(2013. 5. 28. 법률 제11845호로 개정되기 전의 것)",
                "중재법": "일부 판례는 구 중재법(2016. 5. 29. 법률 제14176호로 개정되기 전의 것)"}
EXTRA_311160 = {"[1]": "주위토지통행권 확인청구의 일부 인용", "[2]": "주위토지통행권 확인청구와 법원의 석명의무"}

CASES, DOCTRINES, EXTENDS, OVERRIDES = {}, {}, [], []
for m in DATA_MODULES:
    mod = importlib.import_module(m)
    CASES.update(mod.CASES)
    DOCTRINES.update({k: v for k, v in mod.DOCTRINES.items() if v is not None})
    EXTENDS.append(getattr(mod, "EXTEND", {}))
    OVERRIDES.append(getattr(mod, "OVERRIDE", {}))
for ext in EXTENDS:      # 뒤 호의 판례로 기존 법리 페이지를 보완
    for k, add in ext.items():
        for f, v in add.items():
            DOCTRINES[k].setdefault(f, [])
            DOCTRINES[k][f] = DOCTRINES[k][f] + v
for ov in OVERRIDES:     # 판례 변경 등으로 기존 법리의 특정 키를 대체
    for k, rep in ov.items():
        DOCTRINES[k].update(rep)
CHANGED_BY = {old: new for new, c in CASES.items() for old in c.get("변경", [])}


def clean(s, split_slash=False):
    s = re.sub(r"<br\s*/?>", "\n", s or "")
    if split_slash:
        s = s.replace(" / ", "\n")
    return "\n".join(l.strip() for l in s.split("\n") if l.strip())


def iso(d):
    d = d.replace(".", "").strip()
    return f"{d[:4]}-{d[4:6]}-{d[6:8]}"


def first_no(no):
    parts = [p.strip() for p in no.split(",")]
    m = re.match(r"(\d{2,4}[가-힣]{1,3})(\d+)", parts[0])
    prefix = m.group(1)
    return parts[0], [p if not p.isdigit() else prefix + p for p in parts[1:]]


def load():
    out = {}
    for f in sorted(RAW.glob("*/*.xml")):   # raw/api/{호}/{판례정보일련번호}.xml
        r = ET.parse(f).getroot()
        d = {c.tag: (c.text or "") for c in r}
        main, merged = first_no(d["사건번호"])
        if main not in CASES and main != "2023다311160":
            continue   # 원문은 받았으나 정리 데이터(data_{호}.py)가 아직 없는 판례: 공보 페이지에서 미완료로 남는다
        d["main"], d["merged"], d["seq"] = main, merged, f.stem
        d["src"] = f.relative_to(ROOT).as_posix()
        body = re.sub(r"<br\s*/?>", "\n", d["판례내용"])
        m = re.search(r"【원심(?:판결|결정)】\s*([^\n【]+)", body)
        d["원심"] = m.group(1).strip() if m else ""
        d["전원합의체"] = "대법원장" in body[-400:] or "전원합의체" in d["판결유형"]
        d["판결유형"] = d["판결유형"].replace("전원합의체", "").strip()   # API가 '전원합의체 판결'로 줄 때가 있다
        out[main] = d
    return out


def split_items(text):
    t = clean(text, split_slash=True)
    items = {}
    for line in t.split("\n"):
        m = re.match(r"^(\[\d+\])\s*(.*)$", line)
        if m:
            items[m.group(1)] = (items.get(m.group(1), "") + " " + m.group(2)).strip()
        elif line:
            items[""] = (items.get("", "") + " " + line).strip()
    return items


def parse_articles(s):
    s = re.sub(r"\[[^\]]*\]", "", s)
    s = re.sub(r"\([^)]*개정되기 전의 것\)", "", s)
    s = re.sub(r"\(현행[^)]*\)", "", s)
    s = re.sub(r"\([^)]*(?:폐지|참조|시행된 것|전부 개정된 것)\)", "", s)
    law, res = None, []
    for t in [t.strip() for t in s.split(",")]:
        m = re.match(r"^(?:구\s+)?(.*?)\s*(제\d+조(?:의\d+)?)", t)
        if not m:
            continue
        name = m.group(1).strip()
        if "부칙" in name:
            continue   # 부칙 조문은 조문 페이지를 만들지 않는다
        if name:
            law = LAW_ABBR.get(name, name)
        if law and (law, m.group(2)) not in res:
            res.append((law, m.group(2)))
    return res


CITE_RE = re.compile(
    r"대법원\s+(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.\s*(?:선고|자)\s+"
    r"(\d{2,4}[가-힣]{1,3}\d+(?:,\s*\d+)*)\s*(전원합의체\s*)?(판결|결정)(?:\((공[^)]*)\))?(\(변경\))?")


def parse_cites(s):
    out = []
    for m in CITE_RE.finditer(s):
        main, merged = first_no(m.group(4))
        out.append(dict(no=main, merged=merged, date=f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}",
                        enbanc=bool(m.group(5)), kind=m.group(6), gongbo=m.group(7) or "", changed=bool(m.group(8))))
    return out


def link_list(xs):
    return " · ".join(lk(x) for x in xs)


def lk(x):
    """위키 링크. 조문은 Obsidian에서 풀리도록 경로형 [[조문/법령/제N조|법령 제N조]]로 쓴다."""
    m = re.match(r"^(.+) (제\d+조(?:의\d+)?)$", x)
    if m and (WIKI / "조문" / m.group(1)).is_dir():
        return f"[[조문/{m.group(1)}/{m.group(2)}|{x}]]"
    return f"[[{x}]]"


def conclusion(d, override=None):
    if override:
        return override
    ju = re.search(r"【주\s*문】(.*?)【이\s*유】", re.sub(r"<br\s*/?>", " ", d["판례내용"]), re.S)
    t = ju.group(1) if ju else ""
    if "파기" in t and "환송" in t:
        return "일부 파기환송" if ("기각" in t or "중" in t.split("파기")[0]) else "파기환송"
    if "파기" in t:
        return "일부 파기자판" if ("기각" in t.split("파기", 1)[1][:0] or "상고" in t.split("파기", 1)[1] or "중" in t.split("파기")[0]) else "파기자판"
    if "기각" in t:
        return "상고기각" if d["판결유형"] == "판결" else "재항고기각"
    return ""


def doctrine_path(name):
    return WIKI / "법리" / DOCTRINES[name]["분야"] / f"{name}.md"


def fm(d):
    lines = ["---"]
    for k, v in d.items():
        if isinstance(v, list):
            if v:
                lines.append(f"{k}:")
                lines += [f'  - "{x}"' for x in v]
            else:
                lines.append(f"{k}: []")
        else:
            lines.append(f"{k}: {v}")
    lines.append("---")
    return "\n".join(lines)


def gongbo_str(no):
    if no in CASE_ISSUE:
        iss, page = CASE_ISSUE[no]
        return (f"{ISSUES[iss]['vol']}, {page}" if page else ISSUES[iss]["vol"]), iss
    return "", ""


# ---------- 판례 페이지 ----------
def build_case(no, d, cites_by_item, arts_by_item, referrers=()):
    c = CASES[no]
    concl = conclusion(d, c.get("결론"))
    enbanc = d["전원합의체"] or c.get("재판부") == "전원합의체"
    doctrines = []
    for _, _, _, dn in c["쟁점"]:
        if dn not in doctrines:
            doctrines.append(dn)
    arts = []
    for lst in arts_by_item.values():
        for a in lst:
            k = f"{a[0]} {a[1]}"
            if k not in arts:
                arts.append(k)
    cites = []
    for lst in cites_by_item.values():
        for x in lst:
            if x["no"] not in cites:
                cites.append(x["no"])
    g, iss = gongbo_str(no)
    changed = c.get("변경", [])
    head = fm({
        "type": "판례", "사건번호": no, "병합사건": d["merged"],
        "사건명": d["사건명"].split("[")[0], "법원": d["법원명"], "선고일자": iso(d["선고일자"]),
        "판결유형": d["판결유형"], "재판부": "전원합의체" if enbanc else "부", "사건종류": d["사건종류명"],
        "결론": concl, "공보": f"{g}          # 판례공보 제{iss}호({ISSUES[iss]['date']})",
        "판례정보일련번호": d["seq"], "status": "유효", "변경판례": "", "변경한판례": [f"[[{x}]]" for x in changed],
        "stub": "false", "법리": [f"[[{x}]]" for x in doctrines], "참조조문": [lk(x) for x in arts],
        "source": d["src"], "ingested": TODAY,
    })
    name = d["사건명"].split("[")[0]
    extra = d["사건명"][len(name):]
    out = [head, "", f"# {no} {name}", ""]
    if extra:
        out += [f"> 사건 표제: {extra.strip('[]')}", ">"]
    merged_txt = f" (병합: {', '.join(d['merged'])})" if d["merged"] else ""
    eb = " 전원합의체" if enbanc else ""
    sungo = "선고" if d["판결유형"] == "판결" else "자"
    out += [f"> 대법원 {iso(d['선고일자'])} {sungo} {no}{merged_txt}{eb} {d['판결유형']} · {g} (판례공보 제{iss}호)",
            f"> 결론: {concl} · 상태: 유효"]
    if "파기환송" in concl:
        out.append("> 파기환송된 부분은 원심법원에 다시 계속 중이므로 사건이 종국된 것이 아니다.")
    if changed:
        out.append(f"> **판례 변경**: 이 판결은 종전 판례 {len(changed)}건을 변경했다. 아래 '판례 변경' 참조.")
    out += ["", "## 한 줄 요약", c["요약"], "", "---", "",
            "## 판시사항", "", clean(d["판시사항"]), "",
            "## 판결요지", "", clean(d["판결요지"]), "",
            "## 참조조문", "", clean(d["참조조문"], True) or "(없음)", "",
            f"**링크:** {link_list(arts)}" if arts else "**링크:** 없음", "",
            "## 참조판례", "", clean(d["참조판례"], True) or "(없음)", "",
            f"**링크:** {link_list(cites)}" if cites else "**링크:** 없음", "",
            "---", "", "## 사안의 개요", c["개요"], "", "## 쟁점과 판단", ""]
    for item, q, a, dn in c["쟁점"]:
        out += [f"### 쟁점 {item}", f"- **쟁점**: {q}", f"- **판단**: {a}", f"- **법리 페이지**: [[{dn}]]", ""]
    out += ["## 원심과의 관계", f"- 원심: {d['원심'] or '없음'}", f"- {c['원심']}", "", "## 판례 변경"]
    if changed:
        out += [c.get("변경설명", ""), "", "| 변경된 판례 | 상태 |", "|---|---|"]
        out += [f"| [[{x}]] | 변경됨 |" for x in changed]
        out += ["", f"관련 법리: {', '.join(f'[[{dn}]]' for dn in doctrines)}"]
    else:
        out.append("해당 없음.")
    out.append("")
    if c.get("메모"):
        out += ["## 작성 메모", f"- [LLM 메모] {c['메모']}", ""]
    out += ["---", "", "## 이 판례를 참조한 판례", "", "| 선고일자 | 사건번호 | 맥락 |", "|---|---|---|"]
    out += [f"| {a} | [[{b}]] | 판시 {k or '(번호 없음)'}의 참조판례 |" for a, b, k in sorted(referrers)]
    out.append("")
    (WIKI / "판례" / f"{no}.md").write_text("\n".join(out), encoding="utf-8")


# ---------- 스텁 ----------
def build_stubs(stub_refs):
    made = []
    for no, info in stub_refs.items():
        p = WIKI / "판례" / f"{no}.md"
        rows = [f"| {r[0]} | [[{r[1]}]] | 판시 {r[2] or '(번호 없음)'}의 참조판례{' (이 판결이 변경함)' if r[3] else ''} |" for r in info["by"]]
        old_rows = []
        if p.exists() and CHANGED_BY.get(no) and "status: 변경됨" not in p.read_text(encoding="utf-8"):
            old_rows = [l for l in p.read_text(encoding="utf-8").split("## 이 판례를 참조한 판례", 1)[1].splitlines()
                        if l.startswith("| ") and "[[" in l]
            rows = old_rows + [r for r in rows if r not in old_rows and r.split(" | ")[1] not in "".join(old_rows)]
            p.unlink()
        if p.exists():
            txt = p.read_text(encoding="utf-8").rstrip("\n")
            for r, row in zip(info["by"], rows):
                if f"[[{r[1]}]]" not in txt:
                    txt += "\n" + row
            p.write_text(txt + "\n", encoding="utf-8")
            continue
        x = info["cite"]
        new = CHANGED_BY.get(no)
        status = "변경됨" if new else "유효              # 위키 범위 밖. 변경 여부 미확인"
        head = fm({"type": "판례", "사건번호": no, "병합사건": x["merged"], "사건명": "", "법원": "대법원",
                   "선고일자": x["date"], "판결유형": x["kind"], "재판부": "전원합의체" if x["enbanc"] else "",
                   "사건종류": "", "결론": "", "공보": x["gongbo"], "판례정보일련번호": "", "status": status,
                   "변경판례": f"[[{new}]]" if new else "", "변경한판례": [], "stub": "true",
                   "법리": [], "참조조문": [], "source": "", "ingested": TODAY})
        enb = " 전원합의체" if x["enbanc"] else ""
        g = f" · {x['gongbo']}" if x["gongbo"] else " · 공보 미게재 또는 미확인"
        body = [head, "", f"# {no} (스텁)", "",
                f"> 대법원 {x['date']} {'선고' if x['kind']=='판결' else '자'} {no}{enb} {x['kind']}{g}"]
        if new:
            body += [f"> **변경됨**: [[{new}]]이(가) 이 판례를 '그 견해와 배치되는 범위에서' 변경했다. 현재 법리의 근거로 인용하지 않는다."]
        body += ["> 위키 범위(수집한 공보 호의 민사 판례) 밖의 참조판례 스텁. 메타데이터는 이 판례를 인용한 판결의 참조판례 원문에서 확인한 것뿐이다.",
                 "", "## 판시사항", "<!-- 미수집. API로 원문을 가져와 채운다. 기억에 의존해 채우지 않는다. -->", "미수집",
                 "", "---", "", "## 이 판례를 참조한 판례", "", "| 선고일자 | 사건번호 | 맥락 |", "|---|---|---|", *rows, ""]
        p.write_text("\n".join(body), encoding="utf-8")
        made.append(no)
    return made


# ---------- 조문 ----------
def build_articles(art_rows):
    for (law, jo), rows in sorted(art_rows.items()):
        p = WIKI / "조문" / law / f"{jo}.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        rows = sorted(set(rows))
        doctrines = sorted({r[3] for r in rows if r[3]})
        head = fm({"type": "조문", "법령": law, "조문": jo, "조문제목": "", "aliases": [f"{law} {jo}"],
                   "관련법리": [f"[[{x}]]" for x in doctrines], "판례수": len({r[1] for r in rows}), "최종갱신": TODAY})
        note = f"\n> 참조 판례 중 {OLD_LAW_NOTE[law]}의 조문을 적용한 것이 있다. 현행 조문과 번호·내용이 다를 수 있다.\n" if law in OLD_LAW_NOTE else ""
        body = [head, "", f"# {law} {jo}", note, "## 조문",
                "미수집 (법령 API `target=law`로 가져와 기준일과 함께 채운다. 기억으로 채우지 않는다)", "",
                "## 해석 판례", "", "| 선고일자 | 사건번호 | 판시 | 법리 페이지 | 상태 |", "|---|---|---|---|---|"]
        body += [f"| {r[0]} | [[{r[1]}]] | {r[2] or '-'} | {'[['+r[3]+']]' if r[3] else '-'} | 유효 |" for r in rows]
        body += ["", "## 해석의 쟁점별 정리", "<!-- 판례 3건 이상 쌓이면 작성 -->", "", "## 관련 조문", ""]
        if law == "민법" and jo == "제219조":
            body.insert(-1, "- 민법 제220조 — 2023다311160 이유 1.에서 제219조와 함께 언급됨 (조문 페이지 없음)")
        p.write_text("\n".join(body), encoding="utf-8")


# ---------- 법리 ----------
def build_doctrines(data):
    for name, D in DOCTRINES.items():
        p = doctrine_path(name)
        p.parent.mkdir(parents=True, exist_ok=True)
        cases, items = [], defaultdict(list)
        for s in D["현재"]:
            assert s[1] not in CHANGED_BY, f"변경된 판례 {s[1]}를 현재 법리 근거로 사용: {name}"
            if s[1] not in cases:
                cases.append(s[1])
            if s[2] and s[2] not in items[s[1]]:
                items[s[1]].append(s[2])
        arts = []
        for no in cases:
            for k, v in split_items(data[no]["참조조문"]).items():
                for a in parse_articles(v):
                    t = f"{a[0]} {a[1]}"
                    keys = [i for i in items[no] if i.startswith("[")]
                    if t not in arts and (not keys or k in keys or k == ""):
                        arts.append(t)
        head = fm({"type": "법리", "법리명": name, "aliases": D["aliases"], "분야": D["분야"],
                   "관련분야": D["관련분야"], "관련조문": [lk(a) for a in arts],
                   "핵심판례": [f"[[{c}]]" for c in cases], "판례수": len(cases) + len(D.get("전개추가", [])),
                   "최종갱신": TODAY})
        out = [head, "", f"# {name}", "", "## 한 줄 정의", D["정의"], "", "## 현재 법리", ""]
        out += [f"{i}. {sent}[^{no}]" for i, (sent, no, _) in enumerate(D["현재"], 1)]
        out += ["", "## 법리의 전개", "", "| 선고일자 | 사건번호 | 재판부 | 역할 | 요지 | 상태 |", "|---|---|---|---|---|---|"]
        rows = [(a, f"[[{b}]]", c, dd, e, f) for a, b, c, dd, e, f in D.get("전개추가", [])]
        for no in cases:
            eb = "전원합의체" if data[no]["전원합의체"] or CASES.get(no, {}).get("재판부") == "전원합의체" else "부"
            role = "판례 변경" if CASES.get(no, {}).get("변경") else "최초설시(위키 내)"
            rows.append((iso(data[no]["선고일자"]), f"[[{no}]]", eb, role, "판결요지 " + (", ".join(items[no]) or ""), "유효"))
        out += [f"| {' | '.join(r)} |" for r in sorted(rows)]
        out += ["", "## 판례 변경 이력"]
        if D.get("변경이력"):
            out += ["", "| 변경 판례 | 변경된 판례 | 변경 범위 | 변경 전 법리 | 변경 후 법리 |", "|---|---|---|---|---|"]
            for new, olds, scope, before, after in D["변경이력"]:
                out.append(f"| [[{new}]] | {link_list(olds)} | {scope} | {before}[^{new}] | {after}[^{new}] |")
        else:
            out.append("해당 없음.")
        out += ["", "## 적용 사례", ""]
        if D.get("사례"):
            out += ["| 사건번호 | 사안 요지 | 결론 |", "|---|---|---|"]
            out += [f"| [[{a}]] | {b} | {c} |" for a, b, c in D["사례"]]
        else:
            out.append("아직 없음 (법리만 설시된 판결).")
        out += ["", "## 관련 법리"]
        out += [f"- [[{a}]] — {b}" for a, b in D.get("관련", [])] or ["- 아직 없음"]
        out += ["", "## 검토 메모"]
        out += [f"- {m}" for m in D.get("메모", [])]
        out += ["- [LLM 메모] '최초설시(위키 내)'는 현재 위키에 수집된 판례 중 처음이라는 뜻이다. 이전 선례 여부는 확인하지 않았다."]
        out += ["", "---", ""]
        for no in cases:
            it = ", ".join(items[no])
            out.append(f"[^{no}]: [[{no}]] (대법원 {iso(data[no]['선고일자'])} 선고) 판결요지{' ' + it if it else ''}")
        out.append("")
        p.write_text("\n".join(out), encoding="utf-8")


# ---------- 공보 ----------
def build_gongbo(data):
    for iss, v in ISSUES.items():
        p = WIKI / "공보" / f"{issue_page(iss)}.md"
        old = p.read_text(encoding="utf-8") if p.exists() else ""
        keep = {}
        for sec in ("이 호의 주목 판례", "수집 메모"):
            m = re.search(rf"## {sec}\n(.*?)(?=\n## |\Z)", old, re.S)
            keep[sec] = m.group(1).strip() if m else ""
        rows = []
        for no, page in v["items"]:
            d = data.get(no)
            done = (WIKI / "판례" / f"{no}.md").exists() and d is not None
            eb = ("전원합의체" if d and (d["전원합의체"] or CASES.get(no, {}).get("재판부") == "전원합의체") else "부") if d else ""
            note = []
            if d and d["merged"]:
                note.append("병합: " + ", ".join(x[len(re.match(r'\d{2,4}[가-힣]+', x).group(0)):] for x in d["merged"]))
            if d and d["판결유형"] == "결정":
                note.append("결정")
            if CASES.get(no, {}).get("변경"):
                note.append(f"판례 변경 {len(CASES[no]['변경'])}건")
            rows.append(f"| {'[x]' if done else '[ ]'} | {page or '미확인'} | {iso(d['선고일자']) if d else ''} | [[{no}]] | "
                        f"{d['사건명'].split('[')[0] if d else ''} | {eb} | {', '.join(note)} |")
        n_done = sum(r.startswith("| [x]") for r in rows)
        head = fm({"type": "공보", "공보": v["vol"], "호": iss, "발행일": v["date"], "민사판례수": len(rows),
                   "수집완료": n_done, "최종갱신": TODAY})
        out = [head, "", f"# 판례공보 제{iss}호 ({v['date']}, {v['vol']})", "", "## 수집 현황",
               "<!-- 목록·면수 출처: 대법원 판례속보 '판례공보 요약본' 목차 -->", "",
               "| 완료 | 공보면 | 선고일자 | 사건번호 | 사건명 | 재판부 | 비고 |", "|---|---|---|---|---|---|---|", *rows, "",
               "## 이 호의 주목 판례", keep["이 호의 주목 판례"] or "- 미정", "",
               "## 수집 메모", keep["수집 메모"] or "-", ""]
        p.write_text("\n".join(out), encoding="utf-8")


# ---------- index ----------
def fmv(s, k):
    m = re.search(rf"^{k}:\s*(.*)$", s, re.M)
    return m.group(1).strip() if m else ""


def build_index():
    fields = ["민법총칙", "물권", "채권총론", "채권각론", "불법행위", "친족상속", "민사소송", "민사집행", "상사", "특별법"]
    by = {f: [] for f in fields}
    for p in sorted(WIKI.glob("법리/*/*.md")):
        s = p.read_text(encoding="utf-8")
        d = s.split("## 한 줄 정의\n", 1)[1].split("\n", 1)[0]
        by[p.parent.name].append(f"- [[{p.stem}]] — {d} (판례 {fmv(s, '판례수')}건)")
    pages = list(WIKI.glob("판례/*.md"))
    full = sum(1 for p in pages if fmv(p.read_text(encoding="utf-8"), "stub") == "false")
    changed = sum(1 for p in pages if fmv(p.read_text(encoding="utf-8"), "status").startswith("변경됨"))
    arts = len(list(WIKI.glob("조문/*/*.md")))
    multi = []
    for p in sorted(WIKI.glob("조문/*/*.md")):
        n = fmv(p.read_text(encoding="utf-8"), "판례수")
        if n.isdigit() and int(n) >= 2:
            multi.append(f"- [[조문/{p.parent.name}/{p.stem}|{p.parent.name} {p.stem}]] (판례 {n}건)")
    chg_rows = []
    for new, c in CASES.items():
        for old in c.get("변경", []):
            dn = c["쟁점"][0][3]
            chg_rows.append(f"| [[{new}]] | [[{old}]] | [[{dn}]] |")
    iss_rows = []
    for iss, v in ISSUES.items():
        n = len(v["items"])
        done = sum((WIKI / "판례" / f"{no}.md").exists() for no, _ in v["items"])
        iss_rows.append(f"| [[{issue_page(iss)}]] | {iss} | {n} | {done} |")
    out = ["---", "type: index", f"최종갱신: {TODAY}", "---", "", "# 대법원 판례 LLM Wiki — 목차", "",
           f"> 범위: {min(v['date'][:4] for v in ISSUES.values())}~{max(v['date'][:4] for v in ISSUES.values())}년 판례공보 수록 민사 판례(수집한 호: {len(ISSUES)}개)", "> 규약: [[CLAUDE]]", "",
           "## 통계", "", "| 항목 | 수 |", "|---|---|",
           f"| 판례(본 수집) | {full} |", f"| 판례(스텁) | {len(pages) - full} |",
           f"| 법리 | {sum(len(v) for v in by.values())} |", f"| 조문 | {arts} |",
           f"| 변경된 판례 | {changed} |", f"| 수집 완료 공보 호 | {len(ISSUES)} |", "", "## 법리 목록"]
    for f in fields:
        out += ["", f"### {f}"] + by[f]
    out += ["", "## 판례 변경 목록", "<!-- 질의 응답 시 우선 확인 -->", "",
            "| 변경 판례 | 변경된 판례 | 법리 |", "|---|---|---|", *chg_rows, "",
            "## 공보 호별 목록", "", "| 공보 | 호 | 민사 판례 수 | 수집 완료 |", "|---|---|---|---|", *iss_rows, "",
            "## 조문 색인", "<!-- 해석 판례가 2건 이상인 조문만 올린다. -->", *(multi or ["해당 없음"]), ""]
    (WIKI / "index.md").write_text("\n".join(out), encoding="utf-8")


def main():
    data = load()
    art_rows = defaultdict(list)
    stub_refs = {}
    in_wiki = set(data)
    referrers = defaultdict(set)
    todo = []
    for no, d in data.items():
        for k, v in split_items(d["참조판례"]).items():
            for x in parse_cites(v):
                if x["no"] in in_wiki:
                    referrers[x["no"]].add((iso(d["선고일자"]), no, k))
    for no, d in data.items():
        item_map = EXTRA_311160 if no == "2023다311160" else {i: dn for i, _, _, dn in CASES[no]["쟁점"]}
        arts_by_item = {k: parse_articles(v) for k, v in split_items(d["참조조문"]).items()}
        cites_by_item = {k: parse_cites(v) for k, v in split_items(d["참조판례"]).items()}
        for k, lst in arts_by_item.items():
            dn = item_map.get(k) or (item_map.get("[1]") if len(item_map) == 1 else "")
            for a in lst:
                art_rows[a].append((iso(d["선고일자"]), no, k, dn))
        for k, lst in cites_by_item.items():
            for x in lst:
                if x["no"] in in_wiki:
                    continue
                stub_refs.setdefault(x["no"], {"cite": x, "by": []})["by"].append(
                    (iso(d["선고일자"]), no, k, x["changed"] and CHANGED_BY.get(x["no"]) == no))
        if no != "2023다311160":
            todo.append((no, d, cites_by_item, arts_by_item, referrers[no]))
    build_articles(art_rows)          # 조문 폴더가 먼저 있어야 lk()가 경로형 링크를 만든다
    for args in todo:
        build_case(*args)
    made = build_stubs(stub_refs)
    build_doctrines(data)
    build_gongbo(data)
    build_index()
    print("판례", len(data), "스텁 신규", len(made), "조문", len(art_rows), "법리", len(DOCTRINES))


if __name__ == "__main__":
    main()
