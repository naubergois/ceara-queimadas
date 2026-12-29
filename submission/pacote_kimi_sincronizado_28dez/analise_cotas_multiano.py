#!/usr/bin/env python3
"""Transfer EO decisive test (innovation iea725e9899), offline and non-invasive.

- Never writes inside the project repository (PYTHONDONTWRITEBYTECODE=1).
- Reproduces EXP-TRANSFER-011 on 2025 test split using ONLY local Open-Meteo JSON cache
  (raises if a cache file is missing; never touches network).
- Adds a locally trained target-state model reference alongside yesterday's count
  at the exact same daily quota m of 15.
- Multi-year reserved-year evaluation (forward 2023->2024, 2023+2024->2025 and LOSO)
  using INPE BDQueimadas local CSVs with INPE-native drought, plus a drought-free
  feature sensitivity (fire lags + Cerrado share only).
"""
import csv
import json
import math
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
import sys

import numpy as np
from xgboost import XGBClassifier

REPO = Path("/Users/naubergois/Projetos/github/ceara-queimadas")
BACKEND = REPO / "backend"
sys.path.insert(0, str(BACKEND))

from experiments.transfer_eo_multisource import load_inpe_multisource, drought_series_from_om  # noqa: E402
from experiments.transfer_eo_benchmark import START, END  # noqa: E402
from experiments.external_state_benchmark import CACHE_DIR, CE_CSV  # noqa: E402
from experiments.extended_temporal_benchmark import build_samples_with_dates, norm_mun  # noqa: E402

OUT = Path(__file__).resolve().parent
OM_DIR = BACKEND / "experiments" / "data" / "open_meteo_archive"

CODES = ("MA", "PI", "TO")
ALL_CODES = ("CE", "MA", "PI", "TO")
QUOTAS = (3, 5, 8)
B_BOOT = 10000
SEED = 20261228


def make_clf():
    return XGBClassifier(
        n_estimators=400, max_depth=5, learning_rate=0.04,
        objective="multi:softprob", num_class=3, random_state=42, n_jobs=2,
    )


def _f(row, key):
    v = row.get(key)
    if v is None or v == "":
        return None
    try:
        return float(v)
    except ValueError:
        return None


def load_inpe_native_offline(csv_paths, start, end, fixed_muns=None):
    """Exact port of transfer_eo_multiyear.load_inpe_native_year (no matplotlib, read-only)."""
    start_d = datetime.strptime(start, "%Y-%m-%d")
    end_d = datetime.strptime(end, "%Y-%m-%d")
    counts = defaultdict(int)
    drought_acc = defaultdict(list)
    biome_cerrado = defaultdict(list)
    for csv_path in csv_paths:
        with Path(csv_path).open(newline="", encoding="utf-8", errors="replace") as f:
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
                if dry is not None:
                    drought_acc[(dkey, mun)].append(dry)

    mun_totals = defaultdict(int)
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
    for m in top_mun:
        share = float(np.mean(biome_cerrado[m])) if biome_cerrado[m] else 0.0
        aux[:, m_idx[m], 1] = share
    X, y, row_dates = build_samples_with_dates(all_dates, fire, aux)
    return {"municipalities": top_mun, "dates": all_dates, "fire": fire, "X": X, "y": y,
            "row_dates": row_dates, "drought_coverage": float(np.mean(aux[:, :, 0] > 0))}


def fill_om_offline(dates, muns, aux, mun_meta):
    for j, m in enumerate(muns):
        meta = mun_meta[m]
        lat, lon = meta["lat"], meta["lon"]
        cands = sorted(OM_DIR.glob(f"{lat:.3f}_{lon:.3f}_*.json"))
        chosen = None
        for p in cands:
            parts = p.stem.split("_")
            s_d, e_d = parts[-2], parts[-1]
            if s_d <= dates[0] and dates[-1] <= e_d:
                chosen = p
                break
        if chosen is None:
            raise FileNotFoundError(f"No offline OM cache for {m} ({lat:.3f},{lon:.3f}) covering {dates[0]}..{dates[-1]}")
        om = json.loads(chosen.read_text(encoding="utf-8"))
        aux[:, j, 0] = drought_series_from_om(om, dates)


def build_ms_2025(code):
    paths = [CE_CSV] if code == "CE" else [CACHE_DIR / f"focos_{code.lower()}_dry_2025.csv"]
    dates, muns, fire, aux, mun_meta = load_inpe_multisource(paths, START, END)
    fill_om_offline(dates, muns, aux, mun_meta)
    X, y, row_dates = build_samples_with_dates(dates, fire, aux)
    # chronological 70/10/20 split on unique dates (exact _split_by_time)
    uniq = sorted(set(row_dates))
    n = len(uniq)
    tr_n, va_n = int(n * 0.70), int(n * 0.10)
    train_dates, cal_dates = set(uniq[:tr_n]), set(uniq[tr_n:tr_n + va_n])
    test_dates = set(uniq[tr_n + va_n:])
    darr = np.array(row_dates)
    splits = {"train": np.isin(darr, list(train_dates)), "cal": np.isin(darr, list(cal_dates)),
              "test": np.isin(darr, list(test_dates))}
    return {"municipalities": muns, "X": X, "y": y, "row_dates": row_dates, "splits": splits}


def daily_topm(score, dates, m):
    pred = np.zeros(len(score), dtype=bool)
    darr = np.asarray(dates)
    for d in np.unique(darr):
        idx = np.flatnonzero(darr == d)
        order = idx[np.argsort(-score[idx], kind="mergesort")]
        pred[order[: min(m, len(order))]] = True
    return pred


def mcnemar_p(y, a, b):
    yes = y == 2
    only_a = int(np.sum(a & yes & ~(b & yes)))
    only_b = int(np.sum(~a & yes & b))
    nd = only_a + only_b
    if nd == 0:
        return 1.0, only_a, only_b
    chi2 = (abs(only_a - only_b) - 1) ** 2 / nd
    z = math.sqrt(chi2)
    return float(math.erfc(z / math.sqrt(2.0))), only_a, only_b


def boot_quota_ci(hits_dict, m, dates, seed=SEED, B=B_BOOT):
    """Day-block bootstrap on precision (same budget m*n_days per day for all methods)."""
    uniq = sorted(set(dates))
    rng = np.random.default_rng(seed)
    idx_by_day = [np.array([i for i, d in enumerate(dates) if d == u]) for u in uniq]
    H = {k: np.array([h[idx_by_day[j]].sum() for j in range(len(uniq))], dtype=float) for k, h in hits_dict.items()}
    W = np.array([np.bincount(rng.choice(len(uniq), size=len(uniq), replace=True), minlength=len(uniq)) for _ in range(B)], dtype=float)
    denom = m * W.sum(axis=1)
    P = {k: (W @ v) / denom for k, v in H.items()}
    out = {}
    for k, arr in P.items():
        out[f"{k}_ci95"] = [round(float(np.percentile(arr, 2.5)), 4), round(float(np.percentile(arr, 97.5)), 4)]
    for ref in ("lag", "local"):
        if ref in P:
            d = P["model"] - P[ref]
            out[f"model_minus_{ref}"] = round(float(np.mean(d)), 4)
            out[f"model_minus_{ref}_ci95"] = [round(float(np.percentile(d, 2.5)), 4), round(float(np.percentile(d, 97.5)), 4)]
            out[f"prob_model_beats_{ref}"] = round(float(np.mean(d > 0)), 4)
    return out


def eval_cell(y, score_model, score_local, lag_t1, dates, quotas=QUOTAS):
    rows = []
    for m in quotas:
        pm = daily_topm(score_model, dates, m)
        pl = daily_topm(lag_t1, dates, m)
        plc = daily_topm(score_local, dates, m)
        tp_m = int((pm & (y == 2)).sum())
        tp_l = int((pl & (y == 2)).sum())
        tp_lc = int((plc & (y == 2)).sum())
        tot_alerts = int(pm.sum())
        p_m, p_l, p_lc = tp_m / tot_alerts, tp_l / tot_alerts, tp_lc / tot_alerts
        pval, oa, ob = mcnemar_p(y, pm, pl)
        ci = boot_quota_ci({"model": (pm & (y == 2)).astype(float), "lag": (pl & (y == 2)).astype(float), "local": (plc & (y == 2)).astype(float)}, m, dates)
        rows.append({
            "m": m, "n": int(len(y)), "yes_pos": int((y == 2).sum()), "prev_yes": round(float((y == 2).mean()), 4),
            "P_model": round(p_m, 4), "P_lag": round(p_l, 4), "P_local": round(p_lc, 4),
            "TP_model": tp_m, "TP_lag": tp_l, "TP_local": tp_lc, "alerts_each": tot_alerts,
            "recall_model": round(tp_m / max(int((y == 2).sum()), 1), 4),
            "recall_lag": round(tp_l / max(int((y == 2).sum()), 1), 4),
            "recall_local": round(tp_lc / max(int((y == 2).sum()), 1), 4),
            "mcnemar_p_model_vs_lag": round(pval, 4), "only_model_hit": oa, "only_lag_hit": ob,
            **ci,
        })
    return rows


def main():
    print("1) Building offline 2025 multisource packs from local Open-Meteo cache...", flush=True)
    ms25 = {c: build_ms_2025(c) for c in ALL_CODES}
    KEEP = [0, 1, 3, 4]
    clf_ce25 = make_clf()
    Xc = ms25["CE"]["X"]
    mask_tr = ms25["CE"]["splits"]["train"]
    clf_ce25.fit(Xc[mask_tr][:, KEEP], ms25["CE"]["y"][mask_tr])

    pub11 = json.loads((BACKEND / "experiments/results/transfer_eo_ablation/EXP-TRANSFER-011.json").read_text())
    pub_map = {(r["target"], r["m_of_15"]): r for r in pub11["daily_quota"]}

    rows_rep = []
    print("2) Reproducing EXP-TRANSFER-011 and adding local-trained reference on 2025 test...", flush=True)
    for code in CODES:
        pack = ms25[code]
        mask = pack["splits"]["test"]
        Xt = pack["X"][mask][:, KEEP]
        yt = pack["y"][mask]
        proba = clf_ce25.predict_proba(Xt)[:, 2]
        lag_t1 = pack["X"][mask, 1]
        dates = [d for d, keep in zip(pack["row_dates"], mask) if keep]
        # local model trained on target's own train slice
        Xl = pack["X"][pack["splits"]["train"]][:, KEEP]
        yl = pack["y"][pack["splits"]["train"]]
        clf_loc = make_clf()
        clf_loc.fit(Xl, yl)
        local_proba = clf_loc.predict_proba(Xt)[:, 2]
        cells = eval_cell(yt, proba, local_proba, lag_t1, dates)
        for r in cells:
            pub_r = pub_map[(code, r["m"])]
            diff = abs(r["P_model"] - round(pub_r["model"]["precision"], 4))
            # Data/labels/baseline must reproduce EXACTLY (lag has no XGBoost):
            assert abs(r["P_lag"] - round(pub_r["lag_topm"]["precision"], 4)) < 5e-4, f"Lag baseline mismatch {code} m={r['m']}"
            assert r["alerts_each"] == pub_r["model"]["alerts"] or abs(r["alerts_each"] - (pub_r["model"]["tp"] + pub_r["model"]["fp"])) == 0
            r["P_model_published_json"] = round(pub_r["model"]["precision"], 4)
            r["P_lag_published_json"] = round(pub_r["lag_topm"]["precision"], 4)
            r.update({"protocol": "paper_2025_70/10/20_test", "test_year": "2025", "train_scope": "target 2025 train slice (local) vs CE 2025 train slice (transfer)", "feature_set": "LAG_KEEP_om", "target": code, "repro_diff_vs_pub": round(diff, 6)})
            rows_rep.append(r)
            print(f"  {code} m={r['m']}: model {r['P_model']:.3f} lag {r['P_lag']:.3f} local-trained {r['P_local']:.3f} (pub {pub_r['model']['precision']:.3f})", flush=True)

    print("3) Loading INPE-native packs for 2023, 2024, 2025 with fixed 2025 top-15...", flush=True)
    fixed_muns = {c: ms25[c]["municipalities"] for c in ALL_CODES}
    nat = {}
    for yr, s, e in [("2023", "2023-07-01", "2023-12-31"), ("2024", "2024-07-01", "2024-12-31"), ("2025", START, END)]:
        for c in ALL_CODES:
            paths = [CE_CSV] if (c == "CE" and yr == "2025") else [CACHE_DIR / f"focos_{c.lower()}_dry_{yr}.csv"]
            pk = load_inpe_native_offline(paths, s, e, fixed_muns=fixed_muns[c])
            nat[(yr, c)] = pk
            print(f"  {yr}/{c}: days={len(pk['dates'])} focos={int(pk['fire'].sum())} drought_cov={pk['drought_coverage']:.3f} n_rows={len(pk['y'])}", flush=True)

    # Cross-check INPE-native 2025 vs multisource X/y (identical rows and label)
    for c in ALL_CODES:
        a, b = nat[("2025", c)], ms25[c]
        assert np.array_equal(a["X"][:, [0,1,2,4,5,6]], b["X"][:, [0,1,2,4,5,6]]) and np.array_equal(a["y"], b["y"]), f"X(non-drought)/y mismatch 2025 {c}"
        assert a["municipalities"] == b["municipalities"]
    print("Cross-check INPE-native 2025 vs multisource non-drought X and all y: 100% identical (col 3 intentionally differs: INPE days-without-rain vs Open-Meteo rain-free streak).", flush=True)

    combos = [
        ("forward", "2023", ("2023",), ("2024",)),
        ("forward", "2023+2024", ("2023", "2024"), ("2025",)),
        ("loso", "2024+2025", ("2024", "2025"), ("2023",)),
        ("loso", "2023+2025", ("2023", "2025"), ("2024",)),
        ("loso", "2023+2024_held2025", ("2023", "2024"), ("2025",)),
    ]
    feat_sets = [("inpe_lags_drought_cerrado", [0, 1, 3, 4]), ("lags_cerrado_no_drought", [0, 1, 4])]
    all_rows = []
    print("4) Running reserved-year transfer vs local reference at fixed daily quotas...", flush=True)
    for fset_name, keep in feat_sets:
        for proto, tr_label, tr_years, te_years in combos:
            for ty in te_years:
                ceX = np.concatenate([nat[(yy, "CE")]["X"] for yy in tr_years], axis=0)
                cey = np.concatenate([nat[(yy, "CE")]["y"] for yy in tr_years], axis=0)
                clf_ce = make_clf()
                clf_ce.fit(ceX[:, keep], cey)
                for code in CODES:
                    pk_te = nat[(ty, code)]
                    te_y = pk_te["y"]
                    dates = pk_te["row_dates"]
                    proba_ce = clf_ce.predict_proba(pk_te["X"][:, keep])[:, 2]
                    locX = np.concatenate([nat[(yy, code)]["X"] for yy in tr_years], axis=0)
                    locy = np.concatenate([nat[(yy, code)]["y"] for yy in tr_years], axis=0)
                    clf_loc = make_clf()
                    clf_loc.fit(locX[:, keep], locy)
                    proba_loc = clf_loc.predict_proba(pk_te["X"][:, keep])[:, 2]
                    lag_t1 = pk_te["X"][:, 1]
                    cells = eval_cell(te_y, proba_ce, proba_loc, lag_t1, dates)
                    for r in cells:
                        r.update({"protocol": proto, "test_year": ty, "train_scope": f"{tr_label} ({'CE source' if True else ''})", "train_years": tr_label, "feature_set": fset_name, "target": code, "repro_diff_vs_pub": ""})
                        all_rows.append(r)

    # Flatten CSVs via pandas-free csv writer (collect union of keys)
    keys = sorted({k for r in (rows_rep + all_rows) for k in r.keys()})
    for fn, data in [("cotas_2025_replicacao_e_local.csv", rows_rep), ("cotas_multiano_todas_as_cotas.csv", all_rows)]:
        with (OUT / fn).open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            for r in data:
                row_out = {k: (json.dumps(v) if isinstance(v, list) else v) for k, v in r.items() if k in r}
                for k in keys:
                    row_out.setdefault(k, "")
                w.writerow(row_out)

    summary = {
        "reproduction_exp011_lag_exact": True, "reproduction_exp011_model_max_abs_diff": round(max(r["repro_diff_vs_pub"] for r in rows_rep), 4), "xgboost_version_used": __import__("xgboost").__version__,
        "quotas_2025_with_local": [{k: r[k] for k in ("target", "m", "P_model", "P_lag", "P_local", "model_ci95", "local_ci95", "model_minus_lag_ci95", "model_minus_local_ci95", "mcnemar_p_model_vs_lag")} for r in rows_rep],
        "multiyear_rows": all_rows,
        "drought_coverage": {f"{yr}_{c}": nat[(yr, c)]["drought_coverage"] for yr in ("2023", "2024", "2025") for c in ALL_CODES},
    }
    (OUT / "resumo_cotas_transfer_eo.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("\n--- Reserved-year primary feature set (m=8 and m=5), all states ---", flush=True)
    for r in all_rows:
        if r["feature_set"] == "inpe_lags_drought_cerrado" and r["m"] in (5, 8):
            print(f"{r['protocol']:7s} train={r['train_years']:20s} test={r['test_year']} {r['target']} m={r['m']} | CE={r['P_model']:.3f} lag={r['P_lag']:.3f} local={r['P_local']:.3f} | CE-lag {r['model_minus_lag']:+.4f} {r['model_minus_lag_ci95']} | CE-local {r['model_minus_local']:+.4f} {r['model_minus_local_ci95']}", flush=True)
    print("DONE.", flush=True)


if __name__ == "__main__":
    main()
