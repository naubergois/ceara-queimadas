"""
EXP-TRANSFER-009: Month-resolved MapBiomas Fire corroboration.

Uses MapBiomas Fire Collection 5 monthly burned GeoTIFF (pixel value = month
1--12) windowed to study municipalities, vs INPE hotspot totals and CE+τ*
alert rates aggregated by municipality×year×month (dry season Jul--Dec).

Run:
  cd backend && MPLCONFIGDIR=/tmp/mplcache ../.venv/bin/python -m experiments.transfer_eo_mapbiomas_monthly
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.mask import mask as rio_mask
from scipy import stats
from shapely.geometry import mapping

from experiments.extended_temporal_benchmark import norm_mun
from experiments.transfer_eo_benchmark import (
    FIGURES_DIR,
    OUT_DIR,
    _best_threshold,
    _mask_features,
    train_source_model,
)
from experiments.transfer_eo_mapbiomas import (
    CODES,
    KEEP,
    STATE_UF,
    _row_municipality_index,
    load_study_municipalities,
    load_year_packs,
)
from experiments.transfer_eo_multiyear import YEAR_PATHS

MONTHLY_DIR = Path(__file__).parent / "data" / "mapbiomas_fire" / "monthly"
DRY_MONTHS = (7, 8, 9, 10, 11, 12)


def _pixel_area_ha(transform, lat_center: float) -> float:
    """Approximate geographic pixel area (ha) at latitude."""
    dy = abs(transform.e)  # degrees
    dx = abs(transform.a)
    m_per_deg_lat = 110_540.0
    m_per_deg_lon = 111_320.0 * float(np.cos(np.deg2rad(lat_center)))
    return (dx * m_per_deg_lon * dy * m_per_deg_lat) / 10_000.0


def burned_by_mun_month(year: str, study: gpd.GeoDataFrame) -> pd.DataFrame:
    tif = MONTHLY_DIR / f"burned_monthly_{year}.tif"
    if not tif.exists():
        raise FileNotFoundError(tif)
    rows = []
    with rasterio.open(tif) as src:
        for _, mun in study.iterrows():
            geom = [mapping(mun.geometry)]
            try:
                out, transform = rio_mask(src, geom, crop=True, filled=True, nodata=0)
            except ValueError:
                # no overlap
                for m in DRY_MONTHS:
                    rows.append(
                        {
                            "year": year,
                            "state": mun.state,
                            "municipality": mun.municipality,
                            "month": m,
                            "burned_ha": 0.0,
                            "n_pixels": 0,
                        }
                    )
                continue
            arr = out[0]
            lat_c = float(mun.geometry.centroid.y)
            ha_per = _pixel_area_ha(transform, lat_c)
            for m in DRY_MONTHS:
                n = int((arr == m).sum())
                rows.append(
                    {
                        "year": year,
                        "state": mun.state,
                        "municipality": mun.municipality,
                        "month": int(m),
                        "burned_ha": float(n * ha_per),
                        "n_pixels": n,
                    }
                )
    return pd.DataFrame(rows)


def focos_and_alerts_by_mun_month(year: str, packs: dict[str, dict]) -> pd.DataFrame:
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
        dates = np.asarray(pack["dates"])
        fire = pack["fire"]
        muns = pack["municipalities"]
        mun_idx = pack["mun_idx"]
        row_dates = np.asarray(pack["row_dates"])

        # Monthly focos from daily fire matrix
        month_of_day = np.array([int(d[5:7]) for d in dates])
        for mi, name in enumerate(muns):
            for m in DRY_MONTHS:
                day_mask = month_of_day == m
                n_focos = int(fire[day_mask, mi].sum()) if day_mask.any() else 0
                # Test-row alerts in that month
                sample_mask = test & (mun_idx == mi)
                if sample_mask.any():
                    months_row = np.array([int(d[5:7]) for d in row_dates[sample_mask]])
                    in_m = months_row == m
                    if in_m.any():
                        p = proba[sample_mask][in_m]
                        y = pack["y"][sample_mask][in_m]
                        alert_rate = float((p >= tau).mean())
                        yes_prev = float((y == 2).mean())
                        mean_proba = float(p.mean())
                        n_test = int(in_m.sum())
                    else:
                        alert_rate = yes_prev = mean_proba = float("nan")
                        n_test = 0
                else:
                    alert_rate = yes_prev = mean_proba = float("nan")
                    n_test = 0
                rows.append(
                    {
                        "year": year,
                        "state": code,
                        "municipality": name,
                        "month": m,
                        "n_focos_month": n_focos,
                        "alert_rate_cal": alert_rate,
                        "yes_prev": yes_prev,
                        "mean_yes_proba": mean_proba,
                        "n_test_days": n_test,
                        "tau_star": tau,
                    }
                )
    return pd.DataFrame(rows)


def spearman(df: pd.DataFrame, x: str, y: str) -> dict:
    g = df.dropna(subset=[x, y])
    if len(g) < 8:
        return {"rho": None, "pvalue": None, "n": int(len(g))}
    r = stats.spearmanr(g[x], g[y])
    return {"rho": float(r.correlation), "pvalue": float(r.pvalue), "n": int(len(g))}


def plot_monthly(merged: pd.DataFrame) -> None:
    colors = {"CE": "#1b9e77", "MA": "#d95f02", "PI": "#7570b3", "TO": "#e7298a"}
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.2))
    ax = axes[0]
    for st, g in merged.groupby("state"):
        ax.scatter(
            g["n_focos_month"].clip(lower=0) + 0.5,
            g["burned_ha"].clip(lower=0) + 0.5,
            c=colors[st],
            label=st,
            alpha=0.55,
            s=18,
            edgecolors="none",
        )
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("INPE hotspots (municipality × month)")
    ax.set_ylabel("MapBiomas monthly burned (ha)")
    ax.set_title("Month-resolved BA vs hotspots (Jul–Dec)")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(True, which="both", alpha=0.25)

    ax = axes[1]
    # Mean by month across years/states
    by_m = (
        merged.groupby("month")
        .agg(focos=("n_focos_month", "mean"), ba=("burned_ha", "mean"))
        .reset_index()
    )
    ax2 = ax.twinx()
    ax.bar(by_m.month - 0.15, by_m.focos, width=0.3, color="#4c78a8", label="mean focos")
    ax2.bar(by_m.month + 0.15, by_m.ba, width=0.3, color="#f58518", label="mean BA ha")
    ax.set_xlabel("Month")
    ax.set_ylabel("Mean INPE hotspots")
    ax2.set_ylabel("Mean MapBiomas burned ha")
    ax.set_xticks(list(DRY_MONTHS))
    ax.set_title("Seasonal profile (study municipalities)")
    lines, labels = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines + lines2, labels + labels2, frameon=False, fontsize=8, loc="upper left")

    fig.tight_layout()
    out = FIGURES_DIR / "transfer-eo-mapbiomas-monthly.png"
    fig.savefig(out, dpi=180)
    plt.close(fig)
    print(f"  wrote {out}")


def write_latex(corr: dict, path: Path) -> None:
    lines = [
        r"\begin{tabular}{lrrr}",
        r"\hline",
        r"Scope & $n$ & $\rho$(BA, focos) & $\rho$(BA, alert) \\",
        r"\hline",
    ]
    ov = corr["overall"]
    lines.append(
        f"All mun$\\times$month & {ov['burned_ha_vs_n_focos']['n']} & "
        f"{ov['burned_ha_vs_n_focos']['rho']:.2f} & "
        f"{ov['burned_ha_vs_alert_rate_cal']['rho']:.2f} \\\\"
    )
    for st in CODES:
        c = corr["by_state"][st]
        lines.append(
            f"{st} & {c['burned_ha_vs_n_focos']['n']} & "
            f"{c['burned_ha_vs_n_focos']['rho']:.2f} & "
            f"{c['burned_ha_vs_alert_rate_cal']['rho']:.2f} \\\\"
        )
    lines += [r"\hline", r"\end{tabular}", ""]
    path.write_text("\n".join(lines))


def main() -> None:
    print("EXP-TRANSFER-009: month-resolved MapBiomas Fire")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    study = load_study_municipalities()
    fixed_raw = {st: study.loc[study.state == st, "municipality"].tolist() for st in CODES}

    burned_parts, alert_parts = [], []
    for year in ("2024", "2025"):
        print(f"  monthly BA raster {year} ...", flush=True)
        burned_parts.append(burned_by_mun_month(year, study))
        print(f"  focos/alerts {year} ...", flush=True)
        packs = load_year_packs(year, fixed_raw)
        alert_parts.append(focos_and_alerts_by_mun_month(year, packs))

    burned = pd.concat(burned_parts, ignore_index=True)
    alerts = pd.concat(alert_parts, ignore_index=True)
    burned["mun_key"] = burned["municipality"].map(norm_mun)
    alerts["mun_key"] = alerts["municipality"].map(norm_mun)
    merged = burned.merge(
        alerts.drop(columns=["municipality"]),
        on=["year", "state", "mun_key", "month"],
        how="inner",
    )

    # BA-positive months: hotspot recall of burned months
    ba_pos = merged["burned_ha"] > 0
    focos_pos = merged["n_focos_month"] > 0
    if ba_pos.sum():
        recall_ba = float((focos_pos & ba_pos).sum() / ba_pos.sum())
        prec_focos = float((focos_pos & ba_pos).sum() / focos_pos.sum()) if focos_pos.sum() else None
    else:
        recall_ba = prec_focos = None

    corr = {
        "overall": {
            "burned_ha_vs_n_focos": spearman(merged, "burned_ha", "n_focos_month"),
            "burned_ha_vs_alert_rate_cal": spearman(merged, "burned_ha", "alert_rate_cal"),
        },
        "by_state": {},
        "by_year": {},
    }
    for st, g in merged.groupby("state"):
        corr["by_state"][st] = {
            "burned_ha_vs_n_focos": spearman(g, "burned_ha", "n_focos_month"),
            "burned_ha_vs_alert_rate_cal": spearman(g, "burned_ha", "alert_rate_cal"),
        }
    for yr, g in merged.groupby("year"):
        corr["by_year"][yr] = {
            "burned_ha_vs_n_focos": spearman(g, "burned_ha", "n_focos_month"),
            "burned_ha_vs_alert_rate_cal": spearman(g, "burned_ha", "alert_rate_cal"),
        }

    # State-demeaned
    d = merged.copy()
    for col in ("burned_ha", "n_focos_month", "alert_rate_cal"):
        d[col + "_dm"] = d[col] - d.groupby("state")[col].transform("mean")
    corr["state_demeaned"] = {
        "burned_ha_vs_n_focos": spearman(d, "burned_ha_dm", "n_focos_month_dm"),
        "burned_ha_vs_alert_rate_cal": spearman(d, "burned_ha_dm", "alert_rate_cal_dm"),
    }

    payload = {
        "experiment": "EXP-TRANSFER-009",
        "purpose": (
            "Month-resolved MapBiomas Fire Col.5 burned GeoTIFF vs INPE focos "
            "and CE+τ* alert rates (municipality×month, Jul–Dec 2024–2025)"
        ),
        "synthetic": False,
        "mapbiomas": {
            "product": "mapbiomas_fire_collection5_monthly_burned_v1",
            "pixel_value": "month 1-12",
            "years": ["2024", "2025"],
            "months": list(DRY_MONTHS),
            "source": (
                "https://storage.googleapis.com/mapbiomas-public/initiatives/brasil/"
                "collection_10/fire-col5/mapbiomas_fire_collection5_monthly_burned_v1/"
            ),
        },
        "n_mun_month": int(len(merged)),
        "ba_month_detected_by_focos_recall": recall_ba,
        "focos_month_precision_vs_ba": prec_focos,
        "correlations": corr,
    }
    out_json = OUT_DIR / "EXP-TRANSFER-009.json"
    out_json.write_text(json.dumps(payload, indent=2))
    merged.to_csv(OUT_DIR / "EXP-TRANSFER-009_mun_month.csv", index=False)
    write_latex(corr, OUT_DIR / "tabela_mapbiomas_009.tex")
    plot_monthly(merged)
    print(
        f"  ρ(BA,focos)={corr['overall']['burned_ha_vs_n_focos']['rho']:.3f} "
        f"demeaned={corr['state_demeaned']['burned_ha_vs_n_focos']['rho']:.3f} "
        f"BA-month recall by focos={recall_ba}"
    )
    print(f"  wrote {out_json}")


if __name__ == "__main__":
    main()
