import requests, re, time, json
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0"
for ad, u in [("depo_ihale", "https://evds3.tcmb.gov.tr/charts/portlet/NmEwMWU5M2VhMjM1ODQ0NDg1YjExYmI2/tr"),
              ("depo_kot", "https://evds3.tcmb.gov.tr//charts/portlet/Njk5NTZlOTRjNjAxMWY0MDU2MDgxY2Fh/tr"),
              ("glp", "https://evds3.tcmb.gov.tr//charts/portlet/Njk5NTdiMDBjNDlhZTY2ZTQ2ZTY0OTMx/tr")]:
    r = s.get(u, timeout=60); t = r.text
    open(f"out/{ad}.html", "w").write(t)
    print("==", ad, r.status_code, len(t))
    print("   codes:", sorted(set(re.findall(r"TP\.[A-Z0-9_.]+", t)))[:40])
    print("   api:", sorted(set(re.findall(r'["\'](/?(?:api|igmevdsms|service|charts)[^"\']{3,120})["\']', t)))[:30])
    time.sleep(1.5)
r = s.get("https://www.tcmb.gov.tr/wps/wcm/connect/tr/tcmb+tr/main+page+site+area/acik+piyasa+islemleri/likidite+senedi+ihrac+islemleri+verileri", timeout=60)
rows = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", q)).strip() for q in re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", r.text)]
print("== LS", r.status_code, len(rows)); [print("   ", q[:260]) for q in rows[:4] + rows[-5:]]
r = s.get("https://www.tcmb.gov.tr/wps/wcm/connect/tr/tcmb+tr/main+page+site+area/acik+piyasa+islemleri/kotasyon+yontemiyle+gerceklestirilen+repo+islemleri+verileri+3", timeout=60)
rows = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", q)).strip() for q in re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", r.text)]
print("== KOTREPO", r.status_code, len(rows)); [print("   ", q[:260]) for q in rows[:3] + rows[-5:]]
