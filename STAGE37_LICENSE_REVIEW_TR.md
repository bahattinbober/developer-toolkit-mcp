# Stage 37.1 — Lisans ve Sahiplik İncelemesi

Tarih: 2026-12-28. Bu belge hukuki danışmanlık değildir; teknik bir uyumluluk incelemesidir.

## Bulgular

| Kontrol | Sonuç |
|---|---|
| Mevcut lisans | Yok: `LICENSE`, `NOTICE`, SPDX başlığı veya telif hakkı satırı yoktu. Çakışan bir lisans yok. |
| Vendored / kopyalanmış kod | `src/`, `tests/` ve `scripts/` altında üçüncü taraf kodu bulunamadı. Arama yapılan ifadeler: `copyright`, `licensed under`, `SPDX`. Bağımlılıklar pakete gömülmüyor. |
| Commit yazarlığı | 120 commit'in hepsi tek bir yazar kimliğiyle yapılmış |
| Yapay zekâ katkısı | Kodun büyük bölümü sahibin yönettiği bir yapay zekâ kodlama ajanıyla yazıldı. Bu, belgelerde (`OWNER_TECHNICAL_GUIDE_TR.md`) açıkça belirtiliyor. Bunun telif hakkı açısından sonuçları yargı bölgesine göre değişebilir. **Sahip gerekirse hukuki görüş almalıdır.** Bu belge bu konuda bir garanti vermez. |
| Benchmark materyali | Görev dosyaları, kayıtlı model cevapları ve insan inceleme paketi üçüncü taraf kaynak koddan kısa alıntılar içeriyor |
| Model varlıkları | Depoda model ağırlığı yok. Ollama modelleri kullanıcı tarafından ayrıca indiriliyor. |

## Üçüncü taraf lisansları

| Kaynak | Lisans | Apache-2.0 ile uyum |
|---|---|---|
| OpenJarvis `70643a08` (alıntılar) | Apache-2.0 | Uyumlu |
| Celery v5.6.3 (alıntılar) | BSD-3-Clause; dokümantasyonu CC BY-SA 4.0, ama dokümantasyondan alıntı yok | Uyumlu; bildirim gerekir |
| MCP Python SDK 1.30.0 (alıntılar; ayrıca bağımlılık) | MIT | Uyumlu |
| httpx, Starlette, Click (alıntılar; ayrıca dolaylı bağımlılık) | BSD-3-Clause | Uyumlu; bildirim gerekir |
| Çalışma zamanı bağımlılıkları (32 paket) | MIT, BSD-3, Apache-2.0, MPL-2.0 (`certifi`), PSF-2.0 (`typing-extensions`), MIT-0, 0BSD/Zlib (`numpy` içi). Kaynak: `importlib.metadata` | Hepsi Apache-2.0 projesinin bağımlılığı olabilir. Pakete gömülmedikleri için ek yükümlülük yok. |

## Yapılanlar

- **`LICENSE`:** Resmi Apache License 2.0 metni, değiştirilmeden eklendi. sha256 `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`; bu, apache.org'daki `LICENSE-2.0.txt` dosyasının bilinen hash'idir. Metin yerel bir pakette (`python_multipart`) duran kopyadan alındı; ağdan indirilmedi.
- **`THIRD_PARTY_NOTICES.md`:**
  - alıntı yapılan projeleri, sürümlerini ve telif sahiplerini listeliyor;
  - BSD ve MIT lisans metinlerini, değerlendirilen snapshot'lardan birebir aktarıyor;
  - OpenJarvis için Apache-2.0 metninin `LICENSE` dosyasıyla aynı olduğunu belirtiyor.
- **`pyproject.toml`:**
  - `license = "Apache-2.0"` (PEP 639);
  - `license-files = ["LICENSE", "THIRD_PARTY_NOTICES.md"]`;
  - `readme`, classifiers ve keywords eklendi;
  - `hatchling>=1.27` (PEP 639 desteği için).
- **README "License" bölümü ve `RELEASE_NOTES.md`** güncellendi.
- **Paket doğrulaması:** Wheel'in metadata'sında `License-Expression: Apache-2.0` var. LICENSE ve bildirim dosyası `dist-info/licenses/` altında. sdist de iki dosyayı içeriyor.

## Bilinçli olarak yapılmayanlar

- **Telif hakkı satırı eklenmedi.** Ne `LICENSE`'ın ek bölümüne ne de bir `NOTICE` dosyasına "Copyright [yıl] [ad]" yazıldı. Telif sahibini ve ifadeyi belirlemek sahibin kararıdır. İstenirse eklenebilecek satır: `Copyright 2026 <sahip adı>`. Apache-2.0 için `NOTICE` dosyası zorunlu değildir.
- **Üçüncü taraf kod yeniden lisanslanmadı.** Alıntılar kendi lisanslarına tabi kalıyor.

## Sonuç

Apache-2.0 benimsendi. Lisans açısından sürümü engelleyen bir sorun bulunmadı.

Sahibin isteğe bağlı kararları:
1. Bir telif hakkı satırı eklemek.
2. Yapay zekâ destekli yazarlık için hukuki görüş almak.
