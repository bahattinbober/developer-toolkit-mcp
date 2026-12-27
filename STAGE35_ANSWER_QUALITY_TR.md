# Aşama 35.3 — Cevap kalitesi

Tarih: 2026-12-28. Set: `benchmarks/grounded_tasks_stage35_eval.json`, 30 görev, dondurulmuş ve ön kayıtlı. Bütün sayılar **ÖLÇÜLDÜ**.

## 1. Kullanılan yöntemler

| Yöntem | Ne ölçer | Kaynak |
|---|---|---|
| İddia kapsamı | Gerekli iddiaların anahtar kelime gruplarının cevapta geçme oranı | `stage33_scoring.claim_coverage` |
| Tüm iddialar | Cevap bütün iddiaları karşılıyor mu (tam cevap oranı) | aynı |
| Kanıt geri çağırımı (esnek ve katı) | Cevabın atıf yaptığı dosya ve satırlar etiketli kanıt bölgeleriyle örtüşüyor mu | `stage33_scoring` |
| Uydurma vekili | Var olmayan dosya, satır veya tanımlayıcı atfı; belirlenimci kontrol (Stage 35 düzeltmesi) | `stage33_scoring.hallucination` |
| Kaçınma | "Kod bunu yanıtlamıyor" türü cevaplar | aynı |
| Kör LLM hakem | Her referans iddia için desteklenmiş, çelişkili veya yok etiketi; ayrıca yanlış ifade sayısı | `benchmarks/stage35_judge.py` (`qwen3:4b`, sıcaklık 0, tohumlu rastgele sıra, koşul gizli) |
| İnsan incelemesi | **Yapılmadı.** Paket hazır: `STAGE35_HUMAN_REVIEW_PACKET.md` (12 görev, kör A/B, boş puan alanları) | sahibin görevi |

## 2. Sonuçlar, `qwen3.5:4b`

| Hücre | İddia kapsamı | Tüm iddialar | Esnek kanıt | Katı kanıt | Uydurma | Kaçınma | Hakem: desteklenen | Hakem: çelişki/görev | Hakem: yanlış ifade/görev |
|---|---|---|---|---|---|---|---|---|---|
| N10 | 0,833 | 0,533 | 0,539 | 0,303 | 0,33 | 0,03 | — | — | — |
| N30 | 0,842 | 0,500 | 0,531 | 0,209 | 0,37 | 0,00 | 0,942 | 0,13 | 0,07 |
| P30 | 0,825 | 0,467 | 0,481 | 0,186 | 0,33 | 0,00 | 0,925 | 0,13 | 0,13 |

Eşleşik P30 − N30 farkları (bootstrap %95 GA):

| Ölçüt | Fark | %95 GA | Kazanç/kayıp |
|---|---|---|---|
| İddia kapsamı | −0,017 | −0,100 … +0,067 | 9/11 |
| Hakem: desteklenen | −0,017 | −0,075 … +0,042 | 2/3 |
| Esnek kanıt | −0,050 | −0,253 … +0,152 | — |
| Uydurma | −0,033 | −0,167 … +0,100 | — |

`insufficient_evidence` kategorisi (3 görev, istenen özellik depoda yok):

| | N30 | P30 |
|---|---|---|
| İddia kapsamı | 0,833 | 0,917 |
| Esnek kanıt | 0,00 | 0,56 |

İki koşul da özelliğin olmadığını çoğunlukla doğru söyledi. Ancak n = 3 olduğu için bu yalnızca betimseldir.

## 3. Sonuçlar, `qwen3:8b` (ön kayıtlı ayarlar, düşünme kapalı)

| Hücre | İddia kapsamı | Esnek kanıt | Uydurma | Araçsız tek tur cevap | Hakem: desteklenen |
|---|---|---|---|---|---|
| N30 | 0,267 | 0,022 | 0,43 | 21/30 | 0,683 |
| P30 | 0,283 | 0,077 | 0,47 | 20/30 | 0,742 |

8B çoğu görevde depoya bakmadan, genel HTTP ve CLI bilgisiyle cevap verdi. Anahtar kelime puanı düşük; hakem puanı ise yüksek. Bu fark hakemin bir zaafına işaret ediyor: genel olarak doğru ama depoya özgü olmayan ifadeleri "desteklenen" saydığı görülüyor. Düşünme modu açık ek çalıştırma için `STAGE35_MODEL_GENERALIZATION_TR.md`'ye bakın.

## 4. Halüsinasyon ve kanıt analizi

- **Uydurma vekili 4B'de bütün koşullarda 0,33–0,37.** Yani üç cevaptan birinde en az bir geçersiz atıf veya tanımlayıcı var. Toolkit bu oranı artırmadı. Azaltması da istatistiksel olarak gösterilemedi.
- **Katı kanıt geri çağırımı düşük (0,19–0,30).** Modeller doğru dosyayı çoğu zaman buluyor (esnek oran yaklaşık 0,5), ama tam satır aralığını nadiren veriyor.
- **N10'un katı kanıt oranı en yüksek (0,303).** Zorunlu son tur, okunan kodun hemen arkasından cevap üretilmesini sağlıyor olabilir. Bu bir hipotez; doğrulanmadı.

## 5. Hakemin sınırlamaları

- Hakem küçük bir yerel modeldir (`qwen3:4b`). Üretici 4B'den farklı, fakat 8B ile aynı model ailesinde.
- Genel bilgi ifadelerine karşı hoşgörülü görünüyor (§3).
- Yalnızca referans alıntılarla karşılaştırıyor. Alıntıların dışındaki iddiaları değerlendiremiyor.
- **İnsan doğrulaması değildir.**

## 6. Stage 33 ile karşılaştırma

| | Stage 33 held-out (B / E, 10 tur) | Stage 35 seti (N30 / P30) |
|---|---|---|
| İddia kapsamı | 0,631 / 0,775 (**+0,14**, anlamlı) | 0,842 / 0,825 (−0,02, anlamlı değil) |
| Medyan token | 36 122 / 5 937 | 39 670 / 6 339 |

Doğruluk artışı yeni sette tekrarlanmadı. Olası nedenler:
1. Daha güçlü bir taban çizgisi: `find_definition`, bağlam yönetimi ve 30 tur.
2. Çok daha küçük depolar.
3. Modelin bu kütüphaneleri ön bilgiyle tanıması: taban kapsamı 0,84, Stage 33'te 0,63.

Medyan token azalması ise iki sette de benzer.
