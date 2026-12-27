# Aşama 33.6 — Kalıcı ve artımlı indeksleme

Tarih: 2026-12-27. Kapsam kararı: **fizibilite + ölçüm; yeni indeksleme alt sistemi yazılmadı.** Gerekçe §4'te.

Betik: `benchmarks/stage33_indexing.py` (üretimdeki `SemanticRetrievalEngine` ve içerik anahtarlı gömme önbelleği; gerçek korpusların `git archive` kopyasında, scratch önbellekle). Ham sonuçlar: `benchmarks/results/stage33/indexing-mcp_sdk-cold-20261227.json`, `indexing-openjarvis-seeded-20261227.json`.

Ölçüm koşulu: tek makine, tek tekrar; ölçüm sırasında aynı GPU'da ajan çalıştırmaları sürüyordu. Süreler ±%20 oynayabilir. [ÖLÇÜLDÜ, gürültülü]

## 1. Mevcut mimari (kod okuması)

- Gömmeler SQLite'ta **içerik + model kimliği** ile anahtarlanıyor (`embeddings` tablosu). Değişmeyen bir metin hiçbir zaman yeniden gömülmüyor; model değişirse kimlik farklı olduğu için eski vektörler kullanılmıyor.
- Vektör indeksi ve doküman listesi bellekte. Her `refresh()` bütün çalışma alanını tarıyor, ayrıştırıyor, önbellekten vektörleri okuyor ve yeni bir anlık görüntü kuruyor. Görüntü yalnızca başarıdan sonra yayımlanıyor (atomik geçiş).
- MCP sunucusunda indeks ilk semantik çağrıda kuruluyor; `refresh_semantic_index` aracı elle yenileme yapıyor. Dosya değişikliği otomatik algılanmıyor.
- Önbellek dosyası 0600, dizin 0700, `O_NOFOLLOW`. Kapsam kuralları (gizli/yok sayılan/hassas dosyalar) her taramada yeniden uygulanıyor; artımlı bir yol bunları atlamıyor.

## 2. Senaryolar [ÖLÇÜLDÜ]

| # | Senaryo | MCP SDK süre | MCP SDK yeni gömme | OpenJarvis süre | OpenJarvis yeni gömme |
|---|---|---|---|---|---|
| 1 | Soğuk build (boş önbellek) | **54,6 s** | 1 149 | 384–391 s [KAYIT, Aşama 31] | 6 679–7 422 |
| 1′ | Tohumlanmış önbellekle ilk build | — | — | 8,7 s | 0 |
| 2 | Sıcak başlangıç (yeni motor, aynı önbellek) | 1,04 s | 0 | 8,1 s | 0 |
| 3 | Değişmemiş depoda yenileme | 0,96 s | 0 | 8,2 s | 0 |
| 4 | Tek dosya değişikliği (yeni fonksiyon) | 1,10 s | **1** | 8,6 s | **1** |
| 5 | Beş dosya değişikliği | 1,25 s | 5 | 8,8 s | 5 |
| 6 | Değişikliği geri alma (sembol silinir) | 0,93 s | 0 | 10,1 s | 0 |
| 7 | Dosya silme | 1,02 s | 0 | 10,5 s | 0 |
| 8 | Dosya yeniden adlandırma | 0,91 s | 0 | 8,3 s | 0 |
| 9 | Yenileme sırasında eşzamanlı arama | 1,31 s; 7 arama, 0 hata | — | 13,4 s; 58 arama, 0 hata | — |
| 10 | Önbellekte tek bozuk vektör | Kurtardı | 0* | Kurtardı | 1 |
| 11 | Bozuk önbellek dosyası | Açık hata: "Embedding cache is not a valid SQLite database … Delete the file to rebuild" | — | Aynı | — |

\* MCP SDK'da bozulan satır, artık kullanılmayan eski bir girdiydi (en küçük rowid); yeniden üretim gerekmedi.

**Doğruluk:** Senaryo 4'te eklenen fonksiyon aramada bulundu; senaryo 6'da silinen fonksiyon yenilemeden sonra **dönmedi** (bayat kanıt yok). Yeniden adlandırılan dosyanın vektörleri içerik aynı kaldığı için yeniden kullanıldı.

**Kaynak:** Tepe RSS MCP SDK'da 123–135 MiB, OpenJarvis'te 652–786 MiB (süreç içinde birden çok motor açık olduğu için birikimli). Önbellek dosyası MCP SDK 4,8 MiB; tohumlanmış OpenJarvis önbelleği (üç korpus, iki temsil) 60 MiB.

Not: `git archive` kopyasında OpenJarvis 6 684 doküman verdi; Aşama 31'de gerçek checkout'ta 6 198 ölçülmüştü. Fark açıklanmadı (olasılıkla checkout'ta izlenmeyen/yok sayılan dosyalar veya farklı tarama sınırları). [DOĞRULANMADI]

## 3. Hedeflerle karşılaştırma

| Hedef | Durum |
|---|---|
| Sıcak başlangıçta ≥%50 azalma | Soğuk build'e göre zaten %98 (OJ 385 s → 8 s, MCP 55 s → 1 s); bu kazanç rc1'deki içerik önbelleğinden geliyor, bu programda yeni değil. |
| Tek dosya değişikliğinde indeksleme işinde ≥%80 azalma | **Gömme işi** açısından karşılanıyor: 7 176 parçadan 1'i yeniden gömülüyor (%99,99 azalma). **Ayrıştırma işi** açısından karşılanmıyor: her yenileme bütün depoyu yeniden ayrıştırıyor (OJ ≈8 s). |
| Başarılı yenilemeden sonra bayat kanıt yok | Karşılanıyor (senaryo 6). |
| Güvenlik gerilemesi yok | Değişiklik yapılmadı; kapsam kuralları her taramada uygulanıyor. |

## 4. Karar ve gerekçe

**Yeni bir artımlı indeksleme alt sistemi (dosya parmak izi, kalıcı vektör indeksi, şema sürümlemesi) uygulanmadı.**

1. Pahalı kısım (gömme) zaten artımlı. Geriye kalan 1–10 s'lik ayrıştırma maliyeti, ajanın tek bir LLM turundan (≈5–30 s) daha küçük.
2. Asıl operasyonel sorun **ilk soğuk build** (OJ'de 6–7 dk). Bunu dosya parmak izleri çözmez; yalnızca önceden ısıtma (ör. kurulumdan sonra bir kez `refresh_semantic_index`) veya daha hızlı/daha büyük bir gömme sunucusu çözer.
3. Ürün değeri sonraki aşamalarda sınırlı çıktığı için (bkz. `STAGE33_FINAL_BENCHMARK_TR.md`), yeni bir eşzamanlılık ve bozulma yüzeyi eklemenin gerekçesi zayıf.

## 5. Önerilen küçük iyileştirmeler (uygulanmadı)

| Öneri | Beklenen etki | Risk |
|---|---|---|
| Dosya (yol, boyut, mtime, içerik hash) → doküman listesi önbelleği; değişmeyen dosyaları ayrıştırmamak | Yenileme OJ'de 8 s → muhtemelen 1–3 s [TAHMİN] | Bayat ayrıştırma riski; hash zorunlu |
| Bozuk önbellek dosyasını karantinaya alıp (yeniden adlandırıp) boş önbellekle devam etmek | Kendiliğinden iyileşme | rc1'de bilinçli olarak "açık hata" seçilmişti; kullanıcı verisi kaybı yok ama sessiz soğuk build (dakikalar) |
| Kullanılmayan önbellek girdilerini budamak | Önbellek dosyası büyümesini sınırlar | Düşük |
| Kurulum sonrası önceden ısıtma komutu belgelemek | İlk çağrıdaki dakikalık gecikmeyi kaldırır | Yok |

Model değişikliği senaryosu ayrıca çalıştırılmadı: yalnızca bir gömme modeli kurulu. Kod okumasına göre model kimliği önbellek anahtarının parçası olduğu için yanlış vektör kullanılmaz; yenileme sırasında model değişirse `EmbeddingError` atılıyor. [DOĞRULANMADI: çalıştırılarak]
