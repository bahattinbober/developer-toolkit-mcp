# Teknik devir raporu — Developer Intelligence Toolkit MCP

**Hedef okuyucu:** Bu terminal oturumuna erişimi olmayan, projeyi bağımsız olarak değerlendirip sonraki adımlara karar verecek bir dış yapay zekâ incelemecisi.

| | |
|---|---|
| Rapor tarihi | 2026-12-27 |
| Depo | `~/AI/developer-toolkit-mcp` |
| Hazırlanırken açık olan dal | `optimization/phase-31`, HEAD `51755d4` |
| Kapsadığı oturum | Üç ardışık görev: v1.0 release candidate, değer önermesi analizi, Aşama 31–32 optimizasyon ve ürün doğrulama programı |
| Bu raporun yan etkisi | Yalnızca bu dosya yazıldı. Üretim kodu değişmedi, benchmark çalıştırılmadı, commit/push/merge/tag yapılmadı. |

## 0. Etiketler ve okuma kuralları

Raporun tamamında şu etiketler kullanılır:

- **[Ölçüldü]** — Bu oturumda veya kayıtlı sonuç dosyasında çalıştırılıp kaydedilmiş değer. Kaynağı ve dosyası belirtilir.
- **[Tahmin]** — Hesaplama, ekstrapolasyon veya liste fiyatı varsayımı.
- **[Hipotez]** — Test edilmemiş açıklama veya öngörü.
- **[Doğrulanmadı]** — Raporlarda geçen ama bu devir sırasında yeniden kontrol edilemeyen veya tutarsızlık gösteren iddia.

Önemli birim notları:

- Retrieval bütçeleri **karakter** cinsindendir (4k, 8k, 12k, 24k karakter). Token değildir.
- Bağlam motorundaki "~token" değerleri `karakter/4` kaba tahminidir. **[Tahmin]**
- Claude Code token değerleri Claude Code'un `usage` alanından gelir. **[Ölçüldü]**
- Yerel model token değerleri Ollama'nın raporladığı gerçek qwen tokenizer sayımlarıdır (OpenJarvis telemetrisi). **[Ölçüldü]**
- Ondalık ayırıcı virgüldür (0,704 = 0.704). Tablolardaki bazı ham değerler noktalıdır.

---

## 1. Projenin özgün hedefleri

### 1.1 Ürün hedefi

Proje, yerel öncelikli (local-first) bir **MCP (Model Context Protocol) sunucusu**dur. Amaç, yapay zekâ ajanlarının büyük depolarda ilgili kodu **daha az araç çağrısı ve daha az bağlamla** bulup okumasını sağlamaktır. `CLAUDE.md` içindeki proje ilkesi: "Değer, varsayılarak değil, tekrarlanabilir deneylerle gösterilmeli. Daha fazla modül veya test yerine kullanışlı ve ölçülebilir bir ürün tercih edilmeli."

### 1.2 Bu oturumdaki üç görev

| # | Görev | Durum |
|---|---|---|
| 1 | **"AUTONOMOUS PROJECT COMPLETION"**: Stage 30.3.x çalışmasını kurtarıp bir v1.0 release candidate hazırlamak | Tamamlandı: `v1.0.0rc1`, dal `release/v1.0-completion`, son commit `37701ba` |
| 2 | **Değer önermesi kök neden analizi**: Claude Code A/B/C sonuçlarının neden toolkit lehine çıkmadığını açıklamak. Merge/push/tag yok, rc1 korunacak. | Tamamlandı: `VALUE_PROPOSITION_ANALYSIS_TR.md`, commit `252b3cd` |
| 3 | **"AUTONOMOUS CONTEXT ENGINE OPTIMIZATION AND PRODUCT VALIDATION PROGRAM"** (Aşama 31.0–32.2) | Tamamlandı: dal `optimization/phase-31`, son commit `51755d4` |

### 1.3 Görev 3'ün fazları ve hedefleri

| Faz | İstenen |
|---|---|
| 31.0 | Depo denetimi |
| 31.1 | Bağımsız veri setleri; final held-out set, herhangi bir optimizasyondan **önce** dondurulup hash'lenecek |
| 31.2 | Temel (baseline) ölçümler |
| 31.3 | Teşhis (kayıp nerede oluşuyor) |
| 31.4–31.6 | Hibrit retrieval, graf genişletmesi, paketleme |
| 31.7 | Sorgu dayanıklılığı |
| 31.8 | Performans, güvenlik ve gerileme kontrolleri |
| 31.9 | Konfigürasyonu dondurup held-out'ta **tek sefer** değerlendirme. **Hedef: 12k karakter bütçede kanıt recall'u ≥ 0,85** |
| 32.0 | OpenJarvis yerel model doğrulaması: A (native araçlar), B (native + toolkit), C (yalnızca toolkit), 3 tekrar, önce pilot |
| 32.1 | MCP şema/maruziyet optimizasyonu |
| 32.2 | Ürün kararı: A = token optimizasyonuna devam; B = depo zekâsı kullanım alanına daralmak; C = yerel modellere/MCP istemcilerine yeniden konumlanmak; D = açık kaynak portföy projesi; E = bakım modu. Her hedef kitle ayrı değerlendirilecek. |

En fazla **üç** optimizasyon döngüsü izinliydi.

### 1.4 Uyulan kısıtlar (görevin metninden)

- main'e merge yok, push yok, release tag yok, yıkıcı git komutu yok, tarihsel benchmark sonuçları silinmeyecek.
- Benchmark cevapları, dosya adları, beklenen semboller, depoya özgü yollar veya göreve özgü retrieval kuralları kodlanmayacak. Testler gevşetilmeyecek. Negatif sonuçlar gizlenmeyecek.
- Held-out görevleri optimizasyonda kullanılmayacak. Görevler toolkit lehine kurgulanmayacak.
- Büyük model veya depo indirilmeyecek (onaysız).
- Salt-okunur çalışma alanı davranışı korunacak; hassas dosyalar genişletilmiş retrieval ile açılmayacak.
- **Ek ücretli Claude Code benchmark'ı çalıştırılmayacak.** Gerekirse protokol hazırlanıp açık onay beklenecek.
- Araç açıklamaları benchmark ajanını toolkit'e yönlendirecek biçimde değiştirilmeyecek; native temel haksız biçimde zayıflatılmayacak.
- OpenJarvis (`~/AI/OpenJarvis`) ve `~/.openjarvis` salt-okunurdur.

**Bu kısıtların hepsine uyuldu.** Onay gerektiren hiçbir eylem (push, merge, tag, ücretli çalıştırma, model indirme, yeni bağımlılık) yapılmadı. **[Ölçüldü: git durumu §15]**

---

## 2. Başlangıç durumu (oturum başı)

### 2.1 Depo

| Konu | Durum |
|---|---|
| Dal | `main` ile aynı commit: `f4998f7` (2026-12-06) |
| Commit edilmemiş iş | Stage 30.3.5–30.3.12'nin tamamı: 16 değiştirilmiş, ~95 izlenmeyen dosya (kaynak, testler, benchmark sürücüleri, görev setleri, sonuçlar, raporlar) |
| Belgeler | README, sürüm notu, kurulum belgesi yok; yalnızca ajanlar için `CLAUDE.md` |
| Testler | `ruff check` temiz; `pytest` **1532 geçti**, 0 başarısız, 0 atlandı (~16 s) **[Ölçüldü]** |
| Tip denetleyici / paketleme | Yok (`package = false`, `uv` ile yönetilen sanal ortam) |
| Ortam | WSL2 Ubuntu 24.04, 16 çekirdek, 7 GB RAM, GPU görünmüyor; Ollama 0.40.26 (`nomic-embed-text`, `qwen3.5:4b`); Claude Code 2.1.358 |
| Referans depolar | OpenJarvis `70643a08`; Celery `v5.6.3` (`3f4d8d79…`) |

### 2.2 Kurtarılan son kontrol noktası: Stage 30.3.12

- Rapor: `benchmarks/results/stage-30.3.10-12-report-20261206.md`.
- Deneysel seçenekler A1 (pencere indeksi), A2 (pencere indeksi + eşleşen pencere paketleme), B (çeşitlilik paketlemesi), C (erişilebilirlik raporu) tanımlanmış ve doğrulama setinde **bir kez** değerlendirilmişti.
- Bulgular: A2 büyük fonksiyonlarda ve sıralamada yardımcı, Celery'ye taşınıyor; ama kanıtı tek sembolün birkaç bölgesine yayılmış görevlerde geriliyor ve 20 parça sınırını bağlayıcı yapıyor. A1 tek başına kapsamı düşürüyor. B tutarlı kazanç vermiyor. C doğru ama çıktıya ~%31 (~3,5k karakter) ekliyor.
- Açık iki iş: (1) indeksleyicide yeniden deneme yok (Ollama yeniden başlayınca OpenJarvis soğuk build'leri 3/3 başarısız olmuştu); (2) "sığıyorsa sembolün tamamını paketle" A2 varyantı yeni bir held-out gerektiriyordu.

---

## 3. Mimari

### 3.1 Bileşenler (`src/developer_toolkit`)

| Modül | Görev |
|---|---|
| `server.py` | FastMCP sunucusu (`create_server(config)`), stdio. `scripts/run_mcp.sh` ile başlatılır, `DEVTOOLKIT_WORKSPACE` zorunlu. |
| Açık 12 araç | `generate_uuid`, `calculate_hash`, `get_current_datetime`, `get_system_info`, `analyze_project`, `detect_tech_stack`, `extract_source`, `search_code`, `get_index_status`, `refresh_semantic_index`, `semantic_search`, `get_task_context` |
| MCP'ye açık olmayanlar | `tools/` altındaki AST, karmaşıklık, import, bağımlılık grafiği, döngü, etki, sembol, git analizleri |
| `config.py` | `ToolkitConfig` (workspace, `max_file_size`, `max_files`) |
| `security/paths.py`, `security/secure_open.py` | Çalışma alanı çözümleme; bileşen bazında `O_NOFOLLOW` ile yalnızca düzenli dosya açma |
| `tools/source_scope.py` | Yetkili kaynak kapsamının tek tanımı (göreli yol, nokta/yok sayılan bileşen yok, büyük/küçük harf duyarsız hassas adlar, yalnızca `.py`) ve `read_source_text` (güvenli, boyut sınırlı, NUL reddeden, kodlama farkında okuma) |
| `tools/code_search.py` | `search_code`: literal alt dize arama; dosya/boyut/64 MiB toplam/sonuç/serileştirilmiş çıktı sınırları |
| `retrieval/` | Çalışma alanı taraması, BM25, semantik dokümanlar, Ollama gömmeleri, SQLite gömme önbelleği (`~/.cache/developer-toolkit/workspace-embeddings.sqlite3`), model kimliği, NumPy vektör indeksi, `semantic_engine.py`, rank füzyonu (RRF) |
| `context/` | Görev analizi, aday seçimi, sıralama, kapsam/bağımlılık genişletmesi, bütçe (`budget.py`), `engine.build_context`, kompakt biçimlendirici |
| `semantic_service.py` | MCP süreci başına bir motor; indeks ilk semantik çağrıda bellekte kurulur (soğuk başlangıç ilk çağrının içinde) |
| `benchmark_events.py` | İsteğe bağlı araç olay günlüğü (`DEVTOOLKIT_TOOL_EVENT_LOG`), kaynak/çıktı/ham argüman kaydetmez |

### 3.2 `get_task_context` akışı (varsayılan, "A0")

1. `analyze_task`: sorgudan terim/tanımlayıcı çıkarma.
2. Aday seçimi: semantik (Ollama `nomic-embed-text`, 768 boyut, **sembol temsili**) veya lexical; **50 aday**, skor = 1000 − sıra.
3. `expand_scopes`: ebeveyn sınıflar 0,9 × skor ile eklenir (birincil 50 adaydan sonra gelir).
4. Bağımlılık genişletmesi: pakete kaynak **eklemez**, yalnızca `related_modules` meta verisi üretir.
5. `pack_context`: aday sırasıyla, her sembolün **başından en fazla 120 satır**, dosya başına min(8000, bütçe) karakter, en fazla **20 parça**. Boş/yalnız boşluk kalıntısı paketlenmez (Stage 30.3.8/9 düzeltmesi).
6. Kompakt çıktı.

### 3.3 Deneysel konfigürasyonlar (hepsi varsayılan kapalı, MCP'ye bağlı değil)

| Ad | Tanım | Ortaya çıktığı aşama |
|---|---|---|
| **A0** | Üründeki varsayılan: semantik, sembol temsili, baş-120 paketleme | — |
| **RRF** | Semantik + BM25 reciprocal rank fusion, aynı paketleme | Stage 30.3.8 |
| **A1** | `retrieval/windows.py`, `representation="window"`, `WindowConfig(40, 10)`: tek gömme girdisine sığan semboller sembol metnini korur (önbellek yeniden kullanılır), büyük semboller kendi satırları üzerinde 40 satırlık, 10 satır örtüşmeli pencerelere bölünür; adaylar `match_start_line/match_end_line` taşır | 30.3.10 |
| **A2** | A1 + `pack_context(match_windows=True)`: eşleşen pencereyi paketler | 30.3.10 |
| **B (30.3.11)** | `pack_context(strategy="diverse", diversity=DiversityConfig(...))` | 30.3.11 |
| **C (30.3.12)** | `context/availability.py`, `build_context(availability_report=True)` | 30.3.12 |
| **F** | **Yeni (Aşama 31)** — sembol indeksi + odak paketleme 40/20/2 | 31 |
| **WF** | **Yeni** — pencere indeksi + odak paketleme | 31 |
| **Çağrı genişletme** | **Yeni** — `expand_callees` | 31 |

---

## 4. Tamamlanan fazlar — Görev 1: v1.0.0rc1

Dal `release/v1.0-completion`, taban `f4998f7`. Ayrıntı: `FINAL_COMPLETION_REPORT_TR.md`.

### 4.1 Yapılanlar

- Commit edilmemiş iş dört mantıksal commit ile korundu: `933c64d`, `6f130fb`, `3cce0ac`, `9a4595c`.
- Altı kusur düzeltildi (aşağıda).
- `DEVTOOLKIT_TOOLS`: açılacak araçlar için isteğe bağlı izin listesi (`c1b83e3`). Varsayılan: 12 aracın tümü. FastMCP'nin özel `_tool_manager` alanını kullanıyor (`mcp<2` ile sabitli).
- `scripts/validate_mcp_tools.py`: 12 aracın tamamını gerçek stdio oturumunda doğrular. Fixture: Unicode ve boşluklu dosya adları, CRLF, Latin-1, NUL bayt, büyük dosya, dışarı işaret eden symlink'ler, hassas/yok sayılan dosyalar.
- `benchmarks/run_claude_code_ab.py`, `summarize_claude_code_ab.py`: Claude Code karşılaştırma sürücüsü (`claude -p --strict-mcp-config --mcp-config`).
- Belgeler: `README.md`, `RELEASE_NOTES.md`, `CLAUDE.md`, `COMPLETION_PROGRESS.md`. Sürüm `1.0.0rc1`.
- Deneysel A2/B/C deneysel bırakıldı.

### 4.2 Düzeltilen kusurlar

| # | Kusur | Kök neden | Düzeltme | Kanıt |
|---|---|---|---|---|
| 1 | Geçici Ollama hatası tüm indeks build'ini düşürüyordu | `_request` ve `resolve_model_identity` tek denemelikti | Geçici hatalarda (bağlantı, zaman aşımı, HTTP 400/408/429/5xx) en fazla 3 yeniden deneme, üstel bekleme (`EmbeddingConfig.max_retries=3`, `retry_backoff=1.0`) | OJ symbol ve W40 soğuk build'leri ilk denemede tamamlandı (önceden 3/3 başarısız) **[Ölçüldü]** |
| 2 | Claude Code araç sonuçlarını çift kodlanmış görüyordu | FastMCP `str` dönüşleri için ayrıca `{"result": ...}` structured content gönderiyor | Tüm araçlarda `structured_output=False` (testle zorlanıyor) | Ek yük OpenJarvis çıktılarında %5,4–13,8 karakterdi **[Ölçüldü]** |
| 3 | `search_code`'a dosya yolu verince hata | Kapsam yalnız dizin kabul ediyordu | Tek `.py` dosyası da kabul ediliyor | Test |
| 4 | Bozuk önbellek dosyası her semantik çağrıyı ham `DatabaseError` ile düşürüyordu | Yakalanmıyordu | Açıklayıcı `EmbeddingError` | Test |
| 5 | Önbellekteki tek bozuk vektör tüm build'i durduruyordu | `ValueError` yayılıyordu | Önbellekli servis bozuk girdiyi yeniden üretiyor | Test |
| 6 | `scripts/verify_semantic_mcp.py` eskimiş | `search_code` beklenen kümede yoktu | Düzeltildi | — |

### 4.3 rc1 test ve doğrulama sonuçları **[Ölçüldü]**

| Kontrol | Sonuç |
|---|---|
| ruff | Temiz |
| pytest | **1571 geçti**, 0 başarısız, 0 atlandı, ~18 s |
| stdio araç doğrulaması | **80/80** kontrol (fixture + OpenJarvis), protokol `2025-11-25`, temiz kapanış |
| Temiz klon + `uv sync --frozen` + ruff + pytest | Geçti (o anki commit'te 1566 test). Paketler yerel uv önbelleğinden geldi; gerçek yeni makinede indirme gerekir. |
| Varsayılan retrieval yeniden üretimi | OJ geliştirme setinde 112/112 satır 2026-12-06 sonucu ile birebir aynı (zamanlama hariç) |
| Bilinen uyarı | 7 dosya `ruff format` açısından biçimsiz; başlangıçtan beri böyle, kurala göre dokunulmadı |

### 4.4 rc1 indeks maliyeti (OpenJarvis) **[Ölçüldü]**

| Temsil | Gömme parçası | Soğuk build | Sıcak build | RSS sıcak / tepe | Önbellek | Sorgu gömme / arama (medyan) |
|---|---|---|---|---|---|---|
| symbol | 6 679 | 384 s | 6,7 s | 213 / 524 MiB | 26,7 MiB | 62 / 16 ms |
| W40 | 7 422 | 391 s | 7,0 s | 250 / 594 MiB | 29,6 MiB | 64 / 17 ms |

Önceki ölçümler 252–265 s idi; %20–30 değişkenlik daha önce de görülmüştü ve ölçüm sırasında paralel test işleri çalışıyordu. Yeniden deneme sayısı kaydedilmiyor.

MCP gecikmesi (OpenJarvis, sıcak önbellek): ilk semantik çağrı 7,2 s (bellekte indeks kurulumu), sonrakiler ~0,16 s; lexical `get_task_context` 4,4 s; `search_code` 13–262 ms. **[Ölçüldü]**

### 4.5 Claude Code A/B/C (Sonnet 5.5) — ücretli, rc1 aşamasında bir kez çalıştırıldı **[Ölçüldü]**

15 geliştirme görevi (OJ 7 + OJ ek 2 + Celery 6), hücre başına **tek** çalıştırma, 45 çalıştırma + 3 deneme çağrısı. Toplam maliyet ~2,0 USD (liste fiyatı tahmini **[Tahmin]**). Dosyalar: `benchmarks/results/claude-code-{ab,c}-sonnet-20261227.jsonl` ve özetleri.

| Koşul | Kanıt recall | Gerekli sembol | Medyan girdi token oranı | Ortalama girdi token | Medyan maliyet oranı | Araç çağrısı (ort.) |
|---|---|---|---|---|---|---|
| A: built-in Read/Grep/Glob | 0,951 | 0,817 | 1,00 | 35 718 | 1,00 | 4,7 |
| B: A + 12 toolkit aracı | 0,921 | 0,817 | **1,27** | 41 405 | 0,97 | 4,4 |
| C: yalnızca toolkit | 0,938 | 0,883 | 0,99 | 40 519 | 1,18 | 5,1 |

- B'de ajan toolkit'i yalnızca **1/15** çalıştırmada kullandı. Ek tokenlar araç şemalarından geliyor (tur başına medyan ~6,0k → ~7,8k).
- C'de araç kullanımı: `search_code` 35, `extract_source` 39, `get_task_context` 3, `semantic_search` 0. Ajan toolkit'i grep/read gibi kullandı.
- Tek bir doğal dil görevinde (`oj_dev2_nl_session_history_cleanup`) C'de `get_task_context` tek çağrıyla 17k token kullandı; A'da 41k. Anekdot düzeyinde.
- **Sonuç: Claude Code için ölçülmüş bir token, tur ya da araç çağrısı tasarrufu yok.**

Claude Code entegrasyonu: `claude mcp add devtoolkit --scope local ...` geçici dizinde denendi (`✔ Connected`), sonra `claude mcp remove` ile geri alındı. `--bare` yalnızca API anahtarıyla çalıştığı için oturumlarda kullanıcının genel Claude Code ayarları da etkindi (her koşulda aynı).

---

## 5. Tamamlanan fazlar — Görev 2: değer önermesi analizi

Dosya: `VALUE_PROPOSITION_ANALYSIS_TR.md` (`252b3cd`). Kod değişmedi. Tek yeni ölçüm: araç çağırmayan, tek turluk 7 adet `claude -p "Reply with exactly: OK"` çağrısı (~0,11 USD liste fiyatı **[Tahmin]**), sabit istek yükünü doğrudan ölçmek için.

### 5.1 Sabit istek yükü (tek tur, Sonnet) **[Ölçüldü]**

| Yapılandırma | Girdi token | A'ya göre fark |
|---|---|---|
| Araçsız | 3 336 | −2 687 |
| A: Read/Grep/Glob | 6 023 | 0 |
| B: A + 12 toolkit aracı | 8 246 | +2 223 (+%37) |
| A + 4 kod aracı | 7 469 | +1 446 |
| A + `semantic_search` + `get_task_context` | 6 742 | +719 |
| A + yalnızca `get_task_context` | 6 507 | +484 |
| C: yalnızca 12 toolkit aracı | 5 894 | −129 |

- Üç built-in araç ~2 690 token tanım/talimat taşıyor (araç başına ~900); 12 toolkit aracı toplam ~2 220 token (araç başına ~185).
- B'de ek tokenların çoğu `cache_read` (liste fiyatının ~%10'u); bu yüzden maliyet oranı 0,97, token oranı 1,27.

### 5.2 Ana bulgular

1. **Claude araçlarımızı neden 1/15'te seçti** (doğrudan gözlenemiyor, kanıta dayalı açıklama **[Hipotez]**): built-in araçlar zaten 0,95 recall veriyor (çözülecek acı yok); built-in araçlar ayrıntılı talimat taşıyor, bizimkiler bilinçli olarak tarafsız; `search_code` ≈ Grep, `extract_source` ≈ Read; ayırt edici araçların kalitesi yetersiz. Karşı kanıt: C'de bile ajan yinelemeli grep/read stratejisini seçti.
2. **Bağlam motoru ile Claude'un kendi döngüsü** (aynı 15 görev, benzer karakter miktarı) **[Ölçüldü]**: Claude A 10,9k karakter araç sonucuyla 0,95; `get_task_context` (semantik, 12k, tek çağrı) 11,5k karakterle 0,57 kanıt isabeti (satır kapsamı 0,51). Satır kapsamı: semantik 12k 0,51 · 24k 0,61 · BM25 0,49 · RRF 0,56 · lexical 0,28.
3. Modüller arası izleme görevlerinde motor: `oj_dev_pilot_cross_mcp_tool_loading` 0,00; `oj_dev_cross_prompt_tokens_telemetry` 0,33; `oj_dev_cross_http_redirect_ssrf` 0,50. Claude aynı görevlerde 0,80 / 1,00 / 1,00. **[Ölçüldü]**
4. Aday bulma çoğunlukla iyi (R@50 = 0,87, MRR = 0,73) ama paketleme genişlik seçiyor; `cel_dev_large_apply_async_eager` hedefi 1. sırada ama kanıt kapsamı 0,00. **[Ölçüldü]**
5. Teorik tasarruf tavanı: mükemmel tek çağrılık retrieval olsa bile medyan ~28,7k token ~16,5k'ya iner (en fazla ~%42). **[Tahmin]**
6. Görevlerin temsil gücü: OpenJarvis 1 448, Celery 414 Python dosyası; "büyük depo" senaryosu, değişiklik/hata ayıklama görevleri ve uzun oturumlar test edilmedi. Tavan etkisi var.
7. İlk OpenJarvis pilotunun (Stage 30.3.6, qwen3.5:4b, n=9) tasarım kusuru: A temeli OpenJarvis'in kendi araçları değil, bizim `search_code` + `extract_source` araçlarımızdı.

### 5.3 Önerdiği üç deney ve akıbetleri

| Deney | Öneri | Akıbet |
|---|---|---|
| 1. Çevrimdışı retrieval kalite kapısı (12k'da ≥ 0,85) | İlk adım | Görev 3'te yapıldı; **kapı geçilmedi** (§8) |
| 2. Küçük yerel model + rekabetçi yerel temel (OpenJarvis native araçları) | Hedef kitle testi | Görev 3'te yapıldı; **olumlu** (§10). Öneri ≥12 yeni görev diyordu; uygulanan 9 geliştirme görevi (sapma, §13) |
| 3. Claude Code minimum yük testi (B′), yalnızca Deney 1 geçerse | Koşullu | Deney 1 geçmediği için **çalıştırılmadı**; protokol hazır (§12.3) |

---

## 6. Tamamlanan fazlar — Görev 3: Aşama 31–32 genel akış

Dal `optimization/phase-31`, `37701ba` üzerinden açıldı. `release/v1.0-completion` dokunulmadı.

| Faz | Durum | Commit |
|---|---|---|
| 31.0 Denetim | Tamamlandı. Başlangıç: 1571 test, ruff temiz, 12 araç. | `252b3cd` (dal başı) |
| 31.1 Held-out dondurma | Tamamlandı. | `cd90daa` (13:43) |
| Protokol ön kaydı | Tamamlandı. | `7d29331` (13:44) |
| 31.2 Temel | Tamamlandı. | `18e688b` içinde |
| 31.3 Teşhis | Tamamlandı. | `18e688b` |
| 31.4–31.6 Üç optimizasyon döngüsü | Tamamlandı; olumsuz | `18e688b` |
| Seçim kaydı (held-out'tan önce) | Tamamlandı: A2 | `18e688b` (protokol dosyasına eklendi) |
| 31.9 Held-out tek çalıştırma | Tamamlandı; kapı **geçilmedi** | `79bd231` (14:15) |
| 31.7 Sorgu dayanıklılığı | Tamamlandı | `5a8d4b4` |
| 31.8 Performans/güvenlik/gerileme | Tamamlandı | `6f6e49f`, `51755d4` |
| 32.0 Yerel model pilotu + tam deney | Tamamlandı (ilk pilot probe hatası, düzeltildi) | `b90848c`, `cf39cca`, `1c165b5`, `6f6e49f` |
| 32.1 Şema/maruziyet (D grubu) | Tamamlandı | `6f6e49f` |
| 32.2 Ürün kararı | Tamamlandı: **C** | `51755d4` |

Not: 31.7 (dayanıklılık) ve 31.8'in bir kısmı, held-out çalıştırmasından **sonra** yapıldı. Held-out sonucuna göre hiçbir şey değiştirilmediği için bu sıralama held-out'un geçerliliğini etkilemez; ama numaralandırma sırasıyla uygulanma sırası aynı değildir.

---

## 7. Veri setleri ve değerlendirme altyapısı

### 7.1 Bölümler

| Bölüm | Dosyalar | Görev | Rol |
|---|---|---|---|
| Geliştirme (dev) | `grounded_tasks_development.json` (OJ 7), `grounded_tasks_development_supplement.json` (OJ 2), `grounded_tasks_celery_development.json` (Celery 6) | 15 | Teşhis ve ayar |
| Doğrulama (val) | `grounded_tasks_validation.json` (OJ 9), `grounded_tasks_celery_validation.json` (Celery 9) | 18 | Yalnızca seçim. Dondurulmuş (sha256 manifestte). **Stage 30.3.10'da bir kez görülmüştü; kör değil.** |
| **Final held-out** | `grounded_tasks_holdout_stage31.json` | 18 | Tek seferlik final değerlendirme |

### 7.2 Final held-out seti **[Ölçüldü: dosya + test]**

- sha256: `0f11abbba70be6d4bd216841ca5d0fae7d06ade15a587bfef3421f1bf797eeb9`; dondurma kaydı `grounded_tasks_manifest_stage31.json`; hash ve diğer setlerle sembol örtüşmesinin olmaması `tests/test_grounded_tasks.py` ile zorlanıyor.
- Çalıştırmak için `--allow-final-holdout` ve `--repository` gerekiyor (`run_grounded_evaluation.py`).
- Üretim: `benchmarks/build_holdout_tasks.py`, satır aralıklarını çapa dizgilerden hesaplar; doğrulayıcı (`grounded_tasks.py`: semboller AST ile, kanıt aralıkları + çapa dizgiler, sabitlenmiş HEAD) sorunsuz geçti.
- Yeni korpus: **MCP Python SDK 1.30.0** (MIT), `~/AI/corpora/mcp-python-sdk-1.30.0`, yerel commit `d4b987a4`, salt-okunur.
- Görevler toolkit'i geliştiren ajan tarafından kaynak okunarak yazıldı ve hiçbir yöntem üzerinde **önceden denenmedi**. **Bağımsız veya kör değildir.**
- Yazım sırasında `ClientSession.list_tools` aşırı yüklenmiş (overload) olduğu için gerekli semboller listesinden çıkarıldı; şema adı `grounded-retrieval-tasks/1` olarak düzeltildi.

| Depo | Görev kimliği | Kategori |
|---|---|---|
| mcp_sdk | `ho_mcp_exact_send_request_timeout` | exact_symbol_lookup |
| mcp_sdk | `ho_mcp_security_dns_rebinding` | error_handling_security |
| mcp_sdk | `ho_mcp_cross_tool_output_validation` | cross_module_trace |
| mcp_sdk | `ho_mcp_nl_subprocess_shutdown` | natural_language_discovery |
| mcp_sdk | `ho_mcp_config_session_limit` | configuration_runtime |
| mcp_sdk | `ho_mcp_similar_tool_definition_cache` | similar_implementations |
| mcp_sdk | `ho_mcp_large_call_tool_handler` | large_function |
| mcp_sdk | `ho_mcp_event_client_request_dispatch` | cross_module_trace |
| openjarvis | `ho_oj_large_parallel_tool_calls` | large_function |
| openjarvis | `ho_oj_security_governance_fail_closed` | error_handling_security |
| openjarvis | `ho_oj_security_shell_limits` | error_handling_security |
| openjarvis | `ho_oj_nl_file_read_access` | natural_language_discovery |
| openjarvis | `ho_oj_config_tool_resolution_precedence` | configuration_runtime |
| celery | `ho_cel_cross_revoke_flow` | cross_module_trace |
| celery | `ho_cel_security_exception_to_python` | error_handling_security |
| celery | `ho_cel_large_as_task_v2` | large_function |
| celery | `ho_cel_exact_signature_clone` | exact_symbol_lookup |
| celery | `ho_cel_nl_task_routing` | natural_language_discovery |

### 7.3 Ön kayıtlı metrikler (`benchmarks/results/stage31-protocol-20261227.md`, `7d29331`)

Paket = `get_task_context`'in ürettiği kaynak parçaları.

- **Birincil — kanıt öğesi recall'u (evidence item recall):** bir görevde, boş olmayan satırlarının **≥%50**'si pakette bulunan gerekli kanıt aralıklarının oranı; görevler üzerinden ortalama. Mevcut `evidence_coverage_per_item` alanından hesaplanır.
- **Herhangi-örtüşme recall'u:** en az bir satırı pakette olan kanıt aralıklarının oranı.
- **Satır kapsamı:** paketteki kanıt satırları / tüm kanıt satırları.
- **Kanıt yoğunluğu (precision vekili):** kanıt satırı karakterleri / paket karakterleri.
- **Hard-negative karakter oranı.**
- **Hedef sembol kapsamı.**
- **Sıralama:** R@10, R@50, MRR (doküman kimliğine göre; dosya + nitelikli ad property getter/setter nedeniyle benzersiz değil).
- **Gecikme:** retrieval + paketleme, sıcak indeks.
- **Hata oranı:** çıkarma hataları, boş paketler.

### 7.4 Ön kayıtlı eşikler ve seçim kuralı

1. Final held-out 12k birincil ≥ **0,85** (mühendislik karar eşiği).
2. Doğrulamada özgün motora göre ≥ **+0,10** mutlak.
3. Doğrulamada hiçbir kategoride 12k ortalaması **> 0,20** düşmemeli.
4. Doğrulamada 12k yoğunluk ≥ **0,75 ×** özgün motor.
5. Sıcak indeksle p95 ≤ **2 s** (OpenJarvis).
6. Güvenlik ve testlerde gerileme yok.

Seçim: doğrulamada 12k birincil ortalaması en yüksek konfigürasyon (eşitlikte 8k); eşik 2–5'i sağlamayanlar elenir; hiçbiri sağlamazsa özgün motor korunur. En fazla 3 döngü. Held-out yalnızca bir kez.

### 7.5 Değerlendirme kodu (yeni veya değişen)

| Dosya | İçerik |
|---|---|
| `benchmarks/run_grounded_evaluation.py` | Yeni seçenekler: `--focus F W K`, `--focus-match-first`, `--callees S M D T`, `--certain-callees-only`, `--callee-priority`, `--repository` (çoklu depo görev dosyaları için; `TaskFile` frozen olduğundan `dataclasses.replace`), `--allow-final-holdout`. `PackingOptions.focus/callees`, `build_package(symbol_table, callee_priority)` |
| `benchmarks/summarize_stage31.py` | Ön kayıtlı metriklerin özeti |
| `benchmarks/diagnose_stage31.py` | Kanıt öğesi başına kayıp aşaması |
| `benchmarks/build_holdout_tasks.py` | Held-out üreticisi |
| `benchmarks/grounded_tasks.py` | `SPLITS`'e `"final_holdout"` eklendi |
| `benchmarks/stage31_paraphrases_dev.json` | 15 başka ifadeli dev sorgusu |

---

## 8. Retrieval sonuçları: temel, final ve held-out

Bütün değerler **[Ölçüldü]**. Ham dosyalar `benchmarks/results/stage31/` (`dev-*`, `val-*`, `holdout-*`, `para-*`, `diag-*`) ve Stage 30.3.10 sonuçları (`s3010-*`).

### 8.1 Geliştirme ve doğrulama, birincil metrik

| Yöntem | dev 4k | dev 8k | dev 12k | dev 24k | val 12k |
|---|---|---|---|---|---|
| Lexical (sorgu terimlerinin literal araması; grep tarzı temel) | 0,174 | 0,270 | 0,283 | 0,363 | 0,257 |
| BM25 | 0,247 | 0,372 | 0,468 | 0,512 | 0,331 |
| Semantik A0 (ürün) | 0,382 | 0,468 | 0,537 | 0,637 | 0,339 |
| RRF semantik+BM25 | 0,307 | 0,432 | 0,527 | 0,593 | 0,438 |
| A2 | 0,459 | 0,512 | 0,686 | 0,686 | 0,470 |

Ayrı bir grep temeli yazılmadı; lexical yöntem bu rolü üstleniyor.

### 8.2 Seçim tablosu (doğrulama, 12k) — held-out'tan önce kaydedildi

| Konfigürasyon | val 12k | Özgün motora göre | Yoğunluk | p95 |
|---|---|---|---|---|
| A0 semantik | 0,339 | — | 0,040 | 0,16 s |
| A0 RRF | 0,438 | +0,099 | 0,047 | 0,17 s |
| **A2** | **0,470** | **+0,131** | 0,052 | 0,16 s |
| F (odak 40/20/2) | 0,385 (düzeltme sonrası 0,357) | +0,046 | 0,043 | 0,22 s |
| WF (pencere + odak 40/20/2) | 0,422 (düzeltme sonrası 0,320) | +0,083 | 0,046 | 0,23 s |
| WF60 (pencere + odak 60/30/2) | 0,404 | +0,065 | 0,050 | 0,21 s |

A2 seçildi. Eşikler: +0,131 ✓; en büyük kategori düşüşü error_handling_security −0,133 ✓; yoğunluk 0,052 ≥ 0,030 ✓; p95 0,16 s ✓; testler o anda 1586 geçti ✓.

### 8.3 Final held-out, 12k — bütün metrikler

| Konfigürasyon | Birincil | Medyan | p10 | Herhangi örtüşme | Satır kapsamı | Yoğunluk | Sembol kapsamı | R@10 | R@50 | MRR | Serileştirilmiş çıktı (kar.) | ~token **[Tahmin]** | p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Lexical | 0,380 | 0,33 | 0,0 | 0,380 | 0,370 | 0,059 | 0,435 | 0,380 | 0,602 | 0,303 | 14 218 | ~3 555 | 2,76 s |
| BM25 | 0,602 | 0,58 | 0,0 | 0,685 | 0,656 | 0,107 | 0,732 | 0,648 | 0,907 | 0,449 | 14 229 | ~3 557 | 0,03 s |
| Semantik A0 | **0,528** | 0,50 | 0,0 | 0,602 | 0,555 | 0,091 | 0,704 | 0,667 | 0,870 | 0,452 | 14 206 | ~3 552 | 0,17 s |
| RRF | **0,648** | 0,75 | 0,0 | 0,704 | 0,671 | 0,110 | 0,759 | 0,769 | 0,926 | 0,520 | 14 265 | ~3 566 | 0,16 s |
| **A2 (seçilen)** | **0,704** | 0,83 | 0,5 | 0,750 | 0,743 | 0,121 | 0,815 | 0,750 | 0,870 | 0,522 | 14 506 | ~3 627 | 0,17 s |

Hata ve boş paket sayısı bütün yöntemlerde 0; hard-negative karakter oranı 0.

**Eşik kontrolü:** Held-out 12k ≥ 0,85 → **0,704, ✗ GEÇİLMEDİ.** Diğer eşikler (doğrulama iyileşmesi, kategori düşüşü, yoğunluk, gecikme, testler) ✓.

### 8.4 Held-out bütçe eğrisi (birincil metrik)

| Konfigürasyon | 4k | 8k | 12k | 24k |
|---|---|---|---|---|
| Lexical | 0,241 | 0,324 | 0,380 | 0,380 |
| BM25 | 0,296 | 0,491 | 0,602 | 0,685 |
| A0 semantik | 0,306 | 0,444 | 0,528 | 0,713 |
| A0 RRF | 0,444 | 0,546 | 0,648 | 0,713 |
| A2 | 0,398 | 0,593 | 0,704 | 0,750 |

Held-out yoğunluk (precision vekili) bütçeye göre: A0 semantik 0,174 / 0,119 / 0,091 / 0,070; RRF 0,233 / 0,152 / 0,110 / 0,067; A2 0,235 / 0,160 / 0,121 / 0,082 (4k/8k/12k/24k).

### 8.5 Held-out depo bazında (12k)

| Depo | Görev | A0 semantik | A0 RRF | A0 BM25 | A2 |
|---|---|---|---|---|---|
| MCP SDK (yeni korpus) | 8 | 0,563 | 0,646 | 0,583 | **0,896** |
| Celery | 5 | 0,500 | **0,700** | 0,533 | 0,600 |
| OpenJarvis | 5 | 0,500 | 0,600 | **0,700** | 0,500 |

### 8.6 Held-out kategori bazında (12k, A0 semantik → A2)

| Kategori | Görev | A0 | A2 |
|---|---|---|---|
| configuration_runtime | 2 | 0,42 | 0,75 |
| cross_module_trace | 3 | 0,56 | 0,89 |
| error_handling_security | 4 | 0,63 | 0,63 |
| exact_symbol_lookup | 2 | 1,00 | 1,00 |
| large_function | 3 | 0,33 | 0,67 |
| natural_language_discovery | 3 | 0,17 | 0,33 |
| similar_implementations | 1 | 1,00 | 1,00 |

### 8.7 Held-out görev bazında (12k, birincil metrik) — bu devir için ham dosyalardan yeniden hesaplandı

Ortalamalar raporlanan değerlerle birebir aynı çıktı (0,380 / 0,602 / 0,528 / 0,648 / 0,704). **[Ölçüldü]**

| Görev | Lexical | BM25 | Semantik A0 | RRF | A2 |
|---|---|---|---|---|---|
| `ho_cel_cross_revoke_flow` | 0,33 | 0,67 | 1,00 | 1,00 | 1,00 |
| `ho_cel_security_exception_to_python` | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 |
| `ho_cel_large_as_task_v2` | 0,00 | 1,00 | 0,00 | 1,00 | 0,50 |
| `ho_cel_exact_signature_clone` | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| `ho_cel_nl_task_routing` | 0,00 | 0,00 | 0,50 | 0,50 | 0,50 |
| `ho_mcp_exact_send_request_timeout` | 1,00 | 0,00 | 1,00 | 0,00 | 1,00 |
| `ho_mcp_security_dns_rebinding` | 0,00 | 1,00 | 0,50 | 1,00 | 1,00 |
| `ho_mcp_cross_tool_output_validation` | 0,67 | 0,33 | 0,67 | 0,33 | 0,67 |
| `ho_mcp_nl_subprocess_shutdown` | 0,00 | 0,50 | 0,00 | 0,50 | 0,50 |
| `ho_mcp_config_session_limit` | 0,33 | 0,33 | 0,33 | 0,33 | 1,00 |
| `ho_mcp_similar_tool_definition_cache` | 0,50 | 0,50 | 1,00 | 1,00 | 1,00 |
| `ho_mcp_large_call_tool_handler` | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| `ho_mcp_event_client_request_dispatch` | 0,00 | 1,00 | 0,00 | 1,00 | 1,00 |
| `ho_oj_large_parallel_tool_calls` | 0,00 | 0,00 | 0,00 | 0,00 | 0,50 |
| `ho_oj_security_governance_fail_closed` | 0,00 | 1,00 | 1,00 | 1,00 | 0,50 |
| `ho_oj_security_shell_limits` | 1,00 | 1,00 | 1,00 | 1,00 | 1,00 |
| `ho_oj_nl_file_read_access` | 0,50 | 1,00 | 0,00 | 0,50 | 0,00 |
| `ho_oj_config_tool_resolution_precedence` | 0,50 | 0,50 | 0,50 | 0,50 | 0,50 |

Gözlemler: A2'nin RRF'ye üstünlüğü büyük ölçüde iki MCP SDK görevinden geliyor (`exact_send_request_timeout`, `config_session_limit`). A2, RRF'ye karşı 4 görevde kazanıyor (`mcp_exact_send_request_timeout`, `mcp_config_session_limit`, `mcp_cross_tool_output_validation`, `oj_large_parallel_tool_calls`), 3 görevde kaybediyor (`cel_large_as_task_v2`, `oj_security_governance_fail_closed`, `oj_nl_file_read_access`), 11 görevde berabere. `ho_cel_security_exception_to_python` hiçbir yöntemde bulunamadı. Bu gözlemler n=18 üzerindedir; tek tek anlamlı değildir. **[Ölçüldü; yorum Hipotez]**

### 8.8 Yorum

- İyileşme gerçek: A2 held-out'ta A0'ı +0,176, RRF'yi +0,056 geçiyor. Ama hedefe yetmiyor.
- A2'nin üstünlüğü depolar arasında tutarsız; OpenJarvis'te A0 ile aynı (0,50), Celery'de RRF'nin altında.
- 24k'da bile en iyi değer 0,75.
- **A2 varsayılana alınmadı.**

---

## 9. Teşhis, optimizasyon döngüleri ve kök nedenler

### 9.1 Teşhis yöntemi (`benchmarks/diagnose_stage31.py`, yalnızca dev, 51 kanıt öğesi)

Her kanıt öğesi için bir **sahip doküman** (öğenin boş olmayan satırlarının çoğunu içeren en içteki sembol dokümanı) belirlenir; öğe ilk kaybedildiği aşamaya atanır: `covered` (≥%50 pakette), `no_owner`, `not_retrieved` (ilk 500'de yok), `below_cutoff` (50 aday sınırının altında), `not_packed` (aday ama hiç satırı paketlenmedi), `truncated` (paketlendi ama kanıt dilimin dışında).

### 9.2 A0 kayıp dağılımı (dev, 12k, 51 öğe) **[Ölçüldü]**

| Yöntem | covered | no_owner | not_retrieved | below_cutoff | not_packed | truncated |
|---|---|---|---|---|---|---|
| Semantik | 26 | 1 | 5 | 3 | **10** | **6** |
| BM25 | 21 | 1 | 4 | **14** | 7 | 4 |
| RRF | 25 | 1 | 3 | 4 | **14** | 4 |

24k bütçede semantik yöntem yalnızca 30 öğeyi kapsar; bütçeyi ikiye katlamak kayıpların çoğunu gidermiyor.

### 9.3 Kök nedenler (etki sırasıyla)

1. **Bütçe ilk birkaç adayın tam gövdelerine harcanıyor (`not_packed`).** 12k bütçe 4–7 sembol gövdesiyle doluyor; 7., 8., 14., 15. ve 23. sıradaki doğru sahipler (`LoopGuard._detect_ping_pong`, `SessionStore.decay`, `OllamaEngine.generate`, `Celery.conf`, `TaskScheduler._poll_loop`) pakete girmiyor.
2. **Baş-120 kesimi (`truncated`).** `Task.apply_async` (168 satır; kanıt 142 ve 162. satırlarda), `AgentExecutor._invoke_agent_impl` (411 satır; kanıt 382. satırda), `TelemetryStore` sınıf dokümanı (271 satır; kanıt 211. satırda). Sahip semantikte 1. sırada olsa bile kanıt paketlenmiyor.
3. **Çok adımlı zincirlerde uzak halkalar bulunmuyor (`not_retrieved`, `below_cutoff`).** `check_ssrf`, `is_private_ip` (sorguda "SSRF" değil "server-side request forgery" geçiyor), `resolve_json_or_file`, `InstrumentedEngine.generate`, `_reject_source_tree` (59. sıra), `SessionStore._consolidate` (98. sıra). Statik çağrı grafiğinde 1–2 adım uzaktalar.
4. **BM25 sıralama derinliğinden kaybediyor:** 14 öğe 50 sınırının altında. Semantik daha üstte sıralıyor ama doğru dokümanı 1. sıraya koyma orta düzeyde (OJ dev MRR 0,73).
5. **Baskın olmayan etkenler:** `no_owner` 1 öğe; çıkarma hatası/boş paket 0; hard-negative sızması 0; bağımlılık genişletmesi kayba neden olmuyor ama kapsamı da artırmıyor (yalnız meta veri).

**Sınırlamalar:** Teşhis A0 ve odak konfigürasyonlarında yapıldı; A2'nin kayıp dağılımı ayrıca çıkarılmadı. Sahip doküman sezgiseldir. 51 öğe küçüktür.

### 9.4 Döngü 1 — Odak paketleme (`src/developer_toolkit/context/focus.py`) — **olumsuz**

**Hipotez:** Bütçe büyük gövdelerin başına harcanıyor; kanıt derinde (kök neden 1 ve 2).

**Algoritma:**
- `FocusConfig(full_symbol_lines=40, window_lines=20, max_windows=2, header_max_lines=4, second_window_ratio=0.5, match_first=False)`.
- 40 satırdan uzun sembolde imza (en fazla 4 başlık satırı) + gövdeden sorgu terimleriyle en iyi eşleşen 20 satırlık en fazla 2 pencere. İkinci pencere, birincinin skorunun en az %50'si ise eklenir.
- Puanlama lexical ve deterministik: sembol içi ters satır frekansı + basit kök alma (`stem`, `query_terms`, `line_terms`).
- Docstring puanlamaya katılmaz (`_docstring_end`).
- Bağ-kırma: önce daha çok eşleşen satır, sonra eşleşmeleri ortalanmış pencere.
- Odak modunda `max_chunks` sembol sayar; sembol başına en fazla 3 parça. `focus` ve `match_windows` birbirini dışlar.

| Varyant | dev 12k | dev 24k | val 12k |
|---|---|---|---|
| F 40/20/2, ilk sürüm | 0,579 | 0,579 | — |
| + sembol başına parça sınırı | 0,579 | 0,612 | — |
| + docstring hariç | 0,612 | 0,657 | 0,385 |
| + pencere bağ-kırma düzeltmesi (birim testiyle bulunan hata) | 0,676 | 0,709 | **0,357** |
| WF: pencere indeksi + odak 40/20/2 | 0,679 | 0,679 | 0,422 |
| WF + bağ-kırma düzeltmesi | **0,701** | 0,723 | **0,320** |
| WF + eşleşen pencere önce (`match_first`) | 0,639 | 0,694 | — |

Geliştirmede +0,14 (WF A2'yi geçiyor); doğrulamada küçük ve tutarsız. Bağ-kırma düzeltmesi dev'i iyileştirip val'i kötüleştirdi: **aşırı uyum işareti.** Lexical pencere seçimi, sorgu ile kodun kelime dağarcığı uyuşmadığında yanlış bölgeyi seçiyor. Kod deneysel ve varsayılan kapalı olarak duruyor.

### 9.5 Döngü 2 — Çağrı grafiği genişletmesi (`src/developer_toolkit/context/call_expansion.py`) — **olumsuz**

**Hipotez:** Uzak halkalar statik çağrı grafiğinde 1–2 adım uzakta (kök neden 3).

**Algoritma:**
- `CallExpansionConfig`, `Symbol`, `SymbolTable.from_documents`, `resolve_call`, `expand_callees(config, candidates, table, expansion, priority=None)`.
- İlk S tohumun AST'sinden çağrılar çıkarılır; parametreler S/M/D/T (tohum sayısı / tohum başına / derinlik / toplam).
- Kenar türleri: `self.x()` → aynı sınıf (`same_class`, kesin); aynı dosyadaki fonksiyon (`same_file`, kesin); depoda tek tanımı olan ad (`unique_name`, belirsiz olarak işaretlenir). `obj.x()` ve belirsiz çağrılar atlanır. Her aday `call_edge` alanında kaynak/kesinlik/derinlik taşır.
- Kaynak `read_source_text` ile okunur; symlink reddi testli.

| Varyant | dev 12k | dev 24k |
|---|---|---|
| F + çağrı 3/3/2/8 | 0,596 (F: 0,612) | 0,673 (F: 0,657) |
| WF + çağrı 3/3/2/8 | 0,640 (WF: 0,679) | 0,673 (WF: 0,679) |
| F + çağrı 3/2/2/4, retrieval sırası önceliği | 0,596 | 0,673 |
| WF + çağrı 3/2/2/4, retrieval sırası önceliği | 0,640 | 0,673 |

Kenarlar bazı hedeflere ulaşıyor (`check_ssrf` derinlik 2) ama `get_trace`, `detect_hardware`, `load_config` gibi yardımcıları da ekliyor; eklenen her aday daha iyi adayların yerini alıyor. 12k'da −0,02 … −0,04, 24k'da en fazla +0,02. Doğrulamaya taşınmadı.

### 9.6 Döngü 3 — Odak parametreleri (yalnız dev, WF) — **olumsuz/nötr**

| Varyant | dev 8k | dev 12k | dev 24k | 24k'da kullanılan karakter |
|---|---|---|---|---|
| 25/12/2 | 0,543 | 0,566 | 0,566 | 12 936 |
| 30/15/2 | 0,551 | 0,623 | 0,623 | 14 662 |
| 40/20/2 | 0,540 | 0,679 | 0,679 | 17 223 |
| 60/30/2 | 0,538 | 0,651 | 0,684 | 19 047 |
| 40/20/1 | 0,562 | 0,601 | 0,601 | 13 500 |

Küçük pencerelerde 20 sembol sınırı bağlayıcı oluyor; bütçe kullanılmıyor. **Kapsamın tavanı bütçe değil, sıralama kalitesi:** ilk 20 sembolün dışındaki kanıt hiçbir paketleme yöntemiyle pakete girmiyor.

### 9.7 Uygulanmayan deney

**Sorgu normalizasyonu / eşanlamlı veya kısaltma sözlüğü / LLM ile sorgu yeniden yazımı.** Kelime dağarcığı uyuşmazlığı belirleyici ("server-side request forgery" ↔ `ssrf`), ama deterministik ve göreve özgü olmayan bir çözüm sözlük veya LLM gerektiriyor; sözlük değerlendirme setine sızma riski taşıyor; üç döngü sınırı dolmuştu.

### 9.8 Sorgu dayanıklılığı (31.7, dev, 12k) **[Ölçüldü]**

Her dev sorgusu için ayırt edici kelimelerden kaçınan bir başka ifade yazıldı (`benchmarks/stage31_paraphrases_dev.json`, 15 sorgu, aynı yazar).

| Konfigürasyon | Orijinal | Başka ifade | Fark | MRR (orijinal → başka ifade) |
|---|---|---|---|---|
| A0 semantik | 0,537 | 0,322 | −0,215 | 0,73 → 0,49 |
| A0 RRF | 0,527 | 0,341 | −0,186 | 0,59 → 0,43 |
| A2 | 0,686 | 0,443 | −0,243 | 0,79 → 0,54 |

Kapsam büyük ölçüde sorgu kelimelerinin koddaki tanımlayıcılarla örtüşmesine dayanıyor; sembol adı içermeyen sorularda yaklaşık üçte bir kayıp. A2'nin göreli üstünlüğü korunuyor.

### 9.9 Başarılı ve başarısız girişimlerin özeti

| Girişim | Sonuç | Durum |
|---|---|---|
| A2 (Stage 30.3.10, yeniden değerlendirildi) | Held-out +0,176 vs A0, +0,056 vs RRF; hedefin altında, depolar arası tutarsız | Deneysel kaldı |
| RRF | Doğrulamada +0,10, held-out'ta +0,12 vs A0; semantikten daha sağlam | Deneysel; varsayılan yapmak için yeni held-out gerekiyor |
| Odak paketleme (F, WF) | Dev +0,14, val en fazla +0,05, düzeltme sonrası negatif | Reddedildi (kod deneysel olarak duruyor) |
| Çağrı genişletme | 12k'da negatif | Reddedildi (kod deneysel) |
| Odak parametre taraması | İyileşme yok | Reddedildi |
| Sorgu normalizasyonu | Denenmedi | — |
| Held-out + protokol + teşhis araçları | Çalışıyor | Tutuldu |
| Yerel model driver'ı ve probe düzeltmesi | Çalışıyor | Tutuldu |

---

## 10. OpenJarvis ve yerel model değerlendirmesi (32.0–32.1)

Ham sonuçlar `benchmarks/results/stage32/`: `local-full-20261227.jsonl` (A/B/C, 81 çalıştırma), `local-groupD-20261227.jsonl` (D, 27), `local-pilot-20261227.jsonl`, `local-pilot2-20261227.jsonl`. Driver `benchmarks/run_local_model_validation.py`.

### 10.1 Düzen

- **Ajan:** OpenJarvis `jarvis ask` (OpenJarvis venv'inin `jarvis` ikilisi), orchestrator ajanı, `qwen3.5:4b` (Ollama), temperature 0, `num_ctx` 16384 (`JARVIS_NUM_CTX`), en fazla 2048 çıktı tokenı, 10 tur, zaman aşımı 300 s. Persona, hafıza ve skills kapalı; OpenJarvis'in varsayılan döngü koruması açık (araç başına bütçe 5, 3 özdeş çağrı).
- **Gruplar:**

  | Grup | Araçlar |
  |---|---|
  | A | Native: `file_read`, `shell_exec` |
  | B | A + `search_code`, `extract_source`, `semantic_search`, `get_task_context` |
  | C | Yalnızca B'deki 4 toolkit aracı |
  | D (32.1) | A + yalnızca `get_task_context` |

- OpenJarvis'te grep veya glob aracı **yok**; native taraftaki en güçlü seçenek `shell_exec` üzerinden `grep`/`find`. Temel bilerek zayıflatılmadı, ama güçlü bir temel de değil.
- **Görevler:** 9 OpenJarvis geliştirme görevi (dev 7 + supplement 2) × 3 tekrar; grup sırası görev ve tekrara göre döndürüldü (ABC, BCA, CAB). **Held-out görevler kullanılmadı.**
- Toolkit, ürün varsayılanıyla (A0) çalıştı; Aşama 31'in deneysel seçenekleri kullanılmadı.
- **İzolasyon:** her çalıştırmada geçici `OPENJARVIS_HOME`/`OPENJARVIS_CONFIG` (`isolated_environment`), ayrı telemetri ve iz veritabanları; MCP sunucusunda `include_tools` = grup. Gerçek araç listesi her çalıştırmada OpenJarvis'in kendi yükleyicileriyle (`tool_probe`) doğrulandı. `prepare_home`, `DEVTOOLKIT_WORKSPACE`'i kopyaya yönlendirir.
- **Kopya:** Ajan, OpenJarvis'in sabitlenmiş commit'i `70643a08`'in scratch'teki `git archive` kopyasında (`CopyRunner`, ~107 MB) çalıştı; `shell_exec` gerçek depoyu değiştiremez. Gerçek checkout'un izlenen Python kaynakları her çalıştırmadan sonra parmak iziyle kontrol edildi; değişmedi.
- **Bilinen yan etki:** Driver `PYTHONPATH=src` ile başlatıldığı için OpenJarvis kodu kopyanın `src/` dizininden yüklendi. Aynı commit olduğu için kod özdeş.
- **Puanlama:** Birincil olarak Claude Code A/B'deki kesin atıf puanlayıcısı (`run_claude_code_ab.score`: `path:start-end`, ±3 satır tolerans). İkincil olarak esnek puanlayıcı (`lenient_score`): yoldan ayrı yazılmış "lines a-b" atıflarını cevapta öncesinde geçen son `.py` dosyasına bağlar. Esnek puanlayıcı, kesin puanlayıcının pilotta biçim nedeniyle 0 verdiğinin görülmesi üzerine eklendi (sonuçlar görüldükten sonra eklenen bir ikincil ölçüt; bkz. §13). Başarısız çalıştırmalar 0 sayıldı.

### 10.2 Pilotlar

| Pilot | Sonuç |
|---|---|
| Pilot 1 | A ve B `probe_failed` ("registry tools shadow MCP tools"): probe, bilerek istenen native registry araçlarını reddediyordu. C tamamlandı. Kayıt korundu. |
| Düzeltme `cf39cca` | `validate_probe`/`probe_tools`'a `native_tools=()`: bildirilen registry araçlarına izin verilir ve registry'den gelmeleri zorunludur. 3 yeni test. |
| Pilot 2 | A, B, C tamamlandı (her biri ≈20 s). |

### 10.3 Sonuçlar (grup başına 27 çalıştırma) **[Ölçüldü]**

| Ölçüt | A native | B native+toolkit | C toolkit | D native+`get_task_context` |
|---|---|---|---|---|
| Kanıt recall'u, kesin | 0,023 | 0,215 | 0,094 | 0,231 |
| Kanıt recall'u, esnek | 0,023 | **0,349** | 0,284 | 0,326 |
| Gerekli sembol adı | 0,272 | 0,519 | 0,519 | 0,444 |
| Başarısız çalıştırma | 4 (Ollama HTTP 400: bağlam taşması) | 0 | 0 | 0 |
| 10 tur sınırına ulaşan | 12 | 0 | 0 | 1 |
| Prompt tokenı / çalıştırma (medyan) | 19 806 | 5 870 | 6 625 | **4 621** |
| İlk tur prompt tokenı (medyan) | 724 | 1 717 | 1 449 | 1 051 |
| Çıktı tokenı (medyan) | 630 | 569 | 556 | — (kaydedilmedi/özetlenmedi) |
| Süre (medyan) | 15,8 s | 23,4 s | 21,1 s | 20,9 s |

Not: OpenJarvis'in Ollama motoru HTTP 400'de sessizce araçsız yeniden deniyor; A'daki 4 başarısızlık gerçek bağlam taşmasıdır ve 0 sayıldı.

**Araç kullanımı:** A: `shell_exec` 161, `file_read` 25. B: `get_task_context` 27, `search_code` 1, native araçlara hiç dönmedi. C: `semantic_search` 15, `extract_source` 19, `get_task_context` 14. D: `get_task_context` 27, `file_read` 17.

**Görev bazında (esnek, 3 tekrar ortalaması):**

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

**Eşleştirilmiş karşılaştırma (9 görev; kazanç / kayıp / beraberlik):**

| Karşılaştırma | Sonuç | İşaret testi (iki yönlü) |
|---|---|---|
| B – A | 7 / 0 / 2 | p ≈ 0,016 |
| C – A | 5 / 0 / 4 | p ≈ 0,063 |
| D – A | 6 / 0 / 3 | p ≈ 0,031 |
| B – C | 3 / 1 / 5 | — |
| D – B | 2 / 2 / 5 | — |

Temperature 0 nedeniyle tekrarlar arası değişkenlik küçük (görev başına ortalama aralık A ve C'de 0,01, B'de 0,04). Bu nedenle 27 çalıştırma bağımsız 27 gözlem değildir; etkili örneklem 9 görevdir.

### 10.4 Şema maliyeti (32.1, ilk tur prompt tokenlarından, qwen tokenizer) **[Ölçüldü, fark hesabı]**

| Bileşen | Token | Hesap |
|---|---|---|
| Temel istem + soru | ≈456 | A − native şemaları |
| Native şemaları (`file_read`, `shell_exec`) | ≈268 | B − C |
| 4 toolkit aracı | ≈993 | B − A |
| Yalnızca `get_task_context` | ≈327 | D − A |

D, B ile aynı kaliteyi (0,33'e 0,35; 2/2/5) %21 daha az prompt tokenıyla veriyor. Önerilen maruziyet `DEVTOOLKIT_TOOLS=get_task_context` ile zaten yapılandırılabiliyor; kod değişikliği gerekmiyor. Araç açıklamaları değiştirilmedi.

### 10.5 Yorum

- A'nın başarısızlığı: küçük model `shell_exec` ile `grep`/`cat` zinciri kurup büyük çıktılarla bağlamı dolduruyor, tur sınırına dayanıyor; cevaplar çoğunlukla yol ve satır vermiyor.
- Toolkit gruplarında model tek `get_task_context` çağrısıyla ~10k karakterlik sınırlı bağlam alıp 2 turda cevaplıyor. Kazancın kaynağı, araç döngüsünü yönetme yükünün kalkması. **[Hipotez, davranış gözlemine dayalı]**
- Mutlak kalite düşük: en iyi grup kanıtların yaklaşık üçte birini doğru atıfla veriyor; iki görevde (`mcp_tool_loading`, `session_history_cleanup`) hiçbir grup başarılı değil. Bu, bağlam motorunun ≈0,5–0,7 kapsamıyla tutarlı.
- Bu bir "zayıf native temel vs. toolkit" karşılaştırmasıdır; grep aracı olan bir temelde farkın küçülmesi beklenir. **[Hipotez, ölçülmedi]**

### 10.6 Çalıştırma sayısı tutarlılığı

Ham dosyalardan sayım: pilot 1'de 1 tamamlanmış çıkarım (2 probe hatası çıkarım yapmadı), pilot 2'de 3, tam deneyde 81, D'de 27 → **toplam 112 çıkarım çalıştırması**, bunların 108'i deney. Önceki raporlarda kaynak bütünlüğü için "110 çalıştırma", yerel model raporunda "108 çalıştırma" ifadesi geçiyor. "110" sayısı ham dosyalarla tam örtüşmüyor. **[Doğrulanmadı: bütünlük kontrolünün tam olarak kaç çalıştırmayı kapsadığı]** Gerçek OpenJarvis kaynaklarının değişmediği, deney sırasında her çalıştırmadan sonra parmak iziyle kontrol edildi; bu devir raporu sırasında yeniden kontrol edilmedi.

---

## 11. Token tüketimi ve maliyet

| Kalem | Değer | Etiket |
|---|---|---|
| rc1 Claude Code A/B/C (45 çalıştırma + 3 deneme) | ~2,0 USD liste fiyatı tahmini | [Tahmin, `usage` verisinden] |
| Değer analizi sabit yük ölçümü (7 çağrı) | ~0,11 USD | [Tahmin] |
| Aşama 31–32 | Ücretli bulut modeli **kullanılmadı**; yalnızca yerel Ollama (`nomic-embed-text`, `qwen3.5:4b`) | [Ölçüldü] |
| Claude Code medyan girdi tokenı (A) | ~28,7k (medyan); ortalama 35 718 | [Ölçüldü] |
| Claude Code şema yükü | 12 araç +2 223 token/istek; yalnızca `get_task_context` +484 | [Ölçüldü] |
| Yerel model prompt tokenı | A 19 806 → B 5 870 (−%70) → D 4 621 | [Ölçüldü] |
| Bağlam motoru paket boyutu | 12k bütçede ~14,2–14,5k serileştirilmiş karakter, ~3,6k token | [Ölçüldü karakter; token Tahmin] |
| Bu devir raporunun yazımı | Ücretli model çağrısı yok (oturum modelinin kendisi hariç) | — |

Abonelik kullanım limitleri hakkında hiçbir iddia yoktur; abonelik sınırsız veya ücretsiz varsayılmamıştır.

---

## 12. Ürün kararı (32.2)

Ayrıntı: `FINAL_PRODUCT_DECISION_TR.md`.

### 12.1 Hedef kitle bazında değerlendirme (özet)

| Kitle | Kanıtlanan fayda | Kanıtlanan dezavantaj | Eksik kanıt | Sonuç |
|---|---|---|---|---|
| **Claude Code** | Yok (rc1: kalite aynı/biraz düşük, token tasarrufu yok) | Şema yükü +2 223 token; araç 1/15 seçildi; ilk semantik çağrıda soğuk indeks | Yalnızca `get_task_context` maruziyeti ve çok büyük depolar Claude Code'da ölçülmedi | Hedef bırakılmalı |
| **OpenJarvis** | qwen3.5:4b ile recall 0,02 → 0,35, prompt −%70, başarısızlık 4 → 0 | Medyan süre +5–8 s; mutlak kalite ≈0,35; iki cross-module görevde 0 | Grep'li native temel; başka depolar/modeller; held-out görevlerle ajan testi | Olumlu ama dar kanıt |
| **Küçük yerel modeller** | OpenJarvis ile aynı | Kalite motor kapsamıyla (≈0,5–0,7) sınırlı; doğal dil sorularında düşüş | 7–14B modeller, başka çerçeveler, gerçek kullanıcı görevleri; Aider repo map, LSP, çerçeve RAG'leri ile karşılaştırma | **Kanıtın en güçlü olduğu kitle; önerinin merkezi** |
| **Native depo aracı olmayan MCP istemcileri** | OpenJarvis bu sınıfta; fayda orada ölçüldü | — | Başka istemciler test edilmedi | C'nin ikinci ayağı, tek istemci kanıtı |
| **Büyük depo navigasyonu** | Sınırlı; en büyük test deposu 6 198 sembol / ~1 450 dosya | Soğuk indeks doğrusal büyüyor (OJ 6,5 dk); tavan sıralama kalitesi | 10k+ dosyalı depolar, artımlı indeks, çok dil (yalnız `.py`) | Kanıtlanmış avantaj yok |
| **Salt-okunur kod zekâsı** | Salt-okunur, sınırlı, deterministik; 80/80 MCP doğrulaması | — | Analiz modüllerinin çoğu MCP'ye açık değil, değerleri ölçülmedi | Kalite özelliği, tek başına ürün gerekçesi değil |
| **Güvenlik bilinçli erişim** | Bileşen bazında O_NOFOLLOW, symlink reddi, hassas/yok sayılan dosya hariç tutma, boyut sınırları, shell yok; testli | Bağımsız güvenlik denetimi yok | Rakiplerle karşılaştırma yok | C için güçlü destekleyici argüman |

### 12.2 Seçenekler

| Seçenek | Karar |
|---|---|
| A. Token optimizasyonuna devam | **Reddedildi.** Claude Code'da tasarruf yok; motor 0,85'e ulaşmadı; üç döngü doğrulamaya taşınan kazanç üretmedi. |
| B. Depo zekâsı kullanım alanına daralmak | Kısmen C'nin içinde; büyük depo ve salt-okunur analiz için ayrı avantaj kanıtı yok. |
| **C. Yerel modellere ve native depo aracı olmayan MCP istemcilerine yeniden konumlanmak** | **Seçildi.** Ölçülmüş ve anlamlı tek fayda burada (p ≈ 0,016, 9 görev). Önerilen maruziyet: istemcinin kendi araçları + yalnızca `get_task_context`. |
| D. Portföy projesi | C ile birlikte geçerli yan sonuç (dürüst raporlanmış negatif sonuç içeriyor). |
| E. Bakım modu | C'nin önerdiği iş biçimi buna yakın: yeni özellik yok, kanıt ve dokümantasyon. |

### 12.3 Hazırlanan ama ÇALIŞTIRILMAYAN ücretli protokol

| Başlık | İçerik |
|---|---|
| Amaç | Yerel modelde görülen "yalnızca `get_task_context`" etkisinin Claude Code'da görülüp görülmediğini test etmek |
| Görevler | 18 Aşama 31 held-out görevi (retrieval'da bir kez kullanıldı; ajan testinde ilk kez) |
| Koşullar | A: built-in Read/Grep/Glob; D: built-in + yalnızca `get_task_context`; C: yalnızca toolkit (4 kod aracı) |
| Tekrar | 2 → 18 × 3 × 2 = **108 çalıştırma** |
| Model | Claude Sonnet 5.5, `claude -p --strict-mcp-config` |
| Beklenen token | ≈5M girdi tokenı (çoğu önbellek okuması) **[Tahmin]** |
| Maliyet | **≈5 USD (±%50)** **[Tahmin]** (rc1: 45 çalıştırma ≈2,01 USD) |
| Süre | ≈2 saat **[Tahmin]** |
| Ön kayıtlı başarı ölçütü | D'nin A'ya göre kanıt recall'unda ≥ −0,02 **ve** medyan girdi tokenında ≤ 0,90× olması; biri tutmazsa Claude Code için negatif sonuç kesinleşir |
| Öneri | **Önerilmiyor**; rc1 sonucu nedeniyle beklenen bilgi değeri düşük. Açık onay olmadan çalıştırılmayacak. |

---

## 13. Eksik, atlanan veya sapma gösteren işler ve nedenleri

| İş | Durum | Neden |
|---|---|---|
| Held-out 0,85 hedefi | Ulaşılmadı | Sıralama kalitesi ve kelime dağarcığı uyuşmazlığı (§9.3) |
| Sorgu normalizasyonu / eşanlamlı sözlük | Uygulanmadı | Sızma riski, deterministik genel çözüm yok, döngü sınırı dolu |
| A2 kayıp dağılımı teşhisi | Yapılmadı | Kapsam/zaman; teşhis A0 ve odak üzerinde yapıldı |
| "Sığıyorsa sembolün tamamı" A2 varyantı (30.3.12 önerisi) | Uygulanmadı | Odak paketleme aynı kök nedeni hedefledi; döngüler bununla kullanıldı |
| Odak/çağrı genişletmesinin held-out'ta çalıştırılması | Yapılmadı (tasarım gereği) | Protokol: yalnızca A0 ve seçilen konfigürasyon held-out'ta çalıştırılır |
| Yerel model ajan testinde held-out görevler | Kullanılmadı | Retrieval held-out'unun bütünlüğünü korumak ve OpenJarvis dışı depolarda OpenJarvis ajanı kurulumu gerektirmemek için dev görevleri kullanıldı. Değer analizi "≥12 yeni görev" öneriyordu; **bu bir sapmadır.** |
| Grep'li rekabetçi native temel | Test edilmedi | OpenJarvis'te değişiklik gerektiriyor (salt-okunur kural) |
| Başka küçük model (7–14B) | Test edilmedi | Model indirmesi onay gerektiriyor |
| Elle iddia (claim) puanlaması / uydurma sayımı | Yapılmadı | Yalnızca kanıt aralığı ve sembol adı otomatik puanlandı |
| Esnek puanlayıcı | Pilot sonucunu gördükten sonra eklendi | Kesin puanlayıcı biçim nedeniyle 0 veriyordu; birincil ölçüt değiştirilmedi, esnek ikincil olarak raporlandı. Bir incelemeci bunu sonradan eklenen bir ölçüt olarak dikkate almalı. |
| Ücretli Claude Code doğrulaması | Çalıştırılmadı | Talimat gereği onay bekliyor; önerilmiyor |
| README'nin C konumlandırmasına göre güncellenmesi | Yapılmadı | Sahibin kararı bekleniyor |
| Bağımlılık açığı taraması (`pip-audit`) | Yapılmadı | Kurulum onay gerektiriyor |
| Bağımsız güvenlik denetimi | Yapılmadı | — |
| macOS / Windows yerel testleri | Yapılmadı | Yalnız Linux/WSL2 |

---

## 14. Değiştirilen ve yeni oluşturulan dosyalar

### 14.1 Görev 3 (`37701ba..51755d4`), kod/test/benchmark kodu **[Ölçüldü: git diff --stat]**

| Dosya | Değişiklik | Tür |
|---|---|---|
| `src/developer_toolkit/context/focus.py` | +189 (yeni) | Üretim kodu, deneysel, varsayılan kapalı |
| `src/developer_toolkit/context/call_expansion.py` | +241 (yeni) | Üretim kodu, deneysel, varsayılan kapalı |
| `src/developer_toolkit/context/budget.py` | ±71 satır (`focus=`, `focus_terms=` parametreleri; odak ve `match_windows` birbirini dışlar) | Üretim kodu; varsayılan yol değişmedi |
| `tests/test_stage31_experimental.py` | +240 (yeni, 13 test) | Test |
| `tests/test_grounded_tasks.py` | +31 (hash ve ayrıklık testleri) | Test |
| `tests/test_tool_probe.py` | +24 (3 test) | Test |
| `benchmarks/agent/tool_probe.py` | ±18 (`native_tools`) | Benchmark |
| `benchmarks/run_grounded_evaluation.py` | ±98 | Benchmark |
| `benchmarks/run_local_model_validation.py` | +254 (yeni) | Benchmark |
| `benchmarks/build_holdout_tasks.py` | +739 (yeni) | Benchmark |
| `benchmarks/diagnose_stage31.py` | +176 (yeni) | Benchmark |
| `benchmarks/summarize_stage31.py` | +104 (yeni) | Benchmark |
| `benchmarks/grounded_tasks.py` | ±2 (`final_holdout` split) | Benchmark |
| `benchmarks/grounded_tasks_holdout_stage31.json` | +1233 (yeni) | Veri |
| `benchmarks/grounded_tasks_manifest_stage31.json` | +25 (yeni) | Veri |
| `benchmarks/stage31_paraphrases_dev.json` | +23 (yeni) | Veri |
| `CLAUDE.md` | ±18 ("Latest phase" bölümü) | Belge |

Toplam bu dosyalarda 17 dosya, +3 469 / −17 satır. Tüm dal farkı (sonuç dosyaları dahil) 114 dosya, +489 796 / −17 satır; büyük kısmı JSON/JSONL sonuçları (`benchmarks/results/stage31/` 83 dosya, `stage32/` 4 dosya, `stage31-protocol-20261227.md`).

**Varsayılan MCP davranışında değişiklik yok:** araç listesi, açıklamalar, retrieval ve paketleme aynı.

### 14.2 Görev 3'te yeni belgeler (repo kökü)

`VALUE_PROPOSITION_ANALYSIS_TR.md`, `OPTIMIZATION_PROGRESS_TR.md`, `CONTEXT_ENGINE_QUALITY_GATE_TR.md`, `RETRIEVAL_ROOT_CAUSE_ANALYSIS_TR.md`, `OPTIMIZATION_EXPERIMENTS_TR.md`, `PERFORMANCE_AND_REGRESSION_REPORT_TR.md`, `LOCAL_MODEL_VALIDATION_TR.md`, `FINAL_PRODUCT_DECISION_TR.md`, `FINAL_OPTIMIZATION_REPORT_TR.md`; ve bu rapor (`CHATGPT_HANDOVER_REPORT_TR.md`, **commit edilmedi**).

### 14.3 Görev 1 (`f4998f7..37701ba`)

- Kaynak: `server.py`, `tools/code_search.py`, `retrieval/{embedding,model_identity,embedding_cache,cached_embedding}.py`, `DEVTOOLKIT_TOOLS` desteği.
- Testler: `test_{mcp,code_search,retrieval_embedding,model_identity,embedding_cache,cached_embedding,claude_code_ab}.py`.
- Betikler: `scripts/validate_mcp_tools.py` (yeni), `scripts/verify_semantic_mcp.py`, `benchmarks/run_claude_code_ab.py` (yeni), `benchmarks/summarize_claude_code_ab.py` (yeni).
- Belgeler: `README.md`, `RELEASE_NOTES.md`, `CLAUDE.md`, `COMPLETION_PROGRESS.md`, `FINAL_COMPLETION_REPORT_TR.md`, `pyproject.toml`/`uv.lock` (yalnız sürüm satırı).
- Ayrıca Stage 30.3.5–30.3.12'nin daha önce commit edilmemiş işi (`search_code`, paylaşılan kaynak kapsamı, olay günlüğü, deneysel paketleme, ajan izolasyonu, grounded değerlendirme, Celery görevleri, sonuçlar) ilk dört commit'te kaydedildi.

---

## 15. Testler, gerileme, performans ve güvenlik

### 15.1 Test sayıları **[Ölçüldü]**

| An | ruff | pytest |
|---|---|---|
| Oturum başı (`f4998f7` + commit edilmemiş iş) | Temiz | 1532 geçti, 0 başarısız, 0 atlandı |
| rc1 sonu (`37701ba`) | Temiz | 1571 geçti, 0 başarısız, 0 atlandı |
| A2 seçimi anı | Temiz | 1586 geçti |
| Görev 3 sonu (`51755d4`) | Temiz | **1589 geçti**, 0 başarısız |

Görev 3'te yeni testler: 13 (deneysel) + 2 (held-out manifest) + 3 (probe) = 18; 1571 + 18 = 1589. Mevcut testler gevşetilmedi. Bu devir raporu sırasında testler yeniden çalıştırılmadı (yalnız belge eklendi).

### 15.2 Gerileme

- A0 doğrulama satırları, Stage 30.3.10'da kaydedilen 72 satırla birebir aynı; fark yalnız zamanlama alanlarında ve o çalıştırmada açık olan availability rapor alanlarında. **[Ölçüldü]**
- Yeni seçenekler (`pack_context(focus=…)`, `expand_callees`) MCP araçlarına bağlı değil.

### 15.3 Hatalar ve düzeltmeler (Görev 3)

| Hata | Düzeltme |
|---|---|
| Görev dosyasında yanlış şema adı `grounded-tasks/1` | `grounded-retrieval-tasks/1` |
| `ClientSession.list_tools` overload'u belirsiz sembol | Gerekli sembollerden çıkarıldı |
| Teşhis betiğinde `KeyError 'truncated'` | Seçim meta verisine `truncated`/`parse_errors` eklendi |
| ruff PIE808, I001 | Düzeltildi |
| Frozen `TaskFile`'a atama | `dataclasses.replace` |
| Odak penceresi bağ-kırma hatası (birim testiyle bulundu) | Düzeltildi; dev ↑, val ↓ (aşırı uyum sinyali olarak raporlandı) |
| Pilot 1 probe hatası | `native_tools` parametresi |
| Kesin puanlayıcının biçime duyarlılığı | İkincil `lenient_score` |
| A grubunda 4 Ollama 400 | Gerçek başarısızlık; 0 sayıldı, düşürülmedi |

### 15.4 Performans (indeks maliyeti, `benchmarks/measure_index_cost.py`, her ölçümde yeni önbellek ve ayrı süreç, tek tekrar, ±%10 oynayabilir) **[Ölçüldü]**

| Korpus | Temsil | Doküman | Gömme parçası | Soğuk build | Sıcak build | Tepe RSS | Önbellek |
|---|---|---|---|---|---|---|---|
| OpenJarvis | sembol | 6 198 | 6 679 | 384 s | 6,7 s | 524 MiB | 26,7 MiB |
| OpenJarvis | pencere W40/10 | 6 198 | 7 422 | 391 s | 7,0 s | 594 MiB | 29,6 MiB |
| Celery | sembol | 3 617 | 3 717 | 135 s | 2,7 s | 298 MiB | 14,9 MiB |
| Celery | pencere W40/10 | 3 617 | 3 748 | 179 s | 2,8 s | 306 MiB | 15,0 MiB |
| MCP SDK 1.30 | sembol | 1 073 | 1 149 | 46 s | 0,8 s | 124 MiB | 4,6 MiB |
| MCP SDK 1.30 | pencere W40/10 | 1 073 | 1 177 | 41 s | 0,8 s | 128 MiB | 4,7 MiB |

Sorgu gecikmesi (sıcak): sorgu gömme medyan 56–64 ms; vektör arama medyan 4–17 ms, en yüksek ≤39 ms. Uçtan uca p95 (held-out 12k): semantik 0,17 s, A2 0,17 s, BM25 0,03 s, lexical 2,76 s (her sorguda dosya sistemi taraması); odak paketleme 0,22–0,25 s. Hepsi 2 s eşiğinin altında.

Pencere temsili ek gömme yükü: OpenJarvis %11, Celery %1. Celery soğuk build'deki +44 s farkın bir kısmı Ollama değişkenliği olabilir. **[Hipotez]** OpenJarvis'te soğuk build 6–7 dakika ve MCP sunucusunda ilk semantik çağrının içinde geçiyor (bilinen kısıt).

### 15.5 Güvenlik bulguları

- **Doğrulanan korumalar (rc1, 80 stdio kontrolü) [Ölçüldü]:** yol geçişi, mutlak yol, symlink (dosya, dizin, arama kapsamı), dot dosyaları, hassas adlar (harf duyarsız), yok sayılan dizinler, NUL bayt, boyut sınırı, şema dışı girdi. Hiçbir çıktıda gizli işaretçi sızmadı.
- Alt süreç: `shell=True`, `eval`/`exec`, `pickle` yok. Tek alt süreç git araçlarında (MCP'de açık değil): sabit argüman listesi, 15 s zaman aşımı, temizlenmiş ortam.
- Gömme istekleri yalnız `127.0.0.1`'e; proxy ve yönlendirme engelli. Önbellek dosyası 0600, dizini 0700, `O_NOFOLLOW`.
- Yeni Aşama 31 kodu yalnız `read_source_text`/`validate_source_path` ile okuyor; hassas dosya (`.env.py`) paketlenmiyor (test), symlink'li kaynak takip edilmiyor (test), kod çalıştırılmıyor (yalnız AST), belirsiz çağrı kenarları uydurulmuyor.
- Yerel model deneyi kopyada çalıştı; OpenJarvis kodu ve `~/.openjarvis` değiştirilmedi. Toolkit, kullanıcının varsayılan gömme önbelleğini kopya üzerinde ısıttı; içerik aynı olduğundan yeni yazım olmadı (6 679/6 679 önbellek isabeti). **[Ölçüldü]** Bu, "deneylerde scratch önbellek kullan" kuralından küçük bir sapmadır (yerel ajan deneyinde MCP sunucusu varsayılan önbelleği kullandı).
- Düşük önem: `get_system_info` hostname açıyor; `calculate_hash` girdisi yalnız MCP mesaj boyutuyla sınırlı.
- Prompt injection: araç açıklamaları kaynak kodu güvenilmeyen veri olarak işaretliyor; istemci modelin davranışını garanti etmez.
- Bağımlılık taraması yapılmadı; bağımsız denetim yok. **Bilinen kritik açık yok.**

---

## 16. Git durumu

### 16.1 Dallar **[Ölçüldü, rapor yazılırken]**

| Dal | HEAD | Not |
|---|---|---|
| `main` | `f4998f7` | Dokunulmadı |
| `release/v1.0-completion` | `37701ba` | v1.0.0rc1; dokunulmadı |
| `optimization/phase-31` (etkin) | `51755d4` | `37701ba` üzerinden 15 commit |

Push, merge, tag **yapılmadı**. Uzak depoya hiçbir şey gönderilmedi.

### 16.2 Commit geçmişi (`f4998f7..HEAD`, 2026-12-27, saat +03:00)

| Saat | Commit | Mesaj |
|---|---|---|
| 12:49:19 | `933c64d` | feat: add search_code, shared source scope, event log and experimental context packing |
| 12:49:19 | `6f130fb` | bench: add agent isolation, grounded retrieval evaluation and Celery tasks |
| 12:49:19 | `3cce0ac` | bench: record Stage 30.3.6-30.3.12 results and reports |
| 12:49:19 | `9a4595c` | docs: add project instructions for agents |
| 12:52:01 | `4a075bf` | fix: retry transient Ollama failures during embedding and identity checks |
| 12:57:06 | `ad8211e` | fix: send tool results as plain text and accept a file scope in search_code |
| 12:59:40 | `b17032d` | fix: recover from a corrupt embedding cache instead of failing every semantic call |
| 13:01:36 | `7b34148` | docs: add README with install, Claude Code setup, tools and limitations |
| 13:02:01 | `0373c11` | release: version 1.0.0rc1 and release notes |
| 13:05:35 | `3c5821b` | bench: re-measure OpenJarvis symbol/W40 index cost with the retry fix |
| 13:06:04 | `906e119` | bench: record stdio validation of all 12 MCP tools (80/80 checks) |
| 13:09:40 | `39323c2` | docs: update project instructions for v1.0.0rc1 |
| 13:15:58 | `7eaf953` | bench: record Claude Code A/B (Sonnet, 15 dev tasks) and add toolkit-only condition |
| 13:16:59 | `c1b83e3` | feat: optional DEVTOOLKIT_TOOLS allowlist for exposed tools |
| 13:19:53 | `2acbcae` | bench: record Claude Code toolkit-only condition (C) and summaries |
| 13:20:05 | `2a2b52e` | docs: report measured Claude Code results without overstating benefits |
| 13:22:13 | `bdc3ddc` | bench: confirm default retrieval unchanged on OpenJarvis dev (112/112 rows) |
| 13:23:33 | `37701ba` | docs: add Turkish final completion report — **rc1 sonu** |
| 13:37:47 | `252b3cd` | docs: add value proposition root-cause analysis (Turkish) — **Görev 2** |
| 13:43:33 | `cd90daa` | bench: freeze Stage 31 final held-out set (18 tasks, 3 repositories) |
| 13:44:18 | `7d29331` | docs: pre-register Stage 31 metrics, thresholds and progress log |
| 14:11:38 | `18e688b` | feat(experimental): focus packing and callee expansion; Stage 31 dev/val results |
| 14:11:54 | `1f66372` | bench: --repository filter for multi-repository task files |
| 14:11:59 | `f868edc` | bench: fix --repository filter on frozen TaskFile |
| 14:12:17 | `8d7163f` | docs: progress before held-out run |
| 14:15:30 | `79bd231` | bench: Stage 31 final held-out results (single run): A0 and selected A2 |
| 14:17:30 | `b90848c` | bench: local-model validation driver (OpenJarvis, native vs toolkit) |
| 14:19:36 | `01f3595` | docs: Stage 31 quality gate, root-cause and experiment reports (Turkish) |
| 14:24:26 | `5a8d4b4` | bench: Stage 31.7 paraphrase robustness on development tasks |
| 14:26:23 | `cf39cca` | bench: accept declared native tools in the probe; lenient secondary scorer |
| 14:27:45 | `1c165b5` | docs/bench: progress and second local pilot |
| 14:56:23 | `6f6e49f` | bench: Stage 32.0 local-model A/B/C results (81 runs); group D for 32.1; performance report |
| 15:09:33 | `51755d4` | docs: Stage 32 local-model, product decision and final optimization reports |

### 16.3 Çalışma ağacı

Rapor yazılmadan önce **temiz**. Bu raporun eklenmesinden sonra tek izlenmeyen dosya `CHATGPT_HANDOVER_REPORT_TR.md` olacak; commit edilmedi (proje kuralı: açık onay olmadan commit yok — önceki commit'ler görevlerin açık talimatıyla yapılmıştı).

Scratch'te (oturuma özel, kalıcı değil): `s31-cache.sqlite3` (deney önbelleği), `ojcopy/` (OpenJarvis `70643a08` arşiv kopyası, ~107 MB), yardımcı betikler, başka ifadeli görev dosyaları. Depoda değiller.

---

## 17. Gerçek yürütme süresi

| Dönem | Kaynak | Süre |
|---|---|---|
| İlk commit → rc1 sonu | Commit zaman damgaları 12:49:19 → 13:23:33 | ≈34 dk **[Ölçüldü, commit saatleri]** |
| rc1 öncesi çalışma (kurtarma, testler, ilk düzeltmeler) | Commit'ten önce; başlangıç saati kaydedilmedi | **Bilinmiyor** |
| Görev 2 | 13:23:33 → 13:37:47 | ≈14 dk |
| Görev 3 | 13:37:47 → 15:09:33 | ≈1 sa 32 dk |
| İlk commit → son commit | 12:49:19 → 15:09:33 | **≈2 sa 20 dk** |

Hesaplama süreleri (yaklaşık, kayıtlardan): retrieval çalıştırmaları her biri birkaç dakika; indeks maliyeti ölçümleri ≈8 dk; 108 yerel deney çalıştırması medyan 16–23 s/çalıştırma, toplam ≈45 dk **[Tahmin]**; Claude Code A/B/C (rc1) çalıştırma başına ≈1 dk **[Tahmin]**. Önceki raporda geçen "13:25–15:15, ≈2 saat" ifadesi yalnız Görev 2–3 için yaklaşık değerdir.

---

## 18. Kalan teknik sorunlar

1. **Retrieval kalitesi tavanı:** held-out 12k'da en iyi 0,704; 24k'da 0,75. Darboğaz sıralama (ilk 20 sembol dışındaki kanıt paketlenemiyor) ve kelime dağarcığı uyuşmazlığı.
2. **Ürün varsayılanı (semantik A0) en sağlam seçenek değil:** RRF doğrulama ve held-out'ta daha iyi (+0,10 / +0,12), ama varsayılanı değiştirmek yeni bir held-out gerektiriyor.
3. **Soğuk indeks** ilk semantik çağrının içinde (OpenJarvis'te 6–7 dk); artımlı/kalıcı indeks yok; dosya değişince otomatik güncellenmiyor.
4. **Yalnız Python** desteği.
5. **Modüller arası izleme** görevlerinde tek atışlık retrieval yapısal olarak zayıf; çağrı grafiği tek başına yardımcı olmadı.
6. `DEVTOOLKIT_TOOLS` FastMCP'nin özel `_tool_manager` alanına bağlı (`mcp<2` sabiti).
7. Yeniden deneme sayısı indeks istatistiklerinde görünmüyor.
8. 7 dosya `ruff format` açısından biçimsiz (önceden beri).
9. PyPI paketi yok; yalnız checkout'tan çalışıyor.
10. Deneysel kod (odak, çağrı genişletme, A1/A2/B/C) bakım yükü oluşturuyor; varsayılan kapalı ama kod tabanında.

---

## 19. Bilinen sınırlamalar ve doğrulanmamış varsayımlar

### 19.1 Sınırlamalar

- **Yazar yanlılığı:** bütün görev setleri (dev, val, held-out, başka ifadeler, yerel model görevleri) toolkit'i geliştiren ajan tarafından yazıldı. Held-out önceden denenmedi ama kör değil.
- **Doğrulama seti daha önce görülmüştü** (Stage 30.3.10); A2 o aşamada tanımlanmıştı. Seçim adımı tamamen temiz değil.
- **Küçük örneklemler:** retrieval n=15–18; yerel model 9 görev (temperature 0 nedeniyle tekrarlar neredeyse aynı); Claude Code hücre başına tek çalıştırma.
- **Tek yerel model** (qwen3.5:4b), **tek ajan çerçevesi** (OpenJarvis), **tek depo** (OpenJarvis) ajan testinde.
- **Zayıf native temel:** OpenJarvis'te grep/glob aracı yok.
- **Puanlayıcılar:** kesin puanlayıcı biçime duyarlı; esnek puanlayıcı sonradan eklendi. İddia içeriği ve uydurmalar elle puanlanmadı.
- **Görev türü:** hepsi "açıkla ve kaynak göster" soru-cevabı; değişiklik/hata ayıklama/çok adımlı geliştirme yok.
- **Ölçek:** en büyük depo ~1 450 Python dosyası.
- **Tek makine, tek tekrar** performans ölçümleri.
- **Platform:** yalnız Linux/WSL2.

### 19.2 Doğrulanmamış varsayımlar ve hipotezler

| İddia | Durum |
|---|---|
| Grep'li bir native temel, yerel modeldeki farkı küçültür | [Hipotez] |
| Yerel modeldeki kazanç, araç döngüsü yönetim yükünün kalkmasından gelir | [Hipotez, davranış gözlemi] |
| Sonuç 7–14B modellere veya başka çerçevelere genellenir | [Doğrulanmadı] |
| Claude Code'da yalnız `get_task_context` maruziyeti medyan token oranını ~1,05–1,08'e indirir | [Tahmin, ölçülmedi] |
| Claude'un built-in araçları tercih etmesinin nedeni eğitimde tanıdıklık | [Hipotez] |
| Teorik Claude Code tasarruf tavanı ~%42 | [Tahmin] |
| Sorgu normalizasyonu kelime dağarcığı kaybını giderir | [Hipotez] |
| MCP SDK'daki A2 üstünlüğü genel bir A2 avantajıdır | [Doğrulanmadı; depolar arası tutarsız] |
| "110 çalıştırmada kaynak bütünlüğü" | [Doğrulanmadı; ham sayım 112 çıkarım/108 deney, §10.6] |
| Ücretli protokol maliyeti ≈5 USD | [Tahmin, ±%50] |

---

## 20. Projenin mevcut faydasına objektif değerlendirme

1. **Mühendislik kalitesi yüksek.** Güvenli, sınırlı, salt-okunur bir MCP sunucusu; 1589 test, 80/80 stdio doğrulaması, dikkatli ön kayıtlı değerlendirme altyapısı. Bu kısım "release candidate" düzeyinde. **[Ölçüldü]**
2. **Asıl değer önermesi ("daha az bağlam, daha az araç çağrısı") güçlü ajanlar için çürütüldü.** Claude Code + Sonnet'te tasarruf yok; toolkit nadiren seçiliyor; tek atışlık motor (0,57) Claude'un kendi grep/read döngüsünün (0,95) çok altında. **[Ölçüldü, n=15, tek tekrar]**
3. **Bağlam motoru kendi kalite hedefine ulaşmadı** ve üç döngülük optimizasyon doğrulamaya taşınan kazanç üretmedi. Bu, ilerideki retrieval yatırımının getirisi hakkında olumsuz bir sinyal. **[Ölçüldü]**
4. **Tek ölçülmüş pozitif kullanım:** zayıf native araçlı küçük yerel model. Orada etki büyük ve istatistiksel olarak tutarlı (7/0/2, p ≈ 0,016), ama mutlak kalite düşük (≈0,35) ve kanıt dar (tek model, tek depo, 9 dev görevi, zayıf temel). **[Ölçüldü]**
5. **Net hüküm:** Proje bugün genel amaçlı bir "ajan için bağlam optimizasyonu" ürünü olarak savunulamaz. Savunulabilir dar konum: "küçük yerel modeller ve native depo aracı olmayan MCP istemcileri için güvenli, sınırlı, tek çağrılık Python bağlam aracı" — bu da bağımsız doğrulama gerektiriyor. Harcanan emek devam gerekçesi değildir.

---

## 21. Önerilen sonraki adımlar (öncelik sırasıyla)

| # | Adım | Maliyet | Onay gerekir mi | Gerekçe |
|---|---|---|---|---|
| 1 | **README'yi C konumlandırmasına göre güncellemek**; önerilen ayarı (`DEVTOOLKIT_TOOLS=get_task_context`, gerekirse `extract_source`) ve ölçülen sınırları belgelemek; Claude Code için tasarruf iddiası yapmamak | Düşük, yalnız belge | Sahibin kararı | Ölçülmüş kanıtla uyumlu konum |
| 2 | **Rekabetçi yerel temel:** grep/glob aracı olan bir native temelle (ör. OpenJarvis'e eklenen yerel grep aracı veya kendi basit ajan döngüsü) A vs D'yi tekrarlamak | Orta, yerel | OpenJarvis'te değişiklik → evet | C önerisinin en zayıf halkası temel gücü |
| 3 | **Bağımsız held-out:** başka bir kişinin (veya araçtan bağımsız sürecin) yazdığı ≥20 görev; RRF'yi varsayılan aday olarak A0 ve A2 ile önceden kayıtlı biçimde karşılaştırmak | Orta, yerel | Hayır (yalnız yerel hesaplama) | Yazar yanlılığını gidermek; varsayılan seçimi temize çıkarmak |
| 4 | **Başka küçük model (7–14B)** ve mümkünse başka bir ajan çerçevesiyle tekrar | Orta | Model indirme → evet | Genellenebilirlik |
| 5 | **Ajan testinde elle iddia/uydurma puanlaması** | Düşük–orta | Hayır | Eksik bağlamın küçük modelde uydurmayı artırıp artırmadığı |
| 6 | Dalların `main`'e alınması ve/veya rc1 etiketlenmesi | Düşük | **Evet** | Sahibin kararı |
| 7 | Bakım: yeniden deneme sayısını istatistiklere eklemek, `pip-audit` (onaylı), artımlı indeks değerlendirmesi | Düşük–orta | `pip-audit` kurulumu → evet | Operasyonel kalite |
| — | **Önerilmeyen:** daha fazla token optimizasyonu döngüsü (A); ücretli Claude Code protokolü (§12.3); araç açıklamalarına yönlendirici ifade eklemek; dev setinde ayar yapmaya devam etmek | — | — | Ölçülen sonuçlar ve aşırı uyum sinyali |

**Durma kriteri önerisi:** Adım 2'de grep'li temele karşı D'nin ön kayıtlı eşleştirilmiş karşılaştırmada anlamlı kazanç göstermemesi ve adım 3'te hiçbir konfigürasyonun 12k'da 0,75'i aşmaması durumunda, bağlam motoru geliştirmesi durdurulup proje güvenli kod erişimi sunucusu olarak bakım moduna (E) alınmalı.

---

## 22. Kaynak belgeler dizini

| Dosya | İçerik |
|---|---|
| `CLAUDE.md` | Proje kuralları, mimari, OpenJarvis izolasyon gerçekleri, faz özetleri |
| `FINAL_COMPLETION_REPORT_TR.md`, `COMPLETION_PROGRESS.md`, `README.md`, `RELEASE_NOTES.md` | Görev 1 (rc1) |
| `VALUE_PROPOSITION_ANALYSIS_TR.md` | Görev 2 |
| `OPTIMIZATION_PROGRESS_TR.md` | Görev 3 ilerleme günlüğü |
| `benchmarks/results/stage31-protocol-20261227.md` | Ön kayıtlı protokol ve seçim kaydı |
| `CONTEXT_ENGINE_QUALITY_GATE_TR.md` | Held-out sonuçları ve kapı kararı |
| `RETRIEVAL_ROOT_CAUSE_ANALYSIS_TR.md` | Teşhis |
| `OPTIMIZATION_EXPERIMENTS_TR.md` | Üç döngü |
| `PERFORMANCE_AND_REGRESSION_REPORT_TR.md` | İndeks maliyeti, gecikme, gerileme, dayanıklılık, güvenlik |
| `LOCAL_MODEL_VALIDATION_TR.md` | Yerel model A/B/C/D |
| `FINAL_PRODUCT_DECISION_TR.md` | Hedef kitle değerlendirmesi, seçenekler, ücretli protokol |
| `FINAL_OPTIMIZATION_REPORT_TR.md` | Görev 3 özet raporu |
| `benchmarks/results/stage-30.3.10-12-report-20261206.md` | Önceki aşama (A1/A2/B/C) |
| `benchmarks/results/stage31/`, `benchmarks/results/stage32/` | Ham sonuçlar |
| `benchmarks/results/claude-code-{ab,c}-sonnet-20261227.jsonl` | Claude Code ham sonuçları |

**Yeniden üretim komutları:**

```bash
cd ~/AI/developer-toolkit-mcp
uv run ruff check src tests benchmarks scripts
uv run python -m pytest -q
# dev değerlendirmesi (yerel gömmeler, ajan yok; scratch önbellek kullanın)
PYTHONPATH=src:benchmarks uv run python benchmarks/run_grounded_evaluation.py \
  --workspace ~/AI/OpenJarvis --tasks benchmarks/grounded_tasks_development.json \
  --label <etiket> --output benchmarks/results/<dosya>.json --cache-path <scratch>.sqlite3
# A2: --representation window --window-lines 40 --window-overlap 10 --match-windows
# held-out yalnızca --allow-final-holdout --repository <ad> ile (ZATEN BİR KEZ KULLANILDI; üzerinde ayar yapmayın)
```
