# Nihai tamamlama raporu — Developer Intelligence Toolkit MCP v1.0.0rc1

Tarih: 2026-12-27 · Dal: `release/v1.0-completion` · Uzak depoya push **yapılmadı**.

## 1. Başlangıç durumu

- Dal `main` ile aynı commit'teydi (`f4998f7`). Stage 30.3.5–30.3.12 çalışmasının tamamı **commit edilmemişti**: 16 değiştirilmiş, ~95 izlenmeyen dosya (kaynak, testler, benchmark sürücüleri, görev setleri, sonuçlar, raporlar).
- README, sürüm notu ve kurulum belgesi yoktu. Yalnızca ajanlara yönelik `CLAUDE.md` vardı.
- Taban ölçüm: `ruff check` temizdi. `pytest`: **1532 geçti**, 0 başarısız, 0 atlandı (~16 sn). Projede tip denetleyicisi ya da paketleme yapılandırması yok (`package = false`).
- Ortam: Ollama çalışıyordu (`nomic-embed-text`, `qwen3.5:4b`). OpenJarvis `70643a08`, Celery `v5.6.3` sabitlenmiş sürümlerdeydi. Claude Code 2.1.358 kuruluydu.

## 2. Kurtarılan kontrol noktası

Son kontrol noktası **Stage 30.3.12** idi (`stage-30.3.10-12-report-20261206.md`): rapor tamamlanmış, sahibin incelemesi bekleniyordu.

Raporda iki açık iş vardı:
1. İndeksleyicide yeniden deneme yoktu. Ollama yeniden başladıktan sonra OJ symbol ve OJ W40 soğuk inşaları üçer denemede başarısız olmuştu.
2. A2 varyantı ("sığıyorsa sembolün tamamını paketle") önerilmişti, ama yeni bir held-out set gerektiriyordu.

Deneyler (A1/A2/B/C) doğrulama dahil tamamlanmıştı. Yarım kalan tek ölçüm, yukarıdaki maliyet ölçümleriydi.

## 3. Tamamlanan işler

- Mevcut iş dört mantıksal commit ile korundu (`933c64d` … `9a4595c`).
- Altı kusur düzeltildi (§4).
- `DEVTOOLKIT_TOOLS` eklendi: açılacak araçlar için isteğe bağlı izin listesi. Varsayılan davranış değişmedi (12 aracın tümü açık).
- `scripts/validate_mcp_tools.py`: 12 aracın tamamını gerçek stdio oturumunda doğrular. Kullanılan fixture'da Unicode ve boşluklu dosya adları, CRLF, Latin-1, NUL bayt, büyük dosya, dışarı işaret eden symlink'ler, hassas ve yok sayılan dosyalar bulunur. İsteğe bağlı olarak büyük bir depoda da çalışır.
- `benchmarks/run_claude_code_ab.py` ve `summarize_claude_code_ab.py`: Claude Code için kontrollü karşılaştırma sürücüsü (koşullar A/B/C).
- Yarım kalan OJ symbol/W40 indeks maliyet ölçümleri tamamlandı.
- Belgeler: `README.md`, `RELEASE_NOTES.md`, güncellenmiş `CLAUDE.md`, `COMPLETION_PROGRESS.md`. Sürüm `1.0.0rc1`.
- Deneysel A2/B/C **deneysel olarak bırakıldı** (§7). Varsayılan yapılmadı. A2 varyantı da uygulanmadı: dürüst bir değerlendirme için yeni held-out set gerekiyor ve bu, kapsamı genişletmek olurdu.

## 4. Düzeltilen kusurlar ve kök nedenleri

| # | Kusur | Kök neden | Düzeltme | Kanıt |
|---|---|---|---|---|
| 1 | Geçici bir Ollama hatası tüm indeks inşasını düşürüyordu | `_request` ve `resolve_model_identity` tek denemelikti; her batch'te 2 kimlik çağrısı + 1 embed çağrısı yapılıyordu | Geçici hatalarda (bağlantı, zaman aşımı, HTTP 400/408/429/5xx) en fazla 3 yeniden deneme, üstel bekleme. Kalıcı hatalar ve bozuk yanıtlar yeniden denenmez | Testler eklendi. OJ symbol ve W40 soğuk inşaları ilk denemede tamamlandı (önceden 3/3 başarısız) |
| 2 | Claude Code araç sonuçlarını çift kodlanmış görüyordu | FastMCP, `str` döndüren araçlar için ayrıca `{"result": "..."}` biçiminde structured content gönderiyor; Claude Code bunu kaçışlanmış haliyle gösteriyor | Tüm araçlarda `structured_output=False` | Ek yük OpenJarvis çıktılarında %5,4–13,8 karakterdi. Protokol testi eklendi |
| 3 | `search_code` aracına `path` olarak dosya verilince hata | Kapsam yalnızca dizin kabul ediyordu; gerçek Claude Code oturumunda ajanın ilk çağrısı bu yüzden başarısız oldu | Tek `.py` dosyası da kabul ediliyor; aynı kaynak kapsamı kuralları geçerli | Testler eklendi. Eski "dosya → hata" testi gerekçesiyle güncellendi |
| 4 | Bozuk önbellek dosyası her semantik çağrıyı ham `DatabaseError` ile düşürüyordu | Hata yakalanmıyordu | Dosyayı ve çözümü belirten `EmbeddingError` | Test eklendi |
| 5 | Önbellekte tek bir bozuk vektör tüm inşayı durduruyordu | `cache.get` → `ValueError` yayılıyordu | Önbellekli servis bozuk girdiyi "eksik" sayıp yeniden üretiyor. Önbelleğin katı sözleşmesi ve mevcut testi korundu | Test eklendi |
| 6 | `scripts/verify_semantic_mcp.py` eskimişti | Beklenen araç kümesinde `search_code` yoktu | Küme düzeltildi | — |

Doğrulama betiğinin kendi hatası (`files` yerine `total_files`) çalıştırmadan önce bulunup düzeltildi.

## 5. Değiştirilen dosyalar (`9a4595c..HEAD`, 30+ dosya)

- **Kaynak:** `server.py`, `tools/code_search.py`, `retrieval/{embedding,model_identity,embedding_cache,cached_embedding}.py`
- **Testler:** `test_{mcp,code_search,retrieval_embedding,model_identity,embedding_cache,cached_embedding,claude_code_ab}.py`
- **Betikler:** `scripts/validate_mcp_tools.py` (yeni), `scripts/verify_semantic_mcp.py`, `benchmarks/run_claude_code_ab.py` (yeni), `benchmarks/summarize_claude_code_ab.py` (yeni)
- **Sonuçlar:** `mcp-tool-validation-20261227.json`, `s3010-index-cost-openjarvis-{symbol,window}-retry-20261227.json`, `claude-code-{ab,c}-sonnet-20261227.jsonl` ve özetleri, `rc1-ojdev-A0-20261227.json`
- **Belgeler ve proje dosyaları:** `README.md`, `RELEASE_NOTES.md`, `CLAUDE.md`, `COMPLETION_PROGRESS.md`, bu rapor, `pyproject.toml`, `uv.lock` (yalnızca sürüm satırı)

## 6. Nihai test sonuçları

| Kontrol | Sonuç |
|---|---|
| `uv run ruff check src tests benchmarks scripts` | All checks passed |
| `uv run python -m pytest -q` | **1571 geçti**, 0 başarısız, **0 atlandı**, ~18 sn (başlangıç: 1532) |
| stdio araç doğrulaması | **80/80** kontrol. Fixture (semantik dahil) + OpenJarvis. Protokol `2025-11-25`, temiz kapanış |
| Temiz klon + `uv sync --frozen` + ruff + pytest | Geçti (1566 test, o anki commit). Paketler yerel uv önbelleğinden geldi; gerçekten yeni bir makinede indirme gerekir |
| Varsayılan erişim yeniden üretimi | OJ geliştirme setinde 112/112 satır, 2026-12-06 sonucu ile birebir aynı (zamanlama ve istenmemiş rapor alanları hariç) |

Bilinen uyarı: 7 dosya `ruff format` açısından biçimsiz. Bu dosyalar başlangıçtan beri böyleydi ve değiştirmediğim dosyalar; proje kuralı gereği dokunulmadı.

## 7. Önce–sonra benchmark karşılaştırmaları

**Erişim (ajansız, mevcut sonuçlar; varsayılan değişmedi).**
- Kanıt satırı kapsamı, 12k bütçe: OJ dev 0,39; Celery dev 0,69; OJ val 0,18; Celery val 0,58.
- A2 (pencere indeksi + eşleşen pencere paketleme) büyük fonksiyon görevlerinde belirgin iyileşme sağlıyor (geliştirme setinde .08 → .86). Ancak kanıtı bir sembolün birden çok bölgesine yayılmış görevlerde geriliyor ve 20 parça sınırını bağlayıcı hale getiriyor.
- B (çeşitlilik) tutarlı bir kazanç vermedi.
- C kanıt erişilebilirliği raporu çıktıya ~%31 ekliyor.
- Karar: üçü de **deneysel** kalıyor, varsayılan yapılmadı.

**İndeks maliyeti (OpenJarvis, yeni ölçüm).**

| Temsil | Parça | Soğuk inşa | Sıcak inşa | RSS sıcak / tepe | Önbellek | Sorgu gömme / arama (medyan) |
|---|---|---|---|---|---|---|
| symbol | 6.679 | 384 s | 6,7 s | 213 / 524 MiB | 26,7 MiB | 62 / 16 ms |
| W40 | 7.422 | 391 s | 7,0 s | 250 / 594 MiB | 29,6 MiB | 64 / 17 ms |

Soğuk süreler önceki ölçümlerden (252–265 s) uzun. Aynı yapılandırmada %20–30 değişkenlik daha önce de raporlanmıştı; ayrıca ölçüm sırasında paralel test işleri çalışıyordu. Yeniden deneme sayısı kaydedilmiyor, bu yüzden ne kadarının yeniden denemeden geldiği bilinmiyor.

**MCP gecikmesi (OpenJarvis, sıcak önbellek).**
- İlk semantik çağrı 7,2 s (bellekte indeks inşası); sonraki çağrılar ~0,16 s.
- Lexical `get_task_context` 4,4 s; `search_code` 13–262 ms.

## 8. Ölçülen token ve bağlam tasarrufu

**Claude Code** (Sonnet 5.5; 15 geliştirme görevi: OJ 7 + OJ ek 2 + Celery 6; hücre başına tek çalıştırma; token'lar Claude Code'un kendi `usage` alanından).

| Karşılaştırma | Kanıt recall | Gerekli sembol | Medyan giriş token oranı | Ortalama giriş token | Medyan maliyet oranı | Araç çağrısı (ort.) |
|---|---|---|---|---|---|---|
| A: yerleşik araçlar (Read/Grep/Glob) | 0,951 | 0,817 | 1,00 | 35.718 | 1,00 | 4,7 |
| B: A + toolkit | 0,921 | 0,817 | **1,27** | 41.405 | 0,97 | 4,4 |
| C: yalnızca toolkit | 0,938 | 0,883 | 0,99 | 40.519 | 1,18 | 5,1 |

**B koşulu.**
- Ajan toolkit'i yalnızca **1/15** çalıştırmada kullandı.
- Ek token'ların kaynağı araç şemaları: her turda yeniden gönderiliyor, tur başına medyan ~6,0k → ~7,8k token.
- Recall'daki küçük düşüş, toolkit'in kullanılmadığı görevlerde görüldü. Büyük olasılıkla çalıştırmalar arası değişkenlik.

**C koşulu.**
- Kalite yerleşik araçlarla eşdeğer.
- Token kullanımı medyanda aynı, ortalamada %13 fazla.
- Ajan toolkit'i ağırlıklı olarak grep/read gibi kullandı: `search_code` 35, `extract_source` 39, `get_task_context` 3, `semantic_search` 0 çağrı.
- Tek bir doğal dil görevinde `get_task_context` tek çağrıyla 41k yerine 17k token kullandı. Bu anekdot düzeyindedir.

**Sonuç:** Claude Code için **ölçülmüş bir token, tur ya da araç çağrısı tasarrufu yok.** Toolkit'i yerleşik araçların yanına eklemek token maliyetini artırıyor. Claude plan kullanım limitleri hakkında hiçbir iddiada bulunulmuyor.

**Diğer ölçümler.**
- Çift kodlamanın kaldırılması araç çıktısı başına %5–14 daha az karakter sağlıyor. Bu bir karakter ölçümüdür, token değildir.
- Erişim benchmark'larındaki bütçeler karakter cinsindendir, token değildir.

Toplam Claude kullanımı: 45 çalıştırma + 3 deneme çağrısı; Claude Code'un liste fiyatı tahminiyle ~2,0 $.

## 9. Claude Code entegrasyon sonuçları

- `claude mcp add devtoolkit --scope local --env DEVTOOLKIT_WORKSPACE=... -- /bin/bash .../run_mcp.sh` komutu geçici bir dizinde denendi: `✔ Connected`. Ardından `claude mcp remove` ile geri alındı; kullanıcı yapılandırmasında kalıcı değişiklik yok.
- Karşılaştırma oturumları `--strict-mcp-config --mcp-config <dosya>` ile çalıştı; hiçbir Claude Code yapılandırması yazılmadı.
- Doğrulananlar:
  - sunucu başlatma ve 12 aracın keşfi;
  - araç çağrısı (`search_code`, `extract_source`, `get_task_context`);
  - hatadan toparlanma (dosya yolu hatası sonrası doğru çağrı);
  - temiz kapanış (45/45 oturum `completed`).
- Kısıt: `--bare` yalnızca API anahtarıyla çalışıyor, OAuth ile kullanılamıyor. Bu yüzden oturumlarda kullanıcının genel Claude Code ayarları da etkin. Bu etki her koşul için aynı.

## 10. Güvenlik bulguları

- **Doğrulanan korumalar** (stdio üzerinden, 80 kontrol): yol geçişi, mutlak yol, symlink (dosya, dizin ve arama kapsamı), dot dosyaları, hassas adlar (büyük/küçük harf duyarsız), yok sayılan dizinler, NUL bayt, boyut sınırı, şema dışı girdi. Hiçbir çıktıda gizli işaretçi sızmadı.
- **Alt süreç:** `shell=True`, `eval`/`exec` ya da `pickle` kullanımı yok. Tek alt süreç git araçlarında (MCP'de açık değil): sabit argüman listesi, 15 s zaman aşımı, temizlenmiş ortam.
- **Embedding istekleri:** yalnızca `127.0.0.1` adresine gidiyor; proxy ve yönlendirme engelli. Önbellek dosyası 0600, dizini 0700, `O_NOFOLLOW` ile açılıyor.
- **Kaynaklar:** tüm araç çıktıları sınırlı; arama dosya sayısı, dosya boyutu ve toplamda 64 MiB ile sınırlı.
- **Prompt injection:** araç açıklamaları kaynak kodu "güvenilmeyen veri" olarak işaretliyor. Bu, istemcideki modelin davranışını garanti etmez.
- **Düşük önem:** `get_system_info` makine adını (hostname) ajana açıyor. `calculate_hash` girdisi yalnızca MCP mesaj boyutuyla sınırlı.
- **Bağımlılık açığı taraması yapılmadı:** `pip-audit` kurulu değil; kurmak onay gerektiren yeni bir kurulum olurdu.
- Bilinen kritik açık **yok**.

## 11. Kalan sınırlamalar ve engeller

- Claude Code için fayda kanıtlanmadı (§8). Ürünün ana değer önermesi, en azından Claude Code + Sonnet için, mevcut haliyle desteklenmiyor.
- Görev setleri küçük (geliştirme 15, doğrulama 18) ve aracın geliştiricisi tarafından yazılmış. Ajan karşılaştırmalarında hücre başına tek çalıştırma var. İddia içeriği (claim) elle puanlanmadı; yalnızca kanıt aralığı ve sembol otomatik puanlandı.
- Yalnızca Python destekleniyor. Semantik araçlar yerel Ollama gerektiriyor. İndeks dosya değişikliklerinde otomatik güncellenmiyor. Linux/WSL2 dışında test edilmedi.
- PyPI paketi yok; yalnızca checkout'tan çalışıyor. `DEVTOOLKIT_TOOLS`, FastMCP'nin özel `_tool_manager` alanını kullanıyor (`mcp<2` ile sabitli).
- Yeniden deneme sayısı istatistiklerde görünmüyor.
- Bloke eden dış engel yok.

## 12. Kanıta dayalı tamamlanma yüzdesi

- **Yazılım kalitesi ve sürüm hazırlığı: ~%90.** Testler, araç doğrulaması, güvenlik, kurulum, belgeler ve commit'ler tamam. Eksikler: push/tag, bağımlılık taraması, macOS testi.
- **Ürün değer önermesi** ("daha az bağlam, daha az araç çağrısı"): Claude Code için **kanıtlanmadı**. Erişim kalitesinde kısmi kazanımlar var. Bu boyutta tamamlanma yüzdesi vermek yanıltıcı olurdu.

## 13. Sürüm hazırlığı değerlendirmesi

**Kabul kriterleri.**
- Karşılananlar: testler geçiyor, atlanan test yok, 12 aracın tamamı doğrulandı, bilinen kritik kusur ve güvenlik açığı yok, deneyler sınıflandırıldı, benchmark'lar yeniden üretilebilir, kurulum ve Claude Code entegrasyonu doğrulandı, belgeler uygulamayla uyumlu, çalışma ağacı temiz.
- Kısmen karşılanan: "performans iddiaları kanıtla desteklenir". Bu, **iddiada bulunmayarak** sağlandı; README ve sürüm notları ölçülen olumsuz sonucu açıkça yazıyor.

**Değerlendirme.** v1.0.0rc1, işlevsel ve güvenli bir MCP sunucusu olarak **release candidate düzeyinde**. Claude Code için token tasarrufu sağlayan bir araç olarak pazarlanmaya **hazır değil**.

## 14. Git dal ve commit bilgisi

- Dal: `release/v1.0-completion`. Taban `f4998f7`. Push yok, tag yok.
- Commit'ler (eskiden yeniye):
  - `933c64d`, `6f130fb`, `3cce0ac`, `9a4595c` — mevcut işin korunması
  - `4a075bf` — retry düzeltmesi
  - `ad8211e` — düz metin çıktı, dosya kapsamı, doğrulama betiği
  - `b17032d` — önbellek bozulması, A/B sürücüsü
  - `7b34148` — README
  - `0373c11` — sürüm 1.0.0rc1
  - `3c5821b` — indeks maliyeti yeniden ölçümü
  - `906e119` — araç doğrulama sonucu
  - `39323c2` — CLAUDE.md
  - `7eaf953` — Claude Code A/B
  - `c1b83e3` — `DEVTOOLKIT_TOOLS`
  - `2acbcae` — koşul C
  - `2a2b52e` — belgeler
  - ardından erişim yeniden üretimi ve bu rapor
- Başlangıçtaki git durumunun kaydı oturumun geçici dizinindeydi; özeti §1'de.

## 15. Kurulum ve kullanım komutları

```bash
cd ~/AI/developer-toolkit-mcp
uv sync --frozen
uv run ruff check src tests benchmarks scripts && uv run python -m pytest -q
ollama pull nomic-embed-text            # semantik araçlar için (~274 MB)

# Claude Code'a bir depo için ekleme (yerel kapsam, geri alınabilir)
cd /hedef/depo
claude mcp add devtoolkit --scope local --env DEVTOOLKIT_WORKSPACE="$PWD" \
  -- /bin/bash ~/AI/developer-toolkit-mcp/scripts/run_mcp.sh
# isteğe bağlı: --env DEVTOOLKIT_TOOLS=search_code,extract_source,semantic_search,get_task_context
claude mcp list
claude mcp remove devtoolkit --scope local   # kaldırma

# araç doğrulaması
uv run python scripts/validate_mcp_tools.py --output /tmp/v.json \
  --large-workspace ~/AI/OpenJarvis
```

## 16. Önerilen sonraki adımlar

1. **Sahip kararı:** dalın `main` ile birleştirilmesi, `v1.0.0rc1` etiketi ve push. Hiçbiri onaysız yapılmadı.
2. **Ürün yönü:** Claude Code'un yerleşik araçları zaten güçlü. Toolkit'in değeri, bu araçlara sahip olmayan istemcilerde (örneğin OpenJarvis + küçük yerel model; pilotta cevap oranı arttı, n=9) ya da `get_task_context` ile doğal dil keşfinde aranmalı. Bunu yeni ve önceden kaydedilmiş bir görev setiyle, hücre başına birden çok tekrar yaparak ölçün.
3. Claude Code için yalnızca `get_task_context` + `search_code` açık olan (`DEVTOOLKIT_TOOLS`) bir B′ koşulu deneyin: şema yükü düşer.
4. A2 "sığıyorsa sembolün tamamı" varyantını yeni bir held-out set ile değerlendirin.
5. Yeniden deneme sayısını indeks istatistiklerine ekleyin; onay alınırsa `pip-audit` taraması yapın.
