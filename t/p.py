import json
from playwright.sync_api import sync_playwright
U = {"depo_ihale": "https://evds3.tcmb.gov.tr/charts/portlet/NmEwMWU5M2VhMjM1ODQ0NDg1YjExYmI2/tr",
     "depo_kot": "https://evds3.tcmb.gov.tr/charts/portlet/Njk5NTZlOTRjNjAxMWY0MDU2MDgxY2Fh/tr"}
with sync_playwright() as p:
    b = p.chromium.launch()
    for ad, u in U.items():
        pg = b.new_page(); log = []
        def on(resp, log=log):
            ct = resp.headers.get("content-type", "")
            if "json" in ct or "csv" in ct or "excel" in ct:
                try: body = resp.text()
                except Exception: body = ""
                log.append((resp.request.method, resp.url, resp.request.post_data, body[:1500]))
        pg.on("response", on)
        pg.goto(u, wait_until="networkidle", timeout=90000); pg.wait_for_timeout(4000)
        print("==", ad)
        for m, url, pd, body in log:
            print("  ", m, url); print("     POST:", (pd or "")[:600]); print("     BODY:", body[:1200].replace("\n", " "))
        print("  TEXT:", pg.inner_text("body")[:1500].replace("\n", " | "))
    b.close()
