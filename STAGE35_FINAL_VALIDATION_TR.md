# Aşama 35 — Son doğrulama (ön kayıtlı ölçütler)

Tarih: 2026-12-28.

| | |
|---|---|
| Protokol | `STAGE35_EVALUATION_PROTOCOL_TR.md`; çalıştırmalardan önce commit `3cd169d` |
| Set | `benchmarks/grounded_tasks_stage35_eval.json`, sha256 `ecb33bf8…f6ad`, 30 görev (httpx, Starlette, Click) |
| Ham veri | `benchmarks/results/stage35/agent-confirm-20261227.jsonl` (150 çalıştırma), `offline-confirm-20261227.json`, `judge-confirm-20261227.jsonl` |
| Özetler | `agent-confirm-summary-4b.json`, `agent-confirm-summary-8b.json` |

## 1. Kabul ölçütleri

| # | Ölçüt | Sonuç | Karar |
|---|---|---|---|
| 1 | 4B doğruluk eşdeğersizliği: P30 − N30 iddia kapsamı GA alt sınırı ≥ −0,05 | Fark −0,017, %95 GA [−0,100; +0,067] | **SAĞLANMADI** (sonuçsuz: fark sıfıra yakın, GA geniş) |
| 2 | 4B verimlilik: P30 medyan toplam token ≤ N30 × 0,75 | 6 339 ≤ 39 670 × 0,75 (oran 0,16). Toplamların oranı 0,55; görev başına oranların medyanı 0,66 | **SAĞLANDI** |
| 3 | 4B halüsinasyon: P30 uydurma ≤ N30 + 0,05 | 0,33 ≤ 0,42 | **SAĞLANDI** |
| 4 | 8B'de 1–3'ün sağlanması | 8B görevlerin üçte ikisinde araç çağırmadı; iddia kapsamı 0,27–0,28 | **SAĞLANMADI** (araç kullanımı yok) |
| 5 | Tur bütçesi raporu (N10 − N30) | −0,008 (GA −0,042 … +0,025); N10 tokenı 31,1 bin, N30 39,7 bin | Raporlandı |
| 6 | Çevrimdışı 12k RRF kanıt öğesi recall'u ≥ 0,75 | 0,509. Semantik 0,571, BM25 0,434, deneysel H 0,589 | **SAĞLANMADI** |

**Ön kayıtlı karar kuralı:** "1–3 4B'de sağlanırsa ürün iddiası doğrulanmış olur." 1 sağlanmadığı için **ürün iddiası yeni sette tam olarak doğrulanmadı.**

Doğrulanan kısım şudur:
- 4B'de tipik görevin medyan işlenen tokenı belirgin biçimde azaldı.
- Halüsinasyon vekili artmadı.
- Doğrulukta ölçülebilir bir fark yok. Ancak 0,05'lik bir düşüşü dışlayacak kadar kesinlik de yok.

## 2. Diğer ölçümler (4B, P30 − N30)

| Ölçüm | Değer |
|---|---|
| LLM hakemi, desteklenen iddia oranı | −0,017 (GA −0,075 … +0,042) |
| Esnek kanıt | −0,05 (GA −0,25 … +0,15) |
| Model süresi | −5,9 s (GA −11,5 … −0,3); medyan 13,3 s'ye karşı 16,2 s |
| Kuyruk | P30'un p90 tokenı 188 901; 11/30 görevde P daha pahalıydı. En kötü görev `httpx_env_proxy_routing`: 277 bine karşı 78 bin. |
| Taşma | Hiçbir koşulda yok |
| Zaman aşımı | Yok |
| Başarısız çalıştırma | Yok |

## 3. Stage 33 ve Stage 35 karşılaştırması

| | Stage 33 held-out | Stage 35 seti |
|---|---|---|
| Depolar | OpenJarvis (183 bin satır), Celery (45 bin), MCP SDK (22 bin) | httpx (9 bin), Starlette (7 bin), Click (13 bin) |
| Taban | B: 10 tur, `find_definition` yok, bağlam yönetimi yok | N: 30 tur, `find_definition` var, bağlam yönetimi var |
| Bağlam koşulu | E: benchmark RRF | P: üretim RRF (E ile eşdeğerliği kanıtlandı) |
| Medyan token (taban → bağlam) | 36 122 → 5 937 | 39 670 → 6 339 |
| İddia kapsamı (taban → bağlam) | 0,631 → 0,775 (anlamlı artış) | 0,842 → 0,825 (fark yok) |
| Çevrimdışı 12k, RRF / semantik | 0,572 / 0,506 | 0,509 / 0,571 |

**Yorum [HİPOTEZ].** Toolkit'in doğruluk katkısı büyük ve az bilinen depolarda, zayıf bir taban çizgisine karşı görülüyor. Küçük ve iyi bilinen kütüphanelerde, güçlü bir taban çizgisine karşı kaybolabiliyor. Token azalması ise iki koşulda da tipik görevde büyük.

## 4. Ürün iddiası için sonuç

Dokümantasyonda kullanılacak ifade şudur:

> In two frozen 30-task evaluations with `qwen3.5:4b`, adding `get_task_context` to native search and read tools reduced the median processed tokens per task by about 83–84 %. Totals fell by 45 % on the newer set, and on 11 of its 30 tasks the agent used more tokens. Answer quality improved on the larger, older set (+0.14 claim coverage) and was unchanged on the newer, smaller set (−0.02, CI −0.10 to +0.07). The benefit did not transfer to `qwen3:8b`, which mostly answered without using tools.

Yapılmayacak iddialar:
- maliyet tasarrufu;
- hız artışı (model süresi yalnızca yaklaşık 6 s kısaldı);
- doğruluk artışı garantisi;
- 8B ve üzeri modellerde fayda;
- RRF'nin semantik aramadan genel olarak üstün olduğu.
