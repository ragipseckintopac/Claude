# Yol Haritası ve Kaldığımız Yer

Son güncelleme: 2026-12-28

## Bitenler

| Sürüm | Ne geldi | Belgeler |
|---|---|---|
| 1 | Görsel seç, açıklama yaz, Windsor.ai üzerinden Instagram'da paylaş. Paylaşım gerçek kullanımda doğrulandı. | `docs/superpowers/specs/2026-12-20-instagram-paylasim-design.md` |
| 2 | Yeni arayüz: sürükle-bırak, sıralama, Instagram önizlemesi, adım göstergesi | `…/2026-12-20-yeni-arayuz-design.md` |
| 3 | Kayıtlı açıklamalar, Geçmiş (Hemen paylaş / Düzenle ve paylaş / Sil), gece/gündüz modu (kullanıcının paletleri) | `…/2026-12-20-aciklama-gecmis-tema-design.md` |
| 4 | Etiket grupları ve otomatik taslak (eklenti olarak, çalışan koda dokunmadan) | `…/2026-12-24-etiket-gruplari-taslak-design.md` |
| 5 | Kişiselleştirme: hesap profilleri, kurulum sihirbazı, hesap seçici, güvenli anahtar kasası (ticari planın 1. aşaması) | `…/2026-12-24-kisisellestirme-design.md` |
| 6 | Stüdyo görünümü: klasör, düzenleme, stiller, şablonlar, gönderi ve hikâye önizlemesi, profil fotoğrafı, altı renk paleti | `…/2026-12-25-studyo-gorunumu-design.md` |
| 7 | Planla: saatinde paylaşma, Planlananlar listesi, saatin yanında çalışma, programın tek kopyası | `…/2026-12-25-planla-design.md` |
| 8 | Yapay zekâ ile hazırla: ürünü yeni sahneye taşıma; ücretsiz yol (bilgisayarda kesme) ve Google, OpenAI, OpenRouter, Cloudflare hesapları | `…/2026-12-28-yapay-zeka-design.md` |
| 9 | Paylaşım hazırla: mesajdan, kendi logosu, renkleri ve yazı tipiyle dört hazır tasarım; isteğe bağlı yapay zekâ arka planı | `…/2026-12-28-marka-paylasimi-design.md` |

### Sırada (kullanıcıyla konuşulan sıra)

1. **Planla'nın devamı:** program kapalıyken Windows bildirimi (kullanıcı istemişti) ve Windows açılınca kendiliğinden başlama.
2. Sonra: son gönderilerim bölümü, hikâyeyi doğrudan paylaşma (Windsor `create_story`), HEIC desteği.

- Çalışma dalı: `claude/serene-wozniak-i51tm9`. Kullanıcı ana dala almak yerine dalı olduğu gibi bırakmayı seçti.
- Son Windows derlemesi: https://github.com/ragipseckintopac/Claude/actions/runs/52401916313 (Artifacts kısmında).
- Ticari plan ve sıradaki aşamalar: `docs/TICARI-PLAN.md`.

Planla'da ertelenen küçükler (hiçbiri iki kez paylaşıma yol açmaz):

- Ham fotoğraflı plan düzenlenip stüdyoda yeniden hazırlanırsa, program kapanıp açıldıktan sonra o görselin
  yazısı ve kırpması değiştirilemez; hazır görselin kendisi durur (`PlanStore.clean` stüdyo kaynaklarına bakmıyor).
- Mac'te pencere gizliyken Dock simgesine tıklamak pencereyi açmaz; üst çubuktaki simge açar (denenmedi).
- Plan paylaşılırken işletim sistemi kapanırsa günlüğe zararsız bir hata düşer; plan açılışta "Belirsiz" olur.

Gerçek Windows'ta kullanıcının deneyeceği (burada denenemez): saatin yanındaki simge ve bildirimler, pencere
kapatılınca küçülme, bekleyen plan varken Windows'u kapatma, programı ikinci kez açma, uykudan uyanma.

Yapay zekâda **hiçbir firma gerçek anahtarla denenmedi**; istek biçimleri firmaların belgesinden yazıldı ve sahte
cevaplarla sınandı. İlk gerçek denemeyi kullanıcı yapacak. Bilgisayarda kesme gerçek modelle denendi.

Yapay zekâda ertelenen küçükler:

- Çok dar çekilmiş fotoğrafta kabarık saçın ya da ince ayrıntının bir kısmı kesilebilir (aracın sınırı).
- Disk tam dolarsa ücreti ödenmiş görsel kaydedilemez; kullanıcıya söylenir ama görsel kurtarılamaz.
- `ai.json` bozulursa hesap listesi uyarısız boşalır; anahtarlar kasada durur, hesap yeniden eklenir.
- Saatin yanındaki simge yoksa kapatma sorusu iki kez çıkabilir.

Paylaşım hazırla'da ertelenen küçükler:

- Hazır tasarım stüdyoda açılınca hikâye önizlemesi yanlardan kırpar; doğru hikâye pencerenin kendi düğmesinden çıkar.
- Çizilen arka planlar listeden silinemiyor ve bütün hesaplarda ortak görünüyor.
- Cloudflare günlük sınır mesajı stüdyo fonlarından söz ediyor; bu pencerede yersiz.
- Çok geniş logo küçük kalıyor; 16 bit gri PNG logo beyaz kutu olarak açılıyor.
- Kesme aracı inmişse ürün hep kesiliyor; kesimi beğenmeyen, fonlu fotoğrafa dönemiyor.
- Hesap eklenmeden girilen marka, hesap eklenince yeniden soruluyor.
- Windows'ta logo o an okunuyorsa kayıtta yanlışlıkla disk uyarısı çıkabilir; yeniden denemek yeter.
- Çizim hata verirse o sırada bekleyen yeni çizim başlamıyor (gerçek girdiyle görülmedi).

Ekran görüntüleri `docs/tasarim/` klasöründe:
- `uygulama-gunduz.png`
- `uygulama-gece.png`
- `gecmis-gunduz.png`
- `gecmis-gece.png`
- `etiket-gunduz.png`
- `etiket-gece.png`
- `sihirbaz-gunduz.png`, `sihirbaz-gece.png`
- `hesaplar-gunduz.png`, `hesaplar-gece.png`
- `studyo-gunduz.png`, `studyo-gece.png`
- `planla-gunduz.png`, `planla-gece.png`, `planlananlar-gunduz.png`, `planlananlar-gece.png`
- `yapay-zeka-gunduz.png`, `yapay-zeka-gece.png`
- `marka-gunduz.png`, `marka-gece.png`, `paylasim-hazirla-gunduz.png`, `paylasim-hazirla-gece.png`

## Kullanıcının kararı: planlama böyle çalışacak

1. Çoklu paylaşım ve planlama **bizim programımızda** olacak. Planlar program açıkken çalışır.
2. Program kapalıyken Windows bildirimi gönderilebiliyorsa "Paylaşım zamanı geldi" bildirimi gider.
   Gönderilemiyorsa kullanıcı uyarılır.

### Analiz (kullanıcıya anlatıldı)

- **Kapalı program bildirim gönderemez.** Çözüm Windows Görev Zamanlayıcı:
  - Plan kaydedilince Windows'a bir görev bırakılır.
  - Saat gelince Windows programı hatırlatma modunda açar ve bildirim gösterir. Bildirime tıklayınca program açılır.
  - Bunun için bilgisayarın ve kullanıcı oturumunun açık olması gerekir.
  - Ek dosya gerekmez: bildirim için Qt'nin `QSystemTrayIcon.showMessage` işlevi yeterli.
- **Bilgisayar kapalı ya da uykudaysa:** Bir sonraki açılışta kaçırılan planlar listelenir ve şu seçenekler sunulur:
  Şimdi paylaş / Yeni saat / İptal.
- **Bekleyen planla kapatma:** Program kapatılırken bekleyen plan varsa sorulur:
  "Kapatırsan yalnızca hatırlatma gelir. Tepsiye küçülteyim mi?"
- **Dikkat edilecekler:**
  - Windsor yükleme bağlantıları 30 dakikada geçersiz olur. Görseller paylaşım anında yüklenir; şu anki kod zaten böyle.
  - Plan kaydedilirken görsellerin kopyası alınır, böylece orijinal dosya taşınsa da plan bozulmaz.
  - Cevabı belirsiz bir hatada otomatik tekrar deneme yapılmaz (çift paylaşım riski).

## Kullanıcıdan beklenen karar (yarın)

9 ve 10 bitti (2026-12-24). Kullanıcı kalan numaralardan seçecek. Ayrıca **4 numara** için karar verecek:
program kapalıyken gönderi kendiliğinden paylaşılsın mı, yoksa yalnızca hatırlatma mı gelsin?

Önerilen asgari set: **1, 3, 5, 6, 7, 8, 10, 16**.

### Planlama ve çoklu paylaşım

1. **Tepside çalışma:** Pencere kapatılınca program saatin yanına küçülür, planlar çalışmaya devam eder.
2. **Windows açılınca otomatik başlatma** (isteğe bağlı ayar).
3. **Görev Zamanlayıcı ile hatırlatma:** Program kapalıyken de bildirim gelir.
4. **Program kapalıyken otomatik paylaşım:** 3'ün devamı. Windows programı açınca gönderi kendiliğinden paylaşılır. *Karar bekleniyor.*
5. **Kaçırılan gönderiler ekranı:** Şimdi paylaş / Yeni saat / İptal.
6. **Akıllı yeniden deneme:** İnternet yoksa sonra tekrar dener. Belirsiz hatada asla tekrar denemez, kullanıcıya sorar.
7. **Çakışma ve günlük sınır uyarısı:** Aynı saatteki gönderiler birkaç dakika arayla sıraya girer.
8. **Plan görsellerinin kopyası:** Fotoğraf taşınsa da plan bozulmaz.

### Günlük kullanım

9. ✅ **Etiket grupları:** Etiket setleri tek tıkla açıklamanın sonuna eklenir.
10. ✅ **Otomatik taslak:** Program kapansa da yarım iş kaybolmaz.
11. **Yedekle / geri yükle:** Açıklamalar, geçmiş ve planlar tek dosyada.
12. **Görsel kalite uyarısı:** Düşük çözünürlükte uyarır.
13. **Kırpma odağı:** 4:5'e sığdırırken görünecek bölge seçilir.

### Daha büyük işler

14. **En iyi paylaşım saatleri:** Windsor'daki Instagram verilerinden önerilir. Windsor'un bu veriyi verip vermediği doğrulanmalı.
15. **Etiketleri ilk yoruma yazma:** Windsor'da yorum yazma işlemi var. Programdan REST ile çağrılabildiği doğrulanmalı.
16. **Kurulum dosyası ve otomatik güncelleme:** SmartScreen uyarısı yalnızca ilk kurulumda çıkar.
17. **Microsoft Store'da yayın:** Uyarıyı tamamen kaldırır, ayrı bir iş.

## Windows SmartScreen ("bilgisayarınızı korudu") analizi

Uyarının sebebi programın **imzasız olması ve henüz az indirilmiş olması**. Virüs tespiti değil, .exe uzantısıyla da ilgisi yok.

- **Artifact Signing** (eski adıyla Trusted Signing): Bireysel geliştiricilere yalnızca ABD ve Kanada'da açık, Türkiye'den bireysel olarak alınamıyor. İmzalı olsa bile güven zamanla oluşuyor.
- **EV/OV sertifika:** Yıllık ücretli. Microsoft artık EV sertifikaya da anında güven vermiyor; güven indirildikçe birikiyor.
- **Microsoft Store:** Bireysel geliştirici kaydı ücretsiz. Store'dan kurulan uygulamada SmartScreen uyarısı çıkmıyor. Gerçek çözüm bu, ancak inceleme süreci var.
- **Kurulum dosyası ve otomatik güncelleme:** Uyarı yalnızca ilk kurulumda bir kez çıkar. Program kendi indirdiği güncellemelerde Windows engeli tetiklemez.
  - Tek dosyalık exe yerine klasörlü kurulum, antivirüslerin hatalı uyarı riskini de azaltır.
  - Dosya Microsoft'a ücretsiz olarak hatalı uyarı diye bildirilebilir.
- **Önerilen sıra:** önce 16, sonra istenirse 17.

Kaynaklar:
- https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options
- https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation
- https://blogs.windows.com/windowsdeveloper/2025/09/10/free-developer-registration-for-individual-developers-on-microsoft-store/

## Daha sonraki adımlar (sırası konuşuldu)

1. Kurulum dosyası, otomatik güncelleme ve program simgesi. Simge fikri: lavanta-mavi yumuşak geçişli zemin üzerinde fotoğraf ve kağıt uçak.
2. ✅ Birden fazla Instagram hesabı (2026-12-24).
3. Çoklu paylaşım ve planlama: yukarıdaki kararlarla.

## Ertelenen küçük konular (son incelemeden)

Stüdyo (2026-12-25):
- Fotoğraf klasörü kapalı bir ağ sürücüsündeyse açılış birkaç saniye bekleyebilir (klasör arayüzle aynı anda taranıyor).
- Gönderiye eklenmemiş düzenleme, program kapanınca sorulmadan kaybolur.
- Görsel yazısında ™, ® ve ° işaretleri çıkmıyor.
- Tuvale birden çok fotoğraf bırakılınca yalnızca ilki açılıyor, uyarı yok.
- Adında "&" olan mağazada kurulum bitince durum yazısı bozuk görünebilir.

Önceki sürümler:
- Pencere en küçük boyutundayken (1060×760) "Sırayı değiştirmek için…" yazısı görsellerin üstüne biniyor. Düzeltmesi çalışan pencerenin kodunda, izin gerekir.
- Windsor'un hesap listesi adresi gerçek anahtarla henüz denenmedi (belgelerden alındı). Çalışmazsa sihirbaz elle ID girişine düşer.
- Kasa açılamadı ya da hesap listesi okunamadı uyarısının üzerine açılışta taslak mesajı yazılabiliyor.
- Disk dolu olduğu için hesap kaydedilemezse de "kasa açılamadı" deniyor.
- Eski ayardan taşınan, varsayılan olmayan hesabın adı girilmezse her açılışta yeniden soruluyor.
- Hesap yönetimi penceresinde kaydırma yok; 10'dan fazla hesapta küçük ekrana sığmayabilir.
- Bilinmeyen ara programlı profilde (yeni sürümden eskiye dönüş) sihirbaz açılmıyor.
- Derleme, anahtar kasasını yalnızca Windows'ta deniyor; Mac'te denenmedi.
- `HistoryStore.disk_usage`, yarım (`.part`) bir dosya o sırada kaybolursa hata verebilir.
- Yarım kalan ya da dizinde olmayan geçmiş klasörleri hiç temizlenmiyor.
- Geçmiş silme ve açıklama panelindeki kayıt hataları (örneğin disk dolu) yakalanmıyor.
- Elle bozulmuş `index.json` içindeki `..` gibi bir kimlik, silme sırasında yanlış klasörü hedefleyebilir. Kimliğin biçimi doğrulanmalı.
- Tema tercihi kaydedilemezse seçim "Sistemle aynı"ya geri dönebiliyor.
- Bozuk dosya mesajı, yedek alınamadığı durumda da "yedeği alındı" diyor.
- Onay pencereleri kapandıktan sonra silinmiyor (yalnızca bellek kullanır).
- Kayıtlı açıklamalar klavyeyle seçilemiyor: düzenle/sil düğmeleri yalnızca fare üstüne gelince çıkıyor, Enter ile seçim yok.
