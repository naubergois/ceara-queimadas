#!/usr/bin/env bash
# Export FIRMS-only vs fused municipal YES metrics for the transfer paper.
# Reuses EXP-ROBUST-005 window (dry season 2025) when experiment runner exists.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/backend/experiments/results/transfer_eo_ablation"
mkdir -p "$OUT"

cat > "$OUT/README.md" <<'EOF'
# Transfer EO ablation exports

Populate with CSVs:

- `ce_firms_only_vs_fused.csv`
- `ma_zero_shot_vs_calibrated.csv`
- `pi_zero_shot_vs_calibrated.csv`
- `tau_sweeps/{CE,MA,PI}.csv`

Primary fused / zero-shot numbers already locked in EXP-ROBUST-005.
FIRMS-only full-season three-class export is the remaining blocker before submission.
EOF

echo "Stub ready at $OUT"
echo "Locked reference: $ROOT/backend/experiments/results/EXP-ROBUST-005_external_states.md"
