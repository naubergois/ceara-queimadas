"""
EXP-TRANSFER-003: Adaptation baselines vs zero-shot / calibrated transfer.

Compares, on EXP-TRANSFER-002 multi-source features (Open-Meteo + land):
  1. zero_shot     — CE-trained, τ=0.30
  2. calibrated    — CE-trained, τ* from target cal slice
  3. target_train  — XGB trained only on target train; τ* on target cal
  4. pooled        — XGB trained on CE train ∪ target train; τ* on target cal
  5. fire_baseline — fire_t > 0

Run (uses Open-Meteo / INPE caches from EXP-TRANSFER-002):
  cd backend && ../.venv/bin/python -m experiments.transfer_eo_adaptation
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from xgboost import XGBClassifier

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


def _train(X: np.ndarray, y: np.ndarray) -> XGBClassifier:
    clf = XGBClassifier(
        n_estimators=400,
        max_depth=5,
        learning_rate=0.04,
        objective="multi:softprob",
        num_class=3,
        random_state=42,
        n_jobs=4,
    )
    clf.fit(X, y)
    return clf


def _eval_with_tau_star(clf: XGBClassifier, pack: dict, keep: list[int]) -> dict:
    X = _mask_features(pack["X"], keep)
    cal = pack["splits"]["cal"]
    proba_cal = clf.predict_proba(X[cal])[:, 2]
    best = _best_threshold(pack["y"][cal], proba_cal, recall_floor=0.90)
    tuned = eval_pack(clf, pack, keep, thresh=best["thresh"], split="test")
    return {"calibration_choice": best, "test": tuned}


def main() -> None:
    print("EXP-TRANSFER-003: adaptation baselines")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    packs = {}
    for code in CODES:
        print(f"Loading {code} ...", flush=True)
        packs[code] = load_state_pack_ms(code)

    # CE source model
    ce = packs["CE"]
    ce_clf = train_source_model(ce, KEEP)
    X_ce = _mask_features(ce["X"], KEEP)
    y_ce = ce["y"]
    ce_train = ce["splits"]["train"]

    rows = []
    for code in CODES:
        pack = packs[code]
        X = _mask_features(pack["X"], KEEP)
        y = pack["y"]
        tr, cal, te = pack["splits"]["train"], pack["splits"]["cal"], pack["splits"]["test"]

        # 1) zero-shot
        zero = eval_pack(ce_clf, pack, KEEP, thresh=0.30, split="test")
        rows.append({"target": code, "protocol": "zero_shot", **zero})

        # 2) calibrated CE
        cal_out = _eval_with_tau_star(ce_clf, pack, KEEP)
        rows.append(
            {
                "target": code,
                "protocol": "ce_calibrated",
                "tau_star": cal_out["calibration_choice"]["thresh"],
                **cal_out["test"],
            }
        )

        # 3) target-trained
        tgt_clf = _train(X[tr], y[tr])
        tgt_out = _eval_with_tau_star(tgt_clf, pack, KEEP)
        rows.append(
            {
                "target": code,
                "protocol": "target_trained",
                "tau_star": tgt_out["calibration_choice"]["thresh"],
                **tgt_out["test"],
            }
        )

        # 4) pooled CE∪target train
        X_pool = np.vstack([X_ce[ce_train], X[tr]])
        y_pool = np.concatenate([y_ce[ce_train], y[tr]])
        pool_clf = _train(X_pool, y_pool)
        pool_out = _eval_with_tau_star(pool_clf, pack, KEEP)
        rows.append(
            {
                "target": code,
                "protocol": "pooled_ce_target",
                "tau_star": pool_out["calibration_choice"]["thresh"],
                **pool_out["test"],
            }
        )

        # 5) fire baseline
        base = eval_fire_count_baseline(pack, split="test")
        rows.append({"target": code, **base, "protocol": "fire_baseline"})

        print(
            f"  {code}: zero={zero['precision']:.1%}/{zero['recall']:.1%}  "
            f"cal={cal_out['test']['precision']:.1%}/{cal_out['test']['recall']:.1%}  "
            f"tgt={tgt_out['test']['precision']:.1%}/{tgt_out['test']['recall']:.1%}  "
            f"pool={pool_out['test']['precision']:.1%}/{pool_out['test']['recall']:.1%}  "
            f"base={base['precision']:.1%}/{base['recall']:.1%}",
            flush=True,
        )

    payload = {
        "experiment": "EXP-TRANSFER-003",
        "features": "EXP-TRANSFER-002 multi-source (Open-Meteo drought + Cerrado-share)",
        "protocols": [
            "zero_shot",
            "ce_calibrated",
            "target_trained",
            "pooled_ce_target",
            "fire_baseline",
        ],
        "results": rows,
        "states": {c: MULTI_STATE_CONFIG[c]["label"] for c in CODES},
    }
    out = OUT_DIR / "EXP-TRANSFER-003.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def pct(x: float) -> str:
        return f"{x * 100:.1f}\\%"

    # compact table: protocol × target precision (recall in parens) for external targets
    protocols = ["zero_shot", "ce_calibrated", "target_trained", "pooled_ce_target", "fire_baseline"]
    nice = {
        "zero_shot": "Zero-shot CE ($\\tau{=}0.30$)",
        "ce_calibrated": "CE + target $\\tau^*$",
        "target_trained": "Target-trained + $\\tau^*$",
        "pooled_ce_target": "Pooled CE$\\cup$target + $\\tau^*$",
        "fire_baseline": "Fire-count baseline",
    }
    tex = [
        r"\begin{resulttable}{EXP-TRANSFER-003: adaptation protocols on multi-source features (test YES precision / recall).}{tab:adapt}",
        r"\begin{tabular}{@{}lcccc@{}}",
        r"\toprule",
        r"\textbf{Protocol} & \textbf{CE} & \textbf{MA} & \textbf{PI} & \textbf{TO} \\",
        r"\midrule",
    ]
    for prot in protocols:
        cells = [nice[prot]]
        for code in CODES:
            r = next(x for x in rows if x["target"] == code and x["protocol"] == prot)
            cells.append(f"{pct(r['precision'])}/{pct(r['recall'])}")
        tex.append(" & ".join(cells) + r" \\")
    tex += [r"\bottomrule", r"\end{tabular}", r"\end{resulttable}"]
    (OUT_DIR / "tabela_adapt_003.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")

    md = ["# EXP-TRANSFER-003 — Adaptation baselines", ""]
    md.append("| Protocol | CE | MA | PI | TO |")
    md.append("|----------|----|----|----|----|")
    for prot in protocols:
        cells = [prot]
        for code in CODES:
            r = next(x for x in rows if x["target"] == code and x["protocol"] == prot)
            cells.append(f"{r['precision']:.1%}/{r['recall']:.1%}")
        md.append("| " + " | ".join(cells) + " |")
    (OUT_DIR / "EXP-TRANSFER-003.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
