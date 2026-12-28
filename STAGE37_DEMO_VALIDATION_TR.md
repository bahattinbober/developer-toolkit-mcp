# Stage 37.3 — Demo Doğrulaması

## İncelenenler

- **Demo betiği ve sentetik depo:** `scripts/demo.py`. Dosyalar betiğin içindeki `FILES` sözlüğünde tanımlı.
- **Soru:** "When a card payment fails, how many times is it retried, how long does it wait between attempts, and which failures are never retried?"
- **Kayıtlı çalıştırma (Stage 35, `qwen3.5:4b`):** `benchmarks/results/stage35/demo-output-20261228.txt`. Hem native kanıttan hem bağlam kanıtından üretilen cevapları içeriyor.

## Doğru cevap: koddan çıkarıldı ve çalıştırılarak doğrulandı [ÖLÇÜLDÜ]

Sentetik depo geçici bir dizinde oluşturuldu. `charge_with_retry` sahte bir ağ geçidi ve kayıt tutan bir `sleep` fonksiyonuyla çalıştırıldı (Python `-I`):

| Senaryo | Çağrı | Bekleme | Sonuç |
|---|---|---|---|
| Her deneme geçici hatayla bitiyor | 4 | 0,5 s, 1 s, 2 s | Son `GatewayError` yükseltilir |
| İlk yanıt bir ret (decline) | 1 | yok | `GatewayError` |
| İki geçici hata, sonra başarı | 3 | 0,5 s, 1 s | Charge id |
| `GatewayError` olmayan bir istisna (`ConnectionError`) | 1 | yok | Yükseltilir |

**Doğru cevap:**
- **Deneme sayısı:** En fazla 4 deneme; yani ilk deneme ve 3 yeniden deneme.
  - `MAX_ATTEMPTS = 4`, `retry.py` satır 7.
  - Döngü: `range(1, MAX_ATTEMPTS + 1)`.
- **Bekleme:** 0,5 s, 1 s ve 2 s.
  - 8 s üst sınırına 4 denemede hiç ulaşılmaz.
  - Son denemeden sonra bekleme yok.
- **Hiç yeniden denenmeyenler:**
  - Ret kodları: `card_declined`, `insufficient_funds`, `stolen_card` (`gateway.py` satır 12; `transient=False` satır 17).
  - `GatewayError` dışındaki bütün istisnalar, çünkü yalnızca `GatewayError` yakalanıyor (satır 24).

## Önceki raporun yorumu doğru muydu?

Stage 35 devir raporunda şu yorum vardı: "native cevap '4 retry / 5 attempts' diyor; doğrusu 4 deneme, 3 yeniden deneme". Bu yorum **doğru**. Ancak eksikti; bu incelemede ayrıca şunlar bulundu:

| Cevap | Bulunan ek hatalar |
|---|---|
| Bağlam kanıtından üretilen cevap | Deneme sayısını da yanlış veriyor: "`MAX_ATTEMPTS` kadar ek yeniden deneme" diyor ve sayı vermiyor, çünkü sabit pakette yok. 4 satır atfının 3'ü yanlış: döngü için 16 diyor (doğrusu 21), dönüş satırı için 12 diyor (doğrusu 13), raise koşulu için 29 diyor (doğrusu 25). |
| Native kanıttan üretilen cevap | 3 satır atfı yanlış: `MAX_ATTEMPTS` için 10 diyor (doğrusu 7), `BASE_DELAY_SECONDS` için 11 diyor (doğrusu 8), `DECLINE_CODES` için 16–18 diyor (doğrusu 12). |
| İkisi de | `GatewayError` dışındaki istisnaların yeniden denenmediğini söylemiyor. 8 s sınırına ulaşılmadığını belirtmiyor. |

## Yapılanlar

- **`docs/DEMO.md` (yeni, İngilizce).** İçeriği:
  - soru ve doğru cevap;
  - doğrulama senaryoları;
  - kayıtlı çalıştırmanın retrieval özeti;
  - iki model cevabının bölüm bölüm değerlendirmesi.

  Model cevapları yeniden yazılmadı. Tam metin kayıtlı dosyada duruyor. Ayrım açıkça yapıldı: üretilmiş cevap, doğru cevap ve insan tarafından yazılmış açıklama ayrı bölümlerde.
- **README demo paragrafı.** Doğru cevap, iki cevabın da yanlış olduğu ve `docs/DEMO.md` bağlantısı eklendi.
- **Yeni model çalıştırması yapılmadı (0/4 hak kullanıldı).** Model demosu güvenilir değil. Bunu "iyi bir örnek çıkana kadar yeniden üretmek" yasak olduğu için belirlenimci retrieval demosu birincil gösterim olarak kaldı.
- **Belirlenimci demo yeniden çalıştırıldı** (`uv run python scripts/demo.py`, model yok). Retrieval sırası ve karakter sayıları, zamanlamalar dışında kayıtlı çalıştırmayla birebir aynı: `benchmarks/results/stage37/demo-retrieval-20261228.txt` [ÖLÇÜLDÜ].

## Sonuç

Demo, toolkit'in tek çağrıda doğru fonksiyonları dosya ve satır bilgisiyle ilk sırada döndürdüğünü gösteriyor.

Göstermedikleri:
- 4B modelin doğru cevap verdiği;
- token tasarrufu. Bu küçük depoda bağlam paketi native kanıttan daha büyük: 4 545 karaktere karşı 4 034.

Belgeler bunu açıkça söylüyor.
