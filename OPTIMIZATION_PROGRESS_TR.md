# Aşama 31–32 optimizasyon ilerlemesi

Dal: `optimization/phase-31`. `release/v1.0-completion` (`37701ba`) dokunulmadan korunuyor. Push, merge ve tag yok.

## Mevcut faz

TAMAMLANDI (2026-12-27). Bütün raporlar yazıldı. Öneri C. Push, merge ve tag yok; ücretli benchmark çalıştırılmadı.

## Tamamlananlar

- **31.0 — denetim.** Başlangıç `37701ba`: 1571 test geçti, ruff temiz, 12 araç. `optimization/phase-31` dalı açıldı (`252b3cd`: değer analizi belgesi).
- **31.1 — final held-out set donduruldu** (`cd90daa`).
  - 18 görev; MCP SDK 1.30.0 korpusu `~/AI/corpora/mcp-python-sdk-1.30.0` @ `d4b987a4`.
  - Doğrulayıcıdan sorunsuz geçti, diğer setlerle sembol örtüşmesi yok, hash testle zorlanıyor.
  - `run_grounded_evaluation.py` için `--allow-final-holdout` koruması eklendi.
- **Protokol:** `benchmarks/results/stage31-protocol-20261227.md`. Metrikler ve eşikler sonuçlardan önce yazıldı.

## Mimari gözlemleri (kod okuması)

- `pack_context` her adaydan sembol başından itibaren en fazla 120 satır alıyor; büyük fonksiyonların derindeki kanıt kayboluyor.
- Bağımlılık genişletmesi pakete kod eklemiyor, yalnızca `related_modules` meta verisi üretiyor.
- Kapsam genişletmesi ebeveyn sınıfları 0,9×skor ile ekliyor; bu adaylar birincil 50 adayın tamamından sonra geliyor.
- Dosya başına 8000 karakter ve 20 parça sınırı var.

- **31.2 — temel ölçüm.** Geliştirme setinde 12k bütçede birincil metrik:

  | Yöntem | Değer |
  |---|---|
  | Semantik | 0,537 |
  | RRF | 0,527 |
  | BM25 | 0,468 |
  | Lexical | 0,283 |
  | A2 | 0,686 |

  Doğrulama setinde: semantik 0,339, RRF 0,438, A2 0,470.

- **31.3 — teşhis** (`benchmarks/diagnose_stage31.py`). Geliştirme setinde semantik yöntem, 12k bütçe, 51 kanıt öğesi:

  | Aşama | Öğe |
  |---|---|
  | Kapsandı | 26 |
  | Aday ama paketlenmedi | 10 |
  | Baş-120 kesimi | 6 |
  | Retrieve edilmedi | 5 |
  | 50. sıranın altında | 3 |
  | Sahibi yok | 1 |

- **Döngü 1 — odak paketleme** (`context/focus.py`). Geliştirme setinde 0,537 → 0,612 (bağ-kırma düzeltmesiyle 0,676). Doğrulamada 0,385 (düzeltmeyle 0,357). A2'yi geçmedi.
- **Döngü 2 — çağrı genişletme** (`context/call_expansion.py`). 12k'da olumsuz veya nötr: 0,612 → 0,596; pencere+odak ile 0,679 → 0,640.
- **Döngü 3 — odak parametreleri.** 25/12, 30/15, 60/30, 40/20/1 denendi. 20 sembol sınırı nedeniyle küçük pencereler bütçeyi kullanamıyor; en iyisi 40/20/2.
- **Seçim:** A2 (doğrulamada 0,470, özgün motora göre +0,131). Bütün eşikler sağlandı. Kayıt protokol dosyasında.

- **31.9 — held-out (tek sefer):** 12k'da A2 0,704, A0 0,528, RRF 0,648. 0,85 hedefi tutmadı; kapı geçilmedi.
- **31.8 — indeks maliyeti:**

  | Korpus | Sembol, soğuk | Pencere, soğuk | Sıcak |
  |---|---|---|---|
  | OpenJarvis | 384 s | 391 s | ≈7 s |
  | Celery | 135 s | 179 s | ≈3 s |
  | MCP SDK | 46 s | 41 s | <1 s |

  En yüksek RSS 594 MiB.
- **31.7 — sorgu dayanıklılığı:** başka ifadeyle yazılmış geliştirme sorgularında 12k: A0 0,537 → 0,322, RRF 0,527 → 0,341, A2 0,686 → 0,443.
- **32.0 — pilot:** probe native araçları kabul edecek şekilde düzeltildi ve esnek ikincil puanlayıcı eklendi. Pilot2'de A, B ve C tamamlandı, her çalıştırma ≈20 s.

- **32.0 — tam deney:** 81 çalıştırma (A/B/C × 9 görev × 3 tekrar), esnek recall:

  | Grup | Esnek recall | Prompt tokenı (medyan) |
  |---|---|---|
  | A | 0,023 | 19,8k |
  | B | 0,349 | 5,9k |
  | C | 0,284 | 6,6k |

  B – A: 7 kazanç / 0 kayıp / 2 beraberlik.
- **32.1 — D grubu** (native + `get_task_context`): esnek recall 0,326, prompt tokenı 4,6k; şema ≈327 token.
- **Raporlar:** QUALITY_GATE, ROOT_CAUSE, EXPERIMENTS, PERFORMANCE, LOCAL_MODEL, FINAL_PRODUCT_DECISION, FINAL_OPTIMIZATION (hepsi `_TR.md`).

## Sonraki adımlar

Sahibinin kararı bekleniyor. Bkz. `FINAL_OPTIMIZATION_REPORT_TR.md` §13: README konumlandırması, bağımsız held-out, grep'li native temel, merge/push onayı. Ücretli protokol önerilmiyor; onay olmadan çalıştırılmaz.

## Reddedilen yaklaşımlar

- Varsayılan olarak odak paketleme: doğrulamada A2'nin altında kaldı ve geliştirme ile doğrulama arasında tutarsız davrandı.
- Çağrı genişletme: 12k'da kazanç yok.

## Bilinen sınırlamalar

- Görev setleri aynı yazar tarafından yazıldı.
- Doğrulama seti daha önce bir kez görüldü.
