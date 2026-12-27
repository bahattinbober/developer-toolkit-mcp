# Aşama 33.9 — Ön kayıtlı final held-out benchmark

Tarih: 2026-12-27. Bütün sayılar **[ÖLÇÜLDÜ]**. Held-out bir kez çalıştırıldı ve ön kayıt sonuçlardan sonra değiştirilmedi.

| | |
|---|---|
| Ön kayıt | `benchmarks/results/stage33/final-protocol-preregistration.md` (commit `0eeb1a9`, ek `c8f2fe5`; ikisi de held-out'tan önce) |
| Veri | `benchmarks/grounded_tasks_stage33_holdout.json`: 30 görev, 3 depo × 10 kategori, sha256 `9c7c841b…5715` |
| Çevrimdışı sonuçlar | `benchmarks/results/stage33/offline-holdout-final-20261227.json` |
| Ajan sonuçları | `agent-holdout-20261227.jsonl` (270 çalıştırma), `agent-holdout-summary-20261227.json` |
| Hakem | `judge-holdout-20261227.jsonl` |

**Yürütme notu:** İlk held-out çevrimdışı çalıştırması, sahibin isteğiyle verilen duraklatmada çıktı yazmadan kesildi; o çalıştırmanın hiçbir sonucu okunmadı. Duraklatmadan sonra yeniden başlatılan çalıştırma, ön kayıtlı tek çalıştırmadır. Gömme önbelleği duraklatma sırasında kayboldu ve kalıcı bir yolda yeniden kuruldu. Bu yalnızca süreyi etkiler; sonuçlar içerik anahtarlı vektörlerle aynı şekilde hesaplanır.

## 1. Çevrimdışı retrieval (birincil metrik: kanıt öğesi recall'u)

| Yapılandırma | 4k | 8k | **12k** | 24k | R@10 (12k) | R@50 (12k) | p95 |
|---|---|---|---|---|---|---|---|
| BM25 | 0,303 | 0,394 | 0,458 | 0,553 | — | 0,70 | 0,04 s |
| A0 (ürün varsayılanı) | 0,278 | 0,414 | 0,506 | 0,592 | 0,53 | 0,73 | 0,19 s |
| A2 | 0,278 | 0,392 | 0,442 | 0,517 | — | 0,76 | 0,19 s |
| RRF | 0,297 | 0,406 | **0,572** | **0,667** | 0,52 | 0,83 | 0,20 s |
| AD_rrf | 0,314 | 0,406 | 0,453 | 0,656 | — | 0,83 | 0,56 s |
| **H** (`rrfrw`) | **0,339** | **0,481** | 0,564 | 0,600 | **0,59** | **0,86** | 0,19 s + 1 LLM çağrısı |

Eşleşik karşılaştırma, H − referans (n = 30, %95 bootstrap GA, K/K/B, işaret testi):

| Bütçe | H − A0 | H − RRF |
|---|---|---|
| 8k | +0,067 [−0,058, +0,189] 9/4/17, p = 0,27 | **+0,075 [+0,028, +0,128] 7/0/23, p = 0,016** |
| 12k | +0,058 [−0,064, +0,181] 7/3/20, p = 0,34 | −0,008 [−0,058, +0,036] 2/2/26, p = 1,0 |
| 24k | +0,008 [−0,106, +0,117] 6/4/20 | −0,067 [−0,175, +0,008] 1/3/26 |

- Altı yöntemin hepsinin 0 aldığı görev sayısı: 3.
- Doğrulamada görülen H üstünlüğü 12k'da held-out'a **taşınmadı** (RRF ile eşit). 8k'da taşındı.
- Ürün varsayılanı A0, RRF'den 12k'da 0,066 geride. Bu bulgu Aşama 31'deki gözlemle tutarlı.

## 2. Ajan sonuçları (n = 30 görev; B, F, H için 2 tekrar)

| Koşul | İddia kapsamı | Tüm iddialar | Kanıt (esnek) | Uydurma vekili | Kaçınma | Başarısız/taşma | Medyan token | Ortalama token | p90 token | Medyan süre |
|---|---|---|---|---|---|---|---|---|---|---|
| B native | 0,631 | 0,433 | 0,381 | 0,13 | 0,20 | 0 | 36 122 | 40 977 | 94 209 | 17,5 s |
| D native + repo map | 0,489 | 0,300 | 0,267 | 0,13 | 0,03 | 1 | 41 434 | 50 213 | 95 711 | 17,6 s |
| E native + RRF | 0,775 | 0,533 | 0,494 | 0,07 | 0,03 | 0 | 5 937 | 20 614 | 60 228 | 12,3 s |
| F native + A0 (ürün) | 0,672 | 0,433 | 0,481 | 0,13 | 0,10 | 0 | 6 142 | 23 288 | 74 310 | 11,7 s |
| **H native + rrfrw** | **0,828** | **0,600** | 0,481 | 0,10 | 0,03 | 0 | 5 994 | **14 418** | **50 633** | 20,5 s |
| X yalnız A0 | 0,631 | 0,433 | 0,378 | 0,10 | 0,03 | 1 | 5 211 | 15 472 | 53 435 | 11,0 s |

Token sayıları H'nin araç içi sorgu genişletmesini de içeriyor (medyan 140 token).

**Belirlenimcilik:** B, F ve H'nin iki tekrarı 30 görevin 30'unda aynı puanı verdi (temperature 0, seed 0). İkinci tekrar varyans bilgisi eklemiyor. Kalan belirsizlik görev örneklemesinden geliyor.

### Eşleşik testler

| Karşılaştırma | İddia kapsamı farkı | %95 GA | K/K/B | p | Medyan token oranı |
|---|---|---|---|---|---|
| **H − B** | **+0,197** | **[+0,078, +0,328]** | 12/2/16 | **0,013** | **0,166** |
| E − B | +0,144 | [+0,036, +0,267] | 11/3/16 | 0,057 | 0,164 |
| F − B | +0,042 | [−0,094, +0,178] | 10/7/13 | 0,63 | 0,170 |
| X − B | 0,000 | [−0,142, +0,136] | 9/8/13 | 1,00 | 0,144 |
| D − B | −0,142 | [−0,278, −0,017] | 3/9/18 | 0,15 | 1,147 |
| H − E | +0,053 | [0,000, +0,114] | 5/1/24 | 0,22 | 1,010 |
| H − F | +0,156 | [+0,050, +0,278] | 8/1/21 | 0,039 | — |

Depo kırılımı (iddia kapsamı; H medyan token yaklaşık 5,6k–6,2k):

| Depo | B | E | F | H | B medyan token |
|---|---|---|---|---|---|
| Celery | 0,675 | 0,700 | 0,583 | 0,750 | 56 675 |
| MCP SDK | 0,658 | 0,867 | 0,767 | 0,892 | 30 644 |
| OpenJarvis | 0,558 | 0,758 | 0,667 | 0,842 | 22 589 |

## 3. Ön kayıtlı kapılar

| # | Kapı | Ölçüm | Sonuç |
|---|---|---|---|
| 1 | Kalite: H 12k kanıt öğesi recall'u ≥ 0,75 | 0,564 | **KARŞILANMADI** |
| 2 | Doğruluk eşdeğersizliği: H − B GA alt sınırı ≥ −0,05 | +0,078 | Karşılandı (üstünlük) |
| 3 | Halüsinasyon: H uydurma oranı ≤ B + 0,05 | 0,10 ≤ 0,18 | Karşılandı |
| 4a | Medyan token ≥ %25 düşük ve 2 sağlanmış | −%83 | Karşılandı |
| 4b | H − B ≥ +0,10 ve token H ≤ B | +0,197 | Karşılandı |
| 4c | Başarısızlık/taşmada ≥ 3 görev azalma | 0 → 0 | Karşılanmadı (B'nin de başarısızlığı yok) |
| 5 | Operasyonel | `STAGE33_SECURITY_AND_REGRESSION_TR.md` | Karşılandı |

**Ön kayıtlı karar kuralının sonucu:** 1 karşılanmadı, 2–4 karşılandı → **B: dar, uzmanlaşmış ürün** ("düşük tokenlı soru-cevap bağlamı").

## 4. Geçerlilik sınırları ve alternatif açıklamalar

1. **B'nin tur sınırı.** B, 30 görevin 17'sinde 10 tur sınırına ulaştı ve cevaba zorlandı; 6 görevde cevap vermekten kaçındı. H'de zorlanan görev sayısı 1. Bu sınır bütün koşullar için aynı ve ön kayıtlı, ama 4B bir modelle daha uzun bir tur bütçesi B'nin doğruluğunu artırabilirdi. Bu durumda B'nin token maliyeti de daha da artardı (her ek tur birikmiş bağlamı yeniden işler). Doğruluk farkının bir kısmı "B'ye daha çok tur verilseydi kapanırdı" hipotezine açık. **[DOĞRULANMADI]**
2. **İddia kapsamı bir anahtar kelime vekili.** Hakem sonuçları `STAGE33_ANSWER_QUALITY_TR.md`'de. Uydurma vekili yanlış pozitifler içeriyor (ör. örnek dizedeki "Francisco"); mutlak oranlar değil, yalnızca karşılaştırmalar anlamlı.
3. **Tek model (qwen3.5:4b), tek makine.** 7–14B modellerde güçlü native gezinmenin farkı kapatması mümkün. Aşama 32'de Claude Code ile tasarruf görülmemişti.
4. **Daha basit alternatif.** E (LLM'siz RRF) kazancın büyük kısmını veriyor (H − E = +0,053, p = 0,22). Sorgu genişletmenin ek değeri held-out'ta kanıtlanmadı. Ürün için E'nin basitliği ağır basıyor.
5. **Ürün varsayılanı A0 (F) B'den anlamlı derecede iyi değil** (+0,042, p = 0,63). Bugünkü ürün bu kazancı vermiyor. Kazanç için varsayılanın RRF'ye geçmesi gerekiyor.
6. Etiketler ve görevler aynı ekosistemde, aynı kişi tarafından yönetilen izole LLM yazarlarınca üretildi. Held-out geliştirici ajan tarafından görülmedi, ama bağımsız değil.

## 5. Model genişletme planı (onay gerekir, uygulanmadı)

- 7–8B ve 14B bir model (ör. `qwen3:8b`, `qwen3:14b`) ile aynı harness'te B, E ve H koşullarını held-out benzeri yeni bir sette çalıştırmak. Model indirmek onay gerektirir; bu VRAM'de 14B ancak Q4 ile sığar. **[TAHMİN]**
- B için tur bütçesi ablasyonu (10 / 20 / 30 tur): doğruluk farkının tur sınırına ne kadar bağlı olduğunu ölçer.
- Yeni held-out: bu set bir kez kullanıldı. Bundan sonraki her ayar yeni bir sette raporlanmalı.
