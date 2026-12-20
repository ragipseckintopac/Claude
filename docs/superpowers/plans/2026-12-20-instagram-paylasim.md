# Instagram Paylaşım Uygulaması Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Görsel seçip açıklama yazınca Windsor.ai üzerinden seckinbutika Instagram hesabında paylaşan Python masaüstü uygulaması.

**Architecture:** Saf Python çekirdek (ayarlar, görsel hazırlama, Windsor istemcisi, yayınlama akışı) arayüzden ayrı ve testli; PySide6 arayüzü bu çekirdeği bir QThread işçisinde çağırır.

**Tech Stack:** Python 3.11+, PySide6, requests, Pillow, pytest, pytest-qt, responses (HTTP sahteleme), PyInstaller.

**Spec:** `docs/superpowers/specs/2026-12-20-instagram-paylasim-design.md`

## Global Constraints

- Tüm kullanıcıya görünen metinler Türkçe.
- Windsor uç noktası: `POST https://connectors.windsor.ai/instagram/actions?api_key=<ANAHTAR>`, gövde `{"action", "account", "params"}`.
- Varsayılan hesap ID: `17841480675685598`.
- Görsel: JPEG, ≤ 8 MB (8 * 1024 * 1024 bayt), en-boy oranı 4:5 (0.8) ile 1.91:1 (1.91) arası; dışındaysa beyaz kenar eklenir, kırpılmaz.
- Görsel sayısı 1–10; açıklama ≤ 2200 karakter.
- API anahtarı kodda/repoda yok; ayar dosyası kullanıcı klasöründe: `~/.instapaylas/config.json` (`INSTAPAYLAS_CONFIG` ortam değişkeni ile değiştirilebilir — testler bunu kullanır).
- Paylaş butonu iş bitene kadar pasif.

## Review Focus

1. Okunamayan/desteklenmeyen dosya (ör. HEIC, bozuk JPEG) → Türkçe hata, seçim korunur, hiçbir şey yüklenmez.
2. Ağ hatası / zaman aşımı / Windsor 4xx-5xx → Türkçe hata mesajı, buton tekrar etkin, seçim ve açıklama korunur.
3. API anahtarı girilmemişken Paylaş → istek atılmaz, ayarlar penceresi açılır.
4. Şeffaf PNG → beyaz zemine oturtulur (siyah değil).
5. Telefonda yan çekilmiş (EXIF yönlü) fotoğraf → doğru yönde paylaşılır.

---

### Task 1: Proje iskeleti ve ayarlar

**Files:**
- Create: `requirements.txt`, `requirements-dev.txt`, `instapaylas/__init__.py`, `instapaylas/config.py`, `.gitignore`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `@dataclass Config(api_key: str = "", account_id: str = "17841480675685598")`; `config_path() -> Path`; `load_config() -> Config`; `save_config(cfg: Config) -> None`.

- [ ] **Step 1:** `requirements.txt`: `PySide6`, `requests`, `Pillow`. `requirements-dev.txt`: `-r requirements.txt`, `pytest`, `pytest-qt`, `responses`, `pyinstaller`. `.gitignore`: `__pycache__/`, `.venv/`, `build/`, `dist/`, `*.spec`. `pip install -r requirements-dev.txt`.
- [ ] **Step 2: Failing tests** (`monkeypatch.setenv("INSTAPAYLAS_CONFIG", str(tmp_path/"c.json"))`):
  - `test_load_missing_returns_defaults`: `load_config() == Config()`, `.account_id == "17841480675685598"`.
  - `test_save_then_load_roundtrip`: save `Config("KEY","123")`, load → equal.
  - `test_corrupt_file_returns_defaults`: dosyaya `"{bozuk"` yaz → `load_config() == Config()`.
- [ ] **Step 3:** `pytest tests/test_config.py -v` → FAIL (import error).
- [ ] **Step 4:** Implement in `instapaylas/config.py` (JSON; `save_config` üst klasörü oluşturur).
- [ ] **Step 5:** `pytest tests/test_config.py -v` → PASS.
- [ ] **Step 6:** Commit `"Proje iskeleti ve ayar dosyası"`.

### Task 2: Görsel hazırlama

**Files:**
- Create: `instapaylas/images.py`
- Test: `tests/test_images.py`

**Interfaces:**
- Produces: `class ImageError(Exception)` (Türkçe mesaj); `prepare_image(src: Path, out_dir: Path) -> Path` — JPEG yolu döner; `MIN_RATIO = 0.8`, `MAX_RATIO = 1.91`, `MAX_BYTES = 8 * 1024 * 1024`.

- [ ] **Step 1: Failing tests** (görseller Pillow ile test içinde üretilir):
  - `test_square_jpeg_kept_size`: 1000×1000 → çıktı JPEG, boyut 1000×1000.
  - `test_tall_image_padded_to_4_5`: 1000×2000 → genişlik/yükseklik ≈ 0.8 (±0.01), yükseklik 2000, kenar pikseli `(255,255,255)` (±5).
  - `test_wide_image_padded_to_1_91`: 3000×1000 → oran ≈ 1.91 (±0.01).
  - `test_png_transparency_becomes_white`: RGBA tamamen şeffaf 500×500 → merkez piksel beyaz.
  - `test_exif_orientation_applied`: 400×200 JPEG, EXIF Orientation=6 → çıktı 200×400 yerine oranı düzeltilmiş dikey (yükseklik > genişlik).
  - `test_output_under_8mb`: 6000×6000 rastgele gürültü → çıktı dosyası `<= MAX_BYTES`.
  - `test_unreadable_file_raises`: içeriği `b"x"` olan `a.jpg` → `ImageError`, mesaj dosya adını içerir.
- [ ] **Step 2:** `pytest tests/test_images.py -v` → FAIL.
- [ ] **Step 3:** Implement: `ImageOps.exif_transpose` → RGB'ye beyaz zeminle dönüştür → oran dışıysa beyaz tuvale ortala → kalite 92'den başlayıp 8 MB altına inene kadar 10'ar düşür (60 altı olursa boyutu %80 küçült) → `out_dir/<stem>.jpg`. `UnidentifiedImageError`/`OSError` → `ImageError(f"'{src.name}' açılamadı. Desteklenen biçimler: JPEG, PNG, WebP.")`.
- [ ] **Step 4:** `pytest tests/test_images.py -v` → PASS.
- [ ] **Step 5:** Commit `"Görselleri Instagram kurallarına göre hazırla"`.

### Task 3: Windsor istemcisi

**Files:**
- Create: `instapaylas/windsor.py`
- Test: `tests/test_windsor.py`

**Interfaces:**
- Produces: `class WindsorError(Exception)`; `class WindsorClient(api_key: str, account_id: str, session: requests.Session | None = None, timeout: float = 120)` with `upload_images(paths: list[Path]) -> list[str]` and `create_post(image_urls: list[str], caption: str) -> dict`.

- [ ] **Step 0: upload_image biçimini doğrula.** Windsor dokümanını oku: `https://windsor.ai/documentation/actions/instagram/upload-image.md` (bu bulut ortamından erişilemiyor; kullanıcının makinesinde ya da windsor.ai izinli bir ortamda). Dosyaların multipart alan adı, gövdede `action/account` nasıl geçtiği ve yanıtta bağlantıların hangi anahtarda döndüğü not edilir. Doğrulanana kadar varsayım: `multipart/form-data`, form alanları `action=upload_image`, `account=<id>`, dosyalar her biri `files` alanında; yanıt `{"data": {"urls": [...]}}` ya da benzeri. Bu varsayım yalnızca `_upload_request()` ve `_parse_upload_urls()` içinde yaşar.
- [ ] **Step 1: Failing tests** (`responses` ile):
  - `test_create_post_single_uses_image_post`: 1 URL → istek gövdesi `{"action":"create_image_post","account":"ACC","params":{"image_url":U,"caption":"c"}}`, sorgu `api_key=KEY`.
  - `test_create_post_many_uses_carousel`: 3 URL → `action == "create_carousel_post"`, `params.image_urls == [..3..]`.
  - `test_upload_images_returns_urls_in_order`: Step 0'daki yanıt biçimiyle sahte yanıt → aynı sırada URL listesi.
  - `test_http_error_raises_windsor_error`: 400 + `{"error":"Invalid token"}` → `WindsorError`, mesajda `"Invalid token"` geçer.
  - `test_timeout_raises_windsor_error`: `requests.Timeout` → `WindsorError("Windsor'a ulaşılamadı ...")`.
- [ ] **Step 2:** `pytest tests/test_windsor.py -v` → FAIL.
- [ ] **Step 3:** Implement. Tüm `requests` istisnaları ve 2xx dışı yanıtlar `WindsorError`'a çevrilir (Türkçe ön ek + sunucunun mesajı).
- [ ] **Step 4:** `pytest tests/test_windsor.py -v` → PASS.
- [ ] **Step 5:** Commit `"Windsor.ai istemcisi"`.

### Task 4: Yayınlama akışı

**Files:**
- Create: `instapaylas/publisher.py`
- Test: `tests/test_publisher.py`

**Interfaces:**
- Consumes: `prepare_image`, `ImageError` (Task 2); `WindsorClient`, `WindsorError` (Task 3).
- Produces: `class PublishError(Exception)`; `validate(paths: list[Path], caption: str) -> None` (raises `PublishError`); `publish(paths: list[Path], caption: str, client, progress: Callable[[str], None] = lambda s: None) -> dict`.

- [ ] **Step 1: Failing tests** (sahte `client` nesnesi çağrıları kaydeder):
  - `test_validate_rejects_zero_and_eleven`: 0 ve 11 yol → `PublishError`.
  - `test_validate_rejects_long_caption`: 2201 karakter → `PublishError`; 2200 → hata yok.
  - `test_publish_prepares_uploads_then_posts`: 2 geçerli görsel → `client.upload_images` 2 `.jpg` ile, ardından `create_post(urls, caption)`; dönen dict iletilir; `progress` en az "Hazırlanıyor", "Yükleniyor", "Paylaşılıyor" ile çağrılır.
  - `test_bad_image_stops_before_upload`: 1 geçerli + 1 bozuk → `PublishError`, `upload_images` çağrılmadı.
  - `test_windsor_error_wrapped`: `create_post` `WindsorError` fırlatır → `PublishError` aynı mesajla.
- [ ] **Step 2:** `pytest tests/test_publisher.py -v` → FAIL.
- [ ] **Step 3:** Implement; hazırlanan dosyalar `tempfile.TemporaryDirectory` içinde, iş bitince silinir.
- [ ] **Step 4:** `pytest tests/test_publisher.py -v` → PASS.
- [ ] **Step 5:** Commit `"Yayınlama akışı"`.

### Task 5: Arayüz

**Files:**
- Create: `instapaylas/ui/__init__.py`, `instapaylas/ui/main_window.py`, `instapaylas/ui/settings_dialog.py`, `instapaylas/__main__.py`
- Test: `tests/test_ui.py` (`QT_QPA_PLATFORM=offscreen`)

**Interfaces:**
- Consumes: `load_config/save_config/Config` (T1), `validate/publish/PublishError` (T4), `WindsorClient` (T3).
- Produces: `MainWindow(config: Config, client_factory: Callable[[Config], object] = lambda c: WindsorClient(c.api_key, c.account_id))` with attributes `add_images(paths: list[Path])`, `share_button`, `caption_edit`, `counter_label`, `status_label`, `image_paths: list[Path]`; `SettingsDialog(config: Config)` with `result_config() -> Config`. Arayüz kopyası taslaktaki gibi: pencere başlığı `"Instagram Paylaş — seckinbutika"`, butonlar `"Görsel Yükle"`, `"Paylaş"`, sayaç `"<n> / 2200"`, başarı `"Paylaşıldı ✓"`.

- [ ] **Step 1: Failing tests** (pytest-qt `qtbot`, sahte `client_factory`):
  - `test_share_disabled_without_images`: başlangıçta `share_button.isEnabled() is False`.
  - `test_add_and_remove_thumbnail`: 2 görsel ekle → `len(image_paths)==2`, birinin ✕'ine tıkla → 1.
  - `test_more_than_ten_disables_share`: 11 görsel → buton pasif, `status_label` "en fazla 10" içerir.
  - `test_counter_updates`: "abc" yaz → `counter_label.text() == "3 / 2200"`.
  - `test_missing_api_key_opens_settings_not_publish`: `Config(api_key="")` ile Paylaş → `client_factory` çağrılmaz, `SettingsDialog` açılır (dialog `exec`'i monkeypatch'le).
  - `test_successful_share_clears_form`: sahte client başarılı → `qtbot.waitUntil(status "Paylaşıldı ✓")`, `image_paths == []`, açıklama boş, buton paylaşım sırasında pasifti.
  - `test_failed_share_keeps_selection`: sahte client `WindsorError("ağ")` → durum hata mesajını içerir, seçim ve açıklama korunur, buton tekrar etkin.
- [ ] **Step 2:** `QT_QPA_PLATFORM=offscreen pytest tests/test_ui.py -v` → FAIL.
- [ ] **Step 3:** Implement. Dosya seçici filtresi `"Görseller (*.jpg *.jpeg *.png *.webp)"`; önizlemeler yatay kaydırılabilir şerit (120 px); yayınlama `QThread` işçisinde, `progress` sinyali `status_label`'a; ⚙ butonu `SettingsDialog` açar ve `save_config` çağırır. `__main__.py`: `QApplication`, `load_config()`, `MainWindow` göster.
- [ ] **Step 4:** `QT_QPA_PLATFORM=offscreen pytest -v` → tüm testler PASS.
- [ ] **Step 5:** Commit `"PySide6 arayüzü"`.

### Task 6: Çalıştırma talimatı ve paketleme

**Files:**
- Create: `README.md`, `build.sh`, `build.bat`

- [ ] **Step 1:** `README.md` (Türkçe): kurulum (`pip install -r requirements.txt`), çalıştırma (`python -m instapaylas`), Windsor'da Settings → API Access'te yazma işlemlerini açma, API anahtarını ⚙'den girme, Instagram sınırları (JPEG/8 MB/oran, 1–10 görsel, 2200 karakter, 24 saatte 100 gönderi).
- [ ] **Step 2:** `build.sh` / `build.bat`: `pyinstaller --noconsole --onefile --name InstagramPaylas -p . instapaylas/__main__.py`.
- [ ] **Step 3:** `bash build.sh` → `dist/InstagramPaylas` oluşur (Linux'ta doğrulama; Windows/Mac paketini kullanıcı kendi makinesinde üretir).
- [ ] **Step 4:** Commit `"README ve paketleme betikleri"`.

### Kabul (kullanıcı makinesinde, canlı)

- [ ] Task 3 Step 0 doğrulanmadıysa burada doğrulanır; `_upload_request`/`_parse_upload_urls` gerekirse düzeltilir ve testleri güncellenir.
- [ ] 1 görselle gerçek paylaşım, ardından 3 görselle carousel — kullanıcının onayıyla, seckinbutika hesabında.
