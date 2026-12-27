# Optimizasyon deneyleri (Aşama 31.4–31.7)

Bütün sayılar kanıt öğesi recall'udur (≥%50 satır kapsamı), 12k karakter bütçede ve görev ağırlıklı ortalamadır. Aksi belirtilmişse o belirtilir.

| Set | İçerik |
|---|---|
| Geliştirme (dev) | OpenJarvis dev + supplement + Celery dev, 15 görev |
| Doğrulama (val) | OpenJarvis val + Celery val, 18 görev |

Ham sonuçlar `benchmarks/results/stage31/`, tekrar betikleri `benchmarks/run_grounded_evaluation.py` içinde.

## 1. Temel (Aşama 31.2)

| Yöntem | dev 4k | dev 8k | dev 12k | dev 24k | val 12k |
|---|---|---|---|---|---|
| Lexical (literal terim araması) | 0,174 | 0,270 | 0,283 | 0,363 | 0,257 |
| BM25 | 0,247 | 0,372 | 0,468 | 0,512 | 0,331 |
| Semantik (A0, üründeki varsayılan) | 0,382 | 0,468 | 0,537 | 0,637 | 0,339 |
| RRF semantik+BM25 | 0,307 | 0,432 | 0,527 | 0,593 | 0,438 |
| A2: W40/10 pencere indeksi + eşleşen pencere (Aşama 30.3.10) | 0,459 | 0,512 | 0,686 | 0,686 | 0,470 |

Ayrı bir grep temeli yazılmadı. Lexical yöntem, sorgu terimlerinin literal araması olduğu için grep tarzı temeli temsil ediyor.

## 2. Döngü 1 — Odak paketleme (`context/focus.py`)

**Hipotez:** Bütçe, büyük gövdelerin baş kısmına harcanıyor; kanıt ise derinde kalıyor (kök neden 3.1 ve 3.2).

**Uygulama:**
- 40 satırdan uzun bir sembolün imzası paketlenir.
- Gövdeden, sorgu terimleriyle en iyi eşleşen 20 satırlık en fazla 2 pencere eklenir.
- Puanlama lexical ve deterministik: sembol içindeki ters satır frekansı ile basit kök alma.
- Docstring puanlamaya katılmaz.
- Odak modunda parça sınırı sembol başına sayılır (en fazla 3 parça).
- Varsayılan olarak kapalı.

| Varyant | dev 12k | dev 24k | val 12k |
|---|---|---|---|
| F 40/20/2, ilk sürüm | 0,579 | 0,579 | — |
| + sembol başına parça sınırı | 0,579 | 0,612 | — |
| + docstring hariç | 0,612 | 0,657 | **0,385** |
| + pencere bağ-kırma düzeltmesi (testle bulundu) | 0,676 | 0,709 | **0,357** |
| WF: pencere indeksi + odak 40/20/2 | 0,679 | 0,679 | **0,422** |
| WF + bağ-kırma düzeltmesi | **0,701** | 0,723 | **0,320** |
| WF + eşleşen pencere önce (`match_first`) | 0,639 | 0,694 | — |

**Sonuç: olumsuz.**
- Geliştirmede büyük kazanç var: +0,14; WF ise A2'yi geçiyor.
- Doğrulamada küçük ve tutarsız: +0,02 … +0,08.
- Bağ-kırma düzeltmesi geliştirmeyi iyileştirirken doğrulamayı kötüleştirdi. Bu aşırı uyum işaretidir.
- Lexical pencere seçimi, sorgu ile kodun kelime dağarcığı uyuşmadığında yanlış bölgeyi seçiyor.

Kod deneysel olarak, varsayılan kapalı biçimde tutuldu ve 13 testle korunuyor.

## 3. Döngü 2 — Çağrı grafiği genişletmesi (`context/call_expansion.py`)

**Hipotez:** Zincirin uzak halkaları retrieval'da görünmüyor ama statik çağrı grafiğinde 1–2 adım uzakta (kök neden 3.3).

**Uygulama:**
- İlk 3 tohumun AST'sinden çağrılar çıkarılır.
- Yalnızca güvenle çözülebilen kenarlar eklenir:

  | Kenar türü | Kesinlik |
  |---|---|
  | `self.x()` → aynı sınıfın metodu (`same_class`) | kesin |
  | Aynı dosyadaki fonksiyon (`same_file`) | kesin |
  | Depoda tek tanımı olan fonksiyon (`unique_name`) | belirsiz olarak işaretlenir |

- Belirsiz çağrılar ve başka nesneler üzerindeki çağrılar (`obj.x()`) atlanır.
- Her eklenen aday, `call_edge` alanında kaynağını, kesinliğini ve derinliğini taşır.
- Kaynak, güvenli okuyucu (`read_source_text`) ile okunur; symlink'ler reddedilir (test var).

| Varyant | dev 12k | dev 24k |
|---|---|---|
| F + çağrı 3/3/2/8 | 0,596 (F: 0,612) | 0,673 (F: 0,657) |
| WF + çağrı 3/3/2/8 | 0,640 (WF: 0,679) | 0,673 (WF: 0,679) |
| F + çağrı 3/2/2/4, retrieval sırasıyla öncelik | 0,596 | 0,673 |
| WF + çağrı 3/2/2/4, retrieval sırasıyla öncelik | 0,640 | 0,673 |

**Sonuç: olumsuz.**
- Kenarlar bazı hedeflere ulaşıyor; örneğin `check_ssrf` derinlik 2'de bulunuyor.
- Ama yardımcı fonksiyonlar da ekleniyor: `get_trace`, `detect_hardware`, `load_config`.
- Eklenen her aday, sıralamada daha iyi olan adayların yerini alıyor.
- 12k'da net kayıp var, 24k'da sınırlı kazanç.
- Doğrulamaya taşınmadı.

## 4. Döngü 3 — Odak parametreleri (yalnızca geliştirme)

| Varyant (WF) | dev 8k | dev 12k | dev 24k | 24k'da kullanılan karakter |
|---|---|---|---|---|
| 25/12/2 | 0,543 | 0,566 | 0,566 | 12 936 |
| 30/15/2 | 0,551 | 0,623 | 0,623 | 14 662 |
| 40/20/2 | 0,540 | 0,679 | 0,679 | 17 223 |
| 60/30/2 | 0,538 | 0,651 | 0,684 | 19 047 |
| 40/20/1 | 0,562 | 0,601 | 0,601 | 13 500 |

**Sonuç:**
- Pencereler küçüldükçe 20 sembollük sınır bağlayıcı oluyor ve bütçe kullanılmıyor.
- Kapsamın tavanı, bütçe değil, sıralama kalitesidir: ilk 20 sembolün dışındaki kanıt hiçbir paketleme yöntemiyle pakete girmiyor.

## 5. Uygulanmayan deneyler ve nedenleri

- **Sorgu normalizasyonu ve yeniden yazımı:** Kayıpların bir bölümü kelime dağarcığı uyuşmazlığından geliyor ("server-side request forgery" ile `ssrf`). Bunu deterministik ve göreve özgü olmayan bir yolla çözmek, bir eşanlamlı veya kısaltma sözlüğü ya da bir LLM gerektirir. Sözlük, değerlendirme setine sızma riski taşır. Üç döngü sınırı da dolduğu için denenmedi.
- **Sorgu dayanıklılığı (31.7):** Bkz. `PERFORMANCE_AND_REGRESSION_REPORT_TR.md` §4.

## 6. Seçim (doğrulama, ön kayıtlı kural)

| Konfigürasyon | val 12k | Özgün motora göre | Yoğunluk | p95 |
|---|---|---|---|---|
| A0 semantik | 0,339 | — | 0,040 | 0,16 s |
| A0 RRF | 0,438 | +0,099 | 0,047 | 0,17 s |
| **A2** | **0,470** | **+0,131** | 0,052 | 0,16 s |
| F | 0,385 | +0,046 | 0,043 | 0,22 s |
| WF | 0,422 | +0,083 | 0,046 | 0,23 s |
| WF60 | 0,404 | +0,065 | 0,050 | 0,21 s |

**A2 seçildi.**
- A2, Aşama 30.3.10'da tanımlanmış ve doğrulamada daha önce bir kez görülmüş bir konfigürasyondur.
- Aşama 31'de geliştirilen yeni teknikler onu geçemedi.
- Final held-out sonucu: A2 0,704, A0 0,528, RRF 0,648. Bkz. `CONTEXT_ENGINE_QUALITY_GATE_TR.md`.

## 7. Ana dersler

1. **Geliştirmedeki kazançlar doğrulamaya taşınmıyor.** Odak paketleme geliştirmede +0,14, doğrulamada en fazla +0,05 getirdi. 15 görevlik bir geliştirme seti, ayar yapmak için çok küçük.
2. **Darboğaz sıralama.** Paketleme düzeltmeleri, ilk 20 sembol içindeki kanıtı kurtarıyor; dışındakini kurtaramıyor.
3. **RRF, semantik yöntemden daha sağlam.** Doğrulamada +0,10, held-out'ta +0,12. Ürünün varsayılanı ise semantik yöntem.
4. **Çağrı grafiği tek başına yardım etmiyor.** Grafikteki komşuluk alaka anlamına gelmiyor; sıkı bir alaka filtresi olmadan gürültü ekliyor.
