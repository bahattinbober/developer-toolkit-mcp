# Performans, güvenlik ve gerileme raporu (Aşama 31.7–31.8)

Tarih: 2026-12-27.

**Ortam:**
- WSL2, Ubuntu 24.04, 16 çekirdek, 7 GB RAM; GPU görünmüyor.
- Ollama 0.40.26, `nomic-embed-text:latest` (768 boyut).
- Ölçümler tek makinede ve tek tekrarla yapıldı; süreler ±%10 civarı oynayabilir.

## 1. İndeks maliyeti

Ölçüm `benchmarks/measure_index_cost.py` ile yapıldı. Her ölçüm için yeni bir önbellek ve ayrı bir süreç kullanıldı.

| Korpus | Temsil | Doküman | Gömme parçası | Soğuk build | Sıcak build | En yüksek RSS | Önbellek dosyası |
|---|---|---|---|---|---|---|---|
| OpenJarvis | sembol | 6 198 | 6 679 | 384 s | 6,7 s | 524 MiB | 26,7 MiB |
| OpenJarvis | pencere W40/10 | 6 198 | 7 422 | 391 s | 7,0 s | 594 MiB | 29,6 MiB |
| Celery | sembol | 3 617 | 3 717 | 135 s | 2,7 s | 298 MiB | 14,9 MiB |
| Celery | pencere W40/10 | 3 617 | 3 748 | 179 s | 2,8 s | 306 MiB | 15,0 MiB |
| MCP SDK 1.30 | sembol | 1 073 | 1 149 | 46 s | 0,8 s | 124 MiB | 4,6 MiB |
| MCP SDK 1.30 | pencere W40/10 | 1 073 | 1 177 | 41 s | 0,8 s | 128 MiB | 4,7 MiB |

Notlar:
- Pencere temsili, sığan sembollerde sembol metnini yeniden kullanıyor. Ek gömme yükü OpenJarvis'te %11, Celery'de %1 düzeyinde.
- Celery soğuk build'deki +44 s farkın bir kısmı Ollama değişkenliğinden kaynaklanıyor olabilir.
- OpenJarvis'te soğuk build 6–7 dakika sürüyor. MCP sunucusunda bu süre ilk semantik çağrının içinde geçiyor (bilinen kısıt).

## 2. Sorgu gecikmesi (sıcak indeks)

| Korpus | Sorgu gömme (medyan) | Vektör arama (medyan / en yüksek) |
|---|---|---|
| OpenJarvis, sembol | 62 ms | 16 / 33 ms |
| OpenJarvis, pencere | 64 ms | 17 / 39 ms |
| Celery, sembol | 59 ms | 11 / 20 ms |
| Celery, pencere | 56 ms | 7 / 15 ms |
| MCP SDK, sembol / pencere | 56 / 57 ms | 4 / 4 ms |

Retrieval ve paketleme dahil uçtan uca p95 gecikme (held-out, 12k):

| Konfigürasyon | p95 |
|---|---|
| Semantik | 0,17 s |
| A2 | 0,17 s |
| BM25 | 0,03 s |
| Lexical | 2,76 s |

Lexical aramanın yavaşlığı, her sorguda dosya sistemini taramasından geliyor. Odak paketleme (F/WF) p95'i 0,22–0,25 s'ye çıkarıyor. Bütün değerler 2 s eşiğinin altında.

## 3. Gerileme kontrolü

- **Varsayılan davranış değişmedi.** A0 doğrulama satırları, Aşama 30.3.10'da kaydedilen 72 satırla birebir aynı. Fark yalnızca zamanlama alanlarında ve o çalıştırmada açık olan availability raporu alanlarında.
- **Yeni seçenekler varsayılan olarak kapalı:** `pack_context(focus=…)` ve `expand_callees`. MCP araçlarına bağlı değiller, yalnızca değerlendirme sürücüsünden kullanılıyorlar.
- **Testler ve lint:** `uv run python -m pytest -q` ile 1589 test geçiyor (başlangıçta 1571). `uv run ruff check src tests benchmarks scripts` temiz.
- **Mevcut testler gevşetilmedi.** Yeni testler:
  - `tests/test_stage31_experimental.py`: 13 test.
  - Held-out manifest testi: 2 test.
  - Probe native araç testleri: 3 test.

## 4. Sorgu dayanıklılığı (Aşama 31.7)

Her geliştirme sorgusu için, ayırt edici kelimelerinden kaçınan bir başka ifade yazıldı: `benchmarks/stage31_paraphrases_dev.json`, 15 sorgu. 12k bütçe:

| Konfigürasyon | Orijinal | Başka ifade | Fark | MRR (orijinal → başka ifade) |
|---|---|---|---|---|
| A0 semantik | 0,537 | 0,322 | −0,215 | 0,73 → 0,49 |
| A0 RRF | 0,527 | 0,341 | −0,186 | 0,59 → 0,43 |
| A2 | 0,686 | 0,443 | −0,243 | 0,79 → 0,54 |

**Yorum:**
- Kapsam, büyük ölçüde sorgudaki kelimelerin koddaki tanımlayıcılarla örtüşmesine dayanıyor.
- Sembol adı içermeyen, doğal dilde yazılmış bir soruda bütün yapılandırmalar yaklaşık üçte bir kayıp yaşıyor.
- A2'nin göreli üstünlüğü korunuyor.
- Başka ifadeleri aynı yazar yazdı; sonuç kesin değil, yön gösterir.

## 5. Güvenlik

- **Odak paketleme** dosyaları yalnızca `read_source_text` ve `validate_source_path` ile okuyor. Bu okuma O_NOFOLLOW kullanıyor, boyut sınırı uyguluyor ve hassas, yok sayılan ve gizli yolları reddediyor. Hassas bir dosya (`.env.py`) paketlenmiyor; test var.
- **Çağrı genişletmesi** aynı güvenli okuyucuyu kullanıyor. Symlink'li bir kaynak takip edilmiyor; test var. Kod çalıştırılmıyor, yalnızca AST okunuyor. Belirsiz çağrılar uydurulmuyor, atlanıyor; her kenarın kesinliği kayda geçiyor.
- **Yerel model deneyi** OpenJarvis'in kullanıcı checkout'unda değil, sabitlenmiş commit'in `git archive` kopyasında (scratch) çalıştı. Böylece `shell_exec` gerçek depoyu değiştiremez. Gerçek deponun izlenen Python kaynakları her çalıştırmadan sonra parmak iziyle kontrol edildi.
- **Gizli bilgi ve ağ:** Kimlik bilgisi okunmadı, ağ erişimi yalnızca yerel Ollama'ya yapıldı.
