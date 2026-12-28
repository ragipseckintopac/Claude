# Yapay zekâ ile hazırla: tasarım

Durum: kullanıcı 2026-12-28'de onayladı.

## Amaç

Butik sahibi telefonuyla çektiği ürün fotoğrafını Instagram'da paylaşılacak bir reklam görseline çevirsin.
Elindeki yapay zekâ hesabını kullanabilsin; hesabı olmayan da ücretsiz sonuç alabilsin.

## Kullanıcının kararları

- Tek firmaya bağlı kalınmaz: kullanıcı hangi hesabı varsa onu girer, program eşleştirir.
- Ücretsiz bir yol da olur.
- Çalışan programın kodu değişmez; özellik eklentidir.

## Yaklaşımlar

| Yol | Artısı | Eksisi |
|---|---|---|
| **A. Hazır sahneler (seçilen)** | Tek tık, ücreti baştan belli | Seçenekler sahnelerle başlar |
| B. Sohbetle düzenleme | Serbest | Her deneme ücretli, sonuç yazıya bağlı |
| C. Bitmiş afiş | En az iş | Türkçe yazı ve fiyat hatalı çıkabilir, düzeltilemez |

## Firmalar

| Ad | Anahtar biçimi | Model | Görsel başına |
|---|---|---|---|
| Google Gemini | `AIza…`, `AQ.…` | `gemini-nano-banana-3`, 2K | yaklaşık 5 sent |
| OpenAI | `sk-…` (`sk-or-` ve `sk-ant-` değil) | `gpt-image-2.6-sunburst`, high | yaklaşık 5 sent |
| OpenRouter | `sk-or-…` | Fotoğraf kabul eden modeller listeden | modele göre, sonuçta yazılır |
| Cloudflare (ücretsiz) | hesap kimliği (32 onaltılık) + anahtar | `@cf/black-forest-labs/flux-2-klein-4b` | 0; günde 10.000 birim |

Abonelikler (ChatGPT Plus, Gemini) başka programda doğrudan kullanılamaz; aynı hesaptan alınan anahtar girilir.
Biçimi tanınmayan anahtar **hiçbir firmaya gönderilmez**, kullanıcıya hangisi olduğu sorulur. Anahtar kaydedilirken
ücretsiz bir istekle (model listesi / anahtar bilgisi) denenir.

Kaynak: firmaların kendi belgeleri, Context7 üzerinden 2026-12-28'de okundu. Bu ortamdan OpenAI, OpenRouter ve
Cloudflare'e bağlanılamıyor; hiçbir firma gerçek anahtarla **denenmedi**.

## Ücretsiz yol

1. Ürün fotoğraftan bilgisayarda kesilir (ISNet, Apache 2.0, `onnxruntime`). 179 MB'lık model ilk kullanımda
   sorularak indirilir, SHA-256 ile doğrulanır.
2. Hazır stüdyo fonlarından birine gölgesiyle yerleştirilir. Hesap gerekmez, fotoğraf bilgisayardan çıkmaz.
3. "Butik içi", "Sokak" gibi sahneleri Cloudflare **boş olarak** çizer, ürün üstüne bilgisayarda konur. Fotoğraf
   Cloudflare'e gönderilmez: model 512 pikselden büyük fotoğraf almıyor, ürün ayrıntısı kaybolurdu.

Ölçüm (2026-12-28, 4 çekirdekli Linux): görsel başına 2 saniye, 1,5 GB bellek. Düz fondaki giysiler, insan ve açık hava
fotoğrafları temiz kesildi; karışık raf fotoğrafı kötü kesildi. BiRefNet daha iyi değildi ve 6 kat yavaştı.

## Ekran

Stüdyo araç çubuğunda **Yapay zekâ** düğmesi, fotoğraf açıkken etkin. Pencere:

```
Yapay zekâ ile hazırla
 [gönderilecek fotoğraf]  →  [sonuç]
 Sahne:  Krem stüdyo · Beyaz stüdyo · Pudra stüdyo · Gri stüdyo
         Butik içi · Sokak · Doğa · Sahil · Yılbaşı
 Boyut:  4:5 · 1:1 · 9:16        Not (isteğe bağlı): [………]
 Hesap:  [Ücretsiz ▾]            Hesap ekle…
 Fotoğraf Google'a gönderilecek. Yaklaşık 5 sent.
                                  [Vazgeç]  [Hazırla]
 Sonuç gelince:         [Vazgeç] [Yeniden dene (≈5 sent)] [Kullan]
```

- **Kullan:** sonuç *Hazırladıklarım*'a düşer ve tuvalde açılır; yazı, kırpma, stil sonradan değiştirilebilir.
  Gönderiye girmesi için kullanıcı yine "Gönderiye ekle"ye basar.
- Açık fotoğrafın tamamı, yönü düzeltilmiş hâliyle gider; yazı, stil ve kırpma gitmez. Giden fotoğraf pencerede görünür.
- Ücretsizken Not kapalıdır (kullanılmaz); hesap gerektiren sahne seçilince eksik olan yazar ve Hazırla kapanır.
- Sonucun altında: "Ürünün rengini ve desenini aslıyla karşılaştır."

## Kurallar

- Bir basış bir istektir. Hiçbir hatada kendiliğinden yeniden denenmez.
- Cevabı belirsiz hatada (zaman aşımı, kopma, 5xx) "Ücret yazılmış olabilir; hesabından kontrol et" denir.
- Gelen sonuç gösterilmeden önce diske yazılır. Pencere kapanınca kullanılmayan ücretli
  sonuçlar *Hazırladıklarım*'a konur, ücretsizler silinir. Program yarıda kapanırsa sonuç açılışta kurtarılır.
- Anahtarlar işletim sisteminin kasasında durur; dosyaya, günlüğe, hata metnine girmez. Anahtar adreste değil
  başlıkta gider. Ham ağ hatası gösterilmez.
- Model isteminde ürünün, desenin, rengin ve varsa kişinin yüzünün, bedeninin değiştirilmemesi istenir.

## Kapsam dışı

Ürünü sanal mankene giydirme, toplu dönüştürme, sohbetle düzenleme, yapay zekâya yazı yazdırma, açıklama metni yazdırma.

## Test

Firmalar sahte HTTP cevaplarıyla, kesme küçük bir sahte modelle denenir. Gerçek kesme, derlenmiş Windows programında
GitHub'da bir kez denenir. Gerçek anahtarla deneme kullanıcıda.
