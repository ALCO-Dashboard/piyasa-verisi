"""durum.json["bolum"]: sitenin alt sekmeleri için "veri imzası" ve imzanın en son değiştiği an.

Üst menüdeki "yeni veri" sayıları ve alt sekmelerdeki yeşil noktalar (ortak/ust.js) bunu kullanır: kullanıcının
tarayıcısı her alt sekmede en son gördüğü imzayı saklar; imza değiştiyse (yeni veri geldiyse) sekme "yeni" görünür.
Tek kaynağa bağlı sekmeler (TEFAS, BDDK haftalık, TÜFE…) doğrudan durum.json'daki son_veri'yi kullanır; burada yalnızca
birden çok veri dosyasından türetilen alt sekmeler hesaplanır. Yayımlanan site klasörünü okur, veri içermez.

Kullanım: python ortak/bolumler.py --site site
"""
import argparse, datetime as dt, json, os, re

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def oku(site, yol):
    try:
        return json.load(open(os.path.join(site, yol), encoding="utf-8"))
    except Exception:
        return None


def son_dolu(blok, anahtarlar):
    """{dates:[…], k:[…]} içinde verilen serilerin son dolu gözlem tarihi."""
    if not blok or not blok.get("dates"):
        return None
    D, son = blok["dates"], None
    for k in anahtarlar:
        v = blok.get(k)
        if not isinstance(v, list):
            continue
        i = max((j for j, x in enumerate(v) if x is not None), default=-1)
        if i >= 0 and (son is None or D[i] > son):
            son = D[i]
    return son


def ekonomi(site):
    E = oku(site, "makro/data/ekonomi.json") or {}
    a, c, y, t = E.get("aylik") or {}, E.get("ceyrek") or {}, E.get("yillik") or {}, E.get("tuik") or {}
    ak = [k for k in a if k != "dates"]
    tson = lambda ks: max([t[k]["dates"][-1] for k in ks if (t.get(k) or {}).get("dates")] or [None], key=lambda x: x or "")
    enb = lambda *x: max([v for v in x if v] or [None])
    return {
        "eko_buyume": enb(son_dolu(c, [k for k in c if k != "dates"]), son_dolu(y, [k for k in y if k != "dates"])),
        "eko_istihdam": tson(["isgucu", "genc", "atil"]),
        "eko_uretim": enb(tson(["sanayi", "hizmet", "insaat", "ticaret"]), son_dolu(a, ["kko"])),
        "eko_guven": son_dolu(a, [k for k in ak if k.startswith("tg")]),
        "eko_butce": son_dolu(a, [k for k in ak if k.startswith("b_")]),
        "eko_dis": son_dolu(a, [k for k in ak if not k.startswith(("b_", "tg")) and k != "kko"]),
    }


def tcmb_konulari():
    """bankacilik/sayfa.html'deki TOPICS: konu -> o konunun grafiklerinde kullanılan veri grubu kodları."""
    s = open(os.path.join(KOK, "bankacilik", "sayfa.html"), encoding="utf-8").read()
    i = s.find("const TOPICS = {")
    if i < 0:
        return {}
    j = s.find("\n};", i)
    blok = s[i:j]
    K, ad = {}, None
    for satir in blok.split("\n"):
        m = re.match(r"^  ([a-z_]+): \[", satir)
        if m:
            ad = m.group(1); K[ad] = set()
        if ad:
            for g in re.findall(r"\bg: \{([^}]*)\}", satir):
                K[ad].update(re.findall(r'"([A-Za-z0-9_.]+)"', g))
    return K


def tcmb(site):
    E = (oku(site, "bankacilik/data/evds.json") or {}).get("groups") or {}
    yv = oku(site, "bankacilik/data/yv.json") or {}
    E = {**E, **(yv.get("groups") or {})}
    out = {}
    for konu, kodlar in tcmb_konulari().items():
        d = [E[k]["dates"][-1] for k in kodlar if (E.get(k) or {}).get("dates")]
        out["tcmb_" + konu] = max(d) if d else None
    tb = [((oku(site, f"tabela/data/{t}.json") or {}).get("guncelleme") or "")[:10] for t in ("mevduat", "kredi")]
    tb = [x for x in tb if x]
    if tb:
        out["tcmb_faiz"] = "|".join([out.get("tcmb_faiz") or "", max(tb)])
    return out


def piyasa(site):
    B = oku(site, "makro/data/bbg.json") or {}
    S = oku(site, "makro/data/swap.json") or {}
    K = oku(site, "makro/data/borclanma.json") or {}
    sw = S.get("seri") or []
    kap = K.get("kap") or []
    kap_son = max([str(x.get("tarih") or x.get("t") or "") for x in kap if isinstance(x, dict)] or [""])
    borc = [K.get(k) for k in ("haftalik", "aylik", "bddk") if isinstance(K.get(k), str)]
    for k in ("haftalik", "aylik", "bddk"):
        v = K.get(k)
        if isinstance(v, dict) and v.get("dates"):
            borc.append(v["dates"][-1])
    return {
        "ps_bbg": (B.get("guncel") or "")[:10] or None,
        "ps_swap": (sw[-1].get("t") if sw and isinstance(sw[-1], dict) else None),
        "ps_borc": "|".join([max(borc) if borc else "", kap_son]) if (borc or kap_son) else None,
    }


def arastirma(site):
    T = oku(site, "arastirma/data/takvim.json") or {}
    return {"fir": str(T.get("fir_veri_sayi") or "") or None, "er": (T.get("er_son") or {}).get("donem")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="site")
    a = ap.parse_args()
    yol = os.path.join(a.site, "durum.json")
    try:
        D = json.load(open(yol, encoding="utf-8"))
    except Exception:
        D = {}
    B = D.get("bolum") or {}
    simdi = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    yeni = {}
    for f in (ekonomi, tcmb, piyasa, arastirma):
        try:
            yeni.update(f(a.site))
        except Exception as e:
            print(f"UYARI bölüm imzası ({f.__name__}): {type(e).__name__}: {e}")
    for k, e in list(D.items()):          # tek kaynaklı sekmeler: son_veri'nin gerçekten değiştiği an
        if isinstance(e, dict) and e.get("son_veri"):
            yeni["d:" + k] = e["son_veri"]
    for k, v in yeni.items():
        if not v:
            continue
        e = B.get(k) or {}
        if e.get("imza") != v:
            B[k] = {"imza": v, "degisti": simdi}
            print(f"   {k}: {e.get('imza')} -> {v}")
    D["bolum"] = B
    json.dump(D, open(yol, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Bölüm imzaları: {len(B)}")


if __name__ == "__main__":
    main()
