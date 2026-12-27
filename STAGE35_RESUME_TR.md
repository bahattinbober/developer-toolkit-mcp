# Aşama 35–36 — Devam etme belgesi

Bu belge, konuşma geçmişi olmadan işe devam edebilmek için yazıldı.

Makinenin okuyacağı durum `benchmarks/results/stage35/checkpoint.json` dosyasında; dosya hash'leri ve yapılandırmalar `benchmarks/results/stage35/execution-manifest.json` dosyasında.

## Ortam

- **Dal:** `release/stage35-productization`. Push, merge ve tag yapılmaz.
- **Ollama:** `127.0.0.1:11434`. Gereken modeller `qwen3.5:4b`, `qwen3:8b`, `qwen3:4b` (hakem) ve `nomic-embed-text`.
- **Embedding önbelleği:** `~/.cache/developer-toolkit/stage33-experiments.sqlite3`. Bu, deney önbelleği; kullanıcının varsayılan önbelleği değil.
- **Korpuslar:** `benchmarks/stage33_tasks.py:REPOS` içinde, hepsi `~/AI/corpora/` altında pinli ve salt okunur. Celery `~/AI/celery` dizininde.

## Uzun işler (yeniden başlatılabilir)

Aynı `--output` dosyasıyla yeniden çalıştırıldığında tamamlanmış satırlar atlanır. Bir satır yalnızca çalıştırma bitince yazılır; yarım satır oluşmaz.

```bash
# keşif (Stage 33 dev+val, 4B, N/P x T10/T30)
PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage35_agent.py \
  --tasks benchmarks/grounded_tasks_stage33_development.json benchmarks/grounded_tasks_stage33_validation.json \
  --conditions N,P --max-turns 10,30 --model qwen3.5:4b \
  --output benchmarks/results/stage35/agent-explore-4b-20261227.jsonl \
  --cache-path ~/.cache/developer-toolkit/stage33-experiments.sqlite3

# doğrulayıcı (ön kayıtlı hücreler; yeni set)
benchmarks/stage35_confirm.sh

# analiz
PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage35_analyze.py \
  --runs benchmarks/results/stage35/agent-confirm-20261227.jsonl \
  --tasks benchmarks/grounded_tasks_stage35_eval.json --model qwen3.5:4b --reference N30 \
  --output benchmarks/results/stage35/agent-confirm-summary-4b.json
```

## Kurallar

- Stage 35 seti (`grounded_tasks_stage35_eval.json`) dondurulmuştur. Sonuçlara bakarak ayar yapılmaz.
- Ön kayıt `STAGE35_EVALUATION_PROTOCOL_TR.md` dosyasındadır. Sapmalar yalnızca o belgenin "Sapmalar" bölümüne tarihli olarak yazılır.
- Stage 33 held-out artık ifşa edilmiş durumdadır. Seçim veya ayar için kullanılmaz.
