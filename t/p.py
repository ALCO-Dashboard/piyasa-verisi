import requests, re, time
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0"
B = "https://www.tcmb.gov.tr/wps/wcm/connect/tr/tcmb+tr/main+page+site+area/acik+piyasa+islemleri/"
r = s.get(B + "ihale+ile+gerceklestirilen+repo+islemleri+verileri+2", timeout=60); t = r.text
rows = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", q)).strip() for q in re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", t)]
for q in rows[5:14]: print("    ", q[:300])
print("...")
for q in [x for x in rows if "11.2026" in x or "11/2026" in x][:30]: print("  N ", q[:300])
# sayfadaki tüm bağlantılar (alt sayfalar)
for l in sorted(set(re.findall(r'href="(/wps/wcm/connect/tr/tcmb\+tr/main\+page\+site\+area/acik\+piyasa[^"#]*)"', t, re.I))): print("  L", l)
