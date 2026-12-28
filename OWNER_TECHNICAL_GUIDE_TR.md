# Developer Intelligence Toolkit — Sahip için teknik rehber

Bu rehber projenin gerçekte nasıl çalıştığını, neyi kanıtladığını ve neyi kanıtlamadığını anlatır. Amaç, projeyi bir mülakatta kendinden emin ve doğru biçimde anlatabilmenizdir.

**Önemli dürüstlük notu.** Kodun ve deneylerin büyük kısmı bir yapay zekâ kodlama ajanıyla (Claude Code) yazıldı. Sizin rolünüz hedefleri koymak, kapsamı ve kuralları belirlemek, kararları onaylamak ve sonuçları değerlendirmekti. Mülakatta bunu açıkça söyleyin. "Bunu tek başıma yazdım" demeyin. Güçlü ve doğru anlatı şudur: "Bir yapay zekâ ajanını, ölçüme dayalı ve kuralları belirlenmiş bir mühendislik sürecinde yönettim; sonuçları ham veriden doğruladım."

Stage 35 sayıları `STAGE35_FINAL_VALIDATION_TR.md` dosyasındadır. Bu rehber kavramları anlatır; Stage 35 sonuçları §13a'da özetlenmiştir.

---

## 1. Proje hangi problemi çözüyor?

Bir yapay zekâ kodlama ajanına "bu depoda ödeme yeniden denemeleri nasıl çalışıyor?" diye sorduğunuzda ajan cevabı bilmez. Kodu bulmak zorundadır. Tipik bir ajan bunu şöyle yapar:

1. Dizinleri listeler.
2. `grep` ile anahtar kelime arar.
3. Bulduğu dosyaları okur.
4. Başka bir şey arar ve 2–3. adımları tekrarlar.

Her adımın çıktısı modelin bağlamına (context) eklenir ve sonraki her turda yeniden işlenir. Bu yüzden işlenen token sayısı tur sayısıyla yaklaşık karesel büyür. Bu durum özellikle iki koşulda pahalıdır:

- 16k bağlam penceresi olan küçük yerel modellerde (pencere çabuk dolar),
- arama stratejisi zayıf modellerde (yanlış dosyaları okur, döngüye girer).

Toolkit tek bir çağrıyla (`get_task_context`) soruya en ilgili fonksiyon ve sınıfları sıralar. Bunları bir karakter bütçesi içinde paketleyip dosya ve satır numaralarıyla döndürür.

**Konumlandırma:** Kaynakları sınırlı yerel dil modellerinin Python depolarında ilgili bağlamı verimli biçimde bulmasına yardım eden, yerel çalışan bir MCP kod zekâsı sunucusu.

## 2. Ajanlar neden fazla bağlam tüketir?

- **Geçmiş birikir.** 10. turda model önceki 9 turun bütün araç çıktılarını yeniden okur.
- **Arama çıktısı gürültülüdür.** `grep retry` test dosyaları, yorumlar ve ilgisiz modüller dahil yüzlerce satır döndürebilir.
- **Bütün dosyayı okumak pahalıdır.** 2 000 satırlık bir dosyada ilgili kısım 30 satır olabilir.
- **Küçük modeller zayıf strateji izler.** Aynı aramayı tekrarlarlar ve tur sınırına çarparlar. Stage 33'te güçlü native taban çizgisi 30 görevin 17'sinde 10 tur sınırına dayandı.

## 3. MCP nasıl çalışır?

Model Context Protocol, bir yapay zekâ istemcisinin (Claude Code, OpenJarvis, Cursor…) harici "araç sunucularını" standart biçimde çağırmasını sağlar.

- **Taşıma:** Bu projede stdio kullanılır. İstemci sunucuyu alt süreç olarak başlatır (`scripts/run_mcp.sh`) ve stdin/stdout üzerinden JSON-RPC mesajları gönderir.
- **Keşif:** İstemci `tools/list` ile araçları, açıklamalarını ve JSON şemalarını alır. Bu açıklamalar her model isteğine eklenir. Bu yüzden `DEVTOOLKIT_TOOLS` ile araç sayısını azaltmak bağlam tasarrufu sağlar.
- **Çağrı:** Model bir araç çağrısı üretir, istemci `tools/call` gönderir, sunucu metin döndürür ve istemci bunu modele verir.
- **Kod:** `src/developer_toolkit/server.py:create_server`. Bu fonksiyon FastMCP ile 12 aracı `structured_output=False` olarak kaydeder. Böylece çıktı istemcide iki kez (bir kez de kaçışlı JSON olarak) gösterilmez.

## 4. Sözcüksel (lexical) arama

**`search_code`.** Literal alt dize araması yapar (`tools/code_search.py`). grep gibidir ama sınırlıdır: en fazla 20 000 dosya, toplam 64 MiB, sınırlı sonuç ve çıktı.

**BM25.** Belgeleri anahtar kelimeyle sıralayan klasik formüldür (`retrieval/bm25.py`):

```
BM25(q, d) = Σ_t IDF(t) · f(t,d)·(k1+1) / (f(t,d) + k1·(1 − b + b·|d|/avgdl))
```

- `f(t,d)`: terimin belgede kaç kez geçtiği.
- `IDF`: terim ne kadar nadirse o kadar değerli.
- `k1 = 1.5`: aynı terimin tekrarı belli bir noktadan sonra az katkı yapar (doyum).
- `b = 0.75`: uzun belgeler cezalandırılır.

Tokenizer `parse_cron_range` ve `parseCronRange` gibi tanımlayıcıları parçalarına ayırır (`retrieval/tokenizer.py`).

- **Güçlü yanı:** tam isimler ve nadir terimler.
- **Zayıf yanı:** soru kodla farklı kelimeler kullanıyorsa ("unzip" ↔ "decode content-encoding") eşleşme olmaz.

## 5. Embedding nedir, semantik arama nasıl çalışır?

Bir embedding modeli (`nomic-embed-text`) bir metni 768 boyutlu bir vektöre çevirir. Anlamca yakın metinlerin vektörleri birbirine yakındır.

- Her fonksiyon, metot ve sınıf için bir "belge" metni oluşturulur (`retrieval/documents.py:build_documents`): yol, nitelikli ad, imza, docstring ve kaynak kodun bir kısmı.
- Bu metin Ollama'ya gönderilir ve vektörü SQLite önbelleğine yazılır (`retrieval/embedding_cache.py`). Anahtar, metin ile model kimliğinin (digest) özetidir. Model değişirse eski vektörler kullanılmaz.
- Sorgu da aynı modelle vektöre çevrilir. Benzerlik kosinüs ile ölçülür. Vektörler normalize olduğundan bu bir iç çarpımdır (`retrieval/vector_index.py`, NumPy).
- **Güçlü yanı:** eş anlamlılar ve açıklamalar.
- **Zayıf yanı:** nadir tanımlayıcılarda ve tam isim aramalarında BM25'ten kötüdür.

## 6. Reciprocal Rank Fusion (RRF)

Problem: BM25 puanları (ör. 12,7) ile kosinüs benzerlikleri (ör. 0,63) aynı ölçekte değil, doğrudan toplanamaz. RRF bu yüzden puanları değil **sıraları** kullanır:

```
RRF(d) = Σ_r  1 / (k + sıra_r(d)),   k = 60
```

**Sayısal örnek.** İki sıralama düşünelim.

| Belge | Semantik sıra | BM25 sıra | RRF |
|---|---|---|---|
| `charge_with_retry` | 3 | 1 | 1/63 + 1/61 = 0,01587 + 0,01639 = **0,03227** |
| `send_receipt` | 1 | yok | 1/61 = **0,01639** |
| `backoff` | 5 | 2 | 1/65 + 1/62 = 0,01538 + 0,01613 = **0,03151** |

Sonuç sırası: `charge_with_retry` > `backoff` > `send_receipt`. Semantik sıralamada birinci olan `send_receipt`, BM25'te hiç geçmediği için geriye düşer. İki yöntemin ikisinin de "iyi" bulduğu belgeler öne çıkar.

`k` büyüdükçe sıralar arasındaki fark azalır. k = 60 literatürde standart değerdir ve burada ayarlanmadı.

**Kod:**
- `retrieval/fusion.py:reciprocal_rank_fusion`: eşitlikleri en iyi tekil sıra, sonra dosya, sonra ad ile çözer, yani sonuç belirlenimcidir.
- `retrieval/semantic_engine.py`: `RRFConfig`, `rrf_search` ve `_select_rrf`.

## 7. AST tabanlı kod analizi

Python'un `ast` modülü kaynağı bir sözdizimi ağacına çevirir. `build_documents` bu ağaçta gezinir (`visit_ClassDef`, `visit_FunctionDef`, `visit_AsyncFunctionDef`). Her sembol için başlangıç ve bitiş satırını, docstring'i ve sınıf içi nitelikli adı (`Gateway.charge`) çıkarır. Kod çalıştırılmaz, yalnızca ayrıştırılır. Bu hem güvenli hem hızlıdır.

**Sınırlama:** modül düzeyindeki sabitler (`MAX_ATTEMPTS = 4`) bir sembol değildir. Bu yüzden bağlam paketine yalnızca bir fonksiyonun içinde görünüyorlarsa girerler. Demo (`scripts/demo.py`) bunu gerçek çıktıda gösterir.

## 8. Token bütçesi nasıl uygulanır?

Bütçe **karakter** cinsindendir (`max_chars`, varsayılan 12 000), token cinsinden değil.

`context/budget.py:pack_context` adayları sıra puanına göre dolaşır ve her biri için şu sınırları uygular:

- en fazla 120 satır,
- en fazla 20 parça,
- dosya başına en fazla 8 000 karakter,
- toplamda en fazla `max_chars`.

Daha önce paketlenmiş satırlar tekrar eklenmez (`subtract_ranges`). Kırpılan parça `truncated: true` olarak işaretlenir.

12 000 karakter Python kabaca 3–4 bin tokendır; JSON üst verisi 1–1,5 bin karakter ekler. "Karakter bütçesi = token bütçesi" demeyin.

## 9. Bağlam nasıl birleştirilir?

`context/engine.py:build_context` şu adımları izler:

1. Görev analizi (`task_analyzer.analyze_task`).
2. Aday seçimi: `rrf` (varsayılan), `semantic` veya `lexical` (`candidate_selector`).
3. Kapsam genişletme: ilk 3 adayın içinde bulunduğu sınıflar eklenir (`scope_expansion`).
4. Bağımlılık genişletme: depoda `src/` varsa statik import grafiği kurulur (`dependency_expansion`).
5. Paketleme (`budget.pack_context`).
6. Kompakt JSON (`formatter.format_compact_context`).

`semantic_service.py:SemanticService.context` bu süreci sarar. Ollama yoksa varsayılan `rrf`, `lexical` yönteme düşer ve yanıtta bir `fallback` alanıyla bunu açıkça söyler.

## 10. Artımlı indeksleme

İndeks her sunucu sürecinde bellekte kurulur. Pahalı olan embedding hesabıdır ve önbellek bunu artımlı yapar:

- `refresh_semantic_index` bütün depoyu yeniden tarar.
- Metni değişmemiş semboller önbellekten gelir; yalnızca değişen veya yeni semboller Ollama'ya gönderilir.

Ölçülen örnekler (`benchmarks/results/stage35/reliability-20261227.json`):
- 5 sembolde 2 yeni embedding, 3 önbellekten.
- OpenJarvis'te soğuk kurulum 6–7 dakika, sıcak kurulum yaklaşık 8 saniye.

Yeni anlık görüntü atomik olarak yayımlanır. Başarısız bir yenileme eski indeksi bozmaz; bu da güvenilirlik senaryolarında doğrulandı. Dosya değişikliklerini izleyen bir otomatik izleyici yoktur.

## 11. Benchmark'lar nasıl tasarlandı?

- **Çevrimdışı retrieval.** Her görevde etiketli "kanıt bölgeleri" (dosya, satır aralığı, çapa dizesi) vardır. Metrik **kanıt öğesi recall'u**dur: kanıt bölgelerinden kaçının en az %50'si 12k paketinde yer alıyor. Model gerekmez ve sonuç belirlenimcidir.
- **Ajan deneyi.** Aynı yerel model (`qwen3.5:4b`), aynı ayarlarla (temperature 0, 16k bağlam) farklı araç setleriyle çalıştırılır:
  - **B / N:** native araçlar (`list_dir`, `glob`, `grep`, `read_file`, Stage 35'te `find_definition`);
  - **E / P:** bunlara ek olarak bağlam aracı.

  Ölçülenler:
  - işlenen toplam token,
  - iddia kapsamı (cevap beklenen iddiaları içeriyor mu; anahtar kelime grupları),
  - uydurma vekili (var olmayan dosya, satır veya tanımlayıcı),
  - süre ve tur sayısı.
- **Veri bölümleri.** Geliştirme setinde ayar yapılır, doğrulama setinde kontrol edilir. Held-out set dondurulur (sha256 testle korunur) ve bir kez kullanılır.
- **Hakem.** Cevaplar ayrıca kör bir yerel LLM hakeme (`qwen3:4b`) puanlatılır. Bu insan değerlendirmesi değildir.

## 12. Güven aralığı ne demek?

30 görevde P − N farkını ölçtüğümüzü düşünün. Bu fark, o 30 göreve özgü bir şans eseri olabilir. Bootstrap ile:

1. 30 görevden yerine koyarak 30 görev çekilir ve ortalama fark hesaplanır.
2. Bu 10 000 kez tekrarlanır.
3. Farkların %2,5 ve %97,5 yüzdelikleri %95 güven aralığıdır (GA).

GA sıfırı içermiyorsa fark "istatistiksel olarak anlamlı" sayılır. İçeriyorsa veri, farkın yönünü kesin söylemeye yetmez.

Belirlenimci tekrarlar (aynı seed ile aynı çıktı) yeni örnek değildir. Bu yüzden n = 30 görevdir, 90 çalıştırma değil.

"Anlamlı" olmak "önemli" demek de değildir: 0,01'lik anlamlı bir fark ürün açısından değersiz olabilir.

## 13. Stage 33 neden dar bir alanda başarılı oldu?

30 görevlik held-out sette, `qwen3.5:4b` ve 10 tur sınırıyla:

- **Token:** RRF bağlamlı koşul E'nin medyan işlenen tokenı 5 937, güçlü native B'nin 36 122. Bu yaklaşık **%84 daha az işlenen token** demek (tam değer %83,6). Toplam tokenda azalma yaklaşık %50 (ortalama 40 977 yerine 20 614). Medyan ile toplam aynı şey değildir: medyan tipik görevi, toplam bütün işi gösterir.
- **İddia kapsamı:** E 0,775, B 0,631.

Bu sonuç dar bir alanda geçerlidir:
- tek model (4B),
- tek tur sınırı (10; B 17/30 görevde sınıra dayandı),
- üç depo,
- anahtar kelime tabanlı puanlama.

Medyandaki %84 azalma, API maliyetinde %84 tasarruf veya %84 hız demek değildir.

Sonradan bir kusur bulundu: native taban çizgisinin `grep` aracı desenleri varsayılan olarak literal arıyordu. Bu yüzden `a|b` gibi desenler boş dönüyordu. Stage 33 taban çizgisi bu kusurla ölçüldü ve yeniden çalıştırılmadı.

## 13a. Stage 35 bu sonucu nasıl sınadı?

Yeni bir set kullanıldı: httpx, Starlette ve Click üzerinde 30 görev, dondurulmuş ve sonuçlardan önce kayda geçirilmiş. Taban çizgisi güçlendirildi: `find_definition`, bağlam budama ve 30 tur. Bağlam aracı olarak üretim RRF yolu kullanıldı.

| 4B | Native (30 tur) | + `get_task_context` |
|---|---|---|
| Medyan token | 39 670 | 6 339 |
| Toplam token | 2,31 M | 1,26 M (−%45) |
| İddia kapsamı | 0,842 | 0,825 (fark yok) |

- Toolkit 11/30 görevde daha fazla token harcadı.
- Doğruluk eşdeğersizliği ölçütü sağlanmadı, çünkü güven aralığı çok geniş.
- Çevrimdışı retrieval'da RRF bu sette semantik aramanın gerisinde kaldı (0,509'a karşı 0,571; fark anlamlı değil).

Sonradan bir taban çizgisi kusuru bulundu: native `grep` desenleri literal arıyordu, bu yüzden `a|b` desenleri boş dönüyordu. Regex varsayılanıyla yapılan duyarlılık çalıştırmasında doğruluk farkı aynı kaldı (−0,017). Token azalması ise büyüdü (medyan −%89, toplam −%51). Mülakat dersi: kendi taban çizginizi de denetleyin ve bulduğunuz kusuru gizlemek yerine raporlayın.

Ders: etki, depo büyüklüğüne, modelin depoyu önceden tanımasına ve taban çizgisinin gücüne bağlı.

## 14. Orijinal 0,75 retrieval hedefi neden tutmadı?

Hedef: 12k bütçede kanıt öğesi recall'u ≥ 0,75. Stage 33 held-out'ta en iyi sonuç 0,572 idi (RRF).

Nedenler:
1. **Bütçe.** Kanıt birçok bölgeye yayılmış; 12 000 karakter hepsine yetmiyor. 24k'da recall artıyor.
2. **Büyük fonksiyonlar.** 300 satırlık bir fonksiyonun ilgili 20 satırı, 120 satırlık parça sınırının dışında kalabiliyor.
3. **Kelime uyuşmazlığı.** Sorunun dili ile kodun dili örtüşmeyince her iki sıralayıcı da zorlanıyor.

Denenen çözümler (pencere indeksi, çeşitlilik, çok adımlı takip, sorgu genişletme) held-out'ta tutarlı kazanç vermedi. Hedef karşılanmadı ve raporlarda böyle yazıyor.

## 15. Claude Code'da neden token tasarrufu görülmedi?

Claude Code'un kendi araçları (Grep, Read, Glob) zaten güçlü. Model de neyi okuyacağını iyi seçiyor. Toolkit eklenince Claude Code onu ek bir araç olarak kullandı ama kendi okumalarını bırakmadı. Sonuç: token veya araç çağrısı tasarrufu ölçülmedi (`FINAL_COMPLETION_REPORT_TR.md`).

Bu yüzden ürün, güçlü istemciler için değil, **küçük yerel modeller ve yerleşik depo araçları olmayan istemciler** için konumlandırıldı.

## 16. Neden RRF seçildi, H değil?

H, RRF'den önce yerel bir LLM'e sorguyu genişletir (eş anlamlılar, olası tanımlayıcılar).

| | RRF | H |
|---|---|---|
| Stage 33 held-out 12k recall | 0,572 | 0,564 |
| Stage 35 seti 12k recall | 0,509 | 0,589 (anlamlı, ama tek bütçede) |
| Held-out iddia kapsamı (ajan) | 0,775 | 0,828 |
| Fark | | İstatistiksel olarak anlamlı değil |
| Maliyet | | Her sorguda ek bir model çağrısı (gecikme, GPU, ek token) |
| Bağımlılık | | Bir üretim modeli gerektirir |

Karar: Ürün varsayılanı basit, belirlenimci ve ek model gerektirmeyen RRF. H, `benchmarks/` içinde deneysel bir yapılandırma olarak kaldı. Stage 35'te H çevrimdışı olarak daha iyi çıktı; bu, gelecekte isteğe bağlı bir seçenek olarak yeni bir setle sınanmaya değer bir ipucu.

## 17. Neler üretime hazır, neler deneysel?

| Üretime hazır (varsayılan, testli) | Deneysel (kapalı, MCP'de yok) |
|---|---|
| `get_task_context` (RRF, sözcüksel geri düşüş) | Sorgu genişletme H (`benchmarks/stage33_retrieval.py`) |
| `search_code`, `extract_source`, `semantic_search` | Pencere indeksi (`retrieval/windows.py`) |
| Güvenli okuma katmanı | Çeşitlilik paketleme, `focus.py`, `call_expansion.py` |
| Embedding önbelleği, model kimliği, yeniden deneme | Erişilebilirlik raporu (`availability.py`) |

## 18. Mülakatta demo

1. `uv sync --frozen`, sonra `ollama pull nomic-embed-text`.
2. `uv run python scripts/demo.py`: sentetik bir depoda gerçek MCP sunucusunu başlatır. Native tarzı 4 çağrıyı ve tek `get_task_context` çağrısını karşılaştırır.
3. `uv run python scripts/demo.py --model qwen3.5:4b`: yerel modelin iki kanıt setinden ürettiği cevapları ve token sayılarını gösterir.
4. Dürüst nokta: küçük bir depoda tasarruf yok, çünkü depo bütçeden küçük. Kazanç büyük depolarda ve küçük modellerde ortaya çıkıyor. Demo ayrıca modül sabitlerinin pakete girmediğini gösteriyor.
5. Ölçüm altyapısını gösterin:
   - `benchmarks/grounded_tasks_stage35_eval.json` (dondurulmuş, hash testli),
   - `STAGE35_EVALUATION_PROTOCOL_TR.md` (sonuçlardan önce yazılmış ön kayıt).

---

## Kaynak kodu okuma sırası

1. `scripts/run_mcp.sh`, ardından `src/developer_toolkit/config.py:ToolkitConfig.from_env`.
2. `src/developer_toolkit/server.py:create_server`: araçlar ve açıklamaları.
3. `security/paths.py:resolve_workspace`, `security/secure_open.py:open_workspace_file`, `tools/source_scope.py:validate_source_path` ve `read_source_text`.
4. `tools/code_search.py:search_code`, `tools/source_extraction.py:extract_source`.
5. `retrieval/documents.py:build_documents`, `retrieval/workspace.py:collect_documents`.
6. `retrieval/embedding.py:OllamaEmbeddingClient`, `retrieval/cached_embedding.py:CachedEmbeddingService`, `retrieval/embedding_cache.py:EmbeddingCache`.
7. `retrieval/vector_index.py:VectorIndex`, `retrieval/bm25.py:BM25Index`, `retrieval/fusion.py:reciprocal_rank_fusion`.
8. `retrieval/semantic_engine.py:SemanticRetrievalEngine`: `refresh`, `search`, `rrf_search`, `select_candidates`.
9. `context/engine.py:build_context`, `context/budget.py:pack_context`, `context/formatter.py:format_compact_context`.
10. `semantic_service.py:SemanticService.context`: yöntem seçimi ve geri düşüş.
11. Testler: `tests/test_rrf_context.py`, `tests/test_semantic_service.py`, `tests/test_mcp.py`.
12. Benchmark: `benchmarks/stage35_agent.py` (koşullar), `benchmarks/stage33_scoring.py` (puanlama).

## Sözlük

| Terim | Anlamı |
|---|---|
| MCP | Model Context Protocol; istemci ile araç sunucusu arasındaki standart |
| stdio taşıma | Sunucunun alt süreç olarak stdin/stdout üzerinden konuşması |
| Embedding | Metnin anlamını temsil eden sayı vektörü |
| Kosinüs benzerliği | İki vektör arasındaki açının kosinüsü; 1 aynı yön demek |
| BM25 | Terim sıklığı ve nadirliğine dayalı sıralama formülü |
| RRF | Sıralamaları 1/(k+sıra) toplamıyla birleştirme |
| AST | Soyut sözdizimi ağacı; kodun yapısal temsili |
| Sembol / belge | İndekslenen birim: fonksiyon, metot veya sınıf |
| Recall | Bulunması gerekenlerin ne kadarının bulunduğu |
| Held-out | Ayar sırasında hiç bakılmayan, son değerlendirme için ayrılmış set |
| Ön kayıt | Sonuçları görmeden önce metrik ve kabul ölçütlerinin yazılması |
| Bootstrap GA | Yeniden örneklemeyle hesaplanan güven aralığı |
| d_z | Eşleşik farkların ortalamasının standart sapmaya oranı (etki büyüklüğü) |
| İşaret testi | Kazanç/kayıp sayılarına dayalı basit eşleşik test |
| Halüsinasyon vekili | Var olmayan dosya, satır veya isim atfı; otomatik ve yaklaşık bir ölçü |
| Bağlam penceresi (`num_ctx`) | Modelin bir istekte işleyebildiği en fazla token |
| Geçmiş budama | Pencere dolunca eski araç çıktılarının yer tutucuyla değiştirilmesi |
| `O_NOFOLLOW` | Sembolik bağı takip etmeden dosya açma bayrağı |
| Q4_K_M | 4 bit niceleme biçimi; model ağırlıklarını küçültür |
| KV önbelleği | Modelin bağlamdaki tokenlar için tuttuğu ara bellek; VRAM tüketir |

## Mülakat soruları ve cevapları

1. **Projeyi bir cümlede anlatır mısınız?**
   Küçük yerel dil modellerinin Python depolarında doğru kodu daha az bağlamla bulmasına yardım eden, yerel çalışan bir MCP sunucusu.
2. **Neden yalnızca semantik arama değil?**
   Semantik arama nadir tanımlayıcıları kaçırır, BM25 eş anlamlıları kaçırır. RRF ikisini birleştirir. Dört setin üçünde semantik aramadan iyi çıktı (Stage 33 held-out 0,572'ye karşı 0,506), yeni Stage 35 setinde ise biraz geride kaldı (0,509'a karşı 0,571; fark anlamlı değil). Bu yüzden "her zaman daha iyi" denmez.
3. **RRF'de k ne işe yarar?**
   Üst sıralar arasındaki farkı yumuşatır. k küçükse ilk sıra baskın olur. 60 standart değerdir; burada ayarlanmadı.
4. **Puanları normalize edip toplasanız olmaz mıydı?**
   Olabilir, ama dağılımlar sorguya göre değişir ve kalibrasyon gerekir. RRF yalnızca sıra kullandığı için kalibrasyonsuz ve sağlamdır.
5. **Neden karakter bütçesi, token bütçesi değil?**
   Tokenizer modele bağlıdır. Sunucu modelden bağımsız kalmak için karakter sayar. Dokümanlarda bunun yaklaşık 3–4 bin tokena karşılık geldiği belirtilir.
6. **Kanıt recall'u nasıl hesaplanıyor?**
   Etiketli her kanıt bölgesi için paketteki satırların oranına bakılır. ≥ %50 ise bulunmuş sayılır. Ortalama görev bazında alınır.
7. **Etiketler kimin? Güvenilir mi?**
   İzole LLM yazar ajanları yazdı. Otomatik doğrulayıcı sembolleri AST ile, aralıkları çapa dizeleriyle ve sabitlenmiş commit'e göre kontrol eder. İnsan doğrulaması yok. Bu açık bir sınırlamadır ve bir insan inceleme paketi hazırlandı.
8. **Held-out setini nasıl korudunuz?**
   Dosya hash'i bir manifestoda ve bir testte sabit. Erişim için ayrı bir bayrak gerekiyor. Ayar yalnızca dev setinde yapıldı. Stage 33 held-out kullanıldıktan sonra yeni ölçümler için yeni bir set yazıldı.
9. **%84 token azalması ne anlama geliyor?**
   O koşullarda (4B model, 30 görev) tipik bir görevde (medyan) işlenen token yaklaşık 6 kat az. Toplam tokendaki azalma daha küçük: Stage 33'te yaklaşık %50, Stage 35'te %45. Bazı görevlerde araç daha pahalıya geldi. Maliyet veya hız iddiası değildir.
10. **Tur sınırı sonucu çarpıtmış olabilir mi?**
    Kısmen. Stage 35'te native taban 30 turla ölçüldü. Keşif setlerinde 30 tur kapsamı +0,09 artırdı ama tokenı 1,8 katına çıkardı. Yeni sette 10 ile 30 tur eşit çıktı. Token farkı tur bütçesiyle kapanmıyor; doğruluk farkı ise yeni sette zaten yoktu (`STAGE35_BASELINE_FAIRNESS_TR.md`).
11. **Baseline'ı zayıf bırakmadığınızı nasıl gösterirsiniz?**
    Glob, grep, satır aralıklı okuma, tanım bulma, bağlam budama ve aynı tur bütçesi var; baseline'a daha fazla tur da verildi. Ama baseline kusursuz değildi: `grep` varsayılan olarak literal arıyordu ve 4B'nin grep çağrılarının yarısından fazlası boş döndü. Bunu kendim buldum ve raporladım. Regex varsayılanıyla yapılan duyarlılık çalıştırmasında doğruluk farkı aynı kaldı, token farkı büyüdü. Ancak bu çalıştırma aynı görevlerle ve sonuçlar bilindikten sonra yapıldı; bağımsız bir doğrulama değildir.
12. **Belirlenimci tekrarlar neden bağımsız örnek değil?**
    temperature 0 ve sabit seed ile aynı girdi aynı çıktıyı verir. Bağımsız birim görevdir.
13. **Halüsinasyonu nasıl ölçtünüz?**
    Otomatik bir vekille: cevaptaki dosya yolları, satır atıfları ve tanımlayıcılar depoda var mı. Gerçek doğruluk ölçüsü değildir. Ayrıca kör bir LLM hakem kullanıldı.
14. **Puanlamada bir hata buldunuz mu?**
    Evet. Atıf kontrolü, birden çok dosyayla eşleşen bir dosya adında rastgele birini seçiyordu (hash sırası). Düzeltildi ve bir rapor değeri 0,13'ten 0,10'a indi.
15. **Güvenlik modeli nedir?**
    Yalnızca okuma, çalışma alanına hapsetme, her bileşende `O_NOFOLLOW`, gizli ve hassas dosya hariç tutma, boyut ve sayı sınırları, kod çalıştırmama. Prompt injection önlenmez, yalnızca "güvenilmeyen veri" olarak etiketlenir.
16. **Ollama kapalıysa ne olur?**
    Varsayılan yöntem sözcüksel aramaya düşer ve bunu yanıtta açıkça bildirir. Açıkça `semantic` istenirse hata verir. Grep ve okuma araçları çalışmaya devam eder.
17. **Önbellek bozulursa?**
    Açık bir hata mesajı verilir ve dosya silinmez. Kullanıcı verisi otomatik silinmez.
18. **İndeks ne kadar sürede kurulur?**
    1 149 sembolde soğuk yaklaşık 55 saniye, 7 000 sembolde 6–7 dakika. Önbellek sıcaksa saniyeler.
19. **Neden indeksi kalıcı yapmadınız?**
    Vektörler kalıcı; matris bellekte hızlıca yeniden kuruluyor (OpenJarvis için yaklaşık 8 saniye). Kalıcı indeks, tutarsızlık riskini ve karmaşıklığı artırırdı.
20. **8B model sonucu değiştirdi mi?**
    `qwen3:8b` sistem promptuna rağmen görevlerin üçte ikisinde hiç araç çağırmadı ve genel bilgiyle cevap verdi. Bu yüzden toolkit'in 8B'deki etkisi ölçülemedi. Düşünme modu kapsamı artırdı, ama uydurmayı da 0,77–0,87'ye çıkardı. Bu ders, model seçiminin ve araç çağırma uyumunun, retrieval kalitesi kadar önemli olduğu.
21. **Bu projeyi büyütmek için ne yapardınız?**
    İnsan etiketli bir değerlendirme seti, ek diller (tree-sitter), modül düzeyi sabitlerin indekslenmesi, dosya izleyiciyle artımlı yenileme.
22. **En büyük teknik borç nedir?**
    `package = false` (pip ile kurulamıyor), yalnızca Python desteği, LLM tabanlı etiketler, sabit Ollama adresi.
23. **Neden Claude Code için önermiyorsunuz?**
    Ölçümde token tasarrufu çıkmadı. Güçlü istemcilerin kendi araçları yeterli.
24. **Yapay zekâ ajanıyla geliştirme nasıl yönetildi?**
    Açık kurallar (CLAUDE.md), ön kayıt, dondurulmuş setler, her aşamada ham veriden doğrulama, yerel commit'ler ve sahibin onayı.
25. **Negatif bir sonucu nasıl raporladınız?**
    0,75 hedefi tutmadı, Claude Code'da tasarruf çıkmadı, H'nin RRF'ye üstünlüğü kanıtlanmadı. Hepsi raporlarda açıkça yazıyor.
26. **Ön kayıt neden önemli?**
    Sonuçlara bakıp metrik veya eşik değiştirmeyi (p-hacking) engeller.
27. **İstemciye gönderilen araç şemaları neden önemli?**
    Her turda tekrar işlenirler. 12 aracın şeması yaklaşık 5,6k karakter; araç sayısını azaltmak doğrudan token tasarrufudur.

## Alıştırmalar

1. **RRF'yi elle hesaplayın.** `tests/test_rrf_context.py`'deki küçük çalışma alanında, "gpu parse_cron_range" sorgusu için semantik ve BM25 sıralarını yazın, RRF puanlarını hesaplayın ve testin beklediği sırayı doğrulayın.
2. **k'yı değiştirin.** `RRFConfig(k=1)` ve `RRFConfig(k=1000)` ile `stage35_equivalence.py` benzeri bir betikte dev setinin sıralamasının nasıl değiştiğini görün. Sonuçları yalnızca dev setinde yorumlayın.
3. **Bütçe etkisi.** `scripts/demo.py`'deki `get_task_context` çağrısına `max_chars: 1500` verin. Hangi parçaların düştüğünü ve `limited` alanını inceleyin.
4. **Güvenlik denemesi.** Geçici bir depoda depo dışını gösteren bir sembolik bağ ve `secrets.py` oluşturun. `extract_source` ve `search_code` ile okumayı deneyin ve hata mesajlarını not edin.
5. **Geri düşüşü görün.** Ollama'yı kapatıp `demo.py`'yi çalıştırın. Yanıttaki `method` ve `fallback` alanlarını inceleyin, sonra Ollama'yı yeniden açın.

## İki dakikalık tanıtım

> "Küçük yerel dil modelleri kod depolarında soru yanıtlarken çok fazla bağlam tüketiyor. Dosyaları tek tek arayıp okuyorlar ve 16k pencereleri çabuk doluyor. Bunun için yerel çalışan bir MCP sunucusu geliştirdim; geliştirmeyi bir yapay zekâ kodlama ajanını yöneterek yaptım. Sunucu bir Python deposundaki her fonksiyon ve sınıfı AST ile çıkarıyor, yerel bir embedding modeliyle anlamsal olarak ve BM25 ile anahtar kelimeyle sıralıyor. Bu iki sıralamayı Reciprocal Rank Fusion ile birleştirip tek çağrıda, karakter bütçesi içinde, satır numaralı kaynak parçaları döndürüyor.
>
> Değeri varsaymak yerine ölçtüm. Dondurulmuş ve sonuçlardan önce kayda geçirilmiş test setleri kullandım, güçlü bir native araç taban çizgisi kurdum ve bulguları ham veriden doğruladım. 4 milyar parametreli bir modelle iki ayrı 30 görevlik değerlendirmede, tipik görevde işlenen token yaklaşık %84 azaldı. Daha büyük ve az bilinen depolarda cevap kalitesi de arttı. Daha küçük ve iyi bilinen kütüphanelerde, güçlendirilmiş bir taban çizgisine karşı ise kalite değişmedi; toplam token %45 azaldı ve bazı görevlerde araç daha pahalıya geldi. 8 milyarlık modele genellenemedi, çünkü o model araçları çoğunlukla hiç kullanmadı. Retrieval hedefim olan 0,75'e ulaşmadım ve Claude Code'da tasarruf görülmedi. Bu yüzden ürünü dar ama savunulabilir biçimde konumlandırdım: kaynakları sınırlı yerel modeller ve büyük Python depoları için."

## Ek: Stage 37 — sürüm kapısı (2026-12-28)

**Lisans.** Proje Apache-2.0 ile lisanslandı. `LICENSE` dosyası resmi metnin değiştirilmemiş kopyası. Benchmark dosyalarında üçüncü taraf projelerden (OpenJarvis, Celery, MCP SDK, httpx, Starlette, Click) kod alıntıları var. Bu alıntılar kendi lisanslarına tabi; ayrıntı `THIRD_PARTY_NOTICES.md` dosyasında. Bağımlılıklar pakete gömülmez, kurulumda indirilir.

**Demo.** `docs/DEMO.md` doğru cevabı koddan çıkarıyor ve kodu çalıştırarak doğruluyor: toplam 4 deneme (ilk deneme + 3 yeniden deneme), bekleme süreleri 0,5 s, 1 s ve 2 s. Kayıtlı çalıştırmadaki iki model cevabı da deneme sayısını yanlış söylüyor ve satır numaralarının çoğunu yanlış veriyor. Demo, toolkit'in doğru kodu bulduğunu gösteriyor; modelin doğru cevap verdiğini göstermiyor. Mülakatta bunu açıkça söyleyin.

**Komut satırı.** `developer-toolkit-mcp --help` ve `--version` artık çalışıyor. Eksik veya yanlış yapılandırmada traceback yerine tek satırlık bir hata mesajı çıkıyor (çıkış kodu 2).

**Güvenlik taramaları.**
- `pip-audit 2.10.1` bilinen bir açık bulmadı.
- `detect-secrets 1.5.0` Git geçmişinin tamamını taradı; gerçek bir sır bulunmadı.
- Temiz bir tarama projenin güvenli olduğunu kanıtlamaz; yalnızca bilinen açıkların ve kalıp eşleşmelerinin olmadığını gösterir.

**Mülakatta nasıl anlatılır?** "Ölçtüm, dar bir alanda işe yaradı, sınırlarını da yazdım" çizgisinde kalın.
- **Güçlü yan:** 4B model ve büyük Python depolarında medyan token azalması iki ayrı değerlendirmede tekrarlandı.
- **Zayıf yanlar:** 8B modelde ve Claude Code'da fayda görülmedi; retrieval hedefi tutmadı; insan incelemesi henüz yapılmadı.
- **Kullanılan algoritmalar:** BM25, embedding araması ve RRF yerleşik yöntemlerdir; bu projenin buluşu değildir. Projenin katkısı bunları güvenli, sınırlı ve ölçülmüş bir MCP aracında birleştirmektir.

