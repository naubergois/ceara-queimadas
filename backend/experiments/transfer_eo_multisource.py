"""
EXP-TRANSFER-002: Multi-source transfer (Open-Meteo + biome/land) + Cerrado pilot.

Extends EXP-TRANSFER-001 with:
  1. Open-Meteo archive climate (real API) for municipal centroids
  2. Land/biome context from INPE `bioma` field (Cerrado share) — MapBiomas role
  3. Tocantins (TO) as Cerrado-margin target under the same CE-trained protocol

Feature layout (7-d, same slot semantics as 001):
  [fire_t-2, fire_t-1, fire_t, om_dias_sem_chuva, cerrado_share, persistence, fire_t]

Run:
  cd backend && ../.venv/bin/python -m experiments.transfer_eo_multisource
"""

from __future__ import annotations

import csv
import json
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import requests
from xgboost import XGBClassifier

from experiments.extended_temporal_benchmark import (
    build_samples_with_dates,
    eval_yes_alert,
    norm_mun,
)
from experiments.external_state_benchmark import (
    CACHE_DIR,
    CE_CSV,
    DRY_MONTHS,
    END,
    START,
    download_monthly_csv,
    norm_estado,
)
from experiments.transfer_eo_benchmark import (
    ABLATIONS,
    CLIMATE_IDX,
    FIGURES_DIR,
    FIRE_IDX,
    FULL_IDX,
    OUT_DIR,
    RESULTS_DIR,
    RISK_IDX,
    _best_threshold,
    _bootstrap_precision,
    _class_prevalence,
    _mask_features,
    _split_by_time,
    eval_fire_count_baseline,
    eval_pack,
    pr_curve,
    train_source_model,
)

OPEN_METEO_ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
OM_CACHE = Path(__file__).parent / "data" / "open_meteo_archive"
CENTROID_CACHE = Path(__file__).parent / "data" / "mun_centroids.json"

# CE / MA / PI + Tocantins (Cerrado pilot)
MULTI_STATE_CONFIG = {
    "CE": {
        "label": "Ceará",
        "estados": {"CEARÁ"},
        "estado_ids": {23},
        "source": "local",
        "biome_expected": "Caatinga",
    },
    "MA": {
        "label": "Maranhão",
        "estados": {"MARANHÃO"},
        "estado_ids": {21},
        "source": "download",
        "biome_expected": "mixed",
    },
    "PI": {
        "label": "Piauí",
        "estados": {"PIAUÍ"},
        "estado_ids": {22},
        "source": "download",
        "biome_expected": "mixed",
    },
    "TO": {
        "label": "Tocantins",
        "estados": {"TOCANTINS"},
        "estado_ids": {17},
        "source": "download",
        "biome_expected": "Cerrado",
    },
}

ABLATIONS_MS = {
    "fire_only": FIRE_IDX,
    "openmeteo_only": CLIMATE_IDX,
    "land_only": RISK_IDX,  # slot 4 = cerrado_share
    "fire_openmeteo": FIRE_IDX + CLIMATE_IDX,
    "fire_land": FIRE_IDX + RISK_IDX,
    "openmeteo_land": CLIMATE_IDX + RISK_IDX,
    "full": FULL_IDX,
}


def prepare_state_csv(state_code: str, delete_monthly: bool = True) -> Path:
    """Filter monthly Brazil CSVs to a state cache; optionally delete monthly files."""
    cfg = MULTI_STATE_CONFIG[state_code]
    out = CACHE_DIR / f"focos_{state_code.lower()}_dry_2025.csv"
    if out.is_file() and out.stat().st_size > 0:
        return out

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    write_header = True
    out.unlink(missing_ok=True)
    estado_names = {norm_estado(e) for e in cfg["estados"]}

    for yyyymm in DRY_MONTHS:
        mf = download_monthly_csv(yyyymm)
        print(f"  filtering {state_code} from {mf.name} ...", flush=True)
        import pandas as pd

        for chunk in pd.read_csv(mf, chunksize=250_000, low_memory=False):
            estado_col = chunk["estado"].astype(str).map(norm_estado)
            mask = estado_col.isin(estado_names)
            if "estado_id" in chunk.columns:
                eid = pd.to_numeric(chunk["estado_id"], errors="coerce")
                mask = mask | eid.isin(list(cfg["estado_ids"]))
            sub = chunk.loc[mask]
            if sub.empty:
                continue
            sub.to_csv(out, mode="a", header=write_header, index=False)
            write_header = False
        if delete_monthly:
            try:
                mf.unlink()
            except OSError:
                pass

    if not out.is_file() or out.stat().st_size == 0:
        raise RuntimeError(f"No INPE records for {state_code}")
    return out


def state_paths(state_code: str) -> list[Path]:
    if MULTI_STATE_CONFIG[state_code]["source"] == "local":
        return [CE_CSV]
    return [prepare_state_csv(state_code, delete_monthly=True)]


def load_inpe_multisource(
    csv_paths: list[Path], start: str, end: str
) -> tuple[list[str], list[str], np.ndarray, np.ndarray, dict[str, dict]]:
    """
    Returns dates, muns, fire[T,M], aux[T,M,2]=[placeholder_dry, cerrado_share],
    and mun_meta {mun: {lat, lon, cerrado_share, n_focos}}.
    """
    start_d = datetime.strptime(start, "%Y-%m-%d")
    end_d = datetime.strptime(end, "%Y-%m-%d")

    counts: dict[tuple[str, str], int] = defaultdict(int)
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
                try:
                    lat_acc[mun].append(float(row["lat"]))
                    lon_acc[mun].append(float(row["lon"]))
                except (KeyError, ValueError, TypeError):
                    pass

    mun_totals: dict[str, int] = defaultdict(int)
    for (_, mun), c in counts.items():
        mun_totals[mun] += c
    top_mun = sorted(mun_totals, key=mun_totals.get, reverse=True)[:15]
    if not top_mun:
        raise RuntimeError("No municipalities found")

    all_dates = sorted({d for d, m in counts if m in top_mun})
    # fill continuous calendar
    from datetime import timedelta

    cur = start_d
    calendar = []
    while cur <= end_d:
        calendar.append(cur.strftime("%Y-%m-%d"))
        cur += timedelta(days=1)
    # use dates that appear OR full calendar intersected with observed range
    if all_dates:
        d0, d1 = all_dates[0], all_dates[-1]
        all_dates = [d for d in calendar if d0 <= d <= d1]
    d_idx = {d: i for i, d in enumerate(all_dates)}
    m_idx = {m: i for i, m in enumerate(top_mun)}
    fire = np.zeros((len(all_dates), len(top_mun)))
    for (dkey, mun), c in counts.items():
        if mun not in m_idx or dkey not in d_idx:
            continue
        fire[d_idx[dkey], m_idx[mun]] = c

    mun_meta = {}
    cerrado_vec = np.zeros(len(top_mun))
    for m in top_mun:
        share = float(np.mean(biome_cerrado[m])) if biome_cerrado[m] else 0.0
        cerrado_vec[m_idx[m]] = share
        mun_meta[m] = {
            "lat": float(np.mean(lat_acc[m])) if lat_acc[m] else None,
            "lon": float(np.mean(lon_acc[m])) if lon_acc[m] else None,
            "cerrado_share": share,
            "n_focos": int(mun_totals[m]),
        }

    # aux[:,:,0] filled later with Open-Meteo drought; aux[:,:,1] = cerrado share (constant per mun)
    aux = np.zeros((len(all_dates), len(top_mun), 2), dtype=np.float32)
    aux[:, :, 1] = cerrado_vec[np.newaxis, :]
    return all_dates, top_mun, fire, aux, mun_meta


def fetch_open_meteo(lat: float, lon: float, start: str, end: str) -> dict:
    OM_CACHE.mkdir(parents=True, exist_ok=True)
    key = f"{lat:.3f}_{lon:.3f}_{start}_{end}.json"
    cache = OM_CACHE / key
    if cache.is_file() and cache.stat().st_size > 100:
        return json.loads(cache.read_text(encoding="utf-8"))

    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start,
        "end_date": end,
        "daily": "precipitation_sum,temperature_2m_max,relative_humidity_2m_mean",
        "timezone": "America/Fortaleza",
    }
    for attempt in range(4):
        try:
            r = requests.get(OPEN_METEO_ARCHIVE, params=params, timeout=60)
            r.raise_for_status()
            data = r.json()
            if "daily" not in data:
                raise RuntimeError(data.get("reason", "no daily"))
            cache.write_text(json.dumps(data), encoding="utf-8")
            time.sleep(0.35)  # be polite
            return data
        except Exception as e:
            wait = 2 ** attempt
            print(f"    Open-Meteo retry {attempt+1}: {e} (sleep {wait}s)", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"Open-Meteo failed for {lat},{lon}")


def drought_series_from_om(om: dict, dates: list[str]) -> np.ndarray:
    """Rolling days without rain (>0.1 mm) aligned to `dates`."""
    daily = om.get("daily", {})
    om_dates = daily.get("time", [])
    precip = daily.get("precipitation_sum", [])
    pmap = {d: (float(p) if p is not None else 0.0) for d, p in zip(om_dates, precip)}
    out = np.zeros(len(dates), dtype=np.float32)
    streak = 0
    # walk full OM series to keep streak continuity, then index into dates
    all_keys = sorted(pmap.keys())
    streak_by_date = {}
    for d in all_keys:
        if pmap[d] > 0.1:
            streak = 0
        else:
            streak += 1
        streak_by_date[d] = streak
    for i, d in enumerate(dates):
        out[i] = float(streak_by_date.get(d, 0))
    return out


def fill_openmeteo_drought(
    dates: list[str], muns: list[str], aux: np.ndarray, mun_meta: dict
) -> None:
    for j, m in enumerate(muns):
        meta = mun_meta[m]
        lat, lon = meta.get("lat"), meta.get("lon")
        if lat is None or lon is None:
            print(f"    WARN no centroid for {m}; drought=0", flush=True)
            continue
        print(f"    Open-Meteo {m} ({lat:.3f},{lon:.3f})", flush=True)
        om = fetch_open_meteo(lat, lon, dates[0], dates[-1])
        aux[:, j, 0] = drought_series_from_om(om, dates)


def load_state_pack_ms(state_code: str) -> dict:
    paths = state_paths(state_code)
    dates, muns, fire, aux, mun_meta = load_inpe_multisource(paths, START, END)
    print(f"  {state_code}: fetching Open-Meteo for {len(muns)} municipalities", flush=True)
    fill_openmeteo_drought(dates, muns, aux, mun_meta)
    X, y, row_dates = build_samples_with_dates(dates, fire, aux)
    splits = _split_by_time(row_dates, y)
    return {
        "state": state_code,
        "label": MULTI_STATE_CONFIG[state_code]["label"],
        "biome_expected": MULTI_STATE_CONFIG[state_code]["biome_expected"],
        "dates": dates,
        "municipalities": muns,
        "mun_meta": mun_meta,
        "total_focos": int(fire.sum()),
        "num_days": len(dates),
        "mean_cerrado_share": float(np.mean([mun_meta[m]["cerrado_share"] for m in muns])),
        "X": X,
        "y": y,
        "row_dates": row_dates,
        "splits": splits,
    }


def main() -> None:
    print("EXP-TRANSFER-002: Open-Meteo + biome/land + Cerrado (TO) pilot")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    codes = ("CE", "MA", "PI", "TO")
    packs = {}
    for code in codes:
        print(f"Loading {code} ...", flush=True)
        packs[code] = load_state_pack_ms(code)
        p = packs[code]
        print(
            f"  {code}: days={p['num_days']} focos={p['total_focos']} "
            f"cerrado_share={p['mean_cerrado_share']:.2f} "
            f"test={int(p['splits']['test'].sum())}",
            flush=True,
        )

    # baselines
    baseline_rows = []
    for code, pack in packs.items():
        b = eval_fire_count_baseline(pack, split="test")
        baseline_rows.append({"target_state": code, **b})
        print(
            f"  baseline {code}: P/R={b['precision']:.1%}/{b['recall']:.1%} "
            f"prev_YES={b['prev_yes']:.1%}",
            flush=True,
        )

    # ablations
    ablation_rows = []
    models = {}
    for name, keep in ABLATIONS_MS.items():
        print(f"  ablation={name}", flush=True)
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

    # calibration full model
    full_clf = models["full"]
    keep_full = ABLATIONS_MS["full"]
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
            f"  calib {code}: tau*={best['thresh']:.2f} "
            f"zero={zero['precision']:.1%}/{zero['recall']:.1%} "
            f"cal={tuned['precision']:.1%}/{tuned['recall']:.1%}",
            flush=True,
        )

    pr = {code: pr_curve(full_clf, pack, keep_full, split="test") for code, pack in packs.items()}

    # PR figure including TO
    fig, ax = plt.subplots(figsize=(6.8, 5.1))
    colors = {"CE": "#2B5F8A", "MA": "#B15533", "PI": "#2E7D4F", "TO": "#7B2D8E"}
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
    ax.set_title("EXP-TRANSFER-002: CE-trained multi-source PR (incl. Tocantins)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig_pr = FIGURES_DIR / "transfer-eo-multisource-pr.png"
    fig.savefig(fig_pr, dpi=200, bbox_inches="tight")
    plt.close(fig)

    # zero vs cal bars
    fig, ax = plt.subplots(figsize=(8.0, 4.6))
    x = np.arange(len(codes))
    w = 0.2
    labels = [packs[c]["label"] for c in codes]
    zp = [next(r["zero_shot"]["precision"] for r in calibration_rows if r["target_state"] == c) for c in codes]
    zr = [next(r["zero_shot"]["recall"] for r in calibration_rows if r["target_state"] == c) for c in codes]
    tp = [next(r["calibrated"]["precision"] for r in calibration_rows if r["target_state"] == c) for c in codes]
    tr = [next(r["calibrated"]["recall"] for r in calibration_rows if r["target_state"] == c) for c in codes]
    ax.bar(x - 1.5 * w, zp, w, label="Zero-shot P", color="#2B5F8A")
    ax.bar(x - 0.5 * w, zr, w, label="Zero-shot R", color="#7BA3C4")
    ax.bar(x + 0.5 * w, tp, w, label="Calibrated P", color="#B15533")
    ax.bar(x + 1.5 * w, tr, w, label="Calibrated R", color="#D4A090")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylim(0, 1.08)
    ax.set_ylabel("Score")
    ax.set_title("EXP-TRANSFER-002: zero-shot vs calibrated (Open-Meteo + land)")
    ax.legend(ncol=2, fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    fig_cal = FIGURES_DIR / "transfer-eo-multisource-calib.png"
    fig.savefig(fig_cal, dpi=200, bbox_inches="tight")
    plt.close(fig)

    payload = {
        "experiment": "EXP-TRANSFER-002",
        "window": {"start": START, "end": END},
        "protocol": {
            "train_state": "CE",
            "features": {
                "fire": "INPE municipal-day hotspot counts + persistence",
                "climate": "Open-Meteo archive rolling days-without-rain at municipal centroids",
                "land": "INPE bioma Cerrado share per municipality (MapBiomas-role land context)",
            },
            "split": "chronological 70/10/20 by unique dates",
            "zero_shot_threshold": 0.30,
            "cerrado_pilot": "TO",
        },
        "states_meta": {
            code: {
                "label": p["label"],
                "biome_expected": p["biome_expected"],
                "num_days": p["num_days"],
                "total_focos": p["total_focos"],
                "municipalities": p["municipalities"],
                "mean_cerrado_share": p["mean_cerrado_share"],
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
        "figures": [str(fig_pr), str(fig_cal)],
    }

    out_json = OUT_DIR / "EXP-TRANSFER-002.json"
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # markdown
    md = [
        "# EXP-TRANSFER-002 — Multi-source + Cerrado pilot",
        "",
        f"Window: {START} → {END}",
        "Train: Ceará only. Features: fire (INPE) + Open-Meteo drought + Cerrado-share land.",
        "",
        "## Zero-shot full (τ=0.30)",
        "",
        "| State | Prec | Rec | YES prev | Cerrado share |",
        "|-------|------|-----|----------|---------------|",
    ]
    for code in codes:
        row = next(r for r in ablation_rows if r["ablation"] == "full" and r["target_state"] == code)
        md.append(
            f"| {code} | {row['precision']:.1%} | {row['recall']:.1%} | "
            f"{row['prev_yes']:.1%} | {packs[code]['mean_cerrado_share']:.2f} |"
        )
    md += ["", "## Calibration", ""]
    for row in calibration_rows:
        c, z, t = row["calibration_choice"], row["zero_shot"], row["calibrated"]
        md.append(
            f"- **{row['target_state']}**: τ*={c['thresh']:.2f}; "
            f"{z['precision']:.1%}/{z['recall']:.1%} → {t['precision']:.1%}/{t['recall']:.1%}"
        )
    (OUT_DIR / "EXP-TRANSFER-002.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    def pct(x: float) -> str:
        return f"{x * 100:.1f}\\%"

    tex = [
        r"\begin{resulttable}{EXP-TRANSFER-002: CE-trained multi-source model (Open-Meteo + land) — zero-shot vs calibrated.}{tab:transfer-002}",
        r"\begin{tabular}{@{}lrrrrr@{}}",
        r"\toprule",
        r"\textbf{Target} & \textbf{Zero P} & \textbf{Zero R} & \textbf{$\tau^*$} & \textbf{Cal P} & \textbf{Cal R} \\",
        r"\midrule",
    ]
    for row in calibration_rows:
        code = row["target_state"]
        z, t, c = row["zero_shot"], row["calibrated"], row["calibration_choice"]
        tex.append(
            f"{packs[code]['label']} & {pct(z['precision'])} & {pct(z['recall'])} & "
            f"{c['thresh']:.2f} & {pct(t['precision'])} & {pct(t['recall'])} \\\\"
        )
    tex += [r"\bottomrule", r"\end{tabular}", r"\end{resulttable}"]
    (OUT_DIR / "tabela_transfer_002.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")

    print(f"Saved {out_json}")
    print(f"Saved {fig_pr}")
    print(f"Saved {fig_cal}")


if __name__ == "__main__":
    main()
