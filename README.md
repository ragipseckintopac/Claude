# Instagram Paylaş

Bilgisayarındaki fotoğrafları seçip açıklama yazarak Instagram hesabında paylaşmanı sağlayan
masaüstü uygulaması. Paylaşım, abone olduğun ara program (Windsor.ai) üzerinden yapılır.

## Kurulum

Python 3.11 veya daha yenisi gerekir.

```bash
pip install -r requirements.txt
```

## Çalıştırma

```bash
python -m instapaylas
```

## İlk kurulum (bir kez)

Program ilk açılışta 3 adımlık bir sihirbaz gösterir:

1. **Ara program:** Abone olduğun servisi seç (şimdilik Windsor.ai).
2. **API anahtarı:** Windsor.ai'de **Settings → API Access** bölümünde yazma işlemlerini (write actions)
   aç, anahtarı kopyalayıp yapıştır ve **Bağlantıyı dene**'ye bas. Deneme hiçbir şey paylaşmaz.
3. **Instagram hesabı:** Listeden hesabını seç, mağaza adını yaz, **Bitir**.

Hesap listesi alınamazsa hesap ID'si elle yazılabilir. Programı eskiden beri kullanıyorsan sihirbaz
çıkmaz: mevcut hesabın ve anahtarın kendiliğinden yeni düzene taşınır.

## Hesaplar

Üstteki kişi simgesinden hesap değiştirir, **Hesap ekle** ya da **Hesapları yönet** dersin.

- Hesap değişince ekrandaki görseller ve açıklama kalır.
- Birden fazla hesap varsa Paylaş düğmesinde gönderinin gideceği hesap yazar. Geçmişten paylaşırken de hedef hesap gösterilir.
- Kayıtlı açıklamalar, etiket grupları ve taslak bütün hesaplarda ortaktır.
- Hesabı silmek anahtarını da siler. Geçmiş ve Instagram'daki gönderiler kalır.

API anahtarları işletim sisteminin güvenli kasasında saklanır (Windows Kimlik Bilgileri Yöneticisi,
Mac'te Anahtar Zinciri). Kasa kullanılamazsa yeni anahtar yalnızca program açıkken hatırlanır.

## Stüdyo

Program stüdyo görünümüyle açılır. Sağ üstteki düğmeler hesap, renk, gece/gündüz ve ayarlar içindir.

**Sol: fotoğraflar.** **+ Ekle → Klasör seç** ile ürün fotoğraflarının klasörünü bir kez seçersin; program
hatırlar ve klasöre yeni eklenenleri kendiliğinden gösterir. Fotoğrafa tıklayınca ortaya gelir, sağ üstündeki
yuvarlağa tıklayınca gönderiye eklenir ya da çıkar. *Hazırladıklarım* bölümünde düzenlediğin görseller
(sağ tıkla silinir), *Şablonlar* bölümünde tek tıkla uygulanan düzenler durur.

**Orta: düzenleme.** Çerçeveyi sürükleyerek taşı, köşesinden ya da fare tekerleğiyle büyütüp küçült. Oranı
**Kırp** ile seç: kare, dikey 4:5, özgün ya da hikâye 9:16. **Yazı** ile görselin üstüne yazı koy ve sürükle.
Altı stil, stil gücü, ışık, kontrast ve canlılık ayarı bilgisayarında çalışır: ücretsizdir ve internete görsel
göndermez. **Önce / sonra** düğmesini basılı tutunca asıl fotoğraf görünür.

**Sağ: önizleme ve paylaşım.** Gönderi ve hikâye aynı anda görünür; birine tıklayınca ortada o düzenlenir.
**Gönderiye ekle** dedikten sonra **Paylaş**'a basarsın. **Bilgisayara kaydet** ile gönderi ve hikâye görselini
bir klasöre alabilirsin; hikâyeyi Instagram'a telefondan kendin yüklersin.

- Klasöründeki asıl fotoğraflar hiç değiştirilmez.
- Ortadaki görseli eklemeden Paylaş'a basarsan program önce sorar.
- Sol üstteki yuvarlağa tıklayıp profil fotoğrafını bir kez seçebilirsin (her hesap için ayrı).
- Palet simgesinde altı renk vardır: Mavi, Mercan, Lavanta, Turkuaz, Fuşya, Klasik.
- iPhone'un HEIC fotoğrafları bu sürümde açılmaz; klasörde varsa sayısı söylenir.
- Eski ekrana **Klasik görünüm** ile dönersin, oradan **Stüdyo** ile geri gelirsin. Yarım işin ikisinde de
  aynıdır. Ekranı 1180 pikselden dar bilgisayarlarda program klasik görünümle açılır.

## Paylaşım hazırla (kendi markanla)

1. Stüdyoda üstteki **Paylaşım hazırla**'ya bas. İlk seferde marka penceresi açılır: logonu seç, renkler logodan
   önerilir, yazı tipini ve istersen sabit satırı ("Sipariş için DM") gir. Her Instagram hesabının markası ayrıdır.
2. Konuyu seç, mesajını yaz. Dört tasarım yazdıkça yenilenir. İstersen ürün fotoğrafı, fiyat ve ek bilgi ekle.
3. **Kullan** dersen görsel stüdyoda açılır; gönderiye katar, paylaşır ya da planlarsın. **Hikâyeyi bilgisayara
   kaydet** ayrı bir 9:16 görsel verir. Stüdyodaki hikâye önizlemesi hazır tasarımı yanlardan kırpar, onu kullanma.

- Hesapsız ve ücretsiz çalışır. Ürünü fonundan ayıran araç bir kez iner (178 MB); indirmezsen fotoğraf çerçeve
  içinde kullanılır.
- İstersen arka planı yapay zekâ çizer (Google, OpenAI yaklaşık 5 sent; Cloudflare ücretsiz). Firmaya yalnızca konu
  ve renkler gider; mesajın, logon ve ürünün gitmez. Çizilen arka plan saklanır, yeniden ücret ödemezsin.
- Programla gelen yazı tipleri ticari kullanıma açıktır (OFL).

## Yapay zekâ ile hazırla

1. Stüdyoda bir ürün fotoğrafı aç, araç çubuğundaki **Yapay zekâ**'ya bas.
2. Sahneyi ve boyutu seç, **Hazırla**'ya bas. Sonuç aslıyla yan yana gelir: **Kullan**, **Yeniden dene** ya da **Vazgeç**.
3. **Kullan** dersen görsel stüdyoda açılır; yazısını ekler, sonra gönderiye katarsın.

| Yol | Ücret | Fotoğraf nereye gider |
|---|---|---|
| Stüdyo fonları | Ücretsiz, hesap gerekmez. İlk kullanımda 178 MB'lık kesme aracı iner | Bilgisayarından çıkmaz |
| Butik içi, Sokak gibi sahneler, ücretsiz Cloudflare hesabıyla | Ücretsiz, günlük sınırı var | Çıkmaz; Cloudflare yalnızca boş sahneyi çizer |
| Google Gemini, OpenAI | Görsel başına yaklaşık 5 sent | Seçtiğin firmaya |
| OpenRouter | Seçtiğin modele göre | OpenRouter'a ve modelin firmasına |

- Hesabı pencerenin içindeki **Hesaplar…** ile eklersin; anahtarı yapıştırınca firması tanınır. ChatGPT Plus ya da
  Gemini aboneliği doğrudan kullanılamaz, aynı hesapla ayrı bir anahtar alınır.
- Program hiçbir hatada kendiliğinden yeniden denemez. "Ücret yazılmış olabilir" derse önce firmanın sayfasına bak.
- Ürünün rengini ve desenini aslıyla karşılaştır: ücretli modeller küçük ayrıntıları değiştirebilir.
- Başkasının fotoğrafını yapay zekâyla değiştirmek telif iznini gereksiz kılmaz.

## Planla

1. Stüdyoda gönderini hazırla, **Planla**'ya bas, gün ve saati seç.
2. Üstteki **Planlananlar** listesinden saati değiştirebilir, düzenleyebilir, silebilir ya da hemen paylaşabilirsin.
3. Bekleyen plan varken pencereyi kapatınca program saatin yanında çalışmaya devam eder. Tamamen
   kapatmak için simgeye sağ tıkla, **Çıkış** de.

Saatinde paylaşılması için bilgisayar açık ve uyanık olmalı. 10 dakikadan fazla geciken gönderi kendiliğinden
paylaşılmaz, sana sorulur. Sonucu belli olmayan gönderi yeniden gönderilmez; önce Instagram'da kontrol edersin.

## Klasik görünüm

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

Hesap listesi (anahtarlar hariç), kayıtlı açıklamalar, etiket grupları, taslak, geçmiş, stüdyoda hazırlanan görseller (`studio/`), şablonlar, profil fotoğrafları (`avatars/`) ve görsel kopyaları senin bilgisayarında `~/.instapaylas/` klasöründe durur. Windows'ta bu klasör `C:\Users\<ad>\.instapaylas` olur.

## Sınırlar

- Gönderi başına 1–10 görsel, açıklama en fazla 2200 karakter.
- Instagram, API ile 24 saatte en fazla 100 gönderiye izin verir.
- Video, Reels ve hikâyeyi doğrudan paylaşmak bu sürümde yok (hikâye görseli bilgisayara kaydedilebilir).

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
