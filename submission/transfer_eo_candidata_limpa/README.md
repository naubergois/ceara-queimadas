# Transfer EO — Candidata factual limpa (card #1053)

Gerada em 29/12/2026 por Kimi em worktree isolado (`kimi/transfer-eo-candidata-limpa`, base `origin/main` @ `b944b1d`). **Não submetida, sem merge e sem aprovação de coautores presumida.**

## Arquivos entregues
- `artigo-transferencia-eo-candidata-limpa.tex` / `.pdf` — manuscrito de 25 págs., **0 referências/citações indefinidas** e **0 `??`**.
- `cover_letter_transfer_eo_candidata_limpa.tex` / `.pdf` — cover letter candidata (2 págs., colchetes de pendência, cronologia real do artigo irmão, números multi-ano com modelo local e justificativa das cotas 5/15 e 8/15 como orçamento fiscalizatório).
- `author_statement_transfer_eo_candidata_limpa.tex` / `.pdf` — CRediT statement (1 pág.) espelhando o CRediT do manuscrito, sem frase de aprovação não verificada, com aviso sobre divergência de papéis no `author_statement.tex` antigo.
- `refs-ems.bib`, `figures/` — assets autocontidos para compilar sem caminhos externos.
- `gerar_candidata.py` — script reprodutível que gera os `.tex` a partir dos CSVs do `../pacote_kimi_sincronizado_28dez/` (tabelas e números calculados por código, sem digitação manual).
- `verificacao_compilacao.json` — resultado automatizado da verificação (páginas, refs indefinidas = 0, SHA-256 dos PDFs).

## O que foi corrigido em relação à candidata anterior
1. **Cronologia factual em todos os textos (manuscrito, cover letter e author statement):** zero menções afirmando que `JAG-D-26-04609` está sob revisão na JAG. A cronologia correta (rejeitado na JAG em 09/11/2026; submetido por transferência à RSASE como `RSASE-D-26-03848` em 10/11/2026, último status registrado em disco *Submitted to Journal* em 10/11) está explícita, com colchete para preencher o status atual consultado no portal.
2. **Aprovação de autoria não inventada:** a frase `"All five authors approved..."` não aparece como fato — permanece apenas instrução condicional entre colchetes até arquivamento de aprovação escrita dos 5 autores.
3. **Modelo local e multi-ano incorporados ao texto, tabelas (novas Tabelas 5 e 6), Discussão, Conclusão e Cover Letter:**
   - Apenas **2 de 60** contrastes multi-ano (cotas 5/15 e 8/15) têm IC95 de CE − local estritamente acima de zero, e **2** encostam em 0,00 (contagem verificada direto do CSV pelo gerador).
   - Perdas de transferência reportadas explicitamente: PI m=8 sem seca (−1,04 pp [−1,88; −0,21]), TO m=8 sem seca em forward 2025 (−0,69 pp [−1,32; −0,07]) e MA m=5 (−0,89 e −0,90 pp contra ontem em forward 2024/2025, com ICs que cruzam zero reportados junto).
4. **Cotas 5/15 e 8/15 justificadas como orçamento fiscalizatório** (fila restrita de 5 municípios por manhã × fila intermediária de 8), não cotas ótimas universais — justificativa presente em Métodos, Discussão, Conclusão e Cover Letter.
5. **Template de declaração non-overlap** com o artigo irmão incluído no `.tex` (seção Originality) e na Cover Letter.
6. **Os 11 `\paragraph` restantes foram removidos** e convertidos em parágrafos de prosa contínua (0 comando `\paragraph` no `.tex` fora de comentários), seguindo a preferência de estilo do Alexandre Lobo aplicada no Sono. Se ele preferir cabeçalhos inline nomeados, ajustar em revisão deste PR.
7. **Consistência de CRediT:** descobriu-se que `author_statement.tex` legado tinha papéis diferentes do `.tex` para os 5 autores (incluindo Adriano sem Supervision). O candidato agora usa o CRediT do manuscrito e deixa aviso em colchetes para confirmação humana de qual conjunto de papéis é o correto.

## Defeito de pacote antigo também corrigido aqui
O arquivo `submission/refs-ems.bib` versionado na `main` está incompleto e faz citações como `tuia2016` ficarem indefinidas ao compilar a candidata. Por isso esta pasta traz o `refs-ems.bib` completo (o mesmo usado na compilação verificada do pacote externo) dentro dela mesma — compilação autocontida sem depender do `.bib` incompleto da raiz.

## O que continua pendente (humanos — ver cards #1054, #1051, #1052)
- Decisão de revista alvo com coautores (este pacote mantém RSASE como placeholder explícito em colchete; não afirma exclusividade incondicional).
- Checagem do status atual de `RSASE-D-26-03848` no portal.
- Aprovação escrita dos 5 autores, escolha oficial de CRediT e confirmação dos papéis de coautor correspondente.
- **Não submeter em revista com os colchetes presentes.**

## Reproduzir
Dentro desta pasta (requer `pandas`, `pypdf` e tectonic em `~/.local/bin/tectonic`):
```bash
python3 gerar_candidata.py
```
O gerador também referencia o `.bib` completo em `/Volumes/NAUBER/pesquisas-borda/gemeo-transfer-eo-pacote/transfer_eo/pacote_sincronizado/submission/refs-ems.bib` quando roda localmente para regravar o `refs-ems.bib` da pasta (o `refs-ems.bib` já está versionado aqui para compilação direta via `tectonic *.tex` em qualquer máquina).
