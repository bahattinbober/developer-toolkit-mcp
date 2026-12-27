# Developer Intelligence Toolkit — Aşama 35–36 Devir Raporu

Tarih: 2026-12-28. Dal `release/stage35-productization` (yerel; push, merge veya tag yapılmadı). Sürüm **1.1.0rc1** (etiketlenmedi).

Bu rapor terminal oturumunu izlememiş bir teknik değerlendirici için yazıldı. Her sayının kaynağı belirtilmiştir.

**Etiketler**

| Etiket | Anlamı |
|---|---|
| **ÖLÇÜLDÜ** | Bu programda çalıştırıldı |
| **DOĞRULANDI** | Ham veriden yeniden hesaplandı veya yeniden üretildi |
| **RAPORLANDI** | Yalnızca önceki raporda var |
| **TAHMİN** | Ölçülmedi, tahmin |
| **HİPOTEZ** | Sınanmamış yorum |
| **DOĞRULANMADI** | Denenmedi |

---

## 1. Yönetici özeti

Proje, Python depoları için yerel çalışan bir MCP kod bağlamı sunucusudur. Bu programda yapılanlar:
- RRF sıralaması üretime alındı ve varsayılan yapıldı.
- Güvenlik açıkları düzeltildi; biri yüksek önemliydi ve bağımsız incelemede bulundu.
- Proje kurulabilir bir pakete dönüştürüldü.
- İngilizce dokümantasyon ve bir demo yazıldı.
- Yeni, dondurulmuş ve ön kayıtlı bir değerlendirme seti üzerinde ürün iddiası sınandı.

**Ana bulgular**

| Bulgu | Ayrıntı | Etiket |
|---|---|---|
| Token azalması iki ayrı değerlendirmede tekrarlandı | `qwen3.5:4b` ajanında tipik görevin (medyan) işlenen tokenı **%84** azaldı. Yeni sette toplam token **%45** azaldı. Ancak 30 görevin 11'inde araç daha pahalıya geldi. | ÖLÇÜLDÜ |
| Doğruluk artışı yeni sette tekrarlanmadı | Stage 33'te +0,14 iddia kapsamı vardı. Yeni sette fark −0,02 (GA −0,10 … +0,07). Ön kayıtlı eşdeğersizlik ölçütü sağlanmadı. | ÖLÇÜLDÜ |
| 8B modele genellenemedi | `qwen3:8b` görevlerin yaklaşık üçte ikisinde hiç araç çağırmadı. | ÖLÇÜLDÜ |
| 0,75 retrieval hedefi tutmadı | Yeni sette RRF 0,509, semantik 0,571 (fark anlamlı değil). | ÖLÇÜLDÜ |
| Taban çizgisi kusuru bulundu ve sonucu değiştirmedi | Native `grep` varsayılan olarak literal arıyordu; 4B'nin grep çağrılarının yarısından fazlası boş döndü. Regex varsayılanlı duyarlılık çalıştırmasında doğruluk farkı aynı kaldı (−0,017), token azalması büyüdü (medyan −%89, toplam −%51) (§14a). | ÖLÇÜLDÜ |

**Karar: B.** Belgelenmiş sınırlamalarla bir public sürüm adayı (RC). Bir engel var: **lisans yok**. Sahibin bir lisans seçmesi gerekiyor.

## 2. Başlangıç durumu

- **Dal:** `optimization/phase-33-product-validation` @ `de1f172`. Dal geçmişi doğrusal: `main` → `release/v1.0-completion` → `optimization/phase-31` → bu dal.
- **Sürüm:** 1.0.0rc1, `package = false`. Ürün varsayılanı A0 (yalnızca semantik).
- **Testler:** 1 620 [RAPORLANDI]; MCP 80/80.
- **Denetim (`STAGE35_INITIAL_AUDIT_TR.md`):** Stage 33 sayılarının hepsi ham veriden yeniden hesaplandı [DOĞRULANDI]. Tek bir fark çıktı: F koşulunun uydurma oranı 0,13 değil 0,10. Sebebi, atıf kontrolünün `PYTHONHASHSEED`'e bağlı olmasıydı; düzeltildi (`2f6fdd9`).

## 3. Son durum

| | |
|---|---|
| Dal | `release/stage35-productization` (`de1f172`'den açıldı) |
| HEAD | Son commit; `git log -1` ile görülebilir. Bu raporun commit'i HEAD'dir. |
| Commit sayısı | Bu programda yaklaşık 25 yerel commit |
| Çalışma dizini | Temiz |
| Testler | **1 667 geçti** (bu sayıya 1 yeni harness testi dahil); ruff temiz; MCP doğrulaması 72/72 |
| Ollama | Modeller bellekten boşaltıldı; çalışan proje süreci yok (son kontrol §37) |

## 4. Git geçmişi (bu program, kronolojik)

| Commit | İçerik |
|---|---|
| `d7d4046` | Üretim RRF, varsayılan `rrf`, sözcüksel geri düşüş |
| `2f6fdd9` | Stage 35 harness, yeni korpuslar, belirlenimci atıf kontrolü |
| `3cd169d`, `9c044ff` | Yeni set dondurma, ön kayıt, denetim, hash testi |
| `90b6b8f` | `docs/`, demo, güvenilirlik senaryoları |
| `d1985fb` | Çevrimdışı doğrulayıcı retrieval; entegrasyon raporu; CI, CONTRIBUTING, SECURITY, sahip rehberi |
| `49cd614` | Kararsız test düzeltmesi |
| `6b75bda` | Paketleme (hatchling, giriş noktası) |
| `74e240d` | Sorgu anında Ollama kaybında geri düşüş hatası düzeltmesi |
| `7079e27` | Güvenlik düzeltmeleri (yüksek: başlatıcı çalışma dizininden modül içe aktarıyordu) |
| `2a08f57`, `1d5b992` | Doğrulayıcı ajan çalıştırmaları, hakem, 8B düşünme çalıştırması, raporlar |
| `e749090`, `d132980` | Son doğrulama raporu, README ve dokümantasyon güncellemeleri, 1.1.0rc1 |
| `8fd7abe` ve sonrası | `grep` duyarlılık çalıştırması ve analizi, sabah özeti, gece kapanış durumu, bu rapor |

Tam liste: `git log --oneline de1f172..HEAD`.

## 5. Tamamlanan aşamalar

| Aşama | Durum | Belge |
|---|---|---|
| Denetim | Tamam | `STAGE35_INITIAL_AUDIT_TR.md` |
| Kalıcı durum | Tamam | `STAGE35_PROGRESS_TR.md`, `STAGE35_RESUME_TR.md`, `benchmarks/results/stage35/checkpoint.json`, `execution-manifest.json` |
| 35.0 Üretim RRF | Tamam | `STAGE35_PRODUCTION_INTEGRATION_TR.md` |
| 35.1 Taban çizgisi adilliği | Tamam (sonradan bir duyarlılık analizi eklendi) | `STAGE35_BASELINE_FAIRNESS_TR.md` |
| 35.2 Model genellemesi | Tamam (olumsuz sonuç) | `STAGE35_MODEL_GENERALIZATION_TR.md` |
| 35.3 Bağımsız değerlendirme | Tamam (insan incelemesi bekliyor) | `STAGE35_EVALUATION_PROTOCOL_TR.md`, `STAGE35_ANSWER_QUALITY_TR.md`, `STAGE35_HUMAN_REVIEW_PACKET.md`, `STAGE35_FINAL_VALIDATION_TR.md` |
| 35.4 Kullanılabilirlik | Tamam | `STAGE35_USER_EXPERIENCE_TR.md` |
| 35.5 Dokümantasyon ve demo | Tamam | `README.md`, `docs/*.md` (7 dosya), `scripts/demo.py`, `OWNER_TECHNICAL_GUIDE_TR.md` |
| 35.6 Kalite ve güvenlik | Tamam | `STAGE35_FINAL_QA_TR.md` |
| 36.0 Sürüm hazırlığı | Tamam; lisans kararı sahipte | `CHANGELOG.md`, `RELEASE_NOTES.md`, `CONTRIBUTING.md`, `SECURITY.md`, `.github/` |

## 6. Eksik veya engellenmiş işler

1. **Lisans.** Depoda lisans dosyası yok. Lisans seçimi hukuki bir karar olduğu için yapılmadı. Öneri §28'de.
2. **İnsan incelemesi.** Paket hazır (12 görev, kör), puanlanmadı. Bu sahibin görevi.
3. **CI.** İş akışı yazıldı, ama GitHub'da hiç çalıştırılmadı [DOĞRULANMADI]. Adımlar yerelde tek tek çalıştırıldı.
4. **Ağdan temiz kurulum** (boş uv önbelleğiyle) denenmedi [DOĞRULANMADI].
5. **macOS ve yerel Linux** denenmedi. Yerel Windows desteklenmiyor.
6. **Bağımlılık güvenlik taraması** çevrimdışı ortam nedeniyle yapılmadı [DOĞRULANMADI].

## 7. Üretim mimarisi değişiklikleri

- **`retrieval/semantic_engine.py`:** `RRFConfig`, snapshot başına tembel kurulan BM25, `rrf_search`, `select_candidates(ranking=...)`.
- **`semantic_service.py`:** `context(method="rrf" | "semantic" | "lexical")`. Geri düşüş hem indeks kurulumunda hem sorgu anında çalışıyor; geri düşüş gerekçesinde yollar maskeleniyor.
- **`server.py`:** `method` enum ve araç açıklaması.
- **`context/engine.py`:** `ranking` parametresi. Sembolik bağ olan veya hariç tutulan `src`, artık hata yerine `dependency_status: source_root_unsupported` döndürüyor.
- **`security/secure_open.read_workspace_bytes`:** Yarışsız ve sınırlı okuma. `analyze_project` (64 MiB toplam sınır) ve bağımlılık grafiği bunu kullanıyor.
- **`retrieval/embedding.py`:** Yanıt boyutu sınırı.
- **`scripts/run_mcp.sh`:** `-P` ve `PYTHONSAFEPATH=1`.
- **`pyproject.toml`:** hatchling ile paketleme, `developer-toolkit-mcp` giriş noktası.

## 8. RRF entegrasyonu

| Kalem | Değer | Etiket |
|---|---|---|
| Formül | Σ 1/(60 + sıra); semantik ve BM25 için her biri ilk 500 sonuç; belirlenimci eşitlik çözümü; ek model çağrısı yok | |
| Benchmark RRF ile eşdeğerlik | 20/20 dev görevinde sıralama ve paket aynı (`benchmarks/results/stage35/rrf-equivalence-dev.json`) | ÖLÇÜLDÜ |
| Gecikme (OpenJarvis, 6 198 sembol) | `rrf` 1,6–1,7 s, `semantic` 1,5–1,9 s, `lexical` 4,3–4,6 s; sıcak indeks kurulumu 8,2 s; en fazla 516 MiB | ÖLÇÜLDÜ |
| Testler | `tests/test_rrf_context.py`: 20 test | |
| Geri dönüş | `method="semantic"` eski davranışı aynen veriyor | |
| Karar | RRF varsayılan kaldı: dört setin üçünde daha iyi; yeni sette 12k'da semantik 0,571, RRF 0,509 (GA −0,156 … +0,027); daha iyi MRR | |

## 9. Deneysel H stratejisi

Ürüne alınmadı; `benchmarks/` içinde deneysel bir yapılandırma olarak kaldı. Gerekçeler:
- her sorguda bir üretim modeli çağrısı gerekiyor;
- ajan modeliyle VRAM için yarışıyor;
- kazancı tutarsız. Stage 33 held-out 12k'da 0,564 (RRF 0,572), yeni sette 0,589 (RRF 0,509; tek bütçede anlamlı).

Gelecekte, açıkça etkinleştirilen bir seçenek olarak yeni bir setle sınanmaya değer.

## 10. Native taban çizgisi adilliği

- **Yeni taban N:** Stage 33 araçlarına `find_definition`, bağlam budama (pencerenin %75'i) ve 10/30 tur bütçesi eklendi.
- **Tur ablasyonu (4B):**

| Set | 10 tur | 30 tur |
|---|---|---|
| Keşif (Stage 33 dev + val) | İddia kapsamı 0,667, medyan token 35 bin | 0,761, 65 bin |
| Yeni set | 0,833, 31 bin | 0,842, 40 bin |

Daha fazla tur, native tabanın token maliyetini artırıyor; token farkını kapatmıyor. Kaynaklar: `agent-explore-4b-summary.json`, `agent-confirm-summary-4b.json`.

### 10a. Sonradan bulunan kusur: literal `grep`

Native `grep` aracı varsayılan olarak literal arama yapıyordu. Modelin `a|b` desenleri regex işareti olmadan gönderildi ve her seferinde "(no matches)" döndü:
- yeni sette 219 grep çağrısının 123'ü,
- Stage 33 held-out'ta 239 çağrının 121'i.

Bu kusur Stage 33 ve Stage 35'teki native tabanı zayıflatmış olabilir. Ön kayıtlı sonuçlar değiştirilmedi. Regex varsayılanıyla yapılan duyarlılık çalıştırmasının sonucu §14a'da.

## 11. Tur bütçesi ablasyonu

§10'daki tablo. Ayrıca zorunlu son tur sayıları:

| Hücre | Zorunlu son tur |
|---|---|
| N10 | 13/30 |
| N30 | 6/30 |
| P30 | 3/30 |

## 12. Model genellemesi

| Model | Ayar | Araçsız cevap | İddia kapsamı | Uydurma |
|---|---|---|---|---|
| `qwen3:8b` | Ön kayıtlı, düşünme kapalı | N 21/30, P 20/30 | 0,267 / 0,283 | |
| `qwen3:8b` | Düşünme açık (keşif) | N 17/30, P 15/30 | 0,425 / 0,433 | 0,77 / 0,87 |

Bu harness ve sistem promptuyla toolkit'in 8B'deki faydası ölçülemedi. Kaynak `STAGE35_MODEL_GENERALIZATION_TR.md` [ÖLÇÜLDÜ].

## 13. Yeni değerlendirme seti

| | |
|---|---|
| Dosya | `benchmarks/grounded_tasks_stage35_eval.json`, sha256 `ecb33bf8fc74c6ee3574f8eb1128b31c1bb44ac38e40bfa0fb43f30de608f6ad` |
| Hacim | 30 görev: 3 depo × 10 kategori; `insufficient_evidence` kategorisi dahil |
| Bileşim | 7 kolay, 13 orta, 10 zor; 29 görevde birden çok kanıt bölgesi, 15'inde birden çok dosya |
| Korpuslar | httpx 0.29.0, Starlette 1.10.0, Click 8.5.1 wheel içerikleri; `~/AI/corpora/` altında yerel git commit'leri (`benchmarks/stage33_tasks.py:REPOS`) |
| Yazım | Depo başına bir izole LLM yazar ajanı; yedek görevler önceden belirlenmiş bir kuralla çıkarıldı |
| Koruma | Önceki setlerle örtüşme yok; dondurulmuş (`tests/test_stage35_dataset.py`) |

Sınırlamalar:
- issue'lardan türetilmiş görev yok;
- etiketleri insan doğrulamadı;
- kütüphaneler iyi bilinen kütüphaneler, model önceden tanıyor olabilir.

## 14. Token tüketimi karşılaştırması [ÖLÇÜLDÜ]

| | Stage 33 held-out, 10 tur (B → E) | Stage 35, 30 tur (N → P) |
|---|---|---|
| Medyan | 36 122 → 5 937 (−%84) | 39 670 → 6 339 (−%84) |
| Toplam | — | 2,31 M → 1,26 M (−%45) |
| Görev başına oranların medyanı | — | 0,66 |
| P'nin daha pahalı olduğu görev | — | 11/30 |

İşlenen token, her turda yeniden işlenen prompt tokenları dahil toplamdır. API maliyeti değildir.

### 14a. Duyarlılık: regex `grep`

Kaynak: `benchmarks/results/stage35/agent-sensitivity-regexgrep-20261228.jsonl` ve `agent-sensitivity-regexgrep-summary.json`. Kurulum: `--regex-grep`, 4B, N30 ve P30, yeni set; 60 çalıştırma, hepsi tamamlandı [ÖLÇÜLDÜ].

| | N30, regex grep | P30, regex grep |
|---|---|---|
| İddia kapsamı | 0,867 | 0,850 |
| Tüm iddialar | 0,633 | 0,533 |
| Esnek kanıt | 0,548 | 0,480 |
| Uydurma | 0,37 | 0,27 |
| Medyan token | 61 857 | 6 758 |
| Ortalama token | 90 227 | 44 131 |
| p90 token | 228 723 | 262 142 |
| Medyan süre | 20,2 s | 11,4 s |

- **Kusur giderildi.** Boş dönen grep çağrısı 115 çağrıda 14'e indi (önce 219 çağrıda 123'tü). Native tabanın iddia kapsamı 0,842'den 0,867'ye çıktı. Token maliyeti de arttı.
- **P30 − N30 farkları:**
  - İddia kapsamı −0,017 (GA −0,100 … +0,067). Ön kayıtlı sonuçla aynı.
  - Uydurma −0,10 (GA −0,30 … +0,10).
  - Toplam token −46 096 (GA −69 501 … −24 299).
  - Süre −8,6 s (GA −13,8 … −3,3).
- **Token oranları:**
  - medyanlar −%89;
  - toplamlar −%51;
  - görev başına oranların medyanı 0,42;
  - P'nin daha pahalı olduğu görev 6/30.
- **Sonuç.** Literal `grep` kusuru toolkit lehine bir yanlılık yaratmamış. Native taban güçlendirilince doğruluk farkı aynı kaldı ve token azalması büyüdü. Ürün iddiası daha temkinli olan ön kayıtlı rakamlarla yazıldı: medyan −%84, toplam −%45.

## 15. Cevap kalitesi [ÖLÇÜLDÜ]

| | 4B N30 | 4B P30 |
|---|---|---|
| İddia kapsamı | 0,842 | 0,825 |
| Tüm iddialar | 0,500 | 0,467 |
| Hakem (`qwen3:4b`, kör): desteklenen | 0,942 | 0,925 |

Hakeme göre fark −0,017 (GA −0,075 … +0,042). Stage 33'te ise B/E için iddia kapsamı 0,631'den 0,775'e çıkmıştı. Kaynak: `STAGE35_ANSWER_QUALITY_TR.md`.

## 16. Halüsinasyon ve kanıt

| | N30 | P30 |
|---|---|---|
| Uydurma vekili | 0,37 | 0,33 |
| Katı kanıt | 0,21 | 0,19 |
| Esnek kanıt | 0,53 | 0,48 |

Toolkit uydurmayı artırmadı. Azalttığı da gösterilemedi. 8B'de düşünme modu uydurmayı 0,77–0,87'ye çıkardı.

## 17. Gecikme ve kaynaklar

| Kalem | Değer | Etiket |
|---|---|---|
| Model süresi, P30 − N30 | −5,9 s (GA −11,5 … −0,3); medyan 13,3 s'ye karşı 16,2 s | ÖLÇÜLDÜ |
| `qwen3:8b` @16k bağlam | 7,84 GB toplam, 7,23 GB VRAM; 47 tok/s (düşünme modunda yaklaşık 26 tok/s) | ÖLÇÜLDÜ |
| `qwen3.5:4b` | 3,5 GB VRAM | ÖLÇÜLDÜ |
| Kurulum | Soğuk 6–7 dk, sıcak 8 s (OpenJarvis); sıcak süre yeniden ölçüldü | RAPORLANDI / ÖLÇÜLDÜ |

## 18. İstatistiksel sınırlamalar

- n = 30 görev; tekrarlar belirlenimci ve ayrı örnek sayılmadı.
- Birincil metrik anahtar kelime vekili; ikincil olarak küçük bir LLM hakem kullanıldı.
- Doğrulayıcı sonuç tek bir model için.
- Çoklu karşılaştırma düzeltmesi yapılmadı; ikincil sonuçlar betimseldir.
- Yeni set bir kez kullanıldı; artık "ifşa edilmiş" sayılır. Varsayılanı koruma kararı ve iki sapma bu setin sonuçlarını gördükten sonra verildi.
- Görevleri ve etiketleri aynı yapay zekâ sistemi yazdı; bağımsız insan yok.

## 19. Güvenlik bulguları

Bağımsız inceleme salt okunur bir ajanla yapıldı. Ayrıntı: `STAGE35_FINAL_QA_TR.md`.

| Önem | Bulgu | Durum | Etiket |
|---|---|---|---|
| Yüksek | Başlatıcı çalışma dizininden modül içe aktarıyordu; depoda bir `json.py` olsa çalışırdı | Yeniden üretildi, düzeltildi, test eklendi | DOĞRULANDI |
| Düşük | `src` sembolik bağı hizmeti kesiyordu | Düzeltildi | |
| Düşük | Kontrol-sonra-açma yarışı (`analyze_project` ve bağımlılık grafiği) | Düzeltildi | |
| Düşük | `analyze_project` toplam okuma sınırı | Eklendi | |
| Bilgi | Embedding yanıt sınırı | Eklendi | |
| Bilgi | Geri düşüşte mutlak yollar | Maskelendi | |
| Bilgi | Dört addan oluşan hassas dosya listesi, hard link'ler, araç çıktısındaki çalışma alanı yolu, eşzamanlı araçlar | Belgelendi | |

Ayrıca Stage 35 güvenilirlik senaryoları, sorgu anında Ollama kaybında geri düşüşün çalışmadığını ortaya çıkardı; düzeltildi.

## 20. Testler [ÖLÇÜLDÜ]

- `uv run python -m pytest -q`: **1 667 geçti**, 0 başarısız (gece son çalıştırma).
- Son MCP doğrulaması: 72/72 (`benchmarks/results/stage35/mcp-validation-final-20261228.json`).
- `uv run ruff check src tests benchmarks scripts`: temiz.
- `scripts/validate_mcp_tools.py`: 72/72 (`benchmarks/results/stage35/mcp-validation-20261228.json`).
- Güvenilirlik senaryoları: 11/11.
- Altı farklı hash tohumuyla tam test paketi temiz.
- Kararsız test: 60 hedefli tekrarda yeniden üretilemedi. Olası zombi süreç yarışı testte düzeltildi [kök neden DOĞRULANMADI].

## 21. Kurulum doğrulaması [ÖLÇÜLDÜ]

| Senaryo | Sonuç |
|---|---|
| Temiz klon + `uv sync --frozen` | Doğrulama 72/72 |
| Boş `HOME` ile pytest | 1 648 geçti, 5 atlandı |
| `uv build` → wheel'i yeni bir venv'e çevrimdışı kurma | `developer-toolkit-mcp` 12 aracı sundu, gerçek yanıt verdi |
| Paket boyutu | Wheel 81 KB (yalnızca paket), sdist 206 KB |

## 22. MCP entegrasyonu

- stdio protokolü `2025-11-25`; 12 araç; temiz kapanış.
- Bütün araçlar `structured_output=False`.
- Claude Code yapılandırma örnekleri README'de. Claude Code ile bu programda yeni bir ölçüm yapılmadı; önceki sonuç "tasarruf yok" [RAPORLANDI].

## 23. Dokümantasyon ve demo

- **İngilizce:** `README.md`, `docs/` altında `ARCHITECTURE`, `RETRIEVAL`, `MCP_TOOLS`, `CONFIGURATION`, `BENCHMARKS`, `SECURITY`, `TROUBLESHOOTING`; ayrıca `CHANGELOG`, `RELEASE_NOTES`, `CONTRIBUTING`, `SECURITY`.
- **Demo:** `scripts/demo.py`. Gerçek çıktı `benchmarks/results/stage35/demo-output-20261228.txt` dosyasında. Gösterdikleri:
  - küçük depoda karakter tasarrufu yok;
  - doğru semboller ilk sırada;
  - `MAX_ATTEMPTS` modül sabiti pakete girmiyor;
  - iki kanıt setinden üretilen cevapların ikisinde de deneme sayısı yanlış yorumlanıyor (native cevap "4 retry / 5 attempts" diyor; doğrusu 4 deneme, 3 yeniden deneme).
- **Sahip rehberi:** `OWNER_TECHNICAL_GUIDE_TR.md`. İçinde 27 mülakat sorusu, 5 alıştırma ve 2 dakikalık tanıtım var.

## 24. Olumsuz bulgular (özet)

1. Doğruluk artışı yeni sette tekrarlanmadı; eşdeğersizlik kanıtlanamadı.
2. RRF yeni sette semantik aramadan iyi değil.
3. 8B'ye genellenmedi.
4. 0,75 retrieval hedefi tutmadı.
5. 11/30 görevde toolkit daha pahalı; kuyrukta 277 bin token.
6. Stage 33 ve 35 native taban çizgisinde literal `grep` kusuru vardı. Duyarlılık analizi Stage 35 sonucunu değiştirmedi. Stage 33 için yeniden çalıştırma yapılmadı [DOĞRULANMADI].
7. Sözcüksel geri düşüş zayıf.
8. Claude Code'da tasarruf yok [RAPORLANDI].

## 25. Regresyonlar ve düzeltmeler

- **Stage 33 uydurma vekili:** 0,13 → 0,10 (puanlama hatası düzeltildi).
- **Sorgu anı geri düşüşü** eklendi.
- **Güvenlik düzeltmeleri:** §19.
- **Arayüz değişikliği:** `get_task_context` varsayılan yöntemi `semantic`'ten `rrf`'ye geçti. İki eski test bu bilinçli değişikliğe göre güncellendi; onaylar zayıflatılmadı, yeni testler eklendi.

## 26. Kalan teknik borç

- Yalnızca Python.
- Modül düzeyi sabitler indekslenmiyor.
- Otomatik indeks yenileme yok.
- Sözcüksel geri düşüşte kök ayırma yok.
- Ollama adresi sabit.
- Eşzamanlı araçlar olay döngüsünü bloke ediyor.
- Hassas dosya tespiti dosya adına dayalı.
- `analyze_project` çıktısında mutlak yol var.
- Benchmark kodu büyük. `benchmarks/results` 36 MB; en büyük dosya 4,9 MB.

## 27. Bilinen ürün sınırlamaları

README "Limitations" bölümüyle aynı: Python, manuel yenileme, Linux/WSL2, LLM yazımı etiketler, iki model, altı depo.

## 28. Önerilen konumlandırma ve lisans

**Konumlandırma:**

> A local-first MCP code intelligence server that helps resource-constrained local language models retrieve relevant Python repository context efficiently.

En güçlü kanıt, 4B sınıfı yerel modeller ve büyük Python depoları için.

**Lisans önerisi:** MIT veya Apache-2.0.
- Apache-2.0 açık bir patent hükmü içerir.
- Bağımlılıklar (`mcp` MIT, `numpy` BSD) ikisiyle de uyumlu.
- **Karar sahibindir.**

## 29. Sürüm hazırlık kararı

| Kategori | Kanıt | Sınırlama | Sonuç | Açık sorun |
|---|---|---|---|---|
| Teknik doğruluk | 1 667 test, 72/72 MCP, eşdeğerlik 20/20 | Tip denetimi yok | Geçti | Düşük |
| Retrieval kalitesi | 12k'da 0,51–0,57 | Hedef 0,75 tutmadı; RRF her sette en iyi değil | Koşullu | Orta |
| Token verimliliği | Medyan −%84 (iki set), toplam −%45; duyarlılık çalıştırmasında −%89 / −%51 | 6–11/30 görevde daha pahalı; kuyruk büyük | Koşullu | Orta |
| Cevap kalitesi | Stage 33'te artış; Stage 35'te fark yok | Eşdeğersizlik kanıtlanmadı; insan incelemesi yok | Koşullu | Orta |
| Model genellemesi | — | 8B araç kullanmadı | Başarısız | Orta (iddia yapılmıyor) |
| Taban çizgisi adilliği | 30 tur, `find_definition`, budama; `grep` kusuru düzeltilerek yapılan duyarlılık çalıştırması sonucu değiştirmedi | Duyarlılık analizi sonradan yapıldı; Stage 33 tabanı da kusurluydu | Koşullu | Düşük |
| Kurulum deneyimi | Paket, temiz klon, wheel | Ağdan kurulum ve macOS denenmedi | Geçti | Düşük |
| Operasyonel güvenilirlik | 11/11 senaryo, geri düşüş | Zayıf sözcüksel geri düşüş | Geçti | Düşük |
| Güvenlik | Bağımsız inceleme; yüksek bulgu düzeltildi | İnsan denetimi yok; içerik tabanlı sır tespiti yok | Koşullu | Düşük |
| Dokümantasyon | README, `docs/`, rehber | — | Geçti | — |
| Tekrarlanabilirlik | Dondurulmuş setler, komutlar, ham veri | Korpuslar yerel (wheel'den yeniden kurulabilir) | Geçti | Düşük |
| Bakım kolaylığı | Modüler, testli, CI dosyası | CI GitHub'da çalışmadı | Koşullu | Düşük |
| Sürüm hazırlığı | Sürüm, CHANGELOG, notlar | **Lisans yok** | Koşullu | **Engel** |

**Karar: B. Belgelenmiş sınırlamalarla bir public beta veya sürüm adayı için hazır.** Ön koşul: sahip bir lisans eklemeli.

A seçilmedi. Doğruluk iddiası yeni sette doğrulanmadı, model genellemesi başarısız oldu ve insan incelemesi yok. D seçilmedi. Doğruluk, güvenlik veya tekrarlanabilirlik açısından malzeme düzeyinde bir sorun kalmadı; yüksek önemli güvenlik açığı düzeltildi.

## 30. Önerilen sürüm

**v1.1.0rc1.** Varsayılan davranış değişti (RRF) ve yeni özellikler var (paket, geri düşüş). Doğrulama "kararlı 1.x" demeye yetmiyor.

## 31. Sonraki adımlar

1. Lisans seçimi (sahip).
2. `STAGE35_HUMAN_REVIEW_PACKET.md`'nin puanlanması (sahip, yaklaşık 2–3 saat).
3. Push sonrasında CI'nın GitHub'da çalıştırılması.
4. (İsteğe bağlı) Regex `grep` düzeltmesinin harness'ta kalıcı yapılması ve gelecekteki değerlendirmelerin yeni bir setle yapılması.
5. (İsteğe bağlı) Modül sabitlerinin indekslenmesi ve H'nin açıkça etkinleştirilen bir seçenek olarak yeni bir setle sınanması.

## 32. Yayın komutları (ÇALIŞTIRILMADI)

```bash
# 1) lisans dosyasını ekleyip commit edin (sahip kararı), sonra:
git switch release/stage35-productization
git push -u origin release/stage35-productization
# 2) GitHub'da main'e PR açın; CI geçtikten sonra merge
gh pr create --base main --head release/stage35-productization \
  --title "v1.1.0rc1: production RRF, packaging, security fixes, docs" --body-file RELEASE_NOTES.md
# 3) merge sonrası etiket ve ön sürüm
git switch main && git pull
git tag -a v1.1.0rc1 -m "v1.1.0rc1"
git push origin v1.1.0rc1
gh release create v1.1.0rc1 --prerelease --title "v1.1.0rc1" --notes-file RELEASE_NOTES.md
# 4) (isteğe bağlı) PyPI
uv build && uv publish   # PyPI hesabı ve token gerekir
```

## 33. Önemli dosyalar

| Dosya | İçerik |
|---|---|
| `FINAL_STAGE35_36_HANDOVER_TR.md` | Bu rapor |
| `STAGE35_INITIAL_AUDIT_TR.md` | Başlangıç denetimi |
| `STAGE35_PRODUCTION_INTEGRATION_TR.md` | Üretim RRF entegrasyonu |
| `STAGE35_BASELINE_FAIRNESS_TR.md` | Taban çizgisi adilliği |
| `STAGE35_MODEL_GENERALIZATION_TR.md` | Model genellemesi |
| `STAGE35_EVALUATION_PROTOCOL_TR.md` | Ön kayıt ve sapmalar |
| `STAGE35_ANSWER_QUALITY_TR.md` | Cevap kalitesi |
| `STAGE35_HUMAN_REVIEW_PACKET.md` | Kör insan inceleme paketi |
| `STAGE35_FINAL_VALIDATION_TR.md` | Son doğrulama |
| `STAGE35_USER_EXPERIENCE_TR.md` | Kurulum ve kullanılabilirlik |
| `STAGE35_FINAL_QA_TR.md` | Güvenlik ve kalite |
| `STAGE35_PROGRESS_TR.md`, `STAGE35_RESUME_TR.md` | İlerleme ve devam |
| `OWNER_TECHNICAL_GUIDE_TR.md` | Sahip rehberi |
| `README.md`, `docs/`, `CHANGELOG.md`, `RELEASE_NOTES.md` | Ürün dokümantasyonu |
| `benchmarks/results/stage35/` | Bütün ham sonuçlar ve özetler, manifest, kontrol noktası |
| `benchmarks/stage35_*.py` | Harness, analiz, hakem, güvenilirlik, paket üretimi |

## 34. Yeniden üretme

`STAGE35_RESUME_TR.md` ve `docs/BENCHMARKS.md` içindeki komutlar. Özetle:
- `uv sync --frozen`;
- yeni korpuslar `~/AI/corpora/` altında, commit'leri `benchmarks/stage33_tasks.py:REPOS` içinde;
- `benchmarks/stage35_confirm.sh` (ön kayıtlı ajan hücreleri);
- `benchmarks/stage33_offline.py --allow-final-holdout ...` (çevrimdışı);
- `benchmarks/stage35_judge.py` (hakem);
- `benchmarks/stage35_analyze.py` (analiz).

## 35. Toplam süre

Bu programın oturum süresi yaklaşık 5–6 saat [TAHMİN]:
- yaklaşık 2026-12-27 21:00'den 2026-12-28 02:30'a (+03);
- model indirme ve fizibilite ölçümü programın başında;
- ajan çalıştırmalarının GPU süresi yaklaşık 3 saat: keşif 120 + doğrulayıcı 150 + 8B düşünme 60 + duyarlılık 60 çalıştırma.

## 36. Sahibe kalan iş (tahmini)

| İş | Süre |
|---|---|
| Lisans kararı ve dosyası | 15 dk |
| İnsan incelemesi (12 görev × 2 cevap) | 2–3 saat |
| Raporları okuma ve onay | 1–2 saat |
| Push, PR, CI ve yayın | 30–60 dk |

## 37. Kapanış durumu

- **Ollama:** `qwen3.5:4b`, `qwen3:8b`, `qwen3:4b` ve `nomic-embed-text` bellekten boşaltıldı; `/api/ps` boş. İndirilen modeller korunuyor.
- **Süreçler:** Projeye ait arka plan süreci yok.
- **Dosyalar:** Bütün geçerli sonuçlar commit edildi.
- **Masaüstü kopyası:** `C:\Users\<user>\Desktop\Developer-Intelligence-Toolkit-Final-Reports\`.
