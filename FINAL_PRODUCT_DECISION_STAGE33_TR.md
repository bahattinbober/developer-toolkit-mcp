# Aşama 34.0 — Ürün kararı

Tarih: 2026-12-27. Dal `optimization/phase-33-product-validation`. Push, merge, tag ve yayın yok.

## Karar: **B — dar, uzmanlaşmış ürün**

> Yerel küçük modellerle (bu programda ölçülen: 4B) çalışan MCP ajanları için **düşük tokenlı "kod hakkında soru-cevap" bağlam aracı**. Güçlü native gezinmenin (grep/glob/okuma) yerine değil, yanına eklenir.

Bu sonuç, ön kayıtlı karar kuralından mekanik olarak çıkıyor: kalite kapısı karşılanmadı; doğruluk, halüsinasyon ve verimlilik kapıları karşılandı (`STAGE33_FINAL_BENCHMARK_TR.md` §3). Kural, bu bulgulara bakılmadan önce yazılmıştı.

## Dayanak [ÖLÇÜLDÜ, held-out n = 30]

| Bulgu | Değer |
|---|---|
| Güçlü native B'ye göre token | Medyan −%83 (36,1k → 6,0k); ortalama −%65; p90 94k → 51k |
| Doğruluk vekili, H − B | +0,197, GA [+0,078, +0,328], p = 0,013 |
| Hakem (ikincil), H − B | +0,108, GA [−0,008, +0,242]: eşdeğer veya daha iyi |
| Halüsinasyon | Artış yok (çelişkili görev 0,13 vs 0,17; uydurma vekili 0,10 vs 0,13) |
| Daha basit alternatif E (LLM'siz RRF), E − B | +0,144, GA [+0,036, +0,267]; H − E = +0,053 (p = 0,22) |
| Bugünkü ürün varsayılanı (A0, koşul F), F − B | +0,042 (p = 0,63): anlamlı değil |
| Kanıt öğesi recall'u (12k) | En iyi 0,572 (RRF), H 0,564; hedef 0,75 karşılanmadı |
| Depo haritası (D) | B'den kötü (−0,142) ve daha pahalı |

## Neden A (rekabetçi genel ürün) değil

1. Retrieval kalitesi hedefin çok altında (0,56–0,57 < 0,75). Üç optimizasyon döngüsü kapıyı yaklaştırmadı. Kanıtın yaklaşık %43'ü 12k'lık pakete girmiyor.
2. Kazanç ölçülen tek modelde (4B) ve tur sınırlı bir döngüde. B'nin 30 görevin 17'sinde 10 tur sınırına dayanması, kazancın bir kısmının "küçük model + kısa tur bütçesi" koşuluna bağlı olduğunu gösteriyor. Aşama 32'de Claude Code ile tasarruf görülmemişti.
3. Mevcut ürün varsayılanı (A0) kazancı vermiyor. Kazanç için RRF'nin varsayılan olması gerekiyor; bu değişiklik henüz yapılmadı.

## Neden C/D (araştırma veya bakım) değil

Önceden tanımlanmış, sabit bir kullanım senaryosunda (yerel 4B ajan, kod soru-cevabı) doğruluk kaybı olmadan ve halüsinasyon artmadan yaklaşık 6 kat token tasarrufu, 30 görevlik held-out'ta ölçüldü. Bu, dar bir ürün iddiası için yeterli. Genel bir iddia için yeterli değil.

## Önerilen sonraki adımlar (her biri sahibin onayını bekler)

| # | Adım | Gerekçe | Maliyet |
|---|---|---|---|
| 1 | `get_task_context` varsayılanını RRF'ye (semantik + BM25; `retrieval/fusion.py` zaten var) geçirmek; A0'ı `method` seçeneği olarak bırakmak | RRF; dev (0,654 vs 0,608), val (0,583 vs 0,550) ve held-out'ta (0,572 vs 0,506) A0'dan iyi; ajan koşulu E, B'yi geçen tek LLM'siz koşul | Küçük kod değişikliği + testler |
| 2 | Sorgu genişletmeyi (H) **almamak** veya isteğe bağlı bırakmak | E'ye göre ek değer kanıtlanmadı; her çağrıya bir LLM çağrısı ve gecikme ekliyor | — |
| 3 | 7–8B ve 14B modelle ve B için tur bütçesi ablasyonuyla yeni bir held-out | Kazancın model boyutu ve tur bütçesiyle ne kadar küçüldüğünü ölçmek | Model indirme (onay) |
| 4 | Kurulumda önceden ısıtma (`refresh_semantic_index`) belgelemek | İlk soğuk build (OpenJarvis'te 6–7 dk) en büyük operasyonel sorun | Belgeleme |
| 5 | README'yi bu sonuçla güncellemek ve sınırlı kapsamı açıkça yazmak | Abartıyı önlemek | Belgeleme |

## Yayın hazırlığı kontrol listesi (GitHub; hiçbiri yapılmadı)

- [ ] Sahip onayı: dalların (`release/v1.0-completion`, `optimization/phase-31`, `optimization/phase-33-product-validation`) birleştirme sırası
- [ ] Adım 1 uygulanırsa: testler, `validate_mcp_tools.py` (80/80), README'deki sayıların güncellenmesi
- [ ] `README.md` "Verified results" bölümüne Stage 33 held-out tablosu (dar kapsam ifadesiyle)
- [ ] `RELEASE_NOTES.md`: rc2 notu (varsayılan değişikliği, bilinen sınırlar)
- [ ] Lisans ve üçüncü taraf korpus notları (Celery BSD-3, MCP SDK MIT; benchmark görevleri yalnızca yol ve satır referansı içerir)
- [ ] Büyük sonuç dosyalarının (`offline-dev-cycle1-packing` 4,9 MB) depoda tutulup tutulmayacağı kararı
- [ ] Tag ve yayın yalnızca açık onayla

## Minimal kullanım örneği (mevcut sürüm, değişiklik yok)

```bash
cd developer-toolkit-mcp && uv sync --frozen
ollama pull nomic-embed-text          # bir kez; semantik mod için
DEVTOOLKIT_WORKSPACE=/path/to/repo scripts/run_mcp.sh   # stdio MCP sunucusu
```

MCP istemci yapılandırması (örnek):

```json
{"mcpServers": {"developer-toolkit": {
  "command": "/abs/path/developer-toolkit-mcp/scripts/run_mcp.sh",
  "env": {"DEVTOOLKIT_WORKSPACE": "/path/to/repo"}}}}
```

Önerilen araç seti, küçük yerel bir model için: istemcinin kendi dosya okuma ve arama araçları + `get_task_context`. Bütün araçları açmak gerekmiyor.

## Üretime hazırlık beyanı

Testlerin geçmesi (1620) ve MCP doğrulaması (80/80) ürünün **üretime hazır olduğu anlamına gelmez**. Ölçülen kapsam: tek makine, tek model ailesi, üç Python deposu, 30 held-out görev, otomatik puanlama.
