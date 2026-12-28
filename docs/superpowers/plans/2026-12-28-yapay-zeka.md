# Yapay zekâ ile hazırla Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stüdyoda açık ürün fotoğrafı, kullanıcının kendi yapay zekâ hesabıyla ya da ücretsiz olarak yeni bir sahneye taşınsın.

**Architecture:** `instapaylas/addons/ai/` altında Qt'siz katmanlar (sahneler, kesme, firmalar, hesaplar, iş akışı) ve iki pencere. Stüdyo yalnızca bir düğme ve sonucu alan bir işlev verir; bağlama `install.py`'dedir.

**Tech Stack:** Python 3.12, PySide6, Pillow, requests, onnxruntime, numpy, pytest-qt.

**Spec:** `docs/superpowers/specs/2026-12-28-yapay-zeka-design.md`

## Global Constraints

- `instapaylas/` içinde `addons/` dışındaki hiçbir dosya değişmez; korunan beş test dosyası değişmez ve geçer.
- Arayüz metinleri Türkçe. Anahtar ve ham ağ hatası dosyaya, ekrana, günlüğe yazılmaz; `raise … from None`.
- Bir basış bir istek; otomatik yeniden deneme yok. Yönlendirme izlenmez (`allow_redirects=False`), anahtar yalnızca başlıkta.
- Belirsiz hata = zaman aşımı, bağlantı kopması, 5xx, 408, okunamayan 200 cevabı.
- Zaman aşımı: bağlantı 15 sn, cevap 300 sn. Gönderilen fotoğraf en çok 2048 piksel, JPEG kalite 92.
- Tema: `COLORS` yerinde okunur, sinyale bağlı metot, satır içi stil objectName ile sınırlı.
- Testler ağa çıkmaz, model indirmez. Her görev: önce kırmızı, sonra yeşil, tüm testler, commit.

## Review Focus

1. İstek sürerken pencere ya da program kapanırsa ücreti ödenmiş sonuç kaybolmaz (Görev 4, 6, 7).
2. Çift tıklama ya da zaman aşımı ikinci ücretli isteği doğurmaz (Görev 3, 6).
3. Yanlış yapıştırılan anahtar (boşluklu, başka firmanın, Windsor'un) yabancı firmaya gitmez (Görev 2).
4. Üründe hiçbir şey bulunamayan ya da her yeri dolu fotoğraf: boş görsel yerine anlaşılır uyarı (Görev 1).
5. İndirme yarıda kesilir ya da dosya bozulursa program çökmez, yeniden indirme önerilir (Görev 1).

---

### Task 1: Sahneler, kesme, yerleştirme

**Files:** Create `addons/ai/__init__.py`, `scenes.py`, `cutout.py`; Modify `requirements.txt` (`onnxruntime`, `numpy`); Test `tests/test_ai_cutout.py`

**Produces:**
- `Scene(key, name, prompt, backdrop: tuple[str, str] | None)`, `SCENES: tuple[Scene, ...]`; `backdrop` (üst, zemin rengi) olanlar hesapsız çalışır. Anahtarlar: `krem beyaz pudra gri butik sokak doga sahil yilbasi`.
- `edit_prompt(scene, note) -> str` (fotoğraflı istek), `empty_prompt(scene) -> str` (boş sahne). `RATIOS = {"4:5": (1080, 1350), "1:1": (1080, 1080), "9:16": (1080, 1920)}`.
- `AiError(Exception)` (`unsure: bool = False`), `MODEL_URL`, `MODEL_SHA256 = "60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a"`, `MODEL_SIZE = 178648008`.
- `CutModel(root=None, get=requests.get)`: `ready() -> bool`, `download(progress: Callable[[int, int], None], cancelled: Callable[[], bool]) -> None`, `mask(img) -> Image` (L).
- `place(img, mask, background, size) -> Image`, `studio_background(scene, size) -> Image`.

- [ ] **Step 1: Testler**
  - `test_edit_prompt_protects_product_and_adds_note`: istemde ürünün, desenin, rengin, kişinin korunması ve "no text"; not sonda; boş not eklenmez.
  - `test_place_keeps_product_pixels`: tek renk ürünün merkezindeki renk aynen kalır, köşeler fon rengi, boyut istenen boyut.
  - `test_place_fits_wide_and_tall`: 3000×300 ve 300×3000 ürün taşmaz; altta zemine, üstte en az %4 boşluğa oturur.
  - `test_no_white_halo`: beyaz zeminde koyu ürün, koyu fona konunca kenarda parlaklığı 200'ü geçen piksel yok.
  - `test_empty_or_full_mask_is_told`: maske alanı %1'den az ya da %97'den çoksa `AiError("Ürün fotoğraftan ayrılamadı…")`.
  - `test_download_verifies_hash`, `test_download_interrupted_leaves_no_model` (`.part` silinir), `test_download_cancel`, `test_disk_full_is_told`.
  - `test_corrupt_model_is_removed_and_told`: açılamayan model silinir, `ready()` False olur.
- [ ] **Step 2: Kırmızı**
- [ ] **Step 3: Yaz.** ISNet: 1024×1024 LANCZOS, `x/max(x) - 0.5`, NCHW; çıktı `[0][0,0]` 0–1'e gerilir. Oturum iş bitince bırakılır (1,5 GB), 2 iş parçacığı. Halka için maske 1 piksel daraltılır. Gölge: maskenin bulanık, %35 koyulukta kopyası.
- [ ] **Step 4: Yeşil, commit** — `Yapay zekâ: sahneler ve bilgisayarda kesme`

### Task 2: Hesaplar

**Files:** Create `addons/ai/accounts.py`; Test `tests/test_ai_accounts.py`

**Produces:** `detect(key) -> str | None` (`"google" | "openai" | "openrouter"`); `AiAccounts(vault=None)`: `list() -> list[str]`, `key(provider) -> str | None`, `save(provider, key, **settings)`, `delete(provider)`, `setting(provider, name) -> str`; `selected` (son kullanılan, varsayılan `"free"`). Kasa adı `ai-<firma>`; `ai.json`'da yalnızca firma, hesap kimliği, model, son seçim.

- [ ] **Step 1: Testler** — `test_detect`: beş biçim; baştaki ve sondaki boşluk ile satır sonu kırpılır; `sk-ant-…`, Windsor anahtarı, boş ve ortası boşluklu metin `None`. `test_key_only_in_vault`: `ai.json`'da anahtar yok. `test_save_failure_keeps_old_key`. `test_delete_removes_key_and_entry`. `test_corrupt_file_is_backed_up`. `test_vault_unreadable_is_told_without_raw_text`.
- [ ] **Step 2–4:** Kırmızı, yaz, yeşil, commit — `Yapay zekâ: hesaplar ve anahtar tanıma`

### Task 3: Firmalar

**Files:** Create `addons/ai/services.py`; Test `tests/test_ai_services.py`

**Consumes:** `AiError`. **Produces:** `NAMES`, `KEY_PAGES` (anahtarın alındığı sayfa), `COST_TEXT`; `check(provider, key, session, **settings) -> None`; `edit_photo(provider, key, jpeg: bytes, prompt, ratio, session, model="") -> Result(image: Image, cost: float | None)`; `draw_scene(account_id, key, prompt, ratio, session) -> Image` (Cloudflare); `openrouter_models(session) -> list[tuple[str, str]]`.

İstekler:
- Google: `POST https://generativelanguage.googleapis.com/v1beta/models/gemini-nano-banana-3:generateContent`, başlık `x-goog-api-key`, `contents[0].parts=[inlineData, text]`, `generationConfig={responseModalities:["TEXT","IMAGE"], imageConfig:{aspectRatio, imageSize:"2K"}}`; `thought` olmayan ilk `inlineData`. Deneme: `GET /v1beta/models`.
- OpenAI: `POST https://api.openai.com/v1/images/edits` multipart `image, prompt, model, quality=high, size, output_format=jpeg`; boyut 4:5 `1024x1280`, 1:1 `1024x1024`, 9:16 `1008x1792`; `data[0].b64_json`. Deneme: `GET /v1/models`.
- OpenRouter: `POST https://openrouter.ai/api/v1/images` JSON `model, prompt, aspect_ratio, input_references`; `data[0].b64_json`, `usage.cost`. Deneme: `GET /api/v1/key`. `input_references` öğesinin tam biçimi uygulamadan önce belgeden okunur. `aspect_ratio` modelde yoksa gönderilmez, sonuç kırpılmadan kullanılır.
- Cloudflare: `POST https://api.cloudflare.com/client/v4/accounts/{id}/ai/run/@cf/black-forest-labs/flux-2-klein-4b` multipart `prompt, width, height`; `result.image`. Deneme: hesabın model arama ucu.

- [ ] **Step 1: Testler** — her firma için istek gövdesi ve başlığı; adreste anahtar yok; tek istek. Hatalar tablo testiyle: 401/403 → anahtar geçersiz ya da yetkisiz, 402 → bakiye bitti, 429 → sınır (Cloudflare 3036: "Bugünkü ücretsiz hak bitti"), 400 → istek kabul edilmedi, zaman aşımı/kopma/5xx/okunamayan 200 → `unsure=True`; güvenlik reddi (200 ama görsel yok) → "Firma bu fotoğrafı işlemedi", `unsure=False` ama ücret uyarısı var. `test_errors_never_contain_key`: hata metninde, `__context__`'te ve günlükte anahtar yok. `test_bad_account_id`: 32 onaltılık değilse istek atılmaz. `test_huge_or_broken_image`: görsel olmayan ve 60 megapikselden büyük cevap `AiError`.
- [ ] **Step 2–4:** Kırmızı, yaz, yeşil, commit — `Yapay zekâ: firma bağlantıları`

### Task 4: İş akışı ve saklama

**Files:** Create `addons/ai/maker.py`; Test `tests/test_ai_maker.py`

**Produces:** `Request(photo: Path, turns: int, scene: Scene, ratio: str, note: str, provider: str)`; `AiMaker(accounts, studio_store, cut=None, session=None)`: `needs(scene, provider) -> str` (eksik olanın açıklaması ya da `""`), `sent_photo(request) -> Image`, `make(request) -> Made(raw: Path, cost: float | None)`, `keep(raw) -> Path` (`StudioStore.add` ile *Hazırladıklarım*'a koyar), `clean() -> None`. Ham sonuçlar `<veri>/ai/<id>.jpg`.

- [ ] **Step 1: Testler** — `test_free_studio_scene_makes_no_request`; `test_free_scene_never_sends_photo` (Cloudflare isteğinde dosya yok); `test_paid_sends_upright_photo_without_exif_gps`; `test_result_is_on_disk_before_return`; `test_disk_full_after_paid_result_is_told` (ücret yazıldığı söylenir); `test_keep_makes_editable_image` (yazı eklenip yeniden üretilebilir); `test_clean_keeps_used_and_everything_if_unreadable` (herhangi bir `studio/*.json` okunamazsa hiçbir şey silinmez).
- [ ] **Step 2–4:** Kırmızı, yaz, yeşil, commit — `Yapay zekâ: görsel hazırlama akışı`

### Task 5: Hesap penceresi

**Files:** Create `addons/ai/accounts_dialog.py`; Test `tests/test_ai_accounts_dialog.py`

**Produces:** `AccountsDialog(accounts, session, parent)`, sinyal `changed`. Anahtar kutusu (gizli yazı), tanınan firma adı, "Anahtarı nereden alırım?" bağlantısı ve 3 adımlık anlatım, ayrı Cloudflare bölümü (hesap kimliği + anahtar), kayıtlı hesaplar ve Sil. Kaydetmeden önce arka planda `check`.

- [ ] **Step 1: Testler** — yapıştırınca firma adı çıkar; tanınmayan anahtarda firma seçtirilir ve seçilmeden istek atılmaz; geçersiz anahtar kaydedilmez ve kutuda kalır; bağlantı yokken "yine de kaydet" sorulur; deneme sürerken kapatmak çökertmez; ChatGPT/Gemini aboneliğinin yetmediği yazılıdır; OpenRouter'da model seçilir.
- [ ] **Step 2–4:** Kırmızı, yaz, yeşil, commit — `Yapay zekâ: hesap penceresi`

### Task 6: Hazırlama penceresi

**Files:** Create `addons/ai/dialog.py`; Test `tests/test_ai_dialog.py`

**Produces:** `AiDialog(maker, accounts, photo, turns, parent)`, sinyaller `used(Path)`, `kept(Path)`; `busy: bool`, `wait(ms)`.

- [ ] **Step 1: Testler** — basmadan önce firma ve ücret yazar, hesap değişince yenilenir; ücretsizde "Fotoğraf bilgisayarından çıkmaz"; çift tıklama tek istek; belirsiz hatada ücret uyarısı, düğme yeniden basılabilir ama kendiliğinden istek yok; model yoksa boyutuyla sorup indirir, iptal edilebilir; sonuç aslıyla yan yana; Yeniden dene öncekini silmez, sonuçlar arasında gezilir; istek sürerken kapatınca sonuç `kept` ile gelir; Vazgeç'te `used` yok; 1180×660 ekrana ve büyük yazıya sığar.
- [ ] **Step 2–4:** Kırmızı, yaz, yeşil, commit — `Yapay zekâ: hazırlama penceresi`

### Task 7: Stüdyoya bağlama

**Files:** Create `addons/ai/install.py`; Modify `addons/__init__.py` (`("yapay_zeka", _ai)`, `planla`dan sonra), `addons/studio/canvas.py` (`ToolBar.ai_button`, gizli), `addons/studio/page.py` (`close_guards: list[Callable[[], bool]]`, `may_close` bunlara da sorar); Test `tests/test_ai_install.py`

- [ ] **Step 1: Testler** — düğme fotoğraf yokken ve paylaşım sürerken kapalı; Kullan sonucu tuvalde açar, gönderiye kendiliğinden katmaz, "Gönderiye ekle" ile katılır ve yazısı sonra değişir; bu arada başka fotoğraf açıldıysa yarım düzenleme kaybolmaz; istek sürerken program kapatılınca sorar (tepsiden Çıkış dahil), evet denirse kapanır; açılışta kullanılmayan ham sonuçlar temizlenir; kurulum yarıda patlarsa stüdyo, planlar ve kapanış normal, `failed == ["yapay_zeka"]`; bekleyen plan pencere açıkken de paylaşılır.
- [ ] **Step 2–4:** Kırmızı, yaz, yeşil, commit — `Yapay zekâ: stüdyoya bağlama`

### Task 8: Paketleme, görünüm, belgeler

- [ ] `scripts/kesme_kontrol.py`: derlenmiş programda modeli indirir, örnek görseli keser, süreyi yazar. `build.yml`'e Windows adımı eklenir; programın boyutu önce ve sonra not edilir.
- [ ] Pencereleri 1440×880 ve 1180×660'ta, gündüz ve gece, uzun hata metniyle gözle kontrol et; `docs/tasarim/yapay-zeka-{gunduz,gece}.png` kaydet.
- [ ] README (kurulum, firmalar, ücret, neyin nereye gönderildiği), CLAUDE.md, YOL-HARITASI güncelle.
- [ ] `git diff --stat <taban> -- instapaylas ':!instapaylas/addons'` ve korunan testler boş; commit, push; Windows ve Mac derlemesi yeşil.
