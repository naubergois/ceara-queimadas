"""
EXP-TRANSFER-004: Domain-shift diagnostics + operational workload.

Requires Open-Meteo/INPE caches from EXP-TRANSFER-002.

Run:
  cd backend && ../.venv/bin/python -m experiments.transfer_eo_diagnostics
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from experiments.transfer_eo_benchmark import (
    FIGURES_DIR,
    OUT_DIR,
    _best_threshold,
    _mask_features,
    eval_fire_count_baseline,
    eval_pack,
    train_source_model,
)
from experiments.transfer_eo_multisource import (
    ABLATIONS_MS,
    MULTI_STATE_CONFIG,
    load_state_pack_ms,
)

CODES = ("CE", "MA", "PI", "TO")
KEEP = ABLATIONS_MS["full"]
FEAT = [
    "fire_t-2",
    "fire_t-1",
    "fire_t",
    "om_drought",
    "cerrado_share",
    "persistence",
    "fire_t_dup",
]


def smd(a: np.ndarray, b: np.ndarray) -> float:
    a = a.astype(float)
    b = b.astype(float)
    s = np.sqrt(0.5 * (a.var() + b.var()) + 1e-12)
    return float((b.mean() - a.mean()) / s)


def main() -> None:
    print("EXP-TRANSFER-004: domain-shift + workload")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    packs = {c: load_state_pack_ms(c) for c in CODES}
    ce_clf = train_source_model(packs["CE"], KEEP)
    Xce = _mask_features(packs["CE"]["X"], KEEP)[packs["CE"]["splits"]["train"]]

    shift_rows = []
    for code in CODES:
        Xt = _mask_features(packs[code]["X"], KEEP)[packs[code]["splits"]["train"]]
        y = packs[code]["y"][packs[code]["splits"]["test"]]
        row = {
            "target": code,
            **{name: smd(Xce[:, j], Xt[:, j]) for j, name in enumerate(FEAT)},
            "yes_prev_test": float((y == 2).mean()),
            "mean_fire_t_test": float(packs[code]["X"][packs[code]["splits"]["test"], 2].mean()),
            "mean_drought_test": float(packs[code]["X"][packs[code]["splits"]["test"], 3].mean()),
            "cerrado_share": packs[code]["mean_cerrado_share"],
        }
        shift_rows.append(row)

    wl = []
    for code in CODES:
        pack = packs[code]
        X = _mask_features(pack["X"], KEEP)
        cal = pack["splits"]["cal"]
        best = _best_threshold(pack["y"][cal], ce_clf.predict_proba(X[cal])[:, 2], 0.90)
        zero = eval_pack(ce_clf, pack, KEEP, 0.30, "test")
        tuned = eval_pack(ce_clf, pack, KEEP, best["thresh"], "test")
        base = eval_fire_count_baseline(pack, "test")
        for name, m in [
            ("zero_shot", zero),
            ("ce_calibrated", tuned),
            ("fire_baseline", base),
        ]:
            n = m["n"]
            if name == "fire_baseline":
                yes = m["yes_support"]
                tp = int(round(m["recall"] * yes))
                fn = yes - tp
                p = max(m["precision"], 1e-9)
                fp = int(round(tp / p - tp)) if p > 0 else 0
            else:
                tp, fp, fn = m["tp"], m["fp"], m["fn"]
            alerts = tp + fp
            wl.append(
                {
                    "target": code,
                    "protocol": name,
                    "n": n,
                    "tp": tp,
                    "fp": fp,
                    "fn": fn,
                    "alerts": alerts,
                    "alerts_per_100": 100 * alerts / n,
                    "precision": m["precision"],
                    "recall": m["recall"],
                    "missed_yes": fn,
                    "false_yes": fp,
                    "tau": m.get("thresh"),
                }
            )

    # figures
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    ax = axes[0]
    x = np.arange(4)
    prev = [next(r["yes_prev_test"] for r in shift_rows if r["target"] == c) for c in CODES]
    cer = [next(r["cerrado_share"] for r in shift_rows if r["target"] == c) for c in CODES]
    ax.bar(x - 0.18, prev, 0.36, label="YES prevalence (test)", color="#2B5F8A")
    ax.bar(x + 0.18, cer, 0.36, label="Cerrado share", color="#B15533")
    ax.set_xticks(x)
    ax.set_xticklabels([MULTI_STATE_CONFIG[c]["label"] for c in CODES], fontsize=8)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Fraction")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    ax.set_title("Label prevalence vs biome context")

    ax = axes[1]
    smd_d = [next(r["om_drought"] for r in shift_rows if r["target"] == c) for c in CODES]
    smd_f = [next(r["fire_t"] for r in shift_rows if r["target"] == c) for c in CODES]
    ax.bar(x - 0.18, smd_d, 0.36, label="SMD om_drought", color="#2E7D4F")
    ax.bar(x + 0.18, smd_f, 0.36, label="SMD fire_t", color="#7B2D8E")
    ax.axhline(0, color="k", lw=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels([MULTI_STATE_CONFIG[c]["label"] for c in CODES], fontsize=8)
    ax.set_ylabel("SMD vs CE train")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    ax.set_title("Feature shift CE → target")
    fig.tight_layout()
    fig_path = FIGURES_DIR / "transfer-eo-domain-shift.png"
    fig.savefig(fig_path, dpi=200, bbox_inches="tight")
    plt.close()

    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    width = 0.25
    for i, prot in enumerate(["zero_shot", "ce_calibrated", "fire_baseline"]):
        vals = [
            next(r["false_yes"] for r in wl if r["target"] == c and r["protocol"] == prot)
            for c in ("MA", "PI", "TO")
        ]
        ax.bar(np.arange(3) + (i - 1) * width, vals, width, label=prot)
    ax.set_xticks(np.arange(3))
    ax.set_xticklabels(["Maranhão", "Piauí", "Tocantins"])
    ax.set_ylabel("False YES on test (n=555)")
    ax.set_title("Operational false-alert load by protocol")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    fig2 = FIGURES_DIR / "transfer-eo-workload-fp.png"
    fig.savefig(fig2, dpi=200, bbox_inches="tight")
    plt.close()

    payload = {
        "experiment": "EXP-TRANSFER-004",
        "smd_vs_ce_train": shift_rows,
        "workload": wl,
        "figures": [str(fig_path), str(fig2)],
    }
    out = OUT_DIR / "EXP-TRANSFER-004.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved {out}")
    print(f"Saved {fig_path}")
    print(f"Saved {fig2}")


if __name__ == "__main__":
    main()
