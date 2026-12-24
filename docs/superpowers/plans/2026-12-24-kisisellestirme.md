# Kişiselleştirme Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Instagram hesabını ve ara program aboneliğini kişiye özel profillere bağlamak.

**Architecture:** Profil, kasa, ara program ve arayüz parçaları `instapaylas/addons/` altında ayrı modüllerdir. Eklenti, etkin profili ana pencerenin `config` ve `client_factory` alanlarına yazar. Paylaşım akışı aynı kalır.

**Tech Stack:** Python 3.12+, PySide6, requests, keyring, pytest, pytest-qt, responses.

**Spec:** `docs/superpowers/specs/2026-12-24-kisisellestirme-design.md`

## Global Constraints

- Mevcut dosyalarda yalnızca 3 satır değişir: `ui/main_window.py` içinde bağlantı göstergesi, `ui/widgets.py` içinde önizlemenin iki ad satırı. `__main__.py` değişmez.
- `windsor.py`, `publisher.py`, `images.py`, `config.py` ve bunların testleri ile `tests/test_ui.py` değişmez.
- Anahtar hiçbir zaman profil dosyasına, mesaja ya da günlüğe yazılmaz. İstek adresi anahtarı içerdiği için ağ hataları `from None` ile yükseltilir.
- Testler gerçek kasaya dokunmaz: `tests/conftest.py` her testte bellek içi kasa verir.
- Her görev tüm testlerle biter: `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q`
- Tema sinyaline yalnızca metot bağlanır, satır içi stil objectName ile sınırlanır. Metinler Türkçedir.

## Review Focus

1. Taşıma yarıda kesilirse anahtar en az bir yerde kalır ve sonraki açılışta taşıma tamamlanır → Görev 5
2. Hesap değiştirildikten sonra paylaşım yeni hesaba gider, geçmişe yeni hesap ID'si yazılır → Görev 6
3. Kasa kapalıyken yeni anahtar düz dosyaya düşmez, eski düzen bozulmaz → Görev 5, 6
4. Sihirbaz bağlantı denerken kapatılır ya da anahtar değiştirilirse geç gelen cevap yok sayılır → Görev 7
5. Mağaza adında `<b>` ya da çok uzun metin olursa biçim bozulmaz, pencere taşmaz → Görev 4, 6

---

### Task 1: Anahtar kasası

**Files:** Create `instapaylas/addons/vault.py`, `scripts/kasa_kontrol.py`; Modify `requirements.txt` (`keyring`), `tests/conftest.py`, `.github/workflows/build.yml`; Test `tests/test_vault.py`

**Interfaces — Produces:**
- `class VaultError(Exception)`
- `class KeyringVault(backend=None)`: `get(profile_id) -> str | None`, `set(profile_id, key) -> None`, `delete(profile_id) -> None`. Servis adı `"InstaPaylas"`.
- `default_vault() -> KeyringVault`. Windows'ta `keyring.backends.Windows.WinVaultKeyring`, Mac'te `keyring.backends.macOS.Keyring` doğrudan seçilir, diğerlerinde `keyring.get_keyring()`. Böylece derlenmiş programda eklenti keşfi gerekmez.
- `conftest.py`: `MemoryBackend(broken=False)` ve `default_vault`'u bununla değiştiren otomatik fixture `vault`.

- [ ] **Step 1: Failing tests**
  - `test_roundtrip`: `set("a","K")` sonrası `get("a") == "K"`, `delete` sonrası `None`; olmayanı silmek hata vermez.
  - `test_set_verifies_readback`: yazdığını saklamayan arka uçta `set` → `VaultError`.
  - `test_backend_errors_hide_key`: arka uç `RuntimeError("K")` atarsa `VaultError` metninde `K` yok ve `__suppress_context__` doğru.
  - `test_real_windows_vault`: yalnızca `sys.platform == "win32"`; gerçek kasada yaz, oku, sil.
- [ ] **Step 2:** `pytest tests/test_vault.py -q` → FAIL (modül yok)
- [ ] **Step 3:** Uygula. `kasa_kontrol.py` geçici bir kimlikle yaz/oku/sil yapar, başarısızsa sıfırdan farklı çıkar. `build.yml` Windows adımına eklenir: `pyinstaller --noconfirm --onefile --name KasaKontrol -p . scripts/kasa_kontrol.py`, ardından `dist/KasaKontrol.exe` çalıştırılır.
- [ ] **Step 4:** Tüm testler → PASS
- [ ] **Step 5:** Commit `Anahtar kasası`

### Task 2: Profil deposu

**Files:** Create `instapaylas/addons/profiles.py`; Test `tests/test_profiles.py`

**Interfaces — Produces:**
- `@dataclass Profile(id, label, username, account_id, provider="windsor")`
- `ProfileStore(path=None)` (`data_dir()/"profiles.json"`, biçim `{"active": id, "profiles": [...]}`): `.warning`, `list()`, `active() -> Profile | None`, `add(label, username, account_id, provider="windsor", id=None) -> Profile` (eklenen etkin olur), `rename(id, label, username)`, `set_active(id)`, `delete(id)` (etkin silinirse ilk kalan etkin olur).
- `clean_username(text) -> str`: baştaki `@` ve boşluklar atılır; `[A-Za-z0-9._]{1,30}` değilse `ValueError("Kullanıcı adında yalnızca harf, rakam, nokta ve alt çizgi olabilir.")`

- [ ] **Step 1: Failing tests:** kalıcılık ve etkin profil; aynı ara programda aynı hesap ID'si → `ValueError("Bu hesap zaten ekli.")`; boş ad → `ValueError("Mağaza adı boş olamaz.")`; boş hesap ID → `ValueError("Hesap ID'si boş olamaz.")`; etkin silinince geçiş, sonuncu silinince `None`; bozuk dosyada boş liste ve uyarı; geçersiz `active` ilk profile düşer; `clean_username("@seckin.b") == "seckin.b"`, `"a<b"` hata.
- [ ] **Step 2:** → FAIL
- [ ] **Step 3:** `storage.read_json/write_json/new_id` ile uygula.
- [ ] **Step 4:** Tüm testler → PASS
- [ ] **Step 5:** Commit `Profil deposu`

### Task 3: Ara program arayüzü ve Windsor

**Files:** Create `instapaylas/addons/providers/__init__.py`, `instapaylas/addons/providers/windsor.py`; Test `tests/test_providers.py`

**Interfaces — Produces:**
- `Account(id: str, name: str)`; `PROVIDERS: dict[str, provider]`; `get_provider(id)` (bilinmiyorsa `KeyError`).
- Her ara program: `id`, `name`, `key_help`, `key_url`, `signup_url`, `list_accounts(api_key) -> list[Account]`, `client(api_key, account_id)`.
- Windsor `client` → değişmemiş `WindsorClient`. `list_accounts` → `GET https://onboard.windsor.ai/api/common/ds-accounts`, parametreler `datasource=instagram`, `api_key`, süre sınırı 30 sn.

- [ ] **Step 1: Failing tests** (`responses` ile): düz liste ve `{"data": [...]}` biçimi; `instagram__` öneki atılır; başka `datasource` satırları elenir; boş liste → `[]`; 401, bağlantı hatası ve anlaşılmayan biçim → `WindsorError`, metinde ve bağlı istisnada anahtar yok; `client(...)` bir `WindsorClient`.
- [ ] **Step 2:** → FAIL
- [ ] **Step 3:** Uygula.
- [ ] **Step 4:** Tüm testler → PASS
- [ ] **Step 5:** Commit `Ara program arayüzü ve Windsor hesap listesi`

### Task 4: Ekrandaki sabit adlar (izin verilen 3 satır)

**Files:** Modify `instapaylas/ui/main_window.py:479`, `instapaylas/ui/widgets.py:418`, `instapaylas/ui/widgets.py:469`; Test `tests/test_brand.py`

**Interfaces — Produces:** `MainWindow.brand_user` ve `PostPreview.brand_user` isteğe bağlı özellikler. Yoksa `"seckinbutika"`.

- [ ] **Step 1: Failing tests:** `win.brand_user="digerhesap"`, `win._update_chip()` → `"@digerhesap"` göstergede; `win.preview.brand_user="a<b"`, `_recolor()` ve açıklamalı `show_post` → iki etikette de `a&lt;b`; özellik yokken üçünde de `seckinbutika`.
- [ ] **Step 2:** → FAIL
- [ ] **Step 3:** Satırlarda `getattr(self, "brand_user", "seckinbutika")` kullan, önizlemede `html.escape`. `git diff --numstat instapaylas/ui` toplam 3 ekleme, 3 silme göstermeli.
- [ ] **Step 4:** Tüm testler → PASS
- [ ] **Step 5:** Commit `Ekrandaki mağaza adı değiştirilebilir (3 satır)`

### Task 5: Eski ayarı taşıma

**Files:** Create `instapaylas/addons/profile_migrate.py`; Test `tests/test_profile_migrate.py`

**Interfaces:**
- Consumes: Görev 1 `KeyringVault`, Görev 2 `ProfileStore`, `config.load_config/save_config`.
- Produces: `migrate(store, vault) -> str`; sonuç `"none"`, `"done"` ya da `"vault_failed"`.

Kurallar: Profil yoksa ve `config.json` anahtar içeriyorsa sabit `"varsayilan"` kimliğiyle sırayla kasa → profil → `config.json` anahtarını boşaltma. Varsayılan hesap ID'sinde ad ve kullanıcı adı `seckinbutika`; değilse ad `"Instagram hesabım"`, kullanıcı adı `""` (yalnızca taşımada izinli, ad sonra sorulur). Profil zaten varsa `config.json` anahtarı yalnızca kasadaki `"varsayilan"` anahtarıyla aynıysa boşaltılır.

- [ ] **Step 1: Failing tests:** normal taşıma; varsayılan olmayan hesap; kasa bozuk → `"vault_failed"`, `config.json` aynen, profil yok; profil yazımı `OSError` → anahtar `config.json`'da duruyor; boşaltma `OSError` → sonraki `migrate` tamamlıyor; farklı anahtar varken `config.json`'a dokunulmuyor; yeni kullanıcı → `"none"`.
- [ ] **Step 2:** → FAIL
- [ ] **Step 3:** Uygula.
- [ ] **Step 4:** Tüm testler → PASS
- [ ] **Step 5:** Commit `Eski ayarı profile taşıma`

### Task 6: Pencereye bağlama ve hesap seçici

**Files:** Create `instapaylas/addons/profile_bar.py`; Modify `instapaylas/addons/__init__.py` (listenin **başına** `("hesaplar", …)`); Test `tests/test_profile_bar.py`

**Interfaces:**
- Consumes: Görev 1–5.
- Produces:
  - `install(window) -> ProfileManager`, ayrıca `window.profile_manager`.
  - `ProfileManager(QObject)`: `store`, `vault`, `button` (QToolButton, `profileButton`), `key_for(profile) -> str`, `save_key(profile_id, key) -> bool` (kasaya yazılamazsa oturumda tutar, `False`), `activate(profile_id) -> bool`, `apply()`, `open_settings(*_) -> bool`, `open_wizard()`, `open_manager()`.
  - `AccountConfirmDialog(ConfirmShareDialog)`: `account_label` ile hedef hesap. Kurulumda `history_dialog.ConfirmShareDialog` yerine geçer; `profile_manager` olmayan pencerede eskisi gibi davranır.

Kurallar:
- `apply()`: `window.config`, `window.client_factory`, `brand_user` (pencere ve önizleme), pencere başlığı `Instagram Paylaş — {ad}`, `brandTitle` ve `logo` etiketleri (düz metin, ad 28 karakterde `…`), seçici menüsü ve Paylaş düğmesi. İki ya da daha çok profilde düğme `@{kullanıcı} · Paylaş`, yoksa `Paylaş`.
- Profil yoksa `config` boş anahtar ve boş hesap ID ile kurulur. Kullanıcı adı boşsa `hesabın` gösterilir.
- `window._open_settings` ve ayarlar düğmesi `open_settings`'e bağlanır: profil ya da anahtar yoksa sihirbaz, varsa yönetim. Paylaş'tan çağrılınca her zaman `False` döner; kullanıcı kurulumdan sonra yeniden basar.
- `"vault_failed"`: pencereye hiç dokunulmaz, durum satırında "Güvenli anahtar kasası açılamadı; program eski düzende çalışıyor."
- Meşgulken `activate` `False` döner, seçici kapalıdır (`busy_changed`).
- Menü: profiller (etkin işaretli), "Hesap ekle", "Hesapları yönet".
- Profil yoksa sihirbaz `QTimer.singleShot(0, …)` ile, pencereyi kilitlemeden açılır.
- Onay notu: `Bu gönderi daha önce @{ad} hesabında paylaşılmıştı.`; profil bilinmiyorsa `… başka bir hesapta paylaşılmıştı.`

- [ ] **Step 1: Failing tests:** kurulumda taşınan profil pencereye işler; hesap değişince görsel ve açıklama kalır; değiştikten sonra `_share()` → istemci yeni anahtar ve ID ile kurulur, geçmişte yeni ID; meşgulken değişmez; tek/çok profil düğme metni; ayarlar düğmesi eski `SettingsDialog`'u açmaz; kasada anahtar yoksa Paylaş sihirbazı açar ve paylaşım başlamaz; `vault_failed` pencereyi değiştirmez; kasaya yazılamayan anahtar oturumda çalışır ve hiçbir dosyada bulunmaz; `<b>x</b>` adı düz metin; onay penceresinde hedef ve eski hesap notu; `ADDONS[0][0] == "hesaplar"`.
- [ ] **Step 2:** → FAIL
- [ ] **Step 3:** Uygula. Sihirbaz ve yönetim pencereleri `open_wizard`/`open_manager` içinde geç içe aktarılır.
- [ ] **Step 4:** Tüm testler → PASS
- [ ] **Step 5:** Commit `Hesap seçici ve pencereye bağlama`

### Task 7: Sihirbaz ve hesap yönetimi

**Files:** Create `instapaylas/addons/profile_wizard.py`, `instapaylas/addons/profile_manage.py`; Test `tests/test_profile_wizard.py`

**Interfaces:**
- Consumes: Görev 6 `ProfileManager`, Görev 3 `get_provider`.
- Produces:
  - `ProfileWizard(manager, profile=None)`: `provider_combo`, `key_edit` (Password), `test_button`, `message_label`, `account_list`, `manual_id_edit`, `username_edit`, `label_edit`, `next_button`, `back_button`, `finish()`. `profile` verilirse yalnızca anahtar yenilenir.
  - `ManageDialog(manager)`: `rows`, `rename(id)`, `change_key(id)`, `remove(id)`; `confirm_delete(parent, what) -> bool` testte değiştirilebilir.

Kurallar:
- Hesap okuma arka planda çalışır. Her deneme numaralıdır; pencere kapandıysa ya da anahtar değiştiyse cevap yok sayılır.
- Boş liste metni: `Bağlı Instagram hesabı bulunamadı. Anahtar yanlış olabilir ya da hesabın {ara program}'a bağlı olmayabilir.`
- Hata ve boş listede elle ID girişi açılır. Tek hesap gelirse kendiliğinden seçilir. Ad geçerli bir kullanıcı adıysa alan dolar, değilse boş kalır.
- `finish()` sırası: doğrula → profil ekle → anahtarı kaydet → etkinleştir. Kasaya yazılamazsa: `Anahtar güvenli kasaya kaydedilemedi; yalnızca bu oturumda geçerli.`
- Paylaşım sürerken bitirme, düzenleme ve silme kapalıdır. Silme önce onay ister, sonra profil ve anahtarı siler.
- Taşınan profilin kullanıcı adı boşsa açılışta bir kez ad sorulur.

- [ ] **Step 1: Failing tests:** üç adım sonunda etkin profil; tek hesap seçili ve ad dolu; boşlukludaki adda kullanıcı adı boş; hata → elle giriş ile tamamlanır; geç cevap yok sayılır; istek sürerken kapatma hata vermez; yinelenen hesap mesajı pencerede; anahtar `message_label`'da görünmez; vazgeçince profil oluşmaz; yalnız anahtar yenileme profili değiştirmez; yönetimde ad değişince başlık değişir; silme onayı ve reddi; silinince kasa boş, geçmiş duruyor; meşgulken kapalı.
- [ ] **Step 2:** → FAIL
- [ ] **Step 3:** Uygula.
- [ ] **Step 4:** Tüm testler → PASS
- [ ] **Step 5:** Commit `Kurulum sihirbazı ve hesap yönetimi`

### Task 8: Gözle kontrol, belgeler, derleme

**Files:** Create `docs/tasarim/sihirbaz-{gunduz,gece}.png`, `docs/tasarim/hesaplar-{gunduz,gece}.png`; Modify `README.md`, `CLAUDE.md`, `docs/YOL-HARITASI.md`

- [ ] **Step 1:** Gerçek mağaza adıyla ve 40 karakterlik adla, iki hesapla ana pencere (1060×760 ve 1200×820), sihirbazın 3 adımı, yönetim ve geçmiş onayı görüntülenir. Taşma ve okunurluk iki temada kontrol edilir.
- [ ] **Step 2:** README'ye ilk kurulum, hesaplar ve anahtarın yeri yazılır. CLAUDE.md'ye yeni modüller ve 3 satırlık izin, yol haritasına sonuç eklenir.
- [ ] **Step 3:** Tüm testler → PASS. `git diff 8de8610 --stat -- instapaylas/ui instapaylas/*.py` yalnızca `main_window.py` ve `widgets.py` göstermeli. Commit ve gönderim sonrası GitHub Windows derlemesi, `KasaKontrol.exe` dahil, başarılı olmalı.
