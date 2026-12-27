# Aşama 30.3.10–30.3.12 — Context Engine V2 deneysel uygulama ve ablasyonlar (2026-12-06)

Yalnızca erişim (retrieval) değerlendirmesidir: ajan deneyi yok, üretim varsayılanları değişmedi.
Görev sayıları küçüktür: 15 geliştirme, 18 doğrulama görevi. Ortalamalar yalnızca tanımlayıcıdır,
istatistiksel sonuç değildir.

## 1. Kimlikler ve veri setleri

| Öğe | Değer |
|---|---|
| Toolkit | HEAD `f4998f7` + commit edilmemiş değişiklikler |
| OpenJarvis | `70643a080198bac69313ba14b8c02759a6ba1918` (değiştirilmedi) |
| Celery | `v5.6.3` = `3f4d8d795ad128bd7430cc5dc174a802cded425c`, BSD-3-Clause, `~/AI/celery`, temiz; kurulmadı, çalıştırılmadı |
| Celery boyutu | çalışma ağacı 8,2 MB (`.git` hariç); 414 `.py` dosyası; `celery/` paketi 161 dosya, 1.459.309 bayt; indekslenen 3.617 sembol / 3.717 parça |
| Gömme modeli | `nomic-embed-text:latest`, digest `0a109f42…`, 768 boyut |

Veri setleri:

| Dosya | Bölüm | Görev | SHA-256 |
|---|---|---|---|
| `grounded_tasks_celery_development.json` | geliştirme | 6 | `d32e3f61…` |
| `grounded_tasks_celery_validation.json` | doğrulama, **donduruldu** | 9 | `e055dfa2…` |
| `grounded_tasks_development_supplement.json` | OpenJarvis geliştirme (NL boşluğu) | 2 | `7c89c19b…` |
| `grounded_tasks_development.json` | geliştirme (değişmedi) | 7 | `5c69098d…` |
| `grounded_tasks_validation.json` | doğrulama (değişmedi, donmuş) | 9 | `d42d1d21…` |

Dondurma kaydı `grounded_tasks_manifest_stage30310.json` içindedir; eski manifest değişmedi.

**Celery görev kapsamı:**
- doğal dil keşfi (dev 1, val 1)
- tam sembol arama (1 / 1)
- büyük fonksiyon (1 / 2)
- benzer uygulamalar (0 / 1)
- yapılandırma (1 / 0, ikincil 2)
- modüller arası iz (0 / 1, ikincil 1)
- retry ve hata yönetimi (1 / 2)
- güvenlik (1 / 1)

**Doğrulama yöntemi:**
- Her sembol, aralık, anchor ve iddia–kanıt bağı `grounded_tasks.py` ile kaynağa karşı doğrulandı; üç dosya da hatasız.
- Satır aralıkları elle değil, kaynaktaki anchor metinlerinden betikle hesaplandı.
- Doğrulama ile geliştirme bölümleri gerekli sembol paylaşmıyor; bunu bir test zorluyor.

**Bağımsızlık:**
- Celery doğrulama seti, Celery üzerinde hiçbir yöntem çalışmadan önce donduruldu.
- Ayarlamada kullanılmadı, ama **kör ya da bağımsız değil**: etiketleri toolkit'i geliştiren yazdı. Bilinen yakınlıklar manifestte listeli.

## 2. Uygulama mimarisi

Tüm seçenekler isteğe bağlıdır; varsayılanlar üretim davranışıdır.

### A — pencere temsili (`retrieval/windows.py`, `SemanticRetrievalEngine(representation="window")`)
- Tek gömme girdisine (≤ 4000 karakter) sığan semboller, sembol modundaki **birebir aynı metinle** temsil edilir; böylece önbellek yeniden kullanılır.
- Daha büyük semboller, kendi satırları üzerinde (iç içe sembol aralıkları hariç) örtüşen, satır hizalı pencerelere bölünür. Seçilen boyut 40 satır / 10 örtüşme.
- **Kayıpsızlık:**
  - 6000 karakterlik sessiz kesim pencere modunda yok.
  - İndekslenen sembollerdeki her boş olmayan satır en az bir pencerede yer alır. Test edildi; tek istisna, iç içe sembollerin dekoratör satırları (bunlar child'a atfedilir; AST aralığı da def satırında başlar).
- **Pencere metni:**
  - Başlıkta dosya, sembol, tür, imza (≤ 300 karakter), docstring (≤ 300 karakter) ve `Window v1: lines a-b of s-e` yer alır.
  - Sürüm metnin içinde olduğundan içerik adresli önbellek anahtarı biçim değişince otomatik değişir.
- **Uzun satırlar:** sınırı aşan tek bir satır parçalara bölünür ve `partial_line=True` ile işaretlenir.
- **Erişim:**
  - En iyi pencerenin kimliği ve satır aralığı arama → aday hattı boyunca korunur (`match_start_line`, `match_end_line`, `match_window`).
  - Sembolün kendi aralığı (`line`, `end_line`) değişmez.
- **Kaynak okuma:** aynı güvenli ve sınırlı okumadan gelir (`collect_documents(keep_source_lines=True)`), yeni bir dosya okuyucu yok.

### A2 — eşleşen pencere paketleme (`pack_context(match_windows=True)`)
- Sembol başı yerine eşleşen pencere çıkarılır.
- Parça `partial_symbol=True` ve `symbol_lines` taşır; pencere tam sembol gibi gösterilmez.

### B — çeşitliliğe duyarlı paketleme (`pack_context(strategy="diverse", diversity=DiversityConfig(...))`)
- Etkin konum = sıra konumu + dosya cezası × o dosyadan paketlenmiş parça sayısı + aile cezası × aynı üst sembol ailesinden parça sayısı + artık cezası × zaten kapsanmış satır oranı.
- Yalnız konum kullanılır; farklı sıralayıcıların ham skorları karşılaştırılmaz.
- Kota yok; deterministik.
- Bütçe, dosya başı sınır, boş parça ve satır eşlemesi kuralları değişmedi.

### C — kanıt erişilebilirliği raporu (`context/availability.py`, `build_context(availability_report=True)`)
- **Seçilenler:** parça başına sıra, ham kosinüs, satırlar, `symbol_lines`.
- **Atlananlar:** en fazla 10 aday (sınır en çok 25), adlar ≤ 160 karakter, rank sırasında, toplam sayı ile.
- **Sınırlar:** `limited`, kalan karakter, parça sınırı, kırpılmış parçalar, atlanan, boş ve hatalı aralıklar.
- **İndeks bilgisi:** temsil, nesil, `built_at`, yaş ve tazelik notu.
- **Yan bilgiler:** "kosinüs kalibre değildir, güven değildir" notu ve "yeterlilik iddia etmez" uyarısı.
- Compact çıktıya yalnız istenirse eklenir. MCP araç şemaları ve çıktıları değişmedi.

### Diğer
- **Sürücü** (`run_grounded_evaluation.py`): `--representation`, `--match-windows`, `--packing`, `--diversity`, `--availability`, `--cache-path`, `--latency-repeats` seçenekleri eklendi. Depo adı görev dosyasından okunuyor. Rapor doğruluk denetimi ve bellek ölçümü yapılıyor.
- **Yeni betikler:** `measure_index_cost.py` (soğuk/sıcak inşa, RSS, sorgu gecikmesi) ve `compare_grounded_evaluations.py`.

## 3. Deney protokolü ve dondurma

- Protokol (`stage-30.3.10-12-protocol-20261206.md`) sonuçlardan önce yazıldı.
- Seçim yalnız geliştirme verisiyle yapıldı ve `stage-30.3.10-12-frozen-configurations-20261206.json` dosyasına donduruldu (SHA `4d08f250…`); bundan sonra doğrulama çalıştırıldı.
- **Pencere:** 40/10 seçildi. Ölçüt A2'nin 8k+12k ortalama kanıt kapsamıydı: W40 0,606, W80 0,514.
- **Çeşitlilik:** (1, 1, 10) seçildi (0,472; diğerleri 0,454 ve 0,411). **Üçü de A0'ın (0,484) altındaydı.** Bu ayar, B'yi önceden kayıtlı biçimde test etmek için seçildi, işe yaradığı için değil.
- Doğrulamadan sonra hiçbir ayar değiştirilmedi.

Tüm konfigürasyonların ortak koşulları: semantik sıralayıcı, aday sınırı 50, `max_chunks` 20, dosya başı sınır min(8000, bütçe), aynı kapsam ve bağımlılık genişletmesi. Celery'de `src/` olmadığı için bağımlılık durumu `source_root_missing`; bu üretimle aynıdır ve paketlemeyi etkilemez.

## 4. Doğruluk kabul kriterleri

Bütün çalıştırmalarda (37 değerlendirme dosyası, 900 semantik satır):

| Kriter | Sonuç |
|---|---|
| Bütçe ihlali | **0** |
| Dosya başı ihlal | **0** (testlerde parametrik olarak doğrulandı) |
| Boş parça | **0** |
| Satır eşlemesi | Parça içeriğinin kaynak satırlarına eşitliği testlerde doğrulandı |
| Parity (12k, sürücü = `build_context` aynı seçeneklerle) | Tüm çalıştırmalarda True |
| Rapor doğruluk problemi (`check_availability`) | **0** |
| Varsayılan hat | Önceki post-fix temel çizgiyle 112/112 satır özdeş |
| Yeniden üretilebilirlik | Yeniden başlatmadan sonra önbellek sıfırdan kuruldu; OpenJarvis doğrulama A0 36/36 satır özdeş |
| Güvenli erişim | Yeni okuyucu yok; pencere kaynakları aynı `open_workspace_file` okumasından |

## 5. Sonuçlar — kanıt satır kapsamı (ortalama; 4k / 8k / 12k / 24k)

### Geliştirme (ayarlama burada yapıldı)

| Set | A0 | A1 | A2 | B | A2B |
|---|---|---|---|---|---|
| OJ dev (7) | .31/.35/.39/.46 | .27/.39/.39/.48 | **.42/.46/.55/.55** | .32/.35/.41/.48 | .37/.43/.50/.55 |
| OJ ek NL (2) | .17/.17/.37/.54 | .17/.21/.21/.25 | .17/.17/.61/.61 | .17/.17/.17/.54 | .17/.17/.40/.61 |
| Celery dev (6) | .53/.65/.69/.80 | .53/.59/.63/.75 | **.65/.70/.89/.89** | .50/.65/.71/.71 | .62/.70/.76/.87 |

### Doğrulama (dondurulmuş, tek çalıştırma)

| Set | A0 | A1 | A2 | B | A2B |
|---|---|---|---|---|---|
| OJ val (9) | .14/.18/.18/.25 | .10/.11/.14/.19 | .10/**.28/.29/.42** | .11/.18/.18/.24 | .10/.28/.29/.42 |
| Celery val (9) | .13/.51/.58/.60 | .13/.51/.60/.62 | **.40/.58**/.59/.59 | .13/.55/.58/.60 | .45/.58/.59/.59 |

### Sıralama metrikleri (semantik)

| Set | Metrik | A0 | A1 = A2 |
|---|---|---|---|
| OJ dev | R@10 | 0,57 | 0,79 |
| OJ dev | MRR | 0,77 | 0,89 |
| OJ val | R@50 | 0,61 | 0,76 |
| OJ val | MRR | 0,26 | 0,38 |
| Celery val | MRR | 0,52 | 0,58 |
| Celery dev | R@10, MRR | değişmedi | değişmedi |
| OJ ek NL | R@10, MRR | değişmedi | değişmedi |

B paketleme seçeneğidir, sıralamayı değiştirmez.

### Hedef sembol kapsamı (12k)
- OJ val: A0 0,28 → A2 0,44.
- Celery val: A0 0,78 → A2 0,82.

### Hard-negative karakter oranı (bütçe ortalaması)
- OJ dev: A0 0,135; A1 0,042; A2 0,081; B 0,116; A2B 0,084.
- Doğrulamada tüm konfigürasyonlarda düşük: OJ 0,00–0,001; Celery 0,011–0,026.
- A2 Celery'de A0'dan yüksek (0,026 / 0,014).

## 6. Ablasyon yorumu

**A1 → A2: eşleşen pencere paketlemenin koşullu katkısı.**
- A1, pencere indeksiyle sıralamayı iyileştiriyor ama sembol başını paketlediği için kapsamı çoğu yerde düşürüyor. OJ val her bütçede A0'ın altında; OJ ek NL 24k'de .54 → .25.
- Kazancın neredeyse tamamı A2'nin eşleşen pencereyi paketlemesinden geliyor. Bu tam faktöriyel bir ablasyon değil: A2 pencere indeksi olmadan çalışamaz.

**Büyük fonksiyon kategorisi (asıl hedef) en net iyileşme.**
- Geliştirme 12k: .08 → .86.
- Doğrulama 12k: .25 → .61.
- Görev örnekleri:
  - `_invoke_agent_impl`: 0,16 → 1,00.
  - Celery `apply_async` eager dalı: 0,00 → 0,72.
  - `trace_task` EncodeError: 0,00 → 0,54.
  - OJ `ToolExecutor.execute` (val): sıra None → 5, kapsam 0,00 → 0,91.
- Bu iyileşme Celery'ye de aktarıldı.

**A2'nin gerilemeleri** (iyileşmeler kadar önemli):
- `cel_val_retry_max_retries`: 8k–24k'de 1,00 → 0,25. Kanıt `Task.retry` içinde üç bölgeye yayılmış. Eskiden sembol bütünüyle paketleniyordu, şimdi yalnız tek pencere.
- `oj_dev_cross_http_redirect_ssrf`: 0,44 → 0,26 (8k–24k).
- `oj_dev_cross_prompt_tokens_telemetry`: 24k'de 0,58 → 0,23.
- `oj_val_config_loop_guard_limits`: 24k'de 0,47 → 0,19.
- `oj_dev_similar_ollama_retry_without_tools`: 4k–8k'de 0,46 → 0,24–0,28.
- Tam sembol `oj_val_exact_token_bucket`: 4k'de 0,86 → 0,57 (A1 ve A2).
- Doğrulama hata/güvenlik kategorisi 12k'de .47 → .32.
- **Ortak neden 1:** bütçe yeterliyken bile yalnız en iyi pencere paketleniyor. Sembolün geri kalanı ya da ikinci iyi pencere eklenmiyor.
- **Ortak neden 2:** A2'de 20 parça sınırı bağlayıcı hale geliyor. 24k'de Celery val 9/9 görev 20 parçada ve ortalama yalnız 13,9k karakter kullanıyor; OJ val 7/9 görev. Bu yüzden 12k üstünde kapsam yataylaşıyor.
- Çok dosyalı görevlerde (OJ dev, n=4) A2 24k'de A0'ın altında: .31 / .41.

**B (çeşitlilik) — başarısız.**
- Geliştirmede üç ayar da A0'ın altında.
- Doğrulamada A0'a çok yakın: OJ val 4k .14 → .11, 24k .25 → .24; Celery val 8k .51 → .55.
- Hard-negative oranını anlamlı azaltmadı.
- A2B, A2'ye göre geliştirmede daha kötü (12k .70 → .59, tüm geliştirme görevleri). Doğrulamada A2'ye eşit, Celery 4k'de biraz daha iyi (.40 → .45).

**Celery'ye aktarım:** A2'nin büyük fonksiyon kazancı aktarıldı. Ortalama kazanç 4k'de büyük (.13 → .40), 12k–24k'de yok (.58/.60 → .59/.59).

**Tek / çok dosyalı ayrımı:**
- OJ val tek dosya (n=5): 12k .24 → .44.
- OJ val çok dosya (n=4): 24k .23 → .39.
- Celery val'de çok dosyalı görev tek (n=1) ve yorumlanamaz.

**Tam sembol görevleri:** 4 görevin üçünde değişiklik yok. `token_bucket` 4k'de gerilemiş (yukarıda).

Görev bazlı tüm değişiklikler `s3010-comparison-{ojdev,ojsupp,celdev,ojval,celval}-20261206.json` içinde (`changes`, `per_task`).

## 7. Maliyet: indeksleme, bellek, gecikme

Her ölçüm ayrı süreçte ve boş önbellekle yapıldı. "Pre" değerleri yeniden başlatmadan önce başarıyla ölçüldü; JSON dosyaları geçici dizinle birlikte silindiği için oturum çıktısından aktarıldı (`s3010-index-cost-attempts-20261206.json`). "Post" değerleri dosya olarak kayıtlı.

| Depo / temsil | Parça | Matris | Soğuk inşa | Sıcak inşa | RSS (sıcak sonrası / tepe) | Önbellek dosyası | Sorgu gömme / arama (medyan) |
|---|---|---|---|---|---|---|---|
| Celery symbol | 3.717 | 10,9 MiB | 103 s (pre), 111 s (post) | 2,7 s | 126 / 298 MiB | 14,9 MiB | 57 / 7 ms |
| Celery W40 | 3.748 (+31) | 11,0 MiB | 153 s (pre), 117 s (post) | 2,8 s | 138 / 306 MiB | 15,0 MiB | 63 / 9 ms |
| Celery W80 | 3.704 | 10,9 MiB | 137 s (pre), 107 s (post) | 2,9 s | 133 / 302 MiB | 14,8 MiB | 57 / 9 ms |
| OJ symbol | 6.679 | 19,6 MiB | 265 s (pre) | 6,2 s | 210 / 524 MiB | 26,7 MiB | 57 / 12 ms |
| OJ W40 | 7.422 (+743) | 21,7 MiB | 252 s (pre) | 6,5 s | 249 / 594 MiB | 29,6 MiB | 55 / 12 ms |
| OJ W80 | 6.943 | 20,3 MiB | 244 s (pre), 294 s (post) | 6,3–6,5 s | 239 / 564 MiB | 27,8 MiB | 59 / 12 ms |

**Soğuk süre değişkenliği:**
- Aynı yapılandırmada çalıştırmalar arasında %20–30 fark var; soğuk süreler kaba göstergedir.
- W40'ın ek maliyeti zaman olarak bu gürültünün içinde kalıyor.
- Önbellek kazancı ölçüldü: pencere modunda yalnız yeni pencereler gömülüyor (OJ W40 için 1.704, Celery için 225). Sığan semboller sembol modundan önbellek isabetiyle geliyor.

**Paketleme ve rapor süresi:**
- Paketleme gecikmesi her konfigürasyonda 13–25 ms.
- Sorgu gecikmesi (semantik, medyan) ~0,13–0,14 s; konfigürasyonlar arasında fark yok.
- Rapor üretimi < 0,3 ms.

**Başarısız / eksik ölçümler:**
- Yeniden başlatmadan sonra Ollama aralıklı HTTP 400 ve kimlik zaman aşımı verdi. OJ symbol ve OJ W40 üçer denemede tamamlanamadı; Celery W80 üçüncü denemede tamamlandı.
- Hata noktaları denemeler arasında farklı. Yeni Celery pencerelerinin tümü tek tek sorunsuz gömüldü; dolayısıyla sorun model bağlamı aşımı değil, aralıklı.
- İndeksleyicide yeniden deneme yok: tek batch hatası tüm inşayı düşürüyor. Bu bir sağlamlık bulgusu.
- Kısmi önbellekler hiçbir soğuk ölçümde kullanılmadı.
- Yeniden başlatma öncesinde de OJ W40'ın ilk denemesi aynı türden zaman aşımıyla düşmüştü.

## 8. C — rapor maliyeti ve doğruluğu

- **Boyut:** 900 satırda compact çıktıya ortalama **3.463 karakter** ekliyor (medyan 3.256, en az 1.992, en çok 5.599). Bu, serileştirilmiş çıktının ortalama **%31'i**. Bütçeye göre: 4k'de ortalama 2.632, 24k'de 4.454.
- **Doğruluk:** sürücünün `check_availability` denetimi 0 problem buldu:
  - seçilen girişler parçalarla birebir eşleşiyor (satır, sıra, benzerlik);
  - atlanan listesi sıralı, sınırlı ve paketlenenleri içermiyor;
  - limit alanları paketle aynı.
- **Paketlenmemiş hedefler:** paketlenmemiş 767 gerekli hedefin yalnız 257'si (%34) ilk-10 atlanan listesinde görünüyor; geri kalanı aday sınırı (50) dışında ya da sıralamada daha aşağıda. Rapor eksik erişimi kısmen görünür kılıyor, kanıtın varlığını garanti etmiyor.
- **Ajan davranışı:** ajan üzerindeki etkisi ölçülmedi.

## 9. Testler ve Ruff

- `uv run ruff check src tests benchmarks scripts` → All checks passed!
- `uv run python -m pytest -q` → **1532 passed** (önceki 1424).
- **Yeni testler:**
  - `tests/test_windows.py` (22): pencere kurma ve örtüşme, tam kapsam, satır eşlemesi, uzun satırlar, girdi sınırı, kararlı kimlikler, önbellek anahtarı ayrımı, önbelleğin yeniden kullanımı, motor entegrasyonu ve en iyi pencere, geçersiz ayarlar.
  - `tests/test_experimental_packing.py` (81): eşleşen pencere, sınır dışı eşleşme, çakışma, varsayılanın değişmemesi, çeşitlilik (tek ve çok dosya, kota yok, artık cezası, determinizm), parametrik bütçe ve dosya sınırı, rapor doğruluğu ve sınırı, iddia içermemesi, `build_context` ve formatter geriye uyumluluğu.
  - `tests/test_grounded_tasks.py`: yeni dosyalar, bölüm ayrımı, dondurma hash'i.

## 10. Değişen ve yeni dosyalar

- **Değişen (bu aşama):**
  - `context/budget.py` (deneysel seçenekler, `candidate_rank`)
  - `context/engine.py`
  - `context/formatter.py`
  - `retrieval/document_preparation.py` (satır alanları)
  - `retrieval/semantic_engine.py`
  - `retrieval/workspace.py`
  - `benchmarks/run_grounded_evaluation.py`
  - `tests/test_grounded_tasks.py`
  - `CLAUDE.md`
- **Yeni kaynak:** `retrieval/windows.py`, `context/availability.py`.
- **Yeni betikler:** `benchmarks/measure_index_cost.py`, `benchmarks/compare_grounded_evaluations.py`.
- **Yeni veri:** 3 görev dosyası ve `grounded_tasks_manifest_stage30310.json`.
- **Yeni testler:** 2 test dosyası.
- **Sonuçlar:**
  - 37 `s3010-*` değerlendirme dosyası
  - 5 karşılaştırma dosyası
  - 4 maliyet dosyası ve deneme kaydı
  - protokol, dondurma kaydı ve bu rapor
- **Dokunulmayanlar:** OpenJarvis, Celery ve kullanıcının varsayılan gömme önbelleği (son değişiklik 5 Aralık; bütünlük `ok`). Önceki raporlar ve donmuş dosyalar değişmedi.

## 11. Kalan sınırlamalar

- n küçük (15 geliştirme, 18 doğrulama). Doğrulama kör değil.
- Celery doğrulamada çok dosyalı görev yalnız 1 tane.
- Kanıt kapsamı satır örtüşmesidir; ajanın doğru cevap verip vermeyeceğini ölçmez.
- A2'nin tek pencere davranışı ve 20 parça sınırıyla etkileşimi doğrulamada gözlendi, ama düzeltilmedi (doğrulamadan sonra ayar yapmak yasak).
- OJ symbol ve W40 soğuk maliyetleri yalnız yeniden başlatma öncesi ölçümlerden geliyor (dosyası kayıp).
- Dekoratör satırları pencerelerde yalnız child sembolde değil, hiçbir girdide yer almıyor (belgelenmiş istisna).
- MCP araçları deneysel seçenekleri sunmuyor; yalnız Python API'si ve sürücü sunuyor.

## 12. Öneri (üretim varsayılanına alınmadı)

- **A2 (pencere indeksi + eşleşen pencere):**
  - Varsayılan olmamalı, ama en umut verici seçenek. Büyük fonksiyonlarda ve sıralamada tutarlı kazanç sağladı, Celery'ye aktarıldı.
  - Varsayılan yapılmadan önce iki değişiklik yeni bir geliştirme turunda tasarlanıp **yeni bir donmuş doğrulama setiyle** ölçülmeli. Mevcut doğrulama setleri artık bu sorunu görmüş durumda; tekrar kullanılırsa ayrıca belirtilmeli. Değişiklikler:
    - Sembol bütçeye sığıyorsa sembolün tamamı, sığmıyorsa eşleşen pencere(ler) paketlenmeli.
    - Parça sınırıyla etkileşim gözden geçirilmeli.
  - İndeks maliyeti küçük: OpenJarvis'te +%11 parça ve matris, Celery'de +%1.
- **A1 (yalnız pencere indeksi, sembol başı paketleme):** reddedilmeli. Sıralamayı iyileştiriyor ama kapsamı düşürüyor.
- **B (çeşitlilik):** reddedilmeli ya da yalnız deneysel kalmalı. Hiçbir yerde tutarlı kazanç yok.
- **C (rapor):** deneysel kalmalı.
  - Doğru ve sınırlı, ama çıktıya ~%31 ek yük getiriyor.
  - Ajan üzerindeki faydası bilinmiyor; ayrı ve onaylı bir ajan deneyi gerekir.
  - Daha küçük bir varyant (yalnız atlananlar ve limitler) düşünülebilir.
- **Altyapı:** indeksleyiciye geçici Ollama hataları için sınırlı yeniden deneme eklenmesi önerilir (ayrı bir değişiklik olarak).
