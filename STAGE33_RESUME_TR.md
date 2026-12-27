# Aşama 33–34 — Devam belgesi (güvenli duraklatma, 2026-12-27 17:30)

Bu belge konuşma geçmişi olmadan devam etmek için yeterlidir. Makine durumu: `benchmarks/results/stage33/checkpoint.json`. Program tanımı ve kurallar: `CLAUDE.md`. İlerleme günlüğü: `STAGE33_PROGRESS_TR.md`.

## 1. Durum

- Dal `optimization/phase-33-product-validation`; HEAD için `git log -1` (duraklatma commit'i). Push, merge ve tag yok.
- Üretim kodu (`src/`, `scripts/`) Aşama 33'te **değişmedi**. Bütün yeni kod `benchmarks/stage33_*.py` ve `tests/test_stage33_*.py` altında.
- Testler: 1620 geçti, ruff temiz, MCP stdio doğrulaması 80/80.

### Tamamlandı

| Faz | Çıktı |
|---|---|
| 33.0 | `STAGE33_REPOSITORY_AUDIT_TR.md` |
| 33.1 | `STAGE33_DATASET_PROTOCOL_TR.md`; 60 görev donduruldu (dev 20 / val 10 / held-out 30) |
| 33.3 | Harness `benchmarks/stage33_agent.py` |
| 33.4 | `STAGE33_RETRIEVAL_OPTIMIZATION_TR.md`; final aday **H = `Prrfrw_L120_K20`** (val 12k 0,650; A0 0,550; RRF 0,583) |
| 33.5 | `AD_rrf*` çevrimdışı ölçüldü (dev 12k 0,650, val 0,625); **rapor yazılmadı** |
| 33.6 | `STAGE33_INDEXING_REPORT_TR.md` |
| 33.8 | `STAGE33_SECURITY_AND_REGRESSION_TR.md` |
| 33.9 ön kayıt | `benchmarks/results/stage33/final-protocol-preregistration.md` (commit `0eeb1a9` + ek `c8f2fe5`) |
| Ajan dev H | `agent-dev-H-20261227.jsonl`, 20/20 |

Geçerli sonuç dosyaları `benchmarks/results/stage33/` altında: `offline-dev-*.json`, `offline-val-selection-*.json`, `indexing-*.json`, `mcp-validation-*.json`, `agent-dev-*.jsonl`, `rewrite-cache.jsonl`.

### Kesildi (başarısız değil)

1. **Ajan dev temel ölçümü:** 105/140. 15 görevde 7 koşulun hepsi tamamlandı; kalan 5 görev × 7 koşul. Dosyadaki her satır tamamlanmış bir kayıt. Kesilen çalıştırma yazılmadı.
2. **Held-out çevrimdışı değerlendirmesi:** sonuç dosyası yazılmadan durduruldu. **Hiçbir held-out sonucu görülmedi.** `/tmp/claude-1000/s/744095573001/scratchpad/s33/holdout-offline.log` ve ilgili görev çıktı dosyası okunmadı: **okumayın**, baştan çalıştırın. Bu, ön kayıtlı tek çalıştırmanın kendisi sayılır, ikinci bir deneme değildir.

### Bekleyen (önerilen sıra)

1. Ajan dev temel ölçümünü bitir (35 çalıştırma, yaklaşık 20–30 dk).
2. Dev ajan analizi (`stage33_analyze.py`), ardından `STAGE33_COMPETITIVE_BASELINES_TR.md` ve `STAGE33_ADAPTIVE_CONTEXT_ENGINE_TR.md`.
3. Held-out çevrimdışı (bir kez).
4. Held-out ajan: tekrar 0 için B, D, E, F, H, X; tekrar 1 için B, F, H (270 çalıştırma, 2–3 saat).
5. Puanlama ve ikincil hakem; `STAGE33_ANSWER_QUALITY_TR.md`, `STAGE33_FINAL_BENCHMARK_TR.md`.
6. 34.0 kararı: `FINAL_PRODUCT_DECISION_STAGE33_TR.md`, dokümanlar, `FINAL_STAGE33_HANDOVER_TR.md`.

## 2. Ortam

- Ollama `http://127.0.0.1:11434`, Windows tarafında. Modeller: `qwen3.5:4b`, `qwen3:4b`, `nomic-embed-text`. Yeni model indirme yok.
- Korpuslar:
  - OpenJarvis: `~/AI/corpora/openjarvis-70643a08` (pinli yerel klon). **`~/AI/OpenJarvis` artık sahibin aktif geliştirme dalında; kullanmayın, değiştirmeyin.**
  - Celery: `~/AI/celery` @ `3f4d8d79`.
  - MCP SDK: `~/AI/corpora/mcp-python-sdk-1.30.0`.
  - Kökler `benchmarks/stage33_tasks.py:REPOS` ve `repo_root()` ile çözülür.
- Gömme önbelleği: `/tmp/claude-1000/s/744095573001/scratchpad/s31-cache.sqlite3`. Scratch dizinidir, yeniden başlatmada silinebilir. Yoksa aynı yolu verin: ilk çalıştırma soğuk indeksleme yapar (OpenJarvis için yaklaşık 6–7 dk, Celery ve MCP SDK için daha kısa).
- Komutlar depo kökünden: `cd ~/AI/developer-toolkit-mcp`.

```bash
C=/tmp/claude-1000/s/744095573001/scratchpad/s31-cache.sqlite3
mkdir -p /tmp/claude-1000/s/744095573001/scratchpad/s33
```

## 3. Devam komutları

```bash
# 0) kontrol
git status --short && uv run ruff check src tests benchmarks scripts && uv run python -m pytest -q

# 1) ajan dev temel ölçümünü bitir (aynı --output -> tamamlanan anahtarlar atlanır)
PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage33_agent.py \
  --tasks benchmarks/grounded_tasks_stage33_development.json --conditions B,C,D,E,F,G,X --reps 1 \
  --output benchmarks/results/stage33/agent-dev-baselines-20261227.jsonl --cache-path $C

# 2) dev analizi
PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage33_analyze.py \
  --runs benchmarks/results/stage33/agent-dev-baselines-20261227.jsonl benchmarks/results/stage33/agent-dev-H-20261227.jsonl \
  --tasks benchmarks/grounded_tasks_stage33_development.json --reference B \
  --output benchmarks/results/stage33/agent-dev-summary-20261227.json

# 3) held-out çevrimdışı — BİR KEZ (ön kayıtlı yapılandırmalar)
PYTHONPATH=src:benchmarks uv run python benchmarks/stage33_offline.py --allow-final-holdout \
  --tasks benchmarks/grounded_tasks_stage33_holdout.json \
  --configs bm25,rrf,A0,A2,AD_rrf,Prrfrw_L120_K20 --budgets 4000,8000,12000,24000 \
  --cache-path $C --output benchmarks/results/stage33/offline-holdout-final-<tarih>.json

# 4) held-out ajan (devam ettirilebilir; aynı --output)
PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage33_agent.py --allow-final-holdout \
  --tasks benchmarks/grounded_tasks_stage33_holdout.json --conditions B,D,E,F,H,X --reps 1 \
  --output benchmarks/results/stage33/agent-holdout-rep0-<tarih>.jsonl --cache-path $C
#   tekrar 1 (B,F,H): --reps 2 ile çalıştırılırsa rep 0 anahtarları zaten varsa atlanır;
#   ayrı dosya için --conditions B,F,H --reps 2 ve aynı rep0 dosyası kullanılabilir.

# 5) puanlama ve hakem
PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage33_analyze.py --runs <holdout jsonl> \
  --tasks benchmarks/grounded_tasks_stage33_holdout.json --reference B --output <özet.json>
PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage33_judge.py --runs <holdout jsonl> \
  --tasks benchmarks/grounded_tasks_stage33_holdout.json --conditions B,F,H \
  --output benchmarks/results/stage33/judge-holdout-<tarih>.jsonl
```

Uzun işleri arka planda çalıştırın ve tek tek bekleyin. Aynı anda birden çok GPU işi çalıştırmak ajanları birkaç kat yavaşlatıyordu.

## 4. Mükerrer çalıştırmayı önleme

- `stage33_agent.py` ve `stage33_judge.py`, çıktı JSONL'deki `(task_id, condition, rep)` anahtarlarını atlar. Her zaman **aynı `--output`** ile devam edin, dosyayı silmeyin.
- `stage33_offline.py` ve `stage33_tasks.py build` var olan çıktının üzerine yazmayı reddeder; yeni bir dosya adı verin.
- Sorgu genişletmeleri `rewrite-cache.jsonl`'de önbellekli. Silmeyin; silinirse sonuçlar yeniden üretilebilirliğini kaybeder.

## 5. Held-out kirlenmesini önleme

- Held-out görev metnini, cevaplarını ve sonuçlarını optimizasyon sırasında okumayın. Ön kayıttaki yapılandırmaları, eşikleri ve karar kuralını held-out sonuçlarını gördükten sonra değiştirmeyin.
- `rewrite-cache.jsonl` held-out sorularının model genişletmelerini de içeriyor (yalnızca sorudan üretildi, cevap içermiyor). Bunlara bakarak ayar yapmayın.
- Held-out yalnızca `--allow-final-holdout` ile çalışır. Çevrimdışı değerlendirme bir kez yapılır. Ajan çalıştırmaları ön kayıtlı koşullar ve tekrarlar dışında genişletilmez.
- Doğrulama seti seçimde bir kez kullanıldı; yeniden ayar yapmayın.
