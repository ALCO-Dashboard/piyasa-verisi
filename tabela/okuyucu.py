"""Banka sayfası ayrıştırıcıları: id → {"f": fonksiyon(metin, ürün) → güncellenecek alanlar, "js": tarayıcıyla mı}.

Metin, sayfanın tarayıcıda görünen hâlidir (tablo hücreleri sekme, satırlar yeni satırla ayrılır).
Fonksiyon oranı bulamazsa None döndürür ya da hata verir: ürün o gün "son okuma" / "elle girildi" olarak kalır.
Bir bankanın sayfa düzeni değişirse yalnız o ürünün fonksiyonu düzeltilir.
"""
import copy
import re

KOVA = [32, 92, 181, 365]


def temiz(t):
    return t.replace("\xa0", " ").replace("​", "").replace(" ", " ")


def duz(t):
    """Tüm boşluklar tek boşluk (hücre / satır ayrımı önemsiz aramalar için)."""
    return re.sub(r"\s+", " ", temiz(t))


def oran(s):
    """'%42,50' · '42.00%' · '3.10%' · '45' → 42.5 / 42.0 / 3.1 / 45.0 (oranlarda nokta da ondalık ayıracı)."""
    s = re.sub(r"[%\s]", "", s)
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    return float(s)


def tutar(s):
    """'1.500.000' · '20.000.000,01' · '20.000TL' → sayı (nokta binlik, virgül ondalık)."""
    s = re.sub(r"[^\d.,]", "", s)
    return float(s.replace(".", "").replace(",", "."))


def ara(desen, t, bayrak=0):
    m = re.search(desen, t, bayrak)
    if not m:
        raise ValueError(f"desen bulunamadı: {desen[:60]}")
    return m


# ------------------------------------------------------------------ günlük hesaplar
ARALIK = re.compile(r"^(?:TL\s*)?([\d.]+(?:,\d+)?)\s*-\s*([\d.]+(?:,\d+)?|üzeri)\s*(?:TL)?$")
ORAN_H = re.compile(r"^%?\s*\d{1,2}(?:[.,]\d{1,4})?\s*%?$")
TUTAR_H = re.compile(r"^[\d.]+(?:,\d+)?(?:TL)?$")


def kademe_tablo(t, u):
    """Tutar aralığı · vadesiz (pasif) tutar · oran sütunları tablosu (ör. 10.000 - 99.999 TL | 10.000 TL | %42 | %38).
    Oran sütunları sırasıyla tanımdaki sütun adlarına eşlenir; sütun sayısı tutmazsa okunmaz."""
    K = u.get("kademeler") or {}
    adlar = list(((K.get("oran") or [{}])[0].get("oranlar") or {}).keys())
    if not adlar:
        return None
    bloklar, blok = [], []
    for satir in temiz(t).split("\n"):
        h = [c.strip() for c in satir.split("\t") if c.strip() and not c.strip().startswith("+%")]   # "+%1" ek faiz sütunu sayılmaz
        ar, ai = None, None
        for i, c in enumerate(h[:2]):
            m = ARALIK.match(c)
            if m:
                ar, ai = m, i
                break
        oranlar = [oran(c) for c in h if "%" in c and ORAN_H.match(c)]
        if ar and oranlar:
            pas = [c for j, c in enumerate(h) if j != ai and "%" not in c and TUTAR_H.match(c.replace(" ", ""))]
            if len(oranlar) != sum(1 for c in h if "%" in c):
                oranlar = []
            blok.append((tutar(ar.group(1)), None if ar.group(2) == "üzeri" else tutar(ar.group(2)), tutar(pas[0]) if pas else None, oranlar))
        elif blok:
            bloklar.append(blok); blok = []
    if blok:
        bloklar.append(blok)
    sec = next((b for b in bloklar if len(b) >= 3 and all(len(r[3]) == len(adlar) for r in b)), None)
    if not sec:
        return None
    pasif = [{"alt": a, "ust": b, "pasif": p} for a, b, p, _ in sec if p is not None]
    gr = []
    for a, b, _, o in sec:
        d = dict(zip(adlar, o))
        if gr and gr[-1]["oranlar"] == d:
            gr[-1]["ust"] = b
        else:
            gr.append({"alt": a, "ust": b, "oranlar": d})
    yeni = {"oran": gr, "pasif": pasif if len(pasif) == len(sec) else K.get("pasif")}
    return {"kademeler": yeni}


def tek_oran(u, v):
    """Kademe tablosu olmayan ürün: ilan edilen tek oran (seçili ve özet)."""
    s, o = dict(u.get("secili") or {}), dict(u.get("ozet") or {})
    s["oran"] = v; o["oran"] = v
    for k in ("bilesik", "efektif"):
        s.pop(k, None)
    return {"secili": s, "ozet": o}


def desen_oran(desen, bayrak=re.I):
    return lambda t, u: tek_oran(u, oran(ara(desen, duz(t), bayrak).group(1)))


def ziraatdinamik(t, u):
    L = re.findall(r"^([\d.]+)-([\d.]+)\t(\d+(?:,\d+)?)$", temiz(t), re.M)
    if len(L) < 3:
        return None
    o = {oran(x[2]) for x in L}
    if len(o) != 1:
        return None
    K = copy.deepcopy(u["kademeler"]); ad = list(K["oran"][0]["oranlar"])[0]
    K["oran"] = [{"alt": tutar(L[0][0]), "ust": tutar(L[-1][1]), "oranlar": {ad: o.pop()}}]
    return {"kademeler": K}


def ing_turuncu(t, u):
    d = duz(t)
    yeni = oran(ara(r"%(\d+(?:,\d+)?)['’]?(?:ye|ya|e|a) varan (?:güncel )?(?:Kampanya )?Faiz", d).group(1))
    m = re.search(r"Hoş Geldin Faizi oranları; TL['’]de %(\d+(?:,\d+)?)", d)
    hg = oran(m.group(1)) if m else None
    K = copy.deepcopy(u["kademeler"]); ilk = dict(K["oran"][0]["oranlar"])
    for k in K["oran"]:
        for ad, v in (("ING Mobil'den yeni müşteri", yeni), ("Hoş geldin", hg)):
            if v is not None and ad in k["oranlar"] and k["oranlar"][ad] == ilk.get(ad):
                k["oranlar"][ad] = v
    return {"kademeler": K}


def tombank(t, u):
    return tek_oran(u, oran(ara(r"Alt Limit Üst Limit\s+(\d+,\d+)%", duz(t)).group(1)))


# ------------------------------------------------------------------ vadeli (vade kovaları: 32 / 92 / 181 / 365 gün)
def vadeli_sonuc(u, vad, doviz=None):
    if not vad or "32" not in vad and len(vad) < 2:
        return None
    ilk = vad.get("32", next(iter(vad.values())))
    s = {"vadeler": vad, "oran": ilk, "efektif": ilk}
    o = {"vadeler": vad}
    if doviz:
        s["doviz"] = o["doviz"] = doviz
    elif (u.get("secili") or {}).get("doviz"):
        s["doviz"] = o["doviz"] = u["secili"]["doviz"]
    return {"secili": s, "ozet": o}


def kovala(araliklar):
    """[(alt gün, üst gün, oran)] → {32: .., 92: .., 181: .., 365: ..}: kovayı içeren ilk aralık."""
    v = {}
    for k in KOVA:
        x = next((o for a, b, o in araliklar if a <= k <= b), None)
        if x is not None:
            v[k] = x
    return v


def vadeli_str(v):
    return {str(k): x for k, x in v.items()}


def enpara(t, u):
    L = [x.strip() for x in temiz(t).split("\n") if x.strip()]
    hedef = 1e6
    for i, x in enumerate(L):
        m = re.match(r"^([\d.]+) - ([\d.]+) TL$", x) or re.match(r"^([\d.]+) TL ve üzeri$", x)
        if not m:
            continue
        a = tutar(m.group(1)); b = tutar(m.group(2)) if m.lastindex == 2 else float("inf")
        if a <= hedef <= b and all("%" in y for y in L[i + 1:i + 5]):
            r = [oran(y) for y in L[i + 1:i + 5]]          # 32 / 46 / 92 / 181 gün
            return vadeli_sonuc(u, vadeli_str({32: r[0], 92: r[2], 181: r[3]}))
    return None


def denizbank_vadeli(t, u):
    d = temiz(t)
    i = d.find("Türk Lirası"); j = d.find("Amerikan Doları", i)
    L = re.findall(r"(\d+)\s*-\s*(\d+) Gün\t(\d+[.,]\d+)%", d[i:j])
    return vadeli_sonuc(u, vadeli_str(kovala([(int(a), int(b), oran(o)) for a, b, o in L]))) if L else None


def ing_evadeli(t, u):
    L = re.findall(r"(\d+)\s*-\s*(\d+) gün %(\d+(?:,\d+)?)", duz(t))
    return vadeli_sonuc(u, vadeli_str(kovala([(int(a), int(b), oran(o)) for a, b, o in L]))) if L else None


def emlak_katilma(t, u):
    d = duz(t); ay = {"1 Ay": 32, "3 Ay": 92, "6 Ay": 181, "1 Yıl": 365}
    v, dv = {}, {"USD": {}, "EUR": {}}
    for ad, tl, usd, eur in re.findall(r"(1 Ay|3 Ay|6 Ay|1 Yıl) % TL (\d+,\d+) % USD (\d+,\d+) % EUR (\d+,\d+)", d):
        k = str(ay[ad]); v[k] = oran(tl); dv["USD"][k] = oran(usd); dv["EUR"][k] = oran(eur)
    return vadeli_sonuc(u, v, dv) if len(v) >= 2 else None


# ------------------------------------------------------------------ kredi (aylık akdi oran)
def kredi(aylik, vade=None, tut=None, tur=None):
    r = {"aylik": aylik}
    if vade:
        r["vade"] = vade
    if tut is not None:
        r["tutar"] = tut
    if tur:
        r["oran_turu"] = tur
    return r


def basla(t, u):
    m = ara(r"%\s*(\d+,\d+)\s*['’]?\s*(?:den|dan|ten|tan)\s+başlayan", duz(t), re.I)
    return kredi(oran(m.group(1)), tur="başlayan")


def ziraat_aralik(a, b):
    def f(t, u):
        return kredi(oran(ara(rf"{a}-{b} ay vade aralığında %(\d+,\d+)", duz(t)).group(1)), [a, b], None, "vade aralığı")
    return f


def ziraat_konut(t, u):
    m = ara(r"Konut Kredisi Tablosu.*?([\d.]+) TL (\d+) (\d+,\d+)", duz(t))
    return kredi(oran(m.group(3)), [int(m.group(2))] * 2, tutar(m.group(1)), "örnek tablo")


def satir12(desen, tur="örnek tablo"):
    """Örnek tabloda 12 ay satırı: desen (tutar, oran) gruplu."""
    def f(t, u):
        m = ara(desen, duz(t))
        g = m.groups()
        return kredi(oran(g[-1]), [12, 12], tutar(g[0]) if len(g) > 1 else None, tur)
    return f


def vakifbank_ihtiyac(t, u):
    m = ara(r"([\d.]+) TL 12 Ay (\d+,\d+)%", duz(t))
    return kredi(oran(m.group(2)), [12, 12], tutar(m.group(1)), "örnek tablo")


def garanti_ihtiyac(t, u):
    m = ara(r"([\d.]{5,}) (\d,\d{2})% (\d+)", duz(t))
    return kredi(oran(m.group(2)), [int(m.group(3))] * 2, tutar(m.group(1)), "örnek tablo")


def halkbank_tasit(t, u):
    m = ara(r"^([\d.]+)\t48\t(\d+,\d+)\t", temiz(t), re.M)
    return kredi(oran(m.group(2)), [48, 48], tutar(m.group(1)), "örnek tablo")


def akbank_konut(t, u):
    m = ara(r"120 Ay ([\d.]+) (\d+[.,]\d+)%", duz(t))
    return kredi(oran(m.group(2)), [120, 120], tutar(m.group(1)), "örnek tablo")


def turkiyefinans_ihtiyac(t, u):
    m = ara(r"^12\t(\d+,\d+)%", temiz(t), re.M)        # ilk tablo: sigortalı
    return kredi(oran(m.group(1)), [12, 12], None, "örnek tablo")


def hesaplayici(desen):
    def f(t, u):
        return kredi(oran(ara(desen, duz(t), re.I | re.S).group(1)), tur="hesaplama aracı")
    return f


J = lambda f: {"f": f, "js": True}   # noqa: E731  (sayfalar tarayıcıyla açılır: çoğu oran tablosu JS ile doluyor)

OKU = {
    # mevduat · günlük hesaplar
    "denizbank-kaptan": J(kademe_tablo),
    "yapikredi-sinirsiz": J(kademe_tablo),
    "alternatif-vov": J(kademe_tablo),
    "odeabank-oksijen": J(kademe_tablo),
    "ziraatdinamik-kazandiran": J(ziraatdinamik),
    "ing-turuncu": J(ing_turuncu),
    "qnb-kgh": J(desen_oran(r"%(\d+[.,]\d+)['’]?(?:ye|ya) varan tanışma")),
    "akbank-serbestplus": J(desen_oran(r"için %(\d+,\d+) faiz oranı")),
    "fibabanka-kiraz": J(kademe_tablo),
    "sekerbank-gecegunduz": J(desen_oran(r"%(\d+,\d+)['’]?(?:ye|ya) varan avantajlı tanışma")),
    "tombank-gunluk": J(tombank),
    # mevduat · vadeli
    "enpara-vadeli": J(enpara),
    "denizbank-vadeli": J(denizbank_vadeli),
    "ing-evadeli": J(ing_evadeli),
    "emlakkatilim-katilma": J(emlak_katilma),
    # kredi
    "ziraat-ihtiyac": J(ziraat_aralik(1, 12)),
    "ziraat-tasit": J(ziraat_aralik(37, 48)),
    "ziraat-konut": J(ziraat_konut),
    "vakifbank-ihtiyac": J(vakifbank_ihtiyac),
    "garanti-ihtiyac": J(garanti_ihtiyac),
    "akbank-ihtiyac": J(hesaplayici(r"Hayat Sigortalı \(Faiz Oranı %(\d+,\d+)\)")),
    "qnb-ihtiyac": J(hesaplayici(r"Aylık Faiz Oranı %(\d+,\d+)")),
    "denizbank-ihtiyac": J(basla),
    "hsbc-ihtiyac": J(basla),
    "sekerbank-ihtiyac": J(basla),
    "alternatif-ihtiyac": J(basla),
    "anadolubank-ihtiyac": J(basla),
    "ing-ihtiyac": J(satir12(r"Eşit Taksitli Kredi\*\* ([\d.]+) TL 12 [\d.,]+ TL %(\d+,\d+)")),
    "fibabanka-ihtiyac": J(satir12(r"([\d.]+) TL 12 %(\d+,\d+)")),
    "on-ihtiyac": J(satir12(r"([\d.]+) TL 12 (\d+,\d+)%")),
    "turkiyefinans-ihtiyac": J(turkiyefinans_ihtiyac),
    "kuveytturk-ihtiyac": J(hesaplayici(r"Aylık Kâr Oranı.{0,80}?%(\d+,\d+)")),
    "vakifkatilim-ihtiyac": J(hesaplayici(r"Kar Oranı %(\d+,\d+)")),
    "halkbank-tasit": J(halkbank_tasit),
    "akbank-konut": J(akbank_konut),
}
