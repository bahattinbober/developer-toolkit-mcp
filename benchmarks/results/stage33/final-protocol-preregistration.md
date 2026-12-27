# Aşama 33.9 — Ön kayıt (held-out çalıştırılmadan önce yazıldı)

Tarih: 2026-12-27. Bu dosya, held-out sonuçları görülmeden yazıldı ve commit edildi. Held-out sonuçları görüldükten sonra değiştirilmez. Commit hash'i final raporda verilecek.

## Veri

- `benchmarks/grounded_tasks_stage33_holdout.json`: 30 görev, sha256 `9c7c841b6970ed0f25d7637185d3affdb829e8e508148984a35b93f20d625715` (manifest `grounded_tasks_manifest_stage33.json`).
- Pinli depolar: OpenJarvis `70643a08`, Celery `3f4d8d79`, MCP SDK `d4b987a4`.

## Çevrimdışı yapılandırmalar (bütçe 4k/8k/12k/24k karakter)

`bm25`, `rrf` (= `Prrf_L120_K20`), `A0` (ürün varsayılanı), `A2`, `AD_rrf`, **`H` = `Prrfrw_L120_K20`** (doğrulamada seçildi).
Gömme önbelleği scratch'te; sorgu genişletme `qwen3.5:4b` ile, temperature 0 ve seed 0.

## Ajan koşulları (`benchmarks/stage33_agent.py`, `qwen3.5:4b`, ayarlar dev ile aynı)

- Tekrar 0: B, D, E, F, H, X (her biri 30 görev).
- Tekrar 1: B, F, H.
- Koşul sırası görev ve tekrar başına döndürülür (harness'ın varsayılanı). Başarısız çalıştırmalar atılmaz.
- Süre sınırı aşılırsa önce tekrar 1 kesilir; bu da raporlanır.

## Birincil karşılaştırma ve kapılar

Referans **B** (güçlü native araçlar). Birim, tekrarları ortalanmış görevdir (n = 30). Gerekli testler: işaret testi, ortalama eşleşik fark için %95 bootstrap güven aralığı (10 000 örnek, seed 0) ve kazanç/kayıp/beraberlik.

1. **Kalite kapısı (çevrimdışı):** H'nin 12k kanıt öğesi recall'u ≥ 0,75 (esnek hedef 0,85).
2. **Doğruluk eşdeğersizliği (ajan):** H − B iddia kapsamı farkının %95 GA alt sınırı ≥ −0,05.
3. **Halüsinasyon:** H'nin uydurma oranı (herhangi bir uydurma yol, tanımlayıcı veya atıf) B'nin oranını en fazla 0,05 aşabilir.
4. **Verimlilik kapısı (en az biri gerekli):**
   - (a) H'nin medyan toplam işlenen tokenı (araç içi LLM çağrıları dahil) B'ninkinden ≥ %25 düşük ve 2. madde sağlanmış;
   - (b) H − B iddia kapsamı ≥ +0,10 ve medyan token H ≤ B;
   - (c) başarısızlık ve taşma sayısında B'ye göre ≥ 3 görevlik azalma.
5. **Operasyonel kapı:** kritik güvenlik gerilemesi yok (33.8), sınırlı kaynak kullanımı, tekrarlanabilirlik.

**Karar kuralı:**
- 1–5 sağlanırsa: rekabetçi ürün (A).
- 1 sağlanmaz ama 2–4 sağlanırsa: dar uzmanlaşmış ürün (B), "düşük tokenlı soru-cevap bağlamı" ile sınırlı.
- 2 veya 3 sağlanmazsa: araştırma/portföy (C).
- GA'lar sıfırı çok geniş kapsarsa ilgili madde "sonuçsuz" sayılır ve olumlu kanıt olarak kullanılmaz.

İkincil (karar dışı): `qwen3:4b` hakem puanı (B, F, H; tekrar 0), depo ve kategori kırılımları, D/E/X koşulları.

## Ek (held-out'tan önce, 2026-12-27 17:20)

Sahibin OpenJarvis checkout'u Aşama 33 sırasında başka bir dala geçti: HEAD `0d190a82`, `voice-assistant/` altında 50 yeni dosya. Etiketli dosyalarda değişiklik yok. Held-out ve bundan sonraki bütün Stage 33 çalıştırmaları, OpenJarvis için pinli yerel klonu (`~/AI/corpora/openjarvis-70643a08`, detached `70643a08`) kullanır; kök yollar `stage33_tasks.repo_root()` ile çözülür.

Bu tarihten önceki dev/val ajan çalıştırmaları ile 16:38'den sonra başlayan çevrimdışı dev/val çalıştırmaları, OpenJarvis görevlerinde ek dosyalar içeren canlı checkout'u gördü. Bu bir sınırlamadır; held-out'u etkilemez.
