# Aşama 33.1 — Değerlendirme veri setleri ve protokol

Tarih: 2026-12-27. Etiketler: [ÖLÇÜLDÜ] / [TAHMİN] / [HİPOTEZ] / [DOĞRULANMADI].

## 1. Hedef ve gerçekleşen

| | Hedef | Gerçekleşen |
|---|---|---|
| Geliştirme | ~20 | **20** (OJ 7, Celery 7, MCP SDK 6) |
| Doğrulama | ~10 | **10** (OJ 4, Celery 3, MCP SDK 3) |
| Final held-out | ≥30 | **30** (her depodan 10) |
| Toplam yeni görev | ≥60 | **60** |

Dosyalar: `benchmarks/grounded_tasks_stage33_{development,validation,holdout}.json`; spesifikasyonlar `benchmarks/stage33_specs/`; dondurma kaydı `benchmarks/grounded_tasks_manifest_stage33.json`.

| Dosya | sha256 |
|---|---|
| held-out | `9c7c841b6970ed0f25d7637185d3affdb829e8e508148984a35b93f20d625715` |
| development, validation | manifestte (testle zorlanıyor) |

Depo commit'leri: OpenJarvis `70643a080198bac69313ba14b8c02759a6ba1918`, Celery `3f4d8d795ad128bd7430cc5dc174a802cded425c`, MCP Python SDK 1.30.0 `d4b987a43320f593821d8d49471547f49d4fbc91`. Yeni depo indirilmedi.

## 2. Yazım süreci ve bağımsızlık

1. Görev şeması ve doğrulayıcı (`benchmarks/stage33_tasks.py`) **önce** yazıldı. Satır numaraları elle yazılmıyor; her kanıt aralığı başlangıç/bitiş çapa dizgileriyle tanımlanıp sabitlenmiş kaynaktan hesaplanıyor.
2. Görevleri **9 izole alt ajan** yazdı (3 depo × dev/val + 3 depo × held-out, ardından 3 yedek yazar). Talimatları (`scratchpad/author_prompt.md`, içeriği bu protokolün §3'ünde özetlenmiştir):
   - Yalnızca sabitlenmiş depo kaynağını okuyabilirler; toolkit kaynak kodunu, raporları, önceki görevleri ve retrieval sonuçlarını okumaları yasak.
   - Toolkit projesinde yalnızca kendi çıktı dosyalarını yazıp doğrulayıcıyı çalıştırabilirler.
   - Önceki benchmark'larda kullanılan gerekli semboller dışlama listesiyle verildi.
3. **Held-out görev metinleri geliştirici ajan (bu raporun yazarı) tarafından dondurulmadan önce okunmadı.** Yalnız doğrulayıcı çıktısı, kategori/zorluk sayıları ve programatik örtüşme kontrolleri incelendi. Dev/val görevleri ise okundu ve teşhiste kullanıldı.
4. Dev ve held-out yazarları birbirinden habersiz olduğu için 8 held-out görevi bir dev/val göreviyle aynı gerekli sembolü seçmişti. Held-out'u 30'da tutmak için çakışan **dev/val** görevleri (7 dev, 1 val) çıkarıldı ve held-out sembolleri de dışlanarak ikinci bir izole yazar grubuna yeniden yazdırıldı (`s33dv2_*`).
5. Dev/val ayrımı: her depoda görev kimliğinin sha256 sırası, doğrulamada kategori başına en fazla bir görev. İlk saf hash ayrımı bug_localization ve cross_module_trace görevlerinin hepsini doğrulamaya attığı için, **hiçbir sonuç görülmeden** katmanlı ayrıma geçildi.

**Bağımsızlık sınırı:** Yazarlar, geliştirici ajanla aynı model ailesinden LLM alt ajanları. Toolkit'ten ve sonuçlardan izole edildiler, ama **insan tarafından yazılmış veya bağımsız doğrulanmış değiller**. Bu set "dahili, izole yazılmış" olarak etiketlenmeli; "bağımsız" değil. Ortak model önyargıları (ör. hangi kod bölgelerinin "ilginç" sayıldığı) kontrol edilemedi. [DOĞRULANMADI: görevlerin insan uzmanlarca doğruluğu]

## 3. Görev içeriği

Her görevde: doğal soru; depo ve commit; birincil (ve isteğe bağlı ikincil) kategori; zorluk (easy/medium/hard); gerekli semboller; çapalı kanıt aralıkları; **anahtar kelime gruplarıyla** beklenen olgusal iddialar; isteğe bağlı kabul edilebilir alternatif kanıt; isteğe bağlı yanıltıcı semboller (hard negatives).

Kategoriler (Aşama 31'in 7 kategorisine 7 yeni eklendi): exact_symbol_lookup, natural_language_discovery, cross_module_trace, configuration_runtime, error_handling_security, large_function, similar_implementations, **dependency_analysis, bug_localization, root_cause, change_impact, multi_step_reasoning, multi_evidence, ambiguous_terminology**.

Yazar kuralları: sorular, exact_symbol_lookup dışında gerekli sembol adlarını ve dosya yollarını içermez (doğrulayıcı otomatik kontrol ediyor); her soru kaynak kodda kesin, doğrulanabilir bir cevaba sahip; kanıt test dışı kütüphane kodunda; herhangi bir arama tekniğini kayıracak şekilde tasarlanmaz.

### İstatistikler [ÖLÇÜLDÜ]

| | dev | val | held-out |
|---|---|---|---|
| Görev | 20 | 10 | 30 |
| Zorluk easy/medium/hard | 5/7/8 | 2/7/1 | 6/15/9 |
| Kanıt aralığı / görev | 2,60 | 2,80 | 2,83 |
| İddia / görev | 3,30 | 3,00 | 3,30 |
| Gerekli sembol / görev | 2,15 | 2,00 | 2,20 |
| Kanıtı birden çok dosyada olan görev | 8 | 5 | 13 |
| Hard negative içeren görev | 16 | 9 | 28 |

Held-out kategori dağılımı: on kategorinin her birinde 3 görev (exact_symbol_lookup, natural_language_discovery, cross_module_trace, configuration_runtime, error_handling_security, large_function, bug_localization, change_impact, multi_evidence, ambiguous_terminology). similar_implementations, dependency_analysis, root_cause, multi_step_reasoning yalnız dev'de var.

Gerçek issue kayıtlarından türetilmiş görev **yok**: yerel depolarda issue veritabanı bulunmuyor. bug_localization ve root_cause görevleri, yazarların kaynaktan kurguladığı gerçekçi hata raporları biçiminde.

## 4. Otomatik kontroller (`tests/test_stage33_datasets.py`, 12 test) [ÖLÇÜLDÜ: geçti]

- Held-out, dev ve val dosyalarının ve held-out spesifikasyonlarının sha256'sı manifestle aynı.
- Bütün etiketler sabitlenmiş kaynakta doğrulanıyor: semboller AST ile, kanıt aralıkları + çapalar, depo HEAD'i.
- Bölümler arasında görev kimliği, normalize soru metni ve gerekli sembol paylaşımı yok.
- Held-out, Aşama 30–31'in hiçbir görev setindeki gerekli sembolü kullanmıyor.
- Her iddiada boş olmayan anahtar kelime grupları; soru metni gerekli sembolleri/yolları sızdırmıyor.
- **Uygulamaya sızıntı yok:** `src/` altında hiçbir görev kimliği, soru metninden 8 kelimelik dizi veya gerekli nitelikli sembol adı geçmiyor.

## 5. Puanlama kuralları (dondurulmuş, `benchmarks/stage33_scoring.py`)

**Retrieval (çevrimdışı):** birincil metrik kanıt öğesi recall'u (öğenin boş olmayan satırlarının ≥%50'si pakette); ayrıca satır kapsamı, kanıt yoğunluğu (kanıt karakteri / paket karakteri), hedef sembol kapsamı, R@10, R@50, MRR, yinelenen karakter oranı, serileştirilmiş çıktı boyutu, gecikme.

**Cevap (ajan):**
- Kanıt recall'u, kesin (`path:a-b`, ±3 satır) ve esnek ("lines a-b" en yakın `.py` adına bağlanır).
- **İddia kapsamı:** bir iddia, cevap her anahtar kelime grubundan en az bir alternatifi (büyük/küçük harf duyarsız) içeriyorsa karşılanmış sayılır. Görev başına karşılanan iddia oranı ve "bütün iddialar" ikili ölçüsü.
- **Halüsinasyon vekilleri:** depoda olmayan `.py` yolları; kod biçimli (ters tırnak veya `ad(`) ve depo Python kaynağında hiç geçmeyen tanımlayıcılar; dosyası var ama satır aralığı dosya sonunu aşan atıflar.
- **Çekimser kalma:** "bulamadım / emin değilim" türü ifadeler.

**Sınırlamalar:** Anahtar kelime eşleşmesi doğru bir yeniden ifadeyi kaçırabilir ve yanlış mantıkla doğru kelimeleri kullanan bir cevabı ödüllendirebilir. Tanımlayıcı kontrolü örnek değer adlarını (ör. `API_KEY`) yanlışlıkla "uydurma" sayabilir. Bunlar **vekil ölçülerdir**; anlamsal doğruluk yargısı değildir. Yerel bir hakem modeli yalnız ikincil kanıt olarak kullanılabilir (bkz. `STAGE33_ANSWER_QUALITY_TR.md`).

## 6. Kullanım kuralları

- Dev: teşhis ve ayar. Val: yalnız seçim; üzerinde ayar yapılmaz. Held-out: final aday ve rakipler dondurulduktan sonra **bir kez**, `--allow-final-holdout` ile.
- Değişiklik yalnız manifestte tarihli bir ek ile.
