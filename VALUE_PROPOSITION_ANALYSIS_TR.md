# Değer önermesi kök neden analizi — Claude Code A/B/C sonuçları

Tarih: 2026-12-27 · Durum: `v1.0.0rc1`, dal `release/v1.0-completion` @ `37701ba`. Kod değişmedi. Merge, push ya da etiket yapılmadı.

## 0. Yöntem ve veri kaynakları

Bu analizde yeni bir ajan benchmark'ı çalıştırılmadı. Kullanılan veriler:

- **Ham çalıştırmalar:** `benchmarks/results/claude-code-ab-sonnet-20261227.jsonl` ve `claude-code-c-sonnet-20261227.jsonl` (45 çalıştırma, Sonnet 5.5, 15 geliştirme görevi).
- **Bağlam motoru çevrimdışı sonuçları (aynı 15 görev):** `rc1-ojdev-A0-20261227.json`, `s3010-ojsupp-A0-20261206.json`, `s3010-celdev-A0-20261206.json`.
- **Yeni ölçüm — sabit istek yükü:** araç çağırmayan, tek turluk 7 adet `claude -p "Reply with exactly: OK"` çağrısı (Sonnet; toplam ~0,11 $ liste fiyatı tahmini). Bu çağrılar araç şemalarının ve sistem isteminin token maliyetini **doğrudan** ölçer; ajan davranışı ölçmez.
- **OpenJarvis pilotu:** `agent-pilot-20261206T120521Z-report.md` (qwen3.5:4b, 9 çalıştırma).

Okurken dikkat:
- Token sayıları Claude Code'un `usage` alanından alındı.
- "Karakter" ifadesi geçen yerler token değildir.
- n=15 ve hücre başına tek çalıştırma var. Görev başına farklar tek tek anlamlı değildir; aşağıda yalnızca tutarlı örüntüler yorumlandı.

## 1. Claude Code araçlarımızı neden 15 görevin yalnızca 1'inde seçti?

Doğrudan neden gözlenemiyor (modelin karar gerekçesi kayıtlı değil). Ancak kanıtlar dört nedenin birlikte etkili olduğunu gösteriyor.

**1. Yerleşik araçlar bu görevlerde zaten yeterince iyi; çözülecek bir acı yok.**
- A koşulu (yalnızca Read/Grep/Glob) kanıt aralıklarının **%95**'ini buldu.
- Medyanda **5 araç çağrısı** ve **28,7k** giriş token'ı kullandı.
- Hiç tanımlayıcı içermeyen 9 doğal dil sorusunda da başarılı oldu (üç "natural language discovery" görevinin hepsinde 1,00). Model anahtar kelimeyi tahmin edip grep'liyor.
- Araç değiştirmek için bir başarısızlık sinyali yok.

**2. Yerleşik araçlar ayrıntılı kullanım talimatı taşıyor, bizimkiler bilinçli olarak tarafsız.**
- Ölçüm: araçsız istek 3.336 token. Read/Grep/Glob ile 6.023 token. Yani bu üç yerleşik araç **~2.690 token** tanım ve talimat taşıyor (araç başına ~900).
- Bizim 12 aracın toplamı ~2.220 token (araç başına ~185).
- Açıklamalarımız proje kuralı gereği "önce bunu kullan" türü yönlendirme içermiyor. Bu, deney adaletini koruyan doğru bir karar; ama sonucu, modelin alışık olduğu ve ayrıntılı talimatı olan araçları seçmesi.
- Modelin eğitimde Grep/Read kullanımını sık görmüş olması muhtemel. Bu doğrulanamayan bir çıkarımdır.

**3. Araçlarımızın yarısı yerleşik araçları kopyalıyor.**
- `search_code` ≈ Grep, `extract_source` ≈ Read.
- İki eşdeğer seçenek arasında model tanıdık olanı seçiyor.
- Ayırt edici araçlarımız `semantic_search` ve `get_task_context`.

**4. Ayırt edici aracın kalitesi, yerleşik gezinmeyi geçecek düzeyde değil (bkz. §5).**
Model `get_task_context`'i denese bile ortalamada kanıtın yalnızca bir kısmını alıp ek Read/Grep yapmak zorunda kalıyor. Tek B kullanımında (`oj_dev2_nl_session_history_cleanup`) tam olarak bu oldu: 1 `get_task_context` + 3 Read + 1 Grep yapıldı ve token kullanımı A'nın **üstüne** çıktı (61k'ya karşı 41k).

**Karşı kanıt.** C koşulunda yerleşik araç olmadığı için toolkit 15/15 kullanıldı. Ama ajan yine grep/read eşdeğerlerini seçti: `search_code` 35, `extract_source` 39, `get_task_context` 3, `semantic_search` 0 çağrı. Yani tercih yalnızca tanıdıklıkla açıklanamıyor; model yinelemeli ve kesin arama stratejisini tercih ediyor.

## 2. Sunucuyu eklemek medyan giriş token'ını neden %27 artırdı?

**Kök neden: araç tanımları her API isteğinde yeniden gönderiliyor.**

| Yapılandırma (tek tur, ölçüldü) | Giriş token | A'ya göre fark |
|---|---|---|
| Araçsız | 3.336 | −2.687 |
| A: Read/Grep/Glob | 6.023 | 0 |
| B: A + 12 toolkit aracı | 8.246 | **+2.223 (+%37)** |
| A + 4 kod aracı | 7.469 | +1.446 |
| A + `semantic_search` + `get_task_context` | 6.742 | +719 |
| A + yalnızca `get_task_context` | 6.507 | +484 |
| C: yalnızca 12 toolkit aracı | 5.894 | −129 |

- B'nin istek başına yükü +2.223 token. Bu yük, geçmişin (araç sonuçları) eklenmesiyle seyreliyor ve görev toplamında medyan +%27 olarak görünüyor.
- A'da toplam giriş token'ının çok büyük kısmı bu sabit önekten geliyor. Üst sınır tahmini %97'dir. `num_turns` her çalıştırmada araç çağrısı + 1'e eşit; paralel çağrılarda gerçek istek sayısı daha az olacağından gerçek pay daha düşük olabilir.
- Görevin içeriğinden bağımsız sabit maliyet baskın; araç sonuçlarının payı küçük.

**Maliyet ile token aynı şey değil.**
- Ek token'lar büyük ölçüde `cache_read` olarak geliyor (önbellek okuması liste fiyatının ~%10'u).
- Bu yüzden B'de medyan **maliyet** oranı 0,97 (değişmedi), giriş **token**'ı ise 1,27.
- Bağlam penceresi tüketimi gerçek bir maliyettir. Para maliyeti değişmedi. Abonelik kullanım limitlerine etkisi bilinmiyor.

## 3. MCP şema yükü ne kadar?

- 12 araç: istek başına **~2.220 token** (ölçüldü). JSON şema metni ~5,6k karakter.
- Araç başına ortalama ~185 token. En büyükleri `get_task_context` (~1,3k karakter), `search_code` (~1,0k) ve `extract_source` (~0,9k).
- Medyan 5–6 istekli bir görevde bu, görev başına ~11–13k ek token (çoğu önbellekten okunuyor).
- C koşulunda 12 aracımız (5.894) üç yerleşik araçtan (6.023) bile daha ucuz. Yani sorun araçlarımızın tek tek şişkin olması değil, **yerleşik araçların yanına eklenmeleri**.

## 4. Yalnızca `semantic_search` + `get_task_context` açmak yükü azaltır mı?

**Evet, ölçüldü:**
- 2 araç: +719 token (12 araca göre **%68 daha az**).
- Yalnızca `get_task_context`: +484 token (%78 daha az).
- Bu, mevcut `DEVTOOLKIT_TOOLS` ile kod değişikliği olmadan mümkün.

**Ama bu tek başına değer yaratmaz:**
- B'de toolkit 14/15 görevde hiç kullanılmadı. Yük %78 azalsa bile bu görevlerde sonuç "daha az kötü" olur: medyan token oranı tahminen ~1,05–1,08. Bu bir tahmindir; ölçülmedi.
- Fayda ancak araç seçildiğinde **ve** isabet ettiğinde oluşur. İkisi de şu an zayıf (§1, §5).

## 5. Bağlam motoru karmaşık, depo düzeyindeki görevlerde anlamlı avantaj sağlıyor mu?

**Hayır. Aksine, en zayıf olduğu yer tam da bu görevler.**

Aynı 15 görevde, kabaca eşit karakter miktarıyla karşılaştırma:

| | Ortalama kullanılan karakter | Kanıt aralığı isabeti |
|---|---|---|
| Claude'un kendi Grep/Read döngüsü (A) | 10,9k (araç sonuçları) | **0,95** |
| `get_task_context`, semantik, 12k bütçe (tek çağrı) | 11,5k | **0,57** (satır kapsamı 0,51) |

Bağlam motorunun bütçe ve yönteme göre satır kapsamı (aynı görevler): semantik 12k 0,51 · 24k 0,61 · BM25 0,49 · RRF 0,56 · lexical 0,28.

**Görev türüne göre (12k, semantik, kanıt isabeti):**
- Modüller arası izleme görevleri:
  - `oj_dev_pilot_cross_mcp_tool_loading` **0,00**
  - `oj_dev_cross_prompt_tokens_telemetry` 0,33
  - `oj_dev_cross_http_redirect_ssrf` 0,50
- Aynı görevlerde Claude: 0,80 / 1,00 / 1,00.
- Tam sembol ve tek dosyalı görevlerde motor iyi (Celery exact/security 1,00).

**Kök nedenler (çevrimdışı sonuçlardan):**

1. **Tek atışlık semantik benzerlik çağrı zincirini izleyemiyor.**
   - İzleme görevlerinde zincirin uzak halkaları sıralamada 150, 189 ya da hiç bulunamamış durumda (`check_ssrf`, `InstrumentedEngine.generate`, `TelemetryStore._on_event`).
   - Claude ise bir halkayı okuyup sonraki adı grep'liyor; yinelemeli gezinme bu görev türünde yapısal olarak üstün.

2. **Paketleme derinlik yerine genişlik seçiyor.**
   - Aday bulma çoğunlukla iyi: R@50 = 0,87, MRR = 0,73.
   - Ama 12k bütçe 5–12 dosyaya dağıtılıyor; kanıt ise genelde 1–2 dosyada.
   - Örnek: `cel_dev_large_apply_async_eager` hedefi **1. sırada**, ama kanıt kapsamı **0,00**. Büyük fonksiyonun ilgili bölgesi paketlenmiyor. A2 bu sorunu hedeflemişti ve başka görevlerde gerileme getirdi.

3. **Sorunun ifadesine duyarlılık.**
   - `oj_dev2_nl_session_history_cleanup` çevrimdışı (ham soruyla) 0,00 aldı.
   - C koşulunda ajan soruyu kendi sözcükleriyle yeniden yazınca tek çağrıda doğru kanıtı buldu: 17k token, A'da 41k (**−%58**).
   - Motor isabet ettiğinde kazanç büyük; ama isabet tutarsız.

## 6. Benchmark görevleri araç setinin hedeflediği sorunları temsil ediyor mu?

**Kısmen. Ve hedeflenen sorunun kendisi Claude Code için küçük olabilir.**

**Temsil eden yanlar:** kanıtı satır düzeyinde doğrulanmış gerçek sorular; 8 kategori (tam sembol, büyük fonksiyon, modüller arası iz, yapılandırma, hata/güvenlik, doğal dil); 1–4 dosyaya yayılan kanıt.

**Temsil etmeyen yanlar:**
- **Ölçek:** OpenJarvis 1.448, Celery 414 Python dosyası. Grep bu ölçekte anlık; "büyük depo" sorunu (yüz binlerce dosya, monorepo, çok dilli kod) test edilmiyor.
- **Görev türü:** hepsi "açıkla ve kaynak göster" türünde soru-cevap. Değişiklik yapma, hata ayıklama ya da çok adımlı geliştirme görevi yok. Uzun oturumlarda biriken bağlam (araç sonuçlarının tekrar tekrar okunması) ölçülmedi.
- **Zorluk:** Claude bu görevleri medyanda 5 çağrıyla çözüyor. Tavan etkisi var: A zaten 0,95 kanıt isabetinde.
- **Teorik tasarruf tavanı (tahmin):** mükemmel tek çağrılık erişim olsa bile istek sayısı en az 2'dir. Bu durumda medyan ~28,7k token'dan ~16,5k'ya iner (en fazla ~%42). Mevcut %57 isabetle bu tavana yaklaşmak mümkün değil.
- **Yazar yanlılığı:** setleri aracın geliştiricisi yazdı. Bu, sonuçları araç lehine çevirebilirdi; olumsuz sonuç bu yüzden daha da anlamlı.

## 7. Küçük yerel modeller ya da OpenJarvis bu araç setinden daha fazla yararlanır mı?

**Olası, ama kanıt zayıf ve bir tasarım kusuru var.**

**Lehine olan kanıtlar:**
- OpenJarvis pilotunda (qwen3.5:4b, 16k bağlam, araç başına 5 çağrı bütçesi, n=9) cevap verilen çalıştırma sayısı A'da 1/3, B'de 2/3, C'de 3/3 idi.
- Küçük modeller yinelemeli gezinmede zorlanıyor: üç çalıştırma maksimum tur sınırına takıldı.
- Dar bağlam ve çağrı bütçesi, tek çağrılık bağlamı değerli kılıyor.

**Aleyhine olan kanıtlar:**
- İddia puanında C (0,53) B'nin (0,59) altında. C'de 2 uydurma iddia var.
- Eksik bağlam (%57 isabet) küçük modeli uydurmaya itiyor. Pilotun 7. çalıştırması (modüller arası iz, yalnızca `get_task_context`) 1/5 puan aldı; bu, §5'teki 0,00 isabetle tutarlı.

**Tasarım kusuru:** pilotun A temeli bizim `search_code` + `extract_source` araçlarımızdı, OpenJarvis'in kendi araçları değil. OpenJarvis'te ayrı bir grep/glob aracı yok; yerel karşılıklar `file_read` ve `shell_exec`. Rekabetçi bir yerel temel test edilmedi.

**Sonuç:** Bu hedef kitle, Claude Code'dan daha umut verici. Ancak savunulabilir bir iddia için yeni ve önceden kaydedilmiş bir görev seti, tekrarlı çalıştırmalar ve rekabetçi bir yerel temel gerekiyor.

## 8. Projenin yerleşik Read/Grep/Glob araçlarına karşı savunulabilir bir avantajı var mı?

| Olası avantaj | Kanıt durumu |
|---|---|
| Claude Code'da daha az token / çağrı | **Yok.** B: medyan 1,27× token; C: 0,99×, maliyet 1,18× |
| Daha iyi kanıt bulma | **Yok.** Tek atışlık motor 0,57, Claude'un kendi döngüsü 0,95 |
| Doğal dil keşfi | **Kanıtlanmadı.** Claude NL görevlerinde zaten 1,00; tek olumlu örnek anekdot düzeyinde (−%58) |
| Yerel dosya aracı olmayan MCP istemcileri için kod erişimi (ör. masaüstü sohbet istemcileri) | **Kısmen kanıtlandı.** C'de kalite yerleşik araçlarla eşdeğer; üstünlük değil, *ikame* değeri |
| Güvenli, salt okunur, çalışma alanına hapsedilmiş erişim (symlink/sır/yok sayılan dizin koruması, sınırlı çıktı) | **Kanıtlandı** (80/80 güvenlik ve uç durum kontrolü). Rakip araçlara göre karşılaştırmalı ölçülmedi |
| Küçük yerel modeller | **Yönsel, n=9**, rekabetçi temel yok |

**Dürüst değerlendirme:** Güçlü bir modelle ve yerleşik araçlarla çalışan Claude Code'a karşı savunulabilir bir avantaj **yok**. Savunulabilir olan iki şey var: (a) yerel kod aracı olmayan istemciler için güvenli bir ikame; (b) kanıtlanması gereken bir hipotez olarak küçük yerel modeller.

## 9. Önerilen deneyler (en fazla üç)

Sıralama ölçütleri: beklenen fayda, uygulama eforu, başarı olasılığı. Hiçbiri koşulları toolkit lehine çevirmiyor. Hepsi **önceden kaydedilecek** ve **yeni bir held-out set** kullanacak.

### Deney 1 — Çevrimdışı erişim kalite kapısı (ajansız, ucuz) · **önerilen ilk adım**

- **Soru:** Tek atışlık bağlam motoru, yerleşik gezinmenin kanıt isabetine (~0,9) yaklaşabilir mi? Yaklaşamazsa, hiçbir ajan deneyi Claude Code için olumlu sonuç veremez.
- **Yöntem:**
  - Mevcut deneysel seçenekleri (A2, "sığıyorsa sembolün tamamı" varyantı, derinlik öncelikli paketleme) önceden kayıtlı bir eşikle karşılaştır.
  - Ölçüt: 8k–12k bütçede kanıt aralığı isabeti ve satır kapsamı.
  - Veri: geliştirme setlerinde ayar yapılır; karar yeni, dondurulmuş bir held-out sette verilir.
  - Eşik önerisi (önceden sabitlenmeli): 12k'da isabet ≥ 0,85, hiçbir kategoride gerileme ≥ 0,2 değil.
- **Fayda:** yüksek; sonraki tüm kararları belirler. **Efor:** düşük–orta (altyapı hazır; yeni held-out set yazmak gerekir). **Başarı olasılığı:** düşük–orta. Mevcut en iyi semantik 24k bile 0,61; modüller arası izlerde yapısal sınır var.
- **Maliyet:** yalnızca yerel hesaplama, Claude kullanımı yok.

### Deney 2 — Hedef kitle testi: küçük yerel model + rekabetçi yerel temel (OpenJarvis)

- **Soru:** qwen3.5:4b, OpenJarvis'in kendi araçlarıyla (`file_read` + `shell_exec` üzerinden grep) çalışırken `get_task_context` eklemek doğruluğu ve tamamlanma oranını artırır mı?
- **Yöntem:**
  - Koşullar: yerel temel / yerel + `get_task_context` / yerel + `semantic_search` + `get_task_context`.
  - ≥ 12 yeni görev, görev başına 3 tekrar, Latin kare sıralama.
  - Önceden kayıtlı iddia rubriği; uydurmalar ayrıca sayılır. Döngü koruması ve bağlam ayarları her koşulda aynı.
- **Fayda:** yüksek (yeni hedef kitleyi doğrular ya da çürütür). **Efor:** orta (izolasyon, prob ve pilot altyapısı hazır; rubrikli görev yazımı gerekir). **Başarı olasılığı:** orta. Pilot yönsel olarak olumlu, ama eksik bağlam küçük modelde uydurmayı artırabilir.
- **Maliyet:** Claude kullanımı yok; yalnızca yerel GPU/CPU süresi.
- **Ön koşul:** yerel temelin gerçekten rekabetçi olduğu, temel koşul önce tek başına çalıştırılarak doğrulanmalı.

### Deney 3 — Claude Code minimum yük testi (B′), yalnızca Deney 1 kapıyı geçerse

- **Soru:** Yük en aza indirildiğinde (yalnızca `get_task_context`, +484 token) ve görevler gerçekten depo düzeyinde olduğunda Claude Code'da net fayda oluşur mu?
- **Görevler:** tanımlayıcı içermeyen, çok dosyalı ve değişiklik planı gerektiren görevler; mümkünse daha büyük bir depoda (indirme gerekirse onay alınmalı).
- **Koşullar:** A (yerleşik) / B′ (yerleşik + `get_task_context`). Aynı istem, toolkit'ten söz edilmiyor, görev başına 3 tekrar.
- **Fayda:** orta (asıl değer önermesinin tek doğrudan testi). **Efor:** orta. **Başarı olasılığı:** düşük; araç seçimi 1/15 idi ve motor izleme görevlerinde zayıf.
- **Maliyet:** tahminen 3–6 $ liste fiyatı.

**Önerilmeyen:** açıklamalara "önce bu aracı kullan" yazmak ya da istemde toolkit'i anmak. Bu, koşulları yapay olarak toolkit lehine çevirir. Proje kuralı da bunu yasaklıyor.

## 10. Objektif öneri

**Öneri: hedef kitleyi değiştir ve ürünü yeniden konumlandır. Claude Code için token tasarrufu optimizasyonunu durdur.**

1. **Claude Code optimizasyonunu durdurun.** Ölçülen veriler (araç seçimi 1/15, %57'ye karşı %95 kanıt isabeti, şema yükü, tasarruf tavanı ~%42) bu hedefte kısa vadede savunulabilir bir avantaj üretilemeyeceğini gösteriyor. Deney 3'ü yalnızca Deney 1 kapıyı geçerse çalıştırın.
2. **Yeniden konumlandırın:** "Yerel kod aracı olmayan MCP istemcileri ve yerel modeller için güvenli, salt okunur, çalışma alanına hapsedilmiş Python kod erişimi; isteğe bağlı yerel semantik arama ile." Bu iddia bugün kanıtlanmış durumda: işlevsellik ve güvenlik doğrulandı, C'de yerleşik araçlarla eşdeğer kalite ölçüldü. README zaten tasarruf iddiasında bulunmuyor.
3. **Hedef kitle hipotezini test edin:** Deney 1 (ucuz kapı) ve Deney 2 (küçük yerel modeller). Deney 2 rekabetçi bir temele karşı olumlu çıkarsa geliştirmeye o kitle için devam edin.
4. **Durma kriteri:** Deney 1 eşiği tutturamaz **ve** Deney 2 yerel temele karşı fayda göstermezse bağlam motoru geliştirmesini durdurun. Projeyi güvenli kod erişimi sunucusu olarak bakım moduna alın: mevcut `v1.0.0rc1` bu haliyle yayınlanabilir; deneysel bağlam motoru kodu deneysel kalır.

`v1.0.0rc1` hakkındaki karar (merge, push, etiket) sahibe aittir. Bu analiz, yayınlanacaksa ürünün yukarıdaki 2. maddedeki dar ve kanıtlanmış iddiayla konumlandırılmasını öneriyor.
