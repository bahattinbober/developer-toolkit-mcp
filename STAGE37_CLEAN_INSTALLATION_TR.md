# Stage 37.6 — Temiz Kurulum ve Paketleme

Tarih: 2026-12-28. Bütün adımlar bu aşamada çalıştırıldı [ÖLÇÜLDÜ].

## 1. Paket yapılandırması

| Alan | Değer |
|---|---|
| Ad ve sürüm | `developer-toolkit-mcp` 1.1.0rc1 |
| Python | `>=3.11`. Yerelde yalnızca 3.12 test edildi. 3.11 CI matrisinde var, ama CI henüz GitHub'da çalışmadı. |
| Derleme arka ucu | hatchling ≥1.27; derlemede 1.33.0 kullanıldı |
| Bağımlılıklar | `mcp>=1.30,<2`, `numpy>=1.26,<3`; isteğe bağlı bağımlılık yok |
| Giriş noktası | `developer-toolkit-mcp` → `developer_toolkit.server:main` |
| Lisans metadata'sı | `License-Expression: Apache-2.0`; `License-File`: LICENSE ve THIRD_PARTY_NOTICES.md |
| README metadata'sı | `Description-Content-Type: text/markdown`, README tam metin |

## 2. Derleme (`uv build`)

| Dosya | Boyut | İçerik |
|---|---|---|
| `developer_toolkit_mcp-1.1.0rc1-py3-none-any.whl` | 95 KB | 60 dosya. Yalnızca `developer_toolkit/` ve `dist-info` (LICENSE, bildirim dosyası, METADATA, entry_points). |
| `developer_toolkit_mcp-1.1.0rc1.tar.gz` | 228 KB | 141 dosya: `src`, `tests`, `scripts`, `docs`, README, CHANGELOG, RELEASE_NOTES, LICENSE, THIRD_PARTY_NOTICES, SECURITY, CONTRIBUTING, `pyproject.toml`, `uv.lock` |

Taranan kalıplar: `.sqlite`, `.env`, `secret`, `.gguf`, `benchmarks/results`, `.claude`. İki dosyada da bu kalıplara uyan bir şey **bulunmadı**. `legacy/` sdist'e girmiyor.

## 3. Temiz ortama kurulum (wheel'den, düzenlenebilir kurulum yok)

Ortam:
- boş bir `HOME`;
- `env -i` ile temizlenmiş çevre değişkenleri;
- yeni bir `uv venv` (Python 3.12).

Bunlar kullanılmadı: geliştirme ortamı, önceki önbellek, `~/.cache/developer-toolkit`, sahibe özel değişkenler. Paket dosyaları için uv'nin indirme önbelleği kullanıldı; bu bir proje önbelleği değildir.

| Kontrol | Sonuç |
|---|---|
| `uv pip install <wheel>` | exit 0 |
| `import developer_toolkit` (`python -I`, `/` dizininden) | Temiz venv'deki `site-packages` içinden yüklendi |
| `developer-toolkit-mcp --version` | `developer-toolkit-mcp 1.1.0rc1` |
| `developer-toolkit-mcp --help` | Kullanım bilgisi ve çevre değişkenleri; sunucu başlatılmadı |
| `DEVTOOLKIT_WORKSPACE` yok | `configuration error: DEVTOOLKIT_WORKSPACE must be configured.` ve exit 2; traceback yok |

Son satırdaki davranış bu aşamada düzeltildi. Önceden ham bir `ValueError` traceback'i çıkıyordu. Ayrıca var olmayan bir çalışma alanı ve bilinmeyen bir araç adı da artık exit 2 ile tek satırlık bir mesaj veriyor (`tests/test_cli.py`, 6 test).

## 4. MCP smoke testi (temiz kurulum, gerçek stdio)

İstemci betiği yalnızca scratch dizininde duruyor, depoda değil. Temiz venv'in `mcp` paketiyle çalıştı. Çalışma alanı `scripts/demo.py`'nin sentetik deposu ve bir `.env` dosyası. `HOME` boş, yani önbellek yok ve indeks soğuktan kuruldu. Embedding modeli yerel Ollama'daki `nomic-embed-text`.

| # | Kontrol | Sonuç |
|---|---|---|
| 1 | `initialize` | PASS (Developer Intelligence Toolkit) |
| 2 | `list_tools` | PASS (12 araç) |
| 3 | `get_task_context` | PASS: `method=rrf`, geri düşüş yok, ilk üç sırada `charge_with_retry`, `backoff`, `GatewayError` |
| 4 | `search_code "MAX_ATTEMPTS"` | PASS |
| 5 | `extract_source retry.py:7-8` | PASS (`MAX_ATTEMPTS = 4`) |
| 6 | `extract_source ../etc/passwd` | PASS: reddedildi |
| 7 | `extract_source .env` | PASS: reddedildi |
| 8 | `get_index_status` | PASS (`ready: true`) |

Toplam 8/8. Önbellek yeni `HOME` altında oluşturuldu (`.cache/developer-toolkit/workspace-embeddings.sqlite3`).

**Ollama yokken sözcüksel geri düşüş** bu aşamada temiz ortamda yeniden sınanmadı; Ollama'yı durdurmak sahibin diğer işlerini etkileyebilirdi. Kanıtlar:
- birim testleri (`tests/test_semantic_service.py`);
- Stage 35 güvenilirlik senaryoları (`ollama_down`, `ollama_lost_after_index`; 11/11) [RAPORLANDI].

## 5. Temiz klon, CI ile eşdeğer adımlar

Boş bir `HOME` ile `git clone` yapıldı, dal `release/stage37-gate`:

| Adım | Sonuç |
|---|---|
| `uv sync --frozen` | exit 0 |
| `uv run ruff check src tests benchmarks scripts` | exit 0 |
| `uv run python -m pytest -q` | **1 668 geçti, 5 atlandı**. Atlananların hepsi sabitlenmiş korpusları gerektiren veri seti testleri (`~/AI/corpora` yok). |
| `scripts/validate_mcp_tools.py --skip-semantic` | 68/68 |
| `uv build` | exit 0 |
| `uv lock --check --offline` | Kilit dosyası `pyproject.toml` ile uyumlu |

## 6. Platform desteği

| Platform | Durum |
|---|---|
| Ubuntu 24.04 on WSL2 | **Test edildi** (bütün ölçümler) |
| Yerel Linux | Test edilmedi; WSL2 aynı Linux çekirdeği arayüzünü kullanır. CI `ubuntu-24.04` üzerinde çalışacak, ama henüz çalışmadı. |
| macOS | **Test edilmedi** |
| Yerel Windows | **Desteklenmiyor.** `O_NOFOLLOW` ve POSIX dosya API'leri gerekiyor; başlatıcı bash betiği. |

README bu durumu doğru yansıtıyor ("Linux or WSL2. Tested on Ubuntu 24.04 under WSL2. macOS is untested; native Windows is unsupported"). Classifier: `Operating System :: POSIX :: Linux`.
