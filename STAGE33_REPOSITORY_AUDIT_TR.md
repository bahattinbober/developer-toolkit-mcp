# Aşama 33.0 — Depo denetimi ve temel durumun doğrulanması

Tarih: 2026-12-27 (denetim 16:17'de başladı, +03:00).

Etiketler: **[ÖLÇÜLDÜ]** bu aşamada çalıştırıldı · **[KAYIT]** önceki raporlardan alındı, burada yeniden çalıştırılmadı · **[TAHMİN]** · **[HİPOTEZ]**.

## 1. Git durumu [ÖLÇÜLDÜ]

| Dal | HEAD | Not |
|---|---|---|
| `main` | `f4998f7` | Dokunulmadı |
| `release/v1.0-completion` | `37701ba` | v1.0.0rc1; dokunulmadı |
| `optimization/phase-31` | `51755d4` | Beklenen HEAD ile aynı |
| **`optimization/phase-33-product-validation`** | `51755d4`'ten açıldı | Bu programın dalı |

- Başlangıçta çalışma ağacında yalnızca izlenmeyen `CHATGPT_HANDOVER_REPORT_TR.md` vardı (önceki devir raporu). Korundu, bu dalda commit edildi.
- Uzak depo push'u, merge ve tag yok.

## 2. Doğrulama [ÖLÇÜLDÜ]

| Kontrol | Sonuç |
|---|---|
| `uv run python -m pytest -q` (başlangıç) | **1589 geçti**, 15,7 s |
| `uv run ruff check src tests benchmarks scripts` | Temiz |
| `scripts/validate_mcp_tools.py` (fixture çalışma alanı) | **72/72** kontrol geçti. Tarihsel 80/80, `--large-workspace` (OpenJarvis) kontrollerini de içeriyordu; burada yalnız fixture çalıştırıldı. |
| Açık MCP araçları | 12 (kodla ve testle doğrulandı): `generate_uuid`, `calculate_hash`, `get_current_datetime`, `get_system_info`, `analyze_project`, `detect_tech_stack`, `extract_source`, `search_code`, `get_index_status`, `refresh_semantic_index`, `semantic_search`, `get_task_context` |
| Bağımlılıklar | `mcp` 1.30.0, `numpy` 2.5.5, `httpx` 0.29.0, `pydantic` 2.14.4, `pytest` 9.2.0, `ruff` 0.17.6, `uv` 0.13.13 |

## 3. Ortam ve kaynaklar [ÖLÇÜLDÜ]

| Kaynak | Değer |
|---|---|
| CPU | x86_64, 16 çekirdek (WSL2) |
| RAM | 7 GiB (WSL), 2 GiB swap; `.wslconfig` yalnız `networkingMode=mirrored`, bellek sınırı yok (varsayılan) |
| Disk | 948 GB boş |
| GPU | WSL içinde `nvidia-smi` yok. Ollama **Windows tarafında** çalışıyor (WSL'de `ollama` CLI yok, API `127.0.0.1:11434`); `/api/ps` modellerin tamamını VRAM'de gösteriyor (`size_vram == size`). GPU türü/VRAM miktarı WSL'den görülemiyor. |
| Ollama | 0.40.26 |
| Üretim modelleri | `qwen3.5:4b` (4,2B, Q4_K_M, 3,1 GiB), `qwen3:4b` (4,0B, Q4_K_M, 2,3 GiB) |
| Gömme modeli | `nomic-embed-text:latest` (137M, F16) |
| 7–8B / 12–14B modeller | **Yok.** İndirme onay gerektiriyor (bkz. model genişletme planı, `STAGE33_FINAL_BENCHMARK_TR.md`). |
| Korpuslar | `~/AI/OpenJarvis` (`70643a08`), `~/AI/celery` (`v5.6.3`, `3f4d8d79`), `~/AI/corpora/mcp-python-sdk-1.30.0` (`d4b987a4`) |
| Araçlar | `rg`, `ctags`, `aider` kurulu değil. |
| Önbellek | Deney önbelleği `scratchpad/s31-cache.sqlite3` (57 MiB; üç korpusun sembol ve W40 gömmeleri). Kullanıcının varsayılan önbelleği deneylerde kullanılmadı. |

Ollama ölçüm davranışı [ÖLÇÜLDÜ]: aynı istem iki kez gönderildiğinde `prompt_eval_count` iki seferde de tam istem uzunluğunu (1015) veriyor, ikinci çağrı ise KV önbelleği sayesinde 4,7 s → 0,09 s sürüyor. Yani **"önbelleklenmiş token" sayısı API'den alınamıyor**; raporlanan prompt tokenları işlenen tam istemlerdir. Tek bir küçük araç şeması ≈252 token ekliyor.

## 4. Mimari doğrulaması (kod okuması)

- Varsayılan `get_task_context`: semantik, sembol temsili, 50 aday, skor = 1000 − sıra, kapsam genişletme (3 tohum, 2 ebeveyn), bağımlılık meta verisi (yalnız `src/` varsa), `pack_context` (sembol başına baştan 120 satır, dosya başına min(8000, bütçe), 20 parça). [ÖLÇÜLDÜ: kod]
- Deneysel ve varsayılan kapalı: pencere indeksi (A1), eşleşen pencere paketleme (A2), çeşitlilik paketlemesi (B), erişilebilirlik raporu (C), odak paketleme, çağrı genişletmesi. MCP'ye bağlı değiller.
- Güvenlik sınırları: `secure_open.open_workspace_file` (bileşen bazında O_NOFOLLOW), `source_scope` (gizli/yok sayılan/hassas adlar, yalnız `.py`), sınırlı okuyucular. Değişmedi.
- Gömme önbelleği: içerik anahtarlı SQLite (model kimliği + metin); sıcak build OpenJarvis'te ≈7 s. İndeks kendisi bellekte; diske kalıcı vektör indeksi yok.
- Yalnız Python.

## 5. Tarihsel iddiaların doğrulanması

| İddia | Durum |
|---|---|
| 1589 test geçiyor | **Doğrulandı** [ÖLÇÜLDÜ] |
| 12 MCP aracı | **Doğrulandı** [ÖLÇÜLDÜ] |
| 80/80 MCP doğrulaması | Fixture kısmı 72/72 yeniden doğrulandı; büyük çalışma alanı kısmı yeniden çalıştırılmadı [KAYIT] |
| Claude Code recall 0,951 / 0,921, token tasarrufu yok | Ham JSONL mevcut; yeniden çalıştırılmadı (ücretli) [KAYIT] |
| Held-out A0 0,528, A2 0,704 | Ham dosyalardan yeniden hesaplandı ve **stage33_lab ile bir görevde birebir yeniden üretildi** [ÖLÇÜLDÜ] |
| qwen3.5:4b native 19 806 → D 4 621 prompt token (−%76,7) | Aritmetik doğru: (19 806 − 4 621)/19 806 = %76,7. Bu D (native + `get_task_context`) için; B için −%70. [KAYIT] |
| Yerel model 9 görev, zayıf temel, olgusal doğruluk ölçülmedi | **Doğru**; bu programın ana düzeltme hedefi |
| Soğuk indeks OpenJarvis'te 6–7 dk | [KAYIT] (384–391 s) |

## 6. Eski veya yinelenen deneysel kod (kaldırılmadı)

| Kod | Değerlendirme |
|---|---|
| `context/focus.py`, `context/call_expansion.py` | Aşama 31'de olumsuz; varsayılan kapalı, testli. Bu programda yeniden değerlendirilmedikçe dokunulmuyor. |
| `pack_context(strategy="diverse")` | Aşama 30.3.11'de tutarlı kazanç yok. |
| `context/availability.py` | Doğru ama çıktıya ~%31 ekliyor. |
| Kök `server.py` | Eski prototip (sabit OpenJarvis yolu); kullanılmıyor. |
| `benchmarks/run_*_evaluation.py` (eski sürücüler) | Tarihsel sonuçları yeniden üretmek için tutuluyor. |

## 7. Bilinen kusurlar ve riskler

- Ollama, `num_ctx`'i aşan istemleri **hata vermeden kırpıyor**: pilotta bir çalıştırma 16 349 tokenla pencereyi doldurdu ve boş cevap döndü. Harness bunu artık `context_overflow` olarak sınıflandırıyor.
- `DEVTOOLKIT_TOOLS` FastMCP'nin özel `_tool_manager` alanına bağlı (`mcp<2`).
- 7 dosyada önceden var olan `ruff format` uyumsuzluğu (dokunulmadı).
