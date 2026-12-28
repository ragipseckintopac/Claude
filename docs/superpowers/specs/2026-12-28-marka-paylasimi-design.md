# Paylaşım hazırla (marka kimliğiyle): tasarım

Durum: yön ve örnek görseller kullanıcıya 2026-12-28'de gösterildi, "Bu yönde devam et" dendi. Tasarım aynı gün onaylandı.

## Amaç

Butik sahibi mesajını yazsın, program kendi logosu, renkleri ve yazı tipiyle şık bir gönderi çıkarsın. Kullanıcının
sözü: "kişi kendi logosunu mesajını yazmak ister. yapay zeka ile şık görseller üretilip marka kimliği ile kolayca
paylaşılır." Program başka butiklere satılınca her biri kendi markasını görür.

**Hedef:** Marka bir kez girildikten sonra mesajdan gönderiye bir dakikadan kısa sürede geçmek.
**Hedef değil:** Canva gibi serbest çizim aracı olmak.
**Olursa başarısız sayılır:** bozuk logo ya da Türkçe harf, okunmayan yazı, her butikte aynı görünen sonuç.

## Yaklaşımlar

| Yol | Artısı | Eksisi |
|---|---|---|
| **A. Yerleşimi program yapar, yapay zekâ yalnızca arka planı çizer (seçilen)** | Logo ve yazı hep doğru, ücretsiz çalışır, sonradan düzeltilir | Tasarımları tek tek biz hazırlarız |
| B. Yapay zekâ bitmiş afişi çizer | En az iş | Logo ve Türkçe harf bozulabilir, düzeltilemez, her deneme ücretli |
| C. Serbest düzenleyici | Sınırsız | Şık sonuç kullanıcının becerisine kalır |

Çizim motoru (benim kararım): **Qt'nin kendi çizimi** (`QPainter`, arka planda `QImage`). Pillow el yazısı tipinde harf
birleşimini Windows'ta garanti etmiyor; web tabanlı motor programı çok büyütür.

## 1. Marka kimliği

Hesap başına bir tane (`brands/<profil>/brand.json`, `logo.png`). İlk kullanımda kendiliğinden, sonra **Marka…**
düğmesiyle açılır.

- **Logo:** PNG, JPG ya da WEBP. Fonu düz renkse saydamlaştırma önerilir ve sonucu gösterilir. Logo yoksa mağaza adı
  seçilen yazı tipiyle yazılır; logo zorunlu değildir.
- **Renkler:** koyu, açık ve vurgu. Logodan önerilir, üçü de değiştirilebilir.
- **Yazı tipi:** Zarif, Modern, El yazısı, Güçlü. Hepsi ticari kullanıma açık (OFL) ve Türkçe harfleri tam.
- **Sabit satır (isteğe bağlı):** "Sipariş için DM", telefon ya da adres.

## 2. Paylaşım hazırla

Üst menüde **Paylaşım hazırla**. Fotoğraf açık olması gerekmez; açıksa ürün olarak gelir.

```
Paylaşım hazırla                                         [Marka…]
 Konu:   İndirim · Yeni ürün · Yeni sezon · Duyuru · Özel gün
 Mesaj:  [Kışlıklarda %30 indirim            ]   Alt satır: [31 Ocak'a kadar]
 Fiyat:  [       ]     Ürün: [fotoğraf seç] [kaldır]
 ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐
 │   1    │ │   2    │ │   3    │ │   4    │     yazdıkça yenilenir
 └────────┘ └────────┘ └────────┘ └────────┘
 Seçilen:  [gönderi 4:5]  [hikâye 9:16]
   Üst satır · Vurgu · Alt yazı    Logo yeri ▾    [Renkleri değiştir]
   Arka plan: Düz · Yapay zekâ çizsin (≈5 sent)
                 [Vazgeç] [Hikâyeyi bilgisayara kaydet] [Kullan]
```

- **Mesaj** tek kutudur. Program `%30` ya da `749 ₺` gibi kısmı vurgu yapar, kalanı üst ve alt satıra böler. Yanlış
  bölerse üç satır elle düzeltilir.
- **Konu** boş mesaja örnek yazı koyar ve tasarımın süsünü seçer; kullanıcının yazdığını silmez.
- **Kullan:** gönderi görseli *Hazırladıklarım*'a düşer ve stüdyoda açılır. Paylaşmaz; Paylaş ve Planla eskisi gibidir.
- **Hikâye** bilgisayara kaydedilir. Hikâyeyi doğrudan paylaşma programda henüz yok, ayrı iştir.

## 3. Tasarımlar

| Ürün fotoğrafı varsa | Fotoğraf yoksa |
|---|---|
| Büyük rakam: vurgu arkada kocaman, ürün önünde | Yalnız yazı: dev vurgu ve renk dairesi |
| Vitrin: ürün kemerli çerçevede, yazı yan sütunda | Kutlama: el yazısı ve konfeti |
| Dergi kapağı: mağaza adı başlık | Çerçeve: ince çerçeve içinde ortalı duyuru |
| Fiyat etiketi: ürün, ad ve fiyat dairesi | Şerit: iki renk bölünmüş, büyük yazı |

- Ürün, *Yapay zekâ* bölümündeki araçla bilgisayarda kesilir. Araç inmemişse sorulur (178 MB). İndirilmezse ya da ürün
  kesilemezse fotoğraf kesilmeden çerçeve içinde kullanılır ve bu söylenir.
- Uzun yazı önce satıra bölünür, sonra küçülür. Hiçbir yazı kesilmez, ürünün ya da başka yazının üstüne binmez;
  sığmıyorsa "Mesajı kısalt" denir.
- Yazı rengi zeminle yeterince ayrışmıyorsa program markanın diğer rengini, o da olmazsa siyah ya da beyazı seçer.
  Logo zeminde kayboluyorsa altına açık ya da koyu bir plaka konur.
- Hikâyede üstteki 250 ve alttaki 340 piksele yazı konmaz; Instagram'ın düğmeleri orayı örter.

## 4. Yapay zekâ arka planı

- Ekli hesapla (Google, OpenAI, OpenRouter) ya da ücretsiz Cloudflare'la, konuya ve marka renklerine uygun **boş** bir
  arka plan çizilir. Yazı, logo ve ürün üstüne programda konur.
- Bu istekte ne ürün fotoğrafı ne logo gönderilir; yalnızca İngilizce sahne tarifi, konu ve renkler gider. Mesaj gitmez.
- Aynı arka plan dört tasarımda ve yazı değişince yeniden kullanılır; tekrar ücret çıkmaz.
- Yazının altına okunurluk için marka renginde yarı saydam zemin gelir.
- Kurallar eskisiyle aynı: bir basış bir istek, kendiliğinden yeniden deneme yok, belirsiz hatada "Ücret yazılmış
  olabilir". Ücreti ödenmiş arka plan önce diske yazılır ve sonraki açılışta da listede durur.

## Çalışan koda etkisi

Yok. Yeni eklenti: `instapaylas/addons/brand/`. Yalnızca eklentilerin kendi dosyalarına bağlanır (stüdyonun üst menüsü,
`ai/services.py`'ye yazıdan görsel isteği). Paylaşım çekirdeği ve korunan testler değişmez. Eklenti kurulamazsa program
eskisi gibi açılır.

## Kapsam dışı

Serbest sürükleme, video ve hareketli gönderi, birden çok ürünü tek görselde toplama, kaydedilmiş tasarımı sonradan
yeniden düzenleme, açıklama metnini yapay zekâya yazdırma, hikâyeyi doğrudan paylaşma.

## Test

- Her tasarım kısa, uzun ve Türkçe harfli yazılarla, logolu ve logosuz, iki boyutta: yazılar tuval içinde, birbirine ve
  ürüne binmiyor, renk ayrımı yeterli.
- Mesaj bölme, logodan renk önerisi, düz fonu saydamlaştırma ve hesap başına ayrı marka.
- Yapay zekâ istekleri sahte cevaplarla: tek istek, istekte mesaj ve logo yok, ödenmiş sonuç kaybolmuyor.
- Yazı tipleri derlenmiş Windows programında denenir. Bütün tasarımlara gündüz ve gece penceresinde gözle bakılır.

## Bu işte ayrıca

`docs/tasarim/yapay-zeka-*.png` içindeki örnek ürün fotoğrafının kullanım hakkı belirsiz; çizim bir ürünle değiştirilir.
