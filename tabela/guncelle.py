"""Banka Tabela Fiyatları: bankaların kendi internet sayfalarındaki mevduat / katılma hesabı ve kredi oranları.

tabela/tanim/{mevduat,kredi}.json   ürün tanımları + elle girilmiş ilk değerler (yeni ürün buraya eklenir)
tabela/okuyucu.py                   ürün sayfasını okuyan ayrıştırıcılar (id → fonksiyon)
çıktı (yayındaki site klasörü):
  tabela/data/{mevduat,kredi}.json                güncel değerler
  tabela/data/arsiv/{mevduat,kredi}.json          arşivdeki tarihler (yeniden eskiye)
  tabela/data/arsiv/{mevduat,kredi}/<tarih>.json  o günün anlık görüntüsü (tarih karşılaştırması)

Okunamayan sayfada son başarılı değer ("eski"), hiç okunamadıysa elle girilen değer ("elle") kalır.
Bankalara art arda istek atılmaz: her sayfa arasında birkaç saniye beklenir, her sayfa bir kez açılır.

Kullanım: python tabela/guncelle.py --site site
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import traceback

KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOK)
import okuyucu  # noqa: E402

TR = dt.timezone(dt.timedelta(hours=3))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
BEKLE = 3.0      # iki sayfa arası (sn)

# Resmi tatiller (yarım gün arife iş günü sayılır). Dini bayramlar yıllık eklenir.
TATIL_SABIT = ["01-01", "04-23", "05-01", "05-19", "07-15", "08-30", "10-29"]
TATIL_DINI = {
    2026: ["2026-03-20", "2026-03-21", "2026-03-22", "2026-05-27", "2026-05-28", "2026-05-29", "2026-05-30"],
    2027: ["2027-03-09", "2027-03-10", "2027-03-11", "2027-05-16", "2027-05-17", "2027-05-18", "2027-05-19"],
    2028: ["2028-02-26", "2028-02-27", "2028-02-28", "2028-05-04", "2028-05-05", "2028-05-06", "2028-05-07"],
}
# yalnız ilk okumada taşınan alanlar (önceki başarılı okumadan "eski" olarak)
DEGER = {
    "mevduat": ["kademeler", "ozet", "secili", "okuma", "kaynak"],
    "kredi": ["aylik", "vade", "tutar", "ymo", "asgari", "azami", "guncelleme", "oran_turu", "okuma", "kaynak"],
}
ARSIV_ALAN = {
    "mevduat": ["id", "durum", "okuma", "kademeler", "secili"],
    "kredi": ["id", "durum", "okuma", "aylik", "ymo", "vade", "tutar", "asgari", "azami", "oran_turu"],
}


def log(*a):
    print(*a, flush=True)


def is_gunu(d):
    return d.weekday() < 5 and d.strftime("%m-%d") not in TATIL_SABIT and d.isoformat() not in TATIL_DINI.get(d.year, [])


def bilesik_takvim(bas, gun=32):
    """Günlük hesaplarda iş günü bileşiği: [baslangic, bitis) içindeki iş günleri ve aralarındaki takvim günleri."""
    bit = bas + dt.timedelta(days=gun)
    ig = [bas + dt.timedelta(days=i) for i in range(gun) if is_gunu(bas + dt.timedelta(days=i))]
    ar = [((ig[i + 1] if i + 1 < len(ig) else bit) - d).days for i, d in enumerate(ig)]
    yil = {d.year for d in (bas, bit)}
    uyari = None if all(y in TATIL_DINI for y in yil) else "dini bayram tarihleri tanımlı değil"
    return {"baslangic": bas.isoformat(), "bitis": bit.isoformat(), "gun": gun, "araliklar": ar, "is_gunu": len(ig), "uyari": uyari}


def kredi_turet(u):
    a = u.get("aylik")
    if a is None:
        return
    u["yillik_basit"] = round(a * 12, 4)
    u["yillik_bilesik"] = round(((1 + a / 100) ** 12 - 1) * 100, 4)
    u["vergili_aylik"] = round(a * (1 if u.get("kredi") == "konut" else 1.3), 4)   # KKDF %15 + BSMV %15; konut muaf


class Getir:
    """Sayfa metni: düz istek ya da tarayıcı (JS ile dolan sayfalar). Aynı adres bir çalışmada bir kez açılır."""
    def __init__(self):
        import requests
        self.s = requests.Session(); self.s.headers.update({"User-Agent": UA, "Accept-Language": "tr-TR,tr;q=0.9"})
        self.onbellek, self.pw, self.tarayici, self.son = {}, None, None, 0.0

    def _bekle(self):
        k = BEKLE - (time.time() - self.son)
        if k > 0:
            time.sleep(k)
        self.son = time.time()

    def al(self, url, js=False, taze=False):
        a = (url, js)
        if a in self.onbellek and not taze:
            return self.onbellek[a]
        self._bekle()
        if not js:
            r = self.s.get(url, timeout=40); r.raise_for_status()
            r.encoding = r.encoding if r.encoding and r.encoding.lower() != "iso-8859-1" else r.apparent_encoding
            from bs4 import BeautifulSoup
            h = BeautifulSoup(r.text, "lxml").get_text("\n")
        else:
            if self.tarayici is None:
                from playwright.sync_api import sync_playwright
                self.pw = sync_playwright().start()
                self.tarayici = self.pw.chromium.launch().new_context(user_agent=UA, locale="tr-TR")
            pg = self.tarayici.new_page()
            try:
                pg.goto(url, wait_until="domcontentloaded", timeout=60000)
                try:
                    pg.wait_for_load_state("networkidle", timeout=20000)
                except Exception:
                    pass
                pg.wait_for_timeout(2500)
                h = pg.inner_text("body")          # görünen metin: tablo hücreleri sekme, satırlar yeni satır
            finally:
                pg.close()
        self.onbellek[a] = h
        return h

    def kapat(self):
        try:
            if self.pw:
                self.pw.stop()
        except Exception:
            pass


def oku(tur, tanim, onceki, getir, bugun):
    """Bir ürünün bugünkü kaydı: okuyucu varsa sayfadan; yoksa / okunamazsa önceki ya da elle girilen değer."""
    u = dict(tanim)
    for k in ("hata", "durum"):
        u.pop(k, None)
    ok = okuyucu.OKU.get(u["id"])
    hata = None
    if ok and u.get("url"):
        for deneme in (1, 2):                  # zaman aşımı / yarım yüklenen sayfa: 15 sn sonra bir kez daha
            try:
                sonuc = ok["f"](getir.al(ok.get("url") or u["url"], ok.get("js", False), taze=deneme > 1), u)
                if not sonuc:
                    raise ValueError("sayfada oran bulunamadı")
                u.update(sonuc); u.update(durum="ok", okuma=bugun, kaynak="banka sitesi", hata=None)
                return u
            except Exception as e:
                hata = f"{type(e).__name__}: {str(e)[:160]}"
                log(f"   {u['id']} (deneme {deneme}): {hata}")
                if deneme == 1:
                    time.sleep(15)
    elif u.get("url"):
        hata = "otomatik okuyucu yok"
    else:
        hata = "sayfa adresi yok"
    if onceki and onceki.get("durum") in ("ok", "eski"):
        for k in DEGER[tur]:
            if k in onceki:
                u[k] = onceki[k]
        u["durum"] = "eski"
    else:
        u["durum"] = tanim.get("durum") if tanim.get("durum") in ("elle", "yok") else "elle"
    u["hata"] = hata
    return u


def calistir(site, sadece=None):
    bugun_dt = dt.datetime.now(TR)
    bugun = bugun_dt.date().isoformat()
    cik = os.path.join(site, "tabela", "data")
    os.makedirs(os.path.join(cik, "arsiv"), exist_ok=True)
    getir = Getir()
    try:
        for tur in ("mevduat", "kredi"):
            if sadece and tur != sadece:
                continue
            T = json.load(open(os.path.join(KOK, "tanim", f"{tur}.json"), encoding="utf-8"))
            yol = os.path.join(cik, f"{tur}.json")
            onceki = {}
            if os.path.exists(yol):
                try:
                    onceki = {x["id"]: x for x in json.load(open(yol, encoding="utf-8")).get("urunler", [])}
                except Exception:
                    pass
            log(f"== {tur}: {len(T['urunler'])} ürün")
            urunler = []
            for t in T["urunler"]:
                try:
                    u = oku(tur, t, onceki.get(t["id"]), getir, bugun)
                except Exception:
                    traceback.print_exc(); u = dict(t)
                if tur == "kredi":
                    kredi_turet(u)
                urunler.append(u)
            D = {k: v for k, v in T.items() if k not in ("urunler", "sayim")}
            D["guncelleme"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            if tur == "mevduat":
                D["bilesik"] = bilesik_takvim(bugun_dt.date(), T.get("hedef_gun", 32))
            D["urunler"] = urunler
            D["sayim"] = {k: sum(1 for u in urunler if u.get("durum") == k) for k in ("ok", "eski", "elle", "yok")}
            json.dump(D, open(yol, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            log(f"   sayım: {D['sayim']}")
            # günlük arşiv (aynı gün yeniden çalışırsa üzerine yazılır)
            ad = os.path.join(cik, "arsiv", tur)
            os.makedirs(ad, exist_ok=True)
            ilk = os.path.join(KOK, "tanim", f"{tur}_arsiv_ilk.json")       # yerel çalışmadan gelen ilk kayıtlar
            if os.path.exists(ilk):
                for t_, k in json.load(open(ilk, encoding="utf-8")).get(tur, {}).items():
                    p = os.path.join(ad, f"{t_}.json")
                    if not os.path.exists(p) and t_ != bugun:
                        json.dump(k, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            A = {"tarih": bugun, "urunler": [{k: u.get(k) for k in ARSIV_ALAN[tur] if k in u} for u in urunler]}
            if tur == "mevduat":
                A.update(tutar=D.get("tutar"), bilesik=D["bilesik"])
            json.dump(A, open(os.path.join(ad, f"{bugun}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            tarihler = sorted((f[:-5] for f in os.listdir(ad) if f.endswith(".json")), reverse=True)
            json.dump({"tarihler": tarihler}, open(os.path.join(cik, "arsiv", f"{tur}.json"), "w", encoding="utf-8"))
    finally:
        getir.kapat()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--sadece", choices=["mevduat", "kredi"])
    a = ap.parse_args()
    calistir(a.site, a.sadece)
