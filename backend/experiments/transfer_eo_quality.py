"""
EXP-TRANSFER-007: Acceptance-quality hardening on real INPE data.

1) Three dry seasons (2023/2024/2025) — CE 2025 train → targets each year
2) Three-class confusion matrices (NO/UNCERTAIN/YES) under zero-shot and CE+τ*
3) Bootstrap 95% CI on precision difference (calibrated − zero-shot)
4) Top-15 vs top-30 municipality sensitivity (MA/PI/TO 2025)

Run:
  cd backend && ../.venv/bin/python -m experiments.transfer_eo_quality
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import confusion_matrix

from experiments.external_state_benchmark import CACHE_DIR, CE_CSV
from experiments.transfer_eo_benchmark import (
    FIGURES_DIR,
    OUT_DIR,
    _best_threshold,
    _mask_features,
    eval_pack,
    train_source_model,
)
from experiments.transfer_eo_multisource import ABLATIONS_MS, MULTI_STATE_CONFIG
from experiments.transfer_eo_multiyear import load_inpe_native_year

KEEP = ABLATIONS_MS["full"]
CODES = ("CE", "MA", "PI", "TO")
YEARS = ("2023", "2024", "2025")


def paths_for(year: str, code: str) -> list[Path]:
    if year == "2025" and code == "CE":
        return [CE_CSV]
    return [CACHE_DIR / f"focos_{code.lower()}_dry_{year}.csv"]


def build_pack(year: str, code: str, n_top: int = 15, fixed_muns: list[str] | None = None) -> dict:
    paths = paths_for(year, code)
    for p in paths:
        if not p.exists():
            raise FileNotFoundError(p)
    start, end = f"{year}-07-01", f"{year}-12-31"
    if fixed_muns is None and n_top != 15:
        pack = _load_top_n(paths, start, end, n_top)
    else:
        pack = load_inpe_native_year(paths, start, end, fixed_muns=fixed_muns)
    pack.update(
        {
            "state": code,
            "year": year,
            "label": MULTI_STATE_CONFIG[code]["label"],
            "n_top": n_top if fixed_muns is None else len(fixed_muns or []),
        }
    )
    return pack


def _load_top_n(csv_paths, start, end, n_top: int) -> dict:
    """Like load_inpe_native_year but top-n municipalities."""
    import csv
    from collections import defaultdict
    from datetime import datetime, timedelta
    from experiments.extended_temporal_benchmark import build_samples_with_dates, norm_mun
    from experiments.transfer_eo_benchmark import _split_by_time

    start_d = datetime.strptime(start, "%Y-%m-%d")
    end_d = datetime.strptime(end, "%Y-%m-%d")
    counts: dict[tuple[str, str], int] = defaultdict(int)
    drought_acc: dict[tuple[str, str], list[float]] = defaultdict(list)
    biome_cerrado: dict[str, list[int]] = defaultdict(list)
    lat_acc: dict[str, list[float]] = defaultdict(list)
    lon_acc: dict[str, list[float]] = defaultdict(list)

    def _f(row, *keys):
        for k in keys:
            v = row.get(k)
            if v is None or v == "":
                continue
            try:
                return float(v)
            except ValueError:
                continue
        return None

    for csv_path in csv_paths:
        with csv_path.open(newline="", encoding="utf-8", errors="replace") as f:
            reader = csv.DictReader(f)
            for row in reader:
                raw = row.get("data_pas") or row.get("data_hora_gmt") or ""
                try:
                    dt = datetime.strptime(str(raw)[:10], "%Y-%m-%d")
                except ValueError:
                    continue
                if dt < start_d or dt > end_d:
                    continue
                mun = norm_mun(row.get("municipio", ""))
                if not mun:
                    continue
                dkey = dt.strftime("%Y-%m-%d")
                counts[(dkey, mun)] += 1
                bio = (row.get("bioma") or "").strip().upper()
                biome_cerrado[mun].append(1 if "CERRADO" in bio else 0)
                dry = _f(row, "numero_dias_sem_chuva")
                if dry is not None:
                    drought_acc[(dkey, mun)].append(dry)
                lat = _f(row, "lat", "latitude")
                lon = _f(row, "lon", "longitude")
                if lat is not None and lon is not None:
                    lat_acc[mun].append(lat)
                    lon_acc[mun].append(lon)

    mun_totals: dict[str, int] = defaultdict(int)
    for (_, mun), c in counts.items():
        mun_totals[mun] += c
    top_mun = sorted(mun_totals, key=mun_totals.get, reverse=True)[:n_top]

    cur = start_d
    calendar = []
    while cur <= end_d:
        calendar.append(cur.strftime("%Y-%m-%d"))
        cur += timedelta(days=1)
    observed = sorted({d for d, m in counts if m in top_mun})
    all_dates = [d for d in calendar if observed[0] <= d <= observed[-1]] if observed else calendar
    d_idx = {d: i for i, d in enumerate(all_dates)}
    m_idx = {m: i for i, m in enumerate(top_mun)}
    fire = np.zeros((len(all_dates), len(top_mun)))
    aux = np.zeros((len(all_dates), len(top_mun), 2), dtype=np.float32)
    for (dkey, mun), c in counts.items():
        if mun not in m_idx or dkey not in d_idx:
            continue
        i, j = d_idx[dkey], m_idx[mun]
        fire[i, j] = c
        if drought_acc[(dkey, mun)]:
            aux[i, j, 0] = float(np.mean(drought_acc[(dkey, mun)]))
    mun_meta = {}
    for m in top_mun:
        share = float(np.mean(biome_cerrado[m])) if biome_cerrado[m] else 0.0
        mun_meta[m] = {
            "lat": float(np.mean(lat_acc[m])) if lat_acc[m] else None,
            "lon": float(np.mean(lon_acc[m])) if lon_acc[m] else None,
            "cerrado_share": share,
            "n_focos": int(mun_totals.get(m, 0)),
        }
        aux[:, m_idx[m], 1] = share
    X, y, row_dates = build_samples_with_dates(all_dates, fire, aux)
    splits = _split_by_time(row_dates, y)
    return {
        "municipalities": top_mun,
        "mun_meta": mun_meta,
        "total_focos": int(fire.sum()),
        "num_days": len(all_dates),
        "mean_cerrado_share": float(np.mean([mun_meta[m]["cerrado_share"] for m in top_mun])),
        "drought_coverage": float(np.mean(aux[:, :, 0] > 0)),
        "X": X,
        "y": y,
        "row_dates": row_dates,
        "splits": splits,
    }


def three_class_preds(clf, pack, keep, thresh: float, split: str = "test"):
    X = _mask_features(pack["X"], keep)
    mask = pack["splits"][split]
    proba = clf.predict_proba(X[mask])
    y = pack["y"][mask]
    # map: YES if p_yes>=tau else argmax among NO/UNCERTAIN from remaining mass
    p_yes = proba[:, 2]
    pred = np.argmax(proba, axis=1)
    pred = np.where(p_yes >= thresh, 2, pred)
    # if assigned YES by argmax but below thresh, demote to UNCERTAIN/NO by argmax of first two
    below = p_yes < thresh
    pred[below] = np.argmax(proba[below][:, :2], axis=1)
    return y, pred, p_yes


def bootstrap_delta_precision(y, proba, t0, t1, n_boot=400, seed=42):
    rng = np.random.default_rng(seed)
    deltas = []
    n = len(y)

    def prec(y_s, proba_s, thr):
        yes = y_s == 2
        pred_yes = proba_s >= thr
        tp = int((pred_yes & yes).sum())
        fp = int((pred_yes & ~yes).sum())
        return tp / max(tp + fp, 1)

    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        d = prec(y[idx], proba[idx], t1) - prec(y[idx], proba[idx], t0)
        deltas.append(d)
    arr = np.asarray(deltas)
    return {
        "delta_mean": float(arr.mean()),
        "ci95": [float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))],
    }


def main() -> None:
    print("EXP-TRANSFER-007: 3-season + confusion + bootstrap ΔP + top-30")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    # Anchor muns on 2025 top-15
    packs15: dict = {"2025": {}, "2024": {}, "2023": {}}
    for code in CODES:
        packs15["2025"][code] = build_pack("2025", code, n_top=15, fixed_muns=None)
        p = packs15["2025"][code]
        print(
            f"  2025/{code} top15 focos={p['total_focos']} prev={(p['y'][p['splits']['test']]==2).mean():.3f}",
            flush=True,
        )
    for year in ("2024", "2023"):
        for code in CODES:
            packs15[year][code] = build_pack(
                year, code, n_top=15, fixed_muns=packs15["2025"][code]["municipalities"]
            )
            p = packs15[year][code]
            print(
                f"  {year}/{code} top15 focos={p['total_focos']} prev={(p['y'][p['splits']['test']]==2).mean():.3f}",
                flush=True,
            )

    ce_clf = train_source_model(packs15["2025"]["CE"], KEEP)

    # --- multi-year transfer ---
    multiyear = []
    for year in YEARS:
        for code in ("MA", "PI", "TO"):
            pack = packs15[year][code]
            X = _mask_features(pack["X"], KEEP)
            cal = pack["splits"]["cal"]
            best = _best_threshold(pack["y"][cal], ce_clf.predict_proba(X[cal])[:, 2], 0.90)
            zero = eval_pack(ce_clf, pack, KEEP, 0.30, "test")
            tuned = eval_pack(ce_clf, pack, KEEP, best["thresh"], "test")
            y, _, proba = three_class_preds(ce_clf, pack, KEEP, 0.30, "test")
            # bootstrap on same test proba
            mask = pack["splits"]["test"]
            proba_yes = ce_clf.predict_proba(X[mask])[:, 2]
            delta = bootstrap_delta_precision(pack["y"][mask], proba_yes, 0.30, best["thresh"])
            multiyear.append(
                {
                    "train": "CE2025",
                    "test_year": year,
                    "target": code,
                    "yes_prev": float((pack["y"][mask] == 2).mean()),
                    "zero": {k: zero[k] for k in ("precision", "recall", "tp", "fp", "fn")},
                    "calibrated": {k: tuned[k] for k in ("precision", "recall", "tp", "fp", "fn")},
                    "tau_star": best["thresh"],
                    "delta_precision_cal_minus_zero": delta,
                }
            )
            print(
                f"  CE2025->{year}/{code}: zeroP={zero['precision']:.3f} calP={tuned['precision']:.3f} "
                f"ΔP={delta['delta_mean']:.3f} CI={delta['ci95']}",
                flush=True,
            )

    # --- confusion matrices 2025 ---
    confusions = {}
    for code in ("CE", "MA", "PI", "TO"):
        pack = packs15["2025"][code]
        X = _mask_features(pack["X"], KEEP)
        cal = pack["splits"]["cal"]
        best = _best_threshold(pack["y"][cal], ce_clf.predict_proba(X[cal])[:, 2], 0.90)
        confusions[code] = {}
        for name, thr in [("zero_shot", 0.30), ("ce_calibrated", best["thresh"])]:
            y, pred, _ = three_class_preds(ce_clf, pack, KEEP, thr, "test")
            cm = confusion_matrix(y, pred, labels=[0, 1, 2]).tolist()
            confusions[code][name] = {"thresh": thr, "matrix_NO_UNC_YES": cm}

    # --- top-30 sensitivity 2025 ---
    top30 = {}
    for code in ("MA", "PI", "TO"):
        pack30 = build_pack("2025", code, n_top=30, fixed_muns=None)
        # train still CE top-15; evaluate on top-30 target
        X = _mask_features(pack30["X"], KEEP)
        cal = pack30["splits"]["cal"]
        best = _best_threshold(pack30["y"][cal], ce_clf.predict_proba(X[cal])[:, 2], 0.90)
        zero = eval_pack(ce_clf, pack30, KEEP, 0.30, "test")
        tuned = eval_pack(ce_clf, pack30, KEEP, best["thresh"], "test")
        row15 = next(r for r in multiyear if r["test_year"] == "2025" and r["target"] == code)
        top30[code] = {
            "n_mun": 30,
            "n_test": int(pack30["splits"]["test"].sum()),
            "yes_prev": float((pack30["y"][pack30["splits"]["test"]] == 2).mean()),
            "zero_P": zero["precision"],
            "cal_P": tuned["precision"],
            "cal_R": tuned["recall"],
            "top15_cal_P": row15["calibrated"]["precision"],
            "delta_cal_P_top30_minus_top15": tuned["precision"] - row15["calibrated"]["precision"],
        }
        print(
            f"  top30 {code}: calP={tuned['precision']:.3f} (top15={row15['calibrated']['precision']:.3f})",
            flush=True,
        )

    # figures
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.3))
    ax = axes[0]
    x = np.arange(3)
    width = 0.25
    for i, year in enumerate(YEARS):
        vals = [
            next(
                r["calibrated"]["precision"]
                for r in multiyear
                if r["test_year"] == year and r["target"] == c
            )
            for c in ("MA", "PI", "TO")
        ]
        ax.bar(x + (i - 1) * width, vals, width, label=f"test {year}")
    ax.set_xticks(x)
    ax.set_xticklabels(["Maranhão", "Piauí", "Tocantins"])
    ax.set_ylabel("YES precision (CE 2025 + τ*)")
    ax.set_ylim(0, 1.05)
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    ax.set_title("Three-season transfer (INPE-native)")

    ax = axes[1]
    # MA confusion calibrated as heatmap
    cm = np.array(confusions["MA"]["ce_calibrated"]["matrix_NO_UNC_YES"])
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks([0, 1, 2])
    ax.set_yticks([0, 1, 2])
    ax.set_xticklabels(["NO", "UNC", "YES"])
    ax.set_yticklabels(["NO", "UNC", "YES"])
    ax.set_xlabel("Predicted")
    ax.set_ylabel("True")
    for i in range(3):
        for j in range(3):
            ax.text(j, i, str(cm[i, j]), ha="center", va="center", color="black", fontsize=9)
    ax.set_title("MA 2025 confusion (CE+τ*)")
    fig.colorbar(im, ax=ax, fraction=0.046)
    fig.tight_layout()
    fig_path = FIGURES_DIR / "transfer-eo-three-season-confusion.png"
    fig.savefig(fig_path, dpi=200, bbox_inches="tight")
    plt.close()

    # latex snippets
    lines = [
        r"\begin{resulttable}{EXP-TRANSFER-007: CE 2025$+\tau^*$ across three dry seasons (YES P/R; $\Delta$P vs zero-shot with 95\% bootstrap CI).}{tab:threeseason}",
        r"\begin{tabular}{@{}llrrl@{}}",
        r"\toprule",
        r"\textbf{Year} & \textbf{Target} & \textbf{P} & \textbf{R} & \textbf{$\Delta$P [CI]} \\",
        r"\midrule",
    ]
    for year in YEARS:
        for code in ("MA", "PI", "TO"):
            r = next(r for r in multiyear if r["test_year"] == year and r["target"] == code)
            c = r["calibrated"]
            d = r["delta_precision_cal_minus_zero"]
            ci = d["ci95"]
            lines.append(
                f"{year} & {MULTI_STATE_CONFIG[code]['label']} & {100*c['precision']:.1f}\\% & "
                f"{100*c['recall']:.1f}\\% & {100*d['delta_mean']:+.1f} [{100*ci[0]:+.1f},{100*ci[1]:+.1f}] \\\\"
            )
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{resulttable}"]
    (OUT_DIR / "tabela_threeseason_007.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    payload = {
        "experiment": "EXP-TRANSFER-007",
        "purpose": "Three-season replication + 3-class confusion + bootstrap ΔP + top-30 sensitivity",
        "synthetic": False,
        "multiyear_ce2025": multiyear,
        "confusion_2025": confusions,
        "top30_2025": top30,
        "figures": [str(fig_path)],
    }
    out = OUT_DIR / "EXP-TRANSFER-007.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved {out}")
    print(f"Saved {fig_path}")


if __name__ == "__main__":
    main()
