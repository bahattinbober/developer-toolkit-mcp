# Sabah Özeti — Developer Intelligence Toolkit, Stage 35–36

Tarih: 2026-12-28. Ayrıntılı rapor: `FINAL_STAGE35_36_HANDOVER_TR.md`.

## Karar

**B: belgelenmiş sınırlamalarla bir public sürüm adayı (v1.1.0rc1).** Yayın için tek engel, lisansı sizin seçmeniz. Push, merge, tag ve yayın yapılmadı.

## Gece tamamlananlar

- **Regex-grep duyarlılık çalıştırması.** 4B, N30 ve P30, 60 çalıştırma; hepsi tamamlandı, hata ve zaman aşımı yok. Analiz edildi ve sonuçlar şu belgelere işlendi:
  - `FINAL_STAGE35_36_HANDOVER_TR.md` §14a
  - `STAGE35_BASELINE_FAIRNESS_TR.md` §4a
  - `STAGE35_FINAL_VALIDATION_TR.md` §2a
  - `README.md`, `docs/BENCHMARKS.md`, `RELEASE_NOTES.md`, `OWNER_TECHNICAL_GUIDE_TR.md`
- **Son kontroller.**
  - `uv run python -m pytest -q`: **1 667 geçti, 0 başarısız.**
  - ruff temiz.
  - MCP doğrulaması **72/72** (`benchmarks/results/stage35/mcp-validation-final-20261228.json`).
- **Raporlar.** Commit edildi ve Masaüstüne kopyalandı.
- **Kaynaklar.** Ollama modelleri bellekten boşaltıldı; projeye ait süreç kalmadı.

## Önemli sonuçlar (yeni dondurulmuş set: httpx, Starlette, Click; 30 görev)

| Model / koşul | İddia kapsamı | Uydurma | Medyan token | Toplam token |
|---|---|---|---|---|
| 4B N30 (native, ön kayıtlı) | 0,842 | 0,37 | 39 670 | 2,31 M |
| 4B P30 (toolkit, ön kayıtlı) | 0,825 | 0,33 | 6 339 | 1,26 M |
| 4B N30, regex grep (duyarlılık) | 0,867 | 0,37 | 61 857 | 2,71 M |
| 4B P30, regex grep (duyarlılık) | 0,850 | 0,27 | 6 758 | 1,32 M |
| 8B N30 (ön kayıtlı, düşünme kapalı) | 0,267 | — | — | — |
| 8B P30 (ön kayıtlı, düşünme kapalı) | 0,283 | — | — | — |
| 8B N30 / P30, düşünme açık (keşif) | 0,425 / 0,433 | 0,77 / 0,87 | — | — |

### Token tasarrufu, model bazında

- **qwen3.5:4b.**
  - Ön kayıtlı çalıştırma: medyan −%84, toplam −%45.
  - Duyarlılık çalıştırması: medyan −%89, toplam −%51.
  - Stage 33 held-out: medyan −%84.
  - Tasarruf her görevde değil. Araç, ön kayıtlı çalıştırmada 11/30, duyarlılık çalıştırmasında 6/30 görevde daha pahalıya geldi.
- **qwen3:8b.** Ölçülemedi. Model görevlerin yaklaşık üçte ikisinde hiç araç çağırmadı.
- İşlenen token azalması API maliyeti veya hız tasarrufu anlamına gelmez.

### Cevap kalitesi

- 4B'de P − N iddia kapsamı farkı −0,017 (%95 GA −0,10 … +0,07); iki çalıştırmada da aynı.
- Kör `qwen3:4b` hakemine göre desteklenen cevap oranı N30'da 0,942, P30'da 0,925.
- Stage 33'teki doğruluk artışı (0,631 → 0,775) yeni sette tekrarlanmadı.

### Regex-grep duyarlılığı

- Native `grep` varsayılan olarak literal arıyordu; 4B'nin grep çağrılarının %56'sı bu yüzden boş döndü.
- Kusur giderilince native taban biraz iyileşti, ama doğruluk farkı aynı kaldı ve token farkı büyüdü.
- Kusur toolkit lehine bir yanlılık yaratmamış.
- Raporlarda temkinli olan ön kayıtlı rakamlar kullanıldı.

## Olumsuz bulgular ve sınırlamalar

- Ön kayıtlı eşdeğersizlik ölçütü sağlanmadı.
- 8B'ye genellenmedi.
- Retrieval 0,75 hedefine ulaşmadı: 12k bütçede RRF 0,509, semantik 0,571, fark anlamlı değil.
- RRF yeni sette semantik aramadan iyi değil.
- Kuyruk görevlerinde 260 bin tokeni aşan çalıştırmalar var.
- Görevleri ve etiketleri bir LLM yazdı; insan incelemesi yapılmadı.
- Yalnızca Python destekleniyor.
- Claude Code'da tasarruf gösterilemedi (önceki ölçüm).

## Kalan teknik sorunlar

- Modül sabitleri indekslenmiyor.
- İndeks elle yenileniyor.
- Sözcüksel geri düşüş zayıf.
- Ollama adresi sabit.
- Eşzamanlı araç çağrıları olay döngüsünü bloke ediyor.
- CI iş akışı GitHub'da hiç çalışmadı.
- Ağdan temiz kurulum ve macOS denenmedi.

## Kararınızı bekleyenler

1. **Lisans.** Öneri: **Apache-2.0**. Açık bir patent hükmü içerir. MIT de uygun bir seçenek. Bağımlılıklar (`mcp` MIT, `numpy` BSD) ikisiyle de uyumlu.
2. **İnsan incelemesi.** `STAGE35_HUMAN_REVIEW_PACKET.md` puanlanmayı bekliyor; yaklaşık 2–3 saat.
3. **Yayın.** Push, PR, tag ve sürüm sizin onayınızla yapılacak.

## Önerilen sürüm

**v1.1.0rc1.** `pyproject.toml` bu sürüme ayarlandı; etiket konmadı.

## GitHub yayın adımları (çalıştırılmadı)

```bash
cd ~/AI/developer-toolkit-mcp
# 1) LICENSE dosyasını ekleyin (ör. Apache-2.0), pyproject.toml'a license = "Apache-2.0" yazın, README'deki lisans satırını güncelleyin, commit edin
git switch release/stage35-productization
git push -u origin release/stage35-productization
gh pr create --base main --head release/stage35-productization \
  --title "v1.1.0rc1: production RRF, packaging, security fixes, docs" --body-file RELEASE_NOTES.md
# 2) CI yeşil olunca PR'ı GitHub'da merge edin, sonra:
git switch main && git pull
git tag -a v1.1.0rc1 -m "v1.1.0rc1"
git push origin v1.1.0rc1
gh release create v1.1.0rc1 --prerelease --title "v1.1.0rc1" --notes-file RELEASE_NOTES.md
```

## Git

Dal `release/stage35-productization`. HEAD için `git log -1` çalıştırın; `OVERNIGHT_COMPLETION_STATUS_TR.md` dosyasında da yazıyor. Bu programda `de1f172..HEAD` arası yaklaşık 26 yerel commit var. Push yapılmadı.

## Toplam süre

Yaklaşık 6 saat [TAHMİN]: 2026-12-27 yaklaşık 21:00 ile 2026-12-28 yaklaşık 03:00 arası (+03). Ajan çalıştırmalarının GPU süresi yaklaşık 3,5 saat, toplam 390 çalıştırma.

## Rapor konumları

**Depoda** (`~/AI/developer-toolkit-mcp/`):
- `FINAL_STAGE35_36_HANDOVER_TR.md`
- `MORNING_SUMMARY_TR.md`
- `OVERNIGHT_COMPLETION_STATUS_TR.md`
- `OWNER_TECHNICAL_GUIDE_TR.md`
- `STAGE35_FINAL_VALIDATION_TR.md`
- `STAGE35_FINAL_QA_TR.md`
- `STAGE35_HUMAN_REVIEW_PACKET.md`
- `STAGE35_BASELINE_FAIRNESS_TR.md`
- `STAGE35_MODEL_GENERALIZATION_TR.md`
- `RELEASE_NOTES.md`
- Diğer `STAGE35_*_TR.md` raporları

**Masaüstünde:** `C:\Users\<user>\Desktop\Developer-Intelligence-Toolkit-Final-Reports\` (yukarıdaki son raporların kopyaları).
