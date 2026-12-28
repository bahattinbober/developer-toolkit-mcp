# Stage 37 — Devam Belgesi

Stage 37 tamamlandı. Yarıda kalan bir deney veya süreç yok. Bu belge, yeni bir oturumun kaldığı yeri anlaması içindir.

## Durum

- **Dal:** `release/stage37-gate`. HEAD için `git log -1` çalıştırın.
- **Sürüm:** 1.1.0rc1, etiketlenmedi.
- **Lisans:** Apache-2.0.
- **Remote:** Yok. Push, merge veya etiket yapılmadı.

## Doğrulama komutları

```bash
cd ~/AI/developer-toolkit-mcp
uv sync --frozen
uv run ruff check src tests benchmarks scripts
uv run python -m pytest -q                       # beklenen: 1 673 passed
uv run python scripts/validate_mcp_tools.py --output /tmp/mcp.json   # beklenen: 72/72 (Ollama + nomic-embed-text gerekir)
uv build -o /tmp/dist && uv lock --check --offline
```

## Sonraki adımlar

Sonraki adımların hepsi sahibe ait:
1. `GITHUB_PUBLICATION_GUIDE_TR.md`
2. `STAGE37_RELEASE_CHECKLIST.md` içindeki "(owner)" maddeleri
3. `HUMAN_REVIEW_INSTRUCTIONS_TR.md`

## Kurallar

- **Yeni araştırma veya benchmark başlatmayın.** Stage 37 bir sürüm kapısıydı.
- **Dondurulmuş setleri kullanmayın.** Stage 33 held-out ve Stage 35 setleri kullanıldı ve artık ifşa edilmiş durumda; ayar yapmak için kullanılmamalı.
- **Sürüm iddialarını korumak için** `STAGE37_DOCUMENTATION_REVIEW_TR.md` dosyasındaki doğrulanmış sayı tablosunu kullanın.
