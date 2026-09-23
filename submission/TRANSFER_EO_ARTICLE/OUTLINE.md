# Outline — Transfer EO paper

## 1. Introduction
- Problem: open fire products ≠ municipal alerts that transfer across states
- Gap left by companion CE paper: no fusion ablation; threshold transfer not primary claim
- Three questions: fusion gain, zero-shot vs calibrated transfer, sensor extensibility

## 2. Related work
- Active fire RS (MODIS/VIIRS/GOES)
- MapBiomas / Brazilian fire literature
- Operational fusion systems; transferability rarely quantified for municipal alerts

## 3. Methods
- Study areas CE / MA / PI; INPE reference; dry season 2025
- State vector s_t = [H, C, L, R]
- Ablation: FIRMS-only vs fused
- Transfer: zero-shot τ; per-state τ_k
- Extension interface for GOES ABI / Sentinel-3 SLSTR

## 4. Results
- Table CE fused vs FIRMS spatial baseline
- Table zero-shot MA/PI
- Calibration outlook
- GOES negative control (F1≤0.05)

## 5. Discussion
- Novelty = transferable EO protocol, not new detector
- Ops implication: share code, calibrate τ
- Relation to companion paper (self-containment + incremental claims)
- Limits: Cerrado still pending; full FIRMS-only season export pending

## 6. Conclusion
- One paragraph restating numbers + calibration takeaway + next pilots
