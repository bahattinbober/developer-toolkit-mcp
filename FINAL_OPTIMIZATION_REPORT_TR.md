# Final optimizasyon raporu — Aşama 31–32

Tarih: 2026-12-27. Dal: `optimization/phase-31`, başlangıç noktası `release/v1.0-completion` @ `37701ba` (v1.0.0rc1). Push, merge, tag ve ücretli benchmark yapılmadı.

**Etiketler:**
- **[Ölçüldü]:** bu programda çalıştırılıp kaydedildi.
- **[Tahmin]:** hesaplama veya varsayım.
- **[Hipotez]:** test edilmedi.

## 1. Özet

1. **Bağlam motoru kalite kapısını geçmedi.** Seçilen konfigürasyon (A2), final held-out'ta 12k bütçede kanıt recall'u 0,704 aldı. Hedef 0,85'ti. Bu, üründeki motora göre +0,176, RRF temeline göre +0,056 demek. [Ölçüldü]
2. **Aşama 31'de denenen yeni teknikler doğrulamaya taşınmadı.** Odak paketleme geliştirmede +0,14, doğrulamada en fazla +0,05 getirdi. Çağrı grafiği genişletmesi 12k'da negatif. Üç optimizasyon döngüsü kullanıldı; varsayılanlar değişmedi. [Ölçüldü]
3. **Küçük yerel modelde toolkit açık fayda sağladı.** qwen3.5:4b + OpenJarvis'te:
   - kanıt recall'u 0,02 → 0,35,
   - prompt tokenı −%70,
   - bağlam taşması 4 → 0,
   - 9 görevde 7 kazanç, 0 kayıp (p ≈ 0,016). [Ölçüldü]

   Mutlak kalite düşük. Native temelde grep aracı yok.
4. **Öneri C.** Yerel modellere ve native depo aracı olmayan MCP istemcilerine yönelik, yalnızca `get_task_context` maruziyetiyle. Yeni özellik yok. Claude Code için token optimizasyonu hedefi bırakılıyor.

## 2. Başlangıç ve bitiş durumu

| | Başlangıç (`37701ba`) | Bitiş (`optimization/phase-31`) |
|---|---|---|
| Sürüm | 1.0.0rc1 | 1.0.0rc1 (değişmedi) |
| MCP araçları ve varsayılan retrieval | 12 araç; semantik, sembol temsili, baş-120 paketleme | Aynı (A0 satırları birebir aynı) |
| Testler | 1571 geçti | **1589 geçti**, ruff temiz |
| Değerlendirme setleri | OJ dev 7 + supp 2, OJ val 9, Celery dev 6 + val 9 | + **final held-out 18 görev** (MCP SDK 8, OJ 5, Celery 5), donduruldu ve hash'i testle zorlanıyor |
| Korpuslar | OpenJarvis, Celery | + MCP Python SDK 1.30.0 (MIT, salt-okunur, yerel commit `d4b987a4`) |

## 3. Mimari

**Özgün akış:** `analyze_task` → aday seçimi (semantik veya lexical, 50 aday, skor = 1000 − sıra) → kapsam genişletme (ebeveynler) → bağımlılık meta verisi → `pack_context` → kompakt çıktı. `pack_context`: sembol başına en fazla 120 satır, dosya başına 8k karakter, 20 parça.

**Bitiş durumu:** Akış aynı. Varsayılan olarak kapalı iki yeni seçenek var; MCP'ye bağlı değiller:

| Seçenek | Davranış |
|---|---|
| `context/focus.py` + `pack_context(focus=FocusConfig(...), focus_terms=...)` | Büyük sembolde imza + sorgu terimleriyle eşleşen 20 satırlık pencereler. Docstring puanlamaya katılmaz. Parça sınırı sembol başına sayılır. |
| `context/call_expansion.py` (`expand_callees`, `SymbolTable`) | Statik, muhafazakâr çağrı kenarları (`same_class`, `same_file`, `unique_name`). Belirsizler atlanır; her kenarın kesinliği kaydedilir. |

**Değerlendirme altyapısı:**

| Dosya | Görev |
|---|---|
| `benchmarks/summarize_stage31.py` | Ön kayıtlı metrikler |
| `benchmarks/diagnose_stage31.py` | Kanıt öğesi başına kayıp aşaması |
| `benchmarks/build_holdout_tasks.py` | Satır aralıklarını çapalardan hesaplayan held-out üreticisi |
| `run_grounded_evaluation.py` | `--focus`, `--callees`, `--callee-priority`, `--repository`, `--allow-final-holdout` seçenekleri |
| `benchmarks/run_local_model_validation.py` | Yerel model A/B/C/D driver'ı |
| `benchmarks/agent/tool_probe.py` | Bilerek istenen native araçları kabul ediyor |

## 4. Temel ve final ölçümler

Kanıt öğesi recall'u (≥%50 satır), 12k karakter. [Ölçüldü]

| Konfigürasyon | dev (15) | val (18) | **held-out (18)** | held-out yoğunluk | held-out p95 |
|---|---|---|---|---|---|
| Lexical (grep tarzı) | 0,283 | 0,257 | 0,380 | 0,059 | 2,76 s |
| BM25 | 0,468 | 0,331 | 0,602 | 0,107 | 0,03 s |
| Semantik A0 (ürün) | 0,537 | 0,339 | **0,528** | 0,091 | 0,17 s |
| RRF | 0,527 | 0,438 | **0,648** | 0,110 | 0,16 s |
| **A2 (seçilen)** | 0,686 | 0,470 | **0,704** | 0,121 | 0,17 s |
| F (odak, sembol) | 0,612 / 0,676* | 0,385 / 0,357* | — | — | — |
| WF (odak, pencere) | 0,679 / 0,701* | 0,422 / 0,320* | — | — | — |

\* Pencere bağ-kırma düzeltmesinden sonra. Geliştirme iyileşti, doğrulama kötüleşti.

**Held-out bütçe eğrisi:**

| Konfigürasyon | 4k | 8k | 12k | 24k |
|---|---|---|---|---|
| A0 | 0,31 | 0,44 | 0,53 | 0,71 |
| A2 | 0,40 | 0,59 | 0,70 | 0,75 |

**Held-out depo bazında, A0 → A2:**

| Depo | A0 | A2 |
|---|---|---|
| MCP SDK | 0,56 | 0,90 |
| Celery | 0,50 | 0,60 |
| OpenJarvis | 0,50 | 0,50 |

Celery'de RRF 0,70; OpenJarvis'te BM25 0,70.

Ayrıntılar: `CONTEXT_ENGINE_QUALITY_GATE_TR.md`, `OPTIMIZATION_EXPERIMENTS_TR.md`.

## 5. Uygulanan ve reddedilen iyileştirmeler

**Uygulandı ve tutuldu:**
- Held-out seti ve protokol.
- Teşhis ve özet araçları.
- Deneysel odak paketleme ve çağrı genişletme (varsayılan kapalı, testli).
- Yerel model driver'ı.
- Probe'da native araç desteği.

**Reddedildi (varsayılana alınmadı):**

| Yaklaşım | Neden |
|---|---|
| Odak paketleme | Doğrulamada A2'nin altında; geliştirme ile doğrulama arasında tutarsız. |
| Çağrı genişletme | 12k'da −0,02 … −0,04. |
| Küçük odak pencereleri | 20 sembol sınırı nedeniyle bütçeyi kullanamıyor. |
| A2'yi varsayılan yapmak | Kapı geçilmedi; held-out üstünlüğü depolar arasında tutarsız (OpenJarvis'te A0 ile aynı, Celery'de RRF'nin altında). Doğrulama seti de önceden görülmüştü. |

**Uygulanmadı:** Sorgu normalizasyonu ve eşanlamlı sözlüğü (sızma riski, döngü sınırı).

## 6. Kök neden özeti

Kaynak: `RETRIEVAL_ROOT_CAUSE_ANALYSIS_TR.md`. Geliştirme setinde A0 semantik, 12k bütçe, 51 öğe:

| Aşama | Öğe |
|---|---|
| Kapsandı | 26 |
| Aday ama paketlenmedi | 10 |
| Baş-120 kesimi | 6 |
| Retrieve edilmedi | 5 |
| Sıralama sınırının altında | 3 |
| Sahibi yok | 1 |

Paketleme düzeltmeleri ilk 20 sembol içindeki kanıtı kurtarıyor. Tavan sıralama kalitesi.

Kelime dağarcığı uyuşmazlığı belirleyici: başka ifadeyle yazılmış sorgularda bütün konfigürasyonlar −0,19 … −0,24 kaybediyor.

## 7. Yerel model sonuçları

Kaynak: `LOCAL_MODEL_VALIDATION_TR.md`. Grup başına 27 çalıştırma. [Ölçüldü]

| Grup | Esnek recall | Kesin recall | Sembol | Prompt tokenı (medyan) | Başarısızlık |
|---|---|---|---|---|---|
| A native | 0,023 | 0,023 | 0,27 | 19 806 | 4 |
| B native + 4 toolkit | 0,349 | 0,215 | 0,52 | 5 870 | 0 |
| C 4 toolkit | 0,284 | 0,094 | 0,52 | 6 625 | 0 |
| D native + `get_task_context` | 0,326 | 0,231 | 0,44 | 4 621 | 0 |

**Şema maliyeti** (ilk tur, qwen tokenizer, ölçülen): 4 toolkit aracı ≈993 token, yalnızca `get_task_context` ≈327 token.

## 8. Güvenlik bulguları

- **Yeni kod:** Dosyalar yalnızca `read_source_text` ve `validate_source_path` ile okunuyor. Symlink takip edilmiyor, hassas dosyalar paketlenmiyor (testli). Kod çalıştırılmıyor; çağrı kenarları uydurulmuyor.
- **Yerel model deneyi:**
  - Shell aracı olan ajan, gerçek depoda değil sabitlenmiş commit'in `git archive` kopyasında çalıştı.
  - Gerçek OpenJarvis kaynakları 110 çalıştırmanın hepsinde değişmedi (parmak izi kontrolü).
  - OpenJarvis'in kodu ve `~/.openjarvis` değiştirilmedi.
  - Toolkit, kullanıcının varsayılan gömme önbelleğini kopya üzerinde ısıttı; içerik aynı olduğu için yeni yazım olmadı (6 679/6 679 önbellek isabeti).
- **Bulunan güvenlik açığı:** yok.
- **Bağımsız denetim:** yapılmadı.

## 9. Performans bulguları

Kaynak: `PERFORMANCE_AND_REGRESSION_REPORT_TR.md`. [Ölçüldü]

| Korpus | Sembol, soğuk | Pencere, soğuk | Sıcak build | En yüksek RSS |
|---|---|---|---|---|
| OpenJarvis | 384 s | 391 s | ≈7 s | 594 MiB |
| Celery | 135 s | 179 s | ≈3 s | 306 MiB |
| MCP SDK | 46 s | 41 s | <1 s | 128 MiB |

- Sorgu gömme ≈60 ms, vektör arama ≤40 ms. Uçtan uca p95 0,17 s; odak paketlemeyle 0,25 s.
- Yerel ajanda toolkit grupları medyan 21–23 s, native grup 16 s. Native grubun daha hızlı olmasının nedeni çoğunlukla erken başarısızlık veya tur sınırına dayanması.

## 10. Bilinen sınırlamalar

- **Görev setlerinin bağımsızlığı:** Bütün setler, toolkit'i geliştiren ajan tarafından yazıldı. Held-out kaynak okunarak yazıldı ve önceden denenmedi, ama kör değil.
- **Örneklem büyüklüğü:** Retrieval setlerinde n=15–18, yerel modelde 9 görev. Depo ve kategori bazındaki farklar gürültü içinde.
- **Doğrulama setinin geçmişi:** Doğrulama seti Aşama 30.3.10'da bir kez görülmüştü. A2 o aşamada tanımlanmıştı.
- **Yerel model kapsamı:** Tek model, tek depo, geliştirme görevleri. Native temelde grep aracı yok.
- **Puanlayıcı:** Kesin puanlayıcı biçime duyarlı; esnek puanlayıcı ikincil.
- **Token ölçümü:** Karakter bütçeleri token bütçesi değildir. Bağlam motorundaki token değerleri `karakter/4` tahminidir; yerel model tokenları ölçülmüş değerlerdir.
- **Dil desteği:** Yalnızca Python.

## 11. Git bilgisi

- **Dal:** `optimization/phase-31`, `37701ba` üzerinden. `release/v1.0-completion` dokunulmadı.
- **Başlıca commit'ler:**

  | Commit | İçerik |
  |---|---|
  | `252b3cd` | Değer analizi |
  | `cd90daa` | Held-out donduruldu |
  | `7d29331` | Protokol |
  | `18e688b` | Deneysel seçenekler + dev/val sonuçları + seçim kaydı |
  | `79bd231` | Held-out sonuçları |
  | `b90848c`, `cf39cca` | Yerel model driver'ı ve probe |
  | `6f6e49f` | Yerel model sonuçları |
  | son commit'ler | Raporlar |

- Push, merge ve tag yapılmadı.

## 12. Süre ve dış model kullanımı

- **Süre:** Bu program, commit zaman damgalarına göre yaklaşık 13:25–15:15 arası, ≈2 saat sürdü. [Tahmin, commit zamanlarından]
- **Hesaplama süreleri:**

  | İş | Süre |
  |---|---|
  | Held-out ve doğrulama retrieval çalıştırmaları | Her biri birkaç dakika |
  | İndeks maliyeti ölçümleri | ≈8 dk |
  | Yerel model çalıştırmaları (110) | ≈45 dk |

- **Dış model kullanımı:** Ücretli bulut modeli kullanılmadı. Yalnızca yerel Ollama modelleri kullanıldı: `nomic-embed-text`, `qwen3.5:4b`. Yeni model indirilmedi. Ücretli Claude Code benchmark'ı çalıştırılmadı. Önerilen protokol `FINAL_PRODUCT_DECISION_TR.md` §5'te; onay bekliyor ve önerilmiyor.

## 13. Kalan işler

1. Konumlandırmayı README'ye yansıtmak (yerel model ve `get_task_context` önerisi). Küçük bir dokümantasyon işi.
2. Bağımsız yazılmış görevlerle yeni bir held-out seti; RRF'nin varsayılan olarak değerlendirilmesi.
3. Grep aracı olan bir native temelle yerel ajan karşılaştırması. OpenJarvis'te değişiklik gerektirir; sahibinin kararı.
4. Başka bir küçük model (7–14B) ile tekrar. Model indirmesi gerektirir; onay gerekli.
5. Dalın `main`'e alınması veya bir sürüm yayımlanması: sahibinin onayı gerekli.

## 14. Önerilen ürün yönü

**C — Yerel modellere ve native depo aracı olmayan MCP istemcilerine yeniden konumlanmak.**

- Önerilen maruziyet: istemcinin kendi araçları + `get_task_context`.
- Yeni özellik geliştirme yok; bakım ve bağımsız kanıt.
- Claude Code için token optimizasyonu hedefi (A) bırakılmalı.

Ayrıntı: `FINAL_PRODUCT_DECISION_TR.md`.
