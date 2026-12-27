# Aşama 31 — Ön kayıtlı değerlendirme protokolü (2026-12-27)

Bu belge, Aşama 31'de hiçbir retrieval değişikliği yapılmadan ve held-out setinde hiçbir yöntem çalıştırılmadan önce yazıldı.

## Bölümler

| Bölüm | Dosyalar | Görev | Rol |
|---|---|---|---|
| Geliştirme | `grounded_tasks_development.json`, `..._development_supplement.json`, `..._celery_development.json` | 7 + 2 + 6 = 15 | Teşhis ve ayarlama |
| Doğrulama | `grounded_tasks_validation.json`, `..._celery_validation.json` | 9 + 9 = 18 | Yalnızca konfigürasyon seçimi. Aşama 30.3.10'da bir kez değerlendirildi; üzerinde ayar yapılmadı. Kör değil. |
| Final held-out | `grounded_tasks_holdout_stage31.json` (sha256 manifestte) | 18 (MCP SDK 8, OJ 5, Celery 5) | Tek seferlik final değerlendirme |

## Metrikler (offline, ajansız)

Paket, `get_task_context`'in ürettiği kaynak parçalarıdır. Bütçeler 4k, 8k, 12k ve 24k karakterdir. Karakter, token değildir; token sayıları ayrıca ve tahmin olarak işaretlenerek raporlanır.

**Birincil metrik — kanıt öğesi recall'u.** Bir görevde, boş olmayan satırlarının en az %50'si pakette bulunan gerekli kanıt aralıklarının oranı. Görevler üzerinden ortalaması alınır.

**İkincil metrikler:**
- **Herhangi-örtüşme recall'u:** öğenin en az bir satırı pakette olan kanıt aralıklarının oranı.
- **Satır kapsamı:** pakette bulunan kanıt satırlarının, tüm kanıt satırlarına oranı.
- **Kanıt yoğunluğu (evidence precision):** kanıt satırı karakterleri / paket karakterleri.
- **Hard-negative karakter oranı:** paketteki hard-negative sembol karakterlerinin, paket karakterlerine oranı.
- **Hedef sembol kapsamı:** gerekli sembollerden pakette satırı bulunanların oranı.
- **Kanıt dosyası recall'u:** kanıt dosyalarından pakette bulunanların oranı.
- **Sıralama:** R@10, R@50, MRR.
- **Gecikme:** retrieval + paketleme, sıcak indeksle.
- **Hata oranı:** çıkarma hataları ve boş paketler.

## Karar eşikleri (önceden sabitlendi)

1. **Birincil hedef:** final held-out'ta 12k bütçede birincil metrik ≥ 0,85. Bu bir mühendislik karar eşiğidir; evrensel bir standart değildir.
2. **Özgün motora karşı iyileşme:** seçilen konfigürasyon, doğrulama setinde 12k'da özgün motoru (semantik, sembol temsili, rank paketleme) en az +0,10 mutlak geçmelidir.
3. **Kategori gerilemesi:** doğrulamada hiçbir kategoride 12k birincil metrik ortalaması 0,20'den fazla düşmemelidir.
4. **Yoğunluk:** doğrulamada 12k kanıt yoğunluğu, özgün motorun değerinin %75'inin altına inmemelidir.
5. **Gecikme:** sıcak indeksle sorgu başına retrieval + paketleme p95 ≤ 2 s (OpenJarvis). İndeksleme hariçtir.
6. **Güvenlik ve testler:** gerileme yok, mevcut testlerin hepsi geçmeli.

## Seçim kuralı

- Doğrulama setinde 12k birincil metrik ortalaması en yüksek olan konfigürasyon seçilir (OJ val ve Celery val görev ağırlıklı). Eşitlikte 8k değerine bakılır.
- Eşik 2–5'i sağlamayan konfigürasyonlar elenir.
- Hiçbiri sağlamazsa özgün motor korunur ve sonuç olumsuz olarak raporlanır.

## Döngü sınırı

- En fazla 3 büyük optimizasyon döngüsü yapılır.
- Final held-out yalnızca bir kez çalıştırılır. Sonucuna göre hiçbir değişiklik yapılmaz.

## Seçim kaydı (held-out çalıştırılmadan önce eklendi)

Doğrulama, 12k bütçe, birincil metrik (OJ val + Celery val, n=18):

| Konfigürasyon | Birincil | Yoğunluk | p95 gecikme |
|---|---|---|---|
| A0 semantik (özgün motor) | 0,339 | 0,040 | 0,16 s |
| A0 RRF semantik+BM25 | 0,438 | 0,047 | 0,17 s |
| **A2: W40/10 pencere indeksi + eşleşen pencere paketleme** | **0,470** | 0,052 | 0,16 s |
| F: sembol indeksi + odak 40/20/2 | 0,385 (düzeltme sonrası 0,357) | 0,043 | 0,22 s |
| WF: pencere indeksi + odak 40/20/2 | 0,422 (düzeltme sonrası 0,320) | 0,046 | 0,23 s |
| WF60: pencere indeksi + odak 60/30/2 | 0,404 | 0,050 | 0,21 s |

**Seçilen konfigürasyon: A2.** Eşik kontrolü:

| Eşik | Değer | Sonuç |
|---|---|---|
| Özgün motora göre iyileşme ≥ +0,10 | +0,131 | ✓ |
| Kategori düşüşü ≤ 0,20 | En büyük düşüş error_handling_security, −0,133 | ✓ |
| Yoğunluk ≥ 0,75 × 0,040 | 0,052 | ✓ |
| p95 gecikme ≤ 2 s | 0,16 s | ✓ |
| Testler | 1586 geçti | ✓ |

**Notlar:**
- A2, Aşama 30.3.10'da tanımlanmış ve doğrulama setinde bir kez görülmüş bir konfigürasyondur. Aşama 31'in yeni teknikleri (odak paketleme, çağrı genişletme) onu doğrulamada geçemedi.
- Odak penceresi bağ-kırma düzeltmesi bir birim testiyle bulundu. Geliştirmeyi iyileştirdi, doğrulamayı kötüleştirdi; bu bir aşırı uyum işaretidir.
- Final held-out'ta yalnızca A0 (dört yöntem, temel) ve A2 (seçilen) çalıştırılacak.
