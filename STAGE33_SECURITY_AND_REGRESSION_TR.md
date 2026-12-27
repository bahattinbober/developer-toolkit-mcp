# Aşama 33.8 — Güvenlik ve regresyon

Tarih: 2026-12-27. Bütün değerler **[ÖLÇÜLDÜ]**.

## 1. Kapsam

- `git diff 51755d4..HEAD -- src scripts` boş: **Aşama 33'te üretim koduna ve betiklere dokunulmadı.** Bütün yeni kod `benchmarks/` ve `tests/` altında, deney amaçlı.
- Yani üretim davranışında regresyon olamaz. Kontrol edilen şey, mevcut güvencelerin hâlâ geçerli olması ve yeni deney kodunun güvenli olması.

## 2. Doğrulama

| Kontrol | Sonuç |
|---|---|
| `uv run ruff check src tests benchmarks scripts` | Temiz |
| `uv run python -m pytest -q` | **1620 geçti**, 0 başarısız (Aşama 33 başı 1589; +31 yeni test) |
| `scripts/validate_mcp_tools.py` (stdio, bütün araçlar, uç durum fixture'ı + `--large-workspace` MCP SDK) | **80/80** (`benchmarks/results/stage33/mcp-validation-20261227.json`) |
| Büyük çalışma alanında soğuk semantik arama | 55,3 s; sıcak 177 ms; istemci + alt süreç tepe RSS 156 MiB |

Not: Commit `0eeb1a9`, OpenJarvis'in pinli commit'ten kaymasından kaynaklanan 3 başarısız veri seti testiyle commit edildi. Testler kaymayı doğru yakaladı (bkz. §4); `c8f2fe5`'ten itibaren 0 başarısız.

## 3. Yeni deney kodunun güvenlik özellikleri

- **Native araçlar (`benchmarks/stage33_agent.py`).** Bütün okumalar `open_workspace_file` ile yapılıyor (bileşen bazlı `O_NOFOLLOW`). Mutlak yollar, `..`, gizli/yok sayılan dizinler ve hassas adlar (`SENSITIVE_NAMES`, büyük-küçük harf duyarsız) reddediliyor; sembolik bağlantılar izlenmiyor. NUL içeren ve 1 MB'tan büyük dosyalar okunmuyor. grep deseni en fazla 200 karakter, en fazla 100 sonuç; okuma en fazla 200 satır; her araç çıktısı 12 000 karakterle sınırlı. Testler: `tests/test_stage33_harness.py` (grep hariç tutmaları, güvensiz yol reddi, ikili dosya, gizli dosya listeleme).
- **Sorgu genişletme (`rrfrw`).** Yalnızca soru metni yerel Ollama'ya (`127.0.0.1`) gönderiliyor; kaynak kod ve ortam değişkenleri gönderilmiyor. Model çıktısı yalnızca BM25 sorgusu olarak kullanılıyor; komut veya yol olarak yorumlanmıyor. Çıktı 600 karakterle sınırlı.
- **Hakem (`stage33_judge.py`).** Yalnızca soru, referans iddialar, referans kaynak alıntıları ve cevap; yerel model.
- **Depo içeriği güvenilmeyen veri olarak ele alındı.** Hiçbir korpus kodu çalıştırılmadı veya kurulmadı; yalnızca AST ayrıştırma ve metin okuma yapıldı.
- **Ağ.** Dış ağ çağrısı yok; ücretli API yok; model indirme yok.

## 4. Bulgu: korpus kayması (çözüldü)

Sahibin OpenJarvis checkout'u oturum sırasında `feature/desktop-voice-assistant` dalına geçti (16:13, iki commit, `voice-assistant/` altında 50 yeni dosya). Bizim tarafımızdan değiştirilmedi.

- Veri seti testleri (`test_labels_match_pinned_sources`) kaymayı yakaladı.
- Çözüm: `git clone --no-hardlinks` ile yerel, ağsız, detached bir klon (`~/AI/corpora/openjarvis-70643a08`). Bütün Stage 33 araçları kökleri `stage33_tasks.repo_root()` üzerinden çözüyor. Orijinal checkout okunmuyor ve değiştirilmiyor.
- Etki: 16:38'den sonraki dev/val çalıştırmaları ek dosyalar gördü (yalnızca distraktör olarak; etiketli dosyalar aynı). Aşama 33.6'daki OpenJarvis indeksleme senaryosu yeni HEAD'in arşivini kullandı. Bu, 6 684 doküman ile 6 198 arasındaki farkı açıklıyor.

## 5. Belirlenimcilik

- Çevrimdışı yapılandırmalar belirleyici: `Prrf_L120_K20` ve `rrf` aynı sonuçları üretti (aynı boru hattının iki kaydı; dev 12k 0,6542).
- Sorgu genişletme temperature 0, seed 0 ve sorgu hash'iyle önbellekli. Önbellek dosyası sonuçla birlikte commit edildi, böylece çevrimdışı sonuçlar model çalıştırmadan yeniden üretilebilir.
- Ajan çalıştırmaları temperature 0 ve seed 0 ile yapıldı, ama Ollama'da GPU eşzamanlılığı nedeniyle bit düzeyinde aynı çıktı garanti değil. Tekrar 1 bu yüzden var.

## 6. Açık riskler

| Risk | Durum |
|---|---|
| Bozuk önbellek dosyası açık hatayla duruyor, kendiliğinden iyileşmiyor | Bilinçli tasarım; belgelendi (`STAGE33_INDEXING_REPORT_TR.md`) |
| Sorgu genişletme, üretimde açılırsa her çağrıya bir LLM çağrısı ve dışa bağımlılık ekler | Varsayılan değil; üretime alınmadı |
| Ajan sonuçları tek model (4B) | Sınırlama; model genişletme planı final raporda |
