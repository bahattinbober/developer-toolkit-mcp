# Aşama 33.2–33.3 — Rekabetçi temeller (geliştirme seti)

Tarih: 2026-12-27. **[ÖLÇÜLDÜ]**, geliştirme seti (20 görev, 3 depo), tek tekrar. Bu bölüm keşif amaçlıdır; nihai karşılaştırma held-out'ta (`STAGE33_FINAL_BENCHMARK_TR.md`).

Ham veriler:
- `benchmarks/results/stage33/agent-dev-baselines-20261227.jsonl` (140 çalıştırma)
- `agent-dev-H-20261227.jsonl` (20)
- `agent-dev-summary-20261227.json` (puanlar, eşleşik testler)

## 1. Kurulum

Tek bir ajan döngüsü (`benchmarks/stage33_agent.py`), bütün koşullar için aynı kontrollerle:
- `qwen3.5:4b` (Ollama), `think=false`, temperature 0, seed 0;
- `num_ctx` 16 384, en fazla 2 048 çıktı tokenı;
- 10 tur + zorunlu son cevap turu, 300 s;
- araç çıktısı ≤ 12 000 karakter;
- görev başına döndürülen koşul sırası.

| Koşul | Araçlar | Rol |
|---|---|---|
| A | OpenJarvis `file_read` + `shell_exec` | Tarihsel (Aşama 32): esnek kanıt recall'u 0,02; bu programda yeniden çalıştırılmadı |
| **B** | `list_dir`, `glob`, `grep` (regex), `read_file` (satır aralığı) | **Güçlü native temel**: Claude Code / Aider tarzı gezinme |
| C | B + bağlam aracı (BM25) | Sözcüksel bağlam |
| D | B + `repo_map` (AST sembol haritası) | Aider tarzı depo haritası |
| E | B + bağlam aracı (RRF) | Hibrit |
| F | B + bağlam aracı (A0 = ürün varsayılanı) | Mevcut ürün |
| G | B + bağlam aracı (A2) | Pencere indeksi |
| H | B + bağlam aracı (`rrfrw`: RRF + yerel LLM sorgu genişletme) | Optimize aday |
| X | Yalnızca bağlam aracı (A0) | Native araç yok (Aşama 32 senaryosu) |

Bağlam aracının açıklaması bütün koşullarda aynı ve nötr. Kullanımı zorunlu değil.

## 2. Sonuçlar (görev ortalaması, n = 20)

İddia kapsamı = gerekli iddia anahtar kelime gruplarının karşılanma oranı (otomatik vekil). "Tüm iddialar" = görevlerin hepsini karşılayan oranı. Token = harici ajanın prompt + completion tokenları ile araç içi LLM çağrılarının toplamı.

| Koşul | İddia kapsamı | Tüm iddialar | Kanıt (esnek) | Uydurma | Başarısız/taşma | Medyan token | p90 token | Araç çağrısı | Medyan süre |
|---|---|---|---|---|---|---|---|---|---|
| B | 0,717 | 0,55 | 0,637 | 0,15 | 0 | 37 666 | 92 813 | 8,2 | 26,7 s |
| C | 0,829 | 0,55 | 0,512 | 0,10 | 0 | 5 818 | 63 614 | 2,8 | 16,4 s |
| D | 0,713 | 0,45 | **0,692** | 0,20 | 1 | 38 500 | 102 601 | 7,8 | 23,5 s |
| E | 0,825 | 0,50 | 0,533 | 0,10 | 0 | 5 640 | 50 037 | 2,1 | 13,1 s |
| F | 0,675 | 0,40 | 0,454 | 0,15 | 2 | 5 922 | 89 969 | 3,0 | 16,8 s |
| G | 0,662 | 0,35 | 0,404 | 0,05 | 0 | 6 284 | 71 670 | 2,6 | 18,2 s |
| **H** | **0,858** | **0,65** | 0,554 | 0,10 | 0 | 5 925 | **6 422** | 1,1 | 53,2 s* |
| X | 0,646 | 0,30 | 0,458 | 0,15 | 0 | 5 080 | 81 041 | 1,8 | 16,1 s |

\* H dev çalıştırmaları, temel çalıştırmalarla aynı anda GPU'yu paylaştı. Süresi karşılaştırılamaz.

**B'ye göre eşleşik farklar (iddia kapsamı, %95 bootstrap GA, kazanç/kayıp/beraberlik, işaret testi):**

| Koşul | Fark | GA | K/K/B | p | Medyan token oranı |
|---|---|---|---|---|---|
| C | +0,113 | [−0,083, +0,321] | 6/5/9 | 1,00 | 0,15 |
| D | −0,004 | [−0,175, +0,188] | 3/5/12 | 0,73 | 1,02 |
| E | +0,108 | [−0,079, +0,308] | 6/7/7 | 1,00 | 0,15 |
| F | −0,042 | [−0,254, +0,179] | 5/8/7 | 0,58 | 0,16 |
| G | −0,054 | [−0,263, +0,163] | 6/8/6 | 0,79 | 0,17 |
| H | +0,142 | [−0,033, +0,329] | 7/4/9 | 0,55 | 0,16 |
| X | −0,071 | [−0,267, +0,138] | 4/9/7 | 0,27 | 0,13 |

## 3. Gözlemler

1. **B güçlü ama pahalı.** Ajan dosyaları okuyarak gezinirken medyanda yaklaşık 38k, p90'da 93k token tüketiyor. Kanıt dosyalarını en iyi bulan koşullar B ve D; ama cevaptaki iddia kapsamı daha yüksek değil.
2. **Bağlam aracı eklenince ajan neredeyse her zaman onu ilk çağrıyor** (19–21/20) ve gezinmeyi büyük ölçüde bırakıyor. Medyan token %83–85 düşüyor. Bu tasarruf, bağlam aracının araç içi maliyeti dahil hesaplandı.
3. **Bağlam paketinin kalitesi doğruluğu belirliyor.** Ürün varsayılanı A0 (F) ve A2 (G), B'den biraz kötü; RRF (E), BM25 (C) ve H biraz iyi. Hiçbir fark 20 görevde istatistiksel olarak anlamlı değil.
4. **F'nin kuyruğu kötü.** İki görevde bağlam taşması oldu (paket + okumalar ≥ 16k); p90 token 90k. H'de kuyruk yok (p90 6,4k): ajan paketten sonra neredeyse hiç dosya okumadı (1,1 çağrı).
5. **Depo haritası (D) değer katmadı.** Token B ile aynı, doğruluk aynı; kanıt recall'u biraz daha yüksek.
6. **Yalnız bağlam aracı (X) en ucuz ama en zayıf.** Native araçlar olmadan doğrulama imkânı yok.
7. Uydurma vekili (var olmayan yol, tanımlayıcı veya atıf) koşullar arasında 0,05–0,20 aralığında. Fark yok.

## 4. Geçerlilik sınırları

- n = 20, tek tekrar, tek 4B model. GA'lar sıfırı kapsıyor. Bu sonuç bir hipotez üretir, kanıt değildir.
- 16:38'den sonraki OpenJarvis çalıştırmaları, kayan checkout'taki 50 ek dosyayı gördü (`STAGE33_SECURITY_AND_REGRESSION_TR.md` §4). Bu yalnızca distraktör etkisi; etiketli dosyalar aynı.
- Duraklatmadan sonra kalan 35 çalıştırma, yeniden kurulmuş bir önbellekle ve pinli klonda yapıldı.
- İddia kapsamı bir anahtar kelime vekili; doğruluk kanıtı değil. Hakem değerlendirmesi `STAGE33_ANSWER_QUALITY_TR.md`'de.
- Yerleşik ripgrep/ctags/Aider kurulu değil (kurulum onay gerektirir). B, bunların işlevsel karşılıklarını (regex grep, glob, satır aralıklı okuma) sağlıyor; D Aider'ın depo haritası fikrini temsil ediyor.
