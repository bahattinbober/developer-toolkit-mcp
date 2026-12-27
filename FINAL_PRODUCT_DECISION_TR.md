# Nihai ürün kararı (Aşama 32.2)

Tarih: 2026-12-27.

**Birincil öneri: C — Yerel modellere ve güçlü native depo araçları olmayan MCP istemcilerine yeniden konumlanmak.**

Bu öneri dar tutuluyor:
- Ana araç `get_task_context`.
- Önerilen maruziyet: istemcinin kendi araçları + yalnızca `get_task_context`.
- Yeni özellik geliştirme önerilmiyor. Bundan sonraki iş, kanıtın bağımsızlaştırılması ve bakım.

Öneri, harcanan emeğe değil, ölçülen sonuçlara dayanıyor.

## 1. Kanıt özeti

Etiketler: **[Ölçüldü]** bu programda veya rc1'de ölçüldü. **[Tahmin]** hesaplama veya varsayıma dayanıyor. **[Hipotez]** test edilmedi.

| Bulgu | Değer | Etiket |
|---|---|---|
| Claude Code (Sonnet 5.5), 15 görev, toolkit'li ve toolkitsiz | Kanıt recall'u 0,95 (built-in), 0,92 (built-in+toolkit), 0,94 (yalnızca toolkit); token tasarrufu yok, B'de girdi tokenı 1,27× | [Ölçüldü, rc1] |
| Bağlam motoru, final held-out, 12k bütçe | A0 0,528 · RRF 0,648 · A2 0,704; 0,85 hedefi tutmadı | [Ölçüldü] |
| Başka ifadeyle yazılmış sorgular | Bütün konfigürasyonlarda −0,19 … −0,24 | [Ölçüldü, dev, n=15] |
| qwen3.5:4b, OpenJarvis, native ve toolkit | Esnek recall 0,02 → 0,35; prompt tokenı 19,8k → 5,9k (−%70); bağlam taşması 4 → 0 | [Ölçüldü, n=27/grup] |
| Yalnızca `get_task_context` maruziyeti | B ile aynı kalite, %21 daha az token; şema ≈327 token | [Ölçüldü] |
| İndeks maliyeti | OpenJarvis'te soğuk build 6,5 dk, sıcak 7 s, ≈0,5–0,6 GiB RSS | [Ölçüldü] |

## 2. Hedef kitleye göre değerlendirme

### 2.1 Claude Code

| Başlık | Değerlendirme |
|---|---|
| Kanıtlanan fayda | Yok. Kalite aynı veya biraz düşük, token tasarrufu yok. |
| Kanıtlanan dezavantaj | Şema yükü: 12 araçla +2 223 token. Model toolkit'i nadiren seçiyor (15 görevin 1'inde). İlk semantik çağrıda soğuk indeks gecikmesi. |
| Eksik kanıt | Yalnızca `get_task_context` maruziyeti ve çok büyük depolar Claude Code ile ölçülmedi. |
| Entegrasyon | Kolay: `claude mcp add`, stdio. |
| Performans | Ollama ve yerel gömme gerekiyor. |
| Alternatifler | Built-in Read, Grep ve Glob çok güçlü. Frontier model aramayı zaten iyi yönetiyor. |
| Bakım | MCP SDK sürümleri, Ollama. |
| Sonuç | Bu kitle için hedef bırakılmalı. A seçeneği (token optimizasyonu) bu nedenle önerilmiyor. |

### 2.2 OpenJarvis

| Başlık | Değerlendirme |
|---|---|
| Kanıtlanan fayda | qwen3.5:4b ile kanıt recall'u ve sembol recall'u belirgin biçimde arttı; prompt tokenı %70 düştü; başarısızlıklar ortadan kalktı. |
| Kanıtlanan dezavantaj | Medyan süre +5–8 s. Mutlak kalite düşük (≈0,35). İki cross-module görevde hiçbir grup başarılı olmadı. |
| Eksik kanıt | Native tarafta grep aracı olan bir temelle karşılaştırma; başka depo ve modeller; held-out görevlerle ajan testi. |
| Entegrasyon | Orta. `developer-toolkit-mcp.json` + `include_tools`; harness hazır. |
| Performans | Soğuk indeks ilk çağrıda dakikalar sürüyor; önceden ısıtılması gerekiyor. |
| Alternatifler | OpenJarvis'e native bir grep veya glob aracı eklemek. Bu, farkın bir kısmını kapatabilir [Hipotez]. |
| Bakım | OpenJarvis araç yükleme davranışı değişirse probe ve testler güncellenmeli. |

### 2.3 Küçük yerel kodlama modelleri

| Başlık | Değerlendirme |
|---|---|
| Kanıtlanan fayda | 2.2 ile aynı. Tek çağrıda sınırlı ve yapılandırılmış bağlam, küçük modelin araç döngüsünü yönetme yükünü kaldırıyor. |
| Kanıtlanan dezavantaj | Kalite, bağlam motorunun ≈0,5–0,7 kapsamıyla sınırlı. Doğal dilde, sembol adı içermeyen sorularda düşüyor. |
| Eksik kanıt | Başka küçük modeller (7–14B), başka ajan çerçeveleri, gerçek kullanıcı görevleri. |
| Entegrasyon | MCP destekleyen her yerel ajan. |
| Alternatifler | Aider'ın repo map yaklaşımı, IDE dil sunucuları, çerçevelerin kendi RAG çözümleri. Bunlarla karşılaştırma yapılmadı. |
| Sonuç | Kanıtın en güçlü olduğu kitle. Önerinin merkezi bu. |

### 2.4 Güçlü native depo araçları olmayan MCP istemcileri

| Başlık | Değerlendirme |
|---|---|
| Kanıtlanan fayda | OpenJarvis bu sınıfa giriyor (grep veya glob yok). Fayda orada ölçüldü. |
| Eksik kanıt | Başka istemciler test edilmedi. |
| Entegrasyon | stdio MCP, `DEVTOOLKIT_TOOLS` ile araç seçimi. |
| Sonuç | C'nin ikinci ayağı; bugünkü kanıt tek istemciden geliyor. |

### 2.5 Büyük depo navigasyonu

| Başlık | Değerlendirme |
|---|---|
| Kanıtlanan fayda | Sınırlı. En büyük test deposu OpenJarvis: 6 198 sembol, ≈1 450 Python dosyası. |
| Kanıtlanan dezavantaj | Soğuk indeks doğrusal büyüyor (OpenJarvis 6,5 dk). Kapsam bütçeyle değil sıralama kalitesiyle sınırlı. |
| Eksik kanıt | 10k+ dosyalı depolar, artımlı indeksleme, birden çok dil (şu an yalnızca `.py`). |
| Sonuç | Kanıtlanmış bir avantaj yok. B seçeneği bu kullanım için önerilmiyor. |

### 2.6 Salt-okunur kod zekâsı

| Başlık | Değerlendirme |
|---|---|
| Kanıtlanan fayda | Araçlar salt-okunur, sınırlı ve deterministik; çıktılar kesilme bayraklarıyla geliyor. MCP doğrulaması 80/80. |
| Eksik kanıt | Analiz modüllerinin çoğu (AST, karmaşıklık, bağımlılık grafiği, etki) MCP'ye açık değil; değerleri ölçülmedi. |
| Alternatifler | LSP sunucuları, ctags, sourcegraph tarzı araçlar. |
| Sonuç | Bir kalite özelliği, tek başına ürün gerekçesi değil. |

### 2.7 Güvenlik bilinçli depo erişimi

| Başlık | Değerlendirme |
|---|---|
| Kanıtlanan fayda | Bileşen bazında O_NOFOLLOW, symlink reddi, hassas ve yok sayılan dosya hariç tutma, boyut sınırları, çalışma alanı sınırı. Testlerle zorlanıyor. Shell erişimi yok. Yerel modelde, `shell_exec` gerektirmeden kod okumayı mümkün kılıyor. |
| Kanıtlanan dezavantaj | Bağımsız bir güvenlik denetimi yapılmadı. |
| Sonuç | C seçeneği için güçlü bir destekleyici argüman: küçük bir yerel ajana shell yerine sınırlı ve salt-okunur bir bağlam aracı vermek. |

## 3. Seçenekler

| Seçenek | Değerlendirme |
|---|---|
| A. Token optimizasyonuna devam | **Reddedildi.** Claude Code'da tasarruf ölçülmedi. Bağlam motoru 0,85 hedefine ulaşmadı. Üç döngü, doğrulamaya taşınan kazanç üretmedi. |
| B. Belirli bir depo zekâsı kullanım alanına daralmak | Kısmen C'nin içinde. Büyük depo navigasyonu ve salt-okunur analiz için ayrı bir avantaj kanıtı yok. |
| **C. Yerel modellere ve MCP istemcilerine yeniden konumlanmak** | **Seçildi.** Ölçülmüş ve anlamlı tek fayda burada var (p ≈ 0,016, 9 görev). Güvenlik özellikleri bu kitleye uyuyor. |
| D. Portföy projesi olarak korumak | C ile birlikte geçerli bir yan sonuç. Kanıtlı ve dürüst raporlanmış bir negatif sonuç da içeriyor. |
| E. Bakım moduna geçmek | C'nin önerdiği iş biçimi zaten buna yakın: yeni özellik yok; kanıt ve dokümantasyon. |

## 4. Önerilen sonraki adımlar (onay gerektirenler işaretli)

1. **README ve konumlandırma.**
   - Toolkit'i "küçük yerel modeller ve native depo aracı olmayan MCP istemcileri için sınırlı ve güvenli bağlam aracı" olarak tanımla.
   - Claude Code'da token tasarrufu iddiası yapma (zaten yapılmıyor).
   - Önerilen ayarı belgele: `DEVTOOLKIT_TOOLS=get_task_context` (gerekirse `extract_source` ile birlikte).
2. **Varsayılanlar değişmesin.**
   - A2 ve odak paketleme deneysel kalsın. A2'nin held-out üstünlüğü depolar arasında tutarsız; doğrulama seti de daha önce görülmüştü.
   - RRF'nin semantikten daha sağlam olduğu (doğrulama +0,10, held-out +0,12) not edilsin. Varsayılanı değiştirmek, yeni bir held-out seti gerektirir.
3. **Bağımsız kanıt.**
   - Başka bir kişinin yazdığı görevlerle küçük bir held-out seti.
   - Grep aracı olan bir native temelle (örneğin OpenJarvis'e eklenmiş yerel bir `grep` aracıyla) yerel ajan testi. OpenJarvis'te değişiklik gerektirir; sahibinin kararı.
4. **Ücretli doğrulama: önerilmiyor.** Claude Code'da faydanın değişmesini beklemek için bir neden yok. Aşağıdaki protokol, sahibi isterse diye hazırlandı. **Onay olmadan çalıştırılmayacak.**

## 5. Önerilen ücretli doğrulama protokolü (ÇALIŞTIRILMADI)

| Başlık | İçerik |
|---|---|
| Amaç | Yerel modelde görülen "yalnızca `get_task_context`" maruziyet etkisinin Claude Code'da da görülüp görülmediğini test etmek. |
| Görevler | 18 Aşama 31 held-out görevi (3 depo). Retrieval değerlendirmesinde bir kez kullanıldı; ajan testinde ilk kez. |
| Koşullar | A: built-in Read/Grep/Glob. D: built-in + yalnızca `get_task_context`. C: yalnızca toolkit (4 kod aracı). |
| Tekrar | 2 → 18 × 3 × 2 = 108 çalıştırma. |
| Model | Claude Sonnet 5.5 (rc1 A/B ile aynı), `claude -p --strict-mcp-config`. |
| Beklenen token | rc1'de çalıştırma başına medyan ≈40–50k girdi tokenı (büyük kısmı önbellek okuması) → toplam ≈5M girdi tokenı. [Tahmin] |
| Tahmini maliyet | rc1'de 45 çalıştırma ≈2,01 USD (≈0,045 USD/çalıştırma) → **≈5 USD** (±%50). [Tahmin; abonelik kotası sınırsız ya da ücretsiz varsayılmıyor] |
| Tahmini süre | Çalıştırma başına ≈1 dk → ≈2 saat. [Tahmin] |
| Başarı ölçütü (ön kayıtlı) | D'nin A'ya göre kanıt recall'unda ≥ −0,02 ve medyan girdi tokenında ≤ 0,90× olması. Bunlardan biri tutmazsa Claude Code için negatif sonuç kesinleşir. |
| Neden ücretli | Claude Code davranışı yerelde simüle edilemez. Ancak rc1 sonucu nedeniyle beklenen bilgi değeri düşük. |
