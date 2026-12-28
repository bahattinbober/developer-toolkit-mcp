# Stage 37.2 — Kamuya Açık İddialar ve Dokümantasyon İncelemesi

İncelenen dosyalar:
- `README.md`
- `docs/` altındaki 7 dosya ve yeni `docs/DEMO.md`
- `RELEASE_NOTES.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`
- `pyproject.toml` açıklaması

Yöntem: belgelerdeki her sayı ham artifact'larla karşılaştırıldı (`STAGE37_INITIAL_AUDIT_TR.md` §2).

## Düzeltilen veya kaldırılan iddialar

| Dosya | Önce | Sonra |
|---|---|---|
| README tanıtım cümlesi | "resource-constrained … efficiently" | "small local language models … more efficiently" (istenen konumlandırma) |
| README durum kutusu | Yalnızca medyan −%84 | Medyan −%84, toplam −%45, bazı görevlerin daha pahalı olduğu, eşdeğersizliğin kanıtlanmadığı, 8B ve Claude Code'da fayda olmadığı, retrieval hedefinin tutmadığı, insan incelemesinin beklediği |
| README hedef kitle | "4–8B" | Fayda 4B ile ölçüldü; 8B'de ölçülebilir fayda yok |
| README Stage 33 | "regex grep" taban; "about 83 %" | `grep` literal varsayılanlı; %84 (medyan); işlenen token tanımı; benchmark RRF ile üretim RRF arasındaki 20/20 eşdeğerlik; deneysel H'nin ürüne dahil olmadığı |
| README duyarlılık paragrafı | Yalnızca sonuç | Aynı 30 görevle ve sonuçlar bilindikten sonra yapıldığı; doğrulayıcı olmadığı; manşetteki rakamların ön kayıtlı rakamlar olduğu; 6/30 görevin daha pahalı olduğu; Stage 33 tabanının yeniden ölçülmediği |
| README Claude Code | "Sonnet 5.5" | "`sonnet` model alias" (sürüm kayıtlı değil) |
| README Limitations | — | Eklendi: tasarrufun modelden bağımsız olmadığı; doğruluğun eşit veya daha iyi olduğunun kanıtlanmadığı; insan incelemesinin beklediği |
| README License | "No license" | Apache-2.0 ve `THIRD_PARTY_NOTICES.md` |
| README demo | Yalnızca sabitin pakete girmediği | Doğru cevap (4 deneme, 3 yeniden deneme); iki model cevabının da yanlış olduğu; `docs/DEMO.md` bağlantısı |
| `docs/RETRIEVAL.md` | "RRF üç sette de daha iyi" | Stage 35 sütunu eklendi: RRF 0,509, semantik 0,571, fark anlamlı değil; "her depoda daha iyi değil" |
| `docs/BENCHMARKS.md` | N koşulu "regex grep"; Stage 33 tablosunda yalnızca B ve E | `grep` literal varsayılanlı; ortalama token satırı (−%50); H sütunu deneysel olarak etiketlendi; duyarlılık çalıştırmasının doğrulayıcı olmadığı yazıldı |
| `RELEASE_NOTES.md` | Medyan −%84, toplam −%45 | İşlenen token tanımı; iki setin toplamı (−%50 ve −%45); maliyet veya gecikme garantisi olmadığı; duyarlılığın statüsü; tek model sınırı; lisans |
| `CHANGELOG.md` | — | Lisans ve metadata girişi |
| `pyproject.toml` | Genel bir açıklama | Konumlandırmaya uygun açıklama; README metadata'ya eklendi |

## Kamuya açık metinlerdeki doğrulanmış sayılar

| Metrik | Değer | Kaynak |
|---|---|---|
| Stage 33, medyan işlenen token (B → E, 4B, 10 tur) | 36 122 → 5 937 (−%84) | `stage33/agent-holdout-*` |
| Stage 33, ortalama işlenen token | 40 977 → 20 614 (−%50) | aynı |
| Stage 33, iddia kapsamı | 0,631 → 0,775 (GA +0,04 … +0,27) | aynı |
| Stage 35, medyan işlenen token (N30 → P30) | 39 670 → 6 339 (−%84) | `stage35/agent-confirm-*` |
| Stage 35, toplam işlenen token | 2,31 M → 1,26 M (−%45); 11/30 görevde daha pahalı | aynı |
| Stage 35, iddia kapsamı | 0,842 → 0,825 (−0,02, GA −0,10 … +0,07) | aynı |
| Stage 35 duyarlılık (sonradan, aynı görevler) | Medyan −%89, toplam −%51, 6/30 görevde daha pahalı, iddia kapsamı farkı −0,02 | `stage35/agent-sensitivity-*` |
| 12k evidence recall | Stage 33 held-out RRF 0,572, semantik 0,506. Stage 35 RRF 0,509, semantik 0,571. Hedef 0,75 tutmadı. | `offline-*` |
| Claude Code | Medyan girdi tokenı 1,27×; toolkit 1/15 çalıştırmada kullanıldı | `claude-code-ab-sonnet-*` |

Belgeler şu metrikleri birbirinden ayrı tutuyor:
- medyan ve toplam işlenen token;
- prompt ve completion tokenı;
- araç içi model tokenı (P koşulunda 0);
- iddia kapsamı ve "tüm iddialar" (tam cevap);
- evidence recall;
- uydurma vekili;
- model süresi.

Duvar saati süresinden yalnızca gözlem olarak söz ediliyor; hız iddiası yapılmıyor.

## README kontrol listesi

Gerekli 16 maddenin hepsi var:

| Madde | README'deki karşılığı |
|---|---|
| Ad | başlık |
| Değer önerisi | tanıtım cümlesi |
| Hedef kullanıcılar | "Who it is for" |
| Kullanım alanları | "Who it is for" |
| Kurulum | "Install" |
| Hızlı başlangıç | "Quick start" |
| MCP yapılandırması | iki örnek |
| Araç adları | "Tools" tablosu |
| Örnek sorgu | "Example" (demo) |
| Mimari | "How it works" ve mermaid diyagramı |
| Benchmark özeti | "Results" |
| Benchmark sınırlamaları | "Results" ve "Limitations" |
| Güvenlik | "Limitations" ve `docs/SECURITY.md` bağlantısı |
| Sorun giderme | `docs/TROUBLESHOOTING.md` bağlantısı |
| Katkı | "Development" ve `CONTRIBUTING.md` |
| Lisans | "License" |

README'de rozet, yıldız, indirme sayısı veya referans gibi uydurma içerik yok.

## Doğrulanan komutlar

| Komut | Sonuç |
|---|---|
| `uv sync --frozen` | Temiz klonda doğrulandı |
| `scripts/validate_mcp_tools.py` | 72/72; temiz klonda `--skip-semantic` ile 68/68 |
| `scripts/demo.py` | Çalıştı; retrieval kayıtlı çalıştırmayla aynı |
| `developer-toolkit-mcp` | Wheel kurulumunda `--version` ve `--help` çalıştı |
| `uv run ruff check …`, `pytest` | Geçti |

**Doğrulanmayanlar:** `claude mcp add` komutu ve `uv tool install .` bu aşamada çalıştırılmadı [DOĞRULANMADI]. `pip install .` yerine wheel kurulumu sınandı.

## Bilinen küçük eksik

PyPI'da README'deki göreli bağlantılar (`docs/...`) çalışmaz. PyPI yayını şu an planlanmadığı için engel değil.
