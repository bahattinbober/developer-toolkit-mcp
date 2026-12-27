# Retrieval kök neden analizi (Aşama 31.3)

**Kapsam:** yalnızca geliştirme setleri (OpenJarvis dev 7, OpenJarvis supplement 2, Celery dev 6; 51 kanıt öğesi).

**Araç:** `benchmarks/diagnose_stage31.py`. Sonuçlar: `benchmarks/results/stage31/diag-*-20261227.json`.

## 1. Yöntem

Her kanıt öğesi için önce bir **sahip doküman** belirlenir: öğenin boş olmayan satırlarının çoğunu içeren en içteki sembol dokümanı. Öğe, ilk kaybedildiği aşamaya atanır:

| Aşama | Anlamı |
|---|---|
| `covered` | Satırların en az %50'si pakette |
| `no_owner` | Hiçbir sembol dokümanı öğeyle örtüşmüyor (modül düzeyi kod) |
| `not_retrieved` | Sahip, yöntemin ilk 500 sonucunda yok |
| `below_cutoff` | Sahip sıralanmış ama 50 adaylık sınırın altında |
| `not_packed` | Sahip aday listesinde ama hiç satırı paketlenmedi (bütçe, parça sınırı, dosya sınırı, sıralama) |
| `truncated` | Sahip paketlendi ama kanıt, paketlenen dilimin dışında kaldı |

## 2. Özgün motorda (A0) kayıp dağılımı

12k bütçe, 51 öğe:

| Yöntem | covered | no_owner | not_retrieved | below_cutoff | not_packed | truncated |
|---|---|---|---|---|---|---|
| Semantik | 26 | 1 | 5 | 3 | **10** | **6** |
| BM25 | 21 | 1 | 4 | **14** | 7 | 4 |
| RRF | 25 | 1 | 3 | 4 | **14** | 4 |

24k bütçede semantik yöntemle kapsanan öğe yalnızca 30 olur. Bütçeyi iki katına çıkarmak kayıpların çoğunu gidermiyor.

## 3. Kök nedenler (etki sırasıyla)

### 3.1 Bütçe, ilk birkaç adayın tam gövdelerine harcanıyor (`not_packed`)

`pack_context`, aday sırasına göre her sembolden baştan itibaren en fazla 120 satır alıyor. 12k karakterlik bütçe 4–7 sembol gövdesiyle doluyor. 7., 8., 14., 15. ve 23. sıradaki doğru sahipler bu yüzden pakete girmiyor.

Örnekler:
- `LoopGuard._detect_ping_pong` (7. sıra)
- `SessionStore.decay` (8. sıra)
- `OllamaEngine.generate` (14. sıra)
- `Celery.conf` (15. sıra)
- `TaskScheduler._poll_loop` (23. sıra)

### 3.2 Büyük sembollerde baş-120 kesimi (`truncated`)

Kanıt, sembolün derinlerinde kalıyor. Sahip semantik olarak 1. sırada olsa bile kanıt paketlenmiyor.

| Sembol | Uzunluk | Kanıtın sembol başına uzaklığı |
|---|---|---|
| `Task.apply_async` | 168 satır | 142 ve 162 satır |
| `AgentExecutor._invoke_agent_impl` | 411 satır | 382 satır |
| `TelemetryStore` (sınıf dokümanı) | 271 satır | 211 satır |

### 3.3 Çok adımlı zincirlerde uzak halkalar bulunmuyor (`not_retrieved`, `below_cutoff`)

Cross-module görevlerde zincirin uzak halkaları sorguyla sözcük olarak da anlam olarak da örtüşmüyor:
- `check_ssrf` ve `is_private_ip`: sorguda "SSRF" kelimesi geçmiyor, "server-side request forgery" geçiyor.
- `resolve_json_or_file`
- `InstrumentedEngine.generate`
- `_reject_source_tree` (59. sıra)
- `SessionStore._consolidate` (98. sıra)

Bu halkalar statik çağrı grafiğinde tohumlardan 1–2 adım uzakta, ama retrieval sıralamasında görünmüyor.

### 3.4 BM25 daha çok sıralama derinliğinden kaybediyor

BM25'te 14 öğe 50 adaylık sınırın altında kalıyor. Semantik yöntem sahipleri daha üst sıralara yerleştiriyor, ama doğru dokümanı 1. sıraya koyma oranı ancak orta düzeyde: OpenJarvis dev'de MRR 0,73.

### 3.5 Kontrol edilen ve baskın olmadığı görülen etkenler

| Etken | Bulgu |
|---|---|
| Modül düzeyi kod (`no_owner`) | 1 öğe |
| Çıkarma hataları ve boş paketler | 0 |
| Hard-negative sızması | 0 |
| Bağımlılık genişletmesi | Pakete kaynak eklemiyor, yalnızca meta veri üretiyor. Kayba neden olmuyor, ama kapsamı da artırmıyor. |

## 4. Çıkarımlar ve uygulanan deneyler

| Kök neden | Denenen çözüm | Sonuç (ayrıntı `OPTIMIZATION_EXPERIMENTS_TR.md`'de) |
|---|---|---|
| 3.1 ve 3.2 | Odak paketleme: imza + sorgu terimi pencereleri | Geliştirmede +0,075 … +0,14; doğrulamada +0,02 … +0,05 ve tutarsız |
| 3.2 | A2: pencere indeksi + eşleşen pencere | Geliştirmede +0,15, doğrulamada +0,13, held-out'ta +0,18 |
| 3.3 | Çağrı grafiği genişletmesi | 12k'da −0,02 … −0,04; 24k'da +0,02 |
| 3.3 | Sorgu normalizasyonu | Uygulanmadı. Bkz. `OPTIMIZATION_EXPERIMENTS_TR.md` §5 |

## 5. Sınırlamalar

- Teşhis A0 ve odak konfigürasyonlarında yapıldı. A2'nin kayıp dağılımı ayrıca çıkarılmadı.
- Sahip doküman sezgiseldir: en içteki ve örtüşmesi en büyük doküman seçilir.
- 51 öğe küçük bir örneklemdir; dağılımlar yön gösterir, kesin değildir.
