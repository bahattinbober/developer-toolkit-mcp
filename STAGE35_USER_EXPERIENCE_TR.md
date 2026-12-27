# Aşama 35.4 — Kurulum, ilk kullanım ve operasyonel güvenilirlik

Tarih: 2026-12-27. Etiketler:
- **ÖLÇÜLDÜ:** bu aşamada çalıştırıldı.
- **DOĞRULANMADI:** denenmedi.

## 1. Kurulum

### Önceki durum

`package = false` idi. Proje yalnızca klonlanıp `uv sync` ile kullanılabiliyordu ve başlatma `scripts/run_mcp.sh` ile yapılıyordu. pip ile kurulum ya da bir giriş noktası (entry point) yoktu.

### Değişiklik (`6b75bda`)

- Hatchling derleme arka ucu eklendi.
- `developer-toolkit-mcp` giriş noktası eklendi; `developer_toolkit.server:main`'i çağırıyor.
- Wheel yalnızca `src/developer_toolkit` paketini içeriyor.
- sdist yalnızca kaynak, test, belge ve betikleri içeriyor (3,1 MB'tan 206 KB'a indi).
- `scripts/run_mcp.sh` aynen çalışmaya devam ediyor.
- Çalışma zamanı bağımlılıkları değişmedi: `mcp`, `numpy`.

### Doğrulanan yollar [ÖLÇÜLDÜ]

| Yol | Sonuç |
|---|---|
| Temiz `git clone` + `uv sync --frozen` | 0,2 s (uv önbelleği dolu). `validate_mcp_tools.py` 72/72 |
| Temiz klonda boş `HOME` ile `pytest` | 1 648 geçti, 5 atlandı (yerel korpus isteyen testler) |
| `uv build` → wheel'i yeni bir venv'e çevrimdışı kurma → `developer-toolkit-mcp` | 12 araç; gerçek `get_task_context` ve `search_code` yanıtı |
| Ana depoda `pytest` + MCP doğrulaması | 1 653 geçti; 68/68 (`--skip-semantic`) |

Ağdan ilk kurulum, yani boş bir uv önbelleğiyle, denenmedi [DOĞRULANMADI]. uv o durumda kilitli sürümleri PyPI'dan indirir.

## 2. İlk kullanım akışı

1. `git clone …`, ardından `cd developer-toolkit-mcp` ve `uv sync --frozen`. Paket olarak kurmak isteyen `pip install .` ile `developer-toolkit-mcp` komutunu alır.
2. `ollama pull nomic-embed-text`. Bu adım isteğe bağlıdır; yapılmazsa sistem sözcüksel aramaya düşer.
3. MCP istemcisinde sunucuyu tanımlayın: komut `developer-toolkit-mcp` veya `/bin/bash scripts/run_mcp.sh`, ortam değişkeni `DEVTOOLKIT_WORKSPACE=<depo>`.
4. İlk `get_task_context` çağrısı indeksi kurar (§3). Sonraki çağrılar saniyeler sürer.
5. Yanıt satır numaralı kaynak parçalarını, bütçe kullanımını ve bir "güvenilmeyen veri" uyarısını içerir (`docs/MCP_TOOLS.md`).
6. Hatalar için `docs/TROUBLESHOOTING.md`'ye bakın. Oradaki mesajlar koddaki gerçek metinlerle karşılaştırılarak kontrol edildi.

**Demo** [ÖLÇÜLDÜ]: `uv run python scripts/demo.py`. Gerçek sunucuyu stdio üzerinden, sentetik 7 dosyalık bir depoda çalıştırır.

| Yol | Çağrı | Karakter |
|---|---|---|
| Native tarzı | 4 | 4 034 |
| `get_task_context` | 1 | 4 545 |

- Doğru dosyalar ilk sıralarda: `retry.py:charge_with_retry`, `backoff`, `gateway.py:GatewayError`, `classify`.
- Küçük depoda karakter tasarrufu yok, çünkü depo bütçeden küçük ve paket bütün depoyu içeriyor.
- `MAX_ATTEMPTS = 4` modül sabiti pakete girmiyor; yalnızca sembol gövdeleri paketleniyor. Bu, demoda görünen gerçek bir sınırlama.

### Platformlar

| Platform | Durum |
|---|---|
| Ubuntu 24.04 / WSL2 | Test edildi |
| Windows tarafındaki Ollama | WSL2'den mirrored ağ ile test edildi |
| Yerel Linux | Aynı kod yolu, ayrıca denenmedi |
| macOS | Denenmedi |
| Yerel Windows | Desteklenmiyor (`O_NOFOLLOW` ve bash başlatıcı) |

## 3. İndeksleme süresi

| Depo | Sembol | Soğuk önbellek | Sıcak önbellek |
|---|---|---|---|
| MCP Python SDK | 1 149 | yaklaşık 55 s | yaklaşık 1 s |
| OpenJarvis | 6 198 | 6–7 dk | **8,2 s** [ÖLÇÜLDÜ] |

Değerler Stage 33'ten (`STAGE33_INDEXING_REPORT_TR.md`); OpenJarvis'in sıcak süresi bu aşamada yeniden ölçüldü. Sıcak önbellekte süreç belleği en çok 516 MiB [ÖLÇÜLDÜ].

## 4. Operasyonel güvenilirlik [ÖLÇÜLDÜ]

Betik: `benchmarks/stage35_reliability.py`. Sonuçlar: `benchmarks/results/stage35/reliability-20261227.json`. 11/11 senaryo beklenmeyen hata vermedi (düzeltmeden sonra).

| Senaryo | Gözlenen davranış |
|---|---|
| Ollama erişilemez (11434 portuna bağlantı reddi) | Varsayılan istek `lexical` yönteme düştü: `fallback.reason` "Unable to resolve local model identity.". Açık `semantic` isteği `TransientEmbeddingError` verdi. `search_code` çalıştı. |
| Ollama indeks kurulduktan sonra kayboluyor | **Hata bulundu ve düzeltildi.** Geri düşüş yalnızca indeks kurulumunu kapsıyordu; sonraki bir çağrıda sorgu embedding'i başarısız olunca varsayılan istek hata veriyordu. Düzeltmeden sonra `lexical` yönteme düşüyor (`charge_with_retry` bulundu). Ollama geri gelince yeniden `rrf` kullanılıyor. İki yeni birim testi var. |
| Embedding modeli yok | Geri düşüş, gerekçe "Local model not found: no-such-embedding-model:latest". Açık semantik istek aynı mesajla hata verdi. |
| Geçersiz çalışma alanı | Olmayan dizinde `FileNotFoundError` (yolu içeriyor). Dosya verilince `WorkspaceAccessError: Workspace must be a directory.`. Değişken yoksa `DEVTOOLKIT_WORKSPACE must be configured.`. |
| Boş depo | "No searchable Python symbols found.". Lexical yöntem boş paket döndürdü. |
| Bozuk önbellek dosyası | Hata dosyanın adını ve silme talimatını içeriyor. Varsayılan istek lexical'e düştü. **Dosya silinmedi.** |
| Değişen, silinen ve yeniden adlandırılan dosyalar | Yenilemeden önce indeks eski kaldı (otomatik izleyici yok). Yenilemede 5 belgeden 2'si yeniden embed edildi, 3'ü önbellekten geldi. Eski ad sonuçlardan kalktı. |
| 2,7 MB dosya, `.txt` dosyası, `secrets.py`, gizli dizin | Büyük dosya: "Source file exceeds size limit.". `.txt`: "Only Python source files are supported.". Hassas dosya: "Access to sensitive files is denied.". `search_code` yalnızca `pay.py`'yi buldu. |
| Unicode yollar (`ödeme/işlem.py`) | Bağlam ve `extract_source` sorunsuz çalıştı. |
| Eşzamanlı istekler (20 iş parçacığı: 4 yenileme, 16 bağlam) | 20/20 tamamlandı, 0 hata. |
| Kesintiye uğrayan yenileme (Ollama yenileme sırasında kayboldu) | Hata raporlandı. Önceki nesil korundu ve servis önceki anlık görüntüden yanıt vermeye devam etti. |

### Bulunan zayıflıklar (düzeltilmedi, belgelendi)

1. **Sözcüksel geri düşüş zayıf.** "How are payments retried?" sorusu, `charge_with_retry` içeren tek dosyalı depoda **0 parça** döndürdü. Sözcüksel seçici kök ayırma yapmıyor ("retried" ile "retry" eşleşmiyor). Yanıt geri düşüşü açıkça bildiriyor, ama kalite düşük. `docs/RETRIEVAL.md` ve `docs/TROUBLESHOOTING.md` bunu belirtiyor.
2. **Olmayan çalışma alanında ham `FileNotFoundError`.** Mesaj yolu içerdiği için anlaşılır. Var olan testler bu türü beklediği için tür değiştirilmedi.
3. **İndeks otomatik yenilenmiyor.** Bu bilinçli bir tasarım kararı ve belgelendi.
