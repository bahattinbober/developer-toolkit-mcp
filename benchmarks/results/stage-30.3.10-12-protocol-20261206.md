# Stage 30.3.10–30.3.12: experiment protocol (written before any experimental result)

Recorded on 2026-12-06, before any window, diversity or report configuration
was evaluated on any dataset.

## Datasets
- Development (tuning allowed):
  - `grounded_tasks_development.json` (OpenJarvis, 7 tasks)
  - `grounded_tasks_development_supplement.json` (OpenJarvis, 2 natural-language tasks)
  - `grounded_tasks_celery_development.json` (Celery v5.6.3, 6 tasks)
- Validation (frozen; one run per frozen configuration, no tuning afterwards):
  - `grounded_tasks_validation.json` (OpenJarvis, 9 tasks)
  - `grounded_tasks_celery_validation.json` (Celery, 9 tasks)

## Configurations
All use the semantic ranker, the same embedding model and digest, candidate limit 50, `max_chunks` 20,
budgets 4000, 8000, 12000 and 24000, a per-file cap of min(8000, budget), and the same scope and
dependency expansion.

| Name | Index | Packing |
|---|---|---|
| A0 | symbol (production) | rank order, symbol head (production) |
| A1 | window | rank order, symbol head |
| A2 | window | rank order, matched window |
| B | symbol | diverse, symbol head |
| A2B | window | diverse, matched window |
| C | the A0 and A2B packages with the availability report enabled | size and metadata correctness only |

A2 cannot run without window indexing. A1 → A2 is therefore a conditional contribution, not a
factorial ablation.

## Parameter selection (development only)
- **Window size.** Candidates: (lines 40, overlap 10) and (lines 80, overlap 20).
  - Criterion: the higher mean evidence line coverage of A2 over all development tasks, averaged over the 8k and 12k budgets.
  - If the difference is < 0.01, choose the configuration with fewer index chunks.
- **Diversity penalties** (file, family, residue). Candidates: (3, 3, 10), (6, 6, 10), (1, 1, 10).
  - Criterion: the higher mean evidence line coverage of B over all development tasks, averaged over all four budgets.
  - Ties (< 0.01) go to the lower mean hard-negative character ratio, then to the smallest penalties.
- A2B uses the selected window size and the selected penalties; it is not tuned separately.

The selection is frozen in a JSON record before validation runs.

## Reporting
- Report every per-task change, regressions included.
- Report single-file and multi-file tasks separately.
- Report exact-symbol tasks separately.
- n is small (15 development, 18 validation tasks), so averages are descriptive only.
- No promotion to production defaults in this stage.
