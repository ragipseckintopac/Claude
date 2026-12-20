# Yeni Arayüz Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Onaylanan taslağı PySide6 arayüzüne geçirmek.
**Architecture:** `instapaylas/ui/` altında tema + küçük bileşenler; `MainWindow` bunları birleştirir, paylaşım akışı değişmez.
**Tech Stack:** PySide6, pytest-qt.
**Spec:** `docs/superpowers/specs/2026-12-20-yeni-arayuz-design.md`

## Global Constraints
- Mevcut `MainWindow` arayüzü korunur: `add_images`, `image_paths`, `share_button`, `upload_button`, `caption_edit`, `counter_label`, `status_label`, `client_factory`; ✕ butonları `objectName == "remove_button"`.
- Renkler ve metinler spec'teki gibi; tüm metinler Türkçe.
- `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q` her görev sonunda yeşil.

## Review Focus
1. Koyu modlu Windows'ta yazılar okunur kalmalı (açık palet zorlanır).
2. Sürükle-bırakta klasör/PDF gibi dosyalar sessizce yok sayılmalı, 10 sınırı yine uygulanmalı.
3. Sıralama değişince önizleme ve numaralar güncellenmeli; paylaşım yeni sırayı kullanmalı.
4. Son görsel kaldırılınca önizleme boş duruma dönmeli, çökmemeli.
5. Paylaşım sürerken sürükle-bırak ve sıralama da kilitli olmalı.

---

### Task 1: Tema ve yardımcılar
**Files:** Create `instapaylas/ui/theme.py`, `instapaylas/ui/imageutil.py`; Test `tests/test_ui_parts.py`
**Interfaces:** Produces `apply_theme(app: QApplication) -> None`, `COLORS: dict[str, str]`; `load_pixmap(path: Path, max_side: int) -> QPixmap` (EXIF yönü uygulanmış, okunamazsa null); `count_hashtags(text: str) -> int`.
- [ ] Tests: `test_apply_theme_forces_light_palette` (Window rengi #F7F3EE), `test_load_pixmap_applies_exif` (400×300 Orientation=6 → h>w), `test_load_pixmap_bad_file_is_null`, `test_count_hashtags` ("#a #b c#d #a" → 3; "#" tek başına sayılmaz).
- [ ] RED → implement → GREEN → commit.

### Task 2: Bileşenler
**Files:** Create `instapaylas/ui/widgets.py`; Test `tests/test_ui_parts.py`
**Interfaces:** Produces
- `DropZone(QFrame)`: sinyal `files_dropped(list[Path])`, `button` (QPushButton "Görsel Yükle"), `set_enabled_for_drop(bool)`; yalnızca .jpg/.jpeg/.png/.webp dosyaları iletir.
- `ThumbnailStrip(QWidget)`: `set_images(paths)`, sinyaller `removed(int)`, `moved(int, int)`, `selected(int)`, `add_clicked()`; `set_locked(bool)`.
- `PostPreview(QFrame)`: `show_post(paths: list[Path], index: int, caption: str)`; `empty` durumunda "Görsel seçilmedi".
- `StepIndicator(QWidget)`: `set_stage(stage: int)` (0 boş, 1 hazırlanıyor, 2 yükleniyor, 3 paylaşılıyor, 4 bitti), `stage_for_message(msg: str) -> int` (statik).
- [ ] Tests: drop filtresi (jpg+pdf+klasör → yalnızca jpg), strip ✕ → `removed(1)`, strip numaraları "1","2","3", `moved` sinyali `move_item(0,2)` ile, preview boş durum + "2/3" rozeti, `stage_for_message("Yükleniyor…") == 2`.
- [ ] RED → implement → GREEN → commit.

### Task 3: Ana pencereyi yeni düzene geçir
**Files:** Modify `instapaylas/ui/main_window.py`, `instapaylas/__main__.py` (apply_theme); Modify `tests/test_ui.py`
- [ ] Yeni testler: `test_reorder_changes_publish_order` (move 0→2 sonra paylaş → client'e giden sıra), `test_drop_respects_ten_limit`, `test_too_many_hashtags_disables_share` (31 etiket), `test_preview_follows_selection_and_removal`, `test_connection_chip_reflects_api_key`, `test_close_while_busy_is_ignored`, `test_steps_advance_during_share`.
- [ ] Mevcut testler aynen geçmeli (share_button metni "Paylaş" ile başlar).
- [ ] RED → implement → GREEN → ekran görüntüsü (offscreen) → commit.

### Task 4: Paketleme ve gönderim
- [ ] Push; GitHub Actions Windows/Mac derlemesi yeşil.
