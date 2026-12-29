"""
Teste decisivo Gêmeo Digital (inovacao iea725e9899):
comparar horas de antecipacao e falsos alertas COM e SEM sobreposicao de sensores.
Somente leitura dos dados publicos baixados em experiments_jag2026/raw.
Nenhum modelo pesado treinado; metricas por regras transparentes + bootstrap de blocos de 7 dias.
"""
import json, pathlib
import numpy as np
import pandas as pd
import geopandas as gpd
from scipy.spatial import cKDTree

ROOT = pathlib.Path("/Users/naubergois/Projetos/ceara-queimadas-revisao/experiments_jag2026")
OUT = pathlib.Path("/Volumes/NAUBER/pesquisas-borda/gemeo-transfer-eo-pacote/gemeo")
OUT.mkdir(parents=True, exist_ok=True)
YEARS = (2023, 2024, 2025)
STATE = {"21": "MA", "22": "PI", "23": "CE"}
POLAR = {"NOAA-20", "NPP-375", "NPP-375D", "AQUA_M-T", "AQUA_M-M", "TERRA_M-T", "TERRA_M-M", "METOP-B", "METOP-C"}
# Plataformas cujos focos entram nos CSVs FIRMS usados no manuscrito: VIIRS S-NPP e MODIS (Terra/Aqua).
FIRMS_SHARED_SATS = {"NPP-375", "AQUA_M-T", "AQUA_M-M", "TERRA_M-T", "TERRA_M-M"}
# Satelites polares harmonizados cujas plataformas NAO estao nos arquivos FIRMS usados:
NO_FIRMS_PLATFORM = {"NOAA-20", "METOP-B", "METOP-C"}

files = {
    ("CE", 2023): "focos_ce_dry_2023.csv", ("CE", 2024): "focos_ce_dry_2024.csv", ("CE", 2025): "focos_ce_INPE_2025.csv",
    ("MA", 2023): "focos_ma_dry_2023.csv", ("MA", 2024): "focos_ma_dry_2024.csv", ("MA", 2025): "focos_ma_dry_2025.csv",
    ("PI", 2023): "focos_pi_dry_2023.csv", ("PI", 2024): "focos_pi_dry_2024.csv", ("PI", 2025): "focos_pi_dry_2025.csv",
}

mun = pd.concat([gpd.read_file(ROOT / f"raw/ibge/geojs-{c}-mun.json") for c in STATE])
mun["mun_id"] = mun["id"].astype(str)
mun["state"] = mun.mun_id.str[:2].map(STATE)
mun = mun[["mun_id", "state", "geometry"]].set_crs(4326, allow_override=True)

def join_mun(df):
    g = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.longitude, df.latitude), crs=4326)
    j = gpd.sjoin(g, mun[["mun_id", "state", "geometry"]], predicate="within", how="inner")
    return pd.DataFrame(j.drop(columns=["geometry", "index_right"]))

inpe_parts = []
for (st, y), fn in files.items():
    d = pd.read_csv(ROOT / "raw" / "inpe" / fn, usecols=lambda c: c in {"lat", "lon", "data_pas", "data_hora_gmt", "satelite"}, low_memory=False)
    tcol = "data_pas" if "data_pas" in d.columns else "data_hora_gmt"
    ts = pd.to_datetime(d[tcol])
    # manter estacao seca completa (1 jun - 31 dez local) para warm-up de 3 dias
    tloc = ts - pd.Timedelta(hours=3)
    dl = tloc.dt.normalize()
    keep = (dl >= pd.Timestamp(f"{y}-06-01")) & (dl <= pd.Timestamp(f"{y}-12-31"))
    d = d.loc[keep, ["lat", "lon", "satelite"]].rename(columns={"lat": "latitude", "lon": "longitude"})
    d["ts_utc"] = ts.loc[keep].values
    d["ts_loc"] = tloc.loc[keep].values
    d["date"] = dl.loc[keep].values
    d["year"] = y
    d = join_mun(d)
    inpe_parts.append(d[["mun_id", "state", "year", "date", "ts_utc", "ts_loc", "satelite", "latitude", "longitude"]])
    print("INPE", st, y, len(d), flush=True)
inpe = pd.concat(inpe_parts, ignore_index=True)
del inpe_parts

# Firmas com timestamp UTC (somente VIIRS S-NPP e MODIS, como no paper)
firms_parts = []
xmin, ymin, xmax, ymax = mun.total_bounds
for y in YEARS:
    for sensor, tag in (("viirs-snpp", "VIIRS"), ("modis", "MODIS")):
        d = pd.read_csv(ROOT / f"raw/firms/{sensor}_{y}_Brazil.csv",
                        usecols=["latitude", "longitude", "acq_date", "acq_time", "satellite", "confidence", "daynight", "type"])
        d = d[d.latitude.between(ymin, ymax) & d.longitude.between(xmin, xmax)].copy()
        at = d.acq_time.astype(int)
        ts = pd.to_datetime(d.acq_date) + pd.to_timedelta(at // 100, unit="h") + pd.to_timedelta(at % 100, unit="m")
        tloc = ts - pd.Timedelta(hours=3)
        dl = tloc.dt.normalize()
        keep = (dl >= pd.Timestamp(f"{y}-06-01")) & (dl <= pd.Timestamp(f"{y}-12-31"))
        d = d.loc[keep].copy()
        ts, tloc, dl = ts.loc[keep], tloc.loc[keep], dl.loc[keep]
        if sensor == "viirs-snpp":
            conf = d.confidence.map({"l": "low", "n": "nominal", "h": "high"})
        else:
            conf = pd.cut(d.confidence, [-1, 29, 79, 101], labels=["low", "nominal", "high"]).astype(str)
        d["conf_class"] = conf.values
        d["sensor"] = tag
        d["ts_utc"] = ts.values
        d["ts_loc"] = tloc.values
        d["date"] = dl.values
        d["year"] = y
        d = join_mun(d[["latitude", "longitude", "sensor", "satellite", "conf_class", "type", "ts_utc", "ts_loc", "date", "year"]])
        firms_parts.append(d)
        print("FIRMS", sensor, y, len(d), flush=True)
firms = pd.concat(firms_parts, ignore_index=True)
del firms_parts

# Save compact parquets in external package for provenance/reuse (no internal disk write)
inpe.to_parquet(OUT / "inpe_points_with_time.parquet", index=False)
firms.to_parquet(OUT / "firms_points_with_time.parquet", index=False)

# ---------------- 1. Overlap fisico FIRMS <-> INPE ----------------
overlap_rows = []
# VIIRS FIRMS nominal/high type 0 vs INPE NPP-375
for label, fsub, isats, radius_km in [
    ("FIRMS VIIRS (S-NPP) nom/high vs INPE NPP-375", firms[(firms.sensor == "VIIRS") & (firms.type == 0) & firms.conf_class.isin(["nominal", "high"])], {"NPP-375"}, 1.0),
    ("FIRMS MODIS nom/high vs INPE MODIS (Terra/Aqua)", firms[(firms.sensor == "MODIS") & (firms.type == 0) & firms.conf_class.isin(["nominal", "high"])], {"AQUA_M-T", "AQUA_M-M", "TERRA_M-T", "TERRA_M-M"}, 1.5),
]:
    isub = inpe[inpe.satelite.isin(isats)]
    # agrupar por data e estado para KDTree rapido
    matched = np.zeros(len(fsub), dtype=bool)
    dt_min = np.full(len(fsub), np.nan)
    fsub = fsub.reset_index(drop=True)
    matched = np.zeros(len(fsub), dtype=bool)
    dt_min = np.full(len(fsub), np.nan)
    # graus aprox: 1 grau ~ 110.6 km em lat
    for (dt, st), grp in fsub.groupby(["date", "state"]):
        cand = isub[(isub.date == dt) & (isub.state == st)]
        if cand.empty:
            continue
        idx_f = grp.index.values
        tree = cKDTree(np.deg2rad(cand[["latitude", "longitude"]].values))
        q = np.deg2rad(grp[["latitude", "longitude"]].values)
        dist_rad, pos = tree.query(q, distance_upper_bound=radius_km / 6371.0)
        ok = np.isfinite(dist_rad)
        matched[idx_f[ok]] = True
        cand_ts = cand.ts_utc.values
        dmin = np.abs((fsub.ts_utc.values[idx_f[ok]] - cand_ts[pos[ok]]) / np.timedelta64(1, "m"))
        dt_min[idx_f[ok]] = dmin.astype(float)
    dt_ok = dt_min[(~np.isnan(dt_min)) & (dt_min <= 15)]
    overlap_rows.append({
        "comparison": label,
        "n_firms": int(len(fsub)),
        "matched_spatial_within_radius_frac": float(matched.mean()),
        "matched_same_overpass_dt_le_15min_frac_of_all_firms": float(np.mean((~np.isnan(dt_min)) & (dt_min <= 15))),
        "matched_same_overpass_dt_le_5min_frac_of_all_firms": float(np.mean((~np.isnan(dt_min)) & (dt_min <= 5))),
        "dt_min_median_among_pairs_le_15min": float(np.median(dt_ok)) if len(dt_ok) else None,
        "dt_min_p90_among_pairs_le_15min": float(np.percentile(dt_ok, 90)) if len(dt_ok) else None,
    })
overlap_df = pd.DataFrame(overlap_rows)
overlap_df.to_csv(OUT / "sobreposicao_fisica_firms_inpe.csv", index=False)
print("OVERLAP:\n", overlap_df.to_string(), flush=True)

# ---------------- Painel municipal-dia por grupo de satelite ----------------
inpe_jj = inpe[(inpe.date >= pd.Timestamp("2023-01-01"))]  # keep all
def count_by(df, mask, name):
    s = df[mask].groupby(["mun_id", "date"]).size().rename(name)
    return s

panel_parts = []
mun_meta = mun[["mun_id", "state"]].copy()
for y in YEARS:
    dates = pd.date_range(f"{y}-06-01", f"{y}-12-31", freq="D")
    idx = pd.MultiIndex.from_product([mun.mun_id.unique(), dates], names=["mun_id", "date"])
    base = pd.DataFrame(index=idx).reset_index()
    sub = inpe[(inpe.year == y) & (inpe.date.dt.month >= 6)]
    for name, mask in [
        ("n_polar_all", sub.satelite.isin(POLAR)),
        ("n_npp", sub.satelite.eq("NPP-375")),
        ("n_modis_inpe", sub.satelite.isin({"AQUA_M-T", "AQUA_M-M", "TERRA_M-T", "TERRA_M-M"})),
        ("n_no_firms_plat", sub.satelite.isin(NO_FIRMS_PLATFORM)),
        ("n_noaa20", sub.satelite.eq("NOAA-20")),
        ("n_metop", sub.satelite.isin({"METOP-B", "METOP-C"})),
        ("n_goes", sub.satelite.isin({"GOES-16", "GOES-19"})),
        ("n_goes16", sub.satelite.eq("GOES-16")),
    ]:
        s = sub[mask].groupby(["mun_id", "date"]).size().rename(name)
        base = base.merge(s, on=["mun_id", "date"], how="left")
    fsub = firms[(firms.year == y) & (firms.date.dt.month >= 6)]
    for name, mask in [
        ("n_firms_viirs_nh", (fsub.sensor == "VIIRS") & (fsub.type == 0) & fsub.conf_class.isin(["nominal", "high"])),
        ("n_firms_all_nh", (fsub.type == 0) & fsub.conf_class.isin(["nominal", "high"])),
        ("n_firms_modis_nh", (fsub.sensor == "MODIS") & (fsub.type == 0) & fsub.conf_class.isin(["nominal", "high"])),
    ]:
        s = fsub[mask].groupby(["mun_id", "date"]).size().rename(name)
        base = base.merge(s, on=["mun_id", "date"], how="left")
    base = base.fillna(0)
    for c in base.columns:
        if c.startswith("n_"):
            base[c] = base[c].astype(int)
    panel_parts.append(base)
panel = pd.concat(panel_parts, ignore_index=True).merge(mun_meta, on="mun_id", how="left").sort_values(["mun_id", "date"]).reset_index(drop=True)
panel["year"] = panel.date.dt.year

# Share of target detections from FIRMS-shared satellites
comp = {
    "polar_all_focos_jul_dec": int(panel[(panel.date.dt.month >= 7)].n_polar_all.sum()),
}
jj = panel[panel.date.dt.month >= 7]
comp["polar_all_focos_jul_dec"] = int(jj.n_polar_all.sum())
comp["share_polar_from_SNP_and_MODIS_INPE"] = float((jj.n_npp.sum() + jj.n_modis_inpe.sum()) / jj.n_polar_all.sum())
comp["share_polar_from_no_firms_platform_NOAA20_METOP"] = float(jj.n_no_firms_plat.sum() / jj.n_polar_all.sum())
comp["share_polar_from_MetOp_AVHRR_only"] = float(jj.n_metop.sum() / jj.n_polar_all.sum())

# ---------------- 2. Antecipacao em horas: leave-one-source-out vs referencia com sobreposicao ----------------
# Eventos de inicio: primeiro dia local com foco polar apos >=3 dias seguidos sem foco polar (warm-up junho).
ev_rows = []
for st, gdf in panel.groupby("state"):
    pass
# Vetorizado por municipio
p_sorted = panel.sort_values(["mun_id", "date"]).copy()
g = p_sorted.groupby("mun_id", sort=False)
no_fire_prev = (g.n_polar_all.shift(1) == 0) & (g.n_polar_all.shift(2) == 0) & (g.n_polar_all.shift(3) == 0)
events = p_sorted[(p_sorted.n_polar_all > 0) & no_fire_prev & (p_sorted.date.dt.month >= 7) & (p_sorted.date.dt.month < 12)].copy()
events = events[events.date.dt.day <= 29] if False else events  # manter ate 30 dez? usar <=29 dez para consistencia
events = events[~((events.date.dt.month == 12) & (events.date.dt.day > 29))].copy()

# Para eventos, obter primeira deteccao por fonte a partir dos pontos com timestamp local
# Fontes: VIIRS S-NPP FIRMS nom/high, MODIS FIRMS nom/high, INPE NPP-375, INPE MODIS, NOAA-20, METOP, GOES-16
src_frames = []
def mk_src(df, label, ts_col="ts_loc"):
    if df.empty:
        return pd.DataFrame(columns=["mun_id", "date", "source", "t_first"])
    t = df.groupby(["mun_id", "date"])[ts_col].min().reset_index().rename(columns={ts_col: "t_first"})
    t["source"] = label
    return t

src_frames.append(mk_src(firms[(firms.sensor == "VIIRS") & (firms.type == 0) & firms.conf_class.isin(["nominal", "high"])], "FIRMS VIIRS S-NPP (preditor)"))
src_frames.append(mk_src(firms[(firms.sensor == "MODIS") & (firms.type == 0) & firms.conf_class.isin(["nominal", "high"])], "FIRMS MODIS (preditor)"))
src_frames.append(mk_src(inpe[inpe.satelite == "NPP-375"], "INPE NPP-375 (sobreposto)"))
src_frames.append(mk_src(inpe[inpe.satelite.isin({"AQUA_M-T", "AQUA_M-M", "TERRA_M-T", "TERRA_M-M"})], "INPE MODIS (sobreposto)"))
src_frames.append(mk_src(inpe[inpe.satelite == "NOAA-20"], "INPE NOAA-20 (nao sobreposto no FIRMS)"))
src_frames.append(mk_src(inpe[inpe.satelite.isin({"METOP-B", "METOP-C"})], "INPE MetOp AVHRR (nao sobreposto)"))
src_frames.append(mk_src(inpe[inpe.satelite == "GOES-16"], "INPE GOES-16 ABI (geoestacionario independente)"))
firsts = pd.concat(src_frames, ignore_index=True)

# Primeira deteccao da referencia polar completa (COM sobreposicao) e do complemento (SEM a propria fonte)
ref_all_first = inpe[inpe.satelite.isin(POLAR)].groupby(["mun_id", "date"]).ts_loc.min().rename("t_ref_with_overlap")
ev2 = events[["mun_id", "state", "year", "date"]].merge(ref_all_first, on=["mun_id", "date"], how="left")
ev2 = ev2.merge(firsts, on=["mun_id", "date"], how="inner")
# t_first_other: primeira deteccao polar de satelite diferente da fonte avaliada
# mapear fonte -> satelites INPE correspondentes
src_sat_map = {
    "FIRMS VIIRS S-NPP (preditor)": {"NPP-375"},
    "FIRMS MODIS (preditor)": {"AQUA_M-T", "AQUA_M-M", "TERRA_M-T", "TERRA_M-M"},
    "INPE NPP-375 (sobreposto)": {"NPP-375"},
    "INPE MODIS (sobreposto)": {"AQUA_M-T", "AQUA_M-M", "TERRA_M-T", "TERRA_M-M"},
    "INPE NOAA-20 (nao sobreposto no FIRMS)": {"NOAA-20"},
    "INPE MetOp AVHRR (nao sobreposto)": {"METOP-B", "METOP-C"},
    "INPE GOES-16 ABI (geoestacionario independente)": set(),  # GOES nao faz parte da referencia polar
}
ev_keys = ev2[["mun_id", "date", "source", "t_first"]].drop_duplicates()
other_first_list = []
for src, sats in src_sat_map.items():
    sub_ev = ev_keys[ev_keys.source == src][["mun_id", "date", "t_first"]].copy()
    pool = inpe[inpe.satelite.isin(POLAR - sats)]  # SEM os satelites da fonte avaliada
    oth = pool.groupby(["mun_id", "date"]).ts_loc.min().rename("t_ref_no_overlap")
    sub_ev = sub_ev.merge(oth, on=["mun_id", "date"], how="left")
    sub_ev["source"] = src
    other_first_list.append(sub_ev)
ev_all = ev2.merge(pd.concat(other_first_list, ignore_index=True), on=["mun_id", "date", "source", "t_first"], how="left")
ev_all["hour_first_src_local"] = ev_all.t_first.dt.hour + ev_all.t_first.dt.minute / 60.0
ev_all["lead_vs_with_overlap_h"] = (ev_all.t_ref_with_overlap - ev_all.t_first).dt.total_seconds() / 3600.0
ev_all["lead_vs_no_overlap_h"] = (ev_all.t_ref_no_overlap - ev_all.t_first).dt.total_seconds() / 3600.0
ev_all["detected_no_overlap_same_day"] = ev_all.t_ref_no_overlap.notna()

# Para cada fonte, denominador comum = todos os eventos de inicio municipal (se a fonte nao detectou no dia d, fica sem hora, mas reportamos det_share no universo de eventos)
n_events_total = len(events)
lead_rows = []
for src in src_sat_map:
    s = ev_all[ev_all.source == src]
    det_frac = len(s) / n_events_total
    lw = s.lead_vs_with_overlap_h.values
    ln = s.lead_vs_no_overlap_h.values
    ln_valid = ln[~np.isnan(ln)]
    # antecipacao antes da 1a deteccao de referencia: fracao com lead > 0 (strictly earlier)
    frac_earlier_with = float(np.mean(lw > 1/60)) if len(lw) else None  # >1 min antes
    frac_earlier_no = float(np.mean(ln_valid > 1/60)) if len(ln_valid) else None
    # antecipacao em horas mediana e IQR
    def q(x):
        return [float(np.percentile(x, q_)) for q_ in (25, 50, 75)] if len(x) else [None, None, None]
    # lead medio ponderado em TODOS os eventos de inicio (eventos onde fonte detecta, fracao acima ja mostra cobertura)
    # bootstrap por evento (resample municipios) para mediana de lead sem sobreposicao
    rng = np.random.default_rng(123)
    medians = []
    if len(ln_valid) >= 20:
        muns = s.dropna(subset=["lead_vs_no_overlap_h"]).mun_id.values
        vals = ln_valid
        uniq_m = np.unique(muns)
        by_m = {m: vals[muns == m] for m in uniq_m}
        for _ in range(1000):
            ms = rng.choice(uniq_m, size=len(uniq_m), replace=True)
            arr = np.concatenate([by_m[m] for m in ms])
            medians.append(np.median(arr))
        ci = [float(np.percentile(medians, 2.5)), float(np.percentile(medians, 97.5))]
    else:
        ci = [None, None]
    lead_rows.append({
        "source": src,
        "events_total": n_events_total,
        "events_detected_by_source_same_day": int(len(s)),
        "det_share_same_day": det_frac,
        "hour_first_median_local": q(s.hour_first_src_local)[1] if len(s) else None,
        "hour_first_iqr_local": q(s.hour_first_src_local) if len(s) else None,
        "lead_with_overlap_h_iqr_median_p25_p75": q(lw),
        "frac_earlier_than_ref_by_1min_with_overlap": frac_earlier_with,
        "lead_no_overlap_available_frac_of_events": float(len(ln_valid) / n_events_total),
        "lead_no_overlap_h_p25_median_p75": q(ln_valid),
        "lead_no_overlap_median_ci95_mun_boot": ci,
        "frac_earlier_than_other_sats_by_1min_given_both_detect": frac_earlier_no,
    })
lead_df = pd.DataFrame(lead_rows)
lead_df.to_csv(OUT / "antecipacao_por_fonte_com_sem_sobreposicao.csv", index=False)
print("LEAD:\n", lead_df[["source", "det_share_same_day", "lead_with_overlap_h_iqr_median_p25_p75", "lead_no_overlap_h_p25_median_p75", "frac_earlier_than_other_sats_by_1min_given_both_detect"]].to_string(), flush=True)

# Antecipacao diaria next-day (alerta emitido apos dados do dia t ate a 1a deteccao em t+1)
nd_rows = []
for ref_name, col in [("INPE polar completo (com sobreposicao)", "n_polar_all"), ("Sem plataformas FIRMS (NOAA-20+MetOp)", "n_no_firms_plat")]:
    # eventos-positivo em t+1
    s_next_first = inpe[inpe.satelite.isin(POLAR if col == "n_polar_all" else NO_FIRMS_PLATFORM)].groupby(["mun_id", "date"]).ts_loc.min()
    sub = panel[panel.date.dt.month >= 7].copy()
    sub = sub[~((sub.date.dt.month == 12) & (sub.date.dt.day > 28))].copy()
    sub["t1_date"] = sub.date + pd.Timedelta(days=1)
    tf = s_next_first.rename("t1_first").reset_index().rename(columns={"date": "t1_date"})
    sub = sub.merge(tf, on=["mun_id", "t1_date"], how="left")
    has_y = sub[col].shift(-1).values if False else None
    # alvo binario em t+1 correto via groupby shift
    sub = sub.sort_values(["mun_id", "date"])
    sub["y_next"] = sub.groupby("mun_id")[col].shift(-1).fillna(0) > 0
    pos = sub[sub.y_next & sub.t1_first.notna()].copy()
    # horas desde alerta 23:59:59 local do dia t ate 1a deteccao em t+1
    end_t = pos.date + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)  # 23:59:59 local de t
    lead_h = (pos.t1_first - end_t).dt.total_seconds() / 3600.0
    nd_rows.append({
        "reference": ref_name,
        "positive_mun_days_t1": int(sub.y_next.sum()),
        "n_pos_with_time": int(len(pos)),
        "lead_from_end_of_day_t_h_p25_median_p75": [float(x) for x in np.percentile(lead_h.values, [25, 50, 75])],
        "share_first_detection_before_12_local": float(np.mean((pos.t1_first.dt.hour + pos.t1_first.dt.minute/60.0) < 12)),
        "share_first_detection_before_15_local": float(np.mean((pos.t1_first.dt.hour + pos.t1_first.dt.minute/60.0) < 15)),
    })
nd_df = pd.DataFrame(nd_rows)
nd_df.to_csv(OUT / "antecipacao_alerta_nextday_ate_primeira_deteccao.csv", index=False)

# ---------------- 3. Falsos alertas com e sem sobreposicao de sensores (t -> t+1) ----------------
# bootstrap por blocos de 7 dias (dentro de state-year)
p_sorted = panel.sort_values(["mun_id", "date"]).copy()
g = p_sorted.groupby("mun_id", sort=False)
for c in ["n_polar_all", "n_no_firms_plat", "n_npp", "n_goes"]:
    p_sorted[c + "_t1"] = g[c].shift(-1)
p_sorted = p_sorted[(p_sorted.date.dt.month >= 7) & ((p_sorted.date.dt.month < 12) | (p_sorted.date.dt.day <= 28))].copy()
# excluir linhas sem alvo t+1 no fim da serie (31 dez ja excluido)
p_sorted["block_id"] = p_sorted.state + "_" + p_sorted.year.astype(str) + "_" + ((p_sorted.date - pd.to_datetime(p_sorted.year.astype(str) + "-07-01")).dt.days // 7).astype(str)

rules = {
    "Persistencia FIRMS VIIRS S-NPP (preditor principal)": p_sorted.n_firms_viirs_nh > 0,
    "Persistencia FIRMS VIIRS+MODIS (baseline do paper)": p_sorted.n_firms_all_nh > 0,
    "Persistencia INPE polar dia t (baseline do paper)": p_sorted.n_polar_all > 0,
}
targets = {
    "Ref COM sobreposicao: polar completo": p_sorted.n_polar_all_t1 > 0,
    "Ref SEM plataformas FIRMS (NOAA-20+MetOp)": p_sorted.n_no_firms_plat_t1 > 0,
    "Ref SEM VIIRS S-NPP (polar exceto NPP-375)": (p_sorted.n_polar_all_t1 - (p_sorted.groupby(["mun_id", "date"]).n_npp.shift(-1).fillna(0))) > 0 if False else None,
}
# calcular n_npp_t1 corretamente
p_sorted["n_npp_t1"] = p_sorted.groupby("mun_id", sort=False)["n_npp"].shift(-1)
targets["Ref SEM VIIRS S-NPP (polar exceto NPP-375)"] = (p_sorted.n_polar_all_t1 - p_sorted.n_npp_t1) > 0
targets.pop(None, None)

blocks = p_sorted.block_id.unique()
block_index = {b: np.flatnonzero(p_sorted.block_id.values == b) for b in blocks}
# pre-index rows per state to keep state stratification
states = sorted(p_sorted.state.unique())

def metric_vec(y, pred):
    tp = int(np.sum(y & pred)); fp = int(np.sum(~y & pred)); fn = int(np.sum(y & ~pred))
    prec = tp / (tp + fp) if (tp + fp) else np.nan
    rec = tp / (tp + fn) if (tp + fn) else np.nan
    ndays = p_sorted.date.nunique()
    return prec, rec, fp / ndays, tp, fp, fn

rng = np.random.default_rng(42)
fa_rows = []
for rname, rmask in rules.items():
    pred_all = rmask.values
    for tname, ymask in targets.items():
        y_all = ymask.values
        rows_out = {}
        for st in states:
            m = (p_sorted.state.values == st)
            prec, rec, fpday, tp, fp, fn = metric_vec(y_all[m], pred_all[m])
            # bootstrap blocos de 7 dias dentro do estado
            b_in_st = [b for b in blocks if b.startswith(st + "_")]
            dvals = np.zeros((2000, 3))
            state_days = p_sorted[p_sorted.state == st].date.nunique()
            # pre-extract per block TP, FP, FN for speed
            st_mask = m
            block_stats = []
            for b in b_in_st:
                idx = block_index[b]
                idx = idx[idx < len(y_all)]  # all idx valid
                # restrict idx to state (already true by block name)
                yb, pb = y_all[idx], pred_all[idx]
                block_stats.append((np.sum(yb & pb), np.sum(~yb & pb), np.sum(yb & ~pb)))
            bs = np.array(block_stats, dtype=float)
            for i in range(2000):
                draw = rng.integers(0, len(bs), size=len(bs))
                s = bs[draw].sum(axis=0)
                dvals[i, 0] = s[0] / (s[0] + s[1]) if (s[0] + s[1]) else np.nan
                dvals[i, 1] = s[0] / (s[0] + s[2]) if (s[0] + s[2]) else np.nan
                dvals[i, 2] = s[1] / state_days
            ci_p = np.nanpercentile(dvals[:, 0], [2.5, 97.5]).tolist()
            ci_r = np.nanpercentile(dvals[:, 1], [2.5, 97.5]).tolist()
            ci_fp = np.nanpercentile(dvals[:, 2], [2.5, 97.5]).tolist()
            fa_rows.append({
                "rule": rname, "target_reference": tname, "state": st,
                "n_test_mun_days": int(m.sum()), "positives_t1": int(y_all[m].sum()),
                "alerts": int((pred_all[m]).sum()),
                "precision": prec, "precision_ci95": ci_p,
                "recall": rec, "recall_ci95": ci_r,
                "false_alarms_per_day": fpday, "false_alarms_per_day_ci95": ci_fp,
                "tp": tp, "fp": fp, "fn": fn,
            })
fa_df = pd.DataFrame(fa_rows)
fa_df.to_csv(OUT / "falsos_alertas_com_sem_sobreposicao.csv", index=False)

# ---------------- 4. Alerta intradiario independente: GOES-16 antes das 12:00 local ----------------
# Hora local = UTC-3. Alerta GOES matinal (antes 12:00 local) no dia d, avaliado contra focos polares no restante do dia d (apos 12:00 local) e no dia d inteiro (polar, sem GOES -> sem sobreposicao de sensor).
goes = inpe[inpe.satelite.isin({"GOES-16", "GOES-19"})].copy()
goes_h = goes.ts_loc.dt.hour + goes.ts_loc.dt.minute / 60.0
goes_am = goes[goes_h < 12.0].groupby(["mun_id", "date"]).ts_loc.min().rename("t_goes_first_am")
polar_pts = inpe[inpe.satelite.isin(POLAR)].copy()
polar_h = polar_pts.ts_loc.dt.hour + polar_pts.ts_loc.dt.minute / 60.0
polar_pm = polar_pts[polar_h >= 12.0].groupby(["mun_id", "date"]).ts_loc.min().rename("t_polar_first_pm")
polar_day = polar_pts.groupby(["mun_id", "date"]).size().rename("n_polar_day")

intra_base = panel[(panel.date.dt.month >= 7) & (panel.date.dt.month < 12) | ((panel.date.dt.month == 12) & (panel.date.dt.day <= 29))][["mun_id", "state", "year", "date"]].copy()
# corrigir filtro booleano com parenteses
intra_base = panel[((panel.date.dt.month >= 7) & (panel.date.dt.month < 12)) | ((panel.date.dt.month == 12) & (panel.date.dt.day <= 29))][["mun_id", "state", "year", "date"]].copy()
intra_base = intra_base.merge(goes_am, on=["mun_id", "date"], how="left").merge(polar_pm, on=["mun_id", "date"], how="left").merge(polar_day, on=["mun_id", "date"], how="left").fillna({"n_polar_day": 0})
ia = intra_base[intra_base.t_goes_first_am.notna()].copy()
ia["alert_before_12"] = True
ia["has_polar_same_day"] = ia.n_polar_day > 0
ia["has_polar_after_12"] = ia.t_polar_first_pm.notna()
ia["lead_goes_to_polar_pm_h"] = (ia.t_polar_first_pm - ia.t_goes_first_am).dt.total_seconds() / 3600.0
intra_rows = []
for st in ["ALL", "CE", "PI", "MA"]:
    sub = ia if st == "ALL" else ia[ia.state == st]
    both = sub.dropna(subset=["lead_goes_to_polar_pm_h"])
    lead_pm = both.lead_goes_to_polar_pm_h.values
    # lead negativo = polar antes do GOES? nao: polar_pm so inclui >=12h; se GOES antes de 12h, lead sempre >0 (podendo ser ~0 se 11:59 vs 12:00)
    intra_rows.append({
        "state": st,
        "goes_alerts_before_12_local": int(len(sub)),
        "false_alarm_rate_vs_polar_same_day": float(1 - sub.has_polar_same_day.mean()) if len(sub) else None,
        "false_alarm_rate_vs_polar_after_12": float(1 - sub.has_polar_after_12.mean()) if len(sub) else None,
        "share_alerts_with_polar_confirmation_after_12": float(sub.has_polar_after_12.mean()) if len(sub) else None,
        "lead_goes_to_first_polar_after12_h_p25_median_p75_given_polar_pm": [float(x) for x in np.percentile(lead_pm, [25, 50, 75])] if len(lead_pm) else None,
        "lead_goes_to_first_polar_after12_mean_h_given_polar_pm": float(lead_pm.mean()) if len(lead_pm) else None,
        "median_goes_first_hour_local": float(np.median(sub.t_goes_first_am.dt.hour + sub.t_goes_first_am.dt.minute / 60.0)) if len(sub) else None,
    })
intra_df = pd.DataFrame(intra_rows)
intra_df.to_csv(OUT / "alerta_intradiario_GOES_sem_sobreposicao.csv", index=False)

summary = {
    "n_municipalities": int(mun.mun_id.nunique()),
    "composition_target": comp,
    "physical_overlap": overlap_rows,
    "n_onset_events_jul_dec_1_29dec": n_events_total,
    "lead_by_source": lead_rows,
    "nextday_lead_from_alert": nd_rows,
    "intraday_goes": intra_rows,
    "notes": [
        "Datas locais UTC-3 como no manuscrito; timestamps originais UTC convertidos para local apenas na atribuicao do dia e hora local.",
        "FIRMS preditor do manuscrito usa VIIRS S-NPP e MODIS C6.1; referencia INPE polar harmonizado inclui NPP-375, NOAA-20, MetOp-B/C e MODIS Terra/Aqua.",
        "Compartilhamento de plataforma/instrumento nao significa algoritmo de deteccao identico: FIRMS C6.1/VNP14IMG e INPE processam com algoritmos proprios.",
        "Deteccao de foco por satelite NAO e incendio confirmado em campo; antecipacao horaria e entre passagens/plataformas, nao previsao causal independente de ignicao.",
    ],
}
(OUT / "resumo_sensores_gemeo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
print("DONE GEMEO SENSOR TEST")
