# Aşama 33.4 — Retrieval kalitesi optimizasyonu

Tarih: 2026-12-27. Bütün sayılar **[ÖLÇÜLDÜ]**, birincil metrik kanıt öğesi recall'u (öğenin boş olmayan satırlarının ≥%50'si pakette), görev ortalaması. Bütçeler karakterdir; token değildir. Geliştirme: 20 görev; doğrulama: 10 görev (yalnız seçim). Held-out bu aşamada **çalıştırılmadı**.

Kod: `benchmarks/stage33_lab.py` (yapılandırmaların ortak inşası), `benchmarks/stage33_retrieval.py` (deneysel yapılandırmalar), `benchmarks/stage33_offline.py` (değerlendirme). Ham sonuçlar `benchmarks/results/stage33/offline-*.json`. **Üretim koduna (`src/`) bu aşamada dokunulmadı.**

## 1. Temel (yeni geliştirme seti)

| Yapılandırma | 4k | 8k | 12k | 24k | MRR | p95 |
|---|---|---|---|---|---|---|
| BM25 | 0,379 | 0,483 | 0,579 | 0,679 | 0,50 | 0,07 s |
| A0 (ürün varsayılanı) | 0,438 | 0,563 | 0,608 | 0,654 | 0,68 | 0,20 s |
| RRF (semantik + BM25) | 0,442 | 0,563 | **0,654** | 0,708 | 0,64 | 0,25 s |
| A2 (pencere + eşleşen pencere) | 0,446 | 0,538 | 0,563 | 0,604 | 0,68 | 0,17 s |

Bu sette A2, Aşama 31 held-out'undaki üstünlüğünü göstermiyor (0,563 < A0 0,608). Kategori bazında A2 büyük fonksiyonlarda geriliyor (0,33 vs 0,83).

**Kayıp gözlemi:** pek çok kaçırılan kanıtın sahibi ilk 50 adayın içinde (R@50 = 1,0) ama paketlenmiyor: ilk birkaç adayın gövdeleri bütçeyi tüketiyor. Örnekler: cron aralık ayrıştırma (R@50 1,0, R@10 0, öğe recall'u 0), stdio ortam değişkenleri, sabit zamanlı gizli anahtar karşılaştırmaları. Doğal dil keşif görevi (worker shutdown) hiçbir yöntemde bulunamadı.

## 2. Döngü 1 — Paketleme genişliği (reddedildi)

**Hipotez:** Parça başına satır sınırını (120) düşürüp parça sınırını (20) artırmak, ilk 50'deki daha çok sahibi pakete sokar.

**Uygulama:** `P{sıralayıcı}_L{satır}_K{parça}`; 4 sıralayıcı × satır {30, 40, 60, 80, 120} × parça {20, 30, 40} × bütçe {8k, 12k, 24k} = 180 yapılandırma.

| Varyant (RRF) | dev 8k | dev 12k | dev 24k | val 12k |
|---|---|---|---|---|
| L120/K20 (üretim paketlemesi) | 0,563 | 0,654 | 0,708 | 0,583 |
| **L40/K20 (dev'de en iyi)** | 0,525 | **0,675** | 0,688 | **0,533** |
| L80/K20 | 0,563 | 0,658 | 0,746 | — |
| L30/K20 | 0,554 | 0,646 | 0,675 | — |

- Parça sınırı K, 12k'da hiçbir varyantta sonucu değiştirmedi: **karakter bütçesi** önce bağlayıcı oluyor. Sabit 20 parça sınırı bu sette darboğaz değil.
- L40'ın dev kazancı (+0,021) doğrulamada **−0,050**'ye döndü. **Reddedildi.**

## 3. Döngü 2 — Sorgu normalizasyonu ve sıralama füzyonu (reddedildi)

**Hipotezler ve uygulamalar:**
- Hafif, sözlüksüz sonek kırpma (ing/ed/er/ion/ation/ly/s…) hem doküman hem sorguda; BM25'in kendi tokenizer'ı zaten camelCase/snake_case ayırıyor ve çoğul normalize ediyor (`rrfstem`, `rrf3` = semantik + BM25 + kök BM25).
- Pencere semantiğini füzyona eklemek (`rrfwin`).
- Sorgudaki tanımlayıcı biçimli kelimelerle sembol adı eşleşmesini ayrı bir liste olarak füzyona eklemek (`rrfid`).
- Belirleyici uyarlamalı takip (bkz. `STAGE33_ADAPTIVE_CONTEXT_ENGINE_TR.md`).

| Yapılandırma (L120/K20) | dev 8k | dev 12k | dev 24k |
|---|---|---|---|
| RRF (referans) | 0,563 | 0,654 | 0,708 |
| rrfstem | 0,592 | 0,625 | 0,708 |
| rrf3 | 0,550 | 0,638 | 0,721 |
| rrfwin | 0,613 | 0,642 | 0,679 |
| rrfid | 0,563 | 0,654 | 0,708 |
| AD_rrf (uyarlamalı) | 0,550 | 0,650 | 0,725 |

Hiçbiri RRF'yi 12k'da geçmedi. Kök kırpma MRR'yi düşürdü (0,64 → 0,59): eşanlamlılık yerine yanlış eşleşmeler üretiyor. Tanımlayıcı listesi nötr: doğal dil sorularında tanımlayıcı yok (soru yazım kuralı). **Reddedildi.**

## 4. Döngü 3 — Sınırlı yerel LLM sorgu genişletme (tutuldu, deneysel)

**Hipotez:** Kayıpların ana nedeni sorudaki kelimelerle koddaki tanımlayıcılar arasındaki uyuşmazlık. Küçük bir yerel model, sorudan muhtemel tanımlayıcıları ve teknik eşanlamlıları üretirse BM25 bu uyuşmazlığı kapatabilir.

**Uygulama (`rrfrw`):**
- `qwen3.5:4b` (ajanla aynı model), temperature 0, seed 0, `think=false`, en fazla 96 çıktı tokenı, sabit ve depodan bağımsız istem ("kaynak kodda geçmesi muhtemel fonksiyon/sınıf/değişken/yapılandırma adları ve teknik eşanlamlılar, en fazla 25 terim").
- Sözlük yok; held-out cevaplarından türetilmiş hiçbir şey yok; depoya özgü kural yok.
- Füzyon: RRF(semantik(soru), BM25(soru), BM25(genişletme terimleri)). Paketleme üretimle aynı (L120/K20).
- Çağrı sonuçları sorgu hash'iyle önbelleğe alınıyor (`benchmarks/results/stage33/rewrite-cache.jsonl`), her çağrının token sayısı kaydediliyor.
- `rrfrw2` (genişletilmiş metinle ayrıca semantik arama) de denendi.

| Yapılandırma | dev 8k | dev 12k | dev 24k | dev MRR | val 8k | val 12k | val 24k |
|---|---|---|---|---|---|---|---|
| RRF | 0,563 | 0,654 | 0,708 | 0,64 | 0,533 | 0,583 | 0,617 |
| **rrfrw (L120)** | **0,600** | **0,663** | **0,783** | **0,70** | **0,558** | **0,650** | **0,700** |
| rrfrw (L40) | 0,583 | 0,621 | 0,729 | 0,70 | — | — | — |
| rrfrw2 (L120) | — | 0,646 | 0,796 | 0,66 | — | — | — |

**Maliyet [ÖLÇÜLDÜ]:** sorgu başına ortalama 131 prompt + 45 çıktı tokenı (≈176 token). Gecikme ölçümü, ajan çalıştırmalarıyla GPU paylaşımı sırasında yapıldığı için güvenilir değil (medyan 18 s, kuyruk beklemesi dahil); boşta gecikme `STAGE33_SECURITY_AND_REGRESSION_TR.md`'de ayrıca raporlanıyor.

**Karar:** Kazanç küçük ama hem dev'de hem doğrulamada üç bütçede de aynı yönde. Aday olarak tutuldu.

## 5. Doğrulama seçimi (ön kayıtlı kural: val 12k birincil en yüksek)

| Yapılandırma | val 8k | **val 12k** | val 24k | val MRR | p95 |
|---|---|---|---|---|---|
| A0 (ürün) | 0,475 | 0,550 | 0,550 | 0,28 | 0,28 s |
| BM25 | 0,500 | 0,558 | 0,617 | 0,38 | 0,12 s |
| RRF L120 | 0,533 | 0,583 | 0,617 | 0,47 | 0,32 s |
| RRF L40 | 0,508 | 0,533 | 0,533 | 0,47 | 0,38 s |
| A2 | 0,492 | 0,600 | 0,600 | 0,26 | 0,26 s |
| AD_rrf | 0,533 | 0,625 | 0,617 | 0,48 | 0,72 s |
| **rrfrw L120 → H** | 0,558 | **0,650** | 0,700 | 0,37 | LLM çağrısı hariç 0,25 s |

**Seçilen final aday H = `Prrfrw_L120_K20`.** Doğrulamada A0'a göre +0,100, RRF'ye göre +0,067.

## 6. Sonuç

- **Kalite kapısı (12k ≥ 0,75) doğrulamada da karşılanmıyor** (en iyi 0,650). Held-out sonucunun da kapının altında kalması bekleniyor. [HİPOTEZ]
- Belirleyici iyileştirmeler (paketleme genişliği, kök kırpma, tanımlayıcı eşleşmesi, pencere füzyonu) dev'den doğrulamaya taşınmadı veya etkisizdi.
- Tek tutarlı kazanç, bir LLM çağrısına mal olan sorgu genişletmesinden geldi ve küçük (+0,01 … +0,08).
- Ön kayıtlı üç döngü sınırı kullanıldı. Yeniden sıralama (reranking) için yerel bir cross-encoder modeli yok; indirme onay gerektirir. Denenmedi.
