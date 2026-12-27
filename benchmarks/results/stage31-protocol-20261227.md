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
