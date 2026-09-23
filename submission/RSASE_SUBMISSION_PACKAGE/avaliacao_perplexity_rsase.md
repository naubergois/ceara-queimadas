# Avaliação Perplexity — RSASE (associate editor, rodada pós EXP-004)

**Data:** 2026-09-23 (reavaliação após mapa espacial + related work + EXP-004)  
**Manuscrito:** Transfer EO standalone → RSASE  
**Fonte:** Perplexity (sessão editor RSASE)

---

## 1) FIT SCORE RSASE: **7.0 / 10**

Alinhado a risco ambiental + uso municipal. Ainda lido parcialmente como estudo de ML/calibração; o gancho operacional e a especificidade EO precisam continuar no centro (já reforçado nesta rodada de texto).

## 2) NOVELTY: **Moderate**

Protocolo CE→MA/PI/TO + TO negativo + CE+τ* vs target-trained + workload. Novelty sobe se o trade-off FP/FN e o hotspot≠burned area forem inequívocos.

## 3) TOP 5 DESK-REJECT RISKS

1. Target construction / hotspot label vs “fire alert”  
2. Single season 2025 + top-15 selection  
3. Claim operacional além da evidência (FP↓ sem FN↑)  
4. Calibração τ* mal especificada  
5. Superioridade transferida ampla demais  

## 4) MUST-FIX (status após esta rodada de texto)

| Item | Status |
|------|--------|
| A. Trade-off FP/FN explícito (MA 142→38; FN 4→90) | ✅ abstract/results/discussion/conclusion |
| B. Dois modos: high-recall vs low-false-alarm | ✅ methods + decision table |
| C. Hotspot ≠ burned area / not detector | ✅ abstract/methods/limitations/cover |
| D. Single-season + top-15 eligibility | ✅ study area + limitations |
| E. τ* no *target* cal (não CE/test) + municipality-day | ✅ methods/abstract |
| F. Label-leakage ablação sem fire_t | ✅ EXP-TRANSFER-005 (MA 76.4%→73.4%) |
| G. Multi-ano / MapBiomas 30 m | ⏳ futuro (não bloqueia envio se claim estreito) |
| H. Dados reais auditados (INPE CSV + Open-Meteo) | ✅ `DATA_INTEGRITY.md`; cross-check 002↔004↔005 |

## 5) PROBABILIDADES (Perplexity, pré-fixes desta rodada)

| Etapa | % |
|-------|---|
| Passar desk | **~60%** |
| Aceite após 1–2 revisions | **~35%** |
| VERDICT | **REVISE FIRST** |

*Estimativa interna pós-fixes A–E: desk ~70–75%; aceite após revisions ~45%.*

## 6) VERDICT

**REVISE FIRST** → após A–E: **submissão viável** com claim temperado; ainda esperável Major Revision (multi-ano, MapBiomas, leakage ablação extra).

## 7) ONE-LINE

Protocolo de transferência de alerta municipal por hotspot com novelty moderada; fit RSASE ok se o trade-off FP/FN e o limite hotspot forem honestos (agora no texto).
