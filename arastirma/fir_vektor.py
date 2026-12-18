"""FİR (ve benzeri TCMB raporları) PDF'indeki grafiklerin vektör çizimlerini sayısal veriye çevirmek için yardımcı.

Rapor veri eki yayımlamadığı için grafik serileri PDF'teki çizgilerden okunur. Bu betik her "Grafik X.Y.Z:" başlığı için
grafiğin alanını bulur; sol/sağ eksen etiketlerinden piksel→değer dönüşümünü (en küçük kareler) kurar; renkli çizgi ve
çubukları seri olarak ayırır; yatay eksen etiketlerini konumlarıyla verir. Çıktı, grafiği arastirma/fir.json'a işlemek
için ham malzemedir: tarih eşleştirmesi (aylık/haftalık ızgara) ve seri adları rapordaki lejanta bakılarak yapılır.

Sınırlar: iki sütunlu sayfalarda sağ sütun, sıfır çizgisi ortada olan grafikler, çubuk grafiklerde tarih eşleştirmesi ve
iki satırlı (ay / yıl) eksen etiketleri her zaman doğru çözülmez; çıktı her grafikte PDF görüntüsüyle karşılaştırılarak
doğrulanmalı, gerekirse değerler elle düzeltilmelidir (fir.json'da "yontem": "elle"/"etiket").

Kullanım (pdfplumber gerekir; TCMB'ye erişen bir ortamda, ör. GitHub Actions):
  python arastirma/fir_vektor.py rapor.pdf [--grafik IV.4.4 IV.4.5] > vektor.json
  python arastirma/fir_vektor.py rapor.pdf --liste            # yalnızca grafik başlıkları ve sayfaları
"""
import argparse, json, re, sys
from collections import defaultdict

import pdfplumber

SAYI = re.compile(r"^[-−–]?\d{1,3}(?:\.\d{3})*(?:,\d+)?$|^[-−–]?\d+(?:,\d+)?$")


def sayi(t):
    t = t.replace("−", "-").replace("–", "-").replace(".", "").replace(",", ".")
    return float(t)


def renk(c):
    if c is None:
        return None
    if isinstance(c, (int, float)):
        c = (c, c, c)
    c = tuple(round(float(x), 3) for x in c)
    if len(c) == 4:      # CMYK -> RGB
        k = c[3]
        c = tuple(round((1 - x) * (1 - k), 3) for x in c[:3])
    if len(c) == 1:
        c = (c[0],) * 3
    return c


def gri_mi(c):
    return c is None or (max(c) - min(c) < 0.06)     # siyah/gri: eksen, ızgara, çerçeve


def basliklar(sayfa):
    """'Grafik IV.4.4:' başlıkları ve konumları."""
    ws = sayfa.extract_words(keep_blank_chars=False, use_text_flow=True)
    B = []
    for i, w in enumerate(ws[:-1]):
        if w["text"] == "Grafik" and re.match(r"^[IVX]+\.\d+(?:\.\d+)?:?$", ws[i + 1]["text"]):
            sat = []
            for x in ws[i + 1:i + 16]:
                if abs(x["top"] - w["top"]) >= 3 or (sat and x["x0"] - sat[-1]["x1"] > 15):
                    break
                sat.append(x)
            sat = [x["text"] for x in sat]
            B.append({"id": ws[i + 1]["text"].rstrip(":"), "x0": w["x0"], "top": w["top"], "baslik": " ".join(sat[1:])})
    return B


def eksen_uydur(etiketler):
    """[(piksel, değer)] -> (a, b, en büyük sapma): değer = a*piksel + b; en az 2 etiket."""
    if len(etiketler) < 2:
        return None
    n = len(etiketler)
    my = sum(y for y, _ in etiketler) / n
    mv = sum(v for _, v in etiketler) / n
    sxx = sum((y - my) ** 2 for y, _ in etiketler)
    if sxx == 0:
        return None
    a = sum((y - my) * (v - mv) for y, v in etiketler) / sxx
    b = mv - a * my
    return a, b, round(max(abs(a * y + b - v) for y, v in etiketler), 4)


AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


def alan(sayfa, b, B):
    """Grafiğin kutusu: başlığın altından bir sonraki 'Kaynak:' satırına; yatayda başlığın sütunu."""
    orta = sayfa.width / 2
    yan = [x for x in B if x is not b and abs(x["top"] - b["top"]) < 3]
    sol, sag = (0, orta) if b["x0"] < orta - 20 else (orta, sayfa.width)
    if not yan:
        sol, sag = 0, sayfa.width
    ws = sayfa.extract_words()
    alt = min([w["top"] for w in ws if w["text"].startswith("Kaynak") and w["top"] > b["top"] + 20 and sol - 5 <= w["x0"] < sag] + [sayfa.height])
    return sol, b["top"] + 8, sag, alt


def x_etiketleri(sayfa, fx0, fx1, taban, y1):
    """Yatay eksen etiketleri; döndürülmüş metinde tek tek harfler aynı x'te üst üste durur ('O','c','a','2','4' -> 'Oca 24')."""
    cs = [c for c in sayfa.chars if fx0 - 25 <= c["x0"] <= fx1 + 25 and taban - 1 <= c["top"] <= min(y1, taban + 40) and c["text"].strip()]
    kume = defaultdict(list)
    for c in cs:
        kume[round(c["x0"])].append(c)
    out, kullanilan = [], set()
    for x, L in sorted(kume.items()):
        if len({round(c["top"]) for c in L}) >= 3 and max(c["x1"] - c["x0"] for c in L) < 9:
            L.sort(key=lambda c: c["top"], reverse=True)
            t = "".join(c["text"] for c in L)
            out.append((x + 2, re.sub(r"(?<=[A-Za-zçğıöşü])(?=\d)", " ", t)))
            kullanilan.update(id(c) for c in L)
    if not out:
        ws = [w for w in sayfa.extract_words() if fx0 - 25 <= w["x0"] and w["x1"] <= fx1 + 25 and taban - 1 <= w["top"] <= min(y1, taban + 25)]
        out = sorted(((w["x0"] + w["x1"]) / 2, w["text"]) for w in ws)
    return out


def ay_indeksi(t):
    m = re.match(r"^(Oca|Şub|Mar|Nis|May|Haz|Tem|Ağu|Eyl|Eki|Kas|Ara)\s*(\d{2,4})$", t.strip())
    if not m:
        return None
    y = int(m.group(2)); y = y + 2000 if y < 100 else y
    return y * 12 + AYLAR.index(m.group(1))


def grafik_oku(sayfa, b, B):
    x0, y0, x1, y1 = alan(sayfa, b, B)
    ws = [w for w in sayfa.extract_words() if x0 - 2 <= w["x0"] and w["x1"] <= x1 + 2 and y0 <= w["top"] <= y1]
    alanA = (x1 - x0) * (y1 - y0)
    # seriler: renkli çizgiler (son noktası bu sütunda olanlar), renkli dolgulu dikdörtgenler (arka plan değil)
    cizgiler, lejant, cubuk = [], [], []
    for o in sayfa.curves + sayfa.lines:
        c = renk(o.get("stroking_color"))
        if gri_mi(c):
            continue
        pts = o.get("pts") or [(o["x0"], o["top"]), (o["x1"], o["bottom"])]
        sag_uc = max(pts, key=lambda p: p[0])
        if not (x0 <= sag_uc[0] <= x1 + 6 and y0 <= sag_uc[1] <= y1):
            continue
        if len(pts) <= 2 and abs(pts[-1][0] - pts[0][0]) < 30 and abs(pts[-1][1] - pts[0][1]) < 1:
            lejant.append((c, pts[-1][0], (pts[0][1] + pts[-1][1]) / 2))
        else:
            cizgiler.append((c, pts))
    for o in sayfa.rects:
        c = renk(o.get("non_stroking_color"))
        if gri_mi(c) or not (x0 - 2 <= o["x0"] and o["x1"] <= x1 + 2 and y0 <= o["top"] and o["bottom"] <= y1 + 2):
            continue
        w, h = o["x1"] - o["x0"], o["bottom"] - o["top"]
        if w * h > alanA * 0.25:
            continue      # arka plan / çerçeve
        if w < 12 and h < 12 and abs(w - h) < 2:
            lejant.append((c, o["x1"], (o["top"] + o["bottom"]) / 2)); continue
        cubuk.append((c, o))
    # lejant: örnek çizginin/karenin sağındaki sözcükler
    adlar = {}
    for c, lx, ly in lejant:
        L = [w for w in ws if abs((w["top"] + w["bottom"]) / 2 - ly) < 4 and w["x0"] >= lx - 1]
        L.sort(key=lambda w: w["x0"]); ad = []
        for w in L:
            if ad and w["x0"] - ad[-1]["x1"] > 12:
                break
            ad.append(w)
        if ad:
            adlar.setdefault(c, " ".join(w["text"] for w in ad))
    # eksen etiket sütunları: sağ kenarı (sol eksen) ya da sol kenarı (sağ eksen) hizalı, alt alta en az 3 sayı
    sayilar = [w for w in ws if SAYI.match(w["text"]) and w["top"] > y0 + 8]
    def sutunlar(anahtar):
        k = defaultdict(list)
        for w in sayilar:
            k[round(w[anahtar] / 2)].append(w)
        return [L for L in k.values() if len({round(w["top"]) for w in L}) >= 3]
    solS = [L for L in sutunlar("x1") if L[0]["x1"] < x0 + (x1 - x0) * 0.35]
    sagS = [L for L in sutunlar("x0") if L[0]["x0"] > x0 + (x1 - x0) * 0.65]
    solL = min(solS, key=lambda L: L[0]["x1"]) if solS else []
    sagL = max(sagS, key=lambda L: L[0]["x0"]) if sagS else []
    # tik hizası: etiket ortası yerine yakınındaki gri yatay çizgi (ızgara / tik) kullanılır
    yatay = [o for o in sayfa.lines + sayfa.rects if o["bottom"] - o["top"] <= 1.2 and o["x1"] - o["x0"] >= 2 and x0 <= o["x0"] and o["x1"] <= x1 + 2
             and gri_mi(renk(o.get("stroking_color") if o["object_type"] == "line" else (o.get("non_stroking_color") or o.get("stroking_color"))))]
    def hiza(w):
        yc = (w["top"] + w["bottom"]) / 2
        c = [o["top"] for o in yatay if abs(o["top"] - yc) <= 3.5]
        return min(c, key=lambda y: abs(y - yc)) if c else yc
    solE = [(hiza(w), sayi(w["text"])) for w in solL]
    sagE = [(hiza(w), sayi(w["text"])) for w in sagL]
    fs, fr = eksen_uydur(solE), eksen_uydur(sagE)
    fx0 = max(w["x1"] for w in solL) + 2 if solL else x0
    fx1 = min(w["x0"] for w in sagL) - 2 if sagL else x1
    tumE = solL + sagL
    taban = max(w["bottom"] for w in tumE) + 1 if tumE else max([o["bottom"] for _, o in cubuk] + [y1 - 30])
    px0 = fx0
    xet = x_etiketleri(sayfa, fx0, fx1, taban, y1)
    # aylık eksen: etiket konumlarından x -> ay
    ay = [(x, ay_indeksi(t)) for x, t in xet if ay_indeksi(t) is not None]
    fx = eksen_uydur(ay) if len(ay) >= 2 else None
    tarih = lambda x: None if not fx else (lambda k: f"{k // 12}-{k % 12 + 1:02d}")(int(round(fx[0] * x + fx[1])))
    don = lambda f, y: None if not f else round(f[0] * y + f[1], 3)
    seriler = []
    for c, pts in cizgiler:
        P = [p for p in pts if px0 + 0.5 <= p[0] <= fx1 + 6]
        gizli = len(pts) - len(P)
        T = [tarih(x) for x, _ in P]
        if fx and len(P) >= 3:      # eşit aralıklı noktalar: son noktanın ayından geriye doğru sayılır (etiket konumu kayması düzelir)
            adim = sorted(P[i + 1][0] - P[i][0] for i in range(len(P) - 1))[len(P) // 2]
            ay_adim = max(1, round(adim * fx[0]))
            son = int(round(fx[0] * P[-1][0] + fx[1]))
            T = [(lambda k: f"{k // 12}-{k % 12 + 1:02d}")(son - ay_adim * round((P[-1][0] - x) / adim)) for x, _ in P]
        seriler.append({"ad": adlar.get(c), "renk": c, "tip": "cizgi", "gizli_nokta": gizli,
                        "noktalar": [{"x": round(x, 2), "t": t, "sol": don(fs, y), "sag": don(fr, y)} for (x, y), t in zip(P, T)]})
    gr = defaultdict(list)
    for c, o in cubuk:
        gr[c].append({"x": round((o["x0"] + o["x1"]) / 2, 2), "t": tarih((o["x0"] + o["x1"]) / 2),
                      "ust_sol": don(fs, o["top"]), "alt_sol": don(fs, o["bottom"]), "ust_sag": don(fr, o["top"]), "alt_sag": don(fr, o["bottom"])})
    for c, L in gr.items():
        seriler.append({"ad": adlar.get(c), "renk": c, "tip": "cubuk", "cubuklar": sorted(L, key=lambda r: r["x"])})
    return {"id": b["id"], "baslik": b["baslik"], "sayfa": sayfa.page_number, "alan": [round(v, 1) for v in (x0, y0, x1, y1)],
            "sol_eksen": {"etiket": solE, "uyum": fs}, "sag_eksen": {"etiket": sagE, "uyum": fr},
            "x_etiketleri": xet, "ay_ekseni": bool(fx), "seriler": seriler}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--grafik", nargs="*")
    ap.add_argument("--liste", action="store_true")
    a = ap.parse_args()
    pdf = pdfplumber.open(a.pdf)
    S = []
    for sayfa in pdf.pages:
        B = basliklar(sayfa)
        for b in B:
            if a.liste:
                S.append({"id": b["id"], "sayfa": sayfa.page_number, "baslik": b["baslik"]})
            elif not a.grafik or b["id"] in a.grafik:
                try:
                    S.append(grafik_oku(sayfa, b, B))
                except Exception as e:
                    S.append({"id": b["id"], "hata": f"{type(e).__name__}: {e}"})
    json.dump(S, sys.stdout, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
