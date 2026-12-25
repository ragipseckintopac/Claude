# Stüdyo Görünümü Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Çalışan pencerenin içine üç sütunlu bir stüdyo ekranı eklemek: klasörden seç, düzenle, gönderi ve hikâyeyi birlikte gör, paylaş ya da kaydet.

**Architecture:** Klasik ekran bir `QStackedWidget` içine alınır, stüdyo ikinci sayfadır. Fotoğraf listesi ve açıklama klasik pencerede kalır; stüdyo onları tek bir kancayla (`window._refresh`) izler ve paylaşımı `window._share` ile başlatır. Bütün görüntü işleri Qt'siz `edit.py` içindeki `render` işlevinden geçer.

**Tech Stack:** Python 3.12+, PySide6, Pillow, pytest, pytest-qt. Yeni paket yok.

**Spec:** `docs/superpowers/specs/2026-12-25-studyo-gorunumu-design.md`

## Global Constraints

- `instapaylas/` altında `addons/` dışındaki hiçbir dosya değişmez. Korumalı beş test dosyası değişmez.
- İkinci bir paylaşım yolu yoktur. Belirsiz hatada tekrar denenmez.
- Kullanıcının klasöründeki dosyalar hiçbir zaman değiştirilmez ya da silinmez.
- Stüdyonun kancalarındaki hata çekirdeğe sızmaz: yakalanır, `log.exception` ile yazılır.
- Tema sinyaline yalnızca metot bağlanır; satır içi stil objectName ile sınırlanır; metinler Türkçedir.
- Çalışmayan düğme gösterilmez: Planla ve yapay zekâ bu aşamada ekranda yoktur.
- Her görev tüm testlerle biter: `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q -n 4` → hepsi geçer.

## Review Focus

1. Düzenleme gönderiye eklenmeden Paylaş'a basılması: eski görsel sessizce gitmez, sorulur → Görev 7
2. Görsel hazırlanırken paylaşım başlaması: Paylaş kilitlidir; meşgulken biten iş gönderiyi değiştirmez → Görev 7
3. Bozuk, silinmiş, HEIC ya da çok büyük fotoğraf: program açık kalır, uyarı görünür → Görev 1, 3
4. Hesap değişince profil fotoğrafı ve hedef hesap yazısı da değişir → Görev 6, 7
5. Stüdyo kurulurken hata çıkması: klasik ekran bozulmadan yerinde kalır → Görev 8

## Dosyalar

`instapaylas/addons/palettes.py` ve `instapaylas/addons/studio/`: `__init__.py`, `edit.py`, `assets/` (Inter-Bold, OFL.txt), `store.py`, `library.py`, `templates.py`, `canvas.py`, `preview.py`, `avatar.py`, `page.py`, `install.py`.

---

### Task 1: Düzenleme motoru

**Files:** Create `studio/__init__.py`, `studio/edit.py`, `studio/assets/Inter-Bold.otf`, `studio/assets/OFL.txt`; Test `tests/test_studio_edit.py`

**Interfaces — Produces:**
- `Crop(ratio="1:1", cx=.5, cy=.5, scale=1.0)`; `ratio`: `"1:1" | "4:5" | "ozgun" | "9:16"`. `scale`, sığan en büyük çerçeveye orandır (0.2–1).
- `Text(text="", x=.5, y=.8, size=.08, color="#FFFFFF", plate=False)`; `size` çıktı yüksekliğine oran.
- `Recipe(style="yok", strength=100, light=50, contrast=50, vivid=50, turns=0, feed=Crop(), story=Crop("9:16"), feed_text=Text(), story_text=Text())`; hepsi `frozen`. `to_dict()`, `Recipe.from_dict(d)` (bilinmeyen ya da bozuk alan varsayılana döner).
- `STYLES: dict[str, str]` = aydinlik "Aydınlık", altin "Altın saat", film "Film", canli "Canlı", retro "Retro", siyah_beyaz "Siyah beyaz".
- `open_photo(path, max_side=None) -> Image` (EXIF yönü, saydamlık beyaza; hata → `EditError`, Türkçe, dosya adıyla).
- `crop_box(size, crop) -> (l, t, r, b)`; `grade(img, recipe) -> Image`; `render(img, recipe, target, max_width=None) -> Image`; `target`: `"feed" | "story"`. Sıra: döndür, kırp, küçült, stil ve ışık, yazı.
- `save_jpeg(img, path)`: geçici dosya + `os.replace`, kalite 95.

Çıktı: gönderi en fazla 1440 px genişlik, hikâye tam 1080×1920. Gönderi büyütülmez.

- [ ] **Step 1: Failing tests**
  - `test_neutral_recipe_keeps_pixels`: 800×800, `Recipe()` → aynı boyut, pikseller eşit.
  - `test_ratios`: 1200×1600 → 1:1 (1200, 1200), 4:5 oran 0.8, özgün (1200, 1600); hikâye (1080, 1920).
  - `test_crop_box_stays_inside`: `cx, cy ∈ {0, .5, 1}`, `scale ∈ {.2, 1}` → kutu görselin içinde, oran doğru.
  - `test_strength_zero_is_original`; `test_black_white_has_no_colour`; `test_light_and_contrast_direction`.
  - `test_every_style_changes_image`: altı stil, hepsi asıldan ve birbirinden farklı.
  - `test_text_is_drawn_turkish`: "YENİ SEZON ŞĞ" → pikseller değişir; emoji atılır, yalnızca emoji → çizim yok.
  - `test_long_text_wraps_inside`: 200 harf → yazı kenarlardan taşmaz.
  - `test_exif_rotation`, `test_transparent_png_on_white`, `test_broken_file_raises_edit_error`.
  - `test_recipe_roundtrip` ve bozuk sözlük → `Recipe()`.
- [ ] **Step 2:** `pytest tests/test_studio_edit.py -q` → FAIL (modül yok)
- [ ] **Step 3:** Uygula. Stiller Pillow ile: kanal eğrileri, `ImageEnhance`, `Image.blend(asıl, stilli, strength/100)`.
- [ ] **Step 4:** Tüm testler → PASS
- [ ] **Step 5:** Commit `Stüdyo: düzenleme motoru`

### Task 2: Renk paletleri

**Files:** Create `addons/palettes.py`; Modify `addons/__init__.py` (`("paletler", …)`, hesaplardan sonra), `tests/conftest.py` (her testten sonra `PALETTES` ve `COLORS` eski hâline döner); Test `tests/test_palettes.py`

**Interfaces — Produces:** `NAMES: dict[str, str]` = mavi "Mavi", mercan "Mercan", lavanta "Lavanta", turkuaz "Turkuaz", fusya "Fuşya", klasik "Klasik"; `SETS[name][mode]`; `load_palette() -> str` (varsayılan `"mavi"`), `save_palette(name)` (`prefs.json` içinde `"palette"`, diğer alanlar korunur), `apply_palette(name)` (`PALETTES`'i yerinde günceller, `apply_theme(app, prefs.load_theme())` çağırır), `install(window)`.

- [ ] **Step 1: Failing tests**
  - `test_all_sets_complete`: 6 palet × 2 mod, anahtarlar `PALETTES["light"]` ile aynı.
  - `test_contrast`: her sette (ink, muted) × (bg, card, soft), accent/accent_soft, accent/card, on_accent × (accent, grad_start, grad_end), danger/danger_soft ≥ 4.5.
  - `test_classic_is_unchanged`: "klasik" → bugünkü renkler.
  - `test_apply_updates_in_place`: `COLORS` aynı nesne, `changed` sinyali gelir, gece modu korunur.
  - `test_theme_switch_keeps_palette`; `test_pref_kept_with_theme`; bilinmeyen ad → "mavi".
- [ ] **Step 2:** → FAIL  **Step 3:** Uygula  **Step 4:** Tüm testler → PASS
- [ ] **Step 5:** Commit `Renk paletleri`

### Task 3: Fotoğraf kütüphanesi

**Files:** Create `studio/store.py`, `studio/library.py`; Test `tests/test_studio_library.py`

**Interfaces — Consumes:** Task 1. **Produces:**
- `StudioStore(root=data_dir()/"studio")`: `add(image, source, recipe) -> Path` (her zaman yeni ad, `<id>.jpg` + `<id>.json`), `info(path) -> (source: Path, recipe) | None`, `list() -> list[Path]` (yeni önce), `delete(path)`.
- `load_folder() -> Path | None`, `save_folder(path)` (`prefs.json` içinde `"folder"`).
- `scan(folder, query="") -> (paths, heic_count)`: en yeni önce, alt klasöre girmez, arama `tr_fold` ile.
- `PhotoModel(QAbstractListModel)`: `set_paths`, `set_marks(set[Path])`; küçük resmi yalnızca istenince arka planda (`QImage`, 220 px) üretir, okunamayan için uyarı kutusu.
- `LibraryPanel(QWidget)`: sinyaller `opened(Path)`, `toggled(Path)`, `delete_requested(Path)`, `template_chosen(str)`; `set_marks`, `refresh`; sekmeler Klasörüm (n), Hazırladıklarım, Şablonlar. Köşedeki daireye tıklamak `toggled`, resme tıklamak `opened`.

- [ ] **Step 1: Failing tests**
  - `test_scan_filters_sorts_searches`: jpg/PNG/webp gelir, txt ve alt klasör gelmez, "ELBİSE" araması "elbise_1.jpg" bulur, 2 heic → sayı 2.
  - `test_missing_folder_message`: "Klasör bulunamadı, yeniden seç".
  - `test_folder_remembered`.
  - `test_store_roundtrip`: `add` → `info` aynı kaynak ve tarif; ikinci `add` farklı dosya; bozuk json → `None`.
  - `test_large_folder_is_lazy`: 500 dosya → ekrana sığanlar kadar üretim isteği (< 60).
  - `test_broken_photo_shows_warning_tile`; `test_circle_toggles_tile_opens`.
- [ ] **Step 2:** → FAIL  **Step 3:** Uygula (`QListView`, simge kipi, kendi çizim sınıfı)  **Step 4:** → PASS
- [ ] **Step 5:** Commit `Stüdyo: fotoğraf kütüphanesi`

### Task 4: Şablonlar

**Files:** Create `studio/templates.py`; Test `tests/test_studio_templates.py`

**Interfaces — Produces:** `Template(id, name, recipe, builtin=False)`; `TemplateStore(path=data_dir()/"templates.json")`: `list()` (hazırlar önce: "Yeni sezon", "İndirim", "Yeni ürün"), `add(name, recipe)`, `delete(id)`, `.warning`; `apply(template, current) -> Recipe`: stil, ayarlar, oran ve yazı şablondan; çerçevenin yeri, boyu ve döndürme eldekinden.

- [ ] **Step 1: Failing tests** `test_builtins_first_and_undeletable`, `test_add_persists`, `test_empty_name_rejected`, `test_apply_keeps_crop_position_and_rotation`, `test_corrupt_file_backed_up`.
- [ ] **Step 2:** → FAIL  **Step 3:** Uygula  **Step 4:** → PASS
- [ ] **Step 5:** Commit `Stüdyo: şablonlar`

### Task 5: Tuval ve ayarlar

**Files:** Create `studio/canvas.py`; Test `tests/test_studio_canvas.py`

**Interfaces — Produces:**
- `EditSession(QObject)`: sinyal `changed`; `photo: Path | None`, `recipe`, `target`, `dirty`; `open(path, recipe=None, saved=None)` (hata → `EditError`), `set(**fields)`, `commit()` (geri alma noktası), `undo()`, `reset()`, `mark_saved(path)`, `preview(target) -> QImage` (en fazla 900 px'lik kopyadan).
- `Canvas(QWidget)(session)`: çerçeveyi sürükleme ve köşeden boyutlama, yazıyı sürükleme, basılı tutunca asıl fotoğraf, dosya bırakma (`dropped(Path)`).
- `ToolBar(session)`: Kırp (1:1, 4:5, Özgün, Hikâye 9:16), Yazı, Döndür, Geri al.
- `StylePanel(session)`: 6 stil kartı (açık fotoğrafın küçük hâliyle), 4 kaydırıcı, `add_clicked`, Önce / sonra, Sıfırla. `add_button` metni: gönderide yoksa "Gönderiye ekle", varsa "Gönderiyi güncelle".

- [ ] **Step 1: Failing tests**
  - `test_set_undo_reset`: üç değişiklik, iki geri alma, sıfırla → `Recipe()`; sürgü sürüklenirken tek geri alma adımı.
  - `test_dirty_until_saved`.
  - `test_drag_moves_crop_inside_photo`; `test_corner_resize_keeps_ratio`.
  - `test_target_switch_edits_own_crop`: hikâye kırpması gönderiyi değiştirmez.
  - `test_style_card_click_and_sliders`; `test_open_broken_keeps_old_photo`.
- [ ] **Step 2:** → FAIL  **Step 3:** Uygula. Önizleme en fazla 30 ms'de bir yenilenir (`QTimer`).  **Step 4:** → PASS
- [ ] **Step 5:** Commit `Stüdyo: tuval ve ayarlar`

### Task 6: Önizlemeler ve profil fotoğrafı

**Files:** Create `studio/preview.py`, `studio/avatar.py`; Test `tests/test_studio_preview.py`

**Interfaces — Produces:**
- `FeedPreview`, `StoryPreview`: `set_image(QImage)`, `set_account(name, avatar)`, `clicked`; gönderide `set_caption(text)`.
- `PostStrip`: `set_items(paths)`, `selected(int)`, `removed(int)`, `make_cover(int)`.
- `AvatarStore(root=data_dir()/"avatars")`: `set(profile_id, path)` (ortadan kare, 512 px PNG), `get(profile_id) -> Path | None`, `remove(profile_id)`.
- `round_avatar(path | None, letter, size) -> QPixmap`: renkli halka; fotoğraf yoksa harf.
- `apply_to_classic(window, store)`: klasik başlıktaki logoya ve klasik önizlemeye de fotoğrafı koyar.

- [ ] **Step 1: Failing tests** `test_story_and_feed_update_together`, `test_caption_html_is_escaped`, `test_strip_signals`, `test_avatar_square_and_per_profile`, `test_avatar_missing_uses_letter`, `test_avatar_broken_file_keeps_old`, `test_classic_shows_avatar_after_account_change`.
- [ ] **Step 2:** → FAIL  **Step 3:** Uygula  **Step 4:** → PASS
- [ ] **Step 5:** Commit `Stüdyo: önizlemeler ve profil fotoğrafı`

### Task 7: Stüdyo sayfası

**Files:** Create `studio/page.py`; Test `tests/test_studio_page.py`

**Interfaces — Consumes:** Görev 1–6, `window.image_paths`, `caption_edit`, `share_button`, `_share`, `paths_in_use`, `open_history`, `_choose_caption`, `TagBar(window, store)`. **Produces:** `StudioPage(window)`: `sync()` (klasik pencereden okur), `add_current() -> bool`, `share()`, `export(kind)`; `kind`: `"feed" | "story" | "both"`; `ask_unsaved(parent) -> "add" | "skip" | "cancel"`; sinyal `classic_requested`.

Kurallar: açıklama iki kutu arasında metin farklıysa eşitlenir. Görsel tek iş parçacıklı havuzda hazırlanır, iş sürerken Paylaş ve Ekle kilitlidir. Güncelleme yeni dosya yazar ve listede aynı sırayı alır. `window.status_label` metni stüdyoda da görünür. Kaydederken var olan dosyanın üzerine sorulmadan yazılmaz.

- [ ] **Step 1: Failing tests**
  - `test_end_to_end_share`: klasör → aç → stil → yazı → ekle → paylaş; `client.posted` bir kez, açıklama doğru, yüklenen görsel stüdyo dosyası, geçmişte kayıt var.
  - `test_unsaved_edit_asks_before_share`: "cancel" → paylaşım yok; "skip" → eldeki gönderi; "add" → yeni görsel hazırlandıktan sonra bir kez paylaşılır.
  - `test_share_locked_while_rendering_and_busy`; `test_render_finishing_while_busy_leaves_post`.
  - `test_double_click_shares_once`; `test_ambiguous_error_is_shown_and_not_retried`.
  - `test_caption_syncs_both_ways`; `test_limit_ten`; `test_update_keeps_position`.
  - `test_reopen_post_photo_restores_recipe`; `test_history_edit_loads_into_studio`.
  - `test_account_change_updates_target`: "gönderi @hesap hesabına gidecek".
  - `test_export_story_size_and_no_overwrite`; `test_disk_full_keeps_edit`.
  - `test_delete_refused_when_in_post`; `test_original_files_untouched` (bayt bayt).
- [ ] **Step 2:** → FAIL  **Step 3:** Uygula  **Step 4:** → PASS
- [ ] **Step 5:** Commit `Stüdyo: sayfa ve paylaşım bağlantısı`

### Task 8: Pencereye bağlama

**Files:** Create `studio/install.py`; Modify `addons/__init__.py` (`("studyo", …)` en sonda), `.github/workflows/build.yml`, `build.sh`, `build.bat` (`--add-data "instapaylas/addons/studio/assets:instapaylas/addons/studio/assets"`), `scripts/kasa_kontrol.py` yanında yeni `scripts/studyo_kontrol.py`; Test `tests/test_studio_install.py`

**Interfaces — Produces:** `install(window) -> StudioPage`: önce sayfayı kurar, ancak başarılıysa merkezi yığına alır. `window._refresh`, `status_label.setText` sarmalanır (asıl her zaman çağrılır). Klasik başlığa "Stüdyo" düğmesi eklenir. Son görünüm `prefs.json` `"view"` alanında durur. Kapanırken süren hazırlık beklenir.

- [ ] **Step 1: Failing tests** `test_opens_in_studio`, `test_switch_to_classic_and_back_keeps_post`, `test_view_remembered`, `test_failure_leaves_classic_intact` (`StudioPage` hata verir → klasik merkez aynı nesne, paylaşım çalışır), `test_hook_error_does_not_break_share`, `test_narrow_screen_opens_classic`, `test_draft_restored_into_studio`, `test_font_asset_exists`.
- [ ] **Step 2:** → FAIL  **Step 3:** Uygula. `studyo_kontrol.py` derlenmiş programda yazı tipini yükleyip yazılı bir görsel üretir; `build.yml` Windows'ta çalıştırır.  **Step 4:** → PASS
- [ ] **Step 5:** Commit `Stüdyo: pencereye bağlama`

### Task 9: Gözle kontrol ve belgeler

**Files:** Modify `README.md`, `CLAUDE.md`, `docs/YOL-HARITASI.md`; Create `docs/tasarim/studyo-{gunduz,gece}.png`

- [ ] **Step 1:** Ekran görüntüleri: 1440×880 ve 1180×760, gündüz ve gece, altı palet, uzun mağaza adı, boş hâl. Taşma ve okunmayan yazı düzeltilir.
- [ ] **Step 2:** 500 fotoğraflık (12 MP) klasörle açılış, kaydırma ve sürgü tepkisi ölçülür. Beklenen: arayüz tek seferde 100 ms'den uzun donmaz.
- [ ] **Step 3:** Belgeler güncellenir: kullanım, klasik görünüme dönüş, dosyaların yeri, sıradaki aşamalar.
- [ ] **Step 4:** `git diff --stat fbe4aa6 -- instapaylas ':!instapaylas/addons'` → boş. Tüm testler → PASS.
- [ ] **Step 5:** Commit ve gönderim; GitHub'da Windows ve Mac derlemesi → başarılı.
