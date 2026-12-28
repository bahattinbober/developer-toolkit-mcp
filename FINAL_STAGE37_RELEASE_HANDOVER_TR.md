# Developer Intelligence Toolkit — Stage 37 Sürüm Kapısı Devir Raporu

Tarih: 2026-12-28. Dal `release/stage37-gate` (yerel). Push, merge, etiket ve yayın **yapılmadı**.

Bu rapor terminal oturumunu izlememiş bir değerlendirici için yazıldı.

**Etiketler**

| Etiket | Anlamı |
|---|---|
| ÖLÇÜLDÜ | Bu aşamada çalıştırıldı |
| DOĞRULANDI | Ham veriden yeniden hesaplandı |
| RAPORLANDI | Önceki rapordan, yeniden çalıştırılmadı |
| TAHMİN | Ölçülmedi, tahmin |
| DOĞRULANMADI | Denenmedi |

## 1. Yönetici özeti

Stage 37 bir sürüm hazırlık aşamasıydı. Yeni araştırma, benchmark, veri seti veya retrieval değişikliği yapılmadı.

Yapılanlar:
- Proje Apache-2.0 ile lisanslandı.
- Kamuya açık bütün sayısal iddialar ham verilerle karşılaştırıldı ve 10'dan fazla düzeltme yapıldı.
- Demonun doğru cevabı kod çalıştırılarak belirlendi.
- Bağımlılık açık taraması ve bütün Git geçmişinde sır taraması temiz çıktı.
- Paket temiz bir ortama kuruldu ve gerçek MCP istekleriyle sınandı.
- Küçük bir komut satırı kullanılabilirlik hatası düzeltildi.

**Karar: A.** Proje, sahibin onayı ve GitHub'da barındırılan CI'ın doğrulanmasından sonra **public sürüm adayı (v1.1.0rc1) olarak yayınlanmaya hazır**. Sürümü engelleyen bir sorun kalmadı.

Ürün dar kapsamlı bir RC olarak konumlanıyor:
- Fayda yalnızca küçük bir yerel modelde (4B) ve Python depolarında ölçüldü.
- Doğruluğun native yaklaşımdan kötü olmadığı (eşdeğersizlik) kanıtlanamadı.
- İnsan incelemesi henüz yapılmadı.

## 2. Başlangıç durumu [ÖLÇÜLDÜ]

- `release/stage35-productization` @ `5cb68ab`, çalışma dizini temiz, remote yok.
- Sürüm 1.1.0rc1 (etiketsiz). **Lisans yoktu.**
- Ayrıntı: `STAGE37_INITIAL_AUDIT_TR.md`.

## 3. Son durum

| | |
|---|---|
| Dal | `release/stage37-gate`. Öteki bütün dallar bu dalın atasıdır (doğrulandı). |
| Çalışma dizini | Temiz |
| Remote | Yok |
| Testler | 1 673 geçti, 0 başarısız |
| Ollama | Proje modelleri bellekte değil (§30) |

## 4. Son commit

HEAD, bu raporu ekleyen commit'tir; `git log -1` ile görülebilir. Ondan önceki sonuç commit'i `d3bf83c`.

## 5. Bu aşamada oluşturulan yerel commit'ler

| Commit | İçerik |
|---|---|
| `386759a` | Lisans: Apache-2.0, üçüncü taraf bildirimleri, paket metadata'sı |
| `df3777b` | CLI: `--help`/`--version`; yapılandırma hatasında exit 2 ve tek satırlık mesaj |
| `05426d2` | Temizlik: prototip `legacy/` altına taşındı, `.gitignore`, CI `package` işi |
| `48904be` | Dokümantasyon: iddia düzeltmeleri, Stage 35 retrieval sütunu, `docs/DEMO.md`, lisans |
| `d3bf83c` | Stage 37 raporları, tarama ve doğrulama çıktıları, insan incelemesi talimatları, yayın rehberi, sahip rehberi |
| (HEAD) | Bu devir raporu |

## 6. Lisans kararı

**Apache-2.0 benimsendi.** Sahip yetkilendirdi; çakışan bir lisans veya sahiplik sorunu bulunmadı.
- `LICENSE` resmi metnin değiştirilmemiş kopyası (sha256 `cfc7749b…3d30`).
- Telif satırı eklenmedi; sahibin kararı.
- Ayrıntı: `STAGE37_LICENSE_REVIEW_TR.md`.

## 7. Lisans uyumluluğu

- **Bağımlılıklar:** 32 çalışma zamanı paketinin lisansları MIT, BSD, Apache, MPL-2.0, PSF, MIT-0 ve Zlib; hepsi uyumlu. Pakete gömülmüyorlar.
- **Benchmark dosyalarındaki üçüncü taraf alıntıları:**

  | Proje | Lisans |
  |---|---|
  | OpenJarvis | Apache-2.0 |
  | Celery | BSD-3 |
  | MCP SDK | MIT |
  | httpx, Starlette, Click | BSD-3 |

  Lisans metinleri `THIRD_PARTY_NOTICES.md` dosyasında birebir duruyor.
- **Yapay zekâ destekli yazarlık:** Telif hakkı sonuçları yargı bölgesine göre değişebilir. Bu konuda garanti verilmiyor; gerekirse hukuki görüş alınmalı.

## 8. Dokümantasyon düzeltmeleri

Düzeltilen dosyalar:
- `README.md`
- `docs/RETRIEVAL.md`, `docs/BENCHMARKS.md`
- yeni `docs/DEMO.md`
- `RELEASE_NOTES.md`, `CHANGELOG.md`, `pyproject.toml`
- `OWNER_TECHNICAL_GUIDE_TR.md`

Tam liste: `STAGE37_DOCUMENTATION_REVIEW_TR.md`.

## 9. Doğrulanmış performans iddiaları [DOĞRULANDI]

| İddia | Değer | Kaynak |
|---|---|---|
| Stage 33 (4B, 10 tur, 30 görev): medyan işlenen token | 36 122 → 5 937 (−%84) | `benchmarks/results/stage33/agent-holdout-*` |
| Stage 33: ortalama işlenen token | 40 977 → 20 614 (−%50) | aynı |
| Stage 33: iddia kapsamı | 0,631 → 0,775 (GA +0,04 … +0,27) | aynı |
| Stage 35 ön kayıtlı (4B, 30 tur, 30 yeni görev): medyan | 39 670 → 6 339 (−%84) | `benchmarks/results/stage35/agent-confirm-*` |
| Stage 35: toplam | 2,31 M → 1,26 M (−%45); 11/30 görevde araç daha pahalı | aynı |
| Stage 35: iddia kapsamı | 0,842 → 0,825 (−0,02, GA −0,10 … +0,07; eşdeğersizlik sağlanmadı) | aynı |
| Stage 35 duyarlılık (sonradan, aynı görevler, regex grep) | Medyan −%89, toplam −%51, 6/30 görevde daha pahalı, iddia kapsamı farkı −0,02 | `…/agent-sensitivity-*` |
| 8B (`qwen3:8b`) | Fayda ölçülemedi; görevlerin çoğunda araç çağırmadı | `agent-confirm-summary-8b.json` |
| Retrieval, 12k recall | RRF: Stage 33 held-out 0,572, Stage 35 0,509. Semantik: 0,506 ve 0,571. 0,75 hedefi tutmadı. | `offline-*` |
| Claude Code | Fayda yok; medyan girdi tokenı 1,27× | `claude-code-ab-sonnet-*` |

*İşlenen token*, her turun prompt ve completion tokenlarının toplamıdır. Bu ne maliyet ne de hız ölçüsüdür.

## 10. Kaldırılan veya düzeltilen iddialar

1. Native tabanın "regex grep" kullandığı. Düzeltme: `grep` varsayılan olarak literal arıyordu.
2. "Sonnet 5.5". Düzeltme: kayıtlı olan yalnızca `sonnet` takma adı.
3. "about 83 %". Düzeltme: %84 (medyan); toplam −%50 eklendi.
4. "4–8B için". Düzeltme: 8B'de fayda yok.
5. Duyarlılık çalıştırmasının statüsü. Düzeltme: sonradan ve aynı görevlerle yapıldı, doğrulayıcı değil.
6. "RRF her sette daha iyi". Düzeltme: Stage 35'te semantik aramanın gerisinde kaldı.
7. "No license". Düzeltme: Apache-2.0.
8. Demo yalnızca bir sınırlamayı anlatıyordu. Düzeltme: doğru cevap eklendi ve iki model cevabının da yanlış olduğu yazıldı.
9. README durum kutusuna ve Limitations bölümüne olumsuz bulgular eklendi.

## 11. Demo doğrulaması [ÖLÇÜLDÜ]

- **Doğru cevap**, kodu çalıştırarak belirlendi: toplam 4 deneme (ilk deneme ve 3 yeniden deneme), bekleme 0,5 s, 1 s ve 2 s. Ret kodları ve `GatewayError` dışındaki istisnalar yeniden denenmiyor.
- **Kayıtlı iki model cevabı da** deneme sayısında yanlış; satır atıflarının bir kısmı veya çoğu yanlış. Cevaplar yeniden yazılmadı.
- **Yeni model çalıştırması yapılmadı** (izin verilen 4 haktan 0'ı kullanıldı).
- **Belirlenimci retrieval demosu** birebir yeniden üretildi.
- Ayrıntı: `STAGE37_DEMO_VALIDATION_TR.md`, `docs/DEMO.md`.

## 12. Bağımlılık açıkları [ÖLÇÜLDÜ]

- `pip-audit 2.10.1` ile 2026-12-28'de tarandı: çalışma zamanında 30, geliştirme dahil 37 paket.
- **Bilinen açık yok.**
- Ham çıktı: `benchmarks/results/stage37/pip-audit-*.json`.

## 13. Güvenlik incelemesi [DOĞRULANDI]

- Stage 35 düzeltmelerinin hepsi kodda duruyor:
  - güvenli başlatıcı;
  - `O_NOFOLLOW` ile açma;
  - yarışsız ve sınırlı okuma;
  - 64 MiB toplam okuma sınırı;
  - embedding yanıt sınırı;
  - yol maskeleme.
- 173 hedefli test geçti.
- Açılan araçlarda komut çalıştırma yok.
- Kalan riskler: adlara dayalı hassas dosya tespiti, prompt injection (hafifletiliyor), hard link'ler, hostname bilgisi.

## 14. Sır taraması [ÖLÇÜLDÜ]

- `detect-secrets 1.5.0` ile bütün geçmiş tarandı: 619 blob, 120 commit.
- **Gerçek sır yok.**
- Bulguların hepsi hash, test fikstürü veya AWS'nin herkese açık örnek anahtarı.
- Gizlilik: commit e-postası ve 138 sonuç dosyasındaki `/home/<kullanıcı>` yolu. İkisi de sahibin kararı.
- Ayrıntı: `STAGE37_SECURITY_AND_DEPENDENCY_AUDIT_TR.md`.

## 15. Depo temizliği

- `legacy/` taşıması, `.gitignore` güncellemesi ve sdist desen düzeltmesi yapıldı.
- Hiçbir benchmark kaydı silinmedi.
- Saklama stratejisi ve isteğe bağlı rapor taşıma önerisi: `STAGE37_REPOSITORY_HYGIENE_TR.md`.

## 16. Paket derleme [ÖLÇÜLDÜ]

| Dosya | Boyut | İçerik |
|---|---|---|
| Wheel | 95 KB | 60 dosya |
| sdist | 228 KB | 141 dosya |

- Metadata: `License-Expression: Apache-2.0` ve README.
- İstenmeyen dosya yok.

## 17. Temiz kurulum [ÖLÇÜLDÜ]

- Wheel, boş bir `HOME` ile yeni bir venv'e kuruldu.
- `--version`, `--help` ve yapılandırma hatası mesajları çalışıyor.
- Gerçek stdio üzerinde MCP smoke testi 8/8.
- Temiz klonda CI ile eşdeğer adımlar geçti.
- Ayrıntı: `STAGE37_CLEAN_INSTALLATION_TR.md`.

## 18. Son test sonuçları [ÖLÇÜLDÜ]

| Kontrol | Sonuç |
|---|---|
| pytest | **1 673 geçti, 0 başarısız**; temiz klonda 1 668 geçti, 5 atlandı |
| ruff | Temiz |
| MCP doğrulaması | 72/72 |
| actionlint | Temiz |
| `ruff format --check` | 10 dosya önceden biçimsizdi; dokunulmadı |
| Tip denetimi | Yapılandırılmamış |

Ayrıntı: `STAGE37_FINAL_QA_AND_CI_TR.md`.

## 19. CI yapılandırması

- `test` işi: Python 3.11 ve 3.12.
- Yeni `package` işi: derleme, wheel smoke testi ve `pip-audit`.
- `contents: read` yetkisi; sır kullanımı yok.

## 20. GitHub'da barındırılan CI

**Hiç çalışmadı [DOĞRULANMADI].** Push yapılmadı ve remote yok. Python 3.11 yerelde de sınanmadı. Yayından önce doğrulanmalı.

## 21. İnsan incelemesi

**Yapılmadı.** Paket doğrulandı:
- 12 görev ve 24 kör cevap;
- puan alanları boş;
- cevap anahtarı ayrı bir dosyada.

Talimatlar `HUMAN_REVIEW_INSTRUCTIONS_TR.md` dosyasında. Bu eksiklik README'de açıkça belirtiliyor.

## 22. Sahip rehberi

`OWNER_TECHNICAL_GUIDE_TR.md` gözden geçirildi:
- RRF formülü ve örneği üretim koduyla karşılaştırıldı (1'den başlayan sıra, k = 60); yuvarlama hatası düzeltildi.
- BM25 parametreleri doğrulandı (k1 = 1,5, b = 0,75).
- %84 rakamı ve medyan ile toplam ayrımı eklendi.
- "Regex grep" iddiası düzeltildi.
- Bir Stage 37 eki eklendi: lisans, demo, taramalar ve mülakatta anlatım.
- Algoritmaların bu projenin buluşu olmadığı ve geliştirmenin yapay zekâ destekli olduğu açıkça yazıldı.

## 23. Sürüm

**1.1.0rc1.** Bu sürüm hiç yayınlanmadı ve etiketlenmedi, bu yüzden korundu. Lisans eklenmesi kod davranışını değiştirmiyor. Kararlı sürüm ilan edilmedi.

## 24. Bilinen sınırlamalar

| Alan | Sınırlama |
|---|---|
| Kapsam | Yalnızca Python; modül sabitleri indekslenmiyor |
| İndeks | Elle yenileniyor |
| Geri düşüş | Sözcüksel geri düşüş zayıf |
| Yapılandırma | Ollama adresi sabit |
| Platform | Linux/WSL2; macOS test edilmedi; yerel Windows desteklenmiyor |
| Kanıt | Tek bir 4B model; LLM'lerin yazdığı etiketler; eşdeğersizlik kanıtlanmadı; insan incelemesi yok |
| Diğer modeller | 8B ve Claude Code'da fayda yok |

## 25. Sürümü engelleyen sorunlar

**Yok.** Yayından önce yapılması gereken koşullar:
1. Sahibin yayın onayı ve commit e-postası kararı.
2. GitHub CI'ın yeşil olması.

## 26. Engel olmayan gelecek iyileştirmeleri

- İnsan incelemesinin puanlanması.
- Bir `ruff format` commit'i.
- Raporların bir alt dizine taşınması.
- Action'ların commit SHA'sına sabitlenmesi.
- Modül sabitlerinin indekslenmesi.
- Yapılandırılabilir Ollama adresi.
- macOS testi.

## 27. Karar

| Kategori | Sonuç |
|---|---|
| İşlevsel doğruluk | PASS |
| Regresyon | PASS |
| MCP | PASS |
| Temiz kurulum | PASS |
| Paket bütünlüğü | PASS |
| Bağımlılık güvenliği | PASS |
| Çalışma alanı güvenliği | PASS |
| Sır taraması | PASS |
| Lisans | PASS |
| Dokümantasyon doğruluğu | PASS |
| Benchmark iddiası bütünlüğü | CONDITIONAL PASS (iddialar doğru ve sınırlı, ama kanıt dar) |
| Demo | PASS |
| Depo temizliği | CONDITIONAL PASS (kişisel yol ve e-posta) |
| CI | CONDITIONAL PASS (barındırılan CI çalışmadı) |
| Bilinen sınırlamalar | PASS |
| İnsan incelemesi | NOT VERIFIED (açıkça belirtiliyor) |

Tablonun gerekçeli hali `STAGE37_RELEASE_CHECKLIST.md` dosyasında.

**Karar A: Sahibin onayı ve GitHub CI doğrulamasından sonra public sürüm adayı olarak yayınlanmaya hazır.**

B seçilmedi. Ürünün belgelenmiş, doğrulanmış ve dar bir kullanım alanı var; iddialar bu alana göre sınırlandı. C seçilmedi. Doğruluk, güvenlik, lisans veya tekrarlanabilirlik açısından somut bir engel kalmadı.

## 28. Yayın talimatları

Bkz. `GITHUB_PUBLICATION_GUIDE_TR.md`. Komutlar çalıştırılmadı; hepsi sahip onayı gerektiriyor.

Özet:
1. GitHub'da boş bir `developer-toolkit-mcp` deposu oluşturun.
2. `git remote add origin …` ile remote'u ekleyin.
3. Push edin: doğrudan `main`'e ya da PR açarak.
4. CI'ın yeşil olmasını bekleyin.
5. Etiketi oluşturun: `git tag -a v1.1.0rc1`.
6. Ön sürümü oluşturun: `gh release create v1.1.0rc1 --prerelease`.

## 29. Önemli dosyalar

| Dosya | İçerik |
|---|---|
| `FINAL_STAGE37_RELEASE_HANDOVER_TR.md` | Bu rapor |
| `STAGE37_RELEASE_CHECKLIST.md` | Sürüm kapısı tablosu ve kalan işler |
| `STAGE37_INITIAL_AUDIT_TR.md` | Başlangıç denetimi |
| `STAGE37_LICENSE_REVIEW_TR.md` | Lisans incelemesi |
| `STAGE37_DOCUMENTATION_REVIEW_TR.md` | Dokümantasyon incelemesi |
| `STAGE37_DEMO_VALIDATION_TR.md` | Demo doğrulaması |
| `STAGE37_SECURITY_AND_DEPENDENCY_AUDIT_TR.md` | Güvenlik ve bağımlılık denetimi |
| `STAGE37_REPOSITORY_HYGIENE_TR.md` | Depo temizliği |
| `STAGE37_CLEAN_INSTALLATION_TR.md` | Temiz kurulum |
| `STAGE37_FINAL_QA_AND_CI_TR.md` | Kalite ve CI |
| `STAGE37_PROGRESS_TR.md`, `STAGE37_RESUME_TR.md` | İlerleme ve devam |
| `HUMAN_REVIEW_INSTRUCTIONS_TR.md` | İnsan incelemesi talimatları |
| `GITHUB_PUBLICATION_GUIDE_TR.md` | Yayın rehberi |
| `OWNER_TECHNICAL_GUIDE_TR.md` | Sahip rehberi |
| `LICENSE`, `THIRD_PARTY_NOTICES.md` | Lisans |
| `RELEASE_NOTES.md` | İngilizce sürüm notları |
| `README.md`, `docs/` (`DEMO.md` dahil), `CHANGELOG.md` | Ürün dokümantasyonu |
| `benchmarks/results/stage37/` | MCP doğrulaması, `pip-audit`, sır taraması özeti, demo retrieval çıktısı |

## 30. Toplam süre ve kapanış

- **Stage 37 süresi:** Yaklaşık 12:37'den 13:10'a (+03), yani yaklaşık 35–40 dakika [TAHMİN, saat damgalarına göre].
- **Yeni model çalıştırması:** Yok. GPU yalnızca embedding modeli için kısa süre kullanıldı (smoke testi, MCP doğrulaması ve demo).
- **Kapanış:** Bu aşamada başlatılan arka plan süreci yok. Proje modelleri Ollama'dan boşaltıldı.
