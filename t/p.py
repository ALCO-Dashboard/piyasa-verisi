import requests, re, time
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0"
B = "https://www.tcmb.gov.tr/wps/wcm/connect/tr/tcmb+tr/main+page+site+area/acik+piyasa+islemleri/"
for x in ["ihale+ile+gerceklestirilen+repo+islemleri+verileri+2", "ihale+ile+gerceklestirilen+ters+repo+islemleri+verileri", "ihale+ile+gerceklestirilen+depo+alim+islemleri+verileri", "depo+alim+ihaleleri", "ihale+ile+gerceklestirilen+depo+islemleri+verileri"]:
    r = s.get(B + x, timeout=60); t = r.text
    rows = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", q)).strip() for q in re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", t)]
    print("==", r.status_code, x, len(rows))
    for q in rows[:5] + rows[-3:]: print("    ", q[:260])
    for l in sorted(set(re.findall(r'href="([^"#]*(?:\.xls|\.xlsx|\.pdf|\.csv)[^"#]*)"', t, re.I)))[:10]: print("   F", l)
    time.sleep(1.5)
