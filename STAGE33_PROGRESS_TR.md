# Aşama 33–34 ilerleme günlüğü

Dal: `optimization/phase-33-product-validation` (taban `51755d4`). Push, merge, tag yok. Ücretli çağrı yok, model indirme yok.
Makine tarafından okunabilir durum: `benchmarks/results/stage33/checkpoint.json`.

## Mevcut faz

**DEVAM EDİYOR (21:11'den itibaren).** Sıralı zincir: dev ajan kalanı → held-out çevrimdışı → held-out ajan → hakem. Önbellek artık kalıcı: `~/.cache/developer-toolkit/stage33-experiments.sqlite3`. (17:30–21:11 arası sahibin isteğiyle duraklatıldı.)

- Kesildi: ajan dev temel ölçümü 105/140; held-out çevrimdışı çalıştırması çıktı yazılmadan durdu (sonuç görülmedi, baştan çalıştırılacak).
- Bekleyen: 33.9 held-out (çevrimdışı + ajan), 33.7 cevap kalitesi, 33.5 raporu, 34.0 kararı ve devir raporu.

## Tamamlananlar

- **33.0 Denetim** — `STAGE33_REPOSITORY_AUDIT_TR.md`. 1589 test, ruff temiz, MCP fixture 72/72, 12 araç. Ollama Windows tarafında, modeller VRAM'de; yalnız `qwen3.5:4b`, `qwen3:4b` (ikisi de ~4B) ve `nomic-embed-text` kurulu.
- **33.1 Veri setleri** — 60 görev (dev 20, val 10, held-out 30), üç depo × on kategori; izole alt ajanlarca yazıldı, held-out geliştirici ajan tarafından okunmadan donduruldu (`grounded_tasks_manifest_stage33.json`, held-out sha256 `9c7c841b…5715`). Ayrıntı: `STAGE33_DATASET_PROTOCOL_TR.md`.
- **Harness** — `benchmarks/stage33_agent.py` (tek ajan döngüsü, koşullar B/C/D/E/F/G/X), `stage33_lab.py`, `stage33_scoring.py`, `stage33_offline.py`, `stage33_retrieval.py`; testler `tests/test_stage33_harness.py` (19), `tests/test_stage33_datasets.py` (12).

## Ölçümler (özet)

- Çevrimdışı dev 12k birincil metrik (kanıt öğesi recall'u): RRF 0,654 · A0 0,608 · BM25 0,579 · A2 0,563 (`offline-dev-baselines-20261227.json`).
- Pilot (2 görev): güçlü native (B) eski OpenJarvis temelinden belirgin şekilde iyi; F bir görevde bağlam penceresini doldurdu.

- **33.4** — üç döngü (`STAGE33_RETRIEVAL_OPTIMIZATION_TR.md`). Paketleme genişliği ve kök kırpma/tanımlayıcı/pencere füzyonu reddedildi. Yerel LLM sorgu genişletme tutuldu. Final aday H = `Prrfrw_L120_K20`: val 12k 0,650 (A0 0,550, RRF 0,583). Kalite kapısı 0,75 doğrulamada da karşılanmıyor.
- **33.5** — belirleyici uyarlamalı takip (`AD_rrf`): dev 0,650, val 0,625. Rapor bekliyor.
- **33.6** — `STAGE33_INDEXING_REPORT_TR.md`: gömme işi zaten artımlı (tek dosya değişikliğinde 1 yeni gömme); yenileme OJ ≈8 s, MCP ≈1 s. Yeni alt sistem yazılmadı.
- **33.8** — `STAGE33_SECURITY_AND_REGRESSION_TR.md`: `src/` değişmedi; 1620 test, MCP 80/80.
- **33.9 ön kaydı** commit edildi (`benchmarks/results/stage33/final-protocol-preregistration.md`).
- **Ajan dev ara sonucu** (12 görev, `stage33_analyze.py`): B iddia kapsamı 0,715, medyan ≈52,8k token. Bağlam araçlı koşullar 0,64–0,85 iddia kapsamıyla ≈5–6k token kullanıyor (≈%89 daha az). Fark GA'ları sıfırı geniş kapsıyor. Tam dev analizi devamda yapılacak.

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
