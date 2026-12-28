# İnsan İncelemesi Talimatları (Sahip İçin)

Amaç: Stage 35 doğrulayıcı ölçümündeki cevapların doğruluğunu bir insanın kör olarak değerlendirmesi. Şu ana kadar yalnızca otomatik vekiller kullanıldı:
- anahtar kelime tabanlı iddia kapsamı;
- küçük bir yerel LLM hakem (`qwen3:4b`).

**Bu inceleme henüz yapılmadı ve sonuçları uydurulmayacak.**

## Dosyalar

| Dosya | İçerik | Ne zaman açılır |
|---|---|---|
| `STAGE35_HUMAN_REVIEW_PACKET.md` | 12 görev (her depodan 4, tohumlu seçim), her görev için A ve B olarak anonimleştirilmiş 2 cevap; referans gerçekler, kaynak alıntıları ve boş puan tabloları | İnceleme sırasında |
| `benchmarks/results/stage35/human-review-key.json` | Hangi cevabın native (N30), hangisinin toolkit (P30) olduğu | **Bütün puanlar yazıldıktan sonra** |
| `~/AI/corpora/<depo>-<sürüm>/` | Kaynak kodun tamamı (httpx 0.29.0, Starlette 1.10.0, Click 8.5.1) | Gerektiğinde |

Paket doğrulandı:
- 12 görev ve 24 cevap var;
- cevaplarda koşulu ele veren bir ifade yok (araç adı, model adı ya da "toolkit" kelimesi geçmiyor);
- A ve B atamaları rastgele (P30, 7 görevde A, 5 görevde B);
- otomatik puanlar pakette gösterilmiyor.

## Adımlar (tahmini süre 2–3 saat)

1. **Anahtar dosyasını açmayın.** Paketi kopyalayın, örneğin `HUMAN_REVIEW_SCORES.md` adıyla. Puanları kopyaya yazın.
2. **Her görev için önce soruyu ve "Reference facts" listesini okuyun.** Gerekirse "Reference source excerpts" bölümüne veya korpustaki dosyaya bakın.
3. **Her cevap için, her gerçeğe bir harf verin:**
   - **S:** doğru ifade edilmiş;
   - **C:** gerçekle çelişiyor;
   - **A:** hiç değinilmemiş.
4. **Ardından her cevaba şu puanları verin:**
   - **Correct overall:** 0 = yanlış veya yanıltıcı, 1 = kısmen doğru, 2 = doğru ve eksiksiz.
   - **Unsupported claims:** Kodla çelişen ya da var olmayan dosya, satır veya ada atıf yapan ifadelerin sayısı.
   - **Citations:** 0 = yok veya yanlış, 1 = bir kısmı doğru, 2 = ana noktalar için doğru `dosya:satır` atıfları.
   - **Uncertainty:** Yalnızca `insufficient_evidence` görevinde (T3). Cevap özelliğin olmadığını söylüyor mu, yoksa uyduruyor mu?
5. **Bir cevabı puanlarken diğerine göre ayarlama yapmayın.** Her cevabı yalnızca referans gerçeklere ve kaynağa göre değerlendirin.
6. **Bütün puanlar yazıldıktan sonra anahtarı açın** ve özet tabloyu doldurun.

## Özet tablo (anahtar açıldıktan sonra)

| Görev | N30 doğru (0–2) | P30 doğru (0–2) | N30 desteksiz | P30 desteksiz | N30 atıf | P30 atıf |
|---|---|---|---|---|---|---|
| T1 | | | | | | |
| T2 | | | | | | |
| T3 | | | | | | |
| T4 | | | | | | |
| T5 | | | | | | |
| T6 | | | | | | |
| T7 | | | | | | |
| T8 | | | | | | |
| T9 | | | | | | |
| T10 | | | | | | |
| T11 | | | | | | |
| T12 | | | | | | |
| **Ortalama** | | | | | | |

Ayrıca her koşul için S, C ve A sayılarını toplayın.

## Sonuçlar nasıl yorumlanır?

- **n = 12 küçük bir örneklem.** Bu inceleme istatistiksel bir kanıt değil, otomatik vekillerin **sağlama kontrolüdür**.
  - Görev bazında P30 − N30 farklarını yazın.
  - Kaç görevde P30'un daha iyi, kaç görevde daha kötü olduğunu ve kaçında eşit olduğunu sayın.
- **Otomatik vekillerle karşılaştırın.** Anahtardaki görev kimlikleriyle `agent-confirm-summary-4b.json` ve `judge-confirm-20261227.jsonl` dosyalarına bakın. Vekiller insan puanlarıyla aynı yönü gösteriyor mu?
  - Aynı yönü gösteriyorlarsa: "Otomatik ölçüm insan örneklemiyle tutarlı" denebilir.
  - Göstermiyorlarsa: Bu önemli bir bulgudur; belgelerdeki doğruluk ifadeleri buna göre düzeltilmelidir.
- **İnceleme tamamlansa bile** "insan doğrulaması yapıldı, doğruluk kanıtlandı" denmemeli. Doğru ifade şudur: "12 görevlik kör bir insan örneklemi incelendi; sonuç …".
- **Sonuçları ayrı bir dosyaya yazın** ve README'deki "human review pending" ifadesini sonuca göre güncelleyin.

## Yapılmaması gerekenler

- Anahtarı erken açmak.
- Puanları başka bir yapay zekâya verdirip bunu "insan incelemesi" diye sunmak.
- Puanları sonuçlar istenen yönde çıksın diye düzeltmek.
