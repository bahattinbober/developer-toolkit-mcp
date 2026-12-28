# Stage 37 — Başlangıç Denetimi

Tarih: 2026-12-28, 12:37 (+03).

**Etiketler**

| Etiket | Anlamı |
|---|---|
| DOĞRULANDI | Ham veriden yeniden hesaplandı |
| ÖLÇÜLDÜ | Bu aşamada çalıştırıldı |
| RAPORLANDI | Yalnızca önceki raporda var |

## 1. Depo durumu (başlangıç)

| | |
|---|---|
| Dal | `release/stage35-productization`, HEAD `5cb68ab`, çalışma dizini temiz |
| Remote | **Yok** (`git remote -v` boş). Hiçbir uzak depo varsayılmadı. |
| Sürüm | `pyproject.toml` 1.1.0rc1. Etiket yok, yayınlanmamış. |
| Lisans | **Yok.** `LICENSE` ve `NOTICE` yok, kaynak dosyalarda telif hakkı başlığı yok. |
| Commit yazarı | Tek kişi, 120 commit |
| Yeni dal | Stage 37 çalışması için `release/stage37-gate`, `5cb68ab`'den açıldı. Stage 35 dalı korunuyor. |

## 2. Bildirilen bulguların ham veriyle doğrulanması

| İddia | Ham veri | Sonuç |
|---|---|---|
| 390 Stage 35 ajan çalıştırması | explore 120 + confirm 150 + 8B think 60 + sensitivity 60 = 390, hepsi `completed` | DOĞRULANDI |
| 4B medyan token −%84 | `agent-confirm-20261227.jsonl`: 39 670 → 6 339,5 (−%84,0) | DOĞRULANDI |
| 4B toplam token −%45 | 2 314 519 → 1 261 599 (−%45,5) | DOĞRULANDI |
| 11/30 görevde araç daha pahalı | Aynı dosya | DOĞRULANDI |
| Duyarlılık: medyan −%89, toplam −%51, 6/30 | `agent-sensitivity-regexgrep-20261228.jsonl`: 61 857 → 6 758 (−%89,1); 2 706 804 → 1 323 923 (−%51,1); 6/30 | DOĞRULANDI |
| İddia kapsamı N30 0,842 / P30 0,825; duyarlılıkta 0,867 / 0,850 | Özet JSON dosyaları | DOĞRULANDI |
| Stage 33: B 36 122 / E 5 937 medyan; iddia kapsamı 0,631 / 0,775; GA +0,04 … +0,27 | `agent-holdout-summary-20261227.json`: medyan 36 122,5 / 5 937 (−%83,6); GA [0,036, 0,267] | DOĞRULANDI |
| Çevrimdışı 12k recall | `offline-holdout-final`: RRF 0,5722, A0 0,5056, BM25 0,4583, H 0,5639. `offline-confirm`: RRF 0,5089, A0 0,5706, BM25 0,4344, H 0,5894. | DOĞRULANDI |
| Claude Code | Medyan girdi tokenı oranı 1,265; toolkit 1/15 çalıştırmada kullanıldı | DOĞRULANDI |
| 1 667 test, MCP 72/72, güvenilirlik 11/11 | Yeniden çalıştırıldı: 1 673 test geçti (6 yeni CLI testi dahil); MCP 72/72. Güvenilirlik senaryoları yeniden çalıştırılmadı. | ÖLÇÜLDÜ / RAPORLANDI |
| 8B'de fayda yok | Ön kayıtlı hücrelerde iddia kapsamı 0,27–0,28; görevlerin çoğu araçsız | DOĞRULANDI |

## 3. Bulunan tutarsızlıklar (düzeltildi)

1. **README "regex grep" diyordu.** Stage 33 ve Stage 35 native tabanının `grep` aracı varsayılan olarak literal arıyordu. Düzeltildi.
2. **README "Sonnet 5.5" diyordu.** Artifact'ta yalnızca `sonnet` takma adı kayıtlı; model sürümü kayıtlı değil. Düzeltildi.
3. **Stage 33 için "about 83 %".** Ham değer %83,6, yani yuvarlanınca %84. Ayrıca toplam azalma (ortalama 40 977 → 20 614, −%50) hiç raporlanmamıştı. Eklendi.
4. **README "4–8B için" diyordu.** 8B'de fayda gösterilmedi. Düzeltildi.
5. **Duyarlılık çalıştırması** belgelerde bağımsız bir doğrulama gibi okunabiliyordu. Aynı 30 görevle ve sonuçlar bilindikten sonra yapıldığı açıkça yazıldı.
6. **`docs/RETRIEVAL.md`** "RRF üç sette de daha iyi" diyordu; Stage 35 sütunu yoktu. Eklendi.
7. **Stage 33 özet dosyasında F koşulunun uydurma oranı** hâlâ 0,133. Stage 35 denetiminde 0,10 olarak düzeltilmişti ve belgelerde düzeltilmiş değer kullanılıyor. Özet dosyası tarihsel kayıt olarak değiştirilmedi.

## 4. Metodolojik sınırlamalar (değişmedi, açıkça yazıldı)

- Tek bir 4B model.
- Görevleri ve etiketleri LLM'ler yazdı.
- Doğruluk anahtar kelime vekiliyle ölçüldü; ek olarak küçük bir LLM hakem kullanıldı.
- İnsan incelemesi bekliyor.
- Stage 33 taban çizgisinin `grep` kusuru yeniden ölçülmedi.
