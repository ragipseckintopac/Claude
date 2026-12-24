# InstaPaylaş: ticari ürüne geçiş planı

Tarih: 24 Aralık 2026 · Durum: onay bekliyor, kod yazılmadı

## 1. Karar: masaüstü mü, web mi?

**Öneri: önce masaüstü. Web, ancak müşteriler gerçekten isterse ikinci ürün olarak.**

| Konu | Masaüstü | Web |
|---|---|---|
| Bugünkü durum | Çalışıyor, gerçek paylaşımla doğrulandı | Sıfırdan yazılır |
| Aylık gider | Sunucu gerekmez | Sunucu, depolama, yedek, izleme |
| Müşterinin anahtarı | Kendi bilgisayarında kalır | Bizde durur, çalınırsa sorumluluk bizde |
| İndirilen fotoğraflar | Zaten o bilgisayarda | Ayrıca yüklenmeleri gerekir |
| Telefondan kullanım | Yok | Var |
| Bilgisayar kapalıyken planlı paylaşım | Yok (ara programın sunucusu yapabilir) | Var |
| Kurulum | Windows uyarısı çözülmeli | Gerekmez |
| Aylık abonelik satmak | Lisans denetimi yazılmalı | Daha kolay |

**Web'e geçiş ölçütü:** Deneme müşterilerinin yarısı "telefondan istiyorum" ya da "bilgisayarım
kapalıyken de paylaşsın" derse web sürümü ayrıca planlanır.

## 2. Piyasa

| Ürün | Ne yapıyor | Fiyat (kaynaklara göre) |
|---|---|---|
| Meta Business Suite | Instagram ve Facebook'ta planlama ve paylaşım | Ücretsiz |
| Buffer | Genel planlama | 3 kanal ücretsiz, kanal başına aylık yaklaşık 5–6 $ |
| Publer | Genel planlama | Hesap başına aylık yaklaşık 4 $ |
| Metricool | Planlama ve istatistik | 1 marka ücretsiz, 5 marka yaklaşık 22 $ |
| Later | Görsel ağırlıklı planlama | Aylık yaklaşık 19–25 $'dan başlıyor |
| Outfy | Mağaza ürünlerinden otomatik gönderi | Fiyat bulunamadı |
| Repost+ ve benzerleri | Başka hesabın gönderisini yeniden paylaşma (telefon) | Değişken |
| GaleriPost | Araç galerileri için Türkçe paylaşım | Ücretsiz indirme, içinde satın alma var |

Fiyatların çoğu üçüncü taraf yazılardan. Satış fiyatı belirlenmeden önce resmi sayfalardan bakılmalı.

**Sonuç:** Yalnızca "Instagram'da paylaşan program" olarak satmak zor, çünkü ücretsizi var.
Aramalarda "toptancı fotoğrafından butik gönderisine" akışını Türkçe ve tek yerde sunan bir ürün
çıkmadı. Fark yaratacak yer burası. GaleriPost aynı fikrin araç galerileri için yapılmış hali.

## 3. En büyük risk: fotoğrafların izni

- Başkasının ürün fotoğrafını izinsiz kullanmak telif ya da haksız rekabet nedeniyle tazminat
  doğurabilir. Kaynak göstermek izin yerine geçmiyor.
- Meta, Instagram'dan otomatik veri toplayanlara dava açtı. Davalılardan biri Türkiye'dendi.
- Bu yüzden programa **Instagram'dan otomatik fotoğraf indirme eklenmeyecek**. Yerine şunlar gelir:
  - **İndirilenler klasörünü izleme:** İzinli olarak indirdiğin fotoğraflar programda kendiliğinden görünür.
  - **Tedarikçi listesi:** Toptancının adı ve izin notu gönderiyle birlikte saklanır.
- Satıştan önce kullanım koşulları için bir avukata danışılmalı.

## 4. Ara program (sağlayıcı) seçenekleri

| | Windsor.ai (şimdiki) | Zernio | Upload-Post | Doğrudan Meta |
|---|---|---|---|---|
| Ücretsiz | 1 kaynak, 1 hesap | 2 hesap | Ayda 10 yükleme | Evet |
| Ücretli | Aylık 23 $ | Bir kaynağa göre hesap başına 6 $ | Yıllık ödemede aylık 16 $'dan | – |
| Bilgisayardan dosya yükleme | Çalışıyor | Var görünüyor, denenmeli | Belgelenmiş | Yok, görsel internette durmalı |
| Bizden istenen | Hiçbir şey | Hiçbir şey | Hiçbir şey | Meta incelemesi ve işletme doğrulaması |

- **Model: her müşteri kendi aboneliğini ve kendi anahtarını kullanır.** Windsor'un koşulları
  kullanımı "personal, limited to your internal business purposes" diye sınırlıyor. Müşterileri
  tek bir ortak hesapta toplamak buna aykırı görünüyor.
- Windsor yazma işlemlerinin her planda olduğunu söylüyor. Ücretsiz planda Instagram paylaşımının
  çalıştığı ve ticari kullanımımızın uygun olduğu **Windsor'a yazılı sorulmalı**.
- İkinci sağlayıcı olarak Zernio ve Upload-Post deneme hesabıyla sınanır, biri seçilir.

## 5. İki değişken: hesap ve ara program

**Bugün nerede sabit?**

| Yer | Durum |
|---|---|
| Hesap ID ve Windsor anahtarı | Ayarlar'dan değişiyor, ama varsayılan ID seckinbutika'nın |
| "seckinbutika" adı | Pencere başlığı, logo yazısı, bağlantı göstergesi ve önizlemede (2 yer) sabit |
| Ara program | Yalnızca Windsor. Pencere bağlantıyı dışarıdan alabiliyor, yani eklentiyle değiştirilebilir |

**Hedef:** Her hesap bir profil olur: görünen ad, kullanıcı adı, hesap ID, ara program, anahtar.

**İlk açılış sihirbazı:**
1. Ara programını seç (hangisine abonesin?).
2. Anahtarını yapıştır. Program bağlantıyı dener, ama hiçbir şey paylaşmaz.
3. Instagram hesabını seç ya da ID'sini gir, mağaza adını yaz.

**Kurallar:**
- Üst çubukta hesap seçici bulunur. Paylaşım sürerken kilitlidir.
- Yeni risk **yanlış hesapta paylaşım**. Birden fazla hesap varsa Paylaş düğmesi hedef adı yazar:
  "@seckinbutika hesabında paylaş". Geçmişten paylaşırken de hedef hesap gösterilir.
- Anahtarlar düz dosya yerine Windows'un güvenli kasasında saklanır.
- Şu anki ayarların kendiliğinden ilk profil olur, yeniden giriş yapman gerekmez.
- "Belki paylaşıldı" uyarısı ve otomatik tekrar yasağı her ara program için aynen geçerlidir.

**Çalışan koda etkisi:** Paylaşım çekirdeği (`windsor.py`, `publisher.py`, `images.py`, `config.py`)
değişmez. Profil, sihirbaz ve ara programlar eklenti olur. Sabit "seckinbutika" yazan
**5 görüntü satırı** (`main_window.py` içinde 3, `widgets.py` içinde 2) için bir kerelik izin gerekir.

## 6. Aşamalar

| Aşama | Ne çıkar | Bitti sayılması için |
|---|---|---|
| 0. Hazırlık | Depo gizli yapılır, Windsor'a yazılı soru, 3–5 deneme butiği | Yazılı cevap ve deneme listesi var |
| 1. Kişiselleştirme | Profiller, sihirbaz, hesap seçici, güvenli anahtar | Başka bir butik senin yardımın olmadan kurup paylaşır |
| 2. İkinci ara program | Zernio ya da Upload-Post | Aynı gönderi iki ara programla da çıkar |
| 3. Kurulum | Kurulum dosyası, simge, otomatik güncelleme, Microsoft Store başvurusu | Store'dan uyarısız kurulur |
| 4. Butik akışı | Klasör izleme, tedarikçi listesi, fiyat ve beden şablonu | Fotoğraftan gönderiye geçiş belirgin hızlanır |
| 5. Satış | Deneme süresi, lisans, kullanım koşulları, KVKK metni | İlk ücretli müşteri |
| 6. Planlama | Çoklu ve zamanlanmış paylaşım | Yol haritasındaki kararlarla |

Aşama 1 bitmeden satış başlamaz. Fiyat, deneme butiklerinin cevabına göre 5. aşamada belirlenir.

## 7. Doğrulanamayanlar

- Zernio ve Upload-Post sayfaları buradan açılamadı. Bilgiler arama sonuçlarından.
- Meta belgeleri de arama sonuçlarından okundu. Günlük paylaşım sınırı için güncel kılavuz 100,
  eski sayfalar 50 diyor.
- Türkiye pazarı için yalnızca iki arama yapıldı, gözden kaçan yerli rakip olabilir.

## Kaynaklar

- Windsor fiyat: https://windsor.ai/pricing/ · koşullar: https://windsor.ai/terms-of-service/
- Meta paylaşım: https://developers.facebook.com/documentation/instagram-platform/content-publishing
- Meta inceleme: https://developers.facebook.com/documentation/instagram-platform/app-review
- Zernio: https://zernio.com/ · https://docs.zernio.com/platforms/instagram · https://zernio.com/blog/ayrshare-alternative.md
- Upload-Post: https://docs.upload-post.com/api/upload-photo · https://www.upload-post.com/how-to/automate-instagram-posts/
- Planlama araçları: https://resources.rework.com/tools/social-media/later-vs-metricool-vs-buffer · https://postfa.st/blog/best-social-media-schedulers
- Outfy: https://www.outfy.com/blog/tr/instagram-otomasyonu/ · GaleriPost: https://apps.apple.com/app/galeripost/id6760097963
- Repost+: https://apps.apple.com/us/app/id1477820240
- Fotoğraf hakları: https://hukukcularevi.com/fotograf-gorsel-izinsiz-kullanimi-telif-uc-kat-bedel-icerik-kaldirma-portre-hakki-fsek-4-68-84-86-ek-4/
- Meta davaları: https://about.fb.com/news/2022/07/actions-against-scraping-for-hire/
