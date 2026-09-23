# EXP-TRANSFER-002 — Multi-source + Cerrado pilot

Window: 2025-07-01 → 2025-12-31
Train: Ceará only. Features: fire (INPE) + Open-Meteo drought + Cerrado-share land.

## Zero-shot full (τ=0.30)

| State | Prec | Rec | YES prev | Cerrado share |
|-------|------|-----|----------|---------------|
| CE | 84.4% | 98.9% | 81.1% | 0.00 |
| MA | 59.5% | 98.1% | 38.4% | 0.99 |
| PI | 58.8% | 98.0% | 35.7% | 0.54 |
| TO | 35.7% | 96.6% | 16.0% | 1.00 |

## Calibration

- **CE**: τ*=0.62; 84.4%/98.9% → 90.8%/81.1%
- **MA**: τ*=0.70; 59.5%/98.1% → 76.4%/57.7%
- **PI**: τ*=0.47; 58.8%/98.0% → 68.6%/70.7%
- **TO**: τ*=0.37; 35.7%/96.6% → 44.4%/70.8%
