# Planla: tasarım

Durum: kullanıcı 2026-12-25'te onayladı.

## Amaç

Butik sahibi gönderilerini önceden hazırlasın, saatleri gelince program kendisi paylaşsın.
Aynı gönderinin iki kez paylaşılmaması her şeyden önce gelir.

## Kullanıcının kararları

- Planlama bizim programımızda olur ve program açık olduğu sürece çalışır.
- Saati kaçan gönderi kendiliğinden paylaşılmaz, sorulur.
- Bekleyen plan varken pencere kapatılınca program saatin yanına küçülür.
- Çalışan programın kodu değişmez; özellik eklenti olarak yazılır.

## Yaklaşımlar

| Yol | Artısı | Eksisi |
|---|---|---|
| **1. Saatin yanına küçülme (seçilen)** | Pencere kapansa da planlar çalışır | Tam kapatma için simgeden Çıkış gerekir; programın iki kopyası açılmamalı |
| 2. Uyarıp kapanma | En basiti | Pencere kapanınca planlar kaçar |
| 3. Windows'un programı saatinde açması | Kapalıyken de çalışır | Kurulumu zor, Mac'te ayrıca yapılır, "program açıkken" kararını değiştirir |

## Ekran

**Stüdyonun sağ altı:** `Bilgisayara kaydet · Planla · Paylaş`. Planla, Paylaş ile aynı koşullarda
açılır (en az 1, en çok 10 görsel; açıklama ve etiket sınırları). Eklenmemiş düzenleme varsa Paylaş'taki
soru burada da sorulur.

**Planla penceresi**

```
Ne zaman paylaşılsın?
  Gün [26 Aralık 2026 ▾]   Saat [20:00]
  26 Aralık Cumartesi 20:00, @seckinbutika hesabında
  Bilgisayar açık ve uyanık olmalı.
                              [Vazgeç]  [Planla]
```

Açılışta bir sonraki tam saat seçilidir. Geçmiş bir saat seçilemez. Aynı dakikada başka plan varsa
"Bu saatte bir planın daha var, sırayla paylaşılır" yazar. Planlanınca ekran, paylaşımdan sonraki gibi
temizlenir.

**Üst çubuk:** Geçmiş'in yanında `Planlananlar (3)`.

```
Planlananlar
 İlgilenmen gerekenler
  [görsel] Dün 18:00 · @seckinbutika · Saati kaçtı
           Yeni sezon elbiseler…      [Şimdi paylaş] [Yeni saat] [Sil]
 Bekleyenler
  [görsel] Yarın 20:00 · @seckinbutika · 3 görsel
           İndirim başladı…           [Saati değiştir] [Düzenle] [⋯]
```

`⋯` içinde Şimdi paylaş ve Sil var. Şimdi paylaş, hesabı gösteren bir onay ister. Paylaşılan plan listeden
çıkar, Geçmiş'e girer. Bekleyen ya da ilgilenilecek plan yoksa listede kısa bir açıklama görünür.

**Saatin yanındaki simge:** tıklayınca pencere açılır. Sağ tıkta Aç, Planlananlar, Çıkış.
Paylaşım bitince, başarısız olunca ya da saat kaçınca bildirim çıkar.

## Davranış

**Plan kaydı.** Görseller, açıklama ve hedef hesap o andaki hâliyle `plans/<id>/` klasörüne kopyalanır,
liste `plans.json` dosyasında durur. API anahtarı yazılmaz. Planlarken görseller çekirdeğin hazırlama
adımıyla bir kez denenir; bozuk görsel kullanıcı ekran başındayken anlaşılır.

**Saati gelince.** Planlayıcı 15 saniyede bir bakar.
- En çok 10 dakika gecikmişse paylaşır; daha fazlasında (uyku, kapalı bilgisayar) plan "Saati kaçtı" olur.
- Planlar birer birer paylaşılır. Elle paylaşım sürüyorsa onun bitmesi beklenir.
- Paylaşım arka planda, planın kendi hesabıyla yapılır. O sırada ekranda ne yazıyorsan etkilenmez,
  seçili hesap değişmez.
- Çekirdeğin `publish(...)` işlevi aynen çağrılır; istemci mevcut hesap ve kasa düzeninden gelir.

**Durumlar**

| Durum | Anlamı | Seçenekler |
|---|---|---|
| Bekliyor | Saati gelmedi | Saati değiştir, Düzenle, Şimdi paylaş, Sil |
| Paylaşılıyor | Şu anda gönderiliyor | Yok |
| Saati kaçtı | 10 dakikadan fazla geçti | Şimdi paylaş, Yeni saat, Sil |
| Paylaşılamadı | Kesin paylaşılmadı, sebebi yazar | Şimdi paylaş, Yeni saat, Düzenle, Sil |
| Belirsiz | Paylaşılmış olabilir | Instagram'ı aç, Paylaşılmış, Paylaşılmamış |

Belirsiz planda paylaşma seçeneği, kullanıcı "Paylaşılmamış" demeden çıkmaz.

**Çift paylaşıma karşı**
1. "Paylaşılıyor" bilgisi istek gönderilmeden önce diske kalıcı yazılır. Yazılamazsa paylaşılmaz.
2. Program bu sırada çökerse plan bir sonraki açılışta Belirsiz olur, yeniden gönderilmez.
3. Hiçbir hatada otomatik tekrar deneme yok. Cevabı belirsiz hata ve gönderme anındaki beklenmeyen hata
   Belirsiz sayılır.
4. Programın ikinci kopyası çalışmaz: ikinci kez açılırsa çalışan pencere öne gelir, yeni açılan kapanır.
   İlk kopya cevap vermiyorsa ikincisi açılır ama planları çalıştırmaz ve bunu söyler.

**Düzenle.** Gönderi stüdyoya yüklenir ve plan listeden çıkar, böylece sen düzenlerken eski hâli
paylaşılmaz. Ekranda başka içerik varsa önce sorulur. Planın hesabı seçilir. Yeniden Planla deyince eski
saati, geçmediyse, hazır gelir.

**Kapatma**
- Bekleyen plan varsa pencere gizlenir; ilk seferinde "Program saatin yanında çalışıyor. Tamamen kapatmak
  için simgeye sağ tıklayıp Çıkış de" bildirimi çıkar.
- Bekleyen plan yoksa bugünkü gibi kapanır.
- Çıkış'ta bekleyen plan varsa sorar: "2 planın var. Kapatırsan saatinde paylaşılmaz."
- Paylaşım sürerken Çıkış, paylaşım bitene kadar beklenmesini söyler.
- Windows kapanıyorsa program engel olmaz.
- Simge alanı olmayan bilgisayarda küçülme yerine Çıkış'taki soru sorulur.

**Açılış.** Kaçan, başarısız ya da belirsiz plan varsa Planlananlar penceresi kendiliğinden açılır.

## Hatalar

- Hesap silinmiş ya da anahtarı yoksa: Paylaşılamadı, sebebi yazar.
- Disk doluysa: plan kaydedilmez, gönderi ekranda kalır.
- `plans.json` bozuksa: yedeği alınır, "Planların okunamadı, yeniden planla" denir; görsel klasörleri silinmez.
- Paylaşıldı ama Geçmiş'e yazılamadıysa: plan yine tamamlanır, bildirimde belirtilir.
- Ağ hatasının ham metni ve anahtar ne ekrana ne dosyaya yazılır.

## Yapı

`instapaylas/addons/planner/` altında, çekirdekte değişiklik yok:
- `store.py`: planlar, durum geçişleri, görsel kopyaları (Qt'siz).
- `runner.py`: saat denetimi ve arka planda paylaşım.
- `single.py`: tek kopya denetimi. Eklentilerin ilki olur; ikinci kopya pencere görünmeden kapanır.
- `tray.py`: simge, bildirimler, kapatma davranışı.
- `dialogs.py`: Planla ve Planlananlar pencereleri.
- `install.py`: stüdyoya bağlar. Stüdyodan sonra kurulur; hata olursa stüdyo ve klasik ekran çalışır.

Eklentiler dizininde `studio/page.py` Planla düğmesi için yer açar. Kullanılmayan `plans/<id>` klasörleri
açılışta temizlenir; taslağın ya da geçmişin kullandığı görsel silinmez.

## Denetim

- Saat dışarıdan verilerek test edilir: zamanında, 10 dakika sınırı, uyku sonrası, saatin geri alınması.
- Yarıda çökme, belirsiz hata, disk dolu, silinmiş hesap, iki kopya, kapanış yolları.
- Korunan testler değişmeden geçer. Pencereler gündüz ve gece gözle kontrol edilir.
- Simge, bildirim ve Windows'un kapanması yalnızca gerçek Windows'ta görülebilir; kullanıcı dener.

## Bu aşamada yok

- Program tamamen kapalıyken Windows bildirimi. Kullanıcı daha önce istemişti; ayrı ve Windows'a özel bir iş
  olduğu için sonraki adım. O zamana kadar Çıkış'ta uyarı var.
- Windows açılınca programın kendiliğinden başlaması (sonraki adım).
- Otomatik yeniden deneme, tekrarlayan planlar, takvim görünümü, hikâye planlama.
- Klasik ekranda Planla düğmesi. Var olan planlar orada da çalışır, liste simgeden açılır.
