# Etiket grupları ve otomatik taslak (eklenti olarak) — Tasarım

Tarih: 2026-12-24 · Durum: onay bekliyor

## Amaç

Bunlar yol haritasındaki 9. ve 10. öneriler.

1. **Etiket grupları:** Sık kullanılan etiket setleri ve sabit cümleler tek tıkla açıklamanın sonuna eklenir.
2. **Otomatik taslak:** Yarım kalan görseller ve açıklama, program kapansa ya da elektrik gitse de kaybolmaz.

## Kesin kural (kullanıcının sözü)

"Çalışan program bloğu üzerinde herhangi bir kod değişikliği yapma."

- Mevcut `instapaylas/` dosyalarının **hiçbiri** değişmez. Bunlara `ui/main_window.py`, `ui/widgets.py`,
  `ui/theme.py`, `captions*`, `history*` ve çekirdek dosyalar dahildir.
- Mevcut testlerin hepsi değişmeden geçer.
- **Kullanıcının onayladığı tek istisna:** `instapaylas/__main__.py` dosyasına eklentileri yükleyen
  tek bir satır eklenir. Eklenti yüklenirken çıkan her hata yakalanır; program eklentisiz,
  eskisi gibi açılır.

## Yaklaşım

**Seçilen: eklenti.** Yeni `instapaylas/addons/` paketi yazılır.

- `install(window)` pencere kurulduktan sonra çağrılır.
- Eklenti, ana pencerenin dışarıya açık parçalarını kullanır:
  - `caption_edit`
  - `image_paths`
  - `load_post()`
  - `status_label`
  - `_busy`: yalnızca okunur
  - `history_saved`
  - açıklama kartının yerleşimi
- Kendi bileşenlerini bu yerleşime ekler, ana pencerenin koduna dokunmaz.

**Elenen: ana pencereyi değiştirmek.** Kullanıcının kuralına aykırı.

**Elenen: ayrı bir başlangıç dosyası.** Bu yolda derleme ayarını (`build.yml`) değiştirmek gerekirdi. Hem daha fazla değişiklik demek, hem de kullanıcı tek satırı onayladı.

## 9. Etiket grupları

**Model** (`instapaylas/addons/tag_groups.py`, arayüzden bağımsız)

- Veriler `tag_groups.json` dosyasında `[{id, name, text}]` olarak saklanır. Okuma ve yazma `storage.read_json/write_json` ile yapılır; yalnızca çağrılır, değiştirilmez.
- İşlemler: `list()`, `add(name, text)`, `update(id, name, text)`, `delete(id)`.
- Ad ve metin boş olamaz.
- Metin hem etiket hem sabit cümle içerebilir (kullanıcı onayladı).
- `merge(caption, group_text) -> (yeni_metin, eklenen_etiket_sayısı)`:
  - Grubun açıklamada zaten olan etiketleri ikinci kez eklenmez. Karşılaştırma Türkçe harf duyarsızdır.
  - Etiket olmayan kısım (cümle) açıklamada aynen geçiyorsa tekrar eklenmez.
  - Kalan kısım, açıklama boş değilse bir boş satırdan sonra sona eklenir.

**Arayüz**

- Açıklama sayaçlarının hemen üstünde bir satır olur: grup düğmeleri ve **+** düğmesi.
- Düğmenin üzerinde grubun adı yazar. Fare üstüne gelince içeriği görünür.
- Tıklayınca `merge` uygulanır. Sonuç 30 etiketi aşacaksa önce sorulur:
  "Instagram en fazla 30 etikete izin verir. Yine de ekle / Vazgeç". Varsayılan seçenek Vazgeç'tir.
- Sağ tıklayınca **Düzenle** ve **Sil** çıkar. Silmeden önce onay istenir.
- Paylaşım sürerken düğmeler devre dışıdır.
- Grup yoksa yalnızca "+ Etiket grubu" düğmesi görünür.
- Renkler temadan gelir. Tema değişince düğmeler kendini yeniler; bağlantı bir metotla yapılır.

## 10. Otomatik taslak

**Model** (`instapaylas/addons/draft.py`)

- Veriler `draft.json` dosyasında `{paths: [...], caption, saved_at}` olarak saklanır.
- İşlemler:
  - `save(paths, caption)`: içerik boşsa dosyayı siler.
  - `load() -> (paths_var_olanlar, eksik_sayısı, caption) | None`
  - `clear()`
- Görsellerin kopyası alınmaz; yalnızca yolları tutulur.

**Bağlantı**

- Açıklama ve görsel değişiklikleri izlenir. Yazmalar 1,5 saniyelik gecikmeyle toplanır, her tuş vuruşunda diske yazılmaz.
- Görsel değişikliğini yakalamak için ana pencerede bir sinyal yok. Bu yüzden 1 saniyelik hafif bir zamanlayıcı `image_paths` listesini ve açıklamayı son kaydedilenle karşılaştırır; yalnızca fark varsa yazar.
- Ana ekrandaki gönderi başarıyla paylaşılınca ekran boşalır, boş içerik kaydedilir ve taslak dosyası kendiliğinden silinir.
- Geçmişten "Hemen paylaş" ana ekranı değiştirmediği için taslağa dokunmaz.
- **Açılışta geri yükleme:**
  - Taslak varsa ve ekran boşsa `load_post(paths, caption)` çağrılır.
  - Durum satırına "Yarım kalan gönderi geri yüklendi." yazılır.
  - Bulunamayan görsel varsa mesaja " (N görsel bulunamadı)" eklenir.
- Bozuk `draft.json` program açılışını engellemez: dosya yedeklenir ve taslak yok sayılır.
- Pencere kapanırken son durum hemen yazılır (bekleyen gecikme atlanır).

## Hedef olmayanlar

- Birden fazla taslak tutmak.
- Taslaktaki görsellerin kopyasını almak.
- Etiket gruplarını kayıtlı açıklamalarla birleştirmek.

## Başarısızlık sayılacaklar

- Mevcut dosyalarda herhangi bir kod değişikliği (`__main__.py`'deki tek satır hariç).
- Eklenti hatası yüzünden programın açılmaması.
- Kullanıcının yazdığı açıklamanın taslak geri yüklenirken üzerine yazılması. Ekran doluysa geri yükleme yapılmaz.
- Paylaşılmış bir gönderinin bir sonraki açılışta "taslak" olarak geri gelmesi (iki kez paylaşma riski).

## Kurucuya bırakılanlar

- Düğme satırının tam görünümü (yuvarlak hap biçimli düğmeler önerilir).
- Grup düzenleme penceresinin ayrıntıları.
- Testlerde zamanlayıcı süreleri parametre olarak kısaltılabilir.
