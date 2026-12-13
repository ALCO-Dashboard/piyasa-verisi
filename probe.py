import json, os, time, re, hashlib
import requests
from urllib.parse import urlparse
L = json.load(open("urller.json"))
os.makedirs("out/req", exist_ok=True); os.makedirs("out/pw", exist_ok=True)
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
ozet, gor = {}, {}
for id_, url in L:
    if url in gor: ozet[id_] = {"ayni": gor[url]}; continue
    gor[url] = id_
    r = {}
    try:
        t = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "tr-TR,tr;q=0.9"}, timeout=30)
        h = t.text; r.update(kod=t.status_code, boy=len(h), yuzde=len(re.findall(r"%\s*\d{1,2}[,.]\d{1,2}|\d{1,2}[,.]\d{1,2}\s*%", h)))
        open(f"out/req/{id_}.html", "w", encoding="utf-8").write(h)
    except Exception as e:
        r["hata"] = f"{type(e).__name__}: {str(e)[:200]}"
    ozet[id_] = r; print(id_, r, flush=True)
    time.sleep(1.5)
json.dump(ozet, open("out/ozet_req.json", "w"), indent=1)
# tarayıcıyla (JS ile dolan sayfalar)
from playwright.sync_api import sync_playwright
pw = {}
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context(user_agent=UA, locale="tr-TR")
    for id_, url in L:
        if "ayni" in ozet[id_]: continue
        pg = c.new_page(); r = {}
        try:
            pg.goto(url, wait_until="domcontentloaded", timeout=45000)
            try: pg.wait_for_load_state("networkidle", timeout=15000)
            except Exception: pass
            pg.wait_for_timeout(2500)
            h = pg.content(); r.update(boy=len(h), yuzde=len(re.findall(r"%\s*\d{1,2}[,.]\d{1,2}|\d{1,2}[,.]\d{1,2}\s*%", h)))
            open(f"out/pw/{id_}.html", "w", encoding="utf-8").write(h)
            open(f"out/pw/{id_}.txt", "w", encoding="utf-8").write(pg.inner_text("body"))
        except Exception as e:
            r["hata"] = f"{type(e).__name__}: {str(e)[:200]}"
        pg.close(); pw[id_] = r; print("pw", id_, r, flush=True); time.sleep(1)
    b.close()
json.dump(pw, open("out/ozet_pw.json", "w"), indent=1)
