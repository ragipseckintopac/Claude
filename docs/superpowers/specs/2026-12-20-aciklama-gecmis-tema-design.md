# Açıklama listesi, Paylaşım geçmişi, Gece/Gündüz modu — Tasarım

Tarih: 2026-12-20 · Durum: onay bekliyor · Kurucu kontrolünden geçti

## Amaç ve neden

Program gerçek paylaşımda çalışıyor. Kullanıcı (seckinbutika) her gün paylaşım yapıyor ve
şunları istiyor:

- Aynı açıklamaları tekrar tekrar yazmak zorunda kalmamak.
- İyi giden bir gönderiyi kolayca yeniden paylaşabilmek.
- Göze daha güncel gelen, gece ve gündüz için ayrı renkleri olan bir arayüz.

Bu belge üç özelliği kapsıyor:

1. Açıklama listesi
2. Paylaşım geçmişi (Hemen paylaş / Düzenle ve paylaş)
3. Gece/gündüz modu

Hesaplar, çoklu paylaşım ve planlama, kurulum ve güncelleme, simge ileriki adımlara kaldı.

## Kesin kural: çalışan çekirdeğe dokunulmaz

Şu dosyaların **davranışı değişmez**:

- `instapaylas/windsor.py`
- `instapaylas/publisher.py`
- `instapaylas/images.py`
- `instapaylas/config.py`

Yeni özellikler bu dosyaları yalnızca **çağırır**. Mevcut testler değişmeden geçmeye devam
etmelidir. **Tek istisna** `tests/test_ui_parts.py::test_apply_theme_forces_light_palette` testidir
(kurucu kararı). Bu test, eski "koyu modda bile açık kal" kuralını ve eski krem rengini
(`#F7F3EE`) doğruluyor. Kullanıcı gece modunu açıkça istediği için bu kural kalkıyor. Test,
yeni davranışı doğrulayacak şekilde değiştirilir: `apply_theme(app, "light")` gündüz paletini
uygular. Çekirdek dosyaların testlerine dokunulmaz. Bu testlerdeki `MainWindow` davranışları
da korunur:

- Paylaşım akışı
- Kilitleme
- Ayarlar
- Kapatma koruması

Yeni veriler `config.json`'a eklenmez, ayrı dosyalarda tutulur.

## Hedefler

- **Açıklamalar**
  - Liste görüntülenir; ekleme, düzenleme, silme ve seçme yapılır.
  - Seçilen açıklama açıklama kutusuna gelir.
  - Başarıyla paylaşılan açıklama listede yoksa kendiliğinden eklenir.
- **Geçmiş**
  - Her başarılı paylaşım kaydedilir: görseller, açıklama, tarih ve saat, hesap, gönderi ID'si.
  - Kayıtlar küçük resimle listelenir.
  - Her kayıtta iki düğme olur:
    - **Hemen paylaş:** Bir onay sorulur, sonra direkt paylaşılır.
    - **Düzenle ve paylaş:** Görseller ve açıklama ana ekrana yüklenir.
  - Kayıt silinebilir.
- **Tema**
  - Kullanıcının iki paletinden türetilmiş, yumuşak köşeli ve geçişli **Gündüz** ve **Gece** temaları olur.
  - Seçenekler: Gündüz / Gece / Sistemle aynı. Seçim hatırlanır ve anında uygulanır.

## Hedef olmayanlar (bu adımda yok)

- Birden fazla hesap
- Çoklu paylaşım ve planlama
- Kurulum ve otomatik güncelleme
- Program simgesi
- Geçmişi Instagram'dan çekmek: yalnızca bu programla yapılan paylaşımlar listelenir.
- Paylaşılmış gönderiyi Instagram'da düzenlemek veya silmek.

## Bunlar olursa başarısızlık sayılır (çalışsa bile)

- Çalışan paylaşım akışında herhangi bir gerileme.
- Geçmişten "Hemen paylaş" ile **onaysız** ya da **iki kez** paylaşım yapılması.
- Kullanıcının yazdığı bir açıklamanın sessizce kaybolması (örn. listeden seçince üzerine yazılması).
- Gece modunda okunmayan yazılar, tema değişince eski renkte kalan simgeler veya parçalar.
- Bozuk ya da eksik bir veri dosyası yüzünden programın açılmaması.

## Yaklaşımlar

**Veri saklama.** İki seçenek düşünüldü:

- **JSON dosyaları (seçilen).** `~/.instapaylas/` altında okunabilir dosyalar tutulur. Mevcut
  `config.json` ile aynı yöntem, ek bağımlılık yok, yedeklemesi kolay. Dosyalar atomik yazılır
  (geçici dosya + `os.replace`), bozuk dosya yedeklenip boş liste ile devam edilir.
- **SQLite.** Binlerce kayıtta daha hızlı olurdu. Ancak bir dükkânın paylaşım sayısında
  (yılda birkaç yüz) gereksiz; okunamaz ve geçişi zor.

**Geçmişte görselleri saklama.** İki seçenek düşünüldü:

- **Paylaşım başarılı olunca orijinal dosyaların kopyasını programın klasörüne almak (seçilen).**
  `publisher.publish()` değişmez. Tekrar paylaşımda kopyalar yine `publish()`'e verilir ve aynı
  hazırlık adımından geçer. Orijinal dosya silinse veya taşınsa bile tekrar paylaşım çalışır.
- **Hazırlanmış JPEG'leri saklamak.** Daha az yer kaplardı. Ancak `publish()` bunları geçici
  klasörde siliyor; saklamak için çekirdeği değiştirmek gerekirdi. Kurala aykırı, elendi.
- **Yalnızca dosya yolunu saklamak.** Dosya taşınınca tekrar paylaşım bozulur. Elendi.

**Tema.** İki seçenek düşünüldü:

- **Renk sözlüğünden üretilen tek stil şablonu (seçilen).** Tema değişince stil yeniden
  uygulanır. Renkli simge veya satır içi renk kullanan parçalar bir "tema değişti" sinyaliyle
  kendini yeniler.
- **Qt'nin kendi koyu paleti.** Kullanıcının paletini taşımaz, görünüm kontrolden çıkar. Elendi.

## Tasarım

### Veri dosyaları (`~/.instapaylas/`)

`INSTAPAYLAS_CONFIG` ortam değişkeni ayarlıysa veri klasörü o dosyanın klasörüdür. Bu sayede
testler gerçek klasöre yazmaz. Yeni bir `instapaylas/storage.py` veri klasörünü ve atomik
JSON okuma/yazmayı sağlar.

- **`prefs.json`**: `{"theme": "system" | "light" | "dark"}`. Varsayılan `"system"`.
- **`captions.json`**: `[{"id", "text", "created_at", "last_used_at"}]`.
- **`history/index.json`**: `[{"id", "created_at", "account_id", "caption", "images": ["1.jpg", …], "post_id"}]`.
  - Görseller `history/<id>/` klasöründe saklanır, sıra korunur.
  - Dosya adı `1.<uzantı>`, `2.<uzantı>` şeklindedir.
- Zamanlar yerel saat dilimiyle ISO biçiminde tutulur.
- ID'ler zaman damgası ve kısa rastgele ekten oluşur.

**Bozuk dosya.** `.bozuk-<zaman>` adıyla yedeklenir, boş liste ile devam edilir, durum
satırında kısa bir uyarı gösterilir. Program her durumda açılır.

### 1. Açıklama listesi

**Model (`instapaylas/captions.py`, arayüzden bağımsız, test edilir)**

- `list(query="")`
  - En son kullanılan en üstte sıralanır.
  - Arama büyük/küçük harf ve Türkçe harf duyarsızdır (`İ/i`, `I/ı`).
- `add(text)`
  - Boş metin eklenmez.
  - Aynı metin zaten varsa yeni kayıt açılmaz, yalnızca `last_used_at` güncellenir.
  - Eşitlik baştaki/sondaki boşluklar ve satır sonu farkları yok sayılarak kontrol edilir.
- `update(id, text)`
- `delete(id)`
- `touch(id)`

**Arayüz**

- Açıklama kartının başlık satırına **"Kayıtlı açıklamalar"** düğmesi eklenir.
- Düğme, açıklama kutusunun yanında açılan bir panel açar:
  - Üstte arama kutusu ve **"+ Yeni"** düğmesi.
  - Altında liste. Her satırda açıklamanın ilk 2 satırı görünür.
  - Satırın üzerine gelince **Düzenle** (kalem) ve **Sil** (çöp) simgeleri çıkar.
- **Seçme**
  - Satıra tıklanınca kutu boşsa metin doğrudan yazılır.
  - Kutu doluysa üç seçenekli soru sorulur: **Değiştir / Sona ekle / Vazgeç**.
    - "Sona ekle" metni bir boş satırla ekler. Mağazanın sabit etiket bloğu gibi kullanımlar için.
  - Seçilen kaydın `last_used_at` alanı güncellenir.
- **Yeni ve Düzenle**
  - Çok satırlı küçük bir pencere açılır.
  - Pencerede 2200 karakter sayacı gösterilir.
  - "Kutudakini kaydet" kısayolu, açıklama kutusundaki metni hazır doldurur.
- **Sil:** "Bu açıklama silinsin mi?" onayı sorulur. Geri alınamaz.
- **Otomatik kayıt:** Paylaşım başarıyla bitince açıklama boş değilse `add(text)` çağrılır.
- **Paylaşım sürerken:** Panel açılmaz. Seçim düğmesi, diğer girişler gibi kilitlenir.

### 2. Paylaşım geçmişi

**Model (`instapaylas/history.py`, arayüzden bağımsız, test edilir)**

- `record(paths, caption, account_id, post_id) -> entry`
  - Görselleri kopyalar ve kaydı listenin başına ekler.
  - Kopyalama yarıda kalırsa yarım klasör silinir ve kayıt eklenmez.
  - Bu durumda paylaşım yine "başarılı" görünür, durum satırına "geçmişe kaydedilemedi" eklenir.
- `list()`: en yeni en üstte.
- `delete(id)`: kaydı ve klasörünü siler.
- `image_paths(entry)`
- `disk_usage()`

**Ne zaman kaydedilir**

- Yalnızca `_on_success`'te kaydedilir.
- Paylaşılmış olabilir ama emin olunamayan (`maybe_published`) ve başarısız paylaşımlar kaydedilmez.
- Kayıt, paylaşımdan sonra arayüzü dondurmamak için kısa süreli bir arka plan işinde yapılır.
- Görseller paylaşım anındaki ana ekran sırasıyla kaydedilir.

**Geçmiş penceresi**

- Başlıktaki **"Geçmiş"** düğmesiyle (saat simgesi) ayrı bir pencere açılır. Pencere ana ekranın
  önünde, yeniden boyutlandırılabilir.
- Her satır bir kart:
  - Kapak görselinin küçük resmi (72×90, 4:5). Birden fazla görsel varsa köşesinde "⧉ 3" rozeti.
  - Tarih ve saat ("20 Ara 2026 · 14:32") ve göreli zaman ("2 gün önce").
  - Açıklamanın ilk 2 satırı. Açıklama boşsa "(açıklama yok)".
  - Gönderi ID'si, küçük ve soluk.
  - Sağda iki düğme: **Hemen paylaş** (vurgulu) ve **Düzenle ve paylaş**.
  - Bir de "⋯" menüsü: **Sil**.
- Üstte bir arama kutusu olur, açıklamada arar.
- Altta "N paylaşım · X MB" bilgisi gösterilir.
- Boş durumda "Henüz paylaşım yok. Paylaştıkların burada görünecek." yazar.

**Hemen paylaş**

1. Onay penceresi açılır: küçük resimler, açıklamanın tamamı ve **"Şimdi paylaş" / "Vazgeç"**
   düğmeleri. Varsayılan düğme "Vazgeç"tir. Enter'a basmak yanlışlıkla paylaşmaz.
2. Onaylanınca geçmiş penceresi kapanır.
3. Ana ekran paylaşımı kendi ilerleme göstergesi ve kilidiyle başlatır. Bu, normal "Paylaş"
   ile aynı akış ve aynı `_Worker` + `publish()` çağrısıdır; görseller geçmiş klasöründeki
   kopyalardır.
4. **Ana ekran doluysa** (görsel ya da açıklama varsa) içerik kaybolmaz:
   - Hemen paylaş, ana ekrandaki içeriği **değiştirmeden** arka planda kendi listesiyle paylaşır.
   - Bitince ana ekranda yarım kalan içerik yerinde durur.
   - Bunun için `_share` görsel listesi ve açıklamayı parametre olarak alabilecek şekilde ayrılır.
   - Başarıda temizleme yalnızca ana ekranın kendi içeriği paylaşıldıysa yapılır.
5. Ana ekran zaten paylaşım yapıyorsa Hemen paylaş ve Düzenle ve paylaş düğmeleri devre dışıdır:
   "Bir paylaşım sürüyor".
6. Başarı ve hata mesajları ana ekranın durum satırında, normal paylaşımdaki gibi görünür.
7. Başarılı tekrar paylaşım geçmişe **yeni bir kayıt** olarak eklenir. Açıklama listesine de
   eklenir (zaten varsa yalnızca tarihi güncellenir).

**Düzenle ve paylaş**

1. Ana ekran doluysa önce sorulur: "Ekrandaki görseller ve açıklama değiştirilsin mi?"
2. Görseller (geçmiş kopyaları) ve açıklama ana ekrana yüklenir, geçmiş penceresi kapanır.
3. Kullanıcı istediği gibi değiştirip normal **Paylaş** ile paylaşır.

**Kullanımdaki kayıt.** "Düzenle ve paylaş" ile ana ekrana yüklenmiş bir kaydın görselleri
ekrandayken o kayıt silinemez (kurucu kararı). Sil, "Bu kaydın görselleri şu an ana ekranda"
diye uyarır.

**Testler.** Geçmişe arka planda kaydetme işi testlerde beklenir (bitmeden pencere kapanmaz).
Bu sayede testler kararlı kalır.

**Silinmiş kopya.** Geçmiş klasöründeki bir görsel elle silinmişse karttaki düğmeler devre dışı
kalır ve "Görseller bulunamadı" yazar. Kayıt silinebilir.

### 3. Gece/Gündüz modu

**Seçim**

- Başlıkta ayarlar simgesinin yanında güneş/ay simgeli bir düğme olur.
- Tıklanınca küçük bir menü açılır: **Gündüz / Gece / Sistemle aynı (varsayılan)**.
- Seçim `prefs.json`'a kaydedilir.
- "Sistemle aynı" seçiliyken işletim sisteminin modu değişince program da anında değişir
  (`styleHints().colorSchemeChanged`).
- Yeni tema şimdiki "koyu modda bile açık kal" zorlamasının yerini alır.

**Paletler**

Renkler kullanıcının görsellerinden alındı ve okunabilirlik için düzeltildi. Okunabilirlik
WCAG AA, normal yazı için en az 4.5:1.

*Gündüz* (krem, lila, lavanta, mavi, mor-gri, nane):

| Rol | Renk | Not |
|---|---|---|
| bg | `#FBF4EC` | krem |
| card | `#FFFFFF` | |
| soft | `#F6F0F8` | lila tonlu zemin |
| ink | `#2E2A36` | |
| muted | `#67606E` | beyazda 6.0 |
| line | `#ECE3EE` | |
| dash | `#D9CBE0` | |
| accent | `#4F6BA6` | beyaz yazı 5.3; kullanıcının `#7590C0`'ı beyaz yazıda 3.2 kalıyordu, bir ton koyulaştırıldı |
| accent_hover | `#44609A` | beyaz yazı 6.2 (üstüne gelince koyulaşır) |
| accent_soft | `#E9ECF7` | |
| lilac | `#E4D3E8` | süs |
| peri | `#B3AFD6` | süs |
| ok | `#37725D` | yazı; kremde 5.2 |
| ok_soft | `#86C5AE` | kullanıcının nane rengi; yalnızca zemin, üzerine yazı konmaz (beyaz yazıda 2.0) |
| danger | `#B4475A` | |
| danger_soft | `#F6E3E7` | |

*Gece* (antrasit, gece siyahı, lacivert, mavi, lavanta, mor-pembe):

| Rol | Renk | Not |
|---|---|---|
| bg | `#101018` | |
| card | `#1A1D2B` | |
| soft | `#22263A` | |
| ink | `#ECE8F2` | |
| muted | `#A49FB8` | kartta en az 4.5:1 olacak şekilde ayarlanır, testle doğrulanır |
| line | `#2C3150` | |
| dash | `#3F4670` | |
| accent | `#8689B8` | üstünde koyu (`#101018`) yazı, 5.7 |
| accent_hover | `#9A9DCA` | |
| accent_soft | `#1A2350` | kullanıcının lacivert rengi |
| lilac | `#C7B0C4` | süs ve ikinci vurgu |
| peri | `#3F5A8C` | süs |
| ok | `#7CC4A8` | |
| ok_soft | `#1E3A33` | |
| danger | `#E08A9A` | |
| danger_soft | `#3A1F28` | |

Danger renkleri iki paletin hiçbirinde yoktu; uyumlu gül tonu olarak eklendi.

**Yumuşak çizgiler ve geçişler**

- Kart köşeleri 18 px, düğmeler 12 px.
- Paylaş düğmesinde yumuşak geçiş (`qlineargradient`) kullanılır. Gündüz modunda `#5A70AE`→`accent`
  yönündedir (kurucu kararı). `peri`'den başlasaydı beyaz yazı okunmazdı; geçişin her noktasında
  beyaz yazı en az 4.5:1 olmalıdır. Gece modunda geçiş `accent`→`lilac` yönündedir, yazı koyudur.
- Logo kutusunda lila→lavanta geçişi kullanılır.
- Paneller ve geçmiş penceresi açılırken 150 ms'lik solma (opacity) animasyonu oynar.
- Tema değişirken, eski ekran görüntüsünün üstünden yeniye 200 ms solma geçişi yapılır.
- Animasyonlar Windows'ta "animasyonları kapat" ayarı açıksa veya test ortamında atlanır.

**Uygulama**

`theme.py`:

- `palette(mode)` → renk sözlüğü
- `stylesheet(colors)`
- `apply_theme(app, mode)`
- `current_colors()`
- Değişimi duyuran `theme_changed` sinyali (bir `QObject` üzerinde)

Mevcut `COLORS` adı geriye uyum için durur ve o anki temanın renklerini gösterir.

Tema değişince kendini yenileyen yerler:

- `svg_pixmap` ile renklenen bütün simgeler:
  - yükleme
  - dişli
  - gönder
  - kalp/yorum
  - yeni güneş/ay, saat, kalem, çöp
- Bağlantı çipi
- Önizlemedeki satır içi renkler

**Instagram önizlemesi** temaya uyar. Gece modunda Instagram'ın kendi koyu görünümüne benzer:
koyu zemin, açık yazı.

## Kısıtlar

- Python 3.12/3.13, PySide6 (Qt 6), mevcut bağımlılıklar. Yeni bağımlılık eklenmez.
- Windows ve Mac'te çalışır; GitHub Actions derlemesi aynen sürer.
- Bütün metinler Türkçedir.
- API anahtarı hiçbir yeni dosyaya yazılmaz.
- Testler gerçek `~/.instapaylas` klasörüne yazmaz.
- Her yeni davranış önce testle yazılır (TDD).

## Kurucuya bırakılanlar

- Panelin tam yerleşimi: açılır panel ya da kartın yanında kayan panel. Açıklama kutusunu ve
  önizlemeyi kapatmamalı.
- Simge çizimleri: güneş, ay, saat, kalem, çöp.
- Küçük resim önbelleği (mevcut `load_pixmap` önbelleği kullanılabilir).
- Göreli zaman metinleri ("az önce", "3 saat önce", "dün", "2 gün önce").
- Bozuk dosya uyarısının tam metni.
