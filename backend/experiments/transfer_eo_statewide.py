"""
EXP-TRANSFER-010: Beyond top-15 — extent sensitivity on real INPE 2025.

Parse each state CSV once, then evaluate CE top-15 → MA/PI/TO under panels:
  top-15, top-30, top-50, ≥100 focos, ≥50 focos, random-40 excluding top-15.

Run:
  cd backend && MPLCONFIGDIR=/tmp/mplcache ../.venv/bin/python -m experiments.transfer_eo_statewide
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
from experiments.transfer_eo_multisource import ABLATIONS_MS
from experiments.transfer_eo_quality import _load_top_n

KEEP = ABLATIONS_MS["full"]
CODES = ("MA", "PI", "TO")
YEAR = "2025"
START, END = f"{YEAR}-07-01", f"{YEAR}-12-31"
MODES = ("top15", "top30", "top50", "ge100", "ge50", "rand40_ex15")


def _paths(code: str) -> list[Path]:
    if code == "CE":
        return [CE_CSV]
    return [CACHE_DIR / f"focos_{code.lower()}_dry_{YEAR}.csv"]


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


def parse_state(code: str) -> dict:
    start_d = datetime.strptime(START, "%Y-%m-%d")
    end_d = datetime.strptime(END, "%Y-%m-%d")
    counts: dict[tuple[str, str], int] = defaultdict(int)
    drought_acc: dict[tuple[str, str], list[float]] = defaultdict(list)
    biome_cerrado: dict[str, list[int]] = defaultdict(list)

    for csv_path in _paths(code):
        print(f"  parsing {csv_path.name} ...", flush=True)
        with csv_path.open(newline="", encoding="utf-8", errors="replace") as f:
            for row in csv.DictReader(f):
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

    mun_totals: dict[str, int] = defaultdict(int)
    for (_, mun), c in counts.items():
        mun_totals[mun] += c
    ranked = sorted(mun_totals, key=mun_totals.get, reverse=True)
    return {
        "counts": counts,
        "drought_acc": drought_acc,
        "biome_cerrado": biome_cerrado,
        "mun_totals": mun_totals,
        "ranked": ranked,
        "start_d": start_d,
        "end_d": end_d,
    }


def select_muns(parsed: dict, mode: str, rng: np.random.Generator) -> list[str]:
    ranked = parsed["ranked"]
    mun_totals = parsed["mun_totals"]
    if mode == "top15":
        return ranked[:15]
    if mode == "top30":
        return ranked[:30]
    if mode == "top50":
        return ranked[:50]
    if mode == "ge100":
        return [m for m in ranked if mun_totals[m] >= 100]
    if mode == "ge50":
        return [m for m in ranked if mun_totals[m] >= 50]
    if mode == "rand40_ex15":
        pool = [m for m in ranked[15:] if mun_totals[m] >= 20]
        k = min(40, len(pool))
        idx = rng.choice(len(pool), size=k, replace=False)
        return [pool[i] for i in sorted(idx)]
    raise ValueError(mode)


def build_pack_from_parsed(parsed: dict, sel: list[str], code: str, mode: str) -> dict:
    start_d, end_d = parsed["start_d"], parsed["end_d"]
    counts = parsed["counts"]
    drought_acc = parsed["drought_acc"]
    biome_cerrado = parsed["biome_cerrado"]
    mun_totals = parsed["mun_totals"]

    cur = start_d
    calendar = []
    while cur <= end_d:
        calendar.append(cur.strftime("%Y-%m-%d"))
        cur += timedelta(days=1)
    observed = sorted({d for d, m in counts if m in sel})
    all_dates = [d for d in calendar if observed[0] <= d <= observed[-1]] if observed else calendar
    d_idx = {d: i for i, d in enumerate(all_dates)}
    m_idx = {m: i for i, m in enumerate(sel)}
    fire = np.zeros((len(all_dates), len(sel)))
    aux = np.zeros((len(all_dates), len(sel), 2), dtype=np.float32)
    for (dkey, mun), c in counts.items():
        if mun not in m_idx or dkey not in d_idx:
            continue
        i, j = d_idx[dkey], m_idx[mun]
        fire[i, j] = c
        if drought_acc[(dkey, mun)]:
            aux[i, j, 0] = float(np.mean(drought_acc[(dkey, mun)]))
    mun_meta = {}
    for m in sel:
        share = float(np.mean(biome_cerrado[m])) if biome_cerrado[m] else 0.0
        mun_meta[m] = {"cerrado_share": share, "n_focos": int(mun_totals.get(m, 0))}
        aux[:, m_idx[m], 1] = share
    X, y, row_dates = build_samples_with_dates(all_dates, fire, aux)
    splits = _split_by_time(row_dates, y)
    total_all = float(sum(mun_totals.values()) or 1)
    return {
        "state": code,
        "panel": mode,
        "municipalities": sel,
        "n_mun": len(sel),
        "universe_mun": len(parsed["ranked"]),
        "panel_focos_share": float(sum(mun_totals[m] for m in sel) / total_all),
        "X": X,
        "y": y,
        "row_dates": row_dates,
        "splits": splits,
        "total_focos": int(fire.sum()),
        "num_days": len(all_dates),
    }


def main() -> None:
    print("EXP-TRANSFER-010: statewide / beyond top-15 sensitivity (fast)")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)

    ce = _load_top_n(_paths("CE"), START, END, 15)
    ce["state"] = "CE"
    clf = train_source_model(ce, KEEP)

    rows = []
    for code in CODES:
        parsed = parse_state(code)
        for mode in MODES:
            sel = select_muns(parsed, mode, rng)
            pack = build_pack_from_parsed(parsed, sel, code, mode)
            X = _mask_features(pack["X"], KEEP)
            cal = pack["splits"]["cal"]
            best = _best_threshold(pack["y"][cal], clf.predict_proba(X[cal])[:, 2], 0.90)
            tau = float(best["thresh"])
            zero = eval_pack(clf, pack, KEEP, 0.30, "test")
            cali = eval_pack(clf, pack, KEEP, tau, "test")
            base = eval_fire_count_baseline(pack, split="test")
            yes_prev = float((pack["y"][pack["splits"]["test"]] == 2).mean())
            row = {
                "target": code,
                "panel": mode,
                "n_mun": pack["n_mun"],
                "universe_mun": pack["universe_mun"],
                "panel_focos_share": pack["panel_focos_share"],
                "yes_prev": yes_prev,
                "tau_star": tau,
                "zero_P": zero["precision"],
                "zero_R": zero["recall"],
                "cal_P": cali["precision"],
                "cal_R": cali["recall"],
                "delta_P": cali["precision"] - zero["precision"],
                "base_P": base["precision"],
                "n_test": int(pack["splits"]["test"].sum()),
            }
            rows.append(row)
            print(
                f"  {code} {mode}: n={row['n_mun']} share={row['panel_focos_share']:.2f} "
                f"cal_P={row['cal_P']:.3f} ΔP={row['delta_P']:+.3f}",
                flush=True,
            )

    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    xlabels = list(MODES)
    width = 0.25
    xpos = np.arange(len(xlabels))
    colors = {"MA": "#d95f02", "PI": "#7570b3", "TO": "#e7298a"}
    for i, code in enumerate(CODES):
        ys = [next(r for r in rows if r["target"] == code and r["panel"] == m)["cal_P"] for m in MODES]
        ax.bar(xpos + (i - 1) * width, ys, width, label=code, color=colors[code])
    ax.set_xticks(xpos)
    ax.set_xticklabels(xlabels, rotation=20, ha="right")
    ax.set_ylabel(r"CE+$\tau^*$ YES precision")
    ax.set_title("Extent sensitivity beyond top-15 (dry season 2025)")
    ax.set_ylim(0, 1)
    ax.legend(frameon=False)
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig_path = FIGURES_DIR / "transfer-eo-extent-sensitivity.png"
    fig.savefig(fig_path, dpi=180)
    plt.close(fig)

    lines = [
        r"\begin{tabular}{llrrrr}",
        r"\hline",
        r"Target & Panel & $n$ mun & focos share & cal P & $\Delta$P \\",
        r"\hline",
    ]
    keep_tex = ("top15", "top50", "ge100", "ge50", "rand40_ex15")
    for r in rows:
        if r["panel"] not in keep_tex:
            continue
        lines.append(
            f"{r['target']} & {r['panel']} & {r['n_mun']} & "
            f"{100 * r['panel_focos_share']:.0f}\\% & {100 * r['cal_P']:.1f}\\% & "
            f"{100 * r['delta_P']:+.1f} \\\\"
        )
    lines += [r"\hline", r"\end{tabular}", ""]
    (OUT_DIR / "tabela_extent_010.tex").write_text("\n".join(lines))

    out = OUT_DIR / "EXP-TRANSFER-010.json"
    out.write_text(
        json.dumps(
            {
                "experiment": "EXP-TRANSFER-010",
                "purpose": "Beyond top-15 extent sensitivity (CE top-15 → MA/PI/TO panels)",
                "synthetic": False,
                "train": "CE top-15 dry 2025 INPE-native",
                "rows": rows,
            },
            indent=2,
        )
    )
    print(f"  wrote {out}")
    print(f"  wrote {fig_path}")


if __name__ == "__main__":
    main()
