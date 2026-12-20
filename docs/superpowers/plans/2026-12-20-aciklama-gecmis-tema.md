# Açıklama Listesi, Paylaşım Geçmişi, Gece/Gündüz Modu — Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Çalışan paylaşım çekirdeğine dokunmadan kayıtlı açıklama listesi, küçük resimli paylaşım geçmişi (Hemen paylaş / Düzenle ve paylaş) ve kullanıcının paletinden gece/gündüz teması eklemek.

**Architecture:** Arayüzden bağımsız üç küçük veri modülü eklenir: `storage` (atomik JSON + veri klasörü), `captions` ve `history`. `ui/theme.py` iki paletli, yeniden uygulanabilir hale gelir; `COLORS` yerinde güncellenen bir sözlük olur ve bir bildirici sinyal yayar. Ana pencere, paylaşımı "kaynak" bilgisiyle başlatan tek bir iç yönteme ayrılır. Böylece geçmişten "Hemen paylaş" aynı `_Worker` + `publish()` yolunu kullanır.

**Tech Stack:** Python 3.12/3.13, PySide6 (Qt 6), Pillow, pytest + pytest-qt.

**Spec:** `docs/superpowers/specs/2026-12-20-aciklama-gecmis-tema-design.md`

## Global Constraints

- `instapaylas/windsor.py`, `publisher.py`, `images.py` ve `config.py` **değişmez**. `tests/test_windsor.py`, `test_publisher.py`, `test_images.py`, `test_config.py` ve `tests/test_ui.py` değişmez ve geçer.
- Değişmesine izin verilen tek eski test: `tests/test_ui_parts.py::test_apply_theme_forces_light_palette`.
- Yeni bağımlılık yok. Bütün kullanıcı metinleri Türkçe.
- Veri klasörü: `INSTAPAYLAS_CONFIG` ayarlıysa onun klasörü, değilse `~/.instapaylas/`. Testler gerçek klasöre yazmaz.
- API anahtarı yeni hiçbir dosyaya yazılmaz.
- Okunabilirlik: yazı/zemin en az 4.5:1.
- Paletler, spec'teki tablodaki değerlerle birebir aynıdır (`#5A70AE`, `#44609A`, `#37725D` güncel değerler).
- Her davranış önce testle yazılır. Tam paket `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q` ile çalışır.

## Review Focus

1. **Geçmişten Hemen paylaş, ana ekran doluyken.** Ana ekrandaki görseller ve açıklama başarıda **temizlenmez**, hatada da değişmez. → Task 6 `test_history_share_keeps_main_content`
2. **Hemen paylaş onay penceresinde Enter.** Paylaşmaz; varsayılan düğme Vazgeç'tir. → Task 7 `test_confirm_dialog_default_is_cancel`
3. **Bozuk `captions.json` / `history/index.json`.** Program açılır, dosya `.bozuk-*` olarak yedeklenir, uyarı görünür. → Task 1 `test_read_json_backs_up_corrupt_file`, Task 5 `test_corrupt_captions_shows_warning`
4. **Tema değişince simgeler.** Eski renkte kalmaz. Gece modunda dişli simgesi açık renkte çizilir. → Task 4 `test_icons_follow_theme`
5. **Geçmiş kopyası yarıda kalırsa veya görseller elle silinmişse.** Yarım klasör kalmaz; kart düğmeleri devre dışı olur. → Task 3 `test_record_failure_leaves_no_folder`, Task 7 `test_missing_images_disable_buttons`

---

### Task 1: Veri klasörü, atomik JSON ve tercih dosyası

**Files:**
- Create: `instapaylas/storage.py`
- Create: `instapaylas/prefs.py`
- Test: `tests/test_storage.py`

**Interfaces:**
- Produces:
  - `storage.data_dir() -> Path`
  - `storage.read_json(path: Path, default) -> tuple[object, str | None]`: değer ve Türkçe uyarı. Uyarı yoksa `None`.
  - `storage.write_json(path: Path, data) -> None`
  - `storage.new_id() -> str`
  - `storage.now_iso() -> str`
  - `prefs.load_theme() -> str`: `"system"`, `"light"` veya `"dark"`.
  - `prefs.save_theme(mode: str) -> None`

- [ ] **Step 1: Write the failing tests**

```python
def test_data_dir_follows_config_env(tmp_path, monkeypatch):
    monkeypatch.setenv("INSTAPAYLAS_CONFIG", str(tmp_path / "x" / "c.json"))
    assert storage.data_dir() == tmp_path / "x"

def test_write_then_read_roundtrip(tmp_path):
    p = tmp_path / "a" / "d.json"
    storage.write_json(p, [{"t": "çğş"}])
    assert storage.read_json(p, []) == ([{"t": "çğş"}], None)
    assert not list(p.parent.glob("*.tmp"))

def test_read_missing_returns_default(tmp_path):
    assert storage.read_json(tmp_path / "yok.json", []) == ([], None)

def test_read_json_backs_up_corrupt_file(tmp_path):
    p = tmp_path / "d.json"; p.write_text("{bozuk", encoding="utf-8")
    value, warning = storage.read_json(p, [])
    assert value == [] and warning and "yedek" in warning
    assert not p.exists() and len(list(tmp_path.glob("d.json.bozuk-*"))) == 1

def test_read_wrong_type_is_corrupt(tmp_path):
    p = tmp_path / "d.json"; p.write_text('{"a": 1}', encoding="utf-8")
    assert storage.read_json(p, [])[0] == []     # beklenen liste, gelen sözlük

def test_new_id_unique():
    assert len({storage.new_id() for _ in range(200)}) == 200

def test_theme_pref_default_and_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("INSTAPAYLAS_CONFIG", str(tmp_path / "c.json"))
    assert prefs.load_theme() == "system"
    prefs.save_theme("dark"); assert prefs.load_theme() == "dark"
    (tmp_path / "prefs.json").write_text('{"theme": "mor"}', encoding="utf-8")
    assert prefs.load_theme() == "system"
```

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_storage.py -q`. Expected: FAIL (ModuleNotFoundError).
- [ ] **Step 3: Implement `storage.py` and `prefs.py`**
  - `data_dir()` uses `config.config_path().parent`, which already honours `INSTAPAYLAS_CONFIG`.
  - `read_json`:
    - Treats a value whose type differs from `type(default)` as corrupt.
    - Renames a corrupt file to `f"{name}.bozuk-{YYYYmmdd-HHMMSS}"`.
    - Warning text: `"{name} okunamadı; yedeği alındı, boş liste ile devam ediliyor."`
  - `write_json`:
    - Writes to `path.with_suffix(".tmp")` with `ensure_ascii=False, indent=2`, then calls `os.replace`.
    - Creates parent folders.
  - `new_id()`: `datetime.now().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3)`.
  - `now_iso()`: `datetime.now().astimezone().isoformat(timespec="seconds")`.
  - `prefs.json`: `{"theme": ...}`. Unknown values become `"system"`.
- [ ] **Step 4: Run** the same command. Expected: PASS.
- [ ] **Step 5: Commit** — `git add instapaylas/storage.py instapaylas/prefs.py tests/test_storage.py && git commit -m "Veri klasörü, atomik JSON ve tema tercihi"`

### Task 2: Açıklama listesi modeli

**Files:**
- Create: `instapaylas/captions.py`
- Test: `tests/test_captions.py`

**Interfaces:**
- Consumes: `storage.read_json`, `write_json`, `new_id`, `now_iso`, `data_dir`.
- Produces:
  - `@dataclass Caption(id: str, text: str, created_at: str, last_used_at: str)`
  - `CaptionStore(path: Path | None = None)`. Default path: `data_dir() / "captions.json"`. Attribute `.warning: str | None`.
  - Methods:
    - `.list(query: str = "") -> list[Caption]`
    - `.add(text: str) -> Caption | None`
    - `.update(id: str, text: str) -> None`
    - `.delete(id: str) -> None`
    - `.touch(id: str) -> None`
  - `normalize(text: str) -> str`
  - `tr_fold(text: str) -> str`

- [ ] **Step 1: Write the failing tests**

```python
def test_add_list_newest_used_first(store):
    a = store.add("Yeni sezon"); b = store.add("İndirim")
    assert [c.text for c in store.list()] == ["İndirim", "Yeni sezon"]
    store.touch(a.id)
    assert store.list()[0].id == a.id

def test_add_blank_is_ignored(store):
    assert store.add("  \n ") is None and store.list() == []

def test_duplicate_only_touches(store):
    a = store.add("Merhaba\r\ndünya  ")
    again = store.add("  Merhaba\ndünya")
    assert again.id == a.id and len(store.list()) == 1

def test_search_is_turkish_case_insensitive(store):
    store.add("İSTANBUL kargo"); store.add("ılık kahve")
    assert [c.text for c in store.list("istanbul")] == ["İSTANBUL kargo"]
    assert [c.text for c in store.list("ILIK")] == ["ılık kahve"]

def test_update_and_delete_persist(store, tmp_path):
    a = store.add("eski")
    store.update(a.id, "yeni")
    assert [c.text for c in CaptionStore(store.path).list()] == ["yeni"]
    store.delete(a.id)
    assert CaptionStore(store.path).list() == []

def test_update_to_existing_text_rejected(store):
    a = store.add("bir"); store.add("iki")
    with pytest.raises(ValueError, match="zaten var"):
        store.update(a.id, "iki")
```

The `store` fixture is `CaptionStore(tmp_path / "captions.json")`.

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_captions.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement**
  - `normalize`: change `\r\n` to `\n`, `rstrip` each line, then `strip` the whole text.
  - `tr_fold`: `İ→i`, `I→ı`, then `.lower()`.
  - `update` with blank text raises `ValueError("Açıklama boş olamaz.")`.
  - Text that matches another entry raises `ValueError("Bu açıklama listede zaten var.")`.
  - Every change writes immediately.
  - Sorting: `last_used_at` descending; ties broken by insertion order, newest first.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** — `"Açıklama listesi modeli"`

### Task 3: Paylaşım geçmişi modeli

**Files:**
- Create: `instapaylas/history.py`
- Test: `tests/test_history.py`

**Interfaces:**
- Consumes: Task 1 helpers; `captions.tr_fold` for search.
- Produces:
  - `@dataclass HistoryEntry(id: str, created_at: str, account_id: str, caption: str, images: list[str], post_id: str | None)`
  - `HistoryStore(root: Path | None = None)`. Default root: `data_dir() / "history"`. Index file: `root / "index.json"`. Attribute `.warning`.
  - Methods:
    - `.record(paths: list[Path], caption: str, account_id: str, post_id: str | None) -> HistoryEntry`
    - `.list(query: str = "") -> list[HistoryEntry]`
    - `.get(id) -> HistoryEntry | None`
    - `.delete(id) -> None`
    - `.image_paths(entry) -> list[Path]`
    - `.missing(entry) -> bool`
    - `.disk_usage() -> int`

- [ ] **Step 1: Write the failing tests**

```python
def test_record_copies_images_in_order(hstore, images):
    src = images(3)                       # g0.jpg, g1.jpg, g2.jpg (renkleri farklı)
    e = hstore.record(src, "açıklama", "178", "M1")
    paths = hstore.image_paths(e)
    assert [p.name for p in paths] == ["1.jpg", "2.jpg", "3.jpg"]
    assert [p.read_bytes() for p in paths] == [s.read_bytes() for s in src]
    src[0].unlink()
    assert not hstore.missing(e)          # orijinal silinse de kopya durur

def test_list_newest_first_and_persist(hstore, images):
    a = hstore.record(images(1), "a", "1", None); b = hstore.record(images(1), "b", "1", "M2")
    assert [x.id for x in HistoryStore(hstore.root).list()] == [b.id, a.id]

def test_search_caption(hstore, images):
    hstore.record(images(1), "Kış İNDİRİMİ", "1", None); hstore.record(images(1), "yaz", "1", None)
    assert [e.caption for e in hstore.list("indirimi")] == ["Kış İNDİRİMİ"]

def test_delete_removes_folder(hstore, images):
    e = hstore.record(images(2), "", "1", None)
    hstore.delete(e.id)
    assert hstore.list() == [] and not (hstore.root / e.id).exists()

def test_record_failure_leaves_no_folder(hstore, images, tmp_path):
    good = images(1)[0]
    with pytest.raises(OSError):
        hstore.record([good, tmp_path / "yok.jpg"], "x", "1", None)
    assert hstore.list() == [] and [p for p in hstore.root.iterdir() if p.is_dir()] == []

def test_missing_and_disk_usage(hstore, images):
    e = hstore.record(images(2), "", "1", None)
    assert hstore.disk_usage() > 0
    hstore.image_paths(e)[1].unlink()
    assert hstore.missing(e)
```

The `images` fixture creates JPEGs in different colours (as in `tests/test_ui.py`). `hstore` is `HistoryStore(tmp_path / "history")`.

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_history.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement**
  - Copy names: `f"{i}{src.suffix.lower()}"`, starting at 1, using `shutil.copy2`.
  - The folder is first written as `root / (id + ".part")`. On success it is renamed to `root / id` and the index is written. On error the `.part` folder is deleted and the exception is raised again.
  - `disk_usage` sums `st_size` over every file under `root`.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** — `"Paylaşım geçmişi modeli"`

### Task 4: Gece/gündüz teması

**Files:**
- Modify: `instapaylas/ui/theme.py`
- Modify: `instapaylas/ui/widgets.py`: icons and inline colours follow the theme.
- Modify: `instapaylas/ui/main_window.py`: theme button in the header; chip and share icon refresh.
- Modify: `instapaylas/__main__.py`: `apply_theme(app, prefs.load_theme())`, and redraws when the system colour scheme changes.
- Modify: `tests/test_ui_parts.py`: only `test_apply_theme_forces_light_palette`.
- Test: `tests/test_theme.py`

**Interfaces:**
- Consumes: `prefs.load_theme`, `prefs.save_theme`.
- Produces:
  - `PALETTES: dict[str, dict[str, str]]` with keys `"light"` and `"dark"`. Each palette has the roles from the spec table: `bg card soft ink muted line dash accent accent_hover accent_soft lilac peri ok ok_soft danger danger_soft`, plus `on_accent`, `grad_start`, `grad_end`.
  - `COLORS: dict`: updated in place to the active palette. The default is light.
  - `contrast(a: str, b: str) -> float`
  - `resolve_mode(mode: str) -> str`: `"light"` or `"dark"`.
  - `stylesheet(c: dict) -> str`
  - `apply_theme(app, mode: str = "light") -> str`: returns the resolved mode.
  - `current_mode() -> str`
  - `theme_notifier() -> ThemeNotifier`: a `QObject` with signal `changed(str)`.
  - `MainWindow.theme_button: QToolButton` with a menu of three `QAction`s, `objectName`s `theme_light`, `theme_dark`, `theme_system`.
  - `MainWindow.set_theme_mode(mode: str) -> None`

Gradient values:
- Light: `grad_start` `#5A70AE`, `grad_end` = accent, `on_accent` `#FFFFFF`.
- Dark: `grad_start` = accent `#8689B8`, `grad_end` = lilac `#C7B0C4`, `on_accent` = bg `#101018`.

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize("mode", ["light", "dark"])
def test_palette_text_contrast(mode):
    c = PALETTES[mode]
    for fg in ("ink", "muted", "ok", "danger"):
        for bg in ("bg", "card"):
            assert contrast(c[fg], c[bg]) >= 4.5, (fg, bg)
    for bg in ("accent", "accent_hover", "grad_start", "grad_end"):
        assert contrast(c["on_accent"], c[bg]) >= 4.5, bg

def test_user_palette_values():
    assert PALETTES["light"]["bg"] == "#FBF4EC" and PALETTES["light"]["accent"] == "#4F6BA6"
    assert PALETTES["light"]["ok_soft"] == "#86C5AE"
    assert PALETTES["dark"]["bg"] == "#101018" and PALETTES["dark"]["accent"] == "#8689B8"

def test_apply_dark_updates_colors_in_place_and_signals(qtbot):
    app = QApplication.instance(); same = COLORS
    with qtbot.waitSignal(theme_notifier().changed) as sig:
        assert apply_theme(app, "dark") == "dark"
    assert sig.args == ["dark"] and same is COLORS and COLORS["bg"] == "#101018"
    assert app.palette().color(QPalette.Window).name().upper() == "#101018"
    apply_theme(app, "light")

def test_icons_follow_theme(qtbot):
    app = QApplication.instance(); apply_theme(app, "dark")
    img = svg_pixmap("gear", 18).toImage()
    lit = [img.pixelColor(x, y) for x in range(img.width()) for y in range(img.height())
           if img.pixelColor(x, y).alpha() > 200]
    assert lit and min(c.lightness() for c in lit) > 150
    apply_theme(app, "light")

def test_theme_menu_saves_and_applies(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("INSTAPAYLAS_CONFIG", str(tmp_path / "c.json"))
    w = MainWindow(Config(api_key="K")); qtbot.addWidget(w)
    w.findChild(QAction, "theme_dark").trigger()
    assert prefs.load_theme() == "dark" and current_mode() == "dark"
    w.findChild(QAction, "theme_light").trigger()
```

Replace the old test as follows:

```python
def test_apply_theme_light_palette(qtbot):
    app = QApplication.instance()
    apply_theme(app, "light")
    assert app.palette().color(QPalette.Window).name().upper() == "#FBF4EC"
```

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_theme.py tests/test_ui_parts.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement**

  `apply_theme`:
  - Resolves the mode.
  - Calls `styleHints().setColorScheme`:
    - `light` → `Light`
    - `dark` → `Dark`
    - `system` → `Unknown`, so the OS decides. `resolve_mode("system")` reads `styleHints().colorScheme()`.
  - Sets Fusion, builds the palette as today (same roles), runs `COLORS.clear(); COLORS.update(PALETTES[resolved])`, sets the stylesheet, then emits `changed`.

  `stylesheet(c)`:
  - Today's rules with spec radii: `#card` 18 px, buttons 12 px.
  - `#shareButton` background: `qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 grad_start, stop:1 grad_end)`, colour `on_accent`; hover uses `accent_hover`.
  - `#logo` background: lilac→peri gradient.
  - New object names: `#historyCard`, `#captionRow`, `#dangerButton`, `#ghostButton` (transparent, `muted` text) and `#warning` (`danger` text on `danger_soft`).

  `svg_pixmap(name, size, color=None)`:
  - `None` means `COLORS["ink"]` at call time.
  - New icons: `sun`, `moon`, `clock`, `pencil`, `trash`, `bookmark`.

  `DropZone`, `PostPreview`, the chip and the share icon connect to `theme_notifier().changed` and redraw their icons and inline styles from `COLORS`. `PostPreview` re-runs `show_post` with its last arguments.

  The theme button icon is `sun` in light mode and `moon` in dark mode.

  In system mode, `__main__` connects `app.styleHints().colorSchemeChanged` to re-apply `"system"`.
- [ ] **Step 4: Run** the full suite. Expected: PASS. All previous tests are unchanged except the one test that was replaced.
- [ ] **Step 5: Commit** — `"Gece/gündüz teması: kullanıcı paletleri, anında geçiş, tercih kaydı"`

### Task 5: Kayıtlı açıklamalar paneli

**Files:**
- Create: `instapaylas/ui/captions_panel.py`
- Modify: `instapaylas/ui/main_window.py`
- Test: `tests/test_captions_ui.py`

**Interfaces:**
- Consumes: `CaptionStore`, `normalize`.
- Produces:
  - `CaptionsPanel(store: CaptionStore, parent=None)`, a `QFrame`. Signal `chosen(str)` emits the caption id.
  - Panel attributes:
    - `search_edit`
    - `new_button`
    - `list_widget`: a `QListWidget`; each item's `Qt.UserRole` is the id.
  - Panel methods:
    - `refresh()`
    - `edit(id)`
    - `remove(id)`
  - `CaptionEditDialog(text: str = "", current: str = "", parent=None)` with `text_edit`, `counter_label`, `use_current_button` and `result_text() -> str`.
  - `MainWindow` changes:
    - `captions: CaptionStore` (created in `__init__`).
    - `captions_button: QPushButton("Kayıtlı açıklamalar")`.
    - `captions_panel: CaptionsPanel`, hidden at start and toggled by the button. It sits in the caption card under the header row, height 220 px, and does not cover the preview.
    - `apply_caption(text: str) -> None`

Replace/append rule for `apply_caption`:
- If the box is empty, write the text into it.
- If the box has text, show a `QMessageBox` with the buttons **Değiştir**, **Sona ekle** and **Vazgeç**. **Vazgeç** is the default and Escape choice.
- Sona ekle result: `current.rstrip() + "\n\n" + text`.

- [ ] **Step 1: Write the failing tests**

```python
def test_choose_into_empty_box(win):
    win.captions.add("Yeni sezon")
    win.captions_button.click(); win.captions_panel.refresh()
    item = win.captions_panel.list_widget.item(0)
    win.captions_panel.list_widget.itemClicked.emit(item)
    assert win.caption_edit.toPlainText() == "Yeni sezon"

@pytest.mark.parametrize("answer,expected", [
    ("Değiştir", "B"), ("Sona ekle", "A\n\nB"), ("Vazgeç", "A")])
def test_choose_into_full_box_asks(win, monkeypatch, answer, expected):
    monkeypatch.setattr(cp, "ask_replace_or_append", lambda parent: answer)
    win.caption_edit.setPlainText("A"); win.apply_caption("B")
    assert win.caption_edit.toPlainText() == expected

def test_success_autosaves_caption(win, qtbot, images):
    win.add_images(images(1)); win.caption_edit.setPlainText("Kış koleksiyonu")
    win._share(); qtbot.waitUntil(lambda: not win._busy, timeout=5000); win.wait_for_background()
    assert [c.text for c in win.captions.list()] == ["Kış koleksiyonu"]

def test_failure_does_not_save_caption(...)          # FakeClient(error=WindsorError("x"))
def test_panel_delete_asks_and_removes(win, monkeypatch)   # cp.confirm_delete → True / False
def test_panel_new_and_edit(win, monkeypatch)              # CaptionEditDialog.exec monkeypatched
def test_captions_button_disabled_while_busy(win, images)
def test_corrupt_captions_shows_warning(tmp_path, monkeypatch, qtbot)  # bozuk captions.json → status_label "okunamadı"
```

Fixture notes:
- Create `tests/conftest.py` with fixtures shared by the new UI tests. `tests/test_ui.py` keeps its own local fixtures and is not edited; local fixtures override the conftest ones of the same name.
  - autouse `isolated_config`: sets `INSTAPAYLAS_CONFIG` to `tmp_path/c.json`.
  - `images(n)`: n JPEGs with different colours.
  - `FakeClient`: same as in `test_ui.py`.
  - `win`: `MainWindow(Config(api_key="KEY"), client_factory=lambda cfg: FakeClient())`, registered with `qtbot`.
- The module-level helpers `ask_replace_or_append(parent) -> str` and `confirm_delete(parent, what: str) -> bool` in `captions_panel.py` exist so tests can monkeypatch the dialogs.
- Task 5 runs before Task 6, so in Task 5 `win.wait_for_background()` may be a no-op stub: define it in Task 5, give it its real job in Task 6.

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_captions_ui.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement**
  - The panel row text is the first 2 lines, cut at 120 characters with "…".
  - Hovering a row shows small `pencil` and `trash` `#ghostButton`s via `setItemWidget`.
  - `MainWindow._on_success` calls `self.captions.add(caption)` only when the shared content came from the main screen or from history (both cases).
  - If `CaptionStore.warning` is set, the status line shows it at startup.
  - `_refresh` disables `captions_button` and hides the panel while busy.
- [ ] **Step 4: Run** the full suite. Expected: PASS.
- [ ] **Step 5: Commit** — `"Kayıtlı açıklamalar paneli ve başarıda otomatik kayıt"`

### Task 6: Paylaşımı kaynağa göre başlatma ve geçmişe kaydetme

**Files:**
- Modify: `instapaylas/ui/main_window.py`
- Test: `tests/test_history_share.py`

**Interfaces:**
- Consumes: `HistoryStore.record`, `CaptionStore.add`.
- Produces:
  - `MainWindow.history: HistoryStore`
  - `MainWindow.start_share(paths: list[Path], caption: str, from_main: bool) -> bool`: returns `False` if busy, invalid, or the API key is missing and still not entered.
  - `MainWindow.load_post(paths: list[Path], caption: str) -> None`: replaces the main screen content.
  - `MainWindow.has_draft() -> bool`: true if there are images or non-blank caption text.
  - `MainWindow.history_saved: Signal(str)`: the entry id, emitted after the background record finishes; used by tests to wait.
  - `MainWindow.wait_for_background(ms: int = 5000) -> None`

How the existing methods change:
- `_share()` becomes `start_share(list(self.image_paths), caption, from_main=True)`.
- `_on_success`:
  - If `from_main`, clears the main screen exactly as today.
  - Then records the history entry on a `QThreadPool` runnable with the shared paths, caption, `config.account_id` and `_post_id(result)`.
  - On a record error, the status gets `" · geçmişe kaydedilemedi"` appended.
- `closeEvent` also waits up to 5 s for the background record to finish.

- [ ] **Step 1: Write the failing tests**

```python
def test_success_records_history(win, qtbot, images):
    win.add_images(images(2)); win.caption_edit.setPlainText("kayıt")
    with qtbot.waitSignal(win.history_saved, timeout=5000):
        win._share()
    e = win.history.list()[0]
    assert e.caption == "kayıt" and e.post_id == "M1" and len(e.images) == 2

def test_failure_records_nothing(...)                 # WindsorError → history.list() == []
def test_ambiguous_failure_records_nothing(...)       # WindsorError(ambiguous=True)

def test_history_share_keeps_main_content(win, qtbot, images):
    draft = images(1); win.add_images(draft); win.caption_edit.setPlainText("taslak")
    other = images(2)
    with qtbot.waitSignal(win.history_saved, timeout=5000):
        assert win.start_share(other, "eski", from_main=False)
    assert win.image_paths == draft and win.caption_edit.toPlainText() == "taslak"
    assert win.history.list()[0].caption == "eski"

def test_start_share_refused_while_busy(...)          # gate'li FakeClient; ikinci çağrı False
def test_load_post_replaces_content(win, images)
```

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_history_share.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** Store `(paths, caption, from_main)` on the window for the success handler. Keep every existing behaviour in `tests/test_ui.py` unchanged.
- [ ] **Step 4: Run** the full suite. Expected: PASS, including all of `tests/test_ui.py`.
- [ ] **Step 5: Commit** — `"Paylaşım kaynağı ayrımı ve başarılı paylaşımları geçmişe kaydetme"`

### Task 7: Geçmiş penceresi

**Files:**
- Create: `instapaylas/ui/history_dialog.py`
- Modify: `instapaylas/ui/main_window.py`: `history_button` (`clock` icon, tooltip "Geçmiş") in the header.
- Test: `tests/test_history_ui.py`

**Interfaces:**
- Consumes: `HistoryStore`, `MainWindow.start_share`, `load_post`, `has_draft`, `image_paths`, `imageutil.load_pixmap`.
- Produces:
  - `HistoryDialog(store: HistoryStore, window: MainWindow)`, a `QDialog`. Attributes:
    - `search_edit`
    - `rows: list[HistoryRow]`
    - `summary_label`: `"{n} paylaşım · {mb:.1f} MB"`
    - `empty_label`
  - `HistoryRow(entry, store)`, a `QFrame` named `#historyCard`. Attributes:
    - `share_now_button`: "Hemen paylaş"
    - `edit_button`: "Düzenle ve paylaş"
    - `more_button`: a "⋯" menu with action `delete_action` "Sil"
    - `count_badge`: hidden when there is 1 image
    - `missing_label`: "Görseller bulunamadı"
  - `ConfirmShareDialog(entry, store, parent)` with `share_button` "Şimdi paylaş" and `cancel_button` "Vazgeç"; `cancel_button` is the default.
  - `relative_time(iso: str, now: datetime) -> str`
  - `MainWindow.open_history() -> HistoryDialog` (non-modal, reused if already open)

Row behaviour:
- **Hemen paylaş:**
  1. Shows `ConfirmShareDialog`.
  2. If accepted, closes the dialog and calls `window.start_share(store.image_paths(e), e.caption, from_main=False)`.
- **Düzenle ve paylaş:**
  1. If `window.has_draft()`, asks `confirm_replace(parent) -> bool` (module function).
  2. Then calls `window.load_post(...)` and closes the dialog.
- **Sil:**
  - If the main screen's `image_paths` are this entry's paths, shows `"Bu kaydın görselleri şu an ana ekranda"` and does not delete.
  - Otherwise asks `confirm_delete` (from `captions_panel`), then calls `store.delete` and refreshes.
- While `window._busy`, both buttons are disabled with the tooltip "Bir paylaşım sürüyor". The dialog refreshes when `window.history_saved` fires and when the busy state changes.

- [ ] **Step 1: Write the failing tests**

```python
def test_rows_show_entries_newest_first(dlg_with_two)        # caption text, count badge "⧉ 3"
def test_empty_state(win)                                    # empty_label visible
def test_confirm_dialog_default_is_cancel(qtbot, entry, store):
    d = ConfirmShareDialog(entry, store, None); qtbot.addWidget(d)
    assert d.cancel_button.isDefault() and not d.share_button.isDefault()
def test_share_now_confirmed_starts_history_share(win, monkeypatch, entry)
    # ConfirmShareDialog.exec → Accepted; start_share called with from_main=False and the history paths
def test_share_now_cancelled_does_nothing(...)
def test_edit_loads_post_and_asks_when_draft(...)
def test_delete_blocked_when_loaded(...)
def test_missing_images_disable_buttons(...)
def test_buttons_disabled_while_busy(...)
def test_search_filters_rows(...)
def test_relative_time():
    now = datetime(2026, 12, 20, 14, 0).astimezone()
    assert relative_time((now - timedelta(seconds=30)).isoformat(), now) == "az önce"
    assert relative_time((now - timedelta(hours=3)).isoformat(), now) == "3 saat önce"
    assert relative_time((now - timedelta(days=1)).isoformat(), now) == "dün"
    assert relative_time((now - timedelta(days=5)).isoformat(), now) == "5 gün önce"
```

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_history_ui.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement**
  - Thumbnail: 72×90 px, using `_cover` from `widgets`.
  - Date line: `"20 Ara 2026 · 14:32 · 2 gün önce"`. Turkish month abbreviations: Oca Şub Mar Nis May Haz Tem Ağu Eyl Eki Kas Ara.
  - Show at most 2 caption lines; an empty caption shows "(açıklama yok)".
  - The post ID is shown small, in the `#muted` style.
  - If `HistoryStore.warning` is set, it appears in the dialog in `#warning` style.
- [ ] **Step 4: Run** the full suite. Expected: PASS.
- [ ] **Step 5: Commit** — `"Geçmiş penceresi: Hemen paylaş, Düzenle ve paylaş, Sil"`

### Task 8: Yumuşak geçişler, görsel kontrol, belgeler

**Files:**
- Create: `instapaylas/ui/motion.py`
- Modify: `captions_panel.py`, `history_dialog.py`, `main_window.py` (theme change)
- Modify: `README.md`
- Modify: `docs/tasarim/`: new `uygulama-gunduz.png` and `uygulama-gece.png`
- Test: `tests/test_motion.py`

**Interfaces:**
- Produces:
  - `motion.enabled() -> bool`: `False` when `QT_QPA_PLATFORM == "offscreen"` or `QApplication.instance().property("reduceMotion")` is true.
  - `motion.fade_in(widget, ms=150) -> None`
  - `motion.crossfade(window, apply: Callable[[], None], ms=200) -> None`: takes a `window.grab()` overlay `QLabel`, calls `apply()`, then fades the overlay out and deletes it.

- [ ] **Step 1: Write the failing tests**

```python
def test_disabled_offscreen_runs_apply_immediately(qtbot, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    called = []; w = QWidget(); qtbot.addWidget(w)
    motion.crossfade(w, lambda: called.append(1))
    assert called == [1] and not w.findChildren(QLabel)

def test_fade_in_noop_offscreen(...)      # widget stays visible, no graphics effect left behind
```

- [ ] **Step 2: Run** `.venv/bin/pytest tests/test_motion.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement**
  - `QGraphicsOpacityEffect` + `QPropertyAnimation`; the effect is removed when the animation finishes.
  - Use it when the captions panel is shown, when the history dialog opens, and when `set_theme_mode` changes the theme.
- [ ] **Step 4: Run** the full suite with `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q`. Expected: all pass.
- [ ] **Step 5: Visual check**
  - Render `MainWindow` offscreen in both themes with sample images and a caption, with the captions panel open, at `devicePixelRatio` 2.
  - Render `HistoryDialog` with 3 entries in dark mode.
  - Save the images to `docs/tasarim/`.
  - Look at each one: no unreadable text, no icon left in the old colour, no clipped button text.
- [ ] **Step 6: Update the README** with short Turkish sections: "Kayıtlı açıklamalar", "Geçmiş", "Gece/Gündüz modu", and where the data is kept (`~/.instapaylas/`).
- [ ] **Step 7: Commit and push**, then check that the CI build (Windows + Mac) succeeds:

```bash
git push -u origin claude/serene-wozniak-i51tm9
```
