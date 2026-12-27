# Aşama 35 — Değerlendirme protokolü ve ön kayıt

Tarih: 2026-12-27 23:35. Bu belge, yeni sette **hiçbir ajan veya retrieval çalıştırması yapılmadan önce** yazıldı ve commit edildi. Sonuçlar görüldükten sonra değiştirilmez. Sapmalar ayrı bir "sapmalar" bölümünde tarihli olarak eklenir.

## 1. Veri seti

| | |
|---|---|
| Dosya | `benchmarks/grounded_tasks_stage35_eval.json` (split `final_holdout`) |
| sha256 | `ecb33bf8fc74c6ee3574f8eb1128b31c1bb44ac38e40bfa0fb43f30de608f6ad` |
| Görev | 30: 3 yeni korpus × 10 kategori |
| Korpuslar | `httpx` 0.29.0, `starlette` 1.10.0, `click` 8.5.1. Toolkit'in kilitli ortamındaki wheel içerikleri; `~/AI/corpora/<ad>-<sürüm>`, her biri tek commit'li yerel git deposu (commit'ler `benchmarks/stage33_tasks.py:REPOS` içinde) |
| Kategoriler | natural_language_discovery, bug_localization, cross_module_trace, configuration_runtime, error_handling_security, ambiguous_terminology, multi_evidence, change_impact, large_function, insufficient_evidence (yeni: istenen davranış yok; doğru cevap bunu söyler) |
| Yazım | Depo başına bir izole LLM yazar ajanı (`benchmarks/stage35_specs/AUTHOR_INSTRUCTIONS.md`). Yazarlar yalnızca kendi korpusunu ve doğrulayıcıyı okudu; model cevaplarını görmedi. |
| Seçim | Yazar başına 12 görev yazıldı. Yedekler sonuçtan bağımsız kuralla çıkarıldı: dosya sırasında aynı kategorinin ikinci görevi yedektir (`selection.json`). Yeniden üretim yapılmadı. |
| Örtüşme | Önceki bütün setler OpenJarvis, Celery ve MCP SDK üzerinde. Bu sette dosya, sembol ve sorgu örtüşmesi yapısal olarak yok. |
| Bileşim | Zorluk 7 kolay / 13 orta / 10 zor; 29 görevde ≥ 2 kanıt öğesi; 15 görev çok dosyalı |
| Sınırlar | Gerçek issue'lardan türetilmiş görev yok (wheel kopyalarında issue ve geçmiş yok). Korpuslar küçük ve orta boy (7–13k satır). Yazarlar bağımsız insanlar değil. |

## 2. Koşullar ve sabit ayarlar

Harness: `benchmarks/stage35_agent.py`.

Ortak ayarlar:
- temperature 0, seed 0, `think=false`;
- `num_ctx` 16 384, en fazla 2 048 çıktı tokenı;
- bağlam yönetimi: bir turun promptu pencerenin %75'ini aşınca, son 2 hariç eski araç çıktıları bir yer tutucuyla değiştirilir;
- araç çıktısı ≤ 12 000 karakter;
- zaman aşımı `min(1200, 300 + 30 × tur)` saniye;
- hücre sırası görev başına döndürülür.

| Koşul | Araçlar |
|---|---|
| **N** | Güçlendirilmiş native: list_dir, glob, grep (regex), read_file (satır aralığı), find_definition |
| **P** | N + üretim `get_task_context` (`SemanticService.context`, varsayılan `rrf`, 12 000 karakter) |

Hücreler: her biri 1 tekrar (belirlenimci).

| Model | Hücreler |
|---|---|
| `qwen3.5:4b` | N10, N30, P30 |
| `qwen3:8b` | N30, P30 |

Q (deneysel sorgu genişletme) doğrulayıcı matrise **dahil değil**. Stage 33 held-out'ta RRF'ye göre ek değeri gösterilmedi.

**Çevrimdışı retrieval** (aynı set, bütçe 4k/8k/12k/24k): `bm25`, `A0` (= üretim `semantic`), `rrf` (= üretim varsayılanı), `Prrfrw_L120_K20` (deneysel). `stage33_offline.py`.

## 3. Metrikler

- **Birincil:** iddia kapsamı (anahtar kelime grupları; `stage33_scoring`), görev ortalaması.
- **İkincil:**
  - tüm iddiaları karşılama oranı;
  - esnek ve katı kanıt recall'u;
  - uydurma vekili (yol, tanımlayıcı, atıf; düzeltilmiş belirlenimci kontrol);
  - kaçınma;
  - `insufficient_evidence` görevlerinde iddia kapsamı;
  - toplam işlenen token (prompt + completion + araç içi model tokenları);
  - araç çağrısı ve tur sayısı;
  - uçtan uca süre;
  - zorunlu son tur, taşma, zaman aşımı ve başarısızlık oranı.
- **İkincil hakem:** `qwen3:4b`, kör ve rastgele sırada (`stage33_judge.py`), 4 hücrede: 4B-N30, 4B-P30, 8B-N30, 8B-P30. 8B ile aynı model ailesinden. İnsan değerlendirmesinin yerine geçmez.
- **Çevrimdışı:** kanıt öğesi recall'u (12k birincil). Stage 33 hedefi 0,75.

## 4. Kabul ölçütleri (birincil model `qwen3.5:4b`, P30 − N30)

1. **Doğruluk eşdeğersizliği:** iddia kapsamı farkının %95 bootstrap GA alt sınırı ≥ −0,05.
2. **Verimlilik:** P30'un medyan toplam işlenen tokenı ≤ N30 × 0,75.
3. **Halüsinasyon:** P30 uydurma oranı ≤ N30 + 0,05.
4. **Model genellemesi (8B):** aynı üç ölçüt `qwen3:8b`'de ayrıca raporlanır. "Genelleşti" demek için 1–3'ün 8B'de de sağlanması gerekir. İki modelden genel bir model genellemesi iddiası çıkarılmaz.
5. **Tur bütçesi:** 4B'de N10 − N30 raporlanır. Stage 33 avantajının tur sınırına bağlı olup olmadığını gösterir.
6. **Çevrimdışı:** `rrf` 12k kanıt öğesi recall'u raporlanır; ≥ 0,75 ise hedef karşılanmış sayılır.

Karar: 1–3 4B'de sağlanırsa ürün iddiası ("yerel küçük modelde daha az tokenla eşdeğer veya daha iyi doğruluk") yeni sette doğrulanmış olur. 4 sağlanmazsa iddia 4B ile sınırlandırılır. Bir ölçüt sağlanmazsa olduğu gibi raporlanır.

## 5. İstatistik

- **Birim:** görev (n = 30). Tekrarlar belirlenimci olduğu için ayrı örnek sayılmaz.
- **Testler:** eşleşik fark, %95 bootstrap GA (10 000 örnek, seed 0), kazanç/kayıp/beraberlik, iki yönlü işaret testi, Cohen d_z. Depo ve kategori kırılımları yalnızca betimseldir.
- **Örneklem gerekçesi:** yerel donanımda 5 hücre × 30 görev, yaklaşık 3–5 saat. Stage 33'teki görev düzeyi dağılımla bu n, yaklaşık 0,10–0,15'lik farkları ayırt edebilir; daha küçük farklar "sonuçsuz" kalır. **[TAHMİN]**

## 6. Dışlama, zaman aşımı ve eksik sonuç

- Hiçbir görev dışlanmaz.
- Zaman aşımı, taşma veya model hatası olan çalıştırmalar, mevcut cevaplarıyla puanlanır (boş cevap = 0) ve başarısızlık olarak sayılır.
- Yalnızca altyapı kesintisi (Ollama bağlantısı yok, süreç sinyalle durdurulmuş) nedeniyle kayıt yazılmamış anahtarlar aynı ayarlarla tamamlanır. Bu durum raporlanır.
- Tamamlanmış bir kayıt yeniden çalıştırılmaz ve silinmez.

## 7. Keşif aşaması (bu kararlardan bağımsız)

Stage 33 dev + val (30 görev) × N, P × T10, T30 (4B), `agent-explore-4b-20261227.jsonl`. Yalnızca harness'ın çalıştığını ve tur etkisinin yönünü gösterir. Yukarıdaki kararlar onun sonucuna göre değiştirilmeyecek.

## Sapmalar

1. **2026-12-28 01:10 — Ek keşif çalıştırması: 8B, düşünme modu açık.** Ön kayıtlı 8B hücrelerinde (`think=false`) model, sistem promptu açıkça araç kullanmasını istediği hâlde görevlerin çoğunda hiç araç çağırmadan, genel bilgisiyle cevap verdi: N30'da 21/30, P30'da 20/30 görev. Ön kayıtlı sonuç değiştirilmeden raporlanır.

   Ayrıca, aynı ayarlarla ve yalnızca `think=true` farkıyla N30 ve P30 çalıştırılacak: `benchmarks/results/stage35/agent-explore-8b-think-20261228.jsonl`, `--think`, `num_predict` 2 048 (düşünme tokenları da bu sınırdan düşülür). Bu çalıştırma **keşif amaçlıdır**; kabul ölçütlerinin yerine geçmez ve düşünme kararı sonuçlara bakılarak verilmiş sayılır.

2. **2026-12-28 — Taban çizgisi kusuru ve duyarlılık çalıştırması (sonuçlar görüldükten sonra).** Native `grep` aracı varsayılan olarak literal arama yapıyor. Doğrulayıcı 4B çalıştırmalarında 219 grep çağrısının 123'ü, `a|b` gibi alternatifli desenleri `regex=true` vermeden gönderdi ve her biri "(no matches)" döndü. Stage 33 held-out'ta da durum aynıydı (239 çağrının 121'i). Kusur kasıtlı değildi, ama native taban çizgisini gerçekçi araçlara (ripgrep, Claude Code'un Grep aracı) göre zayıflatıyor.

   Ön kayıtlı sonuçlar değiştirilmeden raporlanır. Ek olarak, `--regex-grep` (desen varsayılan olarak regex; geçersiz regex literal aranır) ile 4B N30 ve P30 yeniden çalıştırılacak: `benchmarks/results/stage35/agent-sensitivity-regexgrep-20261228.jsonl`. Bu **sonradan yapılan bir duyarlılık analizidir**; kabul ölçütlerinin yerine geçmez. Ürün iddiası, iki sonuç arasındaki daha temkinli olana göre yazılacak.
