import requests, re, time
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0"
B = "https://www.tcmb.gov.tr"
u = "/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Piyasalar/Acik+Piyasa+Islemleri"
t = s.get(B + u, timeout=60).text
for l in sorted(set(re.findall(r'href="([^"#]*)"', t))):
    if "Acik+Piyasa" in l or "xls" in l.lower() or "pdf" in l.lower() or "Ihale" in l or "ihale" in l: print("  ", l)
txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))
i = txt.find("Açık Piyasa"); print(txt[i:i+3000])
