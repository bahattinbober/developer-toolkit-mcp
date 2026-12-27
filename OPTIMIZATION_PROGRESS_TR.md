# Aşama 31–32 optimizasyon ilerlemesi

Dal: `optimization/phase-31`. `release/v1.0-completion` (`37701ba`) dokunulmadan korunuyor. Push, merge ve tag yok.

## Mevcut faz

31.2–31.3: temel ölçüm ve teşhis.

## Tamamlananlar

- **31.0 — denetim.** Başlangıç `37701ba`: 1571 test geçti, ruff temiz, 12 araç. `optimization/phase-31` dalı açıldı (`252b3cd`: değer analizi belgesi).
- **31.1 — final held-out set donduruldu** (`cd90daa`).
  - 18 görev; MCP SDK 1.30.0 korpusu `~/AI/corpora/mcp-python-sdk-1.30.0` @ `d4b987a4`.
  - Doğrulayıcıdan sorunsuz geçti, diğer setlerle sembol örtüşmesi yok, hash testle zorlanıyor.
  - `run_grounded_evaluation.py` için `--allow-final-holdout` koruması eklendi.
- **Protokol:** `benchmarks/results/stage31-protocol-20261227.md`. Metrikler ve eşikler sonuçlardan önce yazıldı.

## Mimari gözlemleri (kod okuması)

- `pack_context` her adaydan sembol başından itibaren en fazla 120 satır alıyor; büyük fonksiyonların derindeki kanıt kayboluyor.
- Bağımlılık genişletmesi pakete kod eklemiyor, yalnızca `related_modules` meta verisi üretiyor.
- Kapsam genişletmesi ebeveyn sınıfları 0,9×skor ile ekliyor; bu adaylar birincil 50 adayın tamamından sonra geliyor.
- Dosya başına 8000 karakter ve 20 parça sınırı var.

## Sonraki adımlar

1. Teşhis harness'ı: kanıt öğesi başına hangi aşamada kaybolduğunu belirlemek (retrieve edilmedi / düşük sıralandı / paketlenmedi / kesildi).
2. Dev ve val setlerinde temel ölçüm: lexical, BM25, semantik, RRF, A2.

## Reddedilen yaklaşımlar

(henüz yok)

## Bilinen sınırlamalar

- Görev setleri aynı yazar tarafından yazıldı.
- Doğrulama seti daha önce bir kez görüldü.
