# Decisões editoriais separadas — Gêmeo Digital × Transfer EO

**Data:** 28/12/2026 · **Preparado por:** Kimi (trabalho local, sem push, sem submissão, sem e-mail e sem envio de mensagens a coautores).
**Ficha na ponte:** `gemeo-digital-de-queimadas-do-ceara-e-transfer-eo-semiarido` (inovação `iea725e9899`).
**Pacote externo (não altera os repositórios):** `/Volumes/NAUBER/pesquisas-borda/gemeo-transfer-eo-pacote/`.
**Princípio:** uma detecção/foco por satélite não confirma incêndio em campo. Nenhuma aprovação de coautor, leitura humana ou status de portal foi presumida sem comprovante.

---

## A. Gêmeo Digital (manuscritos do estudo em Ceará / norte do Nordeste)

### A.1 Cronologia editorial REAL verificada em arquivos locais (corrige informação antiga da ficha)

1. **09/11/2026 — JAG `JAG-D-26-04609` foi REJEITADO** (título original *"Near-Real-Time Wildfire Alerting by Fusing NASA FIRMS, Open-Meteo Drought Indicators, and MapBiomas Land Cover in Semi-Arid Northeast Brazil"*). Decisão do editor-chefe Veraldo Liesenberg: dois pareceristas recomendaram rejeição (contribuição pouco clara, estrutura de relatório técnico, validação limitada a 2025, precisão 58–60% em MA/PI, NeKo-PIGNN só em dados sintéticos, figuras ruins).
   - Provas: `~/Projetos/ceara-queimadas-revisao/review/decision-letter-JAG-D-26-04609.txt` e `~/Projetos/github/ceara-queimadas/submission/RSASE_JAG04609_PACKAGE/JAG_decision_2026-11-09.txt` (cópias em `gemeo/`).
2. **10/11/2026 — o artigo foi transferido e SUBMETIDO à RSASE**, com número **`RSASE-D-26-03848`** (transfer ID `RSASE-S-26-04352`), título novo **"Open municipal wildfire monitoring in Ceará: a retrospective INPE benchmark with persistence baselines"**.
   - Submetido em `2026-11-10T02:45:56-03:00` (05:45:56 UTC); e-mail oficial de confirmação da RSASE salvo em `COMPROVANTE_SUBMISSAO.json` e fila do portal capturada com status **"Submitted to Journal"** em 10/11/2026.
   - Versão submetida: manuscrito de 13 páginas dentro do PDF consolidado de 52 páginas (`RSASE-S-26-04352.pdf`), com resultados de persistência explicitados (precisão 80,6% / recall 94,7% do XGBoost arquivado; persistência em t com 85,1% / 89,0%; seleção antiga de municípios no período completo identificada e corrigida para seleção no treino).
   - Provas em `~/Projetos/github/ceara-queimadas/submission/RSASE_FINAL_20261110/` (`SUBMISSION_STATUS.json`, `COMPROVANTE_SUBMISSAO.json`, `PORTAL_STATUS_CONFIRMED.txt`, `RELATORIO_REVISAO.md`; cópias dos JSONs em `gemeo/`).
   - **Último status conhecido em disco: 10/11/2026 ("Submitted to Journal"). Não há registro em disco de consulta posterior ao portal nem de decisão da RSASE depois de 10/11.** É indispensável entrar no Editorial Manager da RSASE para ver o status atual.
3. **10/12/2026 — reescrita longa separada em `ceara-queimadas-revisao/manuscript-jag-revision/`** (33 páginas; título *"Next-day municipal wildfire alerts from fused NASA FIRMS, ERA5 drought indicators, MapBiomas land cover and terrain: a multi-season evaluation in northern Northeast Brazil"*; MA/PI/CE, 3 estações 2023–2025, GBDT F1 por estado, P+C+L+T+S).
   - O commit `5f32d89` (10/12/2026 17:17:26, *"Retarget manuscript to RSASE (journal + originality statement)"*) mudou `\journal{Remote Sensing Applications: Society and Environment}` e a declaração de originalidade para RSASE.
   - **Não encontramos comprovante de submissão desse manuscrito de 33 páginas de 10/12** (nenhum `RSASE-D-...` de dezembro ou e-mail de confirmação correspondente em disco). A declaração dele afirma que *"All authors have approved the final version"* — **não há comprovante registrado dessa aprovação para a versão reescrita de 10/12**.
   - Além disso, a raiz do repo `ceara-queimadas-revisao/RESPONSE-TO-REVIEWERS.md` ainda tem linguagem antiga de *revised resubmission* à JAG (`JAG-D-26-04609`), incompatível com a realidade: não é uma revisão R&R na JAG.

### A.2 Conflito de destino / sobreposição que exige decisão do Nauber ANTES de qualquer envio

- **Conflito na RSASE:** existe uma submissão comprovada do grupo na **RSASE** (`RSASE-D-26-03848`, benchmark de alertas municipais *next-day* em Ceará) e, paralelamente, o manuscrito reescrito de 10/12 (`manuscript-jag-revision/main.tex`, 33 p.) também foi configurado para a **RSASE** e declara exclusividade para lá. Submeter o manuscrito de 10/12 à RSASE enquanto `RSASE-D-26-03848` estiver sob consideração sem reconciliação cria **risco de submissão redundante / salami / declaração falsa de exclusividade** (ambos tratam de alertas municipais *next-day* a partir de focos INPE; o de 33 p. inclui MA/PI além de CE e fusão FIRMS/ERA5/MapBiomas).
- **Opções reais para o Nauber (nenhuma executada):**
  - **Opção A (manter a submissão RSASE vigente `RSASE-D-26-03848` como o artigo principal):** acompanhar o andamento dela no portal; usar o manuscrito de 33 p. de 10/12 como fonte de material **apenas** se chegar R&R (para reforçar métodos, multi-estação e ablação conforme pedirem os revisores), não como nova submissão paralela à mesma revista. Se a RSASE rejeitar `RSASE-D-26-03848`, aí sim decidir entre resubmeter a versão de 33 p. (com outro título/destino) ou submetê-la em outro periódico.
  - **Opção B (substituir a submissão na RSASE):** só com pedido formal de *withdrawal* de `RSASE-D-26-03848` no Editorial Manager e confirmação do editor — **ação externa irreversível que só o Nauber pode decidir e executar**.
  - **Opção C (destino diferente para o de 33 p.):** se `RSASE-D-26-03848` continuar na RSASE e o Nauber quiser levar o trabalho de fusão multi-estação adiante imediatamente, mudar `\journal`, cover letter e declaração de originalidade do de 33 p. para outra revista e **declarar explicitamente ao editor o artigo irmão submetido na RSASE**, explicando a diferença de escopo (Ceará benchmark retrospectivo × avaliação multi-estação multi-estado com fusão FIRMS/ERA5). Ainda exige revisão e aprovação real dos coautores e checagem de sobreposição de tabelas/figuras/texto.

### A.3 Resultado do teste decisivo do Gêmeo (horas de antecipação e falsos alertas com e sem sobreposição de sensores)

Script reproduzível: `gemeo/teste_sensores_gemeo.py` · Relatório completo com IC95: `gemeo/relatorio_sensores_gemeo.md` · Dados/JSON/CSVs em `gemeo/`.

- **Sobreposição física é massiva:** **66,22%** das detecções FIRMS VIIRS S-NPP (type 0, nominal/alto) e **91,44%** das MODIS têm contraparte no INPE **na mesma passagem** (≤1,0–1,5 km e |Δt| ≤ 5 min; mediana 1 min). São a mesma aquisição física com pipelines de detecção ligeiramente distintos. E **54,31%** dos focos da constelação polar harmonizada do INPE (alvo do paper) vêm de plataformas S-NPP/MODIS compartilhadas com os arquivos FIRMS usados.
- **Horas de antecipação — COM sobreposição:** antecipação de `INPE NPP-375` contra referência que o inclui tem mediana **0,00 h e IQR [0,00; 0,00]**: é auto-inclusão mecânica, não antecipação.
- **Horas de antecipação — SEM sobreposição (leave-one-source-out, 15.796 eventos de início municipal de foco):**
  - VIIRS S-NPP (FIRMS): detecta no mesmo dia só **49,65%** dos eventos de início e sua antecipação mediana sobre os demais sensores polares é **0,30 h** (IQR −0,80 a +0,40 h).
  - GOES-16 avaliado sobre *todos* os inícios: detecta só **7,40%** no mesmo dia e, quando detecta, costuma ser **depois** do polar (mediana de lead −2,54 h).
  - Para alertas *next-day* emitidos ao fim do dia `t`, a antecipação até a 1ª detecção em `t+1` é **12,80 h** (referência com sobreposição) vs. **12,97 h** (referência sem plataformas FIRMS) — **praticamente idêntica**: vem do horizonte diário, não da sobreposição de sensores.
- **Falsos alertas (persistência FIRMS VIIRS+MODIS em `t` → alvo em `t+1`):**
  - Contra referência polar completa (com sobreposição): precisão **62,1% (CE) / 71,0% (PI) / 79,5% (MA)** e **16,45 / 16,90 / 18,38** falsos alertas/dia.
  - Contra referência sem plataformas FIRMS (NOAA-20 + MetOp): precisão cai para **47,2% / 60,1% / 67,6%** e falsos alertas sobem para **22,94 / 23,23 / 29,05 por dia** (ICs e versão só sem S-NPP no relatório).
  - **Ressalva registrada:** restringir a referência também aumenta a omissão da própria referência (menos satélites), então parte do aumento de falsos alertas é falta de cobertura da referência, não necessariamente fogo inexistente. O que é direto e inequívoco é a sobreposição física de 66–91% e o viés de auto-inclusão ao avaliar contra referência que contém o próprio sensor.
- **Único canal com antecipação horária independente real (intradiário, mesmo dia):** regra GOES-16 **antes das 12h locais** antecipa em mediana **2,47 h** (IQR 1,79–3,50 h) a primeira confirmação polar após as 12h em **93,1%** dos alertas emitidos, com **6,91% de falsos alertas intradiários** contra foco polar após 12h (**11,50% em CE**, 9,46% PI, 4,11% MA). Útil como hipótese de aviso complementar no próprio dia para focos fortes — não como prova de antecipação antecipada de dias nem de incêndio confirmado.

**Recomendação científica para o Gêmeo:** a redação conservadora do manuscrito de 10/12 (que já declara explicitamente que INPE e FIRMS não são independentes e reporta baselines de persistência) é a correta. Não reintroduzir alegações antigas de validação independente ou superioridade explosiva (84,2%/91,8% com seleção de municípios no período inteiro — valor antigo já corrigido para 80,6%/94,7% na submissão RSASE de 10/11, e ainda abaixo da persistência em precisão). Se desejarem explorar GOES-16 matinal, rotular como análise exploratória com limitação de cobertura.

### A.4 Pendências exclusivamente humanas do Gêmeo

- Conferir no Editorial Manager o **status atual de `RSASE-D-26-03848`** (último registro em disco: 10/11/2026).
- Decidir o destino do manuscrito de 33 p. de 10/12 (material para R&R da RSASE × submissão separada após rejeição × periódico diferente com declaração ao editor).
- Obter **leitura e aprovação registrada dos cinco coautores** (Nauber Gois, Alexandre Lobo, Vladia Celia Monteiro Pinheiro, Daniel Valente de Macedo, Adriano Bessa Albuquerque) para a versão efetivamente submetida (a CRediT deles já consta no `.tex`, mas aprovação de versão não foi comprovada). ORCID de Daniel confirmado em `.tex` e outros manuscritos: `0000-0003-4720-6850`.
- Aposentar ou rotular claramente `RESPONSE-TO-REVIEWERS.md` (linguagem antiga de R&R na JAG) para que ninguém o envie por engano.

### A.5 Arquivos sincronizados do Gêmeo neste pacote

- `gemeo/pacote_manuscrito/` — cópia fiel do manuscrito de 10/12 (`main.tex`, `sections/`, `tables/`, `figures/`, `refs-revision.bib`) compilada com tectonic: **`main.pdf` = 33 páginas, 0 referências/citações indefinidas**, idêntico em paginação ao `main_original_dec10_RSASE.pdf` preservado em `gemeo/`. O repo original não foi tocado.

---

## B. Transfer EO (cotas de inspeção cross-state CE → MA/PI/TO)

### B.1 Estado real dos arquivos e descompasso de versões (corrigido neste pacote)

- A fonte canônica da versão de cotas é **`~/Projetos/github/ceara-queimadas/artigo-transferencia-eo-semi-arido-en.tex`** (modificada em **02/10/2026 01:09**, md5 `d9171faa439e555ccbbe75a731e115cc`, título *"Next-Day Municipal Hotspot Alerts: Inspection Quotas versus Yesterday's Count under Cross-State Transfer"*).
  - Atenção: existe uma versão **mais antiga** de 23/09 (commit `46d524b`) com nome parecido na raiz de `ceara-queimadas-revisao` (56 KB, não é a versão das cotas 5/15 e 8/15). Usamos a correta de 02/10.
- O **PDF do repositório estava defasado**: `artigo-transferencia-eo-semi-arido-en.pdf` era de **28/09 01:44** (anterior à reescrita de 02/10), assim como `artigo-transferencia-eo-si.pdf` (`.tex` de 01/10) e os PDFs de `RSASE_SUBMISSION_PACKAGE/01_Manuscript.pdf` e `03_Cover_Letter.pdf` (28/09). Além disso há modificações não commitadas de outra IA no working tree de `ceara-queimadas` — **não tocamos nelas**.
- `JOURNAL_DECISION.md` (23/09) escolheu **RSASE** para a Transfer EO assumindo que o companion estaria na JAG (*"Mesmo journal do companion JAG-D-26-04609? não — evitado risco salami no JAG"*). **Essa premissa caducou:** o companion foi rejeitado na JAG e **também está na RSASE** (`RSASE-D-26-03848`, submetido em 10/11/2026). Hoje os dois artigos têm `\journal{RSASE}` e exclusividade declarada à RSASE.
- A carta `cover_letter.tex` (02/10) e o `.tex` da Transfer EO (02/10) ainda afirmam que `JAG-D-26-04609` *"is under review at JAG"* — **falso desde 09/11/2026** — e afirmam *"All five authors approved this version and agree with submission to RSASE"*, sem comprovante em disco dessa aprovação para a versão de 02/10.

### B.2 Pacote sincronizado gerado (somente em `/Volumes/NAUBER/...`, sem alterar o repo)

Compilados com tectonic e verificados com `pypdf` (todos com **0 citações/referências indefinidas**):

- `transfer_eo/pacote_sincronizado/artigo-transferencia-eo-semi-arido-en.pdf` — fonte de 02/10 compilada agora (**21 páginas**, com `\journal{RSASE}`). Substitui funcionalmente o PDF defasado de 28/09 dentro deste pacote externo; o PDF antigo no repo foi preservado.
- `transfer_eo/pacote_sincronizado/artigo-transferencia-eo-si.pdf` — SI sincronizado do `.tex` de 01/10 (**12 páginas**). Avisos menores de `Overfull \hbox` (3 caixas de 4–19 pt) herdados do original; sem impacto de referências.
- `transfer_eo/pacote_sincronizado/cartas/cover_letter_RSASE.pdf` (**2 páginas**, fonte de 02/10) e `author_statement.pdf` (**1 página**) compilados.
- **`transfer_eo/pacote_sincronizado/candidata_pendente_aprovacao.tex` / `.pdf` (22 páginas)** — **proposta de revisão, NÃO aprovada e NÃO submetida**, contendo:
  1. Companion descrito com a cronologia real (rejeição JAG em 09/11, transferência e submissão RSASE `RSASE-D-26-03848` em 10/11, descrição do conteúdo atual — benchmark retrospectivo Ceará × persistência — e não o antigo enquadramento *fusion*).
  2. Conversão dos 2 `\paragraph{}` da Introdução (`Contributions.` e `Related manuscript.`) em **prosa corrida**. **Atenção:** ainda restam **11 `\paragraph{}`** nas subseções de Métodos e *Real data only* — converter todos ou mantê-los é decisão de estilo que deixamos para o Nauber (não foi alterado sem confirmação da preferência do Alexandre Lobo).
  3. Declaração de originalidade reescrita com **colchetes explícitos de pendência** (não deixa o PDF afirmar exclusividade falsa nem aprovação de coautores não comprovada). O PDF tem aviso visível `PENDING AUTHOR CONFIRMATION`.
- `transfer_eo/pacote_sincronizado/cartas/cover_letter_candidata_pendente.tex` / `.pdf` (2 páginas) — mesma correção factual do companion e aprovação marcada como pendente.

### B.3 Resultado do teste decisivo Transfer EO (cota transferida × referência local na mesma cota, por ano reservado)

Script `transfer_eo/analise_cotas_multiano.py` (exit 0; 90 linhas multi-ano + 9 da janela 2025, bootstrap de blocos de dias com 10.000 réplicas, `nice -n 10`, 2 threads). Relatório completo: **`transfer_eo/relatorio_teste_cotas_transfer_eo.md`**.

Comparação tripla **na mesma cota m de 15 municípios**: (i) modelo transferido treinado em CE; (ii) regra simples *ontem* (`fire(t−1)` top-m); (iii) **modelo local treinado nos mesmos anos/fatias de treino**, mas no próprio estado alvo. Features sem `fire(t)` (`LAG_KEEP=[0,1,3,4]`).

**Achados principais:**
- **Reprodutibilidade 2025 (janela de 37 dias do paper):** dados, rótulos e `lag` reproduzidos com erro 0,0; `P_model` recomputado difere do publicado em até ~0,0274 de precisão por diferença de desempate entre versões do XGBoost (`3.5.0` via uv vs. original) — documentado com transparência.
- **Na janela curta de 37 dias de 2025:** PI m=8 ganha de *ontem* (53,72% vs 48,65%, IC95 da diferença [+2,36; +7,77] pp, McNemar p = 0,0148 na re-execução; publicado p = 0,008 com o desempate original). MA m=5 empata com *ontem* (63,78% vs 63,78%). TO empata (24,66% vs 23,99% em m=8). O modelo local treinado só na fatia inicial curta de 2025 ficou abaixo (ICs de CE−local não cruzam zero em 2025 na janela de 37 dias).
- **Com anos de treino completos e teste em ANO RESERVADO inteiro (jul–dez):** a superioridade sobre o **modelo local** praticamente desaparece:
  - Em **60 comparações** (5 protocolos × 3 estados × cotas 5 e 8 × 2 feature sets com/sem seca), CE−local tem IC95 **estritamente acima de zero em apenas 2** (e mais 2 com limite inferior igual a 0,00). Ou seja: **um modelo treinado nos dados do próprio estado nos mesmos anos de treino empata ou supera o modelo transferido de Ceará na quase totalidade dos casos.**
  - **PI m=8 contra *ontem*:** o ganho existe em parte dos anos (forward 2023+2024→2025 com seca: +1,87 pp [+0,63; +3,19] pp; LOSO 2023 e LOSO 2024), **mas não no forward 2023→2024** (+0,98 pp [−0,21; +2,16] pp, cruza zero) e **não nos forwards com feature set sem seca**. E quando PI m=8 ganha de *ontem*, não ganha do **modelo local** na mesma cota (CE−local cruza zero; sem seca em 2025 perde do local por −1,04 pp [−1,88; −0,21] pp).
  - **Perdas de transferência a relatar:** MA 5/15 perde ligeiramente para *ontem* nos anos reservados (−0,89 pp e −0,90 pp pontuais) e fica abaixo do local (CE−local forward 2024 −1,00 pp; forward 2025 −0,33 pp); TO sem seca em forward 2025 m=8 fica significativamente abaixo do modelo local (−0,69 pp [−1,32; −0,07] pp).

**Justificativa honesta das cotas 5/15 e 8/15 (resposta ao requisito do `proximo_passo`):**
- 5/15 e 8/15 devem ser apresentados como **orçamentos operacionais de inspeção** (fila curta de triagem = 5 de 15 municípios por manhã; fila intermediária de cobertura ampliada = 8 de 15), **não** como cotas ótimas universalmente demonstradas nem como prova de que coeficientes de Ceará superam referência local.
- Recomendamos **incorporar na próxima revisão** (decisão do Nauber e dos coautores — não inserimos no texto da candidata para não alterar autoria/números principais sem concordância): (a) o baseline **modelo local treinado na mesma cota** e (b) a tabela de sensibilidade por **ano reservado** (já pronta em `relatorio_teste_cotas_transfer_eo.md` e nos CSVs `cotas_multiano_todas_as_cotas.csv` / `cotas_2025_replicacao_e_local.csv`), além da ressalva de cobertura da seca.

### B.4 Pendências exclusivamente humanas da Transfer EO

1. **Decidir alvo de revista:** RSASE hoje também abriga o companion (`RSASE-D-26-03848`). Se ambos forem para a RSASE, é preciso declarar ao editor a existência do outro artigo sob consideração e justificar non-overlap (escopo cross-state transfer MA/PI/TO com cotas de orçamento × benchmark retrospectivo Ceará), revisar título/trechos e atualizar `JOURNAL_DECISION.md`. Alternativa já prevista pelo próprio `JOURNAL_DECISION.md` original como Plan B: outra revista (p.ex. *Fire* ou pacotes antigos ECOINF/EMS existentes — revalidar se ainda fizerem sentido).
2. **Confirmar status de `RSASE-D-26-03848` no portal** e substituir os colchetes de pendência na candidata.
3. **Obter aprovação escrita real dos cinco autores** para a versão escolhida antes de reinserir *"All authors approved..."* e submeter no Editorial Manager (login do Nauber).
4. Decidir se os outros **11 `\paragraph{}`** restantes também viram prosa corrida e se inclui a tabela multi-ano / modelo local no corpo ou no SI.
5. Fazer *commit* local ou copiar o pacote sincronizado para o repo **somente** quando o Nauber autorizar — hoje há alterações não commitadas de outra IA no working tree de `ceara-queimadas`, que preservamos intactas.
