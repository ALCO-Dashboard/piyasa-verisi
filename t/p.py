import requests, re, time
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0"
B = "https://www.tcmb.gov.tr"
seen = set()
def bak(u, derin=0):
    if u in seen or derin > 1: return
    seen.add(u)
    try:
        r = s.get(u, timeout=60); t = r.text
    except Exception as e:
        print("ERR", u, e); return
    rows = re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", t)
    print("==", r.status_code, u, "rows", len(rows))
    for row in rows[:4] + rows[-4:]:
        print("   ", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", row)).strip()[:240])
    L = sorted(set(re.findall(r'href="([^"#]*(?:Acik\+Piyasa|Ihale|ihale|APi|Api|Depo|depo)[^"#]*)"', t)))
    for l in L[:40]: print("   LINK", l)
    time.sleep(1.2)
    for l in L[:25]:
        if "wps/wcm/connect/TR" in l and ("Ihale" in l or "Depo" in l or "Sonuc" in l):
            bak(l if l.startswith("http") else B + l, derin + 1)
bak(B + "/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Piyasa+Islemleri/Acik+Piyasa+Islemleri")
bak(B + "/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Para+Politikasi/Acik+Piyasa+Islemleri")
bak(B + "/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Istatistikler/Piyasa+Verileri/Acik+Piyasa+Islemleri")
