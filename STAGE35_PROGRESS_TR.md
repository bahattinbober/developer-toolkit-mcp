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
