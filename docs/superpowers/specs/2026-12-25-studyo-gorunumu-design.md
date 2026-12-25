# Stüdyo görünümü: tasarım

Durum: kullanıcı 2026-12-25'te onayladı. Taslak görsel: `docs/tasarim/studyo-taslak.png`

## Amaç

Çok sayıda ürün fotoğrafı arasından seçim yapan, gönderi ve hikâye görünümünü aynı anda görmek
isteyen butikler için üç sütunlu yeni bir ekran. Örnek, kullanıcının gönderdiği "AdSuite AI" görseli.
Çalışan paylaşım kodu ve klasik ekran aynen kalır.

## Yaklaşımlar

| Yol | Artısı | Eksisi |
|---|---|---|
| **A. Aynı pencerede ikinci ekran (seçilen, öneri)** | Paylaşım, geçmiş, taslak ve hesaplar aynı koddan geçer. Klasik görünüme tek tıkla dönülür | İki ekranın aynı fotoğraf ve açıklamayı göstermesi sağlanmalı |
| B. Ayrı program | Tam bağımsız | İki paylaşım yolu olur, aynı gönderi iki kez çıkabilir |
| C. Klasik ekranı yeniden yazmak | Tek ekran kalır | Kullanıcının "çalışan koda dokunma" kuralına aykırı |

## Kapsam ve sıra

1. **Stüdyo ekranı (bu belge):** üç sütun, düzenleme, stiller, canlı önizleme, paylaşma, kaydetme,
   profil fotoğrafı, renk paletleri.
2. **Planla:** program açıkken zamanı gelen gönderiyi paylaşır. Kullanıcının kararı: "program açık
   olduğu sürece etkin olacak". Kaçırılan plan kendiliğinden paylaşılmaz, açılışta sorulur.
3. **Yapay zekâ ile dönüştür:** Gemini, kullanıcının kendi anahtarıyla.

2 ve 3 kendi tasarım belgelerini alır. Düğmeleri kendi aşamalarında ekrana gelir; çalışmayan düğme
gösterilmez. Hikâyeyi doğrudan Instagram'da paylaşmak kapsam dışıdır: Windsor'da `create_story`
var, çalışan istemci bunu kullanmıyor. Bu aşamada hikâye görseli bilgisayara kaydedilir.

## Ekran

**Üst çubuk:** profil fotoğrafı (renkli halka), mağaza adı, hesap; Stüdyo / Geçmiş / Klasik görünüm;
palet, gündüz-gece, ayarlar.

**Sol sütun**
- *Klasörüm:* seçilen klasördeki JPEG, PNG ve WebP dosyaları, dosya adında arama. Klasör hatırlanır.
  Küçük resimler arka planda üretilir. Alt klasörler taranmaz. Klasördeki dosyalar hiç değiştirilmez.
- *Hazırladıklarım:* stüdyoda üretilen görseller. Yapay zekâ üretimleri de 3. aşamada buraya düşer.
- *Şablonlar:* kaydedilen yazı, stil ve kırpma ayarları. Üç hazır şablon gelir: Yeni sezon,
  İndirim, Yeni ürün.
- Tıklamak fotoğrafı ortaya getirir. İşaret, fotoğrafın gönderide olduğunu gösterir (en fazla 10).

**Orta sütun**
- Büyük tuval. Araçlar: kırp (1:1, 4:5, 9:16, özgün), yazı, döndür, geri al.
- Stiller: Aydınlık, Altın saat, Film, Canlı, Retro, Siyah beyaz. Ayarlar: stil gücü, ışık, kontrast,
  canlılık. Hepsi bilgisayarda çalışır, ücretsizdir ve internete görsel göndermez.
- Gönderiye ekle, Önce / sonra, Sıfırla.

**Sağ sütun**
- Gönderi (1:1) ve hikâye (9:16) aynı anda. Hikâyenin yazısı ve kırpması ayrıdır.
- Açıklama, kayıtlı açıklamalar, etiket grupları, sayaçlar.
- "Gönderi @hesap hesabına gidecek", Bilgisayara kaydet (gönderi, hikâye ya da ikisi), Paylaş.

## Yapı

Hepsi `instapaylas/addons/studio/` altında, çekirdek dosyalarda değişiklik yok:
- `install.py`: klasik ekranı bir `QStackedWidget` içine alır, yanına stüdyoyu koyar. Stüdyo
  kurulamazsa klasik ekran yerinde kalır.
- `edit.py`: Pillow ile saf işlev, `render(path, recipe, target) -> Image`. Tuval, önizleme ve
  kayıt aynı işlevi kullanır.
- `library.py`, `canvas.py`, `preview.py`, `templates.py`, `avatar.py`, `palettes.py`.

**Paylaşım:** fotoğraf listesi ve açıklama klasik pencerenindir, stüdyo onları gösterir. Paylaş
düğmesi `window.start_share(..., from_main=True)` çağırır. İkinci bir paylaşım yolu yoktur;
belirsiz hatada tekrar denenmez, meşgulken iki ekranın düğmeleri de kilitlidir.

**Dosyalar:** düzenlenen görsel `~/.instapaylas/studio/` altına yazılır. Böylece taslak ve geçmiş
kalıcı dosyaya bakar. Taslakta ya da gönderide duran dosya silinmez.

**Profil fotoğrafı:** Windsor vermez. Hesap başına bir kez seçilir, yerel kopyası saklanır.

**Paletler:** Mavi (açılışta gelen, örnek görseldeki), Mercan, Lavanta, Turkuaz, Fuşya, Klasik. Her
birinin gündüzü ve gecesi vardır; yazı kontrastı en az 4,5.

## Planlarken netleşenler (benim kararlarım)

- Gönderi kırpması 1:1 (açılıştaki), 4:5 ya da özgün. 9:16 yalnızca hikâyenindir. Gönderi ya da hikâye
  önizlemesine tıklamak ortadaki tuvali o biçime geçirir. Stil, ışık ve döndürme ikisinde ortaktır.
- Sağ sütunda gönderideki fotoğrafların küçük bir şeridi olur: sıra numarası, çıkarma, "Kapak yap".
- Ortadaki düzenleme gönderiye eklenmeden Paylaş'a basılırsa sorulur: Ekle ve paylaş / Eklemeden
  paylaş / Vazgeç.
- Görsel yazısı için Inter yazı tipi programla gelir (açık lisans, OFL). Emoji görsel yazısında çıkmaz.
- iPhone'un HEIC dosyaları açılamaz; klasörde varsa sayısı söylenir.
- Ekran 1180 pikselden darsa program klasik görünümle açılır.

## Hatalar

- Bozuk ya da silinmiş fotoğraf: kutuda uyarı görünür, liste çalışmaya devam eder.
- Klasör yok (USB çıkarılmış): "Klasör bulunamadı, yeniden seç".
- Disk dolu: görsel gönderiye eklenmez, eldeki düzenleme kaybolmaz.

## Sınırlar

En küçük pencere 1180×660 (1366×768 dizüstülerde Paylaş düğmesi görev çubuğunun arkasında kalmasın). Bir ekran sığmazsa klasik görünüm kullanılabilir. 500 fotoğraflık klasörde
pencere donmamalı. Beş korumalı test dosyası değişmeden geçmelidir.

## Kabul

Klasör seç → fotoğraf seç → stil ver → yazı ekle → iki önizlemeyi gör → gönderiye ekle → paylaş
akışı taklit istemciyle uçtan uca testlidir. Gündüz ve gece ekran görüntüleri gözle kontrol edilir.
