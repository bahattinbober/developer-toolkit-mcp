# Bağlam motoru kalite kapısı (Aşama 31.9)

Tarih: 2026-12-27. Dal: `optimization/phase-31`.

**Karar: kapı GEÇİLMEDİ.**

Seçilen konfigürasyon A2, final held-out setinde 12k karakter bütçede kanıt öğesi recall'unda **0,704** aldı. Ön kayıtlı hedef 0,85'ti. Özgün motora göre iyileşme gerçek ve büyük (**+0,176**), ama hedefe ulaşmıyor.

## 1. Ön kayıt

- Protokol, metrikler ve eşikler sonuçlardan önce yazıldı: `benchmarks/results/stage31-protocol-20261227.md`, commit `7d29331`.
- Final held-out set, hiçbir yöntem üzerinde çalıştırılmadan donduruldu: commit `cd90daa`, sha256 `0f11abbb…eeb9`, testle zorlanıyor.
- Seçim kaydı held-out çalıştırılmadan önce protokole eklendi: commit `18e688b`.
- Held-out yalnızca bir kez çalıştırıldı: commit `79bd231`. Bu sonuca göre hiçbir şey değiştirilmedi.

**Birincil metrik:** gerekli kanıt aralıklarından, boş olmayan satırlarının en az %50'si pakette bulunanların oranı. Görevler üzerinden ortalaması alınır. Bütçe karakter cinsindendir; token sayıları `karakter/4` ile kaba tahmindir, tokenizer ölçümü değildir.

## 2. Final held-out sonuçları

18 görev (MCP Python SDK 8, OpenJarvis 5, Celery 5), 12 000 karakter bütçe:

| Konfigürasyon | Birincil (ort.) | Medyan | p10 | Herhangi örtüşme | Satır kapsamı | Yoğunluk | Sembol kapsamı | R@10 | MRR | Çıktı (kar.) | ~token | p95 gecikme |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Lexical (literal arama) | 0,380 | 0,33 | 0,0 | 0,380 | 0,370 | 0,059 | 0,435 | 0,380 | 0,303 | 14 218 | ~3 555 | 2,76 s |
| BM25 | 0,602 | 0,58 | 0,0 | 0,685 | 0,656 | 0,107 | 0,732 | 0,648 | 0,449 | 14 229 | ~3 557 | 0,03 s |
| Semantik (A0, özgün motor) | 0,528 | 0,50 | 0,0 | 0,602 | 0,555 | 0,091 | 0,704 | 0,667 | 0,452 | 14 206 | ~3 552 | 0,17 s |
| RRF semantik+BM25 | 0,648 | 0,75 | 0,0 | 0,704 | 0,671 | 0,110 | 0,759 | 0,769 | 0,520 | 14 265 | ~3 566 | 0,16 s |
| **A2 (seçilen)** | **0,704** | **0,83** | **0,5** | 0,750 | 0,743 | 0,121 | 0,815 | 0,750 | 0,522 | 14 506 | ~3 627 | 0,17 s |

**Bütçe eğrisi (birincil metrik):**

| Konfigürasyon | 4k | 8k | 12k | 24k |
|---|---|---|---|---|
| A0 semantik | 0,306 | 0,444 | 0,528 | 0,713 |
| A0 RRF | 0,444 | 0,546 | 0,648 | 0,713 |
| A2 | 0,398 | 0,593 | 0,704 | 0,750 |

**Depo bazında (12k):**

| Depo | Görev | A0 semantik | A0 RRF | A0 BM25 | A2 |
|---|---|---|---|---|---|
| MCP SDK (yeni korpus) | 8 | 0,563 | 0,646 | 0,583 | **0,896** |
| Celery | 5 | 0,500 | **0,700** | 0,533 | 0,600 |
| OpenJarvis | 5 | 0,500 | 0,600 | **0,700** | 0,500 |

**Kategori bazında (12k, A0 semantik → A2):**

| Kategori | Görev | A0 semantik | A2 |
|---|---|---|---|
| configuration_runtime | 2 | 0,42 | 0,75 |
| cross_module_trace | 3 | 0,56 | 0,89 |
| error_handling_security | 4 | 0,63 | 0,63 |
| exact_symbol_lookup | 2 | 1,00 | 1,00 |
| large_function | 3 | 0,33 | 0,67 |
| natural_language_discovery | 3 | 0,17 | 0,33 |
| similar_implementations | 1 | 1,00 | 1,00 |

Hata sayısı ve boş paket sayısı bütün yöntemlerde 0. Hard-negative karakter oranı 0.

## 3. Eşik kontrolü

| Eşik (ön kayıtlı) | Sonuç | Durum |
|---|---|---|
| Held-out 12k birincil ≥ 0,85 | 0,704 | ✗ |
| Doğrulamada özgün motora göre ≥ +0,10 | +0,131 (held-out'ta +0,176) | ✓ |
| Doğrulamada hiçbir kategoride > 0,20 düşüş olmaması | En büyük düşüş −0,133 | ✓ |
| Yoğunluk ≥ 0,75 × özgün motor | 0,052 / 0,040 (held-out'ta 0,121 / 0,091) | ✓ |
| p95 sorgu gecikmesi ≤ 2 s (sıcak indeks) | 0,17 s | ✓ |
| Testler | 1586 geçti, ruff temiz | ✓ |

## 4. Yorum

- **İyileşme gerçek ama hedefe yetmiyor.** A2, held-out'ta özgün motoru +0,176, en güçlü klasik temel olan RRF'yi +0,056 geçiyor. Bu fark tek bir depoya bağlı: MCP SDK'da +0,25. Celery ve OpenJarvis'te A2, RRF'nin veya BM25'in **altında** kalıyor. n=18 ile depo bazındaki farklar küçük örneklem gürültüsünün içindedir.
- **Kapsam için daha çok bütçe gerekiyor.** 12k karakter yaklaşık 3,6k tahmini token eder. 24k'da bile en iyi değer 0,75; görevlerin dörtte biri ilgili kanıtı paketlemiyor.
- **Kullanılan setler.** Held-out set, toolkit'i geliştiren ajan tarafından yazıldı. Görevler kaynak okunarak oluşturuldu ve hiçbir yöntem üzerinde denenmedi; buna rağmen bağımsız veya kör değil.
- **A2 kalıcı karar olarak önerilmiyor.** Tutarlı bir üstünlük görülmüyor (OpenJarvis'te 0,50, Celery'de RRF'nin altında). İndeks maliyeti de yükseliyor; bkz. `PERFORMANCE_AND_REGRESSION_REPORT_TR.md`.
