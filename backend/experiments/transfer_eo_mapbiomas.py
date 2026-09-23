"""
EXP-TRANSFER-008: MapBiomas Fire Collection 5 burned-area corroboration.

Annual municipal burned area (MapBiomas Fire Col.5 vectors, 2024--2025) vs
INPE hotspot totals and CE-trained YES alert rates under CE+τ*.

Honest framing: MapBiomas products are annual polygons, not daily burned-area
labels. This experiment checks whether hotspot-based municipal prioritization
tracks independent burned-area extent at the municipality×year grain---not
pixel-day detection skill.

Run:
  cd backend && ../.venv/bin/python -m experiments.transfer_eo_mapbiomas
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import geopandas as gpd
import numpy as np
import pandas as pd
from scipy import stats

from experiments.extended_temporal_benchmark import norm_mun
from experiments.transfer_eo_benchmark import (
    FIGURES_DIR,
    OUT_DIR,
    _best_threshold,
    _mask_features,
    train_source_model,
)
from experiments.transfer_eo_multisource import ABLATIONS_MS
from experiments.transfer_eo_multiyear import YEAR_PATHS, load_inpe_native_year

KEEP = ABLATIONS_MS["full"]
CODES = ("CE", "MA", "PI", "TO")
STATE_UF = {"CE": "23", "MA": "21", "PI": "22", "TO": "17"}
DATA_DIR = Path(__file__).parent / "data"
IBGE_DIR = DATA_DIR / "ibge_mun"
FIRE_DIR = DATA_DIR / "mapbiomas_fire"
STUDY_MUNS = OUT_DIR / "study_area_muns.json"


def _norm_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def load_study_municipalities() -> gpd.GeoDataFrame:
    muns = json.loads(STUDY_MUNS.read_text())
    parts = []
    for st, code in STATE_UF.items():
        g = gpd.read_file(IBGE_DIR / f"geojs-{code}-mun.json")
        g["state"] = st
        g["name_norm"] = g["name"].map(_norm_name)
        parts.append(g)
    ibge = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), geometry="geometry", crs="EPSG:4326")
    study = pd.DataFrame(muns)
    study["name_norm"] = study["municipality"].map(_norm_name)
    merged = study.merge(
        ibge[["state", "name", "name_norm", "id", "geometry"]],
        on=["state", "name_norm"],
        how="left",
        validate="one_to_one",
    )
    if merged["geometry"].isna().any():
        bad = merged.loc[merged.geometry.isna(), ["state", "municipality"]]
        raise RuntimeError(f"Unmatched municipalities:\n{bad}")
    gdf = gpd.GeoDataFrame(merged, geometry="geometry", crs="EPSG:4326")
    gdf_m = gdf.to_crs("EPSG:5880")
    gdf["mun_area_ha"] = gdf_m.geometry.area / 10000.0
    return gdf


def burned_area_by_municipality(year: str, study: gpd.GeoDataFrame) -> pd.DataFrame:
    shp = FIRE_DIR / f"burned_{year}" / f"mapbiomas_fire_collection5_burned_area_{year}.shp"
    if not shp.exists():
        raise FileNotFoundError(shp)
    bbox = tuple(study.total_bounds)
    burned = gpd.read_file(shp, bbox=bbox).to_crs("EPSG:5880")
    sg = study.to_crs("EPSG:5880")
    rows = []
    for _, mun in sg.iterrows():
        cand = burned[burned.intersects(mun.geometry)]
        if len(cand) == 0:
            ba = 0.0
            npoly = 0
        else:
            inter = cand.intersection(mun.geometry)
            ba = float(inter.area.sum() / 10000.0)
            npoly = int(len(cand))
        rows.append(
            {
                "year": year,
                "state": mun.state,
                "municipality": mun.municipality,
                "burned_ha": ba,
                "burned_frac": ba / float(mun.mun_area_ha) if mun.mun_area_ha else 0.0,
                "n_burn_polys": npoly,
                "mun_area_ha": float(mun.mun_area_ha),
            }
        )
    return pd.DataFrame(rows)


def _row_municipality_index(n_days: int, n_mun: int, n_rows: int) -> np.ndarray:
    idx = []
    for _t in range(3, n_days - 1):
        for m in range(n_mun):
            idx.append(m)
    arr = np.asarray(idx, dtype=np.int32)
    if len(arr) != n_rows:
        raise RuntimeError(f"mun index length {len(arr)} != n_rows {n_rows}")
    return arr


def load_year_packs(year: str, fixed_raw: dict[str, list[str]]) -> dict[str, dict]:
    cfg = YEAR_PATHS[year]
    packs = {}
    for code in CODES:
        fixed = [norm_mun(m) for m in fixed_raw[code]]
        pack = load_inpe_native_year(cfg[code], cfg["start"], cfg["end"], fixed_muns=fixed)
        pack["state"] = code
        pack["mun_idx"] = _row_municipality_index(
            pack["num_days"], len(pack["municipalities"]), len(pack["y"])
        )
        packs[code] = pack
    return packs


def municipal_alert_and_focos(year: str, packs: dict[str, dict]) -> pd.DataFrame:
    """CE-trained model; τ* from each target's calibration slice (paper CE+τ* protocol)."""
    clf = train_source_model(packs["CE"], KEEP)

    rows = []
    for code in CODES:
        pack = packs[code]
        X = _mask_features(pack["X"], KEEP)
        cal = pack["splits"]["cal"]
        test = pack["splits"]["test"]
        proba = clf.predict_proba(X)[:, 2]
        best = _best_threshold(pack["y"][cal], proba[cal], recall_floor=0.90)
        tau = float(best["thresh"])
        muns = pack["municipalities"]
        mun_idx = pack["mun_idx"]
        fire = pack["fire"]
        for mi, name in enumerate(muns):
            mask = test & (mun_idx == mi)
            if mask.sum() == 0:
                continue
            p = proba[mask]
            fire_t = pack["X"][mask, 2]
            rows.append(
                {
                    "year": year,
                    "state": code,
                    "municipality": name,
                    "n_focos_year": int(fire[:, mi].sum()),
                    "n_test_days": int(mask.sum()),
                    "yes_prev": float((pack["y"][mask] == 2).mean()),
                    "mean_yes_proba": float(p.mean()),
                    "alert_rate_cal": float((p >= tau).mean()),
                    "alert_rate_zero": float((p >= 0.30).mean()),
                    "baseline_fire_rate": float((fire_t > 0).mean()),
                    "tau_star": tau,
                }
            )
    return pd.DataFrame(rows)


def spearman_block(df: pd.DataFrame, x: str, y: str) -> dict:
    if len(df) < 5:
        return {"rho": None, "pvalue": None, "n": int(len(df))}
    r = stats.spearmanr(df[x], df[y])
    return {"rho": float(r.correlation), "pvalue": float(r.pvalue), "n": int(len(df))}


def write_latex(merged: pd.DataFrame, corr: dict, path: Path) -> None:
    lines = [
        r"\begin{tabular}{lrrrr}",
        r"\hline",
        r"State & $n$ & $\rho$(BA, focos) & $\rho$(BA, alert) & mean BA frac \\",
        r"\hline",
    ]
    for st in CODES:
        g = merged[merged.state == st]
        c1 = corr["by_state"][st]["burned_ha_vs_n_focos"]
        c2 = corr["by_state"][st]["burned_ha_vs_alert_rate_cal"]
        lines.append(
            f"{st} & {len(g)} & {c1['rho']:.2f} & {c2['rho']:.2f} & "
            f"{100.0 * g.burned_frac.mean():.1f}\\% \\\\"
        )
    ov = corr["overall"]
    lines += [
        r"\hline",
        f"All & {len(merged)} & {ov['burned_ha_vs_n_focos']['rho']:.2f} & "
        f"{ov['burned_ha_vs_alert_rate_cal']['rho']:.2f} & "
        f"{100.0 * merged.burned_frac.mean():.1f}\\% \\\\",
        r"\hline",
        r"\end{tabular}",
    ]
    path.write_text("\n".join(lines) + "\n")


def plot_figures(merged: pd.DataFrame) -> None:
    colors = {"CE": "#1b9e77", "MA": "#d95f02", "PI": "#7570b3", "TO": "#e7298a"}
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.2))

    ax = axes[0]
    for st, g in merged.groupby("state"):
        ax.scatter(
            g["n_focos_year"].clip(lower=1),
            g["burned_ha"].clip(lower=1),
            c=colors[st],
            label=st,
            alpha=0.85,
            s=42,
            edgecolors="white",
            linewidths=0.4,
        )
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("INPE hotspots (dry season)")
    ax.set_ylabel("MapBiomas Fire burned area (ha)")
    ax.set_title("Burned area vs hotspots (2024–2025)")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(True, which="both", alpha=0.25)

    ax = axes[1]
    for st, g in merged.groupby("state"):
        ax.scatter(
            g["alert_rate_cal"],
            g["burned_ha"].clip(lower=1),
            c=colors[st],
            label=st,
            alpha=0.85,
            s=42,
            edgecolors="white",
            linewidths=0.4,
        )
    ax.set_yscale("log")
    ax.set_xlabel(r"CE+$\tau^*$ YES alert rate (test days)")
    ax.set_ylabel("MapBiomas Fire burned area (ha)")
    ax.set_title("Burned area vs calibrated alert load")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(True, which="both", alpha=0.25)

    fig.tight_layout()
    out = FIGURES_DIR / "transfer-eo-mapbiomas-burned.png"
    fig.savefig(out, dpi=180)
    plt.close(fig)
    print(f"  wrote {out}")


def main() -> None:
    print("EXP-TRANSFER-008: MapBiomas Fire burned-area corroboration")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    study = load_study_municipalities()
    fixed_raw = {st: study.loc[study.state == st, "municipality"].tolist() for st in CODES}

    burned_parts = []
    for year in ("2024", "2025"):
        print(f"  MapBiomas Fire {year} ...", flush=True)
        burned_parts.append(burned_area_by_municipality(year, study))
    burned = pd.concat(burned_parts, ignore_index=True)

    alert_parts = []
    for year in ("2024", "2025"):
        print(f"  CE+τ* municipal rates {year} ...", flush=True)
        packs = load_year_packs(year, fixed_raw)
        alert_parts.append(municipal_alert_and_focos(year, packs))
    alerts = pd.concat(alert_parts, ignore_index=True)

    # Join on normalized municipality names (INPE norm_mun vs study uppercase)
    burned["mun_key"] = burned["municipality"].map(norm_mun)
    alerts["mun_key"] = alerts["municipality"].map(norm_mun)
    merged = burned.merge(
        alerts.drop(columns=["municipality"]),
        on=["year", "state", "mun_key"],
        how="inner",
        validate="one_to_one",
    )
    if len(merged) != len(burned):
        print(f"  WARN join size burned={len(burned)} merged={len(merged)}")

    corr = {
        "overall": {
            "burned_ha_vs_n_focos": spearman_block(merged, "burned_ha", "n_focos_year"),
            "burned_ha_vs_alert_rate_cal": spearman_block(merged, "burned_ha", "alert_rate_cal"),
            "burned_ha_vs_mean_yes_proba": spearman_block(merged, "burned_ha", "mean_yes_proba"),
            "burned_frac_vs_alert_rate_cal": spearman_block(merged, "burned_frac", "alert_rate_cal"),
            "burned_ha_vs_baseline_fire_rate": spearman_block(
                merged, "burned_ha", "baseline_fire_rate"
            ),
        },
        "by_state": {},
        "by_year": {},
    }
    for st, g in merged.groupby("state"):
        corr["by_state"][st] = {
            "burned_ha_vs_n_focos": spearman_block(g, "burned_ha", "n_focos_year"),
            "burned_ha_vs_alert_rate_cal": spearman_block(g, "burned_ha", "alert_rate_cal"),
            "burned_ha_vs_mean_yes_proba": spearman_block(g, "burned_ha", "mean_yes_proba"),
        }
    for yr, g in merged.groupby("year"):
        corr["by_year"][yr] = {
            "burned_ha_vs_n_focos": spearman_block(g, "burned_ha", "n_focos_year"),
            "burned_ha_vs_alert_rate_cal": spearman_block(g, "burned_ha", "alert_rate_cal"),
        }

    # High vs low burned tercile: mean alert rate (operational alignment)
    tercile_rows = []
    for (year, st), g in merged.groupby(["year", "state"]):
        try:
            g = g.copy()
            g["ba_tercile"] = pd.qcut(g["burned_ha"], 3, labels=["low", "mid", "high"])
        except ValueError:
            continue
        for t, gg in g.groupby("ba_tercile"):
            tercile_rows.append(
                {
                    "year": year,
                    "state": st,
                    "ba_tercile": str(t),
                    "n": int(len(gg)),
                    "mean_burned_ha": float(gg.burned_ha.mean()),
                    "mean_alert_rate_cal": float(gg.alert_rate_cal.mean()),
                    "mean_n_focos": float(gg.n_focos_year.mean()),
                }
            )

    payload = {
        "experiment": "EXP-TRANSFER-008",
        "purpose": (
            "MapBiomas Fire Collection 5 annual burned area vs INPE hotspots "
            "and CE+τ* municipal YES alert rates (2024--2025)"
        ),
        "synthetic": False,
        "mapbiomas": {
            "product": "MapBiomas Fire Collection 5 annual burned vectors v1",
            "years": ["2024", "2025"],
            "source": (
                "https://storage.googleapis.com/mapbiomas-public/initiatives/brasil/"
                "collection_10/fire-col5/annual_burned_vectors_v1/"
            ),
            "grain": "municipality × year (clipped polygon area, EPSG:5880)",
            "not_daily_ba_labels": True,
        },
        "n_municipality_years": int(len(merged)),
        "correlations": corr,
        "terciles": tercile_rows,
        "state_year_means": merged.groupby(["year", "state"])
        .agg(
            burned_ha=("burned_ha", "mean"),
            burned_frac=("burned_frac", "mean"),
            n_focos=("n_focos_year", "mean"),
            alert_rate_cal=("alert_rate_cal", "mean"),
        )
        .reset_index()
        .to_dict(orient="records"),
        "rows": merged.to_dict(orient="records"),
    }

    out_json = OUT_DIR / "EXP-TRANSFER-008.json"
    # Drop bulky per-row geometry-free table from main JSON? keep compact summary + csv
    compact = {k: v for k, v in payload.items() if k != "rows"}
    out_json.write_text(json.dumps(compact, indent=2))
    merged.to_csv(OUT_DIR / "EXP-TRANSFER-008_mun_year.csv", index=False)
    write_latex(merged, corr, OUT_DIR / "tabela_mapbiomas_008.tex")
    plot_figures(merged)

    print(
        f"  overall ρ(BA,focos)={corr['overall']['burned_ha_vs_n_focos']['rho']:.3f} "
        f"ρ(BA,alert)={corr['overall']['burned_ha_vs_alert_rate_cal']['rho']:.3f}"
    )
    print(f"  wrote {out_json}")


if __name__ == "__main__":
    main()
