# Git Geçmişinin Yeniden Yazılması (2026-12-28)

Depo herkese açılmadan önce, sahibin açık onayıyla, Git geçmişi bir kez yeniden yazıldı. Araç `git-filter-repo` (`uvx` ile çalıştırıldı); bütün 6 dal kapsandı.

## Neler değişti

1. **Yazar ve committer e-postası.** 126 commit'in hepsinde kişisel e-posta adresi, sahibin GitHub noreply adresiyle değiştirildi. Bu adresi sahip, GitHub e-posta ayarlarında doğruladı. Yazar adı korundu. `Co-Authored-By` satırlarına dokunulmadı.
2. **Kişisel dosya yolları.** Bütün geçmişte üç düz metin değişimi uygulandı:
   - Linux ev dizini (`/home/<kullanıcı>/`) → `~/`
   - Windows kullanıcı dizini (`C:\Users\<kullanıcı>\`) → `C:\Users\<user>\`
   - WSL'deki Windows yolu (`/mnt/c/Users/<kullanıcı>/`) → `/mnt/c/Users/<user>/`

## Neler değişmedi (doğrulandı)

- **Kaynak kod ve testler.** Etkilenen 145 dosyanın hiçbiri `src/` veya `tests/` altında değil.
- **Benchmark ölçümleri.**
  - 138 JSON ve JSONL sonuç dosyası eski ve yeni haliyle karşılaştırıldı. Bütün sayısal değerler ve yapı aynı; yalnızca yol içeren metin alanları ve sözlük anahtarları değişti.
  - Bu yüzden bazı kayıtlarda saklanan karakter sayıları (`output_chars` gibi), değişimden sonraki yol metninin uzunluğuyla birkaç karakter farklı olabilir. Sayılar ölçüm anındaki değerlerdir.
- **Dondurulmuş veri setleri.** Görev dosyaları ve manifestler etkilenmedi; hash testleri geçiyor.

## Bilinen tek hash kaydı

Stage 30 pilot sonuç dosyasının (`benchmarks/results/agent-pilot-20261206T120521Z.jsonl`) değerlendirme dosyasında `raw_sha256` kaydı var:

| | sha256 |
|---|---|
| Kayıttaki değer (yol değişiminden önce) | `26b987fe402cc84f0aacc82747a71d8474c565348a3bc7f7f4d217cc3236ad55` |
| Dosyanın şimdiki değeri | `78ba65f985ba3a67b2bacbe944d23bc5755a2b51561cfd524d13ebcc2951cdf9` |

Değerlendirme dosyası tarihsel kayıt olarak değiştirilmedi.

## Commit eşlemesi

Bütün commit hash'leri değişti. Raporlarda (`FINAL_*`, `STAGE*`) geçen kısa hash'ler eski hash'lerdir. Yenileri aşağıdaki tabloda. `git-filter-repo`, commit mesajlarının içindeki hash atıflarını da yeni hash'lerle değiştirdi.

| Eski | Yeni | Tarih ve konu |
|---|---|---|
| `01f3595` | `6751de3` | 2026-12-27 docs: Stage 31 quality gate, root-cause and experiment reports (Turkish) |
| `0373c11` | `e95d68d` | 2026-12-27 release: version 1.0.0rc1 and release notes |
| `045cc71` | `2838b25` | 2026-12-05 feat: implement bounded context dependency expansion |
| `05426d2` | `ca7c585` | 2026-12-28 hygiene: move unused root prototype to legacy/, extend .gitignore, CI package j |
| `08de0b3` | `31af130` | 2026-12-28 docs: Stage 35 final QA report (security review findings and fixes, tests, flak |
| `0b7461b` | `90d8f61` | 2026-12-27 bench: Stage 33 safe-pause checkpoint (partial dev agent runs, H dev runs, MCP  |
| `0d292cd` | `0c7774f` | 2026-12-05 feat: implement unified AI context generation engine |
| `0eeb1a9` | `9ce4fdd` | 2026-12-27 bench: Stage 33.4-33.6 retrieval cycles, H candidate, indexing measurements; 33 |
| `10bfb02` | `c2cd279` | 2026-12-05 feat: implement metadata-aware embedding document chunking |
| `11200c3` | `9c829ba` | 2026-12-28 bench: blinded human review packet (12 tasks, empty score fields; key kept sepa |
| `15a5075` | `0587113` | 2026-12-05 test: verify semantic MCP tools against real workspace |
| `15d0083` | `320f0dc` | 2026-12-28 bench+docs: regex-grep sensitivity results (60 runs) in all reports; morning su |
| `16e8f57` | `9443a9b` | 2026-12-05 feat: implement context relevance ranking with technical aliases |
| `18e688b` | `8418d2a` | 2026-12-27 feat(experimental): focus packing and callee expansion; Stage 31 dev/val result |
| `19c37c3` | `d92e17e` | 2026-12-06 feat: add isolated agent telemetry and experiment runner |
| `1c165b5` | `1ac6be6` | 2026-12-27 docs/bench: progress and second local pilot |
| `1d5b992` | `7304869` | 2026-12-28 bench+docs: judge results, exploratory 8B thinking runs, baseline fairness, ans |
| `1f66372` | `6a70db2` | 2026-12-27 bench: --repository filter for multi-repository task files |
| `21321a4` | `e06c81c` | 2026-12-27 docs: changelog for 1.1.0rc1 |
| `21bab4d` | `b55f7ec` | 2026-12-05 feat: implement static Python import extraction |
| `252b3cd` | `31c25e7` | 2026-12-27 docs: add value proposition root-cause analysis (Turkish) |
| `2782d0e` | `992d6ed` | 2026-12-05 feat: build searchable semantic documents from Python AST |
| `2a08f57` | `1ebaa78` | 2026-12-28 bench: Stage 35 confirmatory agent runs (150) and summaries; optional --think f |
| `2a2b52e` | `a9090eb` | 2026-12-27 docs: report measured Claude Code results without overstating benefits |
| `2acbcae` | `e9ca3ef` | 2026-12-27 bench: record Claude Code toolkit-only condition (C) and summaries |
| `2c1ad66` | `31a8114` | 2026-12-05 feat: implement bounded source context packing |
| `2cd7dff` | `a545aa0` | 2026-12-05 feat: implement static change impact analysis |
| `2f6fdd9` | `42a13a6` | 2026-12-27 bench: Stage 35 harness (strong native baseline, history compaction, production |
| `3226879` | `e018e2a` | 2026-12-27 docs: rewrite README (positioning, install, quick start, real demo output, resp |
| `37701ba` | `e68f3c7` | 2026-12-27 docs: add Turkish final completion report |
| `386759a` | `8bf1c73` | 2026-12-28 license: Apache-2.0 (canonical text), third-party notices for benchmark excerpt |
| `38a15d6` | `b670a78` | 2026-12-05 feat: add immutable workspace configuration |
| `38b8767` | `34f5226` | 2026-12-05 feat: integrate modular tools with MCP protocol tests |
| `39323c2` | `b7b3f1d` | 2026-12-27 docs: update project instructions for v1.0.0rc1 |
| `3c5821b` | `ca7a5b1` | 2026-12-27 bench: re-measure OpenJarvis symbol/W40 index cost with the retry fix |
| `3cce0ac` | `662f5d2` | 2026-12-27 bench: record Stage 30.3.6-30.3.12 results and reports |
| `3cd169d` | `30eb0f2` | 2026-12-27 bench: Stage 35 fresh 30-task evaluation set (httpx/starlette/click), frozen; p |
| `43e5daf` | `e8a353f` | 2026-12-05 feat: implement cache-aware embedding service and model verification |
| `444e7f5` | `ab70372` | 2026-12-05 feat: add secure bounded source extraction |
| `4630b90` | `545ba2b` | 2026-12-27 docs: benchmark methodology and verified results; Stage 35 judge wrapper |
| `48904be` | `448bbfd` | 2026-12-28 docs: claim corrections (median vs total, literal grep baseline, sensitivity ru |
| `49cd614` | `d21e9f8` | 2026-12-27 test: bound the process-group kill check (zombie child before reaping was a pla |
| `4a075bf` | `4ff36d4` | 2026-12-27 fix: retry transient Ollama failures during embedding and identity checks |
| `4d135d8` | `3095ab1` | 2026-12-05 feat: implement Python function complexity estimation |
| `4d75429` | `377674c` | 2026-12-05 feat: expose semantic retrieval and task context through MCP |
| `4db2c53` | `47d32b1` | 2026-12-05 feat: integrate semantic retrieval with context generation |
| `51755d4` | `59c3be8` | 2026-12-27 docs: Stage 32 local-model, product decision and final optimization reports |
| `5223271` | `c66f8ab` | 2026-12-27 chore: Stage 35 checkpoint and resume document |
| `543264b` | `902047a` | 2026-12-05 feat: expand context with enclosing lexical scopes |
| `574d535` | `da7c2cf` | 2026-12-06 feat: add controlled agent benchmark runner with unit tests |
| `5a8d4b4` | `7236cf2` | 2026-12-27 bench: Stage 31.7 paraphrase robustness on development tasks |
| `5cb68ab` | `99ef195` | 2026-12-28 docs: overnight completion status |
| `68afda3` | `b12a69f` | 2026-12-05 feat: add real workspace semantic index benchmark |
| `6b75bda` | `464c31d` | 2026-12-27 build: installable package (hatchling) with developer-toolkit-mcp entry point;  |
| `6e3dacf` | `820b913` | 2026-12-05 feat: implement reusable semantic retrieval engine |
| `6f130fb` | `dcefbe4` | 2026-12-27 bench: add agent isolation, grounded retrieval evaluation and Celery tasks |
| `6f6e49f` | `6c93f4b` | 2026-12-27 bench: Stage 32.0 local-model A/B/C results (81 runs); group D for 32.1; perfor |
| `7079e27` | `7d5d9c7` | 2026-12-28 security: launcher never imports from the working directory (-P); race-free rea |
| `72cf03a` | `5fdd350` | 2026-12-05 feat: implement compact context serialization |
| `738c15e` | `40fddd3` | 2026-12-05 feat: implement deterministic coding task analysis |
| `74e240d` | `b61eafb` | 2026-12-27 fix: lexical fallback also when the query embedding fails after the index was b |
| `758447e` | `3c26b72` | 2026-12-05 feat: implement static Python AST structure analysis |
| `76974f4` | `d331276` | 2026-12-05 feat: implement workspace source code analysis |
| `79bd231` | `81d021e` | 2026-12-27 bench: Stage 31 final held-out results (single run): A0 and selected A2 |
| `7b2cf00` | `6d50bfe` | 2026-12-05 feat: implement local Ollama embedding client |
| `7b34148` | `e5d0005` | 2026-12-27 docs: add README with install, Claude Code setup, tools and limitations |
| `7d29331` | `33969ed` | 2026-12-27 docs: pre-register Stage 31 metrics, thresholds and progress log |
| `7eaf953` | `9dacbdb` | 2026-12-27 bench: record Claude Code A/B (Sonnet, 15 dev tasks) and add toolkit-only condi |
| `840dbbd` | `a7ca7af` | 2026-12-05 feat: add standalone MCP server launcher |
| `881d696` | `e2fe9f5` | 2026-12-05 test: record comparative BM25 retrieval benchmark |
| `8d7163f` | `113a11d` | 2026-12-27 docs: progress before held-out run |
| `8e5b138` | `c49ad6a` | 2026-12-05 feat: implement persistent SQLite embedding cache |
| `8fd7abe` | `a85cf0c` | 2026-12-28 bench: optional regex-default grep for a documented baseline sensitivity run (l |
| `906e119` | `5c5229d` | 2026-12-27 bench: record stdio validation of all 12 MCP tools (80/80 checks) |
| `90b6b8f` | `79cba4d` | 2026-12-27 docs: architecture, retrieval, MCP tools, configuration, security, troubleshoot |
| `933c64d` | `9625942` | 2026-12-27 feat: add search_code, shared source scope, event log and experimental context  |
| `94b366b` | `12de1f4` | 2026-12-05 feat: benchmark semantic retrieval across production and test corpora |
| `98ca3e4` | `5b7e7df` | 2026-12-05 feat: implement Python symbol extraction with lexical scopes |
| `98e3356` | `aaaf48a` | 2026-12-05 feat: add workspace path validation and security tests |
| `9a4595c` | `db5577f` | 2026-12-27 docs: add project instructions for agents |
| `9b914a4` | `ab0542c` | 2026-12-05 test: add twenty held-out context evaluation cases |
| `9baeda9` | `4080671` | 2026-12-28 docs: Stage 37 release handover (decision A: ready for public RC after owner ap |
| `9c044ff` | `b3d6dfb` | 2026-12-27 test: freeze Stage 35 evaluation set (hash, composition, overlap, pinned labels |
| `9c95cc5` | `b240d04` | 2026-12-27 bench: Stage 33.0 audit, frozen 60-task datasets, unified local agent harness a |
| `a0d1a29` | `43cc3a9` | 2026-12-06 improve: clarify MCP tool descriptions for autonomous agent selection |
| `a1f8b66` | `b37e541` | 2026-12-28 bench: Stage 35 exploratory turn-budget runs (Stage 33 dev+val, 4B, N/P x 10/30 |
| `a5ba269` | `ee64813` | 2026-12-05 refactor: extract utility and system tools with unit tests |
| `aa9772e` | `93794c9` | 2026-12-27 bench/docs: Stage 33.9 held-out results (offline, 270 agent runs, judge), answe |
| `aac5370` | `9a471b8` | 2026-12-05 feat: add reproducible context regression benchmark |
| `ad8211e` | `626615d` | 2026-12-27 fix: send tool results as plain text and accept a file scope in search_code |
| `b04c485` | `c9fa995` | 2026-12-27 docs: Stage 33 handover report and final progress state |
| `b15b9f3` | `4bd5825` | 2026-12-05 feat: expose bounded source extraction through MCP |
| `b17032d` | `f35a7ba` | 2026-12-27 fix: recover from a corrupt embedding cache instead of failing every semantic c |
| `b1816cb` | `b9ad5b4` | 2026-12-05 feat: implement workspace-wide Python symbol search |
| `b90848c` | `fc98117` | 2026-12-27 bench: local-model validation driver (OpenJarvis, native vs toolkit) |
| `bdc3ddc` | `f82386c` | 2026-12-27 bench: confirm default retrieval unchanged on OpenJarvis dev (112/112 rows) |
| `c1b83e3` | `04204e0` | 2026-12-27 feat: optional DEVTOOLKIT_TOOLS allowlist for exposed tools |
| `c3176f5` | `ba386c1` | 2026-12-05 feat: implement static Python module resolution |
| `c4b8821` | `d763d36` | 2026-12-05 feat: implement exact semantic vector search with NumPy |
| `c500ecd` | `80f5a8b` | 2026-12-05 feat: implement dependency manifest analysis |
| `c8f2fe5` | `fe68ae0` | 2026-12-27 bench: resolve Stage 33 corpora through repo_root; pin OpenJarvis to a local cl |
| `cd90daa` | `763b6c1` | 2026-12-27 bench: freeze Stage 31 final held-out set (18 tasks, 3 repositories) |
| `cf39cca` | `14999d7` | 2026-12-27 bench: accept declared native tools in the probe; lenient secondary scorer |
| `cf8f718` | `ec09836` | 2026-12-05 feat: implement single-pass context candidate selection |
| `cfece84` | `78feafd` | 2026-12-05 feat: initialize developer toolkit MCP server |
| `d132980` | `2b20818` | 2026-12-28 release: 1.1.0rc1 (not tagged); release notes; project instructions updated |
| `d1985fb` | `8733cb0` | 2026-12-27 bench+docs: Stage 35 pre-registered offline retrieval on fresh set (RRF not bet |
| `d3bf83c` | `694f959` | 2026-12-28 docs+evidence: Stage 37 audit, license, documentation, demo, security/dependenc |
| `d49dcd2` | `2ba2bf0` | 2026-12-05 feat: support nested technology detection in monorepos |
| `d5f0f97` | `91722fa` | 2026-12-05 feat: implement read-only Git repository analysis |
| `d7d4046` | `3bdf247` | 2026-12-27 feat: production RRF ranking for get_task_context (new default) with lexical fa |
| `dbae475` | `016597c` | 2026-12-28 docs: handover draft, progress and checkpoint |
| `dd18d4d` | `9f3c4ce` | 2026-12-05 feat: implement bounded workspace document indexing |
| `de1f172` | `d224005` | 2026-12-27 docs: correct Stage 33 timing |
| `df3777b` | `46b4caf` | 2026-12-28 cli: --help/--version; configuration errors exit 2 with a one-line message inst |
| `df5510b` | `d80fde3` | 2026-12-05 feat: implement evidence-based technology detection |
| `df6b414` | `9592dc3` | 2026-12-05 feat: implement text normalization and BM25 retrieval |
| `e1eca98` | `6cfd23e` | 2026-12-05 feat: implement circular dependency detection using iterative SCC |
| `e749090` | `cca30b5` | 2026-12-28 docs: Stage 35 final validation; README/benchmarks/owner guide updated with con |
| `e7ef932` | `0d19802` | 2026-12-05 feat: add comparative retrieval benchmark and v1 results |
| `ea11758` | `cf095ac` | 2026-12-05 feat: implement workspace-wide Python complexity analysis |
| `ee7fc3a` | `444af70` | 2026-12-05 feat: implement static Python dependency graph analysis |
| `f1a65a4` | `609fb50` | 2026-12-05 bench: evaluate hybrid retrieval and establish semantic-first baseline |
| `f4998f7` | `a15fa57` | 2026-12-06 style: fix nested context managers in telemetry test |
| `f868edc` | `0793f96` | 2026-12-27 bench: fix --repository filter on frozen TaskFile |
| `fda31a3` | `95ae1d3` | 2026-12-05 feat: implement weighted reciprocal rank fusion |

Yeniden yazım öncesi tam yedek (bundle ve çalışma dizini) sahibin makinesinde, depo dışında tutuluyor.
