# Paylaşım hazırla (marka kimliğiyle) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Kullanıcı mesajını yazınca program kendi logosu, renkleri ve yazı tipiyle dört hazır tasarım çıkarsın.

**Architecture:** `instapaylas/addons/brand/` altında penceresiz katmanlar (yazı tipi, marka, mesaj, çizim araçları, tasarımlar, arka plan) ve iki pencere. Tasarımlar `QPainter` ile `QImage`'a çizilir; önizleme ve kayıt aynı işlevi kullanır. Stüdyoya `install.py` bağlar.

**Tech Stack:** Python 3.12, PySide6 6.12, Pillow, numpy, requests, pytest-qt.

**Spec:** `docs/superpowers/specs/2026-12-28-marka-paylasimi-design.md`

## Global Constraints

- `instapaylas/` içinde `addons/` dışındaki hiçbir dosya değişmez; korunan beş test dosyası değişmez ve geçer.
- Arayüz metinleri Türkçe. Boyutlar: gönderi 1080×1350, hikâye 1080×1920. Hikâyede üst 250 ve alt 340 piksele yazı ve logo konmaz.
- Yazı tipleri OFL-1.1; `ğüşıöçĞÜŞİÖÇ₺%` hepsinde bulunur; lisans metinleri `brand/assets/` içinde. Klasör PyInstaller'a `--add-data` ile verilir.
- Mesaj, logo ve ürün fotoğrafı arka plan isteğine girmez. Bir basış bir istek; otomatik yeniden deneme yok; belirsiz hatada `AiError(unsure=True)`.
- Anahtar ve ham ağ hatası dosyaya, ekrana, günlüğe yazılmaz.
- Hazırlanan görsel güncellenmez, her Kullan yeni dosya yazar. Eklenti hiçbir şeyi paylaşmaz.
- Tema: `COLORS` yerinde okunur, sinyale bağlı metot, satır içi stil objectName ile sınırlı. Pencere 1280×720 ekrana sığar.
- Testler ağa çıkmaz. Her görev: önce kırmızı, sonra yeşil, tüm testler, commit.

## Review Focus

1. Uzun tek sözcük, emoji ya da yalnız boşluk yazılınca: taşma ya da boş kutu yerine küçülme veya "Mesajı kısalt" (Görev 3, 4).
2. Hızlı yazarken eski çizim yenisinin üstüne gelmez; Kullan her zaman ekranda yazanı kaydeder (Görev 6).
3. Hesap değiştirilince ya da silinince başka butiğin logosu görünmez (Görev 2, 7).
4. Arka plan çizilirken pencere ya da program kapanınca ücreti ödenmiş sonuç kaybolmaz, ikinci istek doğmaz (Görev 5, 6, 7).
5. Beyaz logo beyaz zeminde, tek renkli ya da çok küçük/çok geniş logoda sonuç yine okunur (Görev 2, 4).

---

### Task 1: Yazı tipleri ve mesaj

**Files:** Create `addons/brand/__init__.py`, `fonts.py`, `message.py`, `assets/*.ttf` + `assets/OFL-*.txt`; Test `tests/test_brand_text.py`

**Produces:**
- `STYLES: dict[str, str]` = `{"zarif": "Zarif", "modern": "Modern", "el": "El yazısı", "guclu": "Güçlü"}`; `font(style, role, px) -> QFont`, `role` `"display" | "body"`. Zarif: Playfair Display + Jost; modern: Jost 700 + Jost 500; el: Great Vibes + Jost; güçlü: Archivo Black + Jost. Playfair'de satır rakamı (`lnum`) açık.
- `Lines(top: str, big: str, bottom: str)`; `split(message) -> Lines`; `TOPICS: tuple[Topic, ...]`, `Topic(key, name, sample: Lines, scene)`; anahtarlar `indirim yeni_urun yeni_sezon duyuru ozel_gun`.

- [ ] **Step 1: Testler**
  - `test_every_font_has_turkish_and_lira`: her stil ve rol için `QFontMetrics.inFontUcs4`; `QFontInfo(f).family()` istenen aile.
  - `test_split_message` (parametreli): `"Kışlıklarda %30 indirim"` → `("Kışlıklarda", "%30", "indirim")`; `"Yeni elbise 749 ₺"` → `("Yeni elbise", "749 ₺", "")`; `"749TL'ye elbise"` → big `"749TL'ye"`; `"%20 - %50 indirim"` → big `"%20 - %50"`; `"3 al 2 öde"` → `("", "3 al 2 öde", "")`; `"Mutlu yıllar"` → big tamamı; `"31 Aralık'ta kapalıyız"` → big tamamı (tarih fiyat sayılmaz); `""` → üçü boş; altı sözcükten uzun ve rakamsız mesajda ilk cümle ya da ilk dört sözcük big, kalanı bottom.
  - `test_split_keeps_every_word`: bölünen parçaların birleşimi mesajın sözcükleriyle aynı.
- [ ] **Step 2: Kırmızı** — `bash $D/t.sh tests/test_brand_text.py` → modül yok.
- [ ] **Step 3: Yaz.** Yazı tipleri Google Fonts'tan statik TTF; bir kez yüklenir.
- [ ] **Step 4: Yeşil, commit** — `Paylaşım hazırla: yazı tipleri ve mesajı bölme`

### Task 2: Marka

**Files:** Create `addons/brand/kit.py`; Test `tests/test_brand_kit.py`

**Produces:**
- `Brand(name, dark="#2b2b2b", light="#faf6f0", accent="#c9503c", font="zarif", line="", logo: Path | None = None)` (frozen).
- `BrandStore(root=None)`: `get(profile_id) -> Brand | None`, `save(profile_id, brand, logo: Image | None = None, keep_logo=True) -> Brand`, `delete(profile_id)`. Yer: `<veri>/brands/<kimlik>/brand.json`, `logo.png` (en uzun kenar 1024).
- `suggest_colors(logo: Image) -> tuple[str, str, str]` (koyu, açık, vurgu); `plain_background(img) -> Image | None` (düz fonluysa saydam RGBA, değilse None); `open_logo(path) -> Image` (RGBA, saydam kenar kırpılır; açılamazsa `EditError`); `contrast(a, b) -> float` (WCAG).

- [ ] **Step 1: Testler**
  - `test_colors_come_from_logo`: patlıcan ve pembe logoda koyu ve vurgu bu renklere yakın; `contrast(koyu, açık) >= 7`; siyah-beyaz ve saydam tek renk logoda hata yok, varsayılan vurgu.
  - `test_plain_background`: beyaz fondaki logoda köşe saydam, logo pikseli aynı, kenardan ulaşılmayan beyaz (o harfinin içi) korunur; fotoğraf gibi fonda None; zaten saydam logoda None.
  - `test_each_account_has_own_brand`, `test_delete_removes_logo`, `test_profile_id_cannot_leave_folder` (`"../x"`).
  - `test_broken_brand_file_is_ignored`: bozuk JSON, geçersiz renk, bilinmeyen yazı tipi → varsayılan alanlar; logo dosyası yoksa `logo is None`.
  - `test_logo_edge_cases`: 4000×40, 8×8, tamamen saydam logo → ilk ikisi açılır, üçüncüsü "Logo boş görünüyor" `EditError`.
- [ ] **Step 2: Kırmızı**
- [ ] **Step 3: Yaz.** Düz fon: kenar piksellerinin %95'i ortancaya 12 birim yakın; kenardan başlayan taşma dolgusu, yumuşak kenar. Renkler: 6 bitlik kümeler, doygunluk × alan sıralaması.
- [ ] **Step 4: Yeşil, commit** — `Paylaşım hazırla: marka kimliği`

### Task 3: Çizim araçları

**Files:** Create `addons/brand/paint.py`; Test `tests/test_brand_paint.py`

**Produces:**
- `Canvas(size, background: QImage | None = None)`: `image: QImage`, `safe: QRectF` (hikâyede 250/340 pay), `boxes: list[tuple[str, QRectF]]` (çizilen yazı, logo ve ürünün gerçek sınırları).
- `Canvas.text(text, rect, style, role, color, max_px, min_px=30, align=Qt.AlignCenter, lines=2, upper=False, spacing=0) -> QRectF`; sığmazsa `DoesNotFit`. Büyük harf Türkçe kuralla (`tr_upper`).
- `Canvas.photo(image, rect, cut: bool, shape: "kemer" | "kutu" | "yuvarlak") -> QRectF`; `Canvas.logo(brand, rect, ground)`; `readable(ground, *choices) -> str` (en az 4.5 karşıtlık veren ilk renk, yoksa siyah/beyaz).
- `DoesNotFit(Exception)`; `to_pil(QImage) -> Image`, `to_qimage(Image) -> QImage`.

- [ ] **Step 1: Testler**
  - `test_text_never_leaves_its_box`: gerçek boyalı pikseller kutunun içinde (dört stil; "Kışlıklarda", "İĞÜŞ", `g` ve `ş` kuyrukları, El yazısı taşması).
  - `test_long_text_wraps_then_shrinks`, `test_unfittable_text_is_refused` (60 harflik tek sözcük dar kutuda `DoesNotFit`), `test_lone_word_is_not_split`.
  - `test_readable_color`: pembe zeminde beyaz elenir; orta gri zeminde siyah ya da beyaz.
  - `test_logo_gets_plate_only_when_lost`: beyaz logo açık zeminde plaka alır, koyu zeminde almaz; oran korunur; logosuz markada mağaza adı yazılır.
  - `test_photo_shapes`: kesik ürün oranını korur; kesilmemiş fotoğraf çerçeveyi doldurur, dışına taşmaz.
- [ ] **Step 2: Kırmızı**
- [ ] **Step 3: Yaz.** Ölçü `QPainterPath.addText` sınırıyla (yazı tipi ölçüsü el yazısında taşıyor). Yazı yol olarak doldurulur; emoji yolda çıkmadığı için `printable` ile elenir.
- [ ] **Step 4: Yeşil, commit** — `Paylaşım hazırla: yazı ve logo yerleştirme`

### Task 4: Sekiz tasarım

**Files:** Create `addons/brand/layouts.py`; Test `tests/test_brand_layouts.py`

**Produces:**
- `Post(topic, lines: Lines, note="", price="", product: Image | None = None, cut=False, logo_place="auto", swap=0, backdrop: Image | None = None)` (frozen).
- `Layout(key, name)`; `WITH_PRODUCT` = `rakam vitrin dergi fiyat`, `TEXT_ONLY` = `yazi kutlama cerceve serit`; `choices(post) -> tuple[Layout, ...]`.
- `draw(key, brand, post, kind: "feed" | "story") -> Canvas`; sığmazsa `DoesNotFit("Yazı sığmadı. Mesajı kısalt.")`.
- `logo_place`: `auto ust_sol ust_orta ust_sag alt_orta`; `swap` 0–2: zemin/yazı/vurgu renklerinin üç dağılımı.

- [ ] **Step 1: Testler** (sekiz tasarım × iki boyut × dört yazı tipi, küçük parametre kümesiyle)
  - `test_nothing_overlaps_or_leaves_safe_area`: kısa, uzun (90 harf) ve Türkçe harfli yazılar; ürün ince uzun, geniş ve kare. `boxes` içinde yazı-yazı, yazı-logo, yazı-ürün kesişimi yok. Tek izinli istisna: *Büyük rakam*'da ürün rakamın önüne geçer, rakamın en az %70'i görünür kalır.
  - `test_text_is_readable`: her yazının zemini ölçülür (çizimden önceki ortalama), karşıtlık ≥ 4.5; arka plan görseli açık, koyu ve karışıkken de.
  - `test_empty_lines_leave_no_gap`, `test_price_shown_once`, `test_every_logo_place`, `test_swaps_differ`.
  - `test_two_brands_look_different`: iki markanın görselleri farklı ve ikinci markada ilkinin renkleri yok.
  - `test_impossible_text_is_told`.
- [ ] **Step 2: Kırmızı**
- [ ] **Step 3: Yaz.** Örneklerdeki dört tasarım esas alınır. Her tasarım dikey bölgelere ayrılır, boş satırın yeri diğerlerine verilir.
- [ ] **Step 4: Gözle kontrol:** 8 tasarım × 2 boyut × 2 marka tek sayfada; düzelt.
- [ ] **Step 5: Yeşil, commit** — `Paylaşım hazırla: sekiz tasarım`

### Task 5: Yapay zekâ arka planı

**Files:** Modify `addons/ai/services.py`; Create `addons/brand/backdrop.py`; Test `tests/test_ai_services.py` (ekleme), `tests/test_brand_backdrop.py`

**Produces:**
- `services.draw_image(firm, key, prompt, ratio, session, model="", send_ratio=False) -> Result`. Google: aynı adres, yalnız metin; OpenAI: `POST https://api.openai.com/v1/images/generations` JSON (`model gpt-image-2.6-sunburst`, `quality high`, `size`, `output_format jpeg`); OpenRouter: `input_references` olmadan. `edit_photo` ile ortak cevap okuma tek işlevde.
- `backdrop_prompt(topic, brand) -> str`; `Backdrops(accounts, session=None, root=None)`: `firms() -> list[str]` (eklenmiş hesaplar), `make(topic, brand, firm) -> Backdrop`, `list() -> list[Path]` (yeniden eskiye), `delete(path)`; `Backdrop(path, cost, paid)`. Yer `<veri>/brand_backdrops/`. Oran 9:16 istenir; gönderi için ortası kullanılır.

- [ ] **Step 1: Testler**
  - `test_draw_image_requests`: üç firmanın adresi, başlığı, gövdesi; fotoğraf alanı yok; anahtar adreste yok.
  - `test_draw_image_errors_match_edit`: 401, 402, 429, 500, zaman aşımı ve okunamayan 200 `edit_photo` ile aynı mesajı ve `unsure` değerini verir.
  - `test_prompt_has_no_shop_text`: istemde mağaza adı, mesaj, sabit satır yok; renkler, konu ve "no text, no logo" var.
  - `test_folder_checked_before_paying`, `test_saved_before_returned`, `test_one_request_per_call`, `test_disk_full_after_paying_is_unsure`.
- [ ] **Step 2: Kırmızı** → **Step 3: Yaz** → **Step 4: Yeşil, commit** — `Paylaşım hazırla: yapay zekâ arka planı`

### Task 6: Pencereler

**Files:** Create `addons/brand/brand_dialog.py`, `dialog.py`; Test `tests/test_brand_dialogs.py`

**Produces:**
- `BrandDialog(store, profile_id, name, parent)`: logo seç/kaldır, "Fonu saydam yap" (yalnız öneri varsa), üç renk, yazı tipi, sabit satır, canlı örnek; `saved = Signal(object)`.
- `PostDialog(brand, studio_store, cut, backdrops, photo: Path | None, turns, parent)`: `used = Signal(object)`, `brand_requested = Signal()`, `released = Signal()`; `set_brand(brand)`, `busy`, `paying`. Kaynak görsel `<veri>/brand_posts/<id>.jpg`, `StudioStore.add(görsel, kaynak, Recipe(feed=Crop("4:5")))`.

- [ ] **Step 1: Testler**
  - `test_typing_redraws_four`, `test_late_drawing_is_ignored` (eski sıra numaralı sonuç atılır), `test_use_saves_what_is_written` (yazdıktan hemen sonra Kullan → son metin).
  - `test_message_split_until_edited_by_hand`, `test_topic_sample_only_when_empty`, `test_unfittable_disables_use_and_says_shorten`.
  - `test_product_cut_when_model_ready`, `test_without_model_framed_photo_and_offer`, `test_failed_cut_uses_framed_photo`, `test_model_download_can_be_cancelled`.
  - `test_backdrop_one_click_one_request`, `test_backdrop_reused_for_all_designs`, `test_close_while_paying_keeps_result`, `test_unsure_error_shown`.
  - `test_story_saved_to_chosen_file`, `test_story_disk_error_is_told`, `test_use_disk_error_is_told`.
  - `test_brand_dialog_suggests_colors_and_keeps_manual`, `test_brand_cancel_changes_nothing`.
- [ ] **Step 2: Kırmızı**
- [ ] **Step 3: Yaz.** Yazınca 200 ms beklenir; küçük resimler arka planda çizilir (`ai/worker.Task`). `QImage`/`QPainter` arka plan işinde, `QPixmap` yalnız ana işte. Kapanış ve ödeme kuralları `ai/dialog.py` ile aynı.
- [ ] **Step 4: Gündüz ve gece ekran görüntüsü, 1280×720 dahil; düzelt.**
- [ ] **Step 5: Yeşil, commit** — `Paylaşım hazırla: pencereler`

### Task 7: Bağlama, derleme, belgeler

**Files:** Create `addons/brand/install.py`, `scripts/marka_kontrol.py`; Modify `addons/__init__.py` (`("marka", _brand)` en sona), `addons/studio/page.py` (üst menüde gizli `post_button` "Paylaşım hazırla"), `build.yml`, `build.sh`, `build.bat`, `CLAUDE.md`, `README.md`, `docs/YOL-HARITASI.md`, `docs/tasarim/`; Test `tests/test_brand_install.py`

- [ ] **Step 1: Testler**
  - `test_button_opens_with_or_without_photo`, `test_first_use_asks_brand_then_opens`, `test_used_opens_in_studio_not_posted` (`window.image_paths` değişmez, Windsor'a istek yok).
  - `test_account_switch_uses_other_brand`, `test_deleted_account_brand_is_removed` (açılışta profili kalmayan marka silinir; profil listesi okunamazsa silinmez).
  - `test_unused_sources_cleaned_at_start` (kaynağı okunamayan bilgi dosyası varsa hiçbiri silinmez), `test_second_copy_does_not_clean`.
  - `test_close_asks_while_paying`, `test_without_studio_or_ai_program_opens` (yapay zekâ eklentisi yoksa yalnız düz arka plan).
- [ ] **Step 2: Kırmızı** → **Step 3: Yaz**
- [ ] **Step 4:** `marka_kontrol.py`: dört yazı tipiyle birer tasarım çizer, Türkçe harfleri ve farklı aileleri doğrular; Windows derlemesinde çalışır.
- [ ] **Step 5:** `docs/tasarim/yapay-zeka-*.png` çizim ürünle yenilenir; yeni ekran görüntüleri eklenir; belgeler.
- [ ] **Step 6: Tüm testler, commit** — `Paylaşım hazırla: stüdyoya bağlama ve derleme`

## Bitiş

- [ ] `git diff 3c9824d -- instapaylas ':!instapaylas/addons' tests/test_windsor.py tests/test_publisher.py tests/test_images.py tests/test_config.py tests/test_ui.py` boş.
- [ ] Bağımsız inceleme, tek düzeltme turu, push, Windows ve Mac derlemesi yeşil, indirme bağlantısı.
