# Aşama 35.0 — Üretim RRF entegrasyonu

Commit: `d7d4046`; dal `release/stage35-productization`.

Etiketler: **ÖLÇÜLDÜ** (bu aşamada ölçüldü), **DOĞRULANDI** (testle veya ham veriyle kontrol edildi).

## 1. Önceki üretim yolu

`get_task_context` şu yoldan geçiyordu:

```
server.get_task_context → SemanticService.context(method="semantic")
  → _ensure_ready → SemanticRetrievalEngine.refresh (ilk çağrıda)
  → build_context(semantic_engine=engine)
      → engine.select_candidates(task) → yalnızca embedding benzerliği (A0)
      → scope_expansion → dependency_expansion → budget.pack_context → formatter
```

Stage 33'teki RRF koşulu (E) aynı paketleyiciyi kullanıyordu, ama sıralama `benchmarks/stage33_lab.py` içinde yapılıyordu. Bu bir benchmark kodu; tabanı korpusun anlık görüntüsü ve BM25'in de içinde olduğu özel bir sınıf. Bu kod üretime kopyalanmadı.

## 2. Yeni tasarım

| Bileşen | Değişiklik |
|---|---|
| `retrieval/semantic_engine.py` | `RRFConfig(k=60, depth=500)` (doğrulamalı: k 1..10 000, derinlik 1..500); `IndexSnapshot.bm25` (snapshot başına tembel kurulan BM25); `rrf_search()`; `select_candidates(ranking="semantic" veya "rrf")`; `_select_rrf()` |
| `context/engine.py` | `build_context(..., ranking="semantic")` parametresi aktarılıyor |
| `semantic_service.py` | `context(method="rrf" \| "semantic" \| "lexical")`, varsayılan `rrf`. Varsayılan istekte `EmbeddingError` olursa yöntem `lexical`'e düşer; yanıtta `fallback` alanı ve bir uyarı olur. Açık `semantic` isteği hata verir. |
| `server.py` | Araç şeması: `method` enum `["rrf","semantic","lexical"]`, varsayılan `"rrf"`. Açıklama yalnızca aracın kendisini anlatıyor. |

Ayrıntılar:

- **BM25 aynı anlık görüntüden kurulur.** Belgeler aynı snapshot'tan alınır ve `(dosya, başlangıç satırı, belge kimliği)` sırasıyla dizilir. Böylece semantik indeksle her zaman aynı belge kümesini sıralar. Yenilemeden sonra eski BM25 kullanılmaz (test: artımlı ekleme ve silme).
- **Birleştirme anahtarı `(dosya, belge kimliği)`'dir.** Nitelikli ad tekil değildir (property getter ve setter), bu yüzden anahtar olarak kullanılmaz.
- **Eşitlik çözümü belirlenimcidir.** Sıra şöyledir: RRF puanı, en iyi tekil sıra, dosya, ad (`fusion.reciprocal_rank_fusion`).
- **Ek model çağrısı yok.** Sorgu bir kez embed edilir; BM25 tamamen yereldir.
- **Güvenlik katmanı değişmedi.** Paketleme aynı güvenli okuyucudan geçer.
- **Geri dönüş.** `method="semantic"` eski davranışı birebir verir; `lexical` Ollama gerektirmez.

## 3. Eşdeğerlik ve testler

- **Benchmark RRF ile eşdeğerlik** [ÖLÇÜLDÜ]. `benchmarks/stage35_equivalence.py` → `benchmarks/results/stage35/rrf-equivalence-dev.json`. 20/20 Stage 33 dev görevinde sıralama da paketlenen parçalar da aynı. Stage 33'te E koşuluyla ölçülen sonuçlar bu yüzden üretim koduna aktarılabilir.
- **Yeni testler.** `tests/test_rrf_context.py` (19 test) şunları kapsıyor:
  - tam tanımlayıcıda RRF'nin semantikten üstün sıralaması;
  - BM25 eşleşmesi olmayınca semantik sıralamanın korunması;
  - motorlar ve çağrılar arasında belirlenimcilik;
  - aynı nitelikli adı taşıyan iki sembol;
  - limit ve göreli yollar;
  - artımlı ekleme ve silmede BM25'in snapshot'a bağlı olması;
  - çalışma alanı dışına bakan sembolik bağ;
  - geçersiz veya özel `RRFConfig`;
  - bilinmeyen sıralama;
  - pencere temsili reddi;
  - yenileme gerekliliği;
  - boş depo;
  - 40, 200 ve 12 000 karakter bütçeleri;
  - çok dosyalı bağlam.
- **Diğer testler.** `tests/test_semantic_service.py` varsayılan, açık semantik, geri düşüş ve açık semantikte geri düşmeme durumlarını; `tests/test_mcp.py` şemayı (enum ve varsayılan) sınar.
- **Var olan iki testin güncellenmesi.** Arayüz bilinçli olarak değiştiği için iki test güncellendi. Onaylar zayıflatılmadı; yeni durumlar ayrı testlerle eklendi.
- **Tam paket** [ÖLÇÜLDÜ]. 1 653 test geçti, ruff temiz. MCP doğrulaması 72/72, temiz klonda da 72/72.

## 4. Gecikme ve bellek

OpenJarvis pinli kopyası, 6 198 sembol, sıcak önbellek, 5 sorgu × 2 tur [ÖLÇÜLDÜ]:

| Yöntem | Çağrı başına süre |
|---|---|
| `semantic` | 1,5–1,9 s |
| `rrf` | 1,6–1,7 s (ilk çağrı 2,3 s; BM25 kurulumu dahil) |
| `lexical` | 4,3–4,6 s |

Notlar:
- İndeks kurulumu 8,2 s; süreç belleği en çok 516 MiB.
- RRF'nin ek maliyeti, BM25'in snapshot başına bir kez kurulmasıdır (yaklaşık 0,7 s).
- Sürelerin çoğu sorgu embedding'i ve paketlemeden geliyor. Ölçüm sırasında GPU'da aynı anda bir ajan deneyi çalışıyordu, bu yüzden mutlak değerler yüksek olabilir.

## 5. Yeni sette çevrimdışı sonuç (olumsuz bulgu dahil)

Ön kayıtlı yeni set (`benchmarks/grounded_tasks_stage35_eval.json`, 30 görev), kanıt öğesi recall'u [ÖLÇÜLDÜ]. Kaynak: `benchmarks/results/stage35/offline-confirm-20261227.json`.

| Bütçe | BM25 | Semantik (A0) | **RRF (varsayılan)** | H (deneysel) |
|---|---|---|---|---|
| 4k | 0,237 | 0,313 | 0,310 | 0,333 |
| 8k | 0,368 | 0,471 | 0,456 | 0,477 |
| **12k** | 0,434 | **0,571** | **0,509** | 0,589 |
| 24k | 0,533 | 0,612 | 0,616 | 0,657 |
| MRR | 0,382 | 0,479 | 0,561 | 0,546 |

Eşleşik karşılaştırmalar (n = 30, bootstrap %95 GA):

| Karşılaştırma | Bütçe | Fark | %95 GA | Kazanç/kayıp/beraberlik |
|---|---|---|---|---|
| RRF − A0 | 12k | −0,062 | [−0,156; 0,027] | 4/8/18 |
| RRF − A0 | 4k, 8k, 24k | −0,015 … +0,004 | sıfırı içeriyor | |
| RRF − BM25 | 12k | +0,074 | [0,007; 0,147] | |
| H − RRF | 12k | +0,081 | [0,020; 0,147] | 7/1/22 |

Yorum:
1. **RRF bu yeni sette semantik sıralamadan iyi değil.** 12k'da sayısal olarak daha kötü, ama fark anlamlı değil. Diğer bütçelerde eşitler. İlk hedefi daha üst sıraya koyuyor (MRR 0,561'e karşı 0,479), fakat 12k paketine daha az kanıt bölgesi sığıyor.
2. **Dört setin tamamına bakılınca** (Stage 33 dev, val, held-out ve Stage 35), 12k'da RRF − A0 farkları sırasıyla +0,046, +0,033, +0,066 ve −0,062. 90 görevin ağırlıklı ortalaması yaklaşık +0,015, yani pratikte eşitlik.
3. **H bu sette 12k'da RRF'den anlamlı olarak iyi.** Stage 33 held-out'ta öyle değildi (0,564'e karşı 0,572). Tek bütçede ve çoklu karşılaştırma içinde elde edildi, bu yüzden tek başına üretime almak için yeterli değil.
4. **0,75 hedefi** yeni sette de karşılanmadı. En iyi değer H ile 0,589.

## 6. Varsayılan kararı

RRF varsayılan olarak kaldı. Gerekçeler:
- Ciddi bir gerileme yok: dört setin hiçbirinde anlamlı kötüleşme yok.
- Dört setin üçünde RRF daha iyi.
- Sıralama kalitesi (MRR) daha iyi.
- Stage 33'te ajan düzeyindeki iyileşmenin kaynağı olan yapılandırma bu.

Yine de "RRF semantikten daha iyidir" iddiası **yapılmayacak**. Dokümantasyonda şu ifade kullanılacak: "Dört setin üçünde daha iyi, yeni sette eşit veya biraz daha kötü (anlamlı değil)."

Bu karar Stage 35 setinin sonucunu da hesaba katıyor. Dolayısıyla Stage 35 seti bu karar için artık tamamen "dokunulmamış" değil. Varsayılan değiştirilmediği, yalnızca korunduğu için bir ayar yapılmış sayılmaz.

## 7. H (sorgu genişletme) neden üretime alınmadı?

- Her sorguda bir üretim modeli çağrısı gerekiyor. Bu, gecikme, GPU kullanımı ve ajan modeliyle VRAM rekabeti demek.
- Ollama'da bir chat modeli kurulu olmasını şart koşuyor.
- Kazancı tutarsız: Stage 33 held-out'ta 12k'da yok, Stage 35'te var.
- Benchmark'ta yeniden yazımlar önbellekte (`benchmarks/results/stage33/rewrite-cache.jsonl`). Üretimde ise zaman aşımı ve geri düşüş mantığı yazılması gerekir.

Karar: H, `benchmarks/stage33_retrieval.py` içinde deneysel bir yapılandırma olarak kalıyor. Gelecekte açıkça etkinleştirilen bir seçenek olarak eklenmesi, yeni bir değerlendirme setiyle sınanmalı.
