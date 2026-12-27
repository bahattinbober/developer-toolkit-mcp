# Aşama 35–36 ilerleme günlüğü

Dal: `release/stage35-productization` (taban `de1f172`). Push, merge, tag ve ücretli çağrı yok. Tek yetkili model indirmesi yapıldı (`qwen3:8b`).
Makine durumu: `benchmarks/results/stage35/checkpoint.json`. Devam: `STAGE35_RESUME_TR.md`.

## Tamamlananlar

- **Başlangıç denetimi** — `STAGE35_INITIAL_AUDIT_TR.md`. Stage 33 sayıları ham veriden doğrulandı. Belirlenimci olmayan bir atıf kontrolü hatası düzeltildi (F uydurma oranı 0,13 → 0,10).
- **35.0 Üretim RRF** — `d7d4046`. `get_task_context` varsayılanı `rrf`; `semantic` ve `lexical` korunuyor. Gömme sunucusu yoksa varsayılan, görünür bir uyarıyla `lexical` yönteme düşüyor. Deneysel RRF ile 20/20 dev görevinde birebir eşdeğer.
- **35.1 Harness** — `2f6fdd9`. Koşullar:
  - N: native + `find_definition`;
  - P: N + üretim `get_task_context`;
  - Q: N + deneysel genişletme.

  Bütün koşullarda bağlam yönetimi var (%75 doluluğun üzerinde eski araç çıktıları budanıyor). Tur bütçesi parametreli.
- **Model** — `qwen3:8b` indirildi. 16k bağlamda %92'si VRAM'de çalışıyor.
- **Yeni korpuslar** — httpx 0.29.0, starlette 1.10.0, click 8.5.1 (yerel, pinli).

## Çalışan

- Keşif: Stage 33 dev + val (30 görev) × {N, P} × {10, 30 tur}, 4B.
- Yeni set yazımı: üç izole yazar ajanı. httpx ve click tamamlandı (her biri 12 görev, 0 sorun).

## 2026-12-28 güncellemesi

- **Yeni set dondu ve ön kayıt yapıldı.** `3cd169d`.
- **Çevrimdışı doğrulayıcı.** 12k bütçede RRF 0,509, semantik 0,571 (fark anlamlı değil).
- **Ürün değişiklikleri.**
  - Paketleme (`6b75bda`).
  - Sorgu anında geri düşüş (`74e240d`).
  - Güvenlik düzeltmeleri (`7079e27`). Yüksek önemli bulgu: başlatıcı çalışma dizininden modül içe aktarıyordu.
- **Ajan çalıştırmaları.**
  - Keşif: 120 çalıştırma.
  - Doğrulayıcı: 150 çalıştırma.
  - Hakem: 120 cevap.
  - 8B düşünme modu: 60 çalıştırma.
- **Kabul ölçütleri.**

  | Ölçüt | Sonuç |
  |---|---|
  | Verimlilik (4B) | Sağlandı |
  | Halüsinasyon (4B) | Sağlandı |
  | Eşdeğersizlik (4B) | Sağlanmadı |
  | 8B | Sağlanmadı |
  | 0,75 retrieval hedefi | Sağlanmadı |

- **Taban çizgisi kusuru.** Literal `grep` bulundu. Regex varsayılanlı duyarlılık çalıştırması sürüyor: `agent-sensitivity-regexgrep-20261228.jsonl`.
- **Belgeler.** Raporlar, README, `docs/`, sürüm 1.1.0rc1 ve devir raporu taslağı yazıldı.
- **Karar.** B. Lisans sahibin kararı.

## 2026-12-28 gece kapanışı

- **Regex-grep duyarlılık çalıştırması tamamlandı.**
  - 60/60 çalıştırma.
  - P − N iddia kapsamı farkı −0,017 (ön kayıtlı sonuçla aynı).
  - Token: medyan −%89, toplam −%51.
- **Raporlar** güncellendi ve `MORNING_SUMMARY_TR.md` yazıldı.
- **Doğrulama.** pytest 1 667 geçti; MCP 72/72.
- **Kalan iş yok.** Lisans seçimi, insan incelemesi ve yayın sahibin kararını bekliyor.
