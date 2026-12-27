# Yerel model doğrulaması (Aşama 32.0–32.1)

Tarih: 2026-12-27. Ham sonuçlar `benchmarks/results/stage32/`:

| Dosya | İçerik |
|---|---|
| `local-full-20261227.jsonl` | A/B/C, 81 çalıştırma |
| `local-groupD-20261227.jsonl` | D, 27 çalıştırma |
| `local-pilot*.jsonl` | İki pilot |

Driver: `benchmarks/run_local_model_validation.py`.

**Özet:** Küçük bir yerel modelde (qwen3.5:4b) toolkit belirgin fayda sağladı:
- Kanıt recall'u 0,02'den 0,35'e çıktı.
- Prompt tokenları ≈%70 azaldı.
- Bağlam taşması kaynaklı başarısızlıklar ortadan kalktı.

Mutlak kalite ise hâlâ düşük. Native temel zayıf; bu sonuç frontier modellere genellenemez. Claude Code'da (Sonnet) fayda ölçülmemişti.

## 1. Düzen

**Ajan:**
- OpenJarvis `jarvis ask`, orchestrator ajanı, `qwen3.5:4b` (Ollama).
- temperature 0, `num_ctx` 16384, en fazla 2048 çıktı tokenı, 10 tur, zaman aşımı 300 s.
- Persona, hafıza ve skills kapalı. OpenJarvis'in varsayılan döngü koruması açık.

**Gruplar:**

| Grup | Araçlar |
|---|---|
| A | Native: `file_read`, `shell_exec` |
| B | A + toolkit: `search_code`, `extract_source`, `semantic_search`, `get_task_context` |
| C | Yalnızca toolkit (B'deki 4 araç) |
| D (32.1) | A + yalnızca `get_task_context` |

OpenJarvis'te grep veya glob aracı yok; native taraftaki en güçlü seçenek `shell_exec` üzerinden `grep`/`find` kullanmak.

**Görevler ve tekrar:**
- 9 OpenJarvis geliştirme görevi (dev 7 + supplement 2) × 3 tekrar.
- Grup sırası görev ve tekrara göre döndürüldü (ABC, BCA, CAB).
- Toolkit, üründeki varsayılan konfigürasyonla (A0) çalıştı. Aşama 31'in deneysel seçenekleri kullanılmadı.

**İzolasyon:**
- Her çalıştırmada geçici bir OpenJarvis home kullanıldı; telemetri ve izler ayrı tutuldu.
- MCP sunucusunda `include_tools` gruba eşitlendi. Gerçek araç listesi, OpenJarvis'in kendi yükleyicileriyle (probe) her çalıştırmada doğrulandı.
- Ajan, OpenJarvis'in sabitlenmiş commit'inin (`70643a08`) scratch'teki `git archive` kopyasında çalıştı.
- Gerçek checkout'un kaynakları 108 çalıştırmanın hepsinde değişmeden kaldı.
- Not: Driver `PYTHONPATH=src` ile başlatıldığı için OpenJarvis kodu da kopyanın `src/` dizininden yüklendi. Aynı commit olduğu için kod özdeş.

**Puanlama:** Claude Code A/B'deki kesin atıf puanlayıcısının aynısı kullanıldı (`path:start-end` atıfı ±3 satır içinde kanıt aralığıyla örtüşmeli). Ek olarak esnek bir ikincil puanlayıcı var: dosya yolundan ayrı yazılmış "lines a-b" atıflarını, cevapta ondan önce geçen son `.py` dosyasına bağlıyor. Başarısız çalıştırmalar 0 sayıldı.

## 2. Sonuçlar

Grup başına 27 çalıştırma:

| Ölçüt | A native | B native+toolkit | C toolkit | D native+`get_task_context` |
|---|---|---|---|---|
| Kanıt recall'u, kesin | 0,023 | 0,215 | 0,094 | 0,231 |
| Kanıt recall'u, esnek | 0,023 | **0,349** | 0,284 | 0,326 |
| Gerekli sembol adı | 0,272 | 0,519 | 0,519 | 0,444 |
| Başarısız çalıştırma | 4 (Ollama 400: bağlam taşması) | 0 | 0 | 0 |
| 10 tur sınırına ulaşan | 12 | 0 | 0 | 1 |
| Prompt tokenı / çalıştırma (medyan) | 19 806 | 5 870 | 6 625 | **4 621** |
| İlk tur prompt tokenı (medyan) | 724 | 1 717 | 1 449 | 1 051 |
| Çıktı tokenı (medyan) | 630 | 569 | 556 | — |
| Süre (medyan) | 15,8 s | 23,4 s | 21,1 s | 20,9 s |

Token değerleri Ollama'nın raporladığı ve OpenJarvis telemetrisinin kaydettiği gerçek qwen tokenizer sayımlarıdır, tahmin değildir.

**Araç kullanımı:**

| Grup | Çağrılar |
|---|---|
| A | `shell_exec` 161, `file_read` 25 |
| B | `get_task_context` 27, `search_code` 1. Native araçlara hiç dönmedi. |
| C | `semantic_search` 15, `extract_source` 19, `get_task_context` 14 |
| D | `get_task_context` 27, `file_read` 17 |

**Görev bazında (esnek, 3 tekrarın ortalaması):**

| Görev | A | B | C | D |
|---|---|---|---|---|
| scheduled_prompt_runs | 0,00 | 0,33 | 0,33 | 0,33 |
| session_history_cleanup | 0,00 | 0,00 | 0,00 | 0,00 |
| config_file_precedence | 0,00 | 1,00 | 0,60 | 0,60 |
| http_redirect_ssrf | 0,21 | 0,25 | 0,46 | 0,50 |
| prompt_tokens_telemetry | 0,00 | 0,17 | 0,00 | 0,33 |
| loop_guard_check | 0,00 | 0,67 | 0,67 | 0,67 |
| executor_empty_retry | 0,00 | 0,50 | 0,50 | 0,50 |
| mcp_tool_loading | 0,00 | 0,00 | 0,00 | 0,00 |
| ollama_retry_without_tools | 0,00 | 0,22 | 0,00 | 0,00 |

**Eşleştirilmiş karşılaştırma** (9 görev; kazanç / kayıp / beraberlik):

| Karşılaştırma | Sonuç | İşaret testi (iki yönlü) |
|---|---|---|
| B – A | 7 / 0 / 2 | p ≈ 0,016 |
| C – A | 5 / 0 / 4 | p ≈ 0,063 |
| D – A | 6 / 0 / 3 | p ≈ 0,031 |
| B – C | 3 / 1 / 5 | — |
| D – B | 2 / 2 / 5 | — |

Temperature 0 olduğu için tekrarlar arası değişkenlik küçük: görev başına ortalama aralık A ve C'de 0,01, B'de 0,04.

## 3. Yorum

- **Native grupta (A) başarısızlığın nedeni.** Küçük model `shell_exec` ile `grep`/`cat` zinciri kuruyor, büyük çıktılarla bağlamı dolduruyor ve tur sınırına dayanıyor. 4 çalıştırma bağlam taşmasıyla düşüyor. Cevaplar çoğunlukla dosya yolu ve satır vermiyor. Sembol adlarını kısmen buluyor (0,27).
- **Toolkit gruplarında (B, C, D).** Model tek bir `get_task_context` çağrısıyla yaklaşık 10k karakterlik sınırlı bir bağlam alıp 2 turda cevaplıyor. Kalitedeki fark, araç döngüsünü yönetme yükünün ortadan kalkmasından geliyor.
- **Mutlak kalite düşük.** En iyi grup bile kanıtların yalnızca üçte birini doğru atıfla veriyor. İki görevde (cross-module MCP yükleme, oturum geçmişi) hiçbir grup başarılı değil. Bu sonuç, bağlam motorunun held-out'ta ölçülen ≈0,5–0,7 kapsamıyla tutarlı.
- **Temelin gücü.** Bu bir "native araçlar zayıf, toolkit güçlü" karşılaştırmasıdır. OpenJarvis'te grep veya glob aracı olsaydı fark muhtemelen küçülürdü; bu ölçülmedi. Temel bilerek zayıflatılmadı: OpenJarvis'in sunduğu dosya okuma ve kabuk araçları olduğu gibi kullanıldı.
- **Kapsam ve genelleme.** Sonuç tek model, tek depo ve 9 geliştirme görevinden geliyor. Görevler toolkit'in geliştirildiği setten alındı ve aynı yazar tarafından yazıldı. Sonuç güçlü bir sinyaldir, genel bir kanıt değildir.

## 4. Aşama 32.1 — Şema ve maruziyet

İlk tur prompt tokenları, aynı soru için yalnızca araç şemalarıyla farklılaşıyor (ölçülen değerler):

| Bileşen | Token | Hesap |
|---|---|---|
| Temel istem + soru | ≈456 | A − native şemaları |
| Native şemaları (`file_read`, `shell_exec`) | ≈268 | B − C |
| 4 toolkit aracı | ≈993 | B − A |
| Yalnızca `get_task_context` | ≈327 | D − A |

**Sonuç:**
- D, B ile aynı kaliteyi (0,33'e 0,35; 2/2/5) çalıştırma başına %21 daha az prompt tokenıyla veriyor.
- Küçük modeller için önerilen maruziyet: native araçlar + `get_task_context`. Bu, `DEVTOOLKIT_TOOLS` ile zaten yapılandırılabiliyor; kod değişikliği gerekmiyor.
- Araç açıklamalarında değişiklik yapılmadı. Bütün gruplarda açıklamalar aynı ve yönlendirme içermiyor.
