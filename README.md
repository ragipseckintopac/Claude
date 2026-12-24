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

## Kayıtlı açıklamalar

Açıklama kartındaki **Kayıtlı açıklamalar** düğmesi, açıklama kutusunun yanında bir liste açar.

- Listeden bir açıklamaya tıklarsan açıklama kutuya gelir. Kutu doluysa program önce sorar: "Değiştir", "Sona ekle" ya da "Vazgeç".
- **+ Yeni** ile yeni açıklama eklersin. Bir satırın üzerine gelince düzenleme (kalem) ve silme (çöp) simgeleri çıkar.
- Başarıyla paylaşılan açıklama, listede yoksa kendiliğinden listeye eklenir.

## Geçmiş

Üstteki saat simgesi, bu programla yaptığın paylaşımları küçük resimleriyle gösterir.

- **Hemen paylaş:** Onay sorar, sonra aynı gönderiyi hemen paylaşır. Ana ekrandaki yarım işine dokunmaz.
- **Düzenle ve paylaş:** Görselleri ve açıklamayı ana ekrana getirir. Değiştirip normal **Paylaş** ile paylaşırsın.
- **⋯ → Sil:** Kaydı ve görsellerinin kopyasını siler.

Görsellerin bir kopyası saklandığı için, orijinal dosyayı silsen bile tekrar paylaşabilirsin.

## Etiket grupları

Açıklama kutusunun altındaki **+ Etiket grubu** düğmesiyle sık kullandığın etiketleri ya da sabit
cümleleri (örneğin "Sipariş için DM 📩") bir ada kaydedersin. Sonra o gruba tek tıklayınca içeriği
açıklamanın sonuna eklenir:

- Açıklamada zaten olan etiketler ve cümleler ikinci kez eklenmez.
- Toplam etiket 30'u geçecekse önce sorulur.
- Bir gruba sağ tıklayınca **Düzenle** ve **Sil** çıkar.

## Otomatik taslak

Seçtiğin görseller ve yazdığın açıklama birkaç saniyede bir kendiliğinden kaydedilir. Program kapansa
ya da elektrik gitse bile, bir sonraki açılışta yarım kalan gönderi ekrana geri gelir.

- Bu arada silinmiş bir fotoğraf varsa atlanır ve kaç tanesinin bulunamadığı söylenir.
- Gönderi başarıyla paylaşılınca taslak kendiliğinden silinir.
- Gönderi daha önce paylaşılmaya çalışıldıysa (paylaşım sırasında kapanma ya da cevabı belirsiz bir hata), paylaşmadan önce Instagram'da kontrol etmen için uyarı çıkar.
- Fotoğrafların kopyası alınmaz, yalnızca yerleri hatırlanır.

## Gece / gündüz modu

Üstteki güneş/ay simgesinden **Gündüz**, **Gece** ya da **Sistemle aynı** seçilir. Seçimin hatırlanır.

## Veriler nerede?

Ayarlar, kayıtlı açıklamalar, etiket grupları, taslak, geçmiş ve görsel kopyaları senin bilgisayarında `~/.instapaylas/` klasöründe durur. Windows'ta bu klasör `C:\Users\<ad>\.instapaylas` olur.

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
