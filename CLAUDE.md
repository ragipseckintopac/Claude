# InstaPaylaş: Claude için proje rehberi

Bu program seckinbutika mağazası için yazılmış, başka butiklere de satılması planlanan bir masaüstü
uygulaması (`docs/TICARI-PLAN.md`). Görselleri ve açıklamayı Windsor.ai üzerinden Instagram'da paylaşır.

- Kullanıcı Türkçe yazar. Bütün arayüz metinleri ve kullanıcıya verilen cevaplar Türkçedir.
- Kullanıcı teknik ayrıntıdan çok sonucu konuşur.
- Neyin bittiğini ve sırada ne olduğunu `docs/YOL-HARITASI.md` dosyasından oku.

## Kesin kural: çalışan paylaşım çekirdeğine dokunma

Kullanıcı, gerçek paylaşımla doğrulanmış akışın bozulmamasını açıkça istedi. Bu dosyaların
**davranışı değişmez**:

- `instapaylas/windsor.py`: Windsor istemcisi, yükleme, gönderi oluşturma, hata ayrımı.
- `instapaylas/publisher.py`: doğrulama, hazırlık, yükleme ve paylaşım sırası.
- `instapaylas/images.py`: EXIF, 4:5–1.91:1 oranı, 8 MB altı JPEG.
- `instapaylas/config.py`: API anahtarı ve hesap ID'si (`~/.instapaylas/config.json`).

Yeni özellikler bu dosyaları yalnızca **çağırır**, ayrı modüllerde yazılır.

Kullanıcı 2026-12-24'te kuralı genişletti: çalışan programın **hiçbir** dosyasında kod değişikliği
yapılmaz (arayüz dahil). Yeni özellikler `instapaylas/addons/` altında eklenti olarak yazılır ve
pencereye dışarıdan bağlanır. Bugüne kadarki izinli istisnalar: `__main__.py`'de eklentileri çağıran
satır ve ekrandaki mağaza adını `brand_user` özelliğinden okuyan 3 satır (`main_window.py`, `widgets.py`).
Yeni bir istisna için kullanıcıdan izin alınır. Şu testler
değiştirilmez ve her zaman geçmelidir: `tests/test_windsor.py`, `tests/test_publisher.py`,
`tests/test_images.py`, `tests/test_config.py`, `tests/test_ui.py`.

## Çalışma biçimi

- Her yeni davranış önce testle yazılır (TDD: önce kırmızı, sonra yeşil).
- Büyük işler için önce tasarım (`docs/superpowers/specs/`), sonra plan
  (`docs/superpowers/plans/`), sonra uygulama, en sonda bağımsız bir inceleme yapılır.
- API anahtarı hiçbir zaman koda, depoya ya da hata mesajına girmez.
- Aynı gönderinin iki kez paylaşılmasını önlemek her şeyden önce gelir:
  - Cevabı belirsiz bir hatada (zaman aşımı, 5xx) otomatik tekrar deneme yapılmaz.
  - Kullanıcıya "Instagram'da kontrol et" denir.
- Arayüz değişikliğinden sonra pencerenin ekran görüntüsünü al ve gözünle kontrol et, gündüz ve
  gece modunun ikisinde de. Testlerin göremediği taşma ve renk hatalarını bu kontrol yakalıyor.

## Komutlar

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q      # tüm testler
.venv/bin/python -m instapaylas                    # programı çalıştır
```

Linux konteynerde Qt için şu paketler gerekir: `libegl1 libgl1 libxkbcommon0 libfontconfig1 libdbus-1-3`.

Windows exe ve Mac uygulaması GitHub Actions'ta derlenir (`.github/workflows/build.yml`).
Derleme, çalışılan dala yapılan her gönderimde başlar. Çıktılar çalıştırma sayfasındaki
Artifacts bölümünde olur.

## Yapı

| Dosya | Görev |
|---|---|
| `instapaylas/storage.py` | Veri klasörü (`INSTAPAYLAS_CONFIG` varsa onun klasörü), atomik JSON yazma, bozuk dosyayı `.bozuk-*` olarak yedekleme |
| `instapaylas/prefs.py` | Tema tercihi (`prefs.json`) |
| `instapaylas/captions.py` | Kayıtlı açıklamalar (`captions.json`). En son kullanılan en başta durur, arama Türkçe harf duyarsızdır |
| `instapaylas/history.py` | Geçmiş (`history/index.json` ve `history/<id>/` görsel kopyaları), kilitli, yarım kopyayı (`.part`) siler |
| `instapaylas/ui/theme.py` | Gündüz ve gece paletleri (`PALETTES`). `COLORS` yerinde güncellenir, değişiklik `theme_notifier().changed` ile duyurulur |
| `instapaylas/ui/main_window.py` | Ana pencere. Paylaşım `start_share(paths, caption, from_main)` ile başlar; geçmiş kaydı arka planda yapılır |
| `instapaylas/ui/captions_panel.py` | Kayıtlı açıklamalar paneli ve düzenleme penceresi |
| `instapaylas/ui/history_dialog.py` | Geçmiş penceresi: Hemen paylaş, Düzenle ve paylaş, Sil |
| `instapaylas/ui/widgets.py` | Bırakma alanı, küçük resim şeridi, Instagram önizlemesi, adım göstergesi, SVG simgeler |
| `instapaylas/ui/motion.py` | Solma geçişleri (test ortamında kapalı) |
| `instapaylas/addons/__init__.py` | Eklentiler: `install_addons(window)` çalışan pencereye dışarıdan bağlanır, hata yutar. `__main__.py`'deki tek satırla çağrılır |
| `instapaylas/addons/tag_groups.py`, `tag_bar.py` | Etiket grupları (`tag_groups.json`) ve açıklama altındaki düğme satırı |
| `instapaylas/addons/draft.py`, `draft_watch.py` | Otomatik taslak (`draft.json`): saniyede bir kaydeder, açılışta geri yükler, paylaşınca siler |
| `instapaylas/addons/vault.py` | API anahtarları: işletim sisteminin kasası (`keyring`). Testlerde bellek içi kasa kullanılır |
| `instapaylas/addons/profiles.py`, `profile_migrate.py` | Hesap profilleri (`profiles.json`, anahtarsız) ve eski `config.json`'dan taşıma |
| `instapaylas/addons/profile_bar.py` | Hesap seçici. Etkin profili `window.config` ve `client_factory`'ye bağlar |
| `instapaylas/addons/profile_wizard.py`, `profile_manage.py` | Kurulum sihirbazı ve hesap yönetimi |
| `instapaylas/addons/providers/` | Ara programlar. Yeni biri eklenirken `__init__.py`'deki kurallara uyulur |
| `instapaylas/addons/palettes.py` | Altı renk paleti. `PALETTES` sözlüğünü yerinde günceller (testlerde `conftest.py` geri alır) |
| `instapaylas/addons/studio/install.py` | Klasik ekranı `QStackedWidget` içine alır, stüdyoyu yanına koyar. Eklentilerde yalnızca `planla`, `yapay_zeka` ve `marka` bundan sonra gelir |
| `instapaylas/addons/studio/page.py` | Stüdyo sayfası. `attach` yalnızca `window._refresh` ve `status_label.setText`'i sarar; paylaşım `window._share` ile başlar |
| `instapaylas/addons/studio/edit.py` | Qt'siz görüntü motoru: `render(foto, tarif, "feed"/"story")`. Tuval, önizleme ve kayıt aynı işlevi kullanır |
| `instapaylas/addons/studio/session.py`, `canvas.py` | Açık fotoğraf ve geri alma; tuval, araçlar, yazı ve stil paneli |
| `instapaylas/addons/studio/library.py`, `store.py`, `templates.py` | Sol sütun; hazırlanan görseller (`studio/`); şablonlar (`templates.json`) |
| `instapaylas/addons/studio/preview.py`, `avatar.py` | Gönderi ve hikâye önizlemesi, gönderi şeridi; hesap başına profil fotoğrafı (`avatars/`) |
| `instapaylas/addons/planner/store.py`, `runner.py` | Planlar (`plans.json`, `plans/<id>/`) ve saati gelince paylaşma. "Paylaşılıyor" istekten önce diske yazılır; hiçbir hatada yeniden denenmez |
| `instapaylas/addons/planner/single.py` | Programın tek kopyası (`program.lock`). Eklentilerin **ilki** olmalı: ikinci kopya aynı planı iki kez paylaşırdı |
| `instapaylas/addons/planner/tray.py`, `dialogs.py`, `install.py` | Saatin yanındaki simge ve kapanış; Planla ve Planlananlar pencereleri; bağlama |
| `instapaylas/addons/ai/scenes.py`, `cutout.py` | Sahneler ve istemler; ürünü bilgisayarda kesme (ISNet, `models/`), yeni fona yerleştirme. Ortak hata `AiError` (`unsure`: ücret yazılmış olabilir) |
| `instapaylas/addons/ai/accounts.py`, `services.py` | Hesaplar (`ai.json`, anahtarlar kasada `ai-<firma>`); Google, OpenAI, OpenRouter, Cloudflare istekleri |
| `instapaylas/addons/ai/maker.py` | Akış. Ham sonuç `ai/<id>.yeni.jpg`, onaylanınca `<id>.jpg`; açılışta `.yeni` kalanlar kurtarılır |
| `instapaylas/addons/ai/dialog.py`, `accounts_dialog.py`, `worker.py`, `install.py` | Pencereler, arka plan işi, stüdyoya bağlama (`page.close_guards`) |
| `instapaylas/addons/brand/fonts.py`, `message.py`, `kit.py` | Yazı tipleri; konu ve mesaj bölme; hesap başına marka (`brands/<profil>/`) |
| `instapaylas/addons/brand/paint.py`, `layouts.py` | Çizim araçları (`Canvas`) ve sekiz tasarım: `draw(anahtar, marka, Post, "feed"/"story")`. Önizleme ve kayıt aynı işlevi kullanır |
| `instapaylas/addons/brand/backdrop.py` | Yapay zekâ arka planı (`brand_backdrops/`). İsteğe mesaj, mağaza adı, logo ve ürün girmez |
| `instapaylas/addons/brand/brand_dialog.py`, `dialog.py`, `install.py` | Marka ve Paylaşım hazırla pencereleri; stüdyoya bağlama, açılış temizliği (`brand_posts/`) |

## Bilinen tuzaklar

- **Tanınmayan yapay zekâ anahtarı hiçbir firmaya denenmez**, kullanıcıya sorulur. Bir basış tek ücretli istektir.
- **`raise … from None` `__context__`'i silmez:** ağ hatası anahtarı taşıdığı için `services._send` hatayı `except`
  bloğunun dışında fırlatır.

- **Stüdyo yazı tipi:** `studio/assets/` PyInstaller'a `--add-data` ile verilir (`build.yml`, `build.sh`,
  `build.bat`). Derlemede `scripts/studyo_kontrol.py` bunu dener.
- **Marka yazı tipleri:** `brand/assets/` da öyle; `scripts/marka_kontrol.py` dener. `fonts.load()` arka plan çiziminden
  önce ana iş parçacığında çağrılır.
- **Hazırlanan görsel güncellenmez, yenisi yazılır:** taslak ve geçmiş eski dosyaya bakıyor olabilir.

- **Satır içi stil taşması:** Bir QLabel'a `setStyleSheet("background: …")` verilirse alt
  bileşenlerine de geçer. Satır içi stil her zaman objectName ile sınırlandırılır:
  `QLabel#ad { … }`.
- **Tema rengi:** `COLORS` sözlüğünü kopyalama, her zaman yerinde oku. Tema değişince yenilenmesi
  gereken bileşen `theme_notifier().changed` sinyaline **bağlı bir metotla** bağlanır; lambda
  kullanılmaz, bileşen silinince bağlantı kendiliğinden kopmalı.
- **Windsor yükleme bağlantıları 30 dakikada geçersiz olur.** Görseller önceden değil, paylaşım
  anında yüklenir.
- **İstek adresi anahtarı taşır:** Windsor'a giden adresin içinde `api_key` var. Ağ hatasının metni
  kullanıcıya ya da günlüğe yazılmaz, `raise … from None` kullanılır.
- **Windows SmartScreen uyarısı:** Program imzasız olduğu için ilk açılışta uyarı çıkar.
  Çözüm seçenekleri `docs/YOL-HARITASI.md` dosyasında.
