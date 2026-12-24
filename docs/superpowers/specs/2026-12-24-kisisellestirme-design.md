# Kişiselleştirme: hesap ve ara program profilleri — Tasarım

Tarih: 2026-12-24 · Durum: onaylandı ve uygulandı

## Amaç

Programı seckinbutika dışındaki mağazalar da kullanabilsin. İki şey kişiye özel olur:
**hangi Instagram hesabı** ve **hangi ara program aboneliği**.

Başarı ölçütü: başka bir butik programı açar, anahtarını yapıştırır, hesabını listeden seçer ve
kimseden yardım almadan ilk gönderisini paylaşır.

## Hedefler

- İlk açılışta kurulum sihirbazı.
- Birden fazla hesap ve aralarında geçiş.
- Anahtarların işletim sisteminin güvenli kasasında saklanması.
- Yeni ara programların sonradan tek dosyayla eklenebilmesi.
- Mevcut kullanıcının ayarlarının kendiliğinden taşınması.

## Hedef olmayanlar

- İkinci ara program (sonraki aşama). Bu aşamada listede yalnızca Windsor vardır.
- Lisans, kurulum dosyası, planlama.
- Hesaba göre ayrı açıklama, etiket grubu ya da taslak. Bunlar bütün hesaplarda ortaktır.

## Başarısızlık sayılacaklar

- Gönderinin yanlış hesapta paylaşılması.
- Mevcut kullanıcının anahtarını kaybetmesi.
- Anahtarın ekranda, hata mesajında, günlükte ya da profil dosyasında görünmesi.
- Çekirdeğin (`windsor.py`, `publisher.py`, `images.py`, `config.py`) ya da mevcut testlerin değişmesi.

## Çalışan koda dokunuş

Kullanıcı "seckinbutika" yazan 5 satır için izin verdi. **3 satır yetiyor:** bağlantı göstergesi
(`main_window.py`) ve önizlemedeki iki satır (`widgets.py`). Bu satırlar adı bileşenin
`brand_user` özelliğinden okur, özellik yoksa bugünkü gibi "seckinbutika" yazar. Mevcut testler
bu sayede değişmeden geçer. Önizlemede ad HTML'e karşı kaçırılır.

Pencere başlığı, üstteki mağaza adı ve logo harfi pencere kurulduktan sonra eklentiden değiştirilir.

## Yaklaşımlar

1. **Eklenti (seçilen):** Profiller `instapaylas/addons/` altında yazılır. Pencerenin zaten
   dışarıdan verilebilen `config` ve `client_factory` alanlarını doldurur.
2. **Ana pencereyi yeniden yazmak:** Daha düz bir kod verir, ama kullanıcının kuralına aykırı ve
   doğrulanmış akışı riske atar.
3. **Her müşteriye ayrı ayar dosyasıyla program vermek:** Hızlı, ama her satışta elle iş ister ve
   birden fazla hesabı çözmez.

## Kullanıcının göreceği

### İlk açılış sihirbazı

```
1/3  Hangi ara programa abonesin?     [ Windsor.ai ▾ ]   Aboneliğim yok, nasıl alırım?
2/3  API anahtarın                    [ •••••••••• ]     Anahtarı nerede bulurum?
     [Bağlantıyı dene]
3/3  Instagram hesabın                (•) seckinbutika   ( ) digerhesap
     Mağaza adı                       [ Seçkin Butika ]
                                                  [ Geri ]  [ Bitir ]
```

- "Bağlantıyı dene" yalnızca hesap listesini okur, **hiçbir şey paylaşmaz**.
- Liste alınamazsa sebep söylenir ve hesap adı ile ID'si elle girilebilir.
- Bağlı hesap yoksa "Önce Windsor'da Instagram hesabını bağla" denir.
- Vazgeçilirse program açık kalır. Paylaş'a basınca sihirbaz yeniden açılır.
- Pencereyi kilitlemeden, ana pencere göründükten sonra açılır.

### Hesap seçici

- Üstteki `● @seckinbutika · hazır` göstergesinin yanında bir menü düğmesi: hesaplar, "Hesap ekle",
  "Hesapları yönet".
- Yönetimde her hesap için: mağaza adını değiştir, anahtarı değiştir, sil (onayla).
- Ayarlar düğmesi de hesap yönetimini açar. Eski ayar penceresi artık kullanılmaz.
- Hesap değişince ekrandaki görseller ve açıklama kalır. Ad her yerde hemen güncellenir.
- Paylaşım sürerken geçiş, ekleme, düzenleme ve silme kapalıdır.
- Hesap silmek anahtarını da siler, geçmiş kayıtlarını silmez.

### Yanlış hesabı önleme

- Birden fazla hesap varsa düğmede **"@hesap · Paylaş"** yazar.
- Geçmişten "Hemen paylaş" onayında hedef hesap her zaman görünür. Kayıt başka bir hesaba aitse
  "Bu gönderi daha önce @digerhesap hesabında paylaşılmıştı" notu eklenir.
- Aynı ara programdaki aynı hesap ikinci kez eklenemez.

## Yapı

| Dosya | Görev |
|---|---|
| `addons/profiles.py` | `Profile` (id, mağaza adı, kullanıcı adı, hesap ID, ara program) ve `ProfileStore` (`profiles.json`, etkin profil). Anahtar içermez |
| `addons/vault.py` | Anahtar kasası. `keyring` kütüphanesi: Windows Credential Manager, Mac Keychain |
| `addons/providers/__init__.py` | Ara program listesi ve ortak arayüz |
| `addons/providers/windsor.py` | Windsor tanımı. Paylaşım için mevcut `WindsorClient`'ı olduğu gibi kullanır |
| `addons/profile_wizard.py` | Sihirbaz |
| `addons/profile_bar.py` | Hesap seçici, yönetim, pencereye bağlama |
| `addons/profile_migrate.py` | Eski `config.json` ayarını taşıma |

**Ara program arayüzü:**
- `id`, `ad`, anahtar yardımı metni ve bağlantısı.
- `list_accounts(api_key) -> [(hesap ID, ad)]`: yalnızca okur.
- `client(api_key, account_id)`: `upload_images` ve `create_post` sunan nesne.
- Hatalar `WindsorError` ya da alt sınıfıdır ve `ambiguous` bilgisini taşır. Böylece çekirdekteki
  "paylaşılmış olabilir" uyarısı ve otomatik tekrar yasağı her ara programda aynen çalışır.

**Windsor hesap listesi:** `GET https://onboard.windsor.ai/api/common/ds-accounts?datasource=instagram&api_key=…`
Belgeye göre anahtar hatalıyken hata yerine boş liste dönebilir. Bu yüzden boş listede hem
"anahtar yanlış olabilir" hem "hesap bağlı olmayabilir" denir.

**Pencereye bağlama:**
- Eklenti listesinde ilk sıradadır, taslağın açılış mesajı üzerine yazılmasın.
- Etkin profil `window.config` ve `window.client_factory` alanlarına yazılır.
- Ana pencerenin ayar açma işlevi, sihirbazı ya da yönetimi açan işlevle değiştirilir. Böylece
  eski pencere anahtarı düz dosyaya bir daha yazamaz.

## Taşıma ve hata durumları

- `profiles.json` yok ve `config.json` içinde anahtar varsa tek profil oluşturulur. Hesap ID'si
  varsayılansa ad "seckinbutika" olur, değilse mağaza adı bir kez sorulur.
- Anahtar kasaya yazılır, **geri okunup doğrulanır**, ancak ondan sonra `config.json`'daki anahtar boşaltılır.
- Kasa çalışmazsa `config.json` olduğu gibi kalır ve bugünkü düzen sürer. Yeni eklenen anahtar
  yalnızca o oturumda geçerli olur ve bu açıkça söylenir. Anahtar düz dosyaya yazılmaz.
- Kasada anahtar bulunamazsa (örneğin yeni bilgisayar) profil kalır, yalnızca anahtar istenir.
- `profiles.json` bozuksa yedeklenir ve sihirbaz açılır.
- Hata mesajlarında anahtar `***` olarak gizlenir. İstek adresi de mesaja yazılmaz, çünkü anahtarı içerir.

## Test ve kontrol

- Testler gerçek kasaya dokunmaz, bellek içi kasa kullanır.
- Mutlaka denenecekler: taşıma yarıda kesilirse anahtarın kaybolmaması, hesap değiştikten sonra
  paylaşımın yeni hesaba gitmesi, paylaşım sürerken geçişin kapalı olması, anahtarın dosya ve
  mesajlarda görünmemesi.
- Sihirbaz, seçici ve onay penceresinin gündüz ve gece ekran görüntüleri alınır.
- `keyring` derlenmiş Windows programında çalıştırılarak denenir. Derleme ayarı gerekirse güncellenir.
- Hesap listesi gerçek bir anahtarla kullanıcının bilgisayarında doğrulanır; anahtar buraya gönderilmez.

## Kurucuya bırakılanlar

- Sihirbazın görsel ayrıntıları, menü ve yönetim penceresinin yerleşimi.
- Uzun mağaza adlarının kısaltılması (taşma olmamalı).
