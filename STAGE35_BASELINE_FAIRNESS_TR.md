# Aşama 35.1 — Taban çizgisi adilliği ve tur bütçesi

Tarih: 2026-12-28. Bütün sayılar **ÖLÇÜLDÜ**; kaynakları tablolarda.

## 1. Taban çizgisi neden yeniden değerlendirildi?

Stage 33'teki güçlü native taban çizgisi B'nin üç olası karıştırıcısı vardı:

1. **Tur sınırı.** B, 10 tur sınırına 30 görevin 17'sinde ulaştı. Daha fazla tur verilse sonuç değişebilirdi.
2. **Bağlam yönetimi yoktu.** Uzun oturumlarda 16k bağlam penceresi doluyordu.
3. **Tanım bulma aracı yoktu.** Bir sembolü bulmak için regex grep yazmak gerekiyordu.

## 2. Yeni taban çizgisi N

`benchmarks/stage35_agent.py`, `StrongNativeTools`.

| Özellik | Stage 33 B | Stage 35 N |
|---|---|---|
| `list_dir`, `glob`, regex `grep`, satır aralıklı `read_file` | var | var |
| `find_definition(name)` (`def`/`class` araması, nokta ayracı ve önek desteği, en fazla 50 sonuç) | yok | **var** |
| Bağlam yönetimi (pencere %75 dolunca, son 2 hariç eski araç çıktıları yer tutucuyla değişir) | yok | **var** (P koşulunda da) |
| Tur bütçesi | 10 | 10 ve **30** |
| Model, bağlam, çıktı sınırı, sıcaklık, araç çıktısı sınırı | ortak | ortak |

Gerekçesiz bir zayıflatma yapılmadı. Bütün koşullar aynı sistem promptunu, aynı araç çıktısı sınırını (12 000 karakter) ve aynı zaman aşımı formülünü kullanıyor. P = N + üretim `get_task_context`.

## 3. Tur bütçesi ablasyonu

Model: `qwen3.5:4b`. Etkili örneklem 30 görev; her hücre belirlenimci olarak birer kez çalıştırıldı.

### 3a. Keşif: Stage 33 dev + val (30 görev, daha önce kullanılmış setler)

Kaynak: `benchmarks/results/stage35/agent-explore-4b-summary.json`.

| Hücre | İddia kapsamı | Tüm iddialar | Esnek kanıt | Uydurma | Medyan token | p90 token | Ort. çağrı | Medyan s |
|---|---|---|---|---|---|---|---|---|
| N10 | 0,667 | 0,333 | 0,456 | 0,23 | 35 139 | 70 650 | 7,7 | 19,2 |
| N30 | 0,761 | 0,467 | 0,500 | 0,23 | 64 793 | 233 314 | 14,8 | 25,6 |
| P10 | 0,772 | 0,433 | 0,508 | 0,27 | 6 227 | 55 678 | 3,5 | 12,7 |
| P30 | 0,797 | 0,433 | 0,531 | 0,23 | 6 227 | 170 227 | 6,1 | 12,1 |

Eşleşik karşılaştırmalar (N30'a göre):
- **N10 − N30:** iddia kapsamı −0,094 (GA −0,20 … 0,00).
- **P30 − N30:** +0,036 (GA −0,058 … +0,136).

Bu setlerde native taban çizgisine 30 tur vermek kapsamı artırdı, ama tokenı yaklaşık 1,8 katına çıkardı. P ise N30 düzeyinde kapsamı N30'un medyan tokenının yaklaşık %10'uyla verdi.

### 3b. Doğrulayıcı: yeni Stage 35 seti (30 görev, ön kayıtlı)

Kaynak: `benchmarks/results/stage35/agent-confirm-summary-4b.json`; ham veri `agent-confirm-20261227.jsonl`.

| Hücre | İddia kapsamı | Tüm iddialar | Esnek kanıt | Katı kanıt | Uydurma | Medyan token | Ort. token | p90 token | Ort. çağrı | Medyan tur | Zorunlu son tur |
|---|---|---|---|---|---|---|---|---|---|---|---|
| N10 | 0,833 | 0,533 | 0,539 | 0,303 | 0,33 | 31 143 | 35 159 | 71 446 | 7,4 | 9,5 | 13/30 |
| N30 | 0,842 | 0,500 | 0,531 | 0,209 | 0,37 | 39 670 | 77 150 | 276 681 | 12,5 | 9,5 | 6/30 |
| P30 | 0,825 | 0,467 | 0,481 | 0,186 | 0,33 | 6 339 | 42 053 | 188 901 | 6,6 | 2 | 3/30 |

Eşleşik karşılaştırmalar (N30'a göre):

| Fark | İddia kapsamı | Toplam token | Uydurma | Süre (s) |
|---|---|---|---|---|
| N10 − N30 | −0,008 (GA −0,042 … +0,025) | −41 991 (GA −69 071 … −18 524) | −0,033 | −6,3 |
| P30 − N30 | −0,017 (GA −0,100 … +0,067; kazanç/kayıp/beraberlik 9/11/10; d_z −0,07) | −35 097 (GA −65 001 … −4 500) | −0,033 (GA −0,167 … +0,100) | −5,9 (GA −11,5 … −0,3) |

Token dağılımı (P30 / N30):

| Ölçü | Değer |
|---|---|
| Medyanların oranı | **0,16** |
| Toplam tokenların oranı | **0,55** |
| Görev başına oranların medyanı | **0,66** |
| P'nin daha fazla token kullandığı görev | **11/30** |

Taşma: hiçbir koşulda yok. Araç içi model tokenı: 0 (P, ek model çağrısı yapmıyor).

## 4. Yorum

1. **Tur bütçesi karıştırıcısı.** Yeni sette N10 ile N30 iddia kapsamında eşit. Keşif setlerinde 30 tur yardımcı oldu. Yani Stage 33'teki avantajın bir kısmı gerçekten tur sınırından geliyor olabilir. Ancak native tabana daha fazla tur vermek token farkını kapatmıyor, büyütüyor.
2. **Yeni sette doğruluk farkı yok.** P30'un iddia kapsamı N30'la istatistiksel olarak ayırt edilemiyor (−0,017). Ön kayıtlı eşdeğersizlik ölçütü (GA alt sınırı ≥ −0,05) **sağlanmadı**: alt sınır −0,10. Yani "doğruluk düşmüyor" da kanıtlanmış değil. Stage 33'teki doğruluk artışı (+0,14) yeni sette tekrarlanmadı.
3. **Token azalması tipik görevde gerçek, ama dağılımı geniş.**
   - P'nin medyanı 6,3 bin; görevlerin yarısından fazlası 2 turda bitiyor.
   - Buna karşılık 11 görevde P daha fazla token kullandı. Örneğin `httpx_env_proxy_routing` görevinde P 277 bin token harcadı (31 tur), N 78 bin.
   - Model bağlamı aldıktan sonra da gezinmeye devam ettiğinde maliyet native tabanı aşabiliyor.
   - Toplamda P, N30'un tokenının %55'ini kullandı.
4. **Bu sette taban çizgisi Stage 33'e göre daha verimli.** N30'un medyanı 39,7 bin; Stage 33'te B için 36,1 bin ölçülmüştü, ama burada 30 tur var. Nedenleri `find_definition`, bağlam yönetimi ve daha küçük depolar (testler hariç 7–13 bin Python satırı; Stage 33 depoları: OpenJarvis 183 bin, Celery 45 bin, MCP SDK 22 bin).
5. **Halka açık kütüphane etkisi.** httpx, Starlette ve Click iyi bilinen kütüphaneler; modeller bunları kısmen ezbere biliyor olabilir. 8B'nin araç kullanmadan verdiği cevaplar iddia kapsamında 0,27 aldı, yani anahtar kelime puanı depoya özgü ayrıntı gerektiriyor. Yine de bu etki dışlanamaz.

## 4a. Sonradan bulunan kusur: literal `grep` ve duyarlılık analizi

Native `grep` aracı varsayılan olarak literal arama yapıyordu. 4B, `a|b` desenlerini `regex=true` vermeden gönderdi ve bunlar hep "(no matches)" döndü: yeni sette 219 çağrının 123'ü, Stage 33 held-out'ta 239 çağrının 121'i. Kusur protokol sapması 2 olarak kayda geçirildi ve regex varsayılanıyla yeniden ölçüldü.

Kaynak: `benchmarks/results/stage35/agent-sensitivity-regexgrep-20261228.jsonl` ve `agent-sensitivity-regexgrep-summary.json`. Kurulum: `--regex-grep`, 4B, N30 ve P30, yeni set; 60 çalıştırma, hepsi tamamlandı [ÖLÇÜLDÜ].

| | N30, regex grep | P30, regex grep |
|---|---|---|
| İddia kapsamı | 0,867 | 0,850 |
| Tüm iddialar | 0,633 | 0,533 |
| Esnek kanıt | 0,548 | 0,480 |
| Uydurma | 0,37 | 0,27 |
| Medyan token | 61 857 | 6 758 |
| Ortalama token | 90 227 | 44 131 |
| p90 token | 228 723 | 262 142 |
| Medyan süre | 20,2 s | 11,4 s |

- **Kusur giderildi.** Boş dönen grep çağrısı 115 çağrıda 14'e indi (önce 219 çağrıda 123'tü). Native tabanın iddia kapsamı 0,842'den 0,867'ye çıktı. Token maliyeti de arttı.
- **P30 − N30 farkları:**
  - İddia kapsamı −0,017 (GA −0,100 … +0,067). Ön kayıtlı sonuçla aynı.
  - Uydurma −0,10 (GA −0,30 … +0,10).
  - Toplam token −46 096 (GA −69 501 … −24 299).
  - Süre −8,6 s (GA −13,8 … −3,3).
- **Token oranları:**
  - medyanlar −%89;
  - toplamlar −%51;
  - görev başına oranların medyanı 0,42;
  - P'nin daha pahalı olduğu görev 6/30.
- **Sonuç.** Literal `grep` kusuru toolkit lehine bir yanlılık yaratmamış. Native taban güçlendirilince doğruluk farkı aynı kaldı ve token azalması büyüdü. Ürün iddiası daha temkinli olan ön kayıtlı rakamlarla yazıldı: medyan −%84, toplam −%45.

## 5. Sınırlamalar

- Tek model (4B) doğrulayıcı; n = 30.
- Puanlama anahtar kelime vekili ile yapıldı; ikincil puanlama LLM hakem.
- Süre ölçümü yerel modelin süresi, bulut maliyeti değil.
- Etkili örneklem görev sayısı; tekrarlar ayrı örnek sayılmadı.
