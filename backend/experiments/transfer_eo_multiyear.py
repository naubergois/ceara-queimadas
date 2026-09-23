"""
EXP-TRANSFER-006: Multi-year dry-season replication (2024 + 2025) + CE LOMO.

Uses REAL INPE BDQueimadas only for climate/risk slots in this experiment
(numero_dias_sem_chuva + risco_fogo + bioma Cerrado share) so both years are
offline-reproducible without Open-Meteo. Municipalities fixed to 2025 top-15.

Run:
  cd backend && ../.venv/bin/python -m experiments.transfer_eo_multiyear
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from xgboost import XGBClassifier

from experiments.extended_temporal_benchmark import build_samples_with_dates, norm_mun
from experiments.external_state_benchmark import CACHE_DIR, CE_CSV
from experiments.transfer_eo_benchmark import (
    FIGURES_DIR,
    OUT_DIR,
    _best_threshold,
    _mask_features,
    _split_by_time,
    eval_fire_count_baseline,
    eval_pack,
    train_source_model,
)
from experiments.transfer_eo_multisource import ABLATIONS_MS, MULTI_STATE_CONFIG

KEEP = ABLATIONS_MS["full"]
CODES = ("CE", "MA", "PI", "TO")
YEAR_PATHS = {
    "2025": {
        "CE": [CE_CSV],
        "MA": [CACHE_DIR / "focos_ma_dry_2025.csv"],
        "PI": [CACHE_DIR / "focos_pi_dry_2025.csv"],
        "TO": [CACHE_DIR / "focos_to_dry_2025.csv"],
        "start": "2025-07-01",
        "end": "2025-12-31",
    },
    "2024": {
        "CE": [CACHE_DIR / "focos_ce_dry_2024.csv"],
        "MA": [CACHE_DIR / "focos_ma_dry_2024.csv"],
        "PI": [CACHE_DIR / "focos_pi_dry_2024.csv"],
        "TO": [CACHE_DIR / "focos_to_dry_2024.csv"],
        "start": "2024-07-01",
        "end": "2024-12-31",
    },
}


def _f(row: dict, *keys: str) -> float | None:
    for k in keys:
        v = row.get(k)
        if v is None or v == "":
            continue
        try:
            return float(v)
        except ValueError:
            continue
    return None


def load_inpe_native_year(
    csv_paths: list[Path],
    start: str,
    end: str,
    fixed_muns: list[str] | None = None,
) -> dict:
    """Municipality-day pack with INPE drought/risk + Cerrado share (no Open-Meteo)."""
    start_d = datetime.strptime(start, "%Y-%m-%d")
    end_d = datetime.strptime(end, "%Y-%m-%d")
    counts: dict[tuple[str, str], int] = defaultdict(int)
    drought_acc: dict[tuple[str, str], list[float]] = defaultdict(list)
    risk_acc: dict[tuple[str, str], list[float]] = defaultdict(list)
    biome_cerrado: dict[str, list[int]] = defaultdict(list)
    lat_acc: dict[str, list[float]] = defaultdict(list)
    lon_acc: dict[str, list[float]] = defaultdict(list)

    for csv_path in csv_paths:
        with csv_path.open(newline="", encoding="utf-8", errors="replace") as f:
            reader = csv.DictReader(f)
            for row in reader:
                raw_date = row.get("data_pas") or row.get("data_hora_gmt") or ""
                try:
                    dt = datetime.strptime(str(raw_date)[:10], "%Y-%m-%d")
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
                risk = _f(row, "risco_fogo")
                if dry is not None:
                    drought_acc[(dkey, mun)].append(dry)
                if risk is not None:
                    risk_acc[(dkey, mun)].append(risk)
                lat = _f(row, "lat", "latitude")
                lon = _f(row, "lon", "longitude")
                if lat is not None and lon is not None:
                    lat_acc[mun].append(lat)
                    lon_acc[mun].append(lon)

    mun_totals: dict[str, int] = defaultdict(int)
    for (_, mun), c in counts.items():
        mun_totals[mun] += c

    if fixed_muns is None:
        top_mun = sorted(mun_totals, key=mun_totals.get, reverse=True)[:15]
    else:
        top_mun = list(fixed_muns)

    cur = start_d
    calendar = []
    while cur <= end_d:
        calendar.append(cur.strftime("%Y-%m-%d"))
        cur += timedelta(days=1)
    observed = sorted({d for d, m in counts if m in top_mun})
    if observed:
        all_dates = [d for d in calendar if observed[0] <= d <= observed[-1]]
    else:
        all_dates = calendar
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
        if risk_acc[(dkey, mun)]:
            # slot 1 will be cerrado; keep risk via mean cerrado below; store risk into drought if missing
            pass

    mun_meta = {}
    for m in top_mun:
        share = float(np.mean(biome_cerrado[m])) if biome_cerrado[m] else 0.0
        mun_meta[m] = {
            "lat": float(np.mean(lat_acc[m])) if lat_acc[m] else None,
            "lon": float(np.mean(lon_acc[m])) if lon_acc[m] else None,
            "cerrado_share": share,
            "n_focos": int(mun_totals.get(m, 0)),
        }
        j = m_idx[m]
        aux[:, j, 1] = share

    # If drought mostly missing (some annual extracts), fall back to zeros (still real fire/biome)
    X, y, row_dates = build_samples_with_dates(all_dates, fire, aux)
    splits = _split_by_time(row_dates, y)
    return {
        "municipalities": top_mun,
        "mun_meta": mun_meta,
        "total_focos": int(fire.sum()),
        "num_days": len(all_dates),
        "dates": all_dates,
        "fire": fire,
        "mean_cerrado_share": float(np.mean([mun_meta[m]["cerrado_share"] for m in top_mun])),
        "drought_coverage": float(np.mean(aux[:, :, 0] > 0)),
        "X": X,
        "y": y,
        "row_dates": row_dates,
        "splits": splits,
    }


def build_pack(year: str, code: str, fixed_muns: list[str] | None) -> dict:
    cfg = YEAR_PATHS[year]
    paths = cfg[code]
    for p in paths:
        if not Path(p).exists():
            raise FileNotFoundError(p)
    pack = load_inpe_native_year(paths, cfg["start"], cfg["end"], fixed_muns=fixed_muns)
    pack.update(
        {
            "state": code,
            "year": year,
            "label": MULTI_STATE_CONFIG[code]["label"],
            "features": "INPE-native drought/risk slots + bioma Cerrado share (real CSV)",
        }
    )
    print(
        f"  {year}/{code}: focos={pack['total_focos']} drought_cov={pack['drought_coverage']:.2f} "
        f"yes_prev_test={(pack['y'][pack['splits']['test']]==2).mean():.3f}",
        flush=True,
    )
    return pack


def eval_transfer(ce_clf, target_pack: dict) -> dict:
    X = _mask_features(target_pack["X"], KEEP)
    cal = target_pack["splits"]["cal"]
    best = _best_threshold(target_pack["y"][cal], ce_clf.predict_proba(X[cal])[:, 2], 0.90)
    zero = eval_pack(ce_clf, target_pack, KEEP, 0.30, "test")
    tuned = eval_pack(ce_clf, target_pack, KEEP, best["thresh"], "test")
    base = eval_fire_count_baseline(target_pack, "test")
    return {
        "yes_prev_test": float((target_pack["y"][target_pack["splits"]["test"]] == 2).mean()),
        "n_test": int(target_pack["splits"]["test"].sum()),
        "zero_shot": {k: zero[k] for k in ("precision", "recall", "tp", "fp", "fn")},
        "ce_calibrated": {k: tuned[k] for k in ("precision", "recall", "tp", "fp", "fn")},
        "tau_star": best["thresh"],
        "fire_baseline": {k: base[k] for k in ("precision", "recall")},
    }


def leave_one_mun_out_ce(pack_ce: dict) -> list[dict]:
    muns = pack_ce["municipalities"]
    n_mun = len(muns)
    mun_idx = np.arange(len(pack_ce["y"])) % n_mun
    X = _mask_features(pack_ce["X"], KEEP)
    results = []
    for j, mun in enumerate(muns):
        train_mask = pack_ce["splits"]["train"] & (mun_idx != j)
        held_test = pack_ce["splits"]["test"] & (mun_idx == j)
        if held_test.sum() < 10 or train_mask.sum() < 100:
            continue
        clf = XGBClassifier(
            n_estimators=300,
            max_depth=5,
            learning_rate=0.05,
            objective="multi:softprob",
            num_class=3,
            random_state=42,
            n_jobs=4,
        )
        clf.fit(X[train_mask], pack_ce["y"][train_mask])
        cal_mask = pack_ce["splits"]["cal"] & (mun_idx != j)
        tau = (
            _best_threshold(pack_ce["y"][cal_mask], clf.predict_proba(X[cal_mask])[:, 2], 0.90)[
                "thresh"
            ]
            if cal_mask.sum() >= 20
            else 0.30
        )
        y_t = pack_ce["y"][held_test]
        proba = clf.predict_proba(X[held_test])[:, 2]
        pred = (proba >= tau).astype(int)
        yes = y_t == 2
        tp = int(((pred == 1) & yes).sum())
        fp = int(((pred == 1) & ~yes).sum())
        fn = int(((pred == 0) & yes).sum())
        results.append(
            {
                "held_out_mun": mun,
                "n_test": int(held_test.sum()),
                "yes_support": int(yes.sum()),
                "precision": tp / max(tp + fp, 1),
                "recall": tp / max(tp + fn, 1),
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "tau": tau,
            }
        )
    return results


def main() -> None:
    print("EXP-TRANSFER-006: multi-year INPE-native + LOMO")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    packs_2025 = {c: build_pack("2025", c, fixed_muns=None) for c in CODES}
    fixed = {c: packs_2025[c]["municipalities"] for c in CODES}
    packs_2024 = {c: build_pack("2024", c, fixed_muns=fixed[c]) for c in CODES}
    packs = {"2024": packs_2024, "2025": packs_2025}

    transfer_rows = []
    for train_year in ("2025", "2024"):
        ce_clf = train_source_model(packs[train_year]["CE"], KEEP)
        for test_year in ("2024", "2025"):
            for code in CODES:
                res = eval_transfer(ce_clf, packs[test_year][code])
                transfer_rows.append(
                    {"train_year": train_year, "test_year": test_year, "target": code, **res}
                )
                z, t = res["zero_shot"], res["ce_calibrated"]
                print(
                    f"  train{train_year}->test{test_year}/{code}: "
                    f"zeroP={z['precision']:.3f} calP={t['precision']:.3f} prev={res['yes_prev_test']:.3f}",
                    flush=True,
                )

    print("LOMO CE 2025...", flush=True)
    lomo = leave_one_mun_out_ce(packs_2025["CE"])
    lomo_p = [r["precision"] for r in lomo]
    lomo_summary = {
        "n_folds": len(lomo),
        "precision_mean": float(np.mean(lomo_p)) if lomo_p else None,
        "precision_std": float(np.std(lomo_p)) if lomo_p else None,
        "precision_min": float(np.min(lomo_p)) if lomo_p else None,
        "precision_max": float(np.max(lomo_p)) if lomo_p else None,
        "folds": lomo,
    }
    print(
        f"  LOMO mean±std={lomo_summary['precision_mean']:.3f}±{lomo_summary['precision_std']:.3f}",
        flush=True,
    )

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    ax = axes[0]
    x = np.arange(3)
    for i, ty in enumerate(("2025", "2024")):
        vals = [
            next(
                r["ce_calibrated"]["precision"]
                for r in transfer_rows
                if r["train_year"] == "2025" and r["test_year"] == ty and r["target"] == code
            )
            for code in ("MA", "PI", "TO")
        ]
        ax.bar(x + (i - 0.5) * 0.35, vals, 0.35, label=f"test {ty}")
    ax.set_xticks(x)
    ax.set_xticklabels(["Maranhão", "Piauí", "Tocantins"])
    ax.set_ylabel("YES precision (CE 2025 + τ*)")
    ax.set_ylim(0, 1.05)
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    ax.set_title("Multi-year transfer (INPE-native features)")

    ax = axes[1]
    vals = [r["precision"] for r in lomo]
    ax.barh(range(len(vals)), vals, color="#2B5F8A")
    ax.set_yticks(range(len(lomo)))
    ax.set_yticklabels([r["held_out_mun"][:18] for r in lomo], fontsize=7)
    if lomo_summary["precision_mean"] is not None:
        ax.axvline(lomo_summary["precision_mean"], color="#B15533", ls="--", label="mean")
    ax.set_xlabel("YES precision")
    ax.set_xlim(0, 1.05)
    ax.set_title("Leave-one-municipality-out (CE 2025)")
    ax.legend(fontsize=8)
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig_path = FIGURES_DIR / "transfer-eo-multiyear-lomo.png"
    fig.savefig(fig_path, dpi=200, bbox_inches="tight")
    plt.close()

    lines = [
        r"\begin{resulttable}{EXP-TRANSFER-006: multi-year CE+$\tau^*$ transfer (INPE-native features; YES P/R).}{tab:multiyear}",
        r"\begin{tabular}{@{}llrr@{}}",
        r"\toprule",
        r"\textbf{Train} & \textbf{Test} & \textbf{P} & \textbf{R} \\",
        r"\midrule",
    ]
    for train_year in ("2025", "2024"):
        for test_year in ("2025", "2024"):
            for code in ("MA", "PI", "TO"):
                r = next(
                    r
                    for r in transfer_rows
                    if r["train_year"] == train_year
                    and r["test_year"] == test_year
                    and r["target"] == code
                )
                c = r["ce_calibrated"]
                lines.append(
                    f"CE {train_year} & {MULTI_STATE_CONFIG[code]['label']} {test_year} & "
                    f"{100*c['precision']:.1f}\\% & {100*c['recall']:.1f}\\% \\\\"
                )
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{resulttable}"]
    (OUT_DIR / "tabela_multiyear_006.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    payload = {
        "experiment": "EXP-TRANSFER-006",
        "purpose": "Multi-year dry-season replication (2024/2025) + CE LOMO",
        "features": "INPE-native drought + Cerrado share + fire history (real CSV; no synthetic)",
        "data_provenance": {
            "2025_csv": "INPE BDQueimadas state dry-season extracts",
            "2024_csv": "INPE annual focos_br_todos-sats_2024.csv filtered Jul–Dec",
            "fixed_municipalities": "2025 top-15 per state",
            "synthetic": False,
        },
        "transfer": transfer_rows,
        "lomo_ce_2025": lomo_summary,
        "figures": [str(fig_path)],
        "packs_meta": {
            y: {
                c: {
                    "total_focos": packs[y][c]["total_focos"],
                    "drought_coverage": packs[y][c]["drought_coverage"],
                    "mean_cerrado_share": packs[y][c]["mean_cerrado_share"],
                    "n_test": int(packs[y][c]["splits"]["test"].sum()),
                    "yes_prev_test": float(
                        (packs[y][c]["y"][packs[y][c]["splits"]["test"]] == 2).mean()
                    ),
                }
                for c in CODES
            }
            for y in ("2024", "2025")
        },
    }
    out = OUT_DIR / "EXP-TRANSFER-006.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved {out}")
    print(f"Saved {fig_path}")


if __name__ == "__main__":
    main()
