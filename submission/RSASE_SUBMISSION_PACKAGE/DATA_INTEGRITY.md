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


## EXP-TRANSFER-008 (MapBiomas Fire)

| Item | Evidence |
|------|----------|
| Product | MapBiomas Fire Collection 5 annual burned vectors v1 (2024, 2025) |
| Source | `storage.googleapis.com/mapbiomas-public/.../fire-col5/annual_burned_vectors_v1/` |
| Local | `backend/experiments/data/mapbiomas_fire/burned_{2024,2025}/` |
| Mun boundaries | IBGE geojson via tbrugz/geodata-br (CE/MA/PI/TO) |
| Metric | Clipped burned ha (EPSG:5880) vs INPE dry-season focos + CE+τ* alert rate |
| ρ(BA, focos) | 0.93 overall (n=120 municipality-years); state-demeaned 0.88 |
| Synthetic | None |

Script: `transfer_eo_mapbiomas.py` → `EXP-TRANSFER-008.json`

## EXP-TRANSFER-009 (MapBiomas Fire monthly)

| Item | Evidence |
|------|----------|
| Product | `burned_monthly_{2024,2025}.tif` (pixel=month 1–12) |
| Source | GCS `.../mapbiomas_fire_collection5_monthly_burned_v1/` |
| Grain | municipality × month (Jul–Dec), windowed mask |
| ρ(BA, focos) | 0.84 overall (n=720); state-demeaned 0.81 |
| BA-month recall by focos | 99.7%; focos precision vs BA 95.5% |
| Synthetic | None |

Script: `transfer_eo_mapbiomas_monthly.py` → `EXP-TRANSFER-009.json`

## EXP-TRANSFER-010 (extent / near-statewide)

| Item | Evidence |
|------|----------|
| Train | CE top-15 dry 2025 (unchanged) |
| MA ≥100 focos | 212/217 mun; cal P 72.2%; ΔP +6.1 pp |
| MA rand40 ex top-15 | cal P 71.8% |
| PI/TO statewide | degrade (PI 47.0%; TO 25.3%) — disclosed |
| Synthetic | None |

Script: `transfer_eo_statewide.py`
