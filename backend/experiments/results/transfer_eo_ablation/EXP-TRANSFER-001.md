# EXP-TRANSFER-001 — Cross-state transfer (real run)

Window: 2025-07-01 → 2025-12-31
Train: Ceará only. Evaluate: CE / MA / PI test splits.

## Zero-shot full model (τ=0.30)

| State | Precision | Recall | P CI95 | n_test | YES support |
|-------|-----------|--------|--------|--------|-------------|
| CE | 84.8% | 91.6% | [81.6%, 87.7%] | 555 | 450 |
| MA | 61.4% | 85.9% | [56.5%, 66.7%] | 555 | 213 |
| PI | 61.6% | 85.6% | [56.1%, 66.6%] | 555 | 208 |

## Ablation on CE test (CE-trained)

| Ablation | Precision | Recall |
|----------|-----------|--------|
| fire_only | 84.8% | 96.7% |
| climate_only | 89.3% | 81.8% |
| risk_only | 88.7% | 83.3% |
| fire_climate | 84.2% | 92.2% |
| fire_risk | 84.8% | 94.0% |
| climate_risk | 88.3% | 80.9% |
| full | 84.8% | 91.6% |

## Target calibration

- **CE**: τ*=0.62 (max_prec_rec>=0.9); zero-shot 84.8%/91.6% → calibrated 89.6%/78.2%
- **MA**: τ*=0.45 (max_prec_rec>=0.9); zero-shot 61.4%/85.9% → calibrated 73.5%/72.8%
- **PI**: τ*=0.40 (max_prec_rec>=0.9); zero-shot 61.6%/85.6% → calibrated 68.3%/72.6%
