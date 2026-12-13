"""TCMB Veri Yayımlama Takvimi'ne göre güncelleme gerekip gerekmediğine karar verir.

Son güncellemeden (durum.json'daki "takvim_son") bu yana yayımlanmış, sitemizi ilgilendiren bir TCMB yayını
varsa (yayın saatinden 10 dk sonrası geçmişse) GITHUB_OUTPUT'a run=true yazar.
TÜİK enflasyon bülteni (TÜFE, Yİ-ÜFE) ayın 3'ünde (hafta sonuysa ilk iş günü) 10:00'da eklenir.
--bekle DK: şu an bekleyen yayın yoksa ama DK dakika içinde bir yayın varsa yayın saatine kadar bekler, sonra run=true yazar
(GitHub zamanlanmış çalışmaları gecikebildiği/atlanabildiği için yayından önce başlayıp yayını kaçırmamak için).
Kullanım: python ortak/takvim.py <durum.json yolu> [--bekle DK]
Takvimdeki saatler Türkiye saatidir (API sonuna "Z" eklese de).
"""
import datetime as dt
import json
import os
import sys
import time

import requests

API = "https://appg.tcmb.gov.tr/igmvytsms-dis/veriTakvimi/list"
TR = dt.timezone(dt.timedelta(hours=3))
GECIKME = dt.timedelta(minutes=10)          # yayından sonra EVDS'ye düşmesi için pay
GECIKME_TUIK = dt.timedelta(minutes=3)      # TÜİK bülteni veri portalına yayın saatinde düşer
# Sitede kullandığımız EVDS verilerini ilgilendiren yayınlar (ad içinde geçen ifade)
ILGILI = ("Para ve Banka", "Faiz Oran", "Kâr Oran", "Kart", "Piyasa Katılımcıları", "Beklenti",
          "Rezerv", "Analitik Bilanço", "Vaziyet", "Swap", "Zorunlu Karşılık", "Menkul Kıymet", "Parasal", "Tüketici Fiyat", "Enflasyon")


def yayinlar(bas):
    """bas gününden itibaren (aynı ay ve, gerekirse, sonraki ay) yayınlar: [(zaman, ad)]."""
    out, gun = [], bas
    for _ in range(2):
        for sayfa in range(10):
            r = requests.get(API, params={"yil": gun.year, "ay": gun.month, "gun": gun.day, "lang": "tr", "page": sayfa, "size": 20},
                             headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}, timeout=30)
            r.raise_for_status()
            j = r.json()
            for x in j.get("content") or []:
                t = dt.datetime.fromisoformat(x["tarih"][:19]).replace(tzinfo=TR)
                out.append((t, (x.get("yayinBilgi") or {}).get("yayimAdi") or ""))
            if sayfa + 1 >= (j.get("page") or {}).get("totalPages", 1):
                break
        if gun.month == dt.datetime.now(TR).month:
            break
        gun = (gun.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
    return out


def tuik(bas, bit):
    """TÜİK enflasyon bülteni: her ay 3'ü (hafta sonuysa sonraki iş günü) 10:00."""
    out, ay = [], dt.date(bas.year, bas.month, 1)
    while ay <= bit:
        g = ay.replace(day=3)
        while g.weekday() >= 5:
            g += dt.timedelta(days=1)
        out.append((dt.datetime(g.year, g.month, g.day, 10, 0, tzinfo=TR), "TÜİK Tüketici Fiyat Endeksi (enflasyon bülteni)"))
        out.append((dt.datetime(g.year, g.month, g.day, 10, 30, tzinfo=TR), "TÜİK enflasyon bülteni (teyit: portal gecikirse)"))
        ay = (ay + dt.timedelta(days=32)).replace(day=1)
    return out


def main():
    bekle = int(sys.argv[sys.argv.index("--bekle") + 1]) if "--bekle" in sys.argv else 0
    simdi = dt.datetime.now(TR)
    try:
        son = dt.datetime.fromisoformat(json.load(open(sys.argv[1], encoding="utf-8"))["takvim_son"])
    except Exception:
        son = simdi - dt.timedelta(hours=6)
    son = max(son, simdi - dt.timedelta(days=3))
    try:
        tum = yayinlar(son.date())
    except Exception as e:
        print(f"TCMB takvimi okunamadı: {type(e).__name__}: {e}")
        tum = []
    tum = [(t + GECIKME, ad) for t, ad in tum if any(k.lower() in ad.lower() for k in ILGILI)] + \
          [(t + GECIKME_TUIK, ad) for t, ad in tuik(son.date(), simdi.date())]
    bekleyen = [(t, ad) for t, ad in tum if son < t <= simdi]
    if not bekleyen and bekle:
        yakin = sorted((t, ad) for t, ad in tum if simdi < t <= simdi + dt.timedelta(minutes=bekle))
        if yakin:
            t, ad = yakin[0]
            print(f"Yaklaşan yayın: {ad}; güncelleme {t:%H:%M}'de başlatılacak", flush=True)
            time.sleep(max(0, (t - dt.datetime.now(TR)).total_seconds()))
            bekleyen, simdi = [yakin[0]], dt.datetime.now(TR)
    for t, ad in bekleyen:
        print(f"Yayımlandı: {ad} (güncelleme zamanı {t:%d.%m %H:%M})")
    print(f"Son güncelleme {son:%d.%m %H:%M}, şimdi {simdi:%d.%m %H:%M}: {'güncelleme gerekli' if bekleyen else 'yeni yayın yok'}")
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
        f.write(f"run={'true' if bekleyen else 'false'}\n")


if __name__ == "__main__":
    main()
