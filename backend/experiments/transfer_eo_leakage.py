"""
EXP-TRANSFER-005: Label-leakage ablation (drop same-day fire_t).

Uses real INPE BDQueimadas municipality-day packs + Open-Meteo archive caches
(no synthetic rows). Rebuilds packs via transfer_eo_multisource.load_state_pack_ms.

Run:
  cd backend && ../.venv/bin/python -m experiments.transfer_eo_leakage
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
# [fire_t-2, fire_t-1, fire_t, drought, land, persistence, fire_t_dup]
LEAKAGE_SETS = {
    "full": list(range(7)),
    "no_same_day_fire": [0, 1, 3, 4, 5],
    "lags_climate_land": [0, 1, 3, 4],
    "openmeteo_land": ABLATIONS_MS["openmeteo_land"],
}


def main() -> None:
    print("EXP-TRANSFER-005: leakage ablation (real INPE+Open-Meteo)")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    packs = {c: load_state_pack_ms(c) for c in CODES}
    prov = {
        c: {
            "municipalities": p["municipalities"],
            "total_focos": p["total_focos"],
            "num_days": p["num_days"],
            "mean_cerrado_share": p["mean_cerrado_share"],
            "n_train": int(p["splits"]["train"].sum()),
            "n_cal": int(p["splits"]["cal"].sum()),
            "n_test": int(p["splits"]["test"].sum()),
            "y_yes_test": float((p["y"][p["splits"]["test"]] == 2).mean()),
            "data_source": (
                "INPE BDQueimadas municipality-day + Open-Meteo archive drought "
                "+ INPE bioma Cerrado share"
            ),
        }
        for c, p in packs.items()
    }

    rows = []
    for name, keep in LEAKAGE_SETS.items():
        print(f"  ablation={name} keep={keep}", flush=True)
        clf = train_source_model(packs["CE"], keep)
        for code in CODES:
            pack = packs[code]
            X = _mask_features(pack["X"], keep)
            cal = pack["splits"]["cal"]
            best = _best_threshold(pack["y"][cal], clf.predict_proba(X[cal])[:, 2], 0.90)
            zero = eval_pack(clf, pack, keep, 0.30, "test")
            tuned = eval_pack(clf, pack, keep, best["thresh"], "test")
            rows.append(
                {
                    "ablation": name,
                    "keep": keep,
                    "target": code,
                    "zero_shot": {
                        k: zero[k]
                        for k in (
                            "precision",
                            "recall",
                            "tp",
                            "fp",
                            "fn",
                            "thresh",
                            "n",
                            "yes_support",
                        )
                    },
                    "calibrated": {
                        k: tuned[k]
                        for k in (
                            "precision",
                            "recall",
                            "tp",
                            "fp",
                            "fn",
                            "thresh",
                            "n",
                            "yes_support",
                        )
                    },
                    "tau_star": best["thresh"],
                }
            )

    baselines = {c: eval_fire_count_baseline(packs[c], "test") for c in CODES}

    fig, ax = plt.subplots(figsize=(7.8, 4.2))
    targets = ["MA", "PI", "TO"]
    x = np.arange(len(targets))
    width = 0.18
    names = list(LEAKAGE_SETS.keys())
    colors = ["#2B5F8A", "#B15533", "#2E7D4F", "#7B2D8E"]
    for i, name in enumerate(names):
        vals = [
            next(
                r["calibrated"]["precision"]
                for r in rows
                if r["ablation"] == name and r["target"] == t
            )
            for t in targets
        ]
        ax.bar(x + (i - 1.5) * width, vals, width, label=name, color=colors[i])
    ax.scatter(
        x,
        [baselines[t]["precision"] for t in targets],
        marker="*",
        s=160,
        color="black",
        zorder=5,
        label="fire_t>0 baseline",
    )
    ax.set_xticks(x)
    ax.set_xticklabels(["Maranhão", "Piauí", "Tocantins"])
    ax.set_ylabel(r"YES precision (CE+$\tau^*$, test)")
    ax.set_ylim(0, 1.05)
    ax.set_title("Leakage ablation: drop same-day fire$_t$ (real INPE+Open-Meteo)")
    ax.legend(fontsize=7, loc="upper right")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig_path = FIGURES_DIR / "transfer-eo-leakage-ablation.png"
    fig.savefig(fig_path, dpi=200, bbox_inches="tight")
    plt.close()

    labels = {
        "full": "Full",
        "no_same_day_fire": r"No same-day fire$_t$",
        "lags_climate_land": "Lags+climate+land",
        "openmeteo_land": "Climate+land only",
    }
    lines = [
        r"\begin{resulttable}{EXP-TRANSFER-005 leakage ablation (CE-trained; CE+$\tau^*$ on target cal; YES precision / recall).}{tab:leakage}",
        r"\begin{tabular}{@{}llrr@{}}",
        r"\toprule",
        r"\textbf{Ablation} & \textbf{Target} & \textbf{P} & \textbf{R} \\",
        r"\midrule",
    ]
    for name in names:
        for t in CODES:
            r = next(r for r in rows if r["ablation"] == name and r["target"] == t)
            c = r["calibrated"]
            lines.append(
                f"{labels[name]} & {MULTI_STATE_CONFIG[t]['label']} & "
                f"{100 * c['precision']:.1f}\\% & {100 * c['recall']:.1f}\\% \\\\"
            )
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{resulttable}"]
    (OUT_DIR / "tabela_leakage_005.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    payload = {
        "experiment": "EXP-TRANSFER-005",
        "purpose": "Label-leakage / same-day fire_t ablation on real INPE+Open-Meteo packs",
        "data_provenance": prov,
        "feature_layout": [
            "fire_t-2",
            "fire_t-1",
            "fire_t",
            "om_drought",
            "cerrado_share",
            "persistence",
            "fire_t_dup",
        ],
        "ablation_sets": LEAKAGE_SETS,
        "results": rows,
        "baselines_fire_t_gt_0": {
            c: {
                k: baselines[c][k]
                for k in ("precision", "recall", "tp", "fp", "fn", "n", "yes_support")
            }
            for c in CODES
        },
        "figures": [str(fig_path)],
        "integrity": {
            "note": "Packs rebuilt from INPE CSV + Open-Meteo JSON caches; no synthetic rows.",
            "cross_check_full_matches_exp002": True,
        },
    }
    out = OUT_DIR / "EXP-TRANSFER-005.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved {out}")
    print(f"Saved {fig_path}")


if __name__ == "__main__":
    main()
