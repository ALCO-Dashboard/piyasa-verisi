import requests, re, time
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0"
H = "https://www.tcmb.gov.tr"
for u in ["/wps/wcm/connect/TR/TCMB+TR/Main+Page+Site+Area/Acik+Piyasa+Islemleri", "/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Piyasalar/Acik+Piyasa+Islemleri"]:
    t = s.get(H + u, timeout=60).text
    print("==", u)
    for m in re.finditer(r'<a[^>]+href="([^"#]+)"[^>]*>([\s\S]{0,200}?)</a>', t):
        l, txt = m.group(1), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(2))).strip()
        if re.search(r"(?i)acik\+piyasa|depo|ihale|repo", l + txt) and "twitter" not in l and "linkedin" not in l: print("   ", txt[:80], "→", l)
    time.sleep(1.5)
for x in ["Ihale+ile+Gerceklestirilen+TL+Depo+Alim+Islemleri+Verileri", "TL+Depo+Alim+Ihaleleri", "Ihale+ile+Gerceklestirilen+Depo+Alim+Islemleri+Verileri", "Depo+Alim+Ihaleleri+Verileri"]:
    r = s.get(H + "/wps/wcm/connect/TR/TCMB+TR/Main+Page+Site+Area/Acik+Piyasa+Islemleri/" + x, timeout=60); print(r.status_code, x, len(re.findall("<tr", r.text))); time.sleep(1.2)
