import requests, re, time
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0"
B = "https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Para+Politikasi/Merkez+Bankasi+Faiz+Oranlari/"
for x in ["1+Hafta+Repo", "faiz-oranlari", "Gec+Likidite+Penceresi+%28LON%29"]:
    t = s.get(B + x, timeout=60).text
    rows = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", r)).strip() for r in re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", t)]
    print("==", x, len(rows)); [print("   ", r[:200]) for r in rows[-12:]]
    time.sleep(1.5)
