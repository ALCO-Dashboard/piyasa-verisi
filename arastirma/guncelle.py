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
    h = re.sub(r"\s+", " ", h)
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


# ------------------------------------------------------------------ ER ayrıştırma
SAYI = r"-?\d+(?:,\d+)?"
sayi = lambda x: None if x in (None, "-", "") else float(x.replace(",", "."))


def er_tablo(t, no):
    """'Tablo 3.1.2' ya da 'Tablo 3.1.1': başlık satırındaki dönemler, her kalem için değer ve (önceki rapor) değeri.
    (İçindekiler'deki aynı adlı satır atlanır: ilk ayrıştırılabilen geçiş alınır.)"""
    for m in re.finditer(re.escape(f"Tablo {no}:"), t):
        r = _er_tablo(t[m.start():m.start() + 4000])
        if r:
            return r
    return None


def _er_tablo(blok):
    """Satır düzeni iki türlü olabiliyor: 'Kalem  1,0  2,0' / '(birim)  (0,9)  (1,8)' ya da değerler ayrı satırda, ad altında."""
    L = blok.split("\n")
    baslik = L[0].split(":", 1)[1].strip().rstrip("*").strip()
    kol, satir, bekleyen = None, [], None
    for x in L[1:]:
        if re.match(r"\s*\*", x) or "Enflasyon Raporu 20" in x and "|" in x:
            if kol and satir:
                break
            continue
        if kol is None:
            k = re.findall(r"20\d\d(?:-[IV]+)?", x)
            if k and not re.search(r"[a-zçğışöü]{3}", re.sub(r"20\d\d-[IV]+", "", x), re.I):
                kol = k
            continue
        if not x.strip():
            continue
        par = re.findall(r"\((" + SAYI + r"|-)\)", x)
        x2 = re.sub(r"\((?:" + SAYI + r"|-)\)", " ", x)
        duz_ = re.findall(r"(?<![\w(,])(" + SAYI + r")(?![\w),])", x2)
        metin = re.sub(r"\s+", " ", re.sub(r"(?<![\w(,])" + SAYI + r"(?![\w),])", " ", x2)).strip()
        if len(duz_) == len(kol) and metin:
            satir.append({"ad": metin.rstrip("*").strip(), "v": [sayi(v) for v in duz_]})
        elif len(duz_) == len(kol):
            bekleyen = [sayi(v) for v in duz_]
        elif metin and not par:
            if metin.startswith("(") and satir and "birim" not in satir[-1]:
                satir[-1]["birim"] = metin.strip("() ")
            elif bekleyen and not metin.startswith("("):
                satir.append({"ad": metin.rstrip("*").strip(), "v": bekleyen}); bekleyen = None
        if par and satir:
            satir[-1]["once"] = [sayi(v) for v in par][:len(kol)]
            if metin.startswith("("):
                satir[-1]["birim"] = metin.strip("() ")
    satir = [r for r in satir if "once" in r or len(satir) == 1]
    return {"baslik": baslik, "kol": kol or [], "satirlar": satir} if kol and satir else None


def bolum_32(t):
    """3.2 Orta Vadeli Görünüm bölümünün tahminleri anlatan başı (Grafik 3.2.1'e kadar)."""
    j = [m.end() for m in re.finditer(r"\n\s*3\.2\s+Orta Vadeli Görünüm", t)]
    if not j:
        return ""
    s = t[j[-1]:j[-1] + 5000]
    k = s.find("Grafik 3.2.1:")
    return re.sub(r"\s+", " ", s[:k if k > 0 else 3500])


def yuzdeler(x):
    return [sayi(v) for v in re.findall(r"yüzde (" + SAYI + ")", x)]


def er_tahmin(t, yil):
    """Yıl sonu enflasyon tahminleri {yıl: nokta}, tahmin aralıkları {yıl: [alt, üst]}, ara hedefler {yıl: değer}."""
    s = bolum_32(t)
    nokta, aralik, hedef = {}, {}, {}
    cumleler = re.split(r"(?<=\.)\s+(?=[A-ZÇĞİÖŞÜ0-9])", s)
    for c in cumleler:
        ara = "ara hedef" in c.lower()
        # "2024, 2025 ve 2026 yılları için sırasıyla yüzde 38, yüzde 14 ve yüzde 9"
        for m in re.finditer(r"((?:20\d\d,? )+ve 20\d\d) yıl(?:ları|ı)? için (?:ara hedefler )?sırasıyla ((?:yüzde " + SAYI + r"(?:,| ve)? ?)+)", c):
            yl, vs = re.findall(r"20\d\d", m.group(1)), yuzdeler(m.group(2))
            for y, v in zip(yl, vs):
                (hedef if ara else nokta).setdefault(int(y), v)
        # "2026 yılı için yüzde 24" / "2024 için yüzde 36"
        for m in re.finditer(r"(20\d\d)(?: yılı)? için yüzde (" + SAYI + ")", c):
            (hedef if ara else nokta).setdefault(int(m.group(1)), sayi(m.group(2)))
        if ara:
            continue
        # "2025 yılı sonunda orta noktası yüzde 24 olmak üzere, yüzde 19 ile yüzde 29 aralığında"
        for m in re.finditer(r"(20\d\d) yıl(?:ı)? sonunda ((?:orta noktası yüzde (" + SAYI + r") olmak üzere,? )?(?:[^.;]{0,60}?)yüzde (" + SAYI + r")(?: ile yüzde (" + SAYI + r") aralığında)?)", c):
            y = int(m.group(1))
            if m.group(5):
                aralik.setdefault(y, [sayi(m.group(4)), sayi(m.group(5))])
                nokta.setdefault(y, sayi(m.group(3)) if m.group(3) else round((sayi(m.group(4)) + sayi(m.group(5))) / 2, 1))
            else:
                nokta.setdefault(y, sayi(m.group(3)) if m.group(3) else sayi(m.group(4)))
        for m in re.finditer(r"(20\d\d) yılında yüzde (" + SAYI + ")", c):
            nokta.setdefault(int(m.group(1)), sayi(m.group(2)))
    nokta = {y: v for y, v in nokta.items() if y >= yil and v is not None}
    return nokta, {y: v for y, v in aralik.items() if y >= yil}, {y: v for y, v in hedef.items() if y >= yil}


def er_ara_hedef_genel(t, yil):
    """Ara hedefler Genel Değerlendirme'de de yazılır (2025-III'ten beri)."""
    s = re.sub(r"\s+", " ", t[:80000])
    h = {}
    for c in re.split(r"(?<=\.)\s+", s):
        if "ara hedef" not in c.lower():
            continue
        for m in re.finditer(r"((?:20\d\d,? )*(?:ve )?20\d\d) yıl(?:ları|ı)? için (?:ara hedefler )?(?:sırasıyla )?((?:yüzde " + SAYI + r"(?:’[a-zçğıöşü]+)?(?:,| ve)? ?)+)", c):
            for y, v in zip(re.findall(r"20\d\d", m.group(1)), yuzdeler(m.group(2))):
                if int(y) >= yil:
                    h[int(y)] = v
    return h


def er_ayristir(donem, t):
    yil = int(donem[:4])
    nokta, aralik, hedef = er_tahmin(t, yil)
    hedef = {**er_ara_hedef_genel(t, yil), **hedef}
    kapak = tarih_bul(t[:3000])
    return {"donem": donem, "tarih": kapak.isoformat() if kapak else None,
            "tahmin": {str(k): v for k, v in sorted(nokta.items())}, "aralik": {str(k): v for k, v in sorted(aralik.items())},
            "ara_hedef": {str(k): v for k, v in sorted(hedef.items())},
            "varsayim": er_tablo(t, "3.1.2"), "temel": er_tablo(t, "3.1.1")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="site")
    a = ap.parse_args()
    cikti = os.path.join(a.site, "arastirma")
    veri = os.path.join(cikti, "data")
    os.makedirs(veri, exist_ok=True)
    s = requests.Session()
    s.headers.update({"User-Agent": UA})
    yol_t = os.path.join(veri, "takvim.json")
    T = json.load(open(yol_t, encoding="utf-8")) if os.path.exists(yol_t) else {}

    # 1) rapor takvimi (TCMB yalnızca ileriki ~6 ayı yayımlar; geçmiş tarihler korunur)
    try:
        er, fir = takvim(s)
        T["er_takvim"] = sorted(set(T.get("er_takvim", [])) | set(er))
        T["fir_takvim"] = sorted(set(T.get("fir_takvim", [])) | set(fir))
        log(f"Takvim: ER {er}  FİR {fir}")
    except Exception as e:
        log(f"UYARI takvim okunamadı: {type(e).__name__}: {e}")

    # 2) FİR: son yayımlanan sayı; grafik verisi arastirma/fir.json (elle/yarı otomatik)
    fir_veri = json.load(open(os.path.join(KOK, "fir.json"), encoding="utf-8"))
    try:
        fl = fir_liste(s)
        if fl:
            T["fir_son"] = fl[-1]
            log(f"FİR son sayı {fl[-1]['sayi']}, sayfadaki veri sayı {fir_veri['meta']['sayi']}")
    except Exception as e:
        log(f"UYARI FİR listesi okunamadı: {type(e).__name__}: {e}")
    T["fir_veri_sayi"] = fir_veri["meta"]["sayi"]
    json.dump(fir_veri, open(os.path.join(veri, "fir.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

    # 3) ER
    yol_e = os.path.join(veri, "er.json")
    E = json.load(open(yol_e, encoding="utf-8")) if os.path.exists(yol_e) else {"raporlar": []}
    try:
        el = er_liste(s)
        M = er_metinleri(s, el, os.path.join(cikti, "kaynak", "er"))
        url = {r["donem"]: r for r in el}
        R = []
        for d in sorted(M, key=lambda d: (int(d[:4]), ROMA[d.split("-")[1]])):
            r = er_ayristir(d, M[d])
            r["url"] = url.get(d, {}).get("url")
            R.append(r)
            log(f"   ER {d}: tahmin {r['tahmin']} ara hedef {r['ara_hedef']} varsayım {bool(r['varsayim'])} temel {bool(r['temel'])}")
        if R:
            E = {"raporlar": R, "guncelleme": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
            T["er_son"] = {"donem": R[-1]["donem"], "tarih": R[-1]["tarih"], "url": R[-1]["url"]}
    except Exception as e:
        log(f"UYARI ER işlenemedi (önceki veri korunuyor): {type(e).__name__}: {e}")
    json.dump(E, open(yol_e, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    T["guncelleme"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    json.dump(T, open(yol_t, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    shutil.copy(os.path.join(KOK, "sayfa.html"), os.path.join(cikti, "index.html"))
    log("Araştırma raporları yazıldı.")


if __name__ == "__main__":
    main()
