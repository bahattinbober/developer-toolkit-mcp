# GitHub Yayın Rehberi (ÇALIŞTIRILMADI — sahip onayı gerekir)

Bu rehberdeki uzak depo işlemlerinin hiçbiri yapılmadı. Yerel depoda **tanımlı bir remote yok** (`git remote -v` boş). Aşağıda `<kullanıcı>` yer tutucudur; adres uydurulmadı.

## 0. Ön koşullar

- [ ] **Commit yazarı e-postası.** 120 commit'te kişisel bir e-posta adresi var ve push ile herkese açık olacak. İki seçenek var:
  1. Kabul edin.
  2. Geçmişi yeniden yazın. Bu yıkıcı bir işlemdir ve bu programda yetkisi yoktur; yapılmadı.

  Gelecek commit'ler için şunu kullanabilirsiniz: `git config user.email "<id>+<kullanıcı>@users.noreply.github.com"`.
- [ ] **Benchmark sonuçlarındaki kişisel yollar.** 138 dosyada `/home/<kullanıcı>` geçiyor. Bunu kabul edin; düşük hassasiyetli bir bilgi.
- [ ] **İsteğe bağlı telif satırı.** `LICENSE` olduğu gibi kalsın. İsterseniz README'ye veya bir `NOTICE` dosyasına `Copyright 2026 <adınız>` ekleyin.

## 1. Depo ayarları (öneri)

| Alan | Öneri |
|---|---|
| Ad | `developer-toolkit-mcp` (paket adıyla aynı) |
| Açıklama | Local-first MCP server that helps small local language models retrieve relevant Python repository context. |
| Konular | `mcp`, `model-context-protocol`, `code-search`, `retrieval`, `rag`, `bm25`, `embeddings`, `ollama`, `local-llm`, `python` |
| Görünürlük | Public, yani bir sürüm adayı olarak. Önce private açıp CI'ın geçtiğini görmek de makul. |
| Varsayılan dal | `main` |

## 2. Dalları hazırlama

Dal zinciri doğrusal:

```text
main → release/v1.0-completion → optimization/phase-31
     → optimization/phase-33-product-validation
     → release/stage35-productization → release/stage37-gate
```

`release/stage37-gate` öteki dalların hepsini içeriyor.

```bash
cd ~/AI/developer-toolkit-mcp
git status                      # temiz olmalı
git log --oneline -1            # HEAD'i not edin
git switch main
git merge --ff-only release/stage37-gate   # yerel hızlı ileri sarma; main'i sürüm adayına taşır
```

Yukarıdaki `merge` yerel bir işlemdir. Bu programda bilinçli olarak yapılmadı; kararı sizin.

Alternatif olarak `main`'i olduğu gibi bırakıp sürüm dalını PR ile birleştirebilirsiniz (bkz. adım 3).

## 3. Remote ekleme ve push

```bash
# GitHub'da boş bir depo oluşturun (README, lisans veya .gitignore EKLEMEYİN), sonra:
git remote add origin git@github.com:<kullanıcı>/developer-toolkit-mcp.git
git remote -v                   # adresi doğrulayın
git push -u origin main
# veya PR akışı için:
git push -u origin release/stage37-gate
gh pr create --base main --head release/stage37-gate \
  --title "v1.1.0rc1: production RRF, packaging, security fixes, license, docs" \
  --body-file RELEASE_NOTES.md
```

## 4. GitHub CI doğrulaması (zorunlu)

- **Actions sekmesinde `ci` iş akışının iki işi de geçmeli:**
  - `test`: Python 3.11 ve 3.12;
  - `package`: derleme, wheel smoke testi ve `pip-audit`.
- **Python 3.11 yerelde hiç sınanmadı.** Bir hata çıkarsa düzeltin ve tekrar push edin.
- **CI geçmeden etiket ya da sürüm oluşturmayın.**

## 5. Etiket ve sürüm (CI yeşil olduktan sonra)

```bash
git switch main && git pull
git tag -a v1.1.0rc1 -m "v1.1.0rc1 — release candidate"
git push origin v1.1.0rc1
gh release create v1.1.0rc1 --prerelease \
  --title "v1.1.0rc1 — release candidate (local models, Python repositories)" \
  --notes-file RELEASE_NOTES.md
```

- **Sürüm başlığı:** `v1.1.0rc1 — release candidate (local models, Python repositories)`
- **Sürüm notları:** `RELEASE_NOTES.md` dosyasındaki `v1.1.0rc1` bölümü. Gerekirse yalnızca o bölümü kopyalayın.
- **"Pre-release" işaretli olmalı.** Kararlı sürüm değil.
- **İsteğe bağlı:** `uv build` çıktılarını (wheel ve sdist) sürüm varlığı olarak ekleyin: `gh release upload v1.1.0rc1 dist/*`.

## 6. PyPI (bu sürüm için önerilmez)

PyPI'da README'deki göreli bağlantılar çalışmaz ve isim önceden ayrılmamış olabilir. İstenirse daha sonra şu komutla yayınlanabilir: `uv build && uv publish`. Bunun için bir PyPI hesabı ve token gerekir.

## 7. Yayından sonra

- Depo ayarlarından "Private vulnerability reporting" özelliğini açın. `SECURITY.md` buna atıf yapıyor.
- İnsan incelemesi tamamlanınca README'deki "human review pending" ifadesini güncelleyin.
