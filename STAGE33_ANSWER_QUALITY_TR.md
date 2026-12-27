# Aşama 33.7 — Cevap doğruluğu ve halüsinasyon

Tarih: 2026-12-27. Held-out, 30 görev. Birincil puanlar otomatik ve kural tabanlı; hakem puanları **ikincil**. Hiçbiri insan doğrulaması değildir.

Kod:
- `benchmarks/stage33_scoring.py` (iddia anahtar kelime grupları, uydurma yol, tanımlayıcı ve atıf, kaçınma)
- `benchmarks/stage33_judge.py`

Sonuçlar:
- `benchmarks/results/stage33/agent-holdout-summary-20261227.json`
- `judge-holdout-20261227.jsonl`

## 1. Ölçüm yöntemi

| Ölçü | Tanım |
|---|---|
| İddia kapsamı | Görev başına 3–4 referans iddia; her biri için alternatif anahtar kelime gruplarının hepsi cevapta geçmeli. Belirleyici. |
| Tüm iddialar | Bütün iddiaları karşılanan görevlerin oranı |
| Uydurma vekili | Cevapta depoda olmayan bir `.py` yolu, depoda hiç geçmeyen bir kod tanımlayıcısı (backtick içinde) veya dosya uzunluğunu aşan satır atfı |
| Kaçınma | "Bulamadım" veya "kodda görünmüyor" türü ifade |
| Hakem (ikincil) | `qwen3:4b` (üreticiden farklı model). Görür: soru, referans iddialar, referans kaynak alıntıları ve tek bir anonim cevap. Koşulu görmez. Rastgele sırada; JSON çıktı, temperature 0. Her iddia için supported / contradicted / absent etiketi ve alıntılarla çelişen ifade sayısı. |

## 2. Sonuçlar (tekrar 0; B, F, H tekrarları aynı)

| Koşul | İddia kapsamı (vekil) | Hakem: desteklenen | Hakem: çelişen iddia/görev | Hakem: çelişkili görev oranı | Hakem: yanlış ifade/görev | Uydurma vekili | Kaçınma |
|---|---|---|---|---|---|---|---|
| B native | 0,631 | 0,806 | 0,33 | 0,167 | 0,23 | 0,13 | 0,20 |
| F native + A0 | 0,672 | 0,872 | 0,27 | 0,200 | 0,10 | 0,13 | 0,10 |
| **H native + rrfrw** | **0,828** | **0,914** | **0,17** | **0,133** | 0,13 | 0,10 | 0,03 |
| E native + RRF | 0,775 | — | — | — | — | 0,07 | 0,03 |
| D native + repo map | 0,489 | — | — | — | — | 0,13 | 0,03 |
| X yalnız A0 | 0,631 | — | — | — | — | 0,10 | 0,03 |

Hakem eşleşik farkları (desteklenen oranı):

| Karşılaştırma | Fark | GA | K/K/B | p |
|---|---|---|---|---|
| H − B | +0,108 | [−0,008, +0,242] | 5/2/23 | 0,45 |
| F − B | +0,067 | [−0,042, +0,189] | 5/4/21 | 1,0 |
| H − F | +0,042 | [−0,028, +0,133] | 3/2/25 | 1,0 |

- **Hakem güvenilirliği:** 90/90 çıktı ayrıştırıldı. Görev düzeyinde vekille korelasyonu Pearson r = 0,67. Hakem vekilden daha cömert (B 0,81 vs 0,63): eşanlamlı ifadeleri kabul ediyor.
- Kaçınma cevaplarına doğru şekilde 0 verdi (örn. "kodda böyle bir kural yok" diyen B cevabını c1 için "contradicted" olarak etiketledi).

## 3. Yorum

1. **Yön tutarlı:** Vekil, hakem ve çelişki sayısı aynı sıralamayı veriyor: H > F > B. Hakemle H − B farkı sıfıra yakın bir GA alt sınırına sahip (−0,008). Yani kesin üstünlük yalnızca vekil metrikle kanıtlanıyor (+0,197, p = 0,013). Hakemle sonuç "eşdeğer veya daha iyi".
2. **Halüsinasyonda artış yok.** Bağlam aracı uydurmayı artırmıyor: H'nin çelişkili görev oranı 0,13, B'nin 0,17. Uydurma vekili 0,10'a karşı 0,13. Farklar küçük ve anlamlı değil.
3. **B'nin hata türü farklı.** B daha sık "bulamadım" diyor (6/30) veya tur sınırında yarım bir cevap veriyor (17/30 zorunlu son tur). H'nin hatası daha çok eksik iddia: paket ilgili kodu içermediğinde ajan nadiren ek okuma yapıyor.
4. **Mutlak doğruluk orta düzeyde.** En iyi koşulda (H) görevlerin %60'ında bütün iddialar karşılanıyor. Hakeme göre iddiaların yaklaşık %9'u eksik veya çelişkili. 4B bir modelle doğrulanmamış cevaplar üretim kararları için yeterli değil.

## 4. Örnekler (kısaltılmış)

**H kazanıyor: `s33ho_mcp_oauth_resource_indicator_rule_impact`** (B 0/4, H 4/4; B 53 779 token, H 5 498)
- B, 10 turdan sonra zorunlu cevap: "*…I cannot find any explicit rule or logic that decides whether to attach an RFC 8707 resource indicator…*"
- H: "*…defined in the `should_include_resource_param()` method in `mcp/client/auth/oauth2.py` … Returns True if: Protected resource metadata…*"

**H kazanıyor: `s33ho_oj_apply_patch_backup_eol`** (B 0, H 1,0; 50 780'e karşı 6 316 token)
- B: "*…the actual file manipulation logic is not visible in the provided source code.*"
- H: "*The `ApplyPatchTool` has a `backup` parameter that defaults to `True` … `src/openjarvis/tools/apply_patch.py:203-207`*"

**B kazanıyor: `s33ho_oj_sandboxed_subprocess_env`** (B 1,0, H 0,67)
- B doğru dosyayı tek okumayla buldu ve güvenli değişken listesini eksiksiz verdi.
- H `build_safe_env()`'i buldu ama varsayılan listeyi yazmadı (iddialardan biri eksik).

**Uydurma vekili örnekleri:** `task_default_max_retries` (B, Celery; gerçek ayar adı farklı), `functionname` (H). Yanlış pozitif örneği: bir örnek URI'deki `Francisco` (X).

## 5. Sınırlar

- Vekil, iddiayı anahtar kelimelerle yakalıyor. Doğru ama farklı kelimelerle yazılmış bir cevabı kaçırabilir; yanlış bir bağlamda anahtar kelimeleri kullanan bir cevabı kabul edebilir.
- Hakem 4B bir model. İnsan veya daha güçlü bir modelle doğrulanmadı. Ücretli API kullanımı onay gerektirir ve yapılmadı.
- İnsan örnek denetimi yapılmadı. Örnekler bu rapordaki elle okumalarla sınırlı.
