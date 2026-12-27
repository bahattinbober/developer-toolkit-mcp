# Aşama 35.6 — Güvenlik, kalite ve regresyon doğrulaması

Tarih: 2026-12-28. Etiketler:
- **ÖLÇÜLDÜ:** bu aşamada çalıştırıldı.
- **DOĞRULANDI:** yeniden üretildi veya testle kontrol edildi.
- **DOĞRULANMADI:** denenmedi.

## 1. Güvenlik incelemesi

Bağımsız inceleme salt okunur bir alt ajanla yapıldı (Claude, ayrı bir oturum). Ajan depoyu değiştirmedi, ağa çıkmadı ve Ollama'yı çağırmadı. Deneyleri geçici bir dizinde, kendi hazırladığı düzeneklerle çalıştırdı. Bu bir insan denetimi değildir.

| # | Bulgu | Önem | Durum |
|---|---|---|---|
| 1 | **`scripts/run_mcp.sh` çalışma dizinindeki modülleri içe aktarıyordu.** `python -m`, çalışma dizinini `sys.path`'in başına koyar. MCP istemcileri, Claude Code dahil, sunucuyu çoğu zaman depo dizininde başlatır; bu durumda depodaki bir `json.py` sunucu açılırken çalışıyordu. | **Yüksek** | **Düzeltildi.** `-P` ve `PYTHONSAFEPATH=1` eklendi. Açık bu oturumda yeniden üretildi (işaret dosyası oluştu, çıkış kodu 1); düzeltmeden sonra oluşmadı. `tests/test_launcher_safe_path.py` düzeltme olmadan başarısız, düzeltmeyle geçiyor. Paketin giriş noktası bu açıktan etkilenmiyordu. |
| 2 | Depodaki `src` bir sembolik bağsa `get_task_context` tamamen hata veriyordu. Sızıntı yoktu, ama hizmet kesiliyordu. | Düşük | **Düzeltildi.** `dependency_status: source_root_unsupported` dönüyor ve bağlamın geri kalanı veriliyor. Çağıranın verdiği `source_root="../"` hâlâ reddediliyor. Test eklendi. |
| 3 | `analyze_project` ve bağımlılık grafiği kontrol ile açma arasında bir yarışa açıktı (`stat()` ve `open()` sembolik bağ takip ediyor; FIFO sunucuyu kilitleyebilir). | Düşük (eşzamanlı yerel saldırgan gerekir) | **Düzeltildi.** Yeni `read_workspace_bytes` her bileşende `O_NOFOLLOW` ve engellemesiz açma kullanıyor. Sembolik bağ, bağlı üst dizin, FIFO ve boyut testleri eklendi. |
| 4 | `analyze_project`'in toplam bayt sınırı yoktu. | Düşük | **Düzeltildi.** 64 MiB sınır ve `truncated` bayrağı eklendi; test var. |
| 4b | Eşzamanlı (senkron) araçlar olay döngüsünü bloke ediyor. | Düşük | Belgelendi. Hepsi sınırlı. |
| 5 | Hassas dosya listesi yalnızca dört tam addan oluşuyor. | Düşük/bilgi | Belgelendi (`docs/SECURITY.md`): `.py` içindeki sırlar okunabilir. |
| 6 | Hard link'ler takip ediliyor. | Bilgi | Belgelendi. |
| 7 | Mutlak yollar modele ulaşıyor: geri düşüş gerekçesindeki önbellek yolu ve `analyze_project` çıktısındaki çalışma alanı yolu. | Bilgi | Geri düşüş gerekçesinde yollar **maskeleniyor** (test eklendi). Araç çıktısındaki çalışma alanı yolu belgelendi. |
| 8 | `search_code` dizin kapsamında bir yarış var; yalnızca dosya adı sızabilir, içerik okunmuyor. | Bilgi | Belgelendi. |
| 9 | Embedding yanıtının boyutu sınırsızdı. | Bilgi | **Düzeltildi.** Boyut sınırı eklendi; test mesajı kontrol ediyor. |
| 10 | Önbellek ve olay günlüğü sertleştirmesi: var olan dosyanın izinleri sıkılaştırılmıyor. | Bilgi | Belgelendi. |
| 11 | Bağımlılıklar: `mcp` 1.30.0, `pydantic` 2.14.4 vb. HTTP yığını kurulu ama stdio taşımasında kullanılmıyor. | Bilgi | Çevrimdışı olduğu için güvenlik bildirimi taraması yapılamadı [DOĞRULANMADI]. |

İncelemede çalıştığı doğrulanan kontroller:
- yol aşımı (mutlak yol, `..`, NUL karakteri, Unicode);
- dosya ve dizin sembolik bağları;
- gizli ve hassas dosyalar, büyük/küçük harf ve sonda boşluk varyantları dahil;
- FIFO;
- satır aralığı sınırları;
- kullanıcı girdisinin regex olarak kullanılmaması;
- `eval`, `pickle` ve kabuk çağrısının olmaması;
- yalnızca loopback ağı, proxy'ler kapalı, yönlendirme yok;
- olay günlüğünün içerik kaydetmemesi.

Stage 35'te ayrıca bulunan ve düzeltilen hata: indeks hazırken Ollama erişilemez olursa varsayılan yöntem lexical'e düşmüyordu (`74e240d`).

## 2. Testler ve statik analiz [ÖLÇÜLDÜ]

| Kontrol | Sonuç |
|---|---|
| `uv run python -m pytest -q` | **1 666 geçti**, 0 başarısız (Stage 35 başında 1 620) |
| `uv run ruff check src tests benchmarks scripts` | Temiz |
| `scripts/validate_mcp_tools.py` (semantik dahil) | 72/72 (`benchmarks/results/stage35/mcp-validation-20261228.json`) |
| Temiz klon + boş `HOME` ile pytest | 1 648 geçti, 5 atlandı (korpus gerektiren testler) |
| Wheel'in yeni bir venv'e çevrimdışı kurulumu ve giriş noktası | 12 araç, gerçek yanıtlar |
| Güvenilirlik senaryoları | 11/11 (`benchmarks/results/stage35/reliability-20261227.json`) |
| Tip denetimi | Projede yapılandırılmış bir tip denetleyici yok; çalıştırılmadı [DOĞRULANMADI] |
| CI iş akışı | Yazıldı (`.github/workflows/ci.yml`), ama GitHub'da çalıştırılmadı [DOĞRULANMADI]. Adımları yerelde tek tek çalıştırıldı. |

## 3. Kararsız test incelemesi

- **Stage 33 kaydı.** 10 tam test çalıştırmasının birinde bir test başarısız olmuştu; hangi test olduğu kaydedilmemişti.
- **Bu aşamadaki denemeler.**
  - Altı farklı `PYTHONHASHSEED` ile tam test paketi: hepsi geçti.
  - En şüpheli test (`test_run_process_kills_process_group`) GPU yükü altında 60 kez çalıştırıldı: 0 başarısızlık.
- **Olası kök neden (kod incelemesiyle bulundu).** Grup öldürüldükten sonra, init çocuk süreci toplayana kadar süreç kısa bir süre zombi kalabiliyor. Bu sırada `os.kill(pid, 0)` başarılı dönüyor. Ayrıca 1 saniyelik zaman aşımı yük altında yetmeyebilir.
- **Düzeltme.** Test artık en fazla 5 saniye bekliyor ve sürecin gerçekten sonlanmasını (yok olması veya zombi olması) istiyor. Zaman aşımı 3 saniyeye çıkarıldı. Grup öldürülmezse test hâlâ başarısız olur, yani onay zayıflatılmadı.
- **Durum.** Kök neden kesin olarak kanıtlanmadı [DOĞRULANMADI]. Kayıp olay yeniden üretilemedi.

## 4. Kalan riskler

- Prompt injection önlenmiyor, yalnızca etiketleniyor.
- Hassas veri tespiti dosya adına dayalı.
- Bir insan güvenlik denetimi yapılmadı.
- Yalnızca Linux/WSL2'de test edildi.
