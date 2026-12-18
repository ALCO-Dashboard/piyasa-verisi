"""Araştırma Raporları (TCMB Finansal İstikrar Raporu, Enflasyon Raporu).

Her çalıştırmada (yalnızca birkaç sayfa, aralarında 2 sn):
  1. TCMB "PPK Toplantıları ve Rapor Takvimi" sayfasından ER ve FİR yayım tarihleri  -> data/takvim.json
  2. FİR ve ER liste sayfalarından en son yayımlanan sayı
  3. ER: 2024-I'den bu yana her raporun tam metin PDF'i (yalnızca yeni olanlar indirilir, metni kaynak/er/ altında saklanır)
     -> tablolardan ve metinden tahminler, ara hedefler, varsayımlar  -> data/er.json
  4. FİR: grafik verisi elle/yarı otomatik hazırlanır (arastirma/fir.json). Yeni sayı yayımlandıysa takvim.json'da işaretlenir;
     sayfa "yeni sayı yayımlandı, işleniyor" uyarısı gösterir.
Kullanım: python arastirma/guncelle.py --site site
"""
import argparse, datetime as dt, gzip, html, json, os, re, shutil, subprocess, sys, tempfile, time

import requests

KOK = os.path.dirname(os.path.abspath(__file__))
TCMB = "https://www.tcmb.gov.tr"
RAP = TCMB + "/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Yayinlar/Raporlar"
TAKVIM = TCMB + "/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Duyurular/Takvim"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
AY = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
ER_ILK = (2024, 1)          # ER arşivi buradan başlar (metin düzeni 2024'ten beri aynı)
ROMA = {"I": 1, "II": 2, "III": 3, "IV": 4}
BEKLE = 2.0
_son = [0.0]


def log(*a):
    print(*a, flush=True)


def al(s, url, ikili=False):
    g = BEKLE - (time.time() - _son[0])
    if g > 0:
        time.sleep(g)
    r = s.get(url, timeout=90)
    _son[0] = time.time()
    r.raise_for_status()
    return r.content if ikili else r.text


def duz(h):
    h = re.sub(r"<script.*?</script>|<style.*?</style>", " ", h, flags=re.S | re.I)
    h = re.sub(r"<(?:br|/p|/tr|/li|/h\d)[^>]*>", "\n", h, flags=re.I)
    h = re.sub(r"</t[dh]>", " | ", h, flags=re.I)
    return re.sub(r"[ \t\xa0]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h)))


def tarih_bul(t):
    """'12 Kasım 2026' -> date"""
    m = re.search(r"(\d{1,2})\s+(" + "|".join(AY) + r")\s+(20\d\d)", t)
    return dt.date(int(m.group(3)), AY.index(m.group(2)) + 1, int(m.group(1))) if m else None


# ------------------------------------------------------------------ 1) rapor takvimi
def takvim(s):
    """Takvim tablosu: Karar | Özet | Enflasyon Raporu | Finansal İstikrar Raporu"""
    t = duz(al(s, TAKVIM))
    er, fir = set(), set()
    for satir in t.split("\n"):
        h = [x.strip() for x in satir.split("|")]
        if len(h) < 3 or not tarih_bul(h[0] or ""):
            continue
        if len(h) > 2 and tarih_bul(h[2] or ""):
            er.add(tarih_bul(h[2]).isoformat())
        if len(h) > 3 and tarih_bul(h[3] or ""):
            fir.add(tarih_bul(h[3]).isoformat())
    return sorted(er), sorted(fir)


# ------------------------------------------------------------------ 2) liste sayfaları
def fir_liste(s):
    t = al(s, RAP + "/Finansal+Istikrar+Raporu/")
    L = []
    for u, yil, sayi in set(re.findall(r'href="(/wps/wcm/connect/TR/TCMB\+TR/Main\+Menu/Yayinlar/Raporlar/Finansal\+Istikrar\+Raporu/(20\d\d)/[^"#?]*?Sayi\+?(\d+))"', t)):
        L.append({"sayi": int(sayi), "yil": int(yil), "url": TCMB + u})
    return sorted(L, key=lambda x: x["sayi"])


def er_liste(s):
    t = al(s, RAP + "/Enflasyon+Raporu/")
    L = {}
    for u, yil, ceyrek in set(re.findall(r'href="(/wps/wcm/connect/TR/TCMB\+TR/Main\+Menu/Yayinlar/Raporlar/Enflasyon\+Raporu/(20\d\d)/[^"#?]*?(I{1,3}|IV))"', t)):
        L[(int(yil), ROMA[ceyrek])] = {"yil": int(yil), "c": ROMA[ceyrek], "donem": f"{yil}-{ceyrek}", "url": TCMB + u}
    return [L[k] for k in sorted(L)]


# ------------------------------------------------------------------ 3) ER metinleri
def pdf_metin(veri):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "r.pdf")
        open(p, "wb").write(veri)
        return subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True, check=True).stdout


def er_metinleri(s, liste, kaynak):
    """Her ER için tam metin; yalnızca kaynak/er/ altında olmayanlar indirilir."""
    os.makedirs(kaynak, exist_ok=True)
    M = {}
    for r in liste:
        if (r["yil"], r["c"]) < ER_ILK:
            continue
        f = os.path.join(kaynak, r["donem"] + ".txt.gz")
        if os.path.exists(f):
            M[r["donem"]] = gzip.open(f, "rt", encoding="utf-8").read()
            continue
        sayfa = al(s, r["url"])
        pdfler = [html.unescape(x) for x in re.findall(r'href="(/wps/wcm/connect/[^"]+?\.pdf[^"]*)"', sayfa)]
        tam = [p for p in pdfler if re.search(r"tam", p, re.I)] or pdfler
        if not tam:
            log(f"   ER {r['donem']}: tam metin PDF bağlantısı yok")
            continue
        r["pdf"] = TCMB + re.sub(r"&?CACHEID=[^&]*", "", tam[0])
        t = pdf_metin(al(s, r["pdf"], ikili=True))
        gzip.open(f, "wt", encoding="utf-8").write(t)
        M[r["donem"]] = t
        log(f"   ER {r['donem']}: indirildi ({len(t)} karakter)")
    return M


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="site")
    ap.add_argument("--sadece-metin", action="store_true")
    a = ap.parse_args()
    cikti = os.path.join(a.site, "arastirma")
    veri = os.path.join(cikti, "data")
    os.makedirs(veri, exist_ok=True)
    s = requests.Session()
    s.headers.update({"User-Agent": UA})
    er, fir = takvim(s)
    log(f"Takvim: ER {er}  FİR {fir}")
    fl, el = fir_liste(s), er_liste(s)
    log(f"FİR son sayı: {fl[-1] if fl else '-'}")
    log(f"ER son: {el[-1] if el else '-'}")
    M = er_metinleri(s, el, os.path.join(cikti, "kaynak", "er"))
    log(f"ER metin: {sorted(M)}")


if __name__ == "__main__":
    main()
