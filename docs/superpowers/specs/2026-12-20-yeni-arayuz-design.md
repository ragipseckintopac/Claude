# Yeni Arayüz — Kısa Tasarım

## Amaç
`docs/tasarim/yeni-tasarim.png` taslağını (kullanıcı onayladı: "tasarımı uygulamaya geçir")
PySide6 uygulamasına geçirmek. Butik havası, paylaşmadan önce gönderinin nasıl görüneceği.

## Hedefler
- Açık tema her zaman (Windows koyu modda da): krem zemin #F7F3EE, kart #FFFFFF, yazı #1C1917,
  ikincil #8A8178, çizgi #E9E2D9, vurgu bordo #8C2F39, başarı #2F7D5B. Başlık Georgia.
- Üst bar: "S" rozeti, "seckinbutika", "Instagram'da paylaş"; sağda bağlantı etiketi ve ⚙.
  Etiket dürüst olur: API anahtarı varsa yeşil nokta "@seckinbutika · hazır", yoksa gri
  "API anahtarı gerekli" (gerçek bağlantı testi yapılmıyor).
- Görseller kartı: sürükle-bırak alanı (JPEG/PNG/WebP dışındakiler yok sayılır) + "Görsel Yükle";
  "n / 10" sayacı; numaralı küçük resimler (EXIF yönü doğru), ✕ ile kaldırma, sürükleyerek
  sıralama, "+" kutusu; tıklanan küçük resim önizlemede gösterilir.
- Açıklama kartı: metin kutusu, "Etiketler: n / 30" ve "n / 2200". 30'dan fazla etikette Paylaş pasif.
- Sağda Instagram önizlemesi: profil satırı, seçili görsel (4:5 kırpılmış), "k/n" rozeti,
  sayfa noktaları, kısaltılmış açıklama.
- Alt bar: 3 adımlı ilerleme (Hazırlanıyor → Yükleniyor → Paylaşılıyor), durum metni,
  bordo "Paylaş →".
- Paylaşım sürerken pencere kapatılmak istenirse kapanmaz, uyarı gösterilir.

## Kapsam dışı
Gerçek bağlantı testi, yükleme sırasında görsel başına ilerleme, önizlemede kaydırma okları.

## Yaklaşımlar
1. **Mevcut MainWindow'u bileşenlere bölüp QSS ile temalamak (seçilen)** — testler ve paylaşım
   akışı aynen kalır.
2. QML/Qt Quick ile yeniden yazmak — daha akıcı görünüm ama tüm arayüz ve testler baştan.
3. Web arayüzü (pywebview) — taslağın HTML'i doğrudan kullanılır ama yeni bağımlılık ve
   Python–JS köprüsü gerekir.
Kullanıcı "uygulamaya geçir" dedi, nasıl yapılacağını bana bıraktı; 1 en az riskli.

## Kararlarım
- Bağlantı etiketi "bağlı" yerine "hazır" der; gerçek bağlantıyı doğrulamıyoruz.
- Ertelenen küçük sorunlardan ikisi (küçük resim EXIF yönü, paylaşım sırasında kapatma) bu işle
  birlikte çözülür çünkü aynı koda dokunuluyor.
