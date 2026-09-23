# Artigo Transfer EO → **RSASE** (formato pronto)

**Revista:** *Remote Sensing Applications: Society and Environment* (Elsevier)  
**Pacote:** [`../RSASE_SUBMISSION_PACKAGE.zip`](../RSASE_SUBMISSION_PACKAGE.zip)  
**Portal:** https://www.editorialmanager.com/rsase/default.aspx  
**Manuscrito:** EXP-TRANSFER-001–009 (MapBiomas anual ρ=0.93 + mensal ρ=0.84)

Ver decisão completa: [`JOURNAL_DECISION.md`](JOURNAL_DECISION.md)

## Por que RSASE (e não JAG / Fire)

- Companion já no **JAG** → este paper **não** vai para o mesmo journal  
- RSASE: EO aplicado + hazards + society (melhor fit + IF ~4.5 + template `elsarticle`)  
- Plan B: *Fire* (MDPI)

## Formato

- `elsarticle` preprint + review + author–year  
- Abstract · Highlights ≤85 chars · line numbers  
- Cover letter RSASE + disclosure JAG-D-26-04609  

## Build

```bash
pdflatex artigo-transferencia-eo-semi-arido-en.tex
bibtex artigo-transferencia-eo-semi-arido-en
pdflatex artigo-transferencia-eo-semi-arido-en.tex
pdflatex artigo-transferencia-eo-semi-arido-en.tex
```
