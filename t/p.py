import requests, re, time
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0"
B = "https://www.tcmb.gov.tr"
base = "/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Para+Politikasi/Merkez+Bankasi+Faiz+Oranlari/"
h = s.get(B + base + "1+Hafta+Repo", timeout=60).text
links = sorted(set(re.findall(r'href="([^"]*Merkez\+Bankasi\+Faiz\+Oranlari[^"]*)"', h)))
print("LINKS", links)
for l in links + [base + x for x in ["Faiz+Oranlari", "faiz-oranlari", "Gec+Likidite+Penceresi", "Gecelik", "Gecelik+Faiz+Oranlari"]]:
    u = l if l.startswith("http") else B + l
    try:
        r = s.get(u, timeout=60); t = r.text
        rows = re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", t)
        print("==", r.status_code, u, len(rows))
        for row in rows[:6]:
            print("   ", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", row)).strip()[:220])
    except Exception as e: print("ERR", u, e)
    time.sleep(1.5)
