# Araştırma Raporları: güncelleme notları

Sayfa: `arastirma/sayfa.html` (sitede `arastirma/index.html`, sekme "Araştırma Raporları"; `#fir` / `#er`).
İş akışı: `.github/workflows/arastirma.yml` (iş günleri 10:43 ve 15:43 TSİ, `arastirma/**` push'unda da çalışır).

## Yayım takvimi
- TCMB "PPK Toplantıları ve Rapor Takvimi" sayfası her çalıştırmada okunur → `data/takvim.json` (`er_takvim`, `fir_takvim`).
  TCMB bu takvimi yaklaşık 6 ay ileriye yayımlar; geçmiş tarihler dosyada birikir.
- Enflasyon Raporu yılda 4 kez: 2024'ten beri Şubat, Mayıs, Ağustos, Kasım (genellikle ayın 7-22'si, perşembe; 10:30).
  2023'e kadar Ocak, Nisan, Temmuz, Ekim sonu.
- Finansal İstikrar Raporu yılda 2 kez: Mayıs ve Kasım sonu (2023-2026: 18 May, 16 Kas, 31 May, 29 Kas, 30 May, 28 Kas, 22 May, 27 Kas).

## Enflasyon Raporu (tam otomatik)
`guncelle.py` her yeni raporun tam metin PDF'ini indirir (`kaynak/er/<dönem>.txt.gz`, yalnızca bir kez) ve
3.2 bölümünden yıl sonu tahminlerini/aralıklarını/ara hedefleri, Tablo 3.1.1 ve 3.1.2'yi okur → `data/er.json`.
Yeni raporda metin kalıbı değişirse iş akışı logunda `ER <dönem>: tahmin {}` gibi boş sonuç görünür; `er_tahmin`
ve `er_ara_hedef_genel` desenleri o raporun "3.2 Orta Vadeli Görünüm" paragrafına göre genişletilir.

## Finansal İstikrar Raporu (yarı otomatik)
Grafik verisi `arastirma/fir.json`'dadır (rapor veri eki yayımlamaz; seriler PDF'teki vektör çizimden okunur).
Yeni sayı yayımlanınca iş akışı `takvim.json`'a `fir_son.sayi` yazar ve sayfada "Yeni FİR yayımlandı" uyarısı çıkar.
Güncelleme adımları:
1. Yeni sayının tam metin PDF'i TCMB'den indirilir (rapor sayfasındaki "Tam Metin" bağlantısı). Bu oturumun ağı TCMB'ye
   erişemiyorsa indirme ve çıkarım bir deneme dalındaki GitHub Actions işinde yapılır, sonuç ayrı bir dala yazılıp okunur.
2. `python arastirma/fir_vektor.py rapor.pdf --liste` ile grafik listesi; `fir.json`'daki her grafik id'si için
   `python arastirma/fir_vektor.py rapor.pdf --grafik <id> ...` çıktısı alınır (eksen uyumu, lejant adları, ay eşleştirmesi).
   Grafik numaraları sayıdan sayıya değişebilir: başlığa göre eşleştirin.
3. Her grafikte `t`, `seriler[].v`, `son_gozlem`, `sayfa`, `hassasiyet` (eksen uyum hatası ve çizgi kalınlığı) güncellenir;
   referans çizgileri (ortalamalar) ve dipnotlar rapordaki metinden kontrol edilir. Yardımcının çözemediği grafikler
   (sağ sütun, sıfırı ortada olan eksen, çubuklar) PDF görüntüsüyle karşılaştırılarak elle tamamlanır.
4. `meta.sayi`, `meta.donem`, `meta.kaynak_url`, `meta.guncelleme` güncellenir; tablolar (`tablolar`) rapordan okunur.
5. Değişiklik PR olarak açılır; merge sonrası iş akışı sayfayı yeniler ve uyarı kalkar.
