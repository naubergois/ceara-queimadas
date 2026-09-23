# Data & experiment integrity — Transfer EO (RSASE)

**Date:** 2026-09-23  
**Claim:** All EXP-TRANSFER-001–005 numbers come from real INPE BDQueimadas hotspot extracts and Open-Meteo archive responses. No synthetic municipality-days.

## Source files

| State | File | Evidence |
|-------|------|----------|
| CE | `data/inpe_focos_ce/focos_ce_INPE_2024_2026.csv` (~17 MB; INPE columns `lat,lon,data_pas,satelite,municipio,bioma,...`) | 94 135 rows in 2025; dry-season Jul–Dec present |
| MA | `backend/experiments/data/inpe_monthly_br/focos_ma_dry_2025.csv` | 550 575 hotspot rows; 2025-07-01→12-31 |
| PI | `.../focos_pi_dry_2025.csv` | 335 530 rows |
| TO | `.../focos_to_dry_2025.csv` | 348 235 rows |
| Climate | `backend/experiments/data/open_meteo_archive/*.json` (60 files) | Open-Meteo `daily.precipitation_sum` etc. at municipal centroids |

## Experiment cross-checks

| Check | Result |
|-------|--------|
| EXP-002 vs EXP-004 YES prevalence CE/MA/PI/TO | Exact match |
| EXP-002 vs EXP-004 MA FP zero-shot / CE+τ* | 142 / 38 match |
| EXP-005 full CE+τ* vs EXP-002 calibrated P | MA 76.4%, PI 68.6%, TO 44.4% match |
| Top-15 focos totals in manuscript | CE 24 573; MA 233 854; PI 145 220; TO 201 307 (from packs) |

## EXP-TRANSFER-005 (leakage)

Dropping same-day `fire_t` (+ duplicate): MA calibrated P 76.4%→73.4%; PI 68.6%→66.5%; TO 44.4%→43.1%.  
Climate+land only collapses to class prevalence → fire-history lags are necessary; same-day fire_t is not.

## Scripts

- `transfer_eo_benchmark.py` (001)
- `transfer_eo_multisource.py` (002)
- `transfer_eo_adaptation.py` (003)
- `transfer_eo_diagnostics.py` (004)
- `transfer_eo_leakage.py` (005)

JSON archives: `backend/experiments/results/transfer_eo_ablation/EXP-TRANSFER-00{1..5}.json`

## EXP-TRANSFER-006 (multi-year + LOMO)

| Item | Evidence |
|------|----------|
| 2024 INPE source | `focos_br_todos-sats_2024.csv` (official annual; filtered Jul–Dec) |
| 2024 state extracts | `focos_{ce,ma,pi,to}_dry_2024.csv` |
| CE2025→MA2024 cal P | 81.6% (prev YES 69.2%) |
| CE2025→MA2025 cal P | 72.2% INPE-native (Open-Meteo stack remains 76.4% in EXP-002) |
| LOMO CE 2025 | mean precision 0.883 ± 0.081 (15 municipalities) |
| Synthetic rows | None |

