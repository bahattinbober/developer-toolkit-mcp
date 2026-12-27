# Aşama 33–34 ilerleme günlüğü

Dal: `optimization/phase-33-product-validation` (taban `51755d4`). Push, merge, tag yok. Ücretli çağrı yok, model indirme yok.
Makine tarafından okunabilir durum: `benchmarks/results/stage33/checkpoint.json`.

## Mevcut faz

33.2/33.3 — rekabetçi temeller ve yerel ajan ölçümü (geliştirme seti), paralelde 33.4 döngü 1 (çevrimdışı).

## Tamamlananlar

- **33.0 Denetim** — `STAGE33_REPOSITORY_AUDIT_TR.md`. 1589 test, ruff temiz, MCP fixture 72/72, 12 araç. Ollama Windows tarafında, modeller VRAM'de; yalnız `qwen3.5:4b`, `qwen3:4b` (ikisi de ~4B) ve `nomic-embed-text` kurulu.
- **33.1 Veri setleri** — 60 görev (dev 20, val 10, held-out 30), üç depo × on kategori; izole alt ajanlarca yazıldı, held-out geliştirici ajan tarafından okunmadan donduruldu (`grounded_tasks_manifest_stage33.json`, held-out sha256 `9c7c841b…5715`). Ayrıntı: `STAGE33_DATASET_PROTOCOL_TR.md`.
- **Harness** — `benchmarks/stage33_agent.py` (tek ajan döngüsü, koşullar B/C/D/E/F/G/X), `stage33_lab.py`, `stage33_scoring.py`, `stage33_offline.py`, `stage33_retrieval.py`; testler `tests/test_stage33_harness.py` (19), `tests/test_stage33_datasets.py` (12).

## Ölçümler (özet)

- Çevrimdışı dev 12k birincil metrik (kanıt öğesi recall'u): RRF 0,654 · A0 0,608 · BM25 0,579 · A2 0,563 (`offline-dev-baselines-20261227.json`).
- Pilot (2 görev): güçlü native (B) eski OpenJarvis temelinden belirgin şekilde iyi; F bir görevde bağlam penceresini doldurdu.

## Kararlar

- Ajan karşılaştırmaları OpenJarvis yerine **kendi tek döngülü harness'ımızda**: OpenJarvis'e grep/glob eklemek gerçek depoyu değiştirmeyi gerektirirdi; ayrıca aynı döngü tüm koşullar için eşit kontrol sağlıyor. Tarihsel OpenJarvis A temeli Aşama 32 sonuçlarından alınıyor.
- `think=false`, temperature 0, seed 0, `num_ctx` 16384, en fazla 2048 çıktı tokenı, 10 tur + zorunlu son cevap turu, 300 s.
- Held-out ile aynı sembolü paylaşan 8 dev/val görevi çıkarıldı; yerine ikinci izole yazar grubundan 8 görev kondu.

## Devam talimatı

```bash
cd ~/AI/developer-toolkit-mcp && git checkout optimization/phase-33-product-validation
cat benchmarks/results/stage33/checkpoint.json
# ajan işleri kaldığı yerden devam eder (aynı --output ile tekrar çalıştırın)
```
