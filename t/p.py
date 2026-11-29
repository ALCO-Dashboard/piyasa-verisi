import requests, re, time
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0"
B = "https://www.tcmb.gov.tr"
seen=set()
def bak(u, d=0):
    if u in seen or d>2: return
    seen.add(u); r = s.get(B + u, timeout=60); t = r.text; time.sleep(1.2)
    L = sorted(set(l for l in re.findall(r'href="([^"#]*)"', t) if l.startswith("/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Piyasalar")))
    rows = re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", t)
    print("==", r.status_code, u, "rows", len(rows))
    for row in rows[:3] + rows[-3:]: print("      ", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", row)).strip()[:200])
    for l in L:
        if l.rstrip("/") != u.rstrip("/") and l.count("/") > u.rstrip("/").count("/") - 1 and re.search(r"Para|Acik|Ihale|ihale|Repo|Depo", l): print("   ", l)
    for l in L:
        if l.rstrip("/") not in {x.rstrip("/") for x in seen} and re.search(r"Para\+Piyasa|Acik\+Piyasa|Ihale|Depo|APi", l): bak(l.rstrip("/"), d+1)
bak("/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Piyasalar")
