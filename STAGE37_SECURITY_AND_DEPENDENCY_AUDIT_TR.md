# Stage 37.4 — Güvenlik ve Bağımlılık Denetimi

Tarih: 2026-12-28. Temiz bir tarama projenin güvenli olduğunu kanıtlamaz.

## 1. Bağımlılık açık taraması [ÖLÇÜLDÜ]

| | |
|---|---|
| Araç | `pip-audit 2.10.1`, `uvx` ile geçici bir araç ortamında çalıştırıldı; proje ortamına kurulmadı |
| Tarih | 2026-12-28T09:42Z |
| Kapsam | `uv export --frozen` çıktısı. Yalnızca çalışma zamanı: 32 sabit paket, 30'u denetlendi. Geliştirme dahil: 37 paket. |
| Platform koşullu paketler | `pywin32` ve benzeri, yalnızca Windows'ta kurulan paketler bu Linux taramasında atlandı |
| Gönderilen veri | Yalnızca paket adları ve sürümler (PyPI ve OSV danışma veritabanları); kaynak kod gönderilmedi |
| Sonuç | **Bilinen açık yok** (0 danışma) |
| Ham çıktı | `benchmarks/results/stage37/pip-audit-runtime-20261228.json`, `pip-audit-all-20261228.json` |

Bağımlılık sürümleri değiştirilmedi. Derleme arka ucu `hatchling` (≥1.27) kilit dosyasında yok ve taranmadı. CI'daki yeni `package` işi her çalıştırmada `pip-audit`'i yeniden çalıştırır.

## 2. Sır taraması [ÖLÇÜLDÜ]

| | |
|---|---|
| Araç | `detect-secrets 1.5.0` (`uvx`) |
| Kapsam | Bütün ref'lerden erişilen 619 benzersiz blob ve 120 commit; yani şu anki dosyalar ve Git geçmişinin tamamı |
| Sonuç | **Gerçek sır yok** |
| Özet | `benchmarks/results/stage37/secret-scan-summary-20261228.json`. Sır değerleri raporlarda yer almıyor. |

Bulguların sınıflandırması:

| Tür | Adet | Değerlendirme |
|---|---|---|
| Hex High Entropy String | 1 110 | Hepsi 40 karakterlik commit kimliği veya 64 karakterlik sha256. 4'ü `tests/test_utilities.py` içinde ikiye bölünmüş SHA-256 test vektörü. |
| Secret Keyword | 9 | Hassas dosya reddini sınayan test fikstürleri (`secrets.py`, `SECRET = 'private'` gibi) ve doğrulama dizgileri |
| Base64 High Entropy | 1 | Yanlış alarm: `tests/test_agent_telemetry.py` içinde bir komut argüman listesi |
| AWS Access Key | 1 | AWS'nin herkese açık dokümantasyon örnek anahtarı `AKIAIOSFODNN7EXAMPLE`. Kayıtlı bir model cevabında, OpenJarvis'in kimlik bilgisi temizleme kodunu anlatırken alıntılanmış. |

## 3. Gizlilik [ÖLÇÜLDÜ]

| Konu | Bulgu | Değerlendirme |
|---|---|---|
| Kişisel dosya yolları | `/home/<kullanıcı>` yolu 138 benchmark sonuç dosyasında ve 7 iç raporda geçiyor; ürün dosyalarında (`src`, `docs`, README, `scripts`, `.github`) yok | Düşük hassasiyet: yalnızca kullanıcı adı. Temizlemek geçmişi yeniden yazmayı gerektirir; bu yetki dışında. **Sahip kararı.** |
| Hostname | Hiçbir takip edilen dosyada yok | Temiz |
| Sahibin adı ve e-postası | İçerikte yok. Ancak 120 commit'in yazar ve committer alanında kişisel bir e-posta adresi var. | Push yapılırsa herkese açık olur. Seçenekler: kabul etmek ya da geçmişi yeniden yazmak (yetki dışı, onay gerekir). Gelecek commit'ler için GitHub "noreply" adresi önerilir. **Sahip kararı.** |
| Üçüncü taraf kod alıntıları | Benchmark dosyalarında | Lisanslar uyumlu; bkz. `THIRD_PARTY_NOTICES.md` |
| Özel depo içeriği | Değerlendirme korpusları açık kaynak projeler. OpenJarvis Apache-2.0 ve herkese açık. | Engel yok |

## 4. Üretim güvenlik kontrolleri: Stage 35 düzeltmelerinin varlığı [DOĞRULANDI]

| Kontrol | Kanıt |
|---|---|
| Başlatıcı çalışma dizininden modül içe aktarmıyor | `scripts/run_mcp.sh`: `PYTHONSAFEPATH=1` ve `python -P`; `tests/test_launcher_safe_path.py` |
| Bileşen bazında `O_NOFOLLOW` | `security/secure_open.py` |
| Yarışsız ve sınırlı okuma | `read_workspace_bytes`; `tools/project.py` ve `tools/dependency_graph.py` kullanıyor |
| Toplam okuma sınırı | 64 MiB: `analyze_project`, `search_code`, workspace walk |
| Embedding yanıt sınırı | `retrieval/embedding.py` ("Ollama response exceeds size limit") |
| Yol maskeleme | `semantic_service.redact_paths` |
| `src` sembolik bağı | `context/engine.py`: `source_root_unsupported` |
| Komut çalıştırma | Sunucu tarafından açılan araçlarda yok. `tools/git_tools.py` subprocess kullanıyor, ama hiçbir yerden içe aktarılmıyor ve MCP üzerinden açılmıyor. `eval`, `exec`, `pickle` ve `shell=True` kullanımı yok. |
| Çıktı biçimi | 13 araç kaydının hepsi `structured_output=False` |

Testler:
- 8 güvenlik ve retrieval test dosyasında 173 test geçti.
- Tam pakette 1 673 test geçti.

Temiz ortam smoke testinde:
- `../etc/passwd` reddedildi ("A workspace-relative path is required");
- `.env` reddedildi ("Access to ignored paths is denied").

Bu aşamada yeni bir bağımsız güvenlik ajanı çalıştırılmadı. Stage 35'te yapılan bağımsız inceleme bulgularının kodda durduğu doğrudan doğrulandı; yeni bir güvenlik mimarisi değişikliği gerekmedi.

## 5. Kalan riskler (belgelenmiş, engel değil)

- **Hassas dosya tespiti adlara dayalı.** Nokta ile başlayan dosyalar ve dört dosya adı hariç tutuluyor. İçerik tabanlı sır tespiti yok: sıradan bir `.py` dosyasındaki sabit bir anahtar ajana döndürülebilir.
- **Prompt injection hafifletiliyor, önlenmiyor.** Depo metni "güvenilmeyen veri" etiketiyle döndürülüyor.
- **Hard link'ler** dizin sınırını aşabilir (`docs/SECURITY.md`).
- **`get_system_info` hostname'i gösteriyor.** `DEVTOOLKIT_TOOLS` ile gizlenebilir.
- **Eşzamanlı araç çağrıları** olay döngüsünü bloke edebilir (DoS değil, gecikme).
- **Bağımlılık açıkları zamanla ortaya çıkabilir.** CI'daki `pip-audit` adımı bunun için var.
