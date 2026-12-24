# Etiket grupları ve otomatik taslak — Uygulama planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Etiket grupları ve otomatik taslak özelliklerini, çalışan koda dokunmadan eklenti olarak eklemek.

**Architecture:**
- Yeni `instapaylas/addons/` paketi kurulur.
- `install_addons(window)` hazır `MainWindow`'a dışarıdan bağlanır. Pencerenin açık parçalarını yalnızca okur ve çağırır.
- Modeller arayüzden bağımsız modüllerdir. Arayüz parçaları ayrı modüllerde yazılır.

**Tech Stack:** Python 3.13, PySide6, pytest + pytest-qt.

**Spec:** `docs/superpowers/specs/2026-12-24-etiket-gruplari-taslak-design.md`

## Global Constraints

- `instapaylas/` altındaki mevcut hiçbir dosya değişmez.
  - Tek istisna: `instapaylas/__main__.py` dosyasına, `window = MainWindow(...)` satırından sonra tek satır eklenir:
    `from instapaylas.addons import install_addons; install_addons(window)`
- Mevcut testlerin hiçbiri değişmez. Her görevin sonunda tüm test takımı geçer:
  `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q`
- `install_addons` hiçbir durumda istisna fırlatmaz.
- Arayüz metinleri Türkçedir. Metinler aşağıda verildiği gibi birebir yazılır.
- Tema renkleri `theme.COLORS`'tan yerinde okunur.
  - Satır içi stil objectName ile sınırlandırılır.
  - Tema değişimine bağlı bir metotla bağlanılır, lambda kullanılmaz.
- Okuma ve yazma `storage.read_json` ile `storage.write_json` üzerinden yapılır.
- Veri dosyaları `storage.data_dir()` altında durur: `tag_groups.json` ve `draft.json`.

## Review Focus

1. **Paylaşım sırasında elektrik kesilirse:** Açılışta taslak geri gelir. Durum mesajı "Instagram'da kontrol et" uyarısını da içerir, böylece kullanıcı gönderiyi iki kez paylaşmaz. → Task 5, `test_restore_warns_when_closed_during_share`
2. **Açılışta ekran boş değilse:** Taslak hiçbir şeyin üzerine yazmaz. → Task 5, `test_restore_skipped_when_window_not_empty`
3. **Grup metni CRLF ya da sondaki boşlukla gelirse:** Grup yine aynı biçimde eklenir, açıklamada çift boş satır oluşmaz. → Task 2, `test_merge_normalizes_whitespace`
4. **Etiketlerin büyük/küçük harfi ve Türkçe harfleri farklıysa:** `#İstanbul` ile `#istanbul` aynı etiket sayılır, ikinci kez eklenmez. → Task 2, `test_merge_skips_existing_tags_turkish_case`
5. **Bozuk `draft.json` ya da `tag_groups.json`:** Program açılır. Taslak yok sayılır, grup listesi boş başlar. → Task 2 `test_store_corrupt_file`, Task 4 `test_draft_corrupt_file`

---

### Task 1: Eklenti girişi

**Files:**
- Create: `instapaylas/addons/__init__.py`
- Modify: `instapaylas/__main__.py` (yalnızca yukarıdaki tek satır)
- Test: `tests/test_addons.py`

**Interfaces:**
- Produces: `install_addons(window) -> list[str]`
  - `ADDONS` listesindeki her `(ad, kurucu)` çiftinin kurucusunu `kurucu(window)` biçiminde çağırır.
  - Hata veren kurucunun adını döndürülen listeye ekler, istisnayı yutar.
  - Kurucunun döndürdüğü nesneyi `window._addons[ad]` içinde saklar. Böylece nesne çöp toplayıcıya gitmez ve testler ona ulaşabilir.
- `ADDONS` modül düzeyinde bir listedir. Task 3 ve Task 5 buraya kendi kurucularını ekler.
- Kurucular, içe aktarma hatası da yakalanabilsin diye kurulum sırasında içe aktarılır (tembel import).

- [ ] **Step 1: Write the failing tests**

```python
def test_install_addons_swallows_errors(win, monkeypatch):
    import instapaylas.addons as a
    def boom(w): raise RuntimeError("x")
    monkeypatch.setattr(a, "ADDONS", [("bozuk", boom), ("iyi", lambda w: "ok")])
    assert a.install_addons(win) == ["bozuk"]
    assert win._addons["iyi"] == "ok"

def test_main_calls_install_addons():
    src = Path("instapaylas/__main__.py").read_text(encoding="utf-8")
    assert "install_addons(window)" in src
```

- [ ] **Step 2: Run** `QT_QPA_PLATFORM=offscreen .venv/bin/pytest tests/test_addons.py -q`. Beklenen: FAIL (modül yok).
- [ ] **Step 3: Implement.** `install_addons` yazılır, `ADDONS = []` ile başlar, `__main__.py`'ye tek satır eklenir.
- [ ] **Step 4: Run** tüm takımı. Beklenen: PASS. Ayrıca `git diff --stat instapaylas/` yalnızca `__main__.py` için `1 insertion` göstermeli.
- [ ] **Step 5: Commit** `Eklenti girişi: install_addons ve başlangıçta tek satır`

---

### Task 2: Etiket grubu modeli

**Files:**
- Create: `instapaylas/addons/tag_groups.py`
- Test: `tests/test_tag_groups.py`

**Interfaces:**
- `TagGroup` dataclass: `id: str, name: str, text: str`.
- `TagGroupStore(path: Path | None = None)`
  - Varsayılan yol: `data_dir()/"tag_groups.json"`.
  - `.warning: str | None` okuma uyarısını taşır.
  - `list() -> list[TagGroup]`: eklenme sırasıyla döner.
  - `add(name, text) -> TagGroup`
  - `update(id, name, text) -> None`
  - `delete(id) -> None`
  - Ad ya da metin `normalize` sonrası boşsa `ValueError("Grup adı ve içeriği boş olamaz.")` fırlatılır.
  - Ad ve metin `captions.normalize` ile saklanır.
- `extract_tags(text) -> list[str]`: `(?<!\w)#\w+` desenine uyan etiketler, sırayla.
- `merge(caption: str, group_text: str) -> tuple[str, int]`: (yeni metin, eklenen etiket sayısı).

`merge` kuralları:
- Grup metni `normalize` edilir.
- Grubun her satırında etiket olmayan sözcükler ve etiketler ayrı ele alınır:
  - Bir etiket, açıklamada `tr_fold` ile karşılaştırıldığında zaten varsa satırdan çıkarılır.
  - Etiket dışı kalan metin (satırın etiketler çıkarıldıktan sonraki `strip`'i) açıklamada aynen geçiyorsa o metin de çıkarılır.
  - Boş kalan satır atılır.
- Hiçbir şey kalmazsa `(caption, 0)` döner.
- Kalan metin şu biçimde eklenir: açıklama `rstrip` sonrası boş değilse `caption.rstrip() + "\n\n" + kalan`, boşsa yalnızca `kalan`.

- [ ] **Step 1: Write the failing tests**

```python
def test_store_add_update_delete(tmp_path): ...       # add → list'te; update ad/metni değiştirir; delete kaldırır
def test_store_rejects_empty(tmp_path):               # add(" ", "#a") ve add("A", "  ") → ValueError("Grup adı ve içeriği boş olamaz.")
def test_store_corrupt_file(tmp_path):                # dosyaya "{bozuk" yaz → list()==[], warning içinde "tag_groups.json okunamadı"
def test_merge_into_empty():   assert merge("", "#a #b") == ("#a #b", 2)
def test_merge_appends_after_blank_line():
    assert merge("Yeni ürün", "#a #b") == ("Yeni ürün\n\n#a #b", 2)
def test_merge_skips_existing_tags_turkish_case():
    assert merge("Gel #İstanbul", "#istanbul #moda") == ("Gel #İstanbul\n\n#moda", 1)
def test_merge_nothing_new():  assert merge("x #a", "#A") == ("x #a", 0)
def test_merge_sentence_and_tags():
    assert merge("Elbise", "Sipariş için DM 📩\n#moda") == ("Elbise\n\nSipariş için DM 📩\n#moda", 1)
def test_merge_sentence_not_repeated():
    assert merge("Elbise\n\nSipariş için DM 📩", "Sipariş için DM 📩\n#moda") == ("Elbise\n\nSipariş için DM 📩\n\n#moda", 1)
def test_merge_normalizes_whitespace():
    assert merge("Elbise  \n\n", "#a  \r\n#b\r\n") == ("Elbise\n\n#a\n#b", 2)
```

- [ ] **Step 2: Run** `pytest tests/test_tag_groups.py -q`. Beklenen: FAIL.
- [ ] **Step 3: Implement** yukarıdaki arayüzü `instapaylas/addons/tag_groups.py` içinde. Model `captions.normalize`, `captions.tr_fold` ve `storage` işlevlerini yalnızca çağırır.
- [ ] **Step 4: Run** tüm takımı. Beklenen: PASS.
- [ ] **Step 5: Commit** `Etiket grubu modeli ve birleştirme kuralı`

---

### Task 3: Etiket grubu düğme satırı

**Files:**
- Create: `instapaylas/addons/tag_bar.py`
- Modify: `instapaylas/addons/__init__.py` (`ADDONS` listesine `("etiket_gruplari", tag_bar.install)` eklenir)
- Test: `tests/test_tag_bar.py`

**Interfaces:**
- Consumes: Task 2'deki `TagGroupStore` ve `merge`. Ana pencereden şunlar kullanılır:
  - `caption_edit`
  - `busy_changed(bool)`
  - `_busy`
  - `status_label`
  - `caption_edit.parentWidget().layout()`: açıklama kartının `QVBoxLayout`'u.
- Produces:
  - `install(window) -> TagBar`
  - `TagBar(QWidget)`, objectName `tagRow`
    - `store: TagGroupStore`
    - `buttons: dict[str, QPushButton]` (grup id → düğme)
    - `add_button: QPushButton`
    - `refresh()`
    - `apply(group_id) -> bool`
    - `create()`
    - `edit(group_id)`
    - `remove(group_id)`
  - Değiştirilebilir modül düzeyi işlevler: `ask_over_limit(parent) -> bool`, `confirm_delete(parent, name) -> bool`, `edit_group(parent, name, text) -> tuple[str, str] | None`. Testler bunları monkeypatch ile değiştirir.

Kurallar:
- **Yerleşim:** Satır açıklama kartının layout'una, en son öğe olan sayaç satırının hemen önüne eklenir: `layout.insertWidget(layout.count() - 1, bar)`.
- **Düğme biçimi:**
  - Düğme metni grubun adıdır. Araç ipucu grubun metnidir.
  - Grup yokken `add_button` metni `"+ Etiket grubu"` olur, grup varken `"+"`.
  - Araç ipucu her durumda `"Yeni etiket grubu"`.
- **`apply`:**
  - `merge` uygulanır. Eklenecek bir şey yoksa durum satırına `"Bu gruptaki her şey açıklamada zaten var."` yazılır, `False` döner.
  - Sonuç 30 etiketten fazla olacaksa önce `ask_over_limit` sorulur. Hayır cevabında hiçbir şey değişmez, `False` döner.
  - Uygulanınca `caption_edit.setPlainText` çağrılır ve imleç sona taşınır.
- **`ask_over_limit` penceresi:**
  - Metin: `"Bu grupla etiket sayısı 30'u geçiyor. Instagram en fazla 30 etikete izin verir."`
  - Düğmeler: `"Yine de ekle"` ve `"Vazgeç"`. Varsayılan Vazgeç'tir.
- **Sağ tık menüsü:** `"Düzenle"` ve `"Sil"`.
  - `confirm_delete` metni: `f"“{name}” grubu silinsin mi?"`
- **`edit_group` penceresi:**
  - Başlık `"Etiket grubu"`. "Ad" için tek satırlık alan, "İçerik" için çok satırlı alan.
  - Kaydet ve Vazgeç düğmeleri.
  - Mağaza hata verirse (`ValueError`, `OSError`) mesaj kullanıcıya gösterilir ve pencere açık kalır.
- **Meşgul durumu:** `busy_changed(True)` gelince bütün düğmeler devre dışı kalır, `False` gelince geri açılır. `apply` meşgulken `False` döner.
- **Tema:**
  - Satır içi stil şu biçimdedir: `QWidget#tagRow QPushButton { border-radius: 13px; padding: 4px 12px; background: COLORS["accent_soft"]; color: COLORS["accent"]; border: 1px solid COLORS["line"]; }`. Ayrıca `:hover` ve `:disabled` durumları tanımlanır.
  - Stil `theme_notifier().changed` sinyaline bağlı `_recolor` metoduyla yenilenir.

- [ ] **Step 1: Write the failing tests** (`tag_bar.install(win)` doğrudan çağrılır; `isolated_config` dosyaları ayırır)

```python
def test_bar_sits_in_caption_card(win):          # bar.parentWidget() is win.caption_edit.parentWidget()
def test_empty_state_shows_add_label(win):        # bar.add_button.text() == "+ Etiket grubu"; bar.buttons == {}
def test_click_appends_group(win, qtbot):         # store.add("Mağaza","#seckinbutika"); refresh; caption "Elbise"; düğmeye tıkla → "Elbise\n\n#seckinbutika"
def test_nothing_new_message(win):                # aynı grubu iki kez uygula → ikinci False, status "Bu gruptaki her şey açıklamada zaten var."
def test_over_limit_asks_and_cancels(win, monkeypatch):  # açıklamada 29 etiket, grupta 2 yeni; ask_over_limit→False → metin değişmez
def test_over_limit_confirmed(win, monkeypatch):  # ask_over_limit→True → eklenir
def test_create_edit_remove(win, monkeypatch):    # edit_group→("Kış","#kis") ile create; edit ile ad değişir; confirm_delete→True ile remove, buttons boş
def test_remove_cancelled_keeps_group(win, monkeypatch)
def test_busy_disables_buttons(win):              # win.busy_changed.emit(True) → tüm düğmeler disabled; False → enabled
def test_installed_by_install_addons(win):        # install_addons(win)==[] ve "etiket_gruplari" in win._addons
```

- [ ] **Step 2: Run.** Beklenen: FAIL.
- [ ] **Step 3: Implement** `instapaylas/addons/tag_bar.py`. Kurucu `ADDONS` listesine eklenir.
- [ ] **Step 4: Run** tüm takımı. Beklenen: PASS.
- [ ] **Step 5: Commit** `Etiket grupları: açıklama altındaki düğme satırı`

---

### Task 4: Taslak modeli

**Files:**
- Create: `instapaylas/addons/draft.py`
- Test: `tests/test_draft.py`

**Interfaces:**
- `Draft` dataclass:
  - `paths: list[Path]`: diskte bulunanlar, sırası korunur.
  - `missing: int`
  - `caption: str`
  - `sharing: bool`
- `DraftStore(path: Path | None = None)`
  - Varsayılan yol: `data_dir()/"draft.json"`.
  - `.warning: str | None`
  - `save(paths, caption, sharing=False) -> None`
    - `paths` boş ve `caption.strip()` boşsa dosya silinir (yoksa sessizce geçilir).
    - Aksi halde `{"paths": [str...], "caption": ..., "sharing": bool, "saved_at": now_iso()}` yazılır.
  - `load() -> Draft | None`
    - Dosya yoksa ya da bozuksa `None` döner.
    - Var olan dosyalar `paths`'e, olmayanlar `missing` sayacına gider.
    - Hiç görsel kalmadıysa ve açıklama da boşsa `None` döner.
  - `clear() -> None`

- [ ] **Step 1: Write the failing tests**

```python
def test_draft_roundtrip(tmp_path, images)          # save([a,b],"x") → load().paths==[a,b], caption=="x", missing==0, sharing False
def test_draft_empty_deletes_file(tmp_path, images) # save sonra save([], "  ") → dosya yok, load() None
def test_draft_missing_files_counted(tmp_path, images)  # b silinir → paths==[a], missing==1
def test_draft_all_missing_no_caption_is_none(tmp_path, images)
def test_draft_sharing_flag(tmp_path, images)       # save(..., sharing=True) → load().sharing True
def test_draft_corrupt_file(tmp_path)               # "[1,2" yaz → load() None, warning dolu
```

- [ ] **Step 2: Run.** Beklenen: FAIL.
- [ ] **Step 3: Implement** `instapaylas/addons/draft.py`.
- [ ] **Step 4: Run** tüm takımı. Beklenen: PASS.
- [ ] **Step 5: Commit** `Taslak modeli`

---

### Task 5: Taslak izleyici (kaydet, geri yükle, temizle)

**Files:**
- Create: `instapaylas/addons/draft_watch.py`
- Modify: `instapaylas/addons/__init__.py` (`ADDONS`'a `("otomatik_taslak", draft_watch.install)` eklenir)
- Test: `tests/test_draft_watch.py`

**Interfaces:**
- Consumes:
  - Task 4'teki `DraftStore` ve `Draft`.
  - Ana pencereden: `image_paths`, `caption_edit`, `_busy`, `has_draft()`, `load_post(paths, caption)`, `status_label`, `busy_changed`.
- Produces:
  - `install(window, interval_ms: int = 1000) -> DraftWatcher`
  - `DraftWatcher(QObject)`, `store` alanı ile.
    - `poll()`: anlık durumu son kaydedilenle karşılaştırır, fark varsa kaydeder.
    - `flush()`: farka bakmadan hemen kaydeder.
    - `restore() -> bool`

Kurallar:
- **Anlık durum:** `(tuple(str(p) for p in image_paths), caption_edit.toPlainText(), window._busy)`.
- **Zamanlayıcı:** Her `interval_ms`'de `poll` çalışır. Böylece diske en fazla saniyede bir yazılır, her tuş vuruşunda yazılmaz.
- **`sharing` bayrağı:** Kayıtta `sharing=window._busy` tutulur. Paylaşım sürerken taslak `sharing=True` olarak saklanır.
- **Paylaşım bitince:**
  - `busy_changed(False)` gelince `QTimer.singleShot(0, self.flush)` çağrılır. Ana pencere başarıdan sonra görselleri bir sonraki satırda temizlediği için kayıt bir olay sonra yapılır.
  - Bu yolla başarılı paylaşımdan sonra boş durum yazılır ve dosya silinir.
  - Başarısız paylaşımda içerik kalır ve `sharing=False` olarak yazılır.
- **Kapanış:** Pencereye bir olay süzgeci kurulur. `QEvent.Close` geldiğinde `flush()` çağrılır, olay yutulmaz.
- **`restore()`, kurulumda bir kez çalışır:**
  - `load()` `None` döndürürse ya da `window.has_draft()` doğruysa hiçbir şey yapılmaz, `False` döner.
  - Aksi halde `load_post(draft.paths, draft.caption)` çağrılır ve durum satırına şu yazılır:
    - Temel metin: `"Yarım kalan gönderi geri yüklendi."`
    - `missing > 0` ise eklenir: `f" ({missing} görsel bulunamadı)"`
    - `sharing` doğruysa eklenir: `" Program paylaşım sırasında kapanmış; paylaşmadan önce Instagram'da kontrol et."`
  - Geri yüklemeden sonra son kaydedilen durum güncellenir, böylece hemen tekrar yazılmaz.
- **Okuma uyarısı:** Mağazada `warning` varsa durum satırına eklenir.

- [ ] **Step 1: Write the failing tests** (testlerde `install(win, interval_ms=10)` kullanılır; `poll`/`flush` doğrudan da çağrılabilir)

```python
def test_changes_are_saved(win, images):            # win.add_images(images(2)); caption "x"; watcher.poll() → DraftStore().load().paths == görseller
def test_restore_on_install(qtbot, client, images): # DraftStore().save(images(2),"merhaba"); yeni MainWindow + install → image_paths dolu, caption "merhaba", status "Yarım kalan gönderi geri yüklendi."
def test_restore_reports_missing(...)               # bir dosya silinmiş → status "Yarım kalan gönderi geri yüklendi. (1 görsel bulunamadı)"
def test_restore_skipped_when_window_not_empty(win, images)  # önce caption "elle yazdım", sonra DraftStore().save(...), install → caption değişmedi, restore False
def test_restore_warns_when_closed_during_share(...) # save(..., sharing=True) → status içinde "Instagram'da kontrol et"
def test_successful_share_clears_draft(win, qtbot, images)   # install; görsel+metin; poll; win._share(); qtbot.waitUntil(lambda: not win._busy); qtbot.wait(20) → draft.json yok
def test_failed_share_keeps_draft(qtbot, images)    # FakeClient(error=PublishError("x")) → paylaşım biter, draft load().sharing False ve paths dolu
def test_close_flushes(win, images)                 # görsel ekle, poll çağırmadan win.close() → draft kayıtlı
def test_installed_by_install_addons(win)           # "otomatik_taslak" in win._addons
```

- [ ] **Step 2: Run.** Beklenen: FAIL.
- [ ] **Step 3: Implement** `instapaylas/addons/draft_watch.py` ve kurucuyu `ADDONS`'a ekle.
- [ ] **Step 4: Run** tüm takımı. Beklenen: PASS.
- [ ] **Step 5: Commit** `Otomatik taslak: kaydet, açılışta geri yükle, paylaşınca temizle`

---

### Task 6: Gözle kontrol ve belgeler

**Files:**
- Create: `docs/tasarim/etiket-gunduz.png`, `docs/tasarim/etiket-gece.png`
- Modify: `README.md`, `CLAUDE.md` (yapı tablosu), `docs/YOL-HARITASI.md` (9 ve 10 bitti)

- [ ] **Step 1: Görüntü al.**
  - Pencereye eklentiler kurulur ve iki grup eklenir: "Mağaza" ve "Yeni sezon". Bir görsel ve bir açıklama yüklenir.
  - Gündüz ve gece modunda 1200×820 ekran görüntüsü alınır.
  - Kontrol edilecekler: düğme satırı taşmıyor, sayaç satırı ve açıklama kutusu sıkışmıyor, renkler iki temada okunur.
- [ ] **Step 2: README'ye** "Etiket grupları" ve "Otomatik taslak" bölümleri eklenir. CLAUDE.md yapı tablosuna `instapaylas/addons/` satırları eklenir. Yol haritasında 9 ve 10 bitti olarak işaretlenir.
- [ ] **Step 3: Run** tüm takımı. Ayrıca `git diff 296654a --stat -- instapaylas/` yalnızca `instapaylas/__main__.py | 1 +` ve `instapaylas/addons/*` dosyalarını göstermeli.
- [ ] **Step 4: Commit** `Etiket grupları ve taslak: ekran görüntüleri ve belgeler`
