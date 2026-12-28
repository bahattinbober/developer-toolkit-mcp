# Stage 37.5 — Depo Temizliği

## Envanter [ÖLÇÜLDÜ]

| | |
|---|---|
| Takip edilen dosyalar | 475 |
| `benchmarks/results/` | 203 dosya, 40 MB (çalışma dizini) |
| Git nesneleri | 1 223 gevşek nesne, 9,8 MiB; paketlenmemiş |
| En büyük dosya | `benchmarks/results/stage33/offline-dev-cycle1-packing-20261227.json`, 4,9 MB |
| 1 MB'ı aşan diğer dosyalar | `stage32/local-full-…jsonl` 1,8 MB; `stage33/agent-holdout-…jsonl` 1,2 MB; `retrieval-v4-hybrid.json` 1,2 MB; `stage33/offline-holdout-final-…json` 1,0 MB |
| Kök dizindeki Markdown dosyaları | 48 + Stage 37 raporları. Çoğu Türkçe araştırma geçmişi. |
| İzlenmeyen dosyalar | Yalnızca bu aşamanın yeni çıktıları |
| Yoksayılan dosyalar | `.venv`, `__pycache__`, `.pytest_cache`, `.ruff_cache` |
| Takip edilen önbellek, model, sqlite veya `.env` dosyası | Yok |

## Yapılanlar

- **`.gitignore` genişletildi:**
  - `.claude/settings.local.json`
  - `*.sqlite3`, `*.log`, `*.gguf`, `*.safetensors`, `.cache/`
  - CI doğrulama çıktısı `mcp-validation.json`

  Bu kalıplara takılan, takip edilen bir dosya yok; yani hiçbir şey gizlenmiyor.
- **Eski prototip taşındı.** Kökteki `server.py`, `git mv` ile `legacy/prototype_server.py` yoluna taşındı ve yanına bir README eklendi. Dosya kullanılmıyordu, test edilmiyordu ve sabit bir OpenJarvis yolu içeriyordu; paketteki gerçek `server.py` ile karışıyordu. Silinmedi, geçmişi korunuyor.
- **sdist desenleri köke sabitlendi** (`/README.md` vb.). Önceden `legacy/README.md` sdist'e karışıyordu.
- **Dağıtımın içeriği Git deposundan ayrı denetlendi** (`STAGE37_CLEAN_INSTALLATION_TR.md`):
  - wheel'de yalnızca paket ve lisans dosyaları var;
  - sdist'te kaynak, testler, betikler, dokümantasyon, lisanslar ve sürüm notları var;
  - benchmark sonuçları, raporlar ve önbellekler ikisinde de yok.

## Yapılmayanlar ve öneriler (sahip onayı gerekir veya ileride yapılabilir)

1. **Benchmark sonuçları silinmedi.** Olumsuz sonuçlar dahil bütün deney kayıtları kanıt olarak korunuyor. 40 MB, GitHub için sorun değil; en büyük dosya 4,9 MB, GitHub'ın 50 MB uyarı sınırının çok altında.
2. **Önerilen saklama stratejisi:**
   - `benchmarks/results/` depoda kalsın; README'de "araştırma kaydı" olarak anılıyor.
   - İleride büyüme olursa yeni ham çıktılar GitHub Release varlığı olarak eklensin ve depoda yalnızca özetler ile manifestler tutulsun.
   - Var olan dosyaları geçmişten çıkarmak geçmişi yeniden yazmayı gerektirir; önerilmez.
3. **Kök dizindeki Türkçe raporlar.** İsteğe bağlı olarak `research/` gibi bir alt dizine `git mv` ile taşınabilir. Bu aşamada taşınmadı, çünkü:
   - raporlar ve `CLAUDE.md` bu yollara birbirine çapraz olarak atıf yapıyor;
   - `benchmarks/stage33_agent.py` ve `stage33_retrieval.py` rapor adlarını anıyor.

   Taşıma tersine çevrilebilir ve düşük risklidir. Sahip isterse ayrı bir commit olarak yapılabilir.
4. **Kişisel yollar ve commit e-postası.** Bkz. `STAGE37_SECURITY_AND_DEPENDENCY_AUDIT_TR.md` §3. Temizlemek için geçmişin yeniden yazılması gerekir; bu yetki dışında.
5. **`ruff format`.** 10 dosya biçimlendirilmemiş durumda; bu önceden de böyleydi. "Yalnızca değiştirdiğin dosyaları biçimlendir" kuralı gereği dokunulmadı. CI biçim kontrolü yapmıyor. İleride ayrı bir "format only" commit'i önerilir.
