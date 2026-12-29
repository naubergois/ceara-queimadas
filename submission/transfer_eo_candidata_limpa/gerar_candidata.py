#!/usr/bin/env python3
r"""Gera candidata factual limpa do Transfer EO (card #1053) a partir de arquivos do proprio git.

Fontes relativas a pasta pai submission/:
- ../pacote_kimi_sincronizado_28dez/candidata_pendente_aprovacao.tex
- ../pacote_kimi_sincronizado_28dez/cotas_multiano_todas_as_cotas.csv
- ../pacote_kimi_sincronizado_28dez/cotas_2025_replicacao_e_local.csv
- ../pacote_kimi_sincronizado_28dez/resumo_cotas_transfer_eo.json
- ../../figures/table-macros.tex, 2 PNGs e ../refs-ems.bib (copiados para pasta autocontida)

Regras aplicadas:
- Zero mencoes afirmando que JAG-D-26-04609 esta sob revisao na JAG (rejeitado 09/11; RSASE-D-26-03848 em 10/11).
- Nenhuma declaracao de aprovacao de coautores nao comprovada: colchetes explicitos mantidos.
- Resultados multi-ano contra MODELO LOCAL e cotas 5/15 e 8/15 como orcamento de fiscalizacao no texto e na carta.
- Template de declaracao non-overlap incluso.
- 11 paragrafos \paragraph{} removidos e convertidos em prosa continua (mesma preferencia do Alexandre Lobo no Sono).
- Compila com tectonic e verifica 0 citacoes/referencias indefinidas (log + pypdf).
"""
from __future__ import annotations

import ast
import os
import json
import re
import shutil
import subprocess
from pathlib import Path

import pandas as pd
from pypdf import PdfReader

HERE = Path(__file__).resolve().parent
SUB = HERE.parent
PKG = SUB / 'pacote_kimi_sincronizado_28dez'
REPO = HERE.parent.parent
TECTONIC = Path.home() / '.local/bin/tectonic'


def ci_latex(s: str) -> str:
    lo, hi = ast.literal_eval(s)
    return f"${lo*100:+.2f}$; ${hi*100:+.2f}$~pp"


def d_latex(v: float) -> str:
    return f"${v*100:+.2f}$~pp"


def cell_diff_ci(v: float, ci: str) -> str:
    lo, hi = ast.literal_eval(ci)
    return f"${v*100:+.2f}\\,[{lo*100:+.2f},{hi*100:+.2f}]$"


def get_one(df: pd.DataFrame, **kw) -> pd.Series:
    m = pd.Series(True, index=df.index)
    for k, v in kw.items():
        m &= (df[k] == v)
    sub = df[m]
    assert len(sub) == 1, f'Esperado 1 linha para {kw}, veio {len(sub)}'
    return sub.iloc[0]


def fmt_num(v: float, nd=2) -> str:
    return f"{v*100:.{nd}f}"


def main():
    # 1. Copiar assets autocontidos (bib completo do pacote externo que compilou com 0 refs indefinidas)
    os.makedirs(HERE / 'figures', exist_ok=True)
    shutil.copy2(REPO / 'figures/table-macros.tex', HERE / 'figures/table-macros.tex')
    for png in ('transfer-eo-study-area.png', 'transfer-eo-workload-fp.png'):
        shutil.copy2(REPO / 'figures' / png, HERE / 'figures' / png)
    bib_completo = Path('/Volumes/NAUBER/pesquisas-borda/gemeo-transfer-eo-pacote/transfer_eo/pacote_sincronizado/submission/refs-ems.bib')
    shutil.copy2(bib_completo, HERE / 'refs-ems.bib')

    dfm = pd.read_csv(PKG / 'cotas_multiano_todas_as_cotas.csv')
    d25 = pd.read_csv(PKG / 'cotas_2025_replicacao_e_local.csv')
    rj = json.loads((PKG / 'resumo_cotas_transfer_eo.json').read_text())

    m58 = dfm[dfm.m.isin([5, 8])].copy()
    los = [ast.literal_eval(s)[0] for s in m58['model_minus_local_ci95']]
    m58 = m58.assign(lo=los)
    n_strict = int((m58.lo > 1e-9).sum())
    n_touch = int(((m58.lo >= -1e-9) & (m58.lo <= 1e-9)).sum())
    assert (n_strict, n_touch, len(m58)) == (2, 2, 60), (n_strict, n_touch, len(m58))

    DRO = 'inpe_lags_drought_cerrado'
    NOD = 'lags_cerrado_no_drought'
    # Linhas chave extraidas por selector exato
    r_pi24 = get_one(dfm, protocol='forward', train_years='2023', test_year=2024, target='PI', m=8, feature_set=DRO)
    r_pi25 = get_one(dfm, protocol='forward', train_years='2023+2024', test_year=2025, target='PI', m=8, feature_set=DRO)
    r_pil23 = get_one(dfm, protocol='loso', test_year=2023, target='PI', m=8, feature_set=DRO)
    r_pil24 = get_one(dfm, protocol='loso', test_year=2024, target='PI', m=8, feature_set=DRO)
    r_pinod25 = get_one(dfm, protocol='forward', train_years='2023+2024', test_year=2025, target='PI', m=8, feature_set=NOD)
    r_ma24 = get_one(dfm, protocol='forward', train_years='2023', test_year=2024, target='MA', m=5, feature_set=DRO)
    r_ma25 = get_one(dfm, protocol='forward', train_years='2023+2024', test_year=2025, target='MA', m=5, feature_set=DRO)
    r_tonod25 = get_one(dfm, protocol='forward', train_years='2023+2024', test_year=2025, target='TO', m=8, feature_set=NOD)
    w_pi8 = get_one(d25, target='PI', m=8)

    # --- Tabela 1: janela de 37 dias de 2025 (m=5 e 8) com modelo local ---
    t1_rows = []
    for st in ('MA', 'PI', 'TO'):
        for m in (5, 8):
            r = get_one(d25, target=st, m=m)
            t1_rows.append(
                f"{st} & {m}/15 & {fmt_num(r.P_model)}\\% & {fmt_num(r.P_lag)}\\% & {fmt_num(r.P_local)}\\% & "
                f"{cell_diff_ci(r.model_minus_lag, r.model_minus_lag_ci95)} & "
                f"{cell_diff_ci(r.model_minus_local, r.model_minus_local_ci95)} \\\\"
            )
    tab1 = (
        "\\begin{resulttable}{Replicated 37-day 2025 test window against yesterday's count (lag) and a target-state local model. The last two columns give Cear\\'a minus baseline in percentage points with 95\\% day-block bootstrap intervals in brackets.}{tab:repro-local-2025}\n"
        "\\begin{tabular}{@{}lcccccc@{}}\n\\toprule\n"
        "\\textbf{State} & \\textbf{Quota} & \\textbf{CE} & \\textbf{Yesterday} & \\textbf{Local} & \\textbf{CE $-$ Yesterday} & \\textbf{CE $-$ Local} \\\\\n\\midrule\n"
        + '\n'.join(t1_rows) + "\n\\bottomrule\n\\end{tabular}\n\\end{resulttable}\n"
    )

    # --- Tabela 2: contrastes multi-ano selecionados ---
    sel = [
        ('Forward 2023$\\to$24', r_pi24, 'drought'),
        ('Forward 23+24$\\to$25', r_pi25, 'drought'),
        ('LOSO held 2023', r_pil23, 'drought'),
        ('LOSO held 2024', r_pil24, 'drought'),
        ('Forward 23+24$\\to$25', r_pinod25, 'no drought'),
        ('Forward 2023$\\to$24', r_ma24, 'drought'),
        ('Forward 23+24$\\to$25', r_ma25, 'drought'),
        ('Forward 23+24$\\to$25', r_tonod25, 'no drought'),
    ]
    t2_rows = []
    for label, r, fset in sel:
        t2_rows.append(
            f"{label} & {r.target} & {int(r.m)}/15 & {fset} & "
            f"{cell_diff_ci(r.model_minus_lag, r.model_minus_lag_ci95)} & "
            f"{cell_diff_ci(r.model_minus_local, r.model_minus_local_ci95)} \\\\"
        )
    tab2 = (
        "\\begin{resulttable}{Multi-year forward and leave-one-state-out (LOSO) contrasts of the frozen Cear\\'a model against yesterday's count and a target-state local model at equal daily quotas. Last two columns give Cear\\'a minus baseline in percentage points with 95\\% intervals in brackets.}{tab:multiyear-local}\n"
        "\\begin{tabular}{@{}llllcc@{}}\n\\toprule\n"
        "\\textbf{Protocol} & \\textbf{State} & \\textbf{Quota} & \\textbf{Features} & \\textbf{CE $-$ yesterday [IC95]} & \\textbf{CE $-$ local [IC95]} \\\\\n\\midrule\n"
        + '\n'.join(t2_rows) + "\n\\bottomrule\n\\end{tabular}\n\\end{resulttable}\n"
    )

    # --- Base manuscript ---
    tex = (PKG / 'candidata_pendente_aprovacao.tex').read_text()
    doc_pos = tex.index('\\documentclass')
    header_comment = (
        "% CANDIDATA FACTUAL LIMPA (card #1053, 29/12/2026) --- gerada por gerar_candidata.py.\n"
        "% Cronologia do artigo irmao corrigida; aprovacao de coautores marcada em colchetes;\n"
        "% resultados multi-ano contra modelo local e justificativa de cotas como orcamento incluidos;\n"
        "% subtitulos inline removidos em prosa continua. NAO SUBMETIDO.\n"
    )
    tex = header_comment + tex[doc_pos:]
    tex = tex.replace('\\bibliography{submission/refs-ems}', '\\bibliography{refs-ems}')
    assert '\\paragraph{' in tex

    # Remove 11 paragrafos restantes (contagem exata)
    par_matches = re.findall(r'\\paragraph\{([^}]+)\}', tex)
    assert len(par_matches) == 11, f'Esperado 11 paragrafos, veio {len(par_matches)}: {par_matches}'
    tex = re.sub(r'\\paragraph\{[^}]+\}[ \t]*', '', tex)

    # Atualizar contribuicao (1) no bloco de 4 contribuicoes
    old_contrib = (
        "This study makes four contributions: (1)~a morning inspection quota against yesterday's count: significant paired gain on Piau\\'{i} at 8 of 15 ($p{=}0.008$), point estimate only at 5 of 15 ($p{=}0.18$), not on Maranh\\~{a}o;\n"
        "(2)~$\\tau^*$ as a queue-size lever that ties the fire-count rule at equal alert count;\n"
        "(3)~an explicit statement that YES is next-day INPE hotspot points, because no incident register and no daily burned-area layer were available;\n"
        "(4)~MapBiomas annual and monthly correlations as a product check only ($\\rho{=}0.93$ / $0.84$); 2025 test municipality-months also track the CE$+\\tau^*$ alert rate in Maranh\\~{a}o and Piau\\'{i}, not in Tocantins."
    )
    new_contrib = (
        "This study makes four contributions: (1)~a morning inspection quota framed explicitly as an operational inspection budget (5~of~15 as a restricted queue and 8~of~15 as an intermediate queue, rather than universally optimal quotas), tested against yesterday's count and against a target-state local model trained on the same training years and lag features: on the 37-day 2025 window the Cear\\'a score beats yesterday's count at 8~of~15 in Piau\\'{i}, but across full reserved-year forward and leave-one-state-out tests the advantage over yesterday's count is not universal and the transferred model rarely beats the local model; (2)~$\\tau^*$ as a queue-size lever that ties the fire-count rule at equal alert count;\n"
        "(3)~an explicit statement that YES is next-day INPE hotspot points, because no incident register and no daily burned-area layer were available, with transfer losses reported per state, year, and quota; (4)~MapBiomas annual and monthly correlations as a product check only ($\\rho{=}0.93$ / $0.84$), not as validation of YES days."
    )
    assert old_contrib in tex, 'bloco de contribuicao nao encontrado'
    tex = tex.replace(old_contrib, new_contrib, 1)

    # Metodos: referencia de modelo local e justificativa de cotas antes de Implementation notes
    methods_block = (
        "\\noindent\\textbf{Target-state local reference model and multi-year protocols.} "
        "To separate transferable geographic structure from simple rule reuse, we additionally train a local XGBoost reference model directly on each target state (Maranh\\~{a}o, Piau\\'{i}, or Tocantins) using the same training years or target-year training slice and the same lag feature sets (with drought indicators and without drought indicators; features $LAG\\_KEEP$ without $f_t$) as the frozen Cear\\'a model. The local model is then evaluated on the exact same held-out municipality-days at the same fixed daily quota $m/15$. For full-season tests, we evaluate two forward chains (train 2023, test 2024; train 2023+2024, test 2025) and leave-one-state-year-out (LOSO) folds holding out test years 2023, 2024, and 2025 (training scopes 2024+2025, 2023+2025, and 2023+2024\\_held2025, respectively), comparing Cear\\'a minus yesterday and Cear\\'a minus local with 10{,}000 day-block bootstrap replications. Confidence intervals use paired day blocks so temporal autocorrelation within a test year is respected.\n\n"
        "\\noindent\\textbf{Why quotas of 5/15 and 8/15.} "
        "The quotas $5/15$ and $8/15$ are operational budget parameters of municipal inspection, not thresholds claimed to be universally optimal. They correspond to two realistic morning field-team constraints: a restricted inspection queue of 5 municipalities out of the 15 highest-risk municipalities (5/15, high coverage of effort per inspected site, conservative deployment) and an intermediate queue of 8 municipalities (8/15, wider territorial coverage at higher inspection load). We also report a shorter 3/15 queue as sensitivity. Framing quotas as budgets avoids selecting the quota at which the Cear\\'a model looks best and makes precision differences comparable across methods at equal inspection capacity.\n\n"
    )
    anchor_methods = '\\subsection{Implementation notes and data provenance}'
    assert anchor_methods in tex
    tex = tex.replace(anchor_methods, methods_block + anchor_methods, 1)

    # Resultados: nova subsecao multi-ano com tabelas calculadas
    dci = lambda r, campo, cicol: f"${float(r[campo])*100:+.2f}$~pp~$[{ast.literal_eval(r[cicol])[0]*100:+.2f}; {ast.literal_eval(r[cicol])[1]*100:+.2f}]$"
    pi24_d = dci(r_pi24, 'model_minus_lag', 'model_minus_lag_ci95')
    pi25_d = dci(r_pi25, 'model_minus_lag', 'model_minus_lag_ci95')
    pi25_loc = dci(r_pi25, 'model_minus_local', 'model_minus_local_ci95')
    pinod25_loc = dci(r_pinod25, 'model_minus_local', 'model_minus_local_ci95')
    tonod25_loc = dci(r_tonod25, 'model_minus_local', 'model_minus_local_ci95')
    ma24_d = dci(r_ma24, 'model_minus_lag', 'model_minus_lag_ci95')
    ma25_d = dci(r_ma25, 'model_minus_lag', 'model_minus_lag_ci95')
    max_diff = float(rj['reproduction_exp011_model_max_abs_diff'])
    p_2025 = float(w_pi8.mcnemar_p_model_vs_lag)

    results_block = (
        "\\subsection{Multi-year comparison against yesterday's count and a target-state local model}\n"
        "\\label{sec:multiyear-local}\n\n"
        f"Table~\\ref{{tab:repro-local-2025}} reports the replication of the 37-day 2025 test window with an explicit local-model baseline. Labels and lags were reproduced exactly (error 0.0); recomputed probabilities differed from the archived JSON by at most {max_diff:.3f} in absolute terms, consistent with tie-breaking changes between XGBoost versions (recomputed with XGBoost 3.5.0). In Piau\\'{{i}} at 8/15, the Cear\\'{{a}} score reached {fmt_num(w_pi8.P_model)}\\% against {fmt_num(w_pi8.P_lag)}\\% for yesterday's count and {fmt_num(w_pi8.P_local)}\\% for the local model (McNemar $p={p_2025:.4f}$ in this re-execution, versus $p=0.008$ in the archived run).\n\n"
        + tab1 + "\n"
        "When training years are expanded to full seasons and evaluated on whole reserved test years, the picture changes materially (Table~\\ref{tab:multiyear-local}). "
        f"For Piau\\'{{i}} at 8/15 with drought features, Cear\\'{{a}} minus yesterday's count is positive in forward 2025 ({pi25_d}) and in LOSO folds, but crosses zero in forward 2024 ({pi24_d}); with the feature set without drought indicators, neither forward 2024 nor forward 2025 excludes zero against yesterday's count. More importantly, against the target-state local model, Cear\\'{{a}} minus local crosses zero on all main full-season Piau\\'{{i}} rows with drought ({pi25_loc} in forward 2025) and loses significantly when drought features are removed in 2025 ({pinod25_loc}). "
        f"Across all {len(m58)} multi-year contrasts at quotas $5/15$ and $8/15$ (5 protocols $\\times$ 3 states $\\times$ 2 quotas $\\times$ 2 feature sets), the 95\\% interval of CE $-$ local lies strictly above zero in only {n_strict} contrasts (LOSO 2023 Piau\\'{{i}} at 5/15 with drought and LOSO 2024 Tocantins at 8/15 without drought), with {n_touch} further intervals whose lower bound touches exactly 0.00. In most settings, a local model trained on the target state's own data at the same training budget matches or exceeds the transferred Cear\\'{{a}} model.\n\n"
        + tab2 + "\n"
        "Transfer losses are also explicit. In Maranh\\~{a}o at 5/15 with drought features, the transferred score falls below yesterday's count on full reserved years (point estimates with 95\\% intervals: "
        f"{ma24_d} in forward 2024 and {ma25_d} in forward 2025, crossing zero) and below the local model point estimate. In Tocantins at 8/15 without drought in forward 2025, the transferred score falls below the local model by {tonod25_loc}. "
        "Thus, the quotable result is not general superiority of cross-state transfer: it is a bounded demonstration of when a frozen source model beats a naive yesterday's-count rule at fixed inspection capacity, and where local training or persistence is the better desk policy.\n\n"
    )
    anchor_disc = '\\section{Discussion}'
    assert anchor_disc in tex
    tex = tex.replace(anchor_disc, results_block + anchor_disc, 1)

    # Discussion: abertura contextualizando p=0.008 anterior
    disc_open = (
        "\nThe single-window significance result reported above ($p{=}0.008$ at 8 of 15 in Piau\\'{i} on the original 37-day split) must be read together with the multi-year local-model evaluation of Section~\\ref{sec:multiyear-local}: on whole reserved years, yesterday's count is a weaker baseline than a target-state local model, and the Cear\\'a score beats that local model in only a small minority of contrasts. Quotas $5/15$ and $8/15$ are therefore justified as inspection-capacity budgets, not as universal points of transfer superiority.\n\n"
    )
    anchor_subdisc = '\\subsection{What is novel for applied Earth observation}'
    assert anchor_subdisc in tex
    tex = tex.replace(anchor_subdisc, disc_open + anchor_subdisc, 1)

    # Conclusao coerente
    old_conc = (
        "A desk that inspects 8 of 15 municipalities on Piau\\'{i} can use the lag ranking: McNemar $p{=}0.008$ against yesterday's count. At 5 of 15 the point estimate is $+5.3$~pp and the paired test does not reject equality. Maranh\\~{a}o should keep yesterday's count. $\\tau^*$ only shortens the queue: at equal alert count it ties the fire-count rule. The target is next-day INPE hotspot points. MapBiomas correlations and the related Cear\\'{a} manuscript (RSASE-D-26-03848) does not validate those YES days. What transfers is the quota test against a local count rule, not a threshold copied from Cear\\'{a}."
    )
    new_conc = (
        "A desk that inspects a fixed quota of municipalities each morning can use a frozen Cear\\'{a} lag ranking in some settings, notably beating yesterday's hotspot count in Piau\\'{i} at 8 of 15 on the 2025 window (replicated McNemar $p{=}0.0148$; original $p{=}0.008$). That gain is not universal across full reserved years and does not generally survive comparison with a local target-state model trained on the same data budget: only 2 of 60 multi-year contrasts at quotas 5/15 and 8/15 have a 95\\% interval strictly above zero against the local model, and transfer losses occur in Maranh\\~{a}o at 5/15 and in Tocantins (and in Piau\\'{i} without drought features) against the local model. We therefore frame quotas 5/15 and 8/15 as operational inspection budgets---a restricted queue and an intermediate queue---rather than optimal quotas. $\\tau^*$ shortens the queue but ties the fire-count rule at equal alert count. The target remains next-day INPE hotspot points, not confirmed fire on the ground; MapBiomas correlations check hotspot totals and do not validate YES days."
    )
    assert old_conc in tex, 'conclusao antiga nao encontrada'
    tex = tex.replace(old_conc, new_conc, 1)

    # Originality: template non-overlap explicito e rotulado
    non_overlap_template = (
        "\n\n\\noindent\\textbf{[NON-OVERLAP DECLARATION TEMPLATE --- use only after confirming portal status of RSASE-D-26-03848 and after written approval of all five authors; replace brackets and adapt journal name]} \n"
        "``The authors disclose one related manuscript by overlapping authorship: \\emph{Open municipal wildfire monitoring in Cear\\'{a}: a retrospective INPE benchmark with persistence baselines} (originally JAG-D-26-04609, rejected by the \\emph{International Journal of Applied Earth Observation and Geoinformation} on 9 November 2026 and submitted to \\emph{Remote Sensing Applications: Society and Environment} on 10 November 2026 as RSASE-D-26-03848 [insert current status as of submission date]). The companion reports a retrospective benchmark of an INPE classifier against persistence baselines in Cear\\'{a}. The present manuscript addresses a distinct research question: morning inspection quotas (5/15 and 8/15 as operational budgets) of cross-state hotspot-alert scores versus yesterday's count and versus target-state local reference models across Maranh\\~{a}o, Piau\\'{i}, and Tocantins. The two manuscripts share no figures and no tables, use different primary outcome evaluations, and are not redundant submissions.''\n\n"
    )
    tex = tex.replace('\n\\section*{CRediT authorship contribution statement}', '\n' + non_overlap_template + '\n\\section*{CRediT authorship contribution statement}', 1)

    # Nota CRediT entre manuscrito e antigo author_statement
    credit_note = (
        "\n\\textbf{[Co-author CRediT confirmation note --- remove before submission]: this block reproduces the manuscript's own CRediT statement (lines of artigo-transferencia-eo-semi-arido-en.tex). The legacy file author\\_statement.tex listed a different role set for all five authors (e.g., Adriano without Supervision there vs Supervision here). The clean author\\_statement candidate now mirrors the manuscript block, but all five authors must confirm which role set they approve.]}\n"
    )
    tex = tex.replace('\\textbf{Nauber Gois:} Conceptualization, Methodology, Software, Validation,', credit_note + '\n\\textbf{Nauber Gois:} Conceptualization, Methodology, Software, Validation,', 1)

    assert 'is under review at the' not in tex.lower(), 'texto falso under review restante'
    assert not re.search(r'\\paragraph\{', tex), 'paragraph restante'

    man_tex_path = HERE / 'artigo-transferencia-eo-candidata-limpa.tex'
    man_tex_path.write_text(tex, encoding='utf-8')

    # --- Cover Letter limpa ---
    cl = r"""\documentclass[a4paper,12pt]{letter}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage[english]{babel}
\usepackage{hyperref}
\usepackage{geometry}
\geometry{margin=2.5cm}

\signature{Nauber Gois\\On behalf of the co-authors [pending written co-author confirmation]}
\address{Universidade de Fortaleza (UNIFOR)\\Fortaleza, Cear\'{a}, Brazil\\\texttt{naubergois@gmail.com}}

\begin{document}
\begin{letter}{Editor-in-Chief\\\textit{Remote Sensing Applications: Society and Environment [target journal pending co-author decision]}\\Elsevier}
\opening{Dear Editor-in-Chief,}

We submit for consideration a Research Article provisionally entitled:
\begin{quote}
\textbf{Next-Day Municipal Hotspot Alerts: Inspection Quotas versus Yesterday's Count under Cross-State Transfer}
\end{quote}
[target journal to be confirmed by co-authors: see non-overlap note below before sending to RSASE].

\medskip
\textbf{Inspection budget and scope.}\
Municipal civil-defense desks inspect a limited number of municipalities each morning. Quotas of 5 of 15 and 8 of 15 are \emph{operational inspection budgets}---a restricted queue and an intermediate queue of municipalities to visit---not universally optimal cutoffs. The target is next-day INPE hotspot points, not confirmed fire on the ground. $\tau^*$ is treated as a queue-size lever, not as a better detector.

\medskip
\textbf{Contribution and honest bounds.}\
On the 37-day 2025 test window, the frozen Cear\'{a} score at 8 of 15 in Piau\'{i} beat yesterday's count (53.72\% vs 48.65\%; replicated paired McNemar $p=0.0148$, original archived $p=0.008$). However, our multi-year forward and leave-one-state-out evaluation, which adds a \emph{target-state local model} trained on the same training years/slices and lag features, shows that this advantage is neither universal nor exclusive to cross-state transfer. At quotas 5/15 and 8/15, only 2 of 60 multi-year contrasts against the local model have a 95\% day-block bootstrap interval strictly above zero (two more touch 0.00). In Piau\'{i} at 8/15, Cear\'{a} minus yesterday's count is +1.87 points [0.63; 3.19] in forward 2025 with drought but +0.98 points [$-$0.21; 2.16] in forward 2024 (crossing zero). Against the local model, Cear\'{a} loses significantly in Piau\'{i} at 8/15 without drought ($-$1.04 points [$-$1.88; $-$0.21]) and in Tocantins at 8/15 without drought in 2025 ($-$0.69 points [$-$1.32; $-$0.07]), while Maranh\~{a}o at 5/15 falls slightly below yesterday's count on full reserved years ($-$0.89 and $-$0.90 point point estimates). We report these gains and losses together: transfer works in limited regimes against a weak lag rule, and does not generally replace local models. $\tau^*$ shortens the queue and ties the fire-count rule at equal alert count. MapBiomas correlations check hotspot totals and do not validate YES days.

\medskip
\textbf{Declarations and related manuscript (non-overlap).}\
\textbf{[CANDIDATE DRAFT --- DO NOT SEND BEFORE REPLACING BRACKETED ITEMS.]} This manuscript is original and has not been published previously. A related manuscript by overlapping authors is \emph{Open municipal wildfire monitoring in Cear\'{a}: a retrospective INPE benchmark with persistence baselines}, originally JAG-D-26-04609 (rejected by JAG on 9 November 2026) and submitted by transfer to \textit{Remote Sensing Applications: Society and Environment} on 10 November 2026 as RSASE-D-26-03848. [Confirm current portal status of RSASE-D-26-03848 in Editorial Manager before submission: last documented status in our files is ``Submitted to Journal'' on 10 November 2026.] The companion evaluates a retrospective INPE benchmark against persistence baselines in Cear\'{a}; the present manuscript evaluates cross-state morning inspection quotas against yesterday's count and target-state local models in Maranh\~{a}o, Piau\'{i}, and Tocantins. The two manuscripts share no figures and no tables. [If both remain aimed at RSASE while RSASE-D-26-03848 is active, keep this explicit disclosure to the editor and do not assert single-journal exclusivity; otherwise adjust the target journal name above.]

[Insert the sentence ``All five authors approved this version and agree with submission'' ONLY after written confirmation from all five co-authors for this exact PDF version.] We declare no competing interests. The study uses publicly available satellite and meteorological products; no human subjects were involved.

\closing{Sincerely,}
\end{letter}
\end{document}
"""
    (HERE / 'cover_letter_transfer_eo_candidata_limpa.tex').write_text(cl, encoding='utf-8')

    # --- Author Statement limpo com CRediT do manuscrito e aviso de divergencia ---
    ast_tex = r"""\documentclass[11pt]{article}
\usepackage[margin=2.5cm]{geometry}
\usepackage{parskip}
\begin{document}
\noindent\textbf{Author Statement --- CRediT Authorship Contribution Statement (CANDIDATE --- PENDING AUTHOR CONFIRMATION)}

\vspace{0.5em}
\noindent Manuscript: \textit{Next-Day Municipal Hotspot Alerts: Inspection Quotas versus Yesterday's Count under Cross-State Transfer}

\vspace{1em}
\noindent\textbf{Nauber Gois:} Conceptualization, Methodology, Software, Validation, Writing --- original draft.

\noindent\textbf{Alexandre Lobo:} Methodology, Writing --- review \& editing.

\noindent\textbf{Vladia Celia Monteiro Pinheiro:} Supervision, Writing --- review \& editing.

\noindent\textbf{Daniel Valente de Macedo:} Validation, Writing --- review \& editing.

\noindent\textbf{Adriano Bessa Albuquerque:} Supervision, Writing --- review \& editing.

\vspace{0.5em}
\noindent\textbf{[CRediT discrepancy note to resolve before submission:]} These roles mirror the manuscript \texttt{.tex} CRediT block. The legacy \texttt{author\_statement.tex} assigned different roles to all five authors (including Conceptualization for four authors and removing Supervision from Adriano Bessa Albuquerque). Each author must confirm the roles they approve in writing.

\vspace{1em}
\noindent This manuscript is original and has not been published previously. A related manuscript by overlapping authors (originally JAG-D-26-04609) was rejected by the \textit{International Journal of Applied Earth Observation and Geoinformation} on 9 November 2026 and submitted to \textit{Remote Sensing Applications: Society and Environment} on 10 November 2026 as RSASE-D-26-03848 (\emph{Open municipal wildfire monitoring in Cear\'{a}: a retrospective INPE benchmark with persistence baselines}) [insert current portal status as of submission date]. The companion addresses a retrospective Cear\'{a} benchmark against persistence baselines; this manuscript addresses cross-state inspection quotas against yesterday's count and local reference models in Maranh\~{a}o, Piau\'{i}, and Tocantins. The two manuscripts share no figures or tables.

\noindent\textbf{[Approval statement intentionally withheld until verified:]}\textit{ Do not reinstate the sentence ``All authors have read and approved...'' until written approval from all five named authors has been archived for this exact version.}

\noindent\textbf{[The authors declare no conflicts of interest --- to be confirmed by each author.]}
\end{document}
"""
    (HERE / 'author_statement_transfer_eo_candidata_limpa.tex').write_text(ast_tex, encoding='utf-8')

    # --- Compilar os 3 documentos com tectonic ---
    verify = {}
    for stem in ('artigo-transferencia-eo-candidata-limpa', 'cover_letter_transfer_eo_candidata_limpa', 'author_statement_transfer_eo_candidata_limpa'):
        proc = subprocess.run(
            ['nice', '-n', '10', str(TECTONIC), '--keep-logs', f'{stem}.tex'],
            cwd=str(HERE), text=True, capture_output=True, timeout=240,
        )
        log_path = HERE / f'{stem}.log'
        pdf_path = HERE / f'{stem}.pdf'
        log_txt = log_path.read_text(errors='ignore') if log_path.exists() else (proc.stdout + '\n' + proc.stderr)
        undef_cit = re.findall(r'(?:Citation|Reference)[^\n]*undefined', log_txt, flags=re.I)
        assert proc.returncode == 0 and pdf_path.exists(), f'tectonic falhou em {stem}: rc={proc.returncode}\n{log_txt[-2500:]}'
        reader = PdfReader(str(pdf_path))
        n_pages = len(reader.pages)
        full_txt = '\n'.join(p.extract_text() or '' for p in reader.pages)
        qq_count = full_txt.count('??')
        assert len(undef_cit) == 0, f'{stem} tem refs indefinidas: {undef_cit[:5]}'
        assert qq_count == 0, f'{stem} tem ?? no PDF ({qq_count})'
        verify[stem] = {
            'pdf_existe': True, 'paginas': n_pages, 'refs_ou_citacoes_indefinidas_log': len(undef_cit),
            'marcadores_??_no_texto_pdf': qq_count, 'sha256': __import__('hashlib').sha256(pdf_path.read_bytes()).hexdigest(),
        }
        # limpar artefatos temporarios de compilacao (manter .tex, .pdf, .bib, figures)
        for ext in ('.aux', '.out', '.log', '.spl', '.bbl'):
            p = HERE / f'{stem}{ext}'
            if p.exists():
                p.unlink()

    # Checks finais nos .tex finais
    strip_comments = lambda s: re.sub(r'(?<!\\)%.*', '', s)
    for fn in ('artigo-transferencia-eo-candidata-limpa.tex', 'cover_letter_transfer_eo_candidata_limpa.tex', 'author_statement_transfer_eo_candidata_limpa.tex'):
        raw = (HERE / fn).read_text()
        code = strip_comments(raw).lower()
        assert 'is under review at the' not in code and 'is under review at' not in code, f'{fn}: frase under review proibida encontrada'
        assert not re.search(r'\\paragraph\{', strip_comments(raw)), f'{fn}: \\paragraph restante'
    # Aprovacao incondicional nao pode aparecer fora de colchetes (ja testado por checks especificos)
    cl_code = strip_comments((HERE / 'cover_letter_transfer_eo_candidata_limpa.tex').read_text())
    assert 'All five authors approved this version and agree with submission to RSASE.' not in cl_code

    verify['checagens_estrutura'] = {
        'paragrafo_commands_no_manuscrito': 0,
        'paragrafos_removidos_nesta_rodada': 11,
        'contratos_m58_total': len(m58),
        'contratos_ce_menos_local_ic_estrito_positivo': n_strict,
        'contratos_ic_encostando_zero': n_touch,
        'target_journal_decidido': False,
        'submetido_externamente': False,
        'aprovacao_coautores_comprovada': False,
    }
    (HERE / 'verificacao_compilacao.json').write_text(json.dumps(verify, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps(verify, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
