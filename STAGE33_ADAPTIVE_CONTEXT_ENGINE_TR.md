# Aşama 33.5 — Sınırlı, uyarlamalı çok adımlı bağlam motoru

Tarih: 2026-12-27. Sayılar **[ÖLÇÜLDÜ]**; birincil metrik kanıt öğesi recall'u (12k karakter). Kod: `benchmarks/stage33_retrieval.py:adaptive_ranking` (deneysel, `src/`'ye alınmadı).

## 1. Tasarım

Tek bir çağrının içinde, harici ajana ek tur yüklemeden:

1. Temel sıralama RRF (semantik + BM25).
2. Bütçenin bir payıyla (varsayılan %50) paketle.
3. Paketlenmiş metinden eksikleri çıkar:
   - (a) paket içinde çağrılan ama paketlenmemiş ve temel sıralamada ilk 200'de olan semboller;
   - (b) sorudaki ama pakette geçmeyen terimler.
4. En az iki eksik terim varsa bu terimlerle ikinci bir retrieval yap.
5. Sıra: paketlenenler, takipler (en fazla 8), sonra geri kalanlar.
6. En fazla 3 iterasyon. İz (trace) kaydedilir.

**Model çağrısı yok.** Motor tamamen belirleyici. Her iterasyon bir BM25/semantik sorgu ve bir paketleme maliyeti ekliyor; harici ajanın token sayısı değişmiyor.

## 2. Ablasyon

| Yapılandırma | Açıklama | dev 8k | dev 12k | dev 24k | val 12k | val p95 |
|---|---|---|---|---|---|---|
| RRF (referans) | tek adım | 0,563 | 0,654 | 0,708 | 0,583 | 0,32 s |
| `AD_rrf` | 3 iterasyon, pay %50, atıf + terim | 0,550 | 0,650 | **0,725** | **0,625** | 0,72 s |
| `AD_rrf_refs_only` | en fazla 2 iterasyon | 0,550 | 0,650 | 0,725 | — | — |
| `AD_rrf_share35` | ilk pay %35 | 0,463 | 0,621 | 0,667 | — | — |
| H (`rrfrw`, karşılaştırma için) | LLM genişletme | 0,600 | 0,663 | 0,783 | 0,650 | +1 LLM çağrısı |

İz istatistikleri (12k): bütün görevler 3 iterasyonun hepsini kullandı; görev başına ortalama 33 (dev) / 31 (val) takip adayı üretildi. Durma kuralı pratikte hiç tetiklenmedi.

Dev 12k'da RRF'den yalnızca iki görevde fark var: `a2a_auth_and_task_errors` +0,25, `tool_name_validation_strict` −0,33. Net sonuç neredeyse sıfır.

## 3. Değerlendirme

- **Dev'de nötr** (12k −0,004), **doğrulamada +0,042**. İkisi de 10–20 görevde tek bir görevin değişimi büyüklüğünde. Dev'de gürültüden ayırt edilemiyor.
- İlk payı düşürmek (%35) belirgin şekilde zararlı: ilk adımda paketlenen güçlü adaylar bütçe dışına itiliyor.
- Gecikme yaklaşık 2–3 kat (val p95 0,32 s → 0,72 s). Mutlak olarak küçük.
- Doğrulamada H'den düşük (0,625 < 0,650). Ön kayıtlı seçim kuralı (val 12k en yüksek) H'yi seçti.

## 4. Karar

**Reddedildi (ürüne alınmadı).** Held-out'ta yalnızca karşılaştırma için çevrimdışı ölçülüyor (ön kayıtta `AD_rrf`). Ajan koşulu olarak çalıştırılmadı.

Gerekçe: Belirleyici takip, sorudaki kelime–kod tanımlayıcısı uyuşmazlığını çözmüyor. Takip terimleri sorudan geldiği için aynı uyuşmazlığı taşıyor. Atıf takibi ise kanıt zaten ilk 200'de ama paketlenemiyorsa yardım ediyor, yine de bütçeyi başka bir adaydan alıyor. Kayıpların ana nedeni sıralama değil, kelime uyuşmazlığı ve bütçe paylaşımı.
