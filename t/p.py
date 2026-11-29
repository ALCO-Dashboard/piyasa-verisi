import requests, re, time
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0"
B = "https://www.tcmb.gov.tr"
for u in ["/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Istatistikler/Piyasa+Verileri", "/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Istatistikler/Piyasa+Verileri/Acik+Piyasa+Islemleri+Verileri",
          "/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Piyasa+Islemleri"]:
    r = s.get(B + u, timeout=60); t = r.text
    print("==", r.status_code, u)
    for l in sorted(set(re.findall(r'href="([^"#]*)"', t))):
        if "wps/wcm/connect/TR" in l and ("Piyasa" in l or "Islem" in l): print("   ", l)
    time.sleep(1.5)
