"""
EXP-TRANSFER-001: Cross-state transfer + feature ablation + threshold calibration.

Uses INPE municipal-day aggregates (top-15 municipalities per state, dry season
2025). Features from INPE CSV fields:
  fire history (3-day counts + persistence)  ≈ satellite hotspot activity
  numero_dias_sem_chuva                      ≈ drought / climate proxy
  risco_fogo                                 ≈ fire-risk / land-fuel proxy

Protocol (leakage-aware):
  1. Build samples per state with the same feature layout.
  2. Train a single XGBoost 3-class classifier on Ceará train split only.
  3. Freeze the model; evaluate YES alert on CE/MA/PI test splits (zero-shot).
  4. Ablate feature groups: fire-only, climate-only, risk-only, fire+climate,
     fire+risk, climate+risk, full.
  5. Sweep τ on each target state's calibration slice; report holdout metrics.
  6. Bootstrap 95% CI for YES precision (clustered by resampling test rows).

Run:
  cd backend && ../.venv/bin/python -m experiments.transfer_eo_benchmark
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import f1_score
from xgboost import XGBClassifier

from experiments.extended_temporal_benchmark import (
    build_samples_with_dates,
    eval_yes_alert,
)
from experiments.external_state_benchmark import (
    END,
    START,
    STATE_CONFIG,
    load_inpe_daily,
    state_csv_paths,
)

RESULTS_DIR = Path(__file__).parent / "results"
OUT_DIR = RESULTS_DIR / "transfer_eo_ablation"
FIGURES_DIR = Path(__file__).resolve().parents[2] / "figures"

# Feature layout from build_samples:
# [fire_t-2, fire_t-1, fire_t, dry, risk, pers, fire_t]
FIRE_IDX = [0, 1, 2, 5, 6]
CLIMATE_IDX = [3]  # numero_dias_sem_chuva
RISK_IDX = [4]  # risco_fogo
FULL_IDX = list(range(7))

ABLATIONS = {
    "fire_only": FIRE_IDX,
    "climate_only": CLIMATE_IDX,
    "risk_only": RISK_IDX,
    "fire_climate": FIRE_IDX + CLIMATE_IDX,
    "fire_risk": FIRE_IDX + RISK_IDX,
    "climate_risk": CLIMATE_IDX + RISK_IDX,
    "full": FULL_IDX,
}


def _split_by_time(row_dates: list[str], y: np.ndarray) -> dict[str, np.ndarray]:
    """70/10/20 chronological split on unique dates to reduce leakage."""
    uniq = sorted(set(row_dates))
    n = len(uniq)
    tr_n, va_n = int(n * 0.70), int(n * 0.10)
    train_dates = set(uniq[:tr_n])
    cal_dates = set(uniq[tr_n : tr_n + va_n])
    test_dates = set(uniq[tr_n + va_n :])
    darr = np.array(row_dates)
    return {
        "train": np.isin(darr, list(train_dates)),
        "cal": np.isin(darr, list(cal_dates)),
        "test": np.isin(darr, list(test_dates)),
    }


def _mask_features(X: np.ndarray, keep: list[int]) -> np.ndarray:
    out = np.zeros_like(X)
    out[:, keep] = X[:, keep]
    return out


def _bootstrap_precision(
    y_true: np.ndarray, proba: np.ndarray, thresh: float, n_boot: int = 400, seed: int = 42
) -> dict:
    rng = np.random.default_rng(seed)
    vals = []
    n = len(y_true)
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        a = eval_yes_alert(y_true[idx], proba[idx], thresh=thresh)
        vals.append(a["precision"])
    arr = np.array(vals, dtype=float)
    return {
        "precision_mean": float(arr.mean()),
        "precision_ci95": [float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))],
    }


def _best_threshold(
    y_cal: np.ndarray, proba_cal: np.ndarray, recall_floor: float = 0.90
) -> dict:
    """Maximize precision subject to recall >= floor; fallback to max F1."""
    best = {"thresh": 0.3, "precision": 0.0, "recall": 0.0, "f1": 0.0, "mode": "default"}
    candidates = []
    for t in np.linspace(0.05, 0.95, 37):
        a = eval_yes_alert(y_cal, proba_cal, thresh=float(t))
        p, r = a["precision"], a["recall"]
        f1 = 2 * p * r / (p + r) if (p + r) else 0.0
        candidates.append((float(t), p, r, f1))
    feasible = [c for c in candidates if c[2] >= recall_floor]
    if feasible:
        t, p, r, f1 = max(feasible, key=lambda c: (c[1], c[3]))
        return {"thresh": t, "precision": p, "recall": r, "f1": f1, "mode": f"max_prec_rec>={recall_floor}"}
    t, p, r, f1 = max(candidates, key=lambda c: c[3])
    return {"thresh": t, "precision": p, "recall": r, "f1": f1, "mode": "max_f1_fallback"}


def load_state_pack(state_code: str) -> dict:
    csv_paths = state_csv_paths(state_code)
    dates, muns, fire, aux = load_inpe_daily(csv_paths, START, END)
    X, y, row_dates = build_samples_with_dates(dates, fire, aux)
    splits = _split_by_time(row_dates, y)
    return {
        "state": state_code,
        "label": STATE_CONFIG[state_code]["label"],
        "dates": dates,
        "municipalities": muns,
        "total_focos": int(fire.sum()),
        "num_days": len(dates),
        "X": X,
        "y": y,
        "row_dates": row_dates,
        "splits": splits,
    }


def train_source_model(pack: dict, keep: list[int]) -> XGBClassifier:
    X = _mask_features(pack["X"], keep)
    mask = pack["splits"]["train"]
    clf = XGBClassifier(
        n_estimators=400,
        max_depth=5,
        learning_rate=0.04,
        objective="multi:softprob",
        num_class=3,
        random_state=42,
        n_jobs=4,
    )
    clf.fit(X[mask], pack["y"][mask])
    return clf


def _class_prevalence(y: np.ndarray) -> dict:
    n = max(int(len(y)), 1)
    return {
        "n": int(len(y)),
        "prev_no": float((y == 0).sum() / n),
        "prev_uncertain": float((y == 1).sum() / n),
        "prev_yes": float((y == 2).sum() / n),
        "n_no": int((y == 0).sum()),
        "n_uncertain": int((y == 1).sum()),
        "n_yes": int((y == 2).sum()),
    }


def eval_pack(clf: XGBClassifier, pack: dict, keep: list[int], thresh: float, split: str = "test") -> dict:
    X = _mask_features(pack["X"], keep)
    mask = pack["splits"][split]
    y = pack["y"][mask]
    proba = clf.predict_proba(X[mask])[:, 2]
    alert = eval_yes_alert(y, proba, thresh=thresh)
    pred_yes = proba >= thresh
    alert["macro_f1"] = float(f1_score(y, clf.predict(X[mask]), average="macro", zero_division=0))
    alert["n"] = int(mask.sum())
    alert["yes_support"] = int((y == 2).sum())
    alert["thresh"] = float(thresh)
    alert["fp_rate"] = float(alert["fp"] / max(alert["n"], 1))
    alert["alert_rate"] = float(pred_yes.mean())
    alert["false_alerts_per_100"] = float(100.0 * alert["fp"] / max(alert["n"], 1))
    alert.update(_class_prevalence(y))
    alert.update(_bootstrap_precision(y, proba, thresh))
    return alert


def eval_fire_count_baseline(pack: dict, split: str = "test") -> dict:
    """Simple comparator: YES if today's hotspot count > 0 (fire_t feature index 2)."""
    mask = pack["splits"][split]
    y = pack["y"][mask]
    fire_t = pack["X"][mask, 2]
    proba = (fire_t > 0).astype(float)
    alert = eval_yes_alert(y, proba, thresh=0.5)
    alert["macro_f1"] = float("nan")
    alert["n"] = int(mask.sum())
    alert["yes_support"] = int((y == 2).sum())
    alert["thresh"] = 0.5
    alert["fp_rate"] = float(alert["fp"] / max(alert["n"], 1))
    alert["alert_rate"] = float((proba >= 0.5).mean())
    alert["false_alerts_per_100"] = float(100.0 * alert["fp"] / max(alert["n"], 1))
    alert["protocol"] = "baseline_fire_t_gt_0"
    alert.update(_class_prevalence(y))
    return alert


def pr_curve(clf: XGBClassifier, pack: dict, keep: list[int], split: str = "test") -> list[dict]:
    X = _mask_features(pack["X"], keep)
    mask = pack["splits"][split]
    y = pack["y"][mask]
    proba = clf.predict_proba(X[mask])[:, 2]
    pts = []
    for t in np.linspace(0.05, 0.95, 19):
        a = eval_yes_alert(y, proba, thresh=float(t))
        pts.append({"thresh": float(t), "precision": a["precision"], "recall": a["recall"]})
    return pts


def main() -> None:
    print("EXP-TRANSFER-001: cross-state transfer + ablation + calibration")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    packs = {code: load_state_pack(code) for code in ("CE", "MA", "PI")}
    for code, p in packs.items():
        print(
            f"  loaded {code}: days={p['num_days']} focos={p['total_focos']} "
            f"samples={len(p['y'])} test={int(p['splits']['test'].sum())}"
        )

    # --- Simple baseline: fire_t > 0 (no ML) ---
    baseline_rows = []
    for code, pack in packs.items():
        b = eval_fire_count_baseline(pack, split="test")
        baseline_rows.append({"target_state": code, **b})
        print(
            f"  baseline {code}: P/R={b['precision']:.1%}/{b['recall']:.1%} "
            f"FP/100={b['false_alerts_per_100']:.1f} prev_YES={b['prev_yes']:.1%}"
        )

    # --- Ablations: train on CE, evaluate zero-shot on all states at τ=0.30 ---
    ablation_rows = []
    models = {}
    for name, keep in ABLATIONS.items():
        print(f"  ablation={name} keep={keep}", flush=True)
        clf = train_source_model(packs["CE"], keep)
        models[name] = clf
        for code, pack in packs.items():
            alert = eval_pack(clf, pack, keep, thresh=0.30, split="test")
            ablation_rows.append(
                {
                    "ablation": name,
                    "target_state": code,
                    "train_state": "CE",
                    "protocol": "zero_shot_tau_0.30",
                    **alert,
                }
            )

    # --- Calibration: full model, freeze CE, retune τ on target cal, eval test ---
    full_clf = models["full"]
    keep_full = ABLATIONS["full"]
    calibration_rows = []
    for code, pack in packs.items():
        X = _mask_features(pack["X"], keep_full)
        cal_mask = pack["splits"]["cal"]
        proba_cal = full_clf.predict_proba(X[cal_mask])[:, 2]
        best = _best_threshold(pack["y"][cal_mask], proba_cal, recall_floor=0.90)
        zero = eval_pack(full_clf, pack, keep_full, thresh=0.30, split="test")
        tuned = eval_pack(full_clf, pack, keep_full, thresh=best["thresh"], split="test")
        calibration_rows.append(
            {
                "target_state": code,
                "zero_shot": zero,
                "calibrated": tuned,
                "calibration_choice": best,
            }
        )
        print(
            f"  calib {code}: tau*={best['thresh']:.2f} ({best['mode']}) "
            f"zero P/R={zero['precision']:.1%}/{zero['recall']:.1%} "
            f"tuned P/R={tuned['precision']:.1%}/{tuned['recall']:.1%}"
        )

    # --- PR curves for full model ---
    pr = {code: pr_curve(full_clf, pack, keep_full, split="test") for code, pack in packs.items()}

    fig, ax = plt.subplots(figsize=(6.5, 5))
    colors = {"CE": "#2B5F8A", "MA": "#B15533", "PI": "#2E7D4F"}
    for code, pts in pr.items():
        ax.plot(
            [p["recall"] for p in pts],
            [p["precision"] for p in pts],
            "-o",
            ms=3,
            color=colors[code],
            label=packs[code]["label"],
        )
    ax.set_xlabel("Recall (YES)")
    ax.set_ylabel("Precision (YES)")
    ax.set_xlim(0, 1.02)
    ax.set_ylim(0, 1.02)
    ax.set_title("CE-trained full model — PR on target test splits")
    ax.grid(alpha=0.3)
    ax.legend()
    fig_path = FIGURES_DIR / "transfer-eo-pr-curves.png"
    fig.savefig(fig_path, dpi=200, bbox_inches="tight")
    plt.close(fig)

    # --- Bar figure: zero-shot vs calibrated ---
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    x = np.arange(3)
    w = 0.2
    labels = [packs[c]["label"] for c in ("CE", "MA", "PI")]
    zp = [next(r["zero_shot"]["precision"] for r in calibration_rows if r["target_state"] == c) for c in ("CE", "MA", "PI")]
    zr = [next(r["zero_shot"]["recall"] for r in calibration_rows if r["target_state"] == c) for c in ("CE", "MA", "PI")]
    tp = [next(r["calibrated"]["precision"] for r in calibration_rows if r["target_state"] == c) for c in ("CE", "MA", "PI")]
    tr = [next(r["calibrated"]["recall"] for r in calibration_rows if r["target_state"] == c) for c in ("CE", "MA", "PI")]
    ax.bar(x - 1.5 * w, zp, w, label="Zero-shot P", color="#2B5F8A")
    ax.bar(x - 0.5 * w, zr, w, label="Zero-shot R", color="#7BA3C4")
    ax.bar(x + 0.5 * w, tp, w, label="Calibrated P", color="#B15533")
    ax.bar(x + 1.5 * w, tr, w, label="Calibrated R", color="#D4A090")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 1.08)
    ax.set_ylabel("Score")
    ax.set_title("CE-trained model: zero-shot τ=0.30 vs target-calibrated τ")
    ax.legend(ncol=2, fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    fig2 = FIGURES_DIR / "transfer-eo-zero-vs-calibrated.png"
    fig.savefig(fig2, dpi=200, bbox_inches="tight")
    plt.close(fig)

    payload = {
        "experiment": "EXP-TRANSFER-001",
        "window": {"start": START, "end": END},
        "protocol": {
            "train_state": "CE",
            "feature_layout": [
                "fire_t-2",
                "fire_t-1",
                "fire_t",
                "dias_sem_chuva",
                "risco_fogo",
                "persistence",
                "fire_t_dup",
            ],
            "label": "3-class municipal-day YES/UNCERTAIN/NO from next-day fire persistence rules",
            "reference": "INPE BDQueimadas hotspot counts aggregated to municipality-day (top-15 municipalities)",
            "split": "chronological 70/10/20 by unique dates",
            "zero_shot_threshold": 0.30,
            "note": "Open-Meteo/MapBiomas are represented here by INPE drought and risk fields available in the same CSV; full external API fusion remains in the companion operational paper.",
        },
        "states_meta": {
            code: {
                "label": p["label"],
                "num_days": p["num_days"],
                "total_focos": p["total_focos"],
                "municipalities": p["municipalities"],
                "n_train": int(p["splits"]["train"].sum()),
                "n_cal": int(p["splits"]["cal"].sum()),
                "n_test": int(p["splits"]["test"].sum()),
                "test_prevalence": _class_prevalence(p["y"][p["splits"]["test"]]),
            }
            for code, p in packs.items()
        },
        "baselines": baseline_rows,
        "ablations_zero_shot": ablation_rows,
        "calibration": calibration_rows,
        "pr_curves": pr,
        "figures": [str(fig_path), str(fig2)],
    }

    out_json = OUT_DIR / "EXP-TRANSFER-001.json"
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # Markdown summary
    md = [
        "# EXP-TRANSFER-001 — Cross-state transfer (real run)",
        "",
        f"Window: {START} → {END}",
        "Train: Ceará only. Evaluate: CE / MA / PI test splits.",
        "",
        "## Zero-shot full model (τ=0.30)",
        "",
        "| State | Precision | Recall | P CI95 | n_test | YES support |",
        "|-------|-----------|--------|--------|--------|-------------|",
    ]
    for code in ("CE", "MA", "PI"):
        row = next(r for r in ablation_rows if r["ablation"] == "full" and r["target_state"] == code)
        ci = row["precision_ci95"]
        md.append(
            f"| {code} | {row['precision']:.1%} | {row['recall']:.1%} | "
            f"[{ci[0]:.1%}, {ci[1]:.1%}] | {row['n']} | {row['yes_support']} |"
        )
    md += ["", "## Ablation on CE test (CE-trained)", ""]
    md.append("| Ablation | Precision | Recall |")
    md.append("|----------|-----------|--------|")
    for name in ABLATIONS:
        row = next(r for r in ablation_rows if r["ablation"] == name and r["target_state"] == "CE")
        md.append(f"| {name} | {row['precision']:.1%} | {row['recall']:.1%} |")
    md += ["", "## Target calibration", ""]
    for row in calibration_rows:
        c = row["calibration_choice"]
        z, t = row["zero_shot"], row["calibrated"]
        md.append(
            f"- **{row['target_state']}**: τ*={c['thresh']:.2f} ({c['mode']}); "
            f"zero-shot {z['precision']:.1%}/{z['recall']:.1%} → "
            f"calibrated {t['precision']:.1%}/{t['recall']:.1%}"
        )
    (OUT_DIR / "EXP-TRANSFER-001.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    # LaTeX tables for the manuscript
    def pct(x: float) -> str:
        return f"{x * 100:.1f}\\%"

    tex_transfer = [
        r"\begin{resulttable}{CE-trained full model: zero-shot $\tau=0.30$ vs target-calibrated threshold (dry season 2025 test splits).}{tab:transfer-real}",
        r"\begin{tabular}{@{}lrrrrr@{}}",
        r"\toprule",
        r"\textbf{Target} & \textbf{Zero-shot P} & \textbf{Zero-shot R} & \textbf{$\tau^*$} & \textbf{Cal. P} & \textbf{Cal. R} \\",
        r"\midrule",
    ]
    for row in calibration_rows:
        code = row["target_state"]
        z, t, c = row["zero_shot"], row["calibrated"], row["calibration_choice"]
        tex_transfer.append(
            f"{packs[code]['label']} & {pct(z['precision'])} & {pct(z['recall'])} & "
            f"{c['thresh']:.2f} & {pct(t['precision'])} & {pct(t['recall'])} \\\\"
        )
    tex_transfer += [r"\bottomrule", r"\end{tabular}", r"\end{resulttable}"]
    (OUT_DIR / "tabela_transfer_real.tex").write_text("\n".join(tex_transfer) + "\n", encoding="utf-8")
    (RESULTS_DIR / "tabela_transfer_real.tex").write_text("\n".join(tex_transfer) + "\n", encoding="utf-8")

    tex_abl = [
        r"\begin{resulttable}{Feature ablation on Cear\'{a} test split (model trained on Cear\'{a} only; YES alert @ $\tau=0.30$).}{tab:ablation-real}",
        r"\begin{tabular}{@{}lrr@{}}",
        r"\toprule",
        r"\textbf{Feature set} & \textbf{Precision} & \textbf{Recall} \\",
        r"\midrule",
    ]
    nice = {
        "fire_only": "Fire-history only",
        "climate_only": "Drought-days only",
        "risk_only": "Fire-risk only",
        "fire_climate": "Fire + drought",
        "fire_risk": "Fire + risk",
        "climate_risk": "Drought + risk",
        "full": "Full (fire + drought + risk)",
    }
    for name in ABLATIONS:
        row = next(r for r in ablation_rows if r["ablation"] == name and r["target_state"] == "CE")
        tex_abl.append(f"{nice[name]} & {pct(row['precision'])} & {pct(row['recall'])} \\\\")
    tex_abl += [r"\bottomrule", r"\end{tabular}", r"\end{resulttable}"]
    (OUT_DIR / "tabela_ablation_real.tex").write_text("\n".join(tex_abl) + "\n", encoding="utf-8")
    (RESULTS_DIR / "tabela_ablation_real.tex").write_text("\n".join(tex_abl) + "\n", encoding="utf-8")

    tex_ops = [
        r"\begin{resulttable}{Test-split class prevalence and false-YES load (CE-trained full model @ $\tau=0.30$ vs fire-count baseline).}{tab:ops-load}",
        r"\begin{tabular}{@{}lrrrrr@{}}",
        r"\toprule",
        r"\textbf{Target} & \textbf{YES prev.} & \textbf{Full FP/100} & \textbf{Full alert \%} & \textbf{Base P} & \textbf{Base R} \\",
        r"\midrule",
    ]
    for code in ("CE", "MA", "PI"):
        full = next(r for r in ablation_rows if r["ablation"] == "full" and r["target_state"] == code)
        base = next(r for r in baseline_rows if r["target_state"] == code)
        tex_ops.append(
            f"{packs[code]['label']} & {pct(full['prev_yes'])} & "
            f"{full['false_alerts_per_100']:.1f} & {pct(full['alert_rate'])} & "
            f"{pct(base['precision'])} & {pct(base['recall'])} \\\\"
        )
    tex_ops += [r"\bottomrule", r"\end{tabular}", r"\end{resulttable}"]
    (OUT_DIR / "tabela_ops_load.tex").write_text("\n".join(tex_ops) + "\n", encoding="utf-8")

    print(f"Saved {out_json}")
    print(f"Saved {fig_path}")
    print(f"Saved {fig2}")


if __name__ == "__main__":
    main()
