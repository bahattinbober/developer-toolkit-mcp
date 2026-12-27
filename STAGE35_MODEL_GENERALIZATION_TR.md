# Aşama 35.2 — Model genellemesi (4B → 8B)

Tarih: 2026-12-28. Etiketler:
- **ÖLÇÜLDÜ:** bu aşamada çalıştırıldı.
- **HİPOTEZ:** doğrulanmamış yorum.

## 1. Donanım ve fizibilite [ÖLÇÜLDÜ]

| Kalem | Değer |
|---|---|
| GPU | AMD Radeon RX 9060 XT, 7,95 GB VRAM. Ollama 0.40.26, Windows tarafında. |
| Bellek | WSL 7,7 GB (+2 GB swap); Windows 15,9 GB |
| Disk | C: 341 GB boş |
| Seçilen model | **`qwen3:8b`** (Q4_K_M, ağırlık 5,2 GB, Apache-2.0). Ollama'da var ve araç çağırma destekliyor. Tek yetkili indirme buydu. |
| 16k bağlamda yük | 7,84 GB toplam, 7,23 GB VRAM. Yaklaşık %8'i CPU'da; üretim 47 tok/s; prompt işleme 1 281 tok/s (4B'de 2 841). |
| 12k bağlamda yük | 6,79 GB, tamamen VRAM'de |

4B ile karşılaştırılabilirlik için 16k bağlam seçildi. CPU'ya taşınan küçük pay belirgin bir yavaşlamaya yol açmadı (düşünme modunda yaklaşık 26 tok/s). 14B denenmedi; yetkisi yoktu.

## 2. Ön kayıtlı sonuç (düşünme kapalı) [ÖLÇÜLDÜ]

Kaynak: `benchmarks/results/stage35/agent-confirm-summary-8b.json`. Hücreler 4B ile aynı ayarlarda çalıştırıldı.

| Hücre | İddia kapsamı | Esnek kanıt | Uydurma | Medyan token | Araçsız tek tur | Hakem: desteklenen |
|---|---|---|---|---|---|---|
| 8B N30 | 0,267 | 0,022 | 0,43 | 946 | 21/30 | 0,683 |
| 8B P30 | 0,283 | 0,077 | 0,47 | 1 128 | 20/30 | 0,742 |
| *4B N30* | *0,842* | *0,531* | *0,37* | *39 670* | *0/30* | *0,942* |
| *4B P30* | *0,825* | *0,481* | *0,33* | *6 339* | *0/30* | *0,925* |

8B'de P30 − N30 farkı +0,017 (GA −0,058 … +0,092).

Ön kayıtlı model genellemesi ölçütü sağlanmadı: 8B, sistem promptunun açık talimatına rağmen görevlerin yaklaşık üçte ikisinde hiç araç çağırmadı ve depoya bakmadan genel bilgiyle cevap verdi. Bu nedenle 8B sonucu toolkit'in değeri hakkında bilgi vermiyor. Ölçülen, modelin ve harness'ın araç çağırma uyumudur.

## 3. Keşif: düşünme modu açık (protokol sapması 1) [ÖLÇÜLDÜ]

Kaynak: `benchmarks/results/stage35/agent-explore-8b-think-20261228.jsonl`, özeti `agent-explore-8b-think-summary.json`.

| Hücre | İddia kapsamı | Esnek kanıt | Uydurma | Medyan token | Araçsız | Medyan süre |
|---|---|---|---|---|---|---|
| 8B N30, düşünme açık | 0,425 | 0,025 | 0,77 | 1 916 | 17/30 | 43 s |
| 8B P30, düşünme açık | 0,433 | 0,092 | 0,87 | 2 682 | 15/30 | 53 s |

- Düşünme modu iddia kapsamını artırdı (0,27'den yaklaşık 0,43'e).
- Ama model yine görevlerin yarısında araç kullanmadı.
- Uydurma oranı belirgin biçimde yükseldi (0,43'ten 0,77–0,87'ye). Model tahmin edilen satır numaraları ve isimlerle cevap veriyor.
- P30 − N30 farkı +0,008 (GA −0,10 … +0,12).

## 4. Ayrıştırma: kaynak ne?

| Etken | Gözlem |
|---|---|
| Retrieval | 8B araç çağırdığında da `get_task_context` aynı paketleri döndürüyor; retrieval modelden bağımsız. |
| Ajan orkestrasyonu ve araç çağırma | **Asıl etken.** `qwen3:8b` Ollama sohbet API'sinde, bu sistem promptu ve bu araç şemalarıyla araç çağırmaktan çoğunlukla kaçınıyor. |
| Modele özgü davranış | 8B ön bilgiye fazla güveniyor. Düşünme modu bunu artırıyor ve uydurmayı yükseltiyor. |
| Donanım | Belirleyici değil. Yaklaşık %8'i CPU'da; çalıştırmalar 1–2 dakikada bitiyor, zaman aşımı yok. |

[HİPOTEZ] Farklı bir sistem promptu ("ilk adımda mutlaka bir araç çağır") veya `tool_choice` zorlaması 8B'nin araç kullanımını artırabilir. Bu denenmedi; kapsam genişletmesi olurdu ve sonuçlara bakarak ayar yapmak anlamına gelirdi.

## 5. Sonuç

- Toolkit'in faydası **yalnızca `qwen3.5:4b`'de** ölçülebildi.
- Bu harness ve ayarlarla 8B'ye genellendiği **gösterilemedi**. Sebep toolkit'in başarısız olması değil, 8B'nin araçları kullanmaması.
- İki modelden genel bir model genellemesi sonucu çıkarılmıyor.
- Ürün dokümantasyonunda "8B ve üzeri modellerle doğrulanmıştır" gibi bir iddia **yer almayacak**.

## 6. Yeniden üretme

```bash
benchmarks/stage35_confirm.sh            # ön kayıtlı hücreler (8B dahil)
PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage35_agent.py \
  --tasks benchmarks/grounded_tasks_stage35_eval.json --allow-final-holdout \
  --model qwen3:8b --conditions N,P --max-turns 30 --think \
  --output benchmarks/results/stage35/agent-explore-8b-think-20261228.jsonl \
  --cache-path ~/.cache/developer-toolkit/stage33-experiments.sqlite3
```
