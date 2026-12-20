# Instagram Paylaşım Masaüstü Uygulaması — Tasarım

## Amaç
Kullanıcı bilgisayarındaki fotoğrafları seçip bir açıklama yazar, "Paylaş"a basar;
gönderi tanımlı Instagram hesabında (seckinbutika) yayınlanır. Telefona fotoğraf
aktarmadan, masaüstünden hızlı paylaşım.

## Hedefler
- "Görsel Yükle" butonu ile bir veya birden çok görsel seçmek (JPEG, PNG, WebP).
- Seçilen görsellerin önizlemesi, tek tek kaldırılabilmesi.
- Açıklama kutusu (en fazla 2200 karakter, sayaçlı).
- "Paylaş": 1 görsel → tekli gönderi, 2–10 görsel → kaydırmalı (carousel) gönderi.
- Paylaşım sırasında arayüz donmaz, durum gösterilir; sonuçta başarı ya da
  anlaşılır Türkçe hata mesajı.

## Kapsam dışı
- Video, Reels, hikâye, zamanlanmış paylaşım, birden çok hesap.
- Etiketleme, ortak yazar, yorum yönetimi.

## Olmaması gerekenler
- Aynı gönderinin çift basışla iki kez paylaşılması (Paylaş, iş bitene kadar kilitli).
- API anahtarının koda gömülmesi ya da repoya girmesi.
- Instagram şifresiyle gayriresmi giriş.

## Kısıtlar
- Paylaşım Windsor.ai üzerinden yapılır (Instagram hesabı Windsor'a bağlı,
  hesap ID: 17841480675685598).
- Windsor'da Settings → API Access altında yazma işlemleri açık olmalı.
- Instagram: JPEG, en fazla 8 MB, en-boy oranı 4:5 ile 1.91:1 arası;
  carousel 2–10 görsel; 24 saatte en fazla 100 API gönderisi.
- Windsor `upload_image` bağlantıları 30 dakika geçerli (yükle → hemen paylaş).

## Yaklaşımlar
1. **Python + PySide6 (seçilen).** Hafif, sade arayüz; Windows/Mac'te çalışır.
   Paketleme PyInstaller ile.
2. Electron. Daha zengin arayüz, ama ~100 MB kurulum. Kullanıcı Python'u seçti.

## Akış
1. Kullanıcı görselleri seçer → küçük önizlemeler (sırası seçilme sırası).
2. Paylaş'a basınca arka plan iş parçacığında:
   a. Her görsel Pillow ile hazırlanır: EXIF yönü düzeltilir, oran 4:5–1.91:1
      dışındaysa beyaz kenar eklenerek (kırpmadan) sınıra getirilir, JPEG'e
      çevrilir, 8 MB altına indirilir.
   b. Hazırlanan dosyalar Windsor `upload_image` ile yüklenir → herkese açık
      bağlantılar alınır.
   c. 1 görsel: `create_image_post` (image_url, caption);
      2–10 görsel: `create_carousel_post` (image_urls, caption).
3. Sonuç: "Paylaşıldı ✓" ve dönen gönderi bilgisi; form temizlenir.
   Hata: Windsor/Instagram mesajı Türkçe açıklamayla gösterilir, seçim korunur.

## Windsor API
- Uç nokta: `POST https://connectors.windsor.ai/instagram/actions?api_key=<ANAHTAR>`
- Gövde: `{"action": "...", "account": "<hesap ID>", "params": {...}}`
- `upload_image` dosya kabul eder; dosyaların REST üzerinden hangi biçimde
  gönderileceği (multipart alan adı vb.) dokümandan doğrulanmadı — geliştirmenin
  ilk adımı bunu Windsor dokümanından/deneyerek netleştirmek. Windsor API
  istemcisi tek bir modülde toplanır ki bu ayrıntı tek yerde değişsin.

## Ayarlar
- Ayarlar penceresi: Windsor API anahtarı ve Instagram hesap ID'si
  (varsayılan 17841480675685598).
- Kullanıcının kendi yapılandırma klasöründe saklanır (repoda değil).

## Arayüz taslağı
```
┌──────────────────────────────────────────┐
│ Instagram Paylaş — seckinbutika    [⚙]   │
├──────────────────────────────────────────┤
│ [ Görsel Yükle ]   3 görsel seçildi       │
│ ┌────┐ ┌────┐ ┌────┐                      │
│ │ ✕  │ │ ✕  │ │ ✕  │                      │
│ └────┘ └────┘ └────┘                      │
│ Açıklama:                                 │
│ ┌──────────────────────────────────────┐ │
│ │                                      │ │
│ └──────────────────────────────────────┘ │
│                               0 / 2200    │
│                         [   Paylaş   ]    │
│ Durum: Hazır                              │
└──────────────────────────────────────────┘
```

## Geliştiriciye bırakılanlar
- Proje düzeni, testler (Windsor çağrıları sahte istemciyle test edilir),
  hata metinlerinin ifadesi, paketleme betiği.

## Benim verdiğim kararlar (kullanıcı onayına sunuldu)
- Uygun olmayan oranlarda kırpma yerine beyaz kenar eklemek (ürün fotoğrafı
  bütün kalsın diye).
- Görsel sırası = seçilme sırası (sürükle-bırak sıralama yok).
- 10'dan fazla görsel seçilirse uyarı, Paylaş pasif.
