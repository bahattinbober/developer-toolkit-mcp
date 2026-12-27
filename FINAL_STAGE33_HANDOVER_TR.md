# Aşama 33–34 — Kapsamlı devir raporu

Tarih: 2026-12-27.

| | |
|---|---|
| Dal | `optimization/phase-33-product-validation` (taban `51755d4`) |
| Push / merge / tag / yayın | Yok |
| Proje | Developer Intelligence Toolkit: büyük Python depolarında ilgili kodu bulup okumaya yardım eden, yerel çalışan MCP sunucusu |

Etiketler:
- **[ÖLÇÜLDÜ]**: bu programda çalıştırılıp kaydedildi.
- **[KAYIT]**: önceki aşamaların kayıtlı sonucu.
- **[TAHMİN]**: hesaplama veya öngörü.
- **[HİPOTEZ]**: test edilmedi.
- **[DOĞRULANMADI]**: iddia var ama doğrulanmadı.

---

## 1. Yönetici özeti

1. **Soru.** Toolkit, küçük/orta yerel LLM'ler ve MCP ajanları için güçlü, gerçekçi alternatiflere karşı faydalı ve rekabetçi bir yerel kod zekâsı sistemi olabilir mi?
2. **Cevap [ÖLÇÜLDÜ]:** **Dar bir kullanım için evet, genel olarak hayır.**
   - Yerel 4B modelle, güçlü native araçlara (list_dir, glob, regex grep, satır aralıklı okuma) bir bağlam aracı eklemek, 30 görevlik dondurulmuş held-out'ta medyan işlenen tokenı **%83** düşürdü (36,1k → 6,0k).
   - Doğruluk vekili düşmedi, yükseldi: H − B = +0,197, GA [+0,078, +0,328], p = 0,013.
   - Halüsinasyon vekilleri artmadı.
3. **Ama:**
   - Retrieval kalitesi ön kayıtlı hedefin altında: 12k'da en iyi 0,572 < 0,75.
   - Kazanç, bugünkü ürün varsayılanıyla (A0) anlamlı değil (+0,042). RRF sıralaması gerekiyor; bu henüz varsayılan değil.
   - Yerel LLM sorgu genişletmesinin, LLM'siz RRF'ye göre ek değeri kanıtlanmadı.
   - Güçlü temel B, görevlerin 17/30'unda 10 tur sınırına dayandı. Kazancın bir kısmı küçük model ve kısa tur bütçesi koşuluna bağlı olabilir.
4. **Karar (ön kayıtlı kural):** **B — dar, uzmanlaşmış ürün.** Yerel küçük modelli MCP ajanları için düşük tokenlı kod soru-cevap bağlamı. Ayrıntı: `FINAL_PRODUCT_DECISION_STAGE33_TR.md`.
5. **Üretim kodu bu programda değişmedi** (`git diff 51755d4..HEAD -- src scripts` boş). Bütün yeni kod deney altyapısı (`benchmarks/stage33_*.py`) ve testlerden ibaret.

## 2. Önceki durum [KAYIT]

- **v1.0.0rc1** (`release/v1.0-completion`): 12 MCP aracı. Claude Code A/B'de toolkit eklemek token tasarrufu sağlamadı (girdi tokenı 1,27×).
- **Aşama 31–32** (`optimization/phase-31`): held-out kapısı başarısız (A2 0,704 < 0,85). Yerel modelde toolkit, OpenJarvis'in native `file_read`/`shell_exec` araçlarından iyiydi (esnek recall 0,35 vs 0,02). Ancak o native temel zayıftı. Aşama 33 bu zayıflığı gidermek için güçlü bir native temel (B) kurdu.

## 3. Ortam [ÖLÇÜLDÜ]

- **Makine:** WSL2 Ubuntu 24.04, 16 çekirdek, 7 GiB RAM.
- **Ollama 0.40.26** Windows tarafında (`127.0.0.1:11434`), modeller tamamen VRAM'de.
  - Modeller: `qwen3.5:4b` (ajan ve sorgu genişletme), `qwen3:4b` (hakem), `nomic-embed-text` (gömme).
  - 7–14B model kurulu değil; indirme yapılmadı.
- **Kurulu olmayanlar:** rg, ctags, aider.
- **Korpuslar** (salt okunur):

| Korpus | Yol | Commit |
|---|---|---|
| OpenJarvis | `~/AI/corpora/openjarvis-70643a08` (yerel pinli klon) | `70643a08` |
| Celery | `~/AI/celery` | `3f4d8d79` (v5.6.3) |
| MCP Python SDK | `~/AI/corpora/mcp-python-sdk-1.30.0` | `d4b987a4` |

- **Gömme önbelleği:** `~/.cache/developer-toolkit/stage33-experiments.sqlite3`. Kullanıcının varsayılan önbelleğinin salt-okunur yedeğinden tohumlandı; varsayılan önbelleğe yazılmadı.

## 4. Commit'ler

| Commit | İçerik |
|---|---|
| `9c95cc5` | 33.0 denetim, donmuş 60 görev, harness, puanlama |
| `0eeb1a9` | 33.4–33.6 döngüleri, H adayı, indeksleme ölçümleri, 33.9 ön kaydı. **Not:** korpus kayması yüzünden 3 veri seti testi başarısızken commit edildi (bkz. §12) |
| `c8f2fe5` | Kök yolları `repo_root()` üzerinden; pinli OpenJarvis klonu; ön kayıt eki |
| `0b7461b` | Güvenli duraklatma kontrol noktası |
| `aa9772e` | Held-out sonuçları, raporlar, karar |
| Son commit | Bu devir raporu ve ilerleme güncellemesi |

## 5. Faz durumu

| Faz | Durum | Rapor |
|---|---|---|
| 33.0 Denetim | Tamamlandı | `STAGE33_REPOSITORY_AUDIT_TR.md` |
| 33.1 Veri setleri | Tamamlandı (60 görev, donduruldu) | `STAGE33_DATASET_PROTOCOL_TR.md` |
| 33.2 Rekabetçi temeller | Tamamlandı. A tarihsel; B–H ve X ölçüldü | `STAGE33_COMPETITIVE_BASELINES_TR.md` |
| 33.3 Yerel model harness'ı | Tamamlandı | (aynı rapor, §1) |
| 33.4 Retrieval optimizasyonu | 3/3 döngü | `STAGE33_RETRIEVAL_OPTIMIZATION_TR.md` |
| 33.5 Uyarlamalı motor | Tamamlandı, reddedildi | `STAGE33_ADAPTIVE_CONTEXT_ENGINE_TR.md` |
| 33.6 İndeksleme | Fizibilite + ölçüm; yeni alt sistem yazılmadı | `STAGE33_INDEXING_REPORT_TR.md` |
| 33.7 Cevap kalitesi | Tamamlandı (vekil + ikincil hakem) | `STAGE33_ANSWER_QUALITY_TR.md` |
| 33.8 Güvenlik/regresyon | Tamamlandı | `STAGE33_SECURITY_AND_REGRESSION_TR.md` |
| 33.9 Final held-out | Tamamlandı (ön kayıtlı, bir kez) | `STAGE33_FINAL_BENCHMARK_TR.md` |
| 34.0 Karar | Tamamlandı: B | `FINAL_PRODUCT_DECISION_STAGE33_TR.md` |
| Atlanan | Yayın işlemleri (push, tag, release): onay gerekir. Model genişletme: indirme onayı gerekir. Üretim kodu değişikliği (RRF varsayılanı): onay bekliyor. | — |

## 6. Veri setleri [ÖLÇÜLDÜ]

- **60 görev**, 3 depo × 10 kategori: `exact_symbol_lookup`, `natural_language_discovery`, `cross_module_trace`, `configuration_runtime`, `error_handling_security`, `large_function`, `bug_localization`, `change_impact`, `ambiguous_terminology`, `multi_evidence`.

| Split | Görev | Not |
|---|---|---|
| Dev | 20 | |
| Val | 10 | |
| Held-out | 30 | Kategori başına 3, depo başına 10; 13 çok dosyalı görev; 28 görevde zor negatif |

- Görevleri, yalnızca pinli korpusu okuyan izole LLM alt ajanları anchor tabanlı spesifikasyonlarla yazdı. Geliştirici ajan held-out metnini okumadı.
- Split'ler arasında id, sorgu ve gerekli sembol çakışması yok. Held-out'un önceki benchmark'larla sembol çakışması yok. `src/` içine sızıntı yok. Bunların hepsi testlerle korunuyor.
- Held-out sha256 `9c7c841b6970ed0f25d7637185d3affdb829e8e508148984a35b93f20d625715` (`benchmarks/grounded_tasks_manifest_stage33.json`).
- Sınırlama: Gerçek issue'lardan türetilmiş görev yok (yerelde issue kaydı yok). Yazarlar bağımsız değil.

## 7. Harness ve koşullar

- **Harness:** `benchmarks/stage33_agent.py`. Tek ajan döngüsü, Ollama `/api/chat` + araçlar.
  - `think=false`, temperature 0, seed 0.
  - `num_ctx` 16 384, `num_predict` 2 048.
  - 10 tur + zorunlu son tur, 300 s.
  - Araç çıktısı ≤ 12 000 karakter.
  - Koşul sırası görev ve tekrar başına döndürülüyor.
  - Bağlam taşması tespit ediliyor (prompt ≥ `num_ctx` − 64).
  - Araç içi LLM çağrıları sayılıp toplam tokena ekleniyor.
- **Koşullar:**

| Koşul | Araçlar |
|---|---|
| B | native: list_dir, glob, grep (regex), read_file (satır aralığı) |
| C | B + BM25 |
| D | B + repo_map |
| E | B + RRF |
| F | B + A0 (ürün varsayılanı) |
| G | B + A2 |
| H | B + RRF ve yerel LLM sorgu genişletme |
| X | yalnız A0 |

- **Puanlama** (`stage33_scoring.py`): iddia anahtar kelime grupları, esnek/katı kanıt, uydurma yol/tanımlayıcı/atıf, kaçınma.
- **Analiz** (`stage33_analyze.py`): görev birimli eşleşik testler. İşaret testi, 10 000 örneklemli bootstrap GA ve Cohen d_z.
- **Hakem** (`stage33_judge.py`): `qwen3:4b`, kör, rastgele sırada.

## 8. Sonuçlar

### 8.1 Çevrimdışı retrieval, held-out 12k [ÖLÇÜLDÜ]

| BM25 | A0 | A2 | RRF | AD_rrf | H |
|---|---|---|---|---|---|
| 0,458 | 0,506 | 0,442 | **0,572** | 0,453 | 0,564 |

- H − RRF: 8k'da +0,075 (p = 0,016), 12k'da −0,008, 24k'da −0,067.
- Dev → val → held-out tutarlılığı:
  - RRF > A0 her üç sette de tutarlı.
  - H'nin val üstünlüğü 12k'da held-out'a taşınmadı.

### 8.2 Ajan, held-out [ÖLÇÜLDÜ]

| | B | D | E | F | H | X |
|---|---|---|---|---|---|---|
| İddia kapsamı | 0,631 | 0,489 | 0,775 | 0,672 | **0,828** | 0,631 |
| Tüm iddialar | 0,433 | 0,300 | 0,533 | 0,433 | **0,600** | 0,433 |
| Medyan token | 36 122 | 41 434 | 5 937 | 6 142 | 5 994 | 5 211 |
| p90 token | 94 209 | 95 711 | 60 228 | 74 310 | 50 633 | 53 435 |
| Uydurma vekili | 0,13 | 0,13 | 0,07 | 0,13 | 0,10 | 0,10 |
| Kaçınma | 0,20 | 0,03 | 0,03 | 0,10 | 0,03 | 0,03 |

- Eşleşik farklar (B'ye göre):
  - H +0,197 [+0,078, +0,328]
  - E +0,144 [+0,036, +0,267]
  - F +0,042 (anlamlı değil)
  - D −0,142
- H − E: +0,053 [0, +0,114], p = 0,22.
- Tekrarlar: B, F ve H'nin iki tekrarı 30 görevin 30'unda aynı puanı verdi (belirlenimci).

### 8.3 Cevap kalitesi, hakem [ÖLÇÜLDÜ, ikincil]

- Desteklenen iddia oranı: B 0,806, F 0,872, H 0,914.
- Çelişkili görev oranı: 0,167, 0,200, 0,133.
- H − B = +0,108, GA [−0,008, +0,242].
- Vekil ile hakem arasında görev düzeyinde r = 0,67.

### 8.4 Dev seti [ÖLÇÜLDÜ]

Aynı yönde, n = 20, GA'lar sıfırı kapsıyor. H en yüksek iddia kapsamını verdi (0,858; B 0,717).

### 8.5 Optimizasyon döngüleri [ÖLÇÜLDÜ]

1. **Paketleme genişliği:** reddedildi. Dev'deki +0,02 kazanç val'de −0,05'e döndü.
2. **Kök kırpma, tanımlayıcı ve pencere füzyonu:** reddedildi (etkisiz veya zararlı).
3. **Yerel LLM sorgu genişletme:** tutuldu. Sorgu başına yaklaşık 176 token, val 12k 0,650. Held-out'ta RRF ile eşit.
4. **Uyarlamalı motor (33.5):** belirleyici, model çağrısı yok. Dev nötr, val +0,04; reddedildi.

### 8.6 İndeksleme [ÖLÇÜLDÜ]

- **Soğuk build:** MCP SDK 54,6 s; OpenJarvis yaklaşık 6–7 dk [KAYIT].
- **Sıcak başlangıç / değişmemiş depoda yenileme:** MCP SDK yaklaşık 1 s, OpenJarvis yaklaşık 8 s.
- **Tek dosya değişikliği:** yalnızca 1 yeni gömme.
- Silinen sembol yenilemeden sonra dönmüyor.
- Eşzamanlı aramada 0 hata.
- Bozuk vektör kurtarılıyor; bozuk önbellek dosyası açık hata veriyor.
- Yeni alt sistem yazılmadı: gömme işi zaten artımlı. Asıl sorun ilk soğuk build.

### 8.7 Güvenlik ve regresyon [ÖLÇÜLDÜ]

- 1620 test, ruff temiz, MCP stdio doğrulaması 80/80 (büyük çalışma alanı dahil).
- Üretim kodunda değişiklik yok.
- Native araçlar `open_workspace_file` kullanıyor; gizli, hassas ve sembolik bağlantılı yollar reddediliyor.

## 9. Ön kayıtlı kapılar

| Kapı | Sonuç |
|---|---|
| Kalite (12k ≥ 0,75) | **Karşılanmadı** (0,564) |
| Eşdeğersizlik (GA alt sınırı ≥ −0,05) | Karşılandı (+0,078) |
| Halüsinasyon (≤ B + 0,05) | Karşılandı |
| Verimlilik | Karşılandı (−%83 token; +0,197 doğruluk) |
| Operasyonel | Karşılandı |

Karar kuralına göre sonuç **B**.

## 10. Token, doğruluk, halüsinasyon ve indeksleme sonuçları (kısa)

- **Token:** Bağlam aracı, güçlü native gezinmeye göre medyan tokenı yaklaşık 6 kat düşürüyor. Bu, araç içi LLM maliyeti dahil hesaplandı; tüketim ajandan toolkit'e kaydırılmadı (H'nin araç içi maliyeti medyan 140 token).
- **Doğruluk:**
  - Vekil metrikte anlamlı artış var (H, E).
  - Hakemde aynı yön, ama sınırda.
  - Mutlak düzey orta: H'de görevlerin %60'ında bütün iddialar karşılanıyor.
- **Halüsinasyon:** Artış yok. Vekil gürültülü.
- **İndeksleme:** Artımlı gömme çalışıyor. Soğuk build dakikalar sürüyor; önceden ısıtma önerilir.

## 11. Olumsuz bulgular (eksiksiz)

1. Kalite kapısı (0,75) üç döngüye rağmen karşılanmadı. Kanıtın yaklaşık %43'ü 12k pakete girmiyor.
2. Ürün varsayılanı A0, güçlü native temelden anlamlı derecede iyi değil.
3. A2 (Aşama 31'in en iyisi) bu held-out'ta en kötülerden (0,442).
4. Depo haritası (Aider tarzı) zararlı: doğruluk −0,142, token +%15.
5. Uyarlamalı çok adımlı motor fayda sağlamadı.
6. Sorgu genişletmenin RRF'ye göre ek değeri held-out'ta kanıtlanmadı. Val'deki 12k kazancı taşınmadı.
7. 10 tur sınırı B'yi muhtemelen dezavantajlı bıraktı (17/30 zorunlu son tur). Kazancın bir kısmı bu sınıra bağlı olabilir. **[HİPOTEZ]**
8. Aşama 32'de Claude Code ile tasarruf yoktu [KAYIT]. Bu sonuç büyük, yetenekli ajanlara genellenemez.
9. Tekrarlar tamamen belirlenimci olduğu için tekrar varyansı ölçülemedi.

## 12. Olaylar ve sapmalar

1. **Korpus kayması.** Sahibin `~/AI/OpenJarvis` checkout'u 16:13'te `feature/desktop-voice-assistant` dalına geçti (`voice-assistant/` altında 50 yeni dosya). Biz değiştirmedik.
   - Veri seti testleri kaymayı yakaladı. `0eeb1a9` bu 3 başarısız testle commit edildi (hata; zincirde `pytest | tail` çıkış kodunu gizledi).
   - `c8f2fe5`'te pinli yerel klona geçildi.
   - Etkisi: 16:38–17:20 arası dev/val çalıştırmaları ek dosyaları gördü (yalnızca distraktör). Held-out etkilenmedi.
2. **Güvenli duraklatma** (17:30–21:11, sahibin isteğiyle). Süreçler SIGTERM ile durduruldu ve modeller boşaltıldı.
   - İlk held-out çevrimdışı çalıştırması çıktı yazmadan kesildi; logu okunmadı.
   - Yeniden başlatılan çalıştırma ön kayıtlı tek çalıştırmadır.
3. **Scratch gömme önbelleği** yeniden başlatmada silindi. Kalıcı bir yola taşındı.
4. **Kararsız test:** 10 tam test çalıştırmasının birinde 1 test başarısız oldu; hangisi olduğu kaydedilmedi ve 9 tekrarda yeniden üretilemedi. **[DOĞRULANMADI]**
5. **GPU paylaşımı:** dev aşamasında eşzamanlı işler süre ölçümlerini bozdu (H dev 53 s medyan). Duraklatmadan sonra işler sıralı zincirle çalıştırıldı.

## 13. Dosya dizini

| Tür | Dosyalar |
|---|---|
| Raporlar | `STAGE33_PROGRESS_TR.md`, `STAGE33_RESUME_TR.md`, `STAGE33_REPOSITORY_AUDIT_TR.md`, `STAGE33_DATASET_PROTOCOL_TR.md`, `STAGE33_COMPETITIVE_BASELINES_TR.md`, `STAGE33_RETRIEVAL_OPTIMIZATION_TR.md`, `STAGE33_ADAPTIVE_CONTEXT_ENGINE_TR.md`, `STAGE33_INDEXING_REPORT_TR.md`, `STAGE33_ANSWER_QUALITY_TR.md`, `STAGE33_SECURITY_AND_REGRESSION_TR.md`, `STAGE33_FINAL_BENCHMARK_TR.md`, `FINAL_PRODUCT_DECISION_STAGE33_TR.md`, bu dosya |
| Kod | `benchmarks/stage33_tasks.py` (korpuslar, doğrulayıcı), `stage33_lab.py`, `stage33_retrieval.py`, `stage33_offline.py`, `stage33_agent.py`, `stage33_scoring.py`, `stage33_analyze.py`, `stage33_judge.py`, `stage33_indexing.py`; `benchmarks/grounded_tasks.py` (kategoriler eklendi) |
| Testler | `tests/test_stage33_datasets.py`, `tests/test_stage33_harness.py` |
| Veri | `benchmarks/grounded_tasks_stage33_{development,validation,holdout}.json`, `benchmarks/grounded_tasks_manifest_stage33.json`, `benchmarks/stage33_specs/` |
| Sonuçlar | `benchmarks/results/stage33/`: `checkpoint.json`, `final-protocol-preregistration.md`, `offline-*.json`, `agent-*.jsonl`, `agent-*-summary-*.json`, `judge-holdout-*.jsonl`, `indexing-*.json`, `mcp-validation-*.json`, `rewrite-cache.jsonl` |

## 14. Yeniden üretim

```bash
cd ~/AI/developer-toolkit-mcp
C=~/.cache/developer-toolkit/stage33-experiments.sqlite3
uv run ruff check src tests benchmarks scripts && uv run python -m pytest -q

# çevrimdışı (dev)
PYTHONPATH=src:benchmarks uv run python benchmarks/stage33_offline.py \
  --tasks benchmarks/grounded_tasks_stage33_development.json --configs A0,rrf,Prrfrw_L120_K20 \
  --budgets 8000,12000,24000 --cache-path $C --output <yeni dosya>

# ajan (dev)
PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage33_agent.py \
  --tasks benchmarks/grounded_tasks_stage33_development.json --conditions B,E,F,H --reps 1 \
  --output <yeni jsonl> --cache-path $C

# analiz
PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage33_analyze.py \
  --runs <jsonl> --tasks <görev dosyası> --reference B --output <özet>
```

- Held-out bir kez kullanıldı. Yeniden çalıştırmak yalnızca doğrulama amaçlıdır; yeni ayar kararları için kullanılmamalı.
- Sorgu genişletmeleri `rewrite-cache.jsonl`'den belirlenimci olarak okunur.

## 15. Açık kararlar (sahip)

1. `get_task_context` varsayılanını RRF'ye geçirmek (`src/` değişikliği; önerilen ilk adım).
2. 7–8B ve 14B modelle ve B için tur bütçesi ablasyonuyla yeni bir held-out (model indirme onayı).
3. Dalların birleştirme sırası. Push, tag ve rc2 sürümü.
4. Büyük sonuç dosyalarının depoda kalıp kalmayacağı.
5. Hakem doğrulaması için daha güçlü bir model veya insan örnek denetimi (ücretli API onay gerektirir).

## 16. Sonraki oturum için kısa talimat

- Bu dosyayı, `STAGE33_FINAL_BENCHMARK_TR.md`'yi ve `FINAL_PRODUCT_DECISION_STAGE33_TR.md`'yi okuyun.
- Held-out bir kez kullanıldı. Yeni bir ayar yeni bir dondurulmuş sette raporlanmalı.
- OpenJarvis için `~/AI/OpenJarvis`'i değil pinli klonu kullanın.
- Üretim değişikliği, push ve indirme için onay alın.

## 17. Süre

Etkin çalışma yaklaşık 3,5 saat duvar saati: 16:17–17:30 ve 21:11–23:20. 3 saat 40 dakikalık duraklatma bu süreye dahil değil. Sub-agent veri seti yazımı bu sürenin içinde.
