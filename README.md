# Instagram Paylaş

Bilgisayarındaki fotoğrafları seçip açıklama yazarak **seckinbutika** Instagram
hesabında paylaşmanı sağlayan masaüstü uygulaması. Paylaşım Windsor.ai üzerinden yapılır.

## Kurulum

Python 3.11 veya daha yenisi gerekir.

```bash
pip install -r requirements.txt
```

## Çalıştırma

```bash
python -m instapaylas
```

## İlk ayar (bir kez)

1. Windsor.ai'de **Settings → API Access** bölümüne gir, yazma işlemlerini (write actions) aç
   ve API anahtarını kopyala.
2. Uygulamada sağ üstteki **⚙** butonuna bas, API anahtarını yapıştır, **Kaydet**.
   Instagram hesap ID'si hazır gelir (`17841480675685598`).

Ayarlar bilgisayarında `~/.instapaylas/config.json` dosyasında saklanır.

## Kullanım

1. **Görsel Yükle** → fotoğrafları seç (JPEG, PNG, WebP). İstemediğini ✕ ile kaldır.
2. Açıklamayı yaz.
3. **Paylaş**. 1 görsel tekli gönderi, 2–10 görsel kaydırmalı (carousel) gönderi olur.

Uygulama fotoğrafları otomatik olarak Instagram'ın istediği biçime getirir: JPEG'e çevirir,
yönünü düzeltir, 8 MB altına indirir; oranı 4:5 ile 1.91:1 dışında kalanlara kırpmadan
beyaz kenar ekler.

## Sınırlar

- Gönderi başına 1–10 görsel, açıklama en fazla 2200 karakter.
- Instagram, API ile 24 saatte en fazla 100 gönderiye izin verir.
- Video, Reels ve hikâye bu sürümde yok.

## Tek dosyalık program oluşturma

```bash
pip install -r requirements-dev.txt
./build.sh        # Mac / Linux
build.bat         # Windows
```

Program `dist/` klasöründe oluşur.

## Geliştirme

```bash
pip install -r requirements-dev.txt
pytest
```
