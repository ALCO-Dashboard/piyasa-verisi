import requests, re
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0"
B = "https://www.tcmb.gov.tr/wps/wcm/connect/tr/tcmb+tr/main+page+site+area/acik+piyasa+islemleri/"
def satirlar(x):
    t = s.get(B + x, timeout=90).text
    out = []
    for tr in re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", t):
        c = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", td).replace("&nbsp;", " ")).strip() for td in re.findall(r"<t[dh][^>]*>([\s\S]*?)</t[dh]>", tr)]
        if len(c) > 9 and re.match(r"^\d{2}\.\d{2}\.\d{4}$", c[1]): out.append(c)
    return out
for x in ["kotasyon+yontemiyle+gerceklestirilen+repo+islemleri+verileri+3", "ihale+ile+gerceklestirilen+repo+islemleri+verileri+2"]:
    R = satirlar(x); print("==", x, len(R)); [print("   ", r[:12]) for r in R[-8:]]
