# Aşama 35 — Başlangıç denetimi

Tarih: 2026-12-27 23:20.

Etiketler: **DOĞRULANDI** (ham artefakttan yeniden hesaplandı), **RAPORLANDI** (yalnızca önceki rapor), **DÜZELTİLDİ**.

## 1. Depo durumu

- Dal geçmişi doğrusal: `main` (`f4998f7`) → `release/v1.0-completion` (`37701ba`) → `optimization/phase-31` (`51755d4`) → `optimization/phase-33-product-validation` (`de1f172`). Her biri bir sonrakinin atası; birleştirme gerekmiyor.
- Stage 35 dalı: `release/stage35-productization`, `de1f172`'den açıldı. Çalışma dizini temizdi.
- Sürüm: `pyproject.toml` `1.0.0rc1`; `package = false`, kurulum `uv sync --frozen`, başlatma `scripts/run_mcp.sh`.
- 12 MCP aracı (`src/developer_toolkit/server.py`). Analiz modüllerinin çoğu açılmıyor.

## 2. Ortam [DOĞRULANDI]

| Kalem | Değer |
|---|---|
| GPU | AMD Radeon RX 9060 XT, 7,95 GB VRAM (Windows kayıt defteri `HardwareInformation.qwMemorySize`) |
| Bellek | Windows 15,9 GB; WSL'e ayrılan 7,7 GB (+2 GB swap); 16 çekirdek |
| Disk | WSL 948 GB boş; modellerin bulunduğu C: sürücüsünde 341 GB boş |
| Ollama | 0.40.26, Windows tarafında; aynı anda tek model yüklü tutuyor |
| Modeller | `qwen3.5:4b` (Q4_K_M), `qwen3:4b`, `nomic-embed-text`. Bu programda indirilen: **`qwen3:8b` (Q4_K_M, 5,2 GB, Apache-2.0)** |
| `qwen3:8b` @16k bağlam | 7,84 GB toplam, 7,23 GB VRAM (yaklaşık %8 CPU'ya taşıyor); üretim 47 tok/s; prompt işleme 1281 tok/s (4B'de 2841) |
| `qwen3:8b` @12k bağlam | 6,79 GB, tamamen VRAM |

## 3. Stage 33 bulgularının doğrulanması

Kaynaklar: `benchmarks/results/stage33/agent-holdout-20261227.jsonl` (270 satır) ve `offline-holdout-final-20261227.json`; `stage33_analyze.py` ile yeniden hesaplandı.

| Bulgu | Rapor | Yeniden hesap | Durum |
|---|---|---|---|
| B medyan token | 36 122 | 36 122 | DOĞRULANDI |
| E / H medyan token | 5 937 / 5 994 | aynı | DOĞRULANDI |
| İddia kapsamı B / E / F / H | 0,631 / 0,775 / 0,672 / 0,828 | aynı | DOĞRULANDI |
| Çevrimdışı 12k RRF / H / A0 | 0,572 / 0,564 / 0,506 | 0,5722 / 0,5639 / 0,5056 | DOĞRULANDI |
| B'nin 10 tur sınırına dayanması | 17/30 | 17/30 | DOĞRULANDI |
| MCP doğrulaması | 80/80 | `mcp-validation-20261227.json`: 80/80 | DOĞRULANDI |
| Tekrarlar | 270 = 6×30 + 3×30 | aynı | DOĞRULANDI |
| Held-out sha256 | `9c7c841b…5715` | aynı | DOĞRULANDI |
| **F uydurma vekili** | 0,13 | **0,10** | **DÜZELTİLDİ** (§4) |

## 4. Bulunan tutarsızlıklar ve yöntem sorunları

1. **Belirlenimci olmayan atıf kontrolü (hata).** `stage33_scoring._resolve`, yalnızca dosya adıyla verilen bir atıfta (`events.py:372`) eşleşen birden çok dosya varsa, bir `frozenset`'in yineleme sırasına göre birini seçiyordu. Bu sıra `PYTHONHASHSEED`'e bağlı. Sonuç: Stage 33 raporundaki F uydurma oranı 0,13, aynı ham veriyle 0,10 çıkabiliyor.
   - Düzeltme (`2f6fdd9`): Bütün adaylar sıralı olarak değerlendiriliyor. Atıf, ancak hiçbir aday dosyada o satırlar yoksa geçersiz sayılıyor.
   - Doğrulama: üç farklı tohumla aynı sonuç; test eklendi.
   - Etkisi: Yalnızca F (0,13 → 0,10). Kapı kararları değişmiyor.
2. **Deneysel ve üretim yolu farklıydı.** Stage 33'ün E ve H koşulları `benchmarks/stage33_lab.py` paketleme boru hattını kullandı, üretim `get_task_context`'i değil. Ürün varsayılanı A0 (koşul F) idi.
   - Stage 35'te RRF üretime alındı. Eşdeğerlik testi: 20/20 dev görevinde aynı sıralama ve aynı paket (`benchmarks/results/stage35/rrf-equivalence-dev.json`).
3. **Tur sınırı ve bağlam penceresi karışıklığı.** 10 tur sınırında B'nin 17/30 görevde zorunlu son tura düşmesi, kazancın bir kısmını açıklayabilir. Daha uzun bir tur bütçesi ise 16k pencerede taşmaya yol açar. Stage 33 harness'ında bağlam yönetimi (eski araç çıktılarını budama) yoktu.
4. **Tekrarlar bağımsız değil.** Tekrarlar temperature 0 ve seed 0 ile bit düzeyinde aynıydı. Etkili n = 30 görev.
5. **Held-out ifşa edildi.** Stage 33 held-out bir kez kullanıldı ve sonuçları biliniyor. Stage 35'te yeniden ayar ve doğrulama için kullanılamaz.
6. **Yazarlar bağımsız değil.** Bütün görev setleri izole LLM alt ajanlarınca yazıldı. İnsan doğrulaması yok.
7. **Korpus kayması** (Stage 33): Sahibin OpenJarvis checkout'u başka bir dala geçmişti; pinli klon kullanılıyor.
8. **Testler.** Stage 33 sonundaki tek kararsız test başarısızlığı kimliksiz kalmıştı. Stage 35.6'da ayrıca incelenecek.

## 5. Bu programda kullanılacak setler

- Keşif: Stage 33 dev (20) + val (10). İkisi de daha önce kullanıldı; yalnızca keşif amaçlı.
- Doğrulayıcı: **yeni** Stage 35 seti (`httpx` 0.29.0, `starlette` 1.10.0, `click` 8.5.1). Bunlar daha önce hiç kullanılmamış korpuslar. Toolkit'in kilitli ortamındaki wheel içerikleri; her biri yerel ve ağsız bir git deposunda tek commit ile sabitlendi. Görevler izole yazar ajanlarınca yazılıyor.
- Stage 33 held-out yalnızca karşılaştırma bağlamı olarak raporlanır; seçim için kullanılmaz.
