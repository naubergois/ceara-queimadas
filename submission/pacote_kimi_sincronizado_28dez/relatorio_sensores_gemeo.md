# Gêmeo Digital — teste decisivo de antecipação em horas e falsos alertas com e sem sobreposição de sensores

**Ficha:** `gemeo-digital-de-queimadas-do-ceara-e-transfer-eo-semiarido` (inovação `iea725e9899`).
**Gerado por:** Kimi, em `/Volumes/NAUBER/pesquisas-borda/gemeo-transfer-eo-pacote/gemeo/` (script `teste_sensores_gemeo.py`, exit 0 em ~12 s, `nice -n 10`, 2 threads, caches externos).
**Natureza da evidência:** dados reais públicos NASA FIRMS (VIIRS S-NPP e MODIS C6.1) e INPE BDQueimadas, estações secas 2023–2025 (1 jun–31 dez com hora; métricas diárias `t→t+1` em jul–dez até 28 dez), 624 municípios de CE, PI e MA (os 3 estados do manuscrito de 10/12 — TO não faz parte desse dataset). **Detecção de foco por satélite NÃO é incêndio confirmado em campo**: não há registro oficial de ocorrência em solo no dataset.

## 1. Por que a sobreposição de sensores importa neste estudo

O manuscrito revisado (`manuscript-jag-revision`, 10/12/2026) usa como preditores contagens de FIRMS VIIRS S-NPP e MODIS e como alvo (`inpe_polar`) os focos do INPE da constelação polar harmonizada (NOAA-20, NPP-375, NPP-375D, Aqua/Terra MODIS, MetOp-B/C). O próprio manuscrito declara na Seção 2 que a referência INPE **não é independente** dos preditores FIRMS porque ambos incluem as mesmas passagens VIIRS e MODIS.

Nosso teste mede quantitativamente essa sobreposição e o quanto ela altera **horas de antecipação** e **falsos alertas** quando a referência é calculada COM ou SEM os sensores compartilhados.

- **Composição do alvo polar INPE (jul–dez, 3 anos):** de **1,604,381** focos na constelação polar harmonizada (1.604.381 focos), **54,31%** vêm de plataformas que também estão nos arquivos FIRMS usados (VIIRS S-NPP `NPP-375`/`NPP-375D` + MODIS Terra/Aqua processado pelo INPE). Os outros **45,69%** vêm de plataformas ausentes dos arquivos FIRMS baixados para o modelo (NOAA-20 VIIRS + MetOp AVHRR; MetOp AVHRR sozinho é 3,55%).

## 2. Sobreposição física na unidade de aquisição (mesma passagem, mesmo instante)

Pareamento por proximidade espacial dentro do mesmo município e dia local (raio 1,0 km para VIIRS; 1,5 km para MODIS):

| Comparação | N FIRMS (type 0, nominal/alto) | % com par espacial no raio | % com par na MESMA passagem (Δt ≤ 5 min) | Δt mediano (pares ≤15 min) | p90 Δt |
|---|---|---|---|---|---|
| FIRMS VIIRS (S-NPP) nom/high vs INPE NPP-375 | 622.821 | 77.97% | 66.22% | 1.0 min | 2.0 min |
| FIRMS MODIS nom/high vs INPE MODIS (Terra/Aqua) | 197.356 | 93.41% | 91.44% | 1.0 min | 1.0 min |

**Interpretação:** 66,2% das detecções FIRMS VIIRS S-NPP e 91,4% das MODIS têm contraparte no INPE na **mesma passagem** (mediana de diferença temporal de 1 minuto). São **a mesma aquisição física**, com diferenças residuais de algoritmo/máscara entre NASA e INPE — não duas observações independentes do fogo.

## 3. Horas de antecipação: referência COM sobreposição vs. SEM a própria fonte (leave-one-source-out)

Definimos **15796 eventos municipais de início de foco** (15.796 eventos: 1º dia local em jul–dez com ≥1 foco na constelação polar INPE após ≥3 dias locais consecutivos sem foco polar). Para cada fonte, comparamos:

- **COM sobreposição:** antecipação da 1ª detecção da fonte contra a 1ª detecção da constelação polar **incluindo os próprios satélites da fonte**. Quando a fonte é o primeiro sensor a ver o fogo, sua detecção **é** a referência → antecipação = 0 por construção.
- **SEM sobreposição:** antecipação contra a 1ª detecção **dos demais satélites polares** (excluindo do alvo os satélites correspondentes à fonte avaliada). Positivo = a fonte detectou antes dos outros sensores polares.

| Fonte avaliada | % dos eventos com detecção no mesmo dia | 1ª detecção local (mediana, UTC−3) | Lead COM sobreposição (p25; med; p75, h) | Lead SEM sobreposição (p25; med; p75, h) | % anterior em >1 min (quando ambos detectam) |
|---|---|---|---|---|---|
| FIRMS VIIRS S-NPP (preditor) | 49,65% | 13,28 h | -0,02; 0,00; 0,02 | -0,80; 0,30; 0,40 | 52,81% |
| FIRMS MODIS (preditor) | 23,81% | 14,22 h | -1,10; -0,11; 0,00 | -1,70; -0,82; -0,20 | 19,12% |
| INPE NPP-375 (sobreposto) | 49,56% | 13,43 h | 0,00; 0,00; 0,00 | -0,88; 0,35; 0,40 | 63,00% |
| INPE MODIS (sobreposto) | 24,82% | 14,18 h | -1,07; -0,07; 0,00 | -1,68; -0,82; -0,20 | 19,15% |
| INPE NOAA-20 (nao sobreposto no FIRMS) | 59,77% | 13,22 h | -0,38; 0,00; 0,00 | -0,42; -0,37; 0,82 | 33,54% |
| INPE MetOp AVHRR (nao sobreposto) | 5,08% | 21,28 h | -8,01; 0,00; 0,00 | -8,83; -7,73; 0,00 | 24,55% |
| INPE GOES-16 ABI (geoestacionario independente) | 7,40% | 16,17 h | -4,64; -2,54; 1,15 | -4,64; -2,54; 1,15 | 31,31% |

**Leitura:**

- O lead de `INPE NPP-375` contra a referência polar completa tem mediana **0,00 h e IQR [0,00; 0,00]** — é auto-inclusão mecânica, não antecipação física.
- **Sem sobreposição**, o VIIRS S-NPP (FIRMS ou INPE) antecipa em mediana apenas **~0,30–0,35 h** (~18–21 min) os demais sensores polares quando ambos detectam no dia de início, e detecta no mesmo dia apenas **~50%** dos eventos de início.
- O **GOES-16** detecta no dia de início apenas **7,40%** desses eventos e, quando detecta, a 1ª detecção ocorre em mediana **~2,54 h DEPOIS** da 1ª detecção polar (mediana de lead = −2,54 h, IQR [−4,65; +1,15] h): no dia em que um município sai de 3 dias zerados de focos, o orbital polar tipicamente vê o fogo antes do GOES.

### Antecipação de um alerta *next-day* emitido no fim do dia t

Se o alerta para `t+1` é emitido ao fim do dia `t` (23:59 local), o tempo até a primeira detecção em `t+1` é praticamente igual com e sem sobreposição:

| Referência do alvo em t+1 | Município-dias positivos | Horas de antecipação até a 1ª detecção (p25; mediana; p75) | % da 1ª detecção antes das 12h locais | % antes das 15h locais |
|---|---|---|---|---|
| INPE polar completo (com sobreposicao) | 132517 | 1,32; 12,80; 13,43 | 38,09% | 97,08% |
| Sem plataformas FIRMS (NOAA-20+MetOp) | 100922 | 1,53; 12,97; 13,53 | 33,86% | 96,89% |

A antecipação de **~12,8–13,0 h** do alerta *next-day* vem do **horizonte diário de previsão** (prever antes do pico vespertino seguinte), e **não** de sobreposição de sensores.

## 4. Falsos alertas COM e SEM sobreposição de sensores (persistência em t, alvo em t+1)

Regras transparentes sem treinamento: alerta se a contagem no dia `t` for > 0. IC95 por bootstrap de blocos de 7 dias (2.000 réplicas). Ordenado por estado e regra:

| Estado | Regra de alerta (dados de t) | Referência em t+1 | Precisão [IC95] | Recall [IC95] | Falsos alertas/dia [IC95] |
|---|---|---|---|---|---|
| CE | Persistencia FIRMS VIIRS S-NPP (preditor principal) | Ref COM sobreposicao: polar completo | 0,633 [0,596; 0,662] | 0,380 [0,349; 0,407] | 13,29 [12,11; 14,46] |
| CE | Persistencia FIRMS VIIRS S-NPP (preditor principal) | Ref SEM VIIRS S-NPP (polar exceto NPP-375) | 0,549 [0,515; 0,577] | 0,396 [0,366; 0,424] | 16,35 [14,80; 17,95] |
| CE | Persistencia FIRMS VIIRS S-NPP (preditor principal) | Ref SEM plataformas FIRMS (NOAA-20+MetOp) | 0,481 [0,450; 0,508] | 0,412 [0,380; 0,439] | 18,80 [16,83; 20,81] |
| CE | Persistencia FIRMS VIIRS+MODIS (baseline do paper) | Ref COM sobreposicao: polar completo | 0,621 [0,587; 0,650] | 0,447 [0,413; 0,476] | 16,45 [14,92; 17,89] |
| CE | Persistencia FIRMS VIIRS+MODIS (baseline do paper) | Ref SEM VIIRS S-NPP (polar exceto NPP-375) | 0,540 [0,507; 0,568] | 0,468 [0,433; 0,498] | 20,00 [18,07; 21,96] |
| CE | Persistencia FIRMS VIIRS+MODIS (baseline do paper) | Ref SEM plataformas FIRMS (NOAA-20+MetOp) | 0,472 [0,443; 0,496] | 0,485 [0,451; 0,514] | 22,94 [20,54; 25,55] |
| CE | Persistencia INPE polar dia t (baseline do paper) | Ref COM sobreposicao: polar completo | 0,582 [0,547; 0,613] | 0,576 [0,540; 0,608] | 25,01 [23,24; 26,76] |
| CE | Persistencia INPE polar dia t (baseline do paper) | Ref SEM VIIRS S-NPP (polar exceto NPP-375) | 0,504 [0,472; 0,532] | 0,601 [0,564; 0,631] | 29,66 [26,93; 32,14] |
| CE | Persistencia INPE polar dia t (baseline do paper) | Ref SEM plataformas FIRMS (NOAA-20+MetOp) | 0,436 [0,408; 0,461] | 0,616 [0,581; 0,647] | 33,71 [30,58; 36,85] |
| PI | Persistencia FIRMS VIIRS S-NPP (preditor principal) | Ref COM sobreposicao: polar completo | 0,727 [0,702; 0,749] | 0,487 [0,458; 0,511] | 13,78 [12,64; 14,94] |
| PI | Persistencia FIRMS VIIRS S-NPP (preditor principal) | Ref SEM VIIRS S-NPP (polar exceto NPP-375) | 0,673 [0,647; 0,698] | 0,514 [0,486; 0,539] | 16,54 [15,02; 18,11] |
| PI | Persistencia FIRMS VIIRS S-NPP (preditor principal) | Ref SEM plataformas FIRMS (NOAA-20+MetOp) | 0,619 [0,589; 0,647] | 0,540 [0,511; 0,566] | 19,26 [17,27; 21,22] |
| PI | Persistencia FIRMS VIIRS+MODIS (baseline do paper) | Ref COM sobreposicao: polar completo | 0,710 [0,687; 0,731] | 0,548 [0,524; 0,569] | 16,90 [15,45; 18,33] |
| PI | Persistencia FIRMS VIIRS+MODIS (baseline do paper) | Ref SEM VIIRS S-NPP (polar exceto NPP-375) | 0,655 [0,628; 0,680] | 0,577 [0,553; 0,598] | 20,08 [18,17; 22,11] |
| PI | Persistencia FIRMS VIIRS+MODIS (baseline do paper) | Ref SEM plataformas FIRMS (NOAA-20+MetOp) | 0,601 [0,571; 0,628] | 0,605 [0,579; 0,626] | 23,23 [20,98; 25,57] |
| PI | Persistencia INPE polar dia t (baseline do paper) | Ref COM sobreposicao: polar completo | 0,659 [0,636; 0,680] | 0,658 [0,636; 0,679] | 25,68 [23,78; 27,74] |
| PI | Persistencia INPE polar dia t (baseline do paper) | Ref SEM VIIRS S-NPP (polar exceto NPP-375) | 0,604 [0,576; 0,628] | 0,688 [0,665; 0,709] | 29,87 [27,26; 32,48] |
| PI | Persistencia INPE polar dia t (baseline do paper) | Ref SEM plataformas FIRMS (NOAA-20+MetOp) | 0,548 [0,519; 0,574] | 0,713 [0,690; 0,733] | 34,08 [31,25; 37,10] |
| MA | Persistencia FIRMS VIIRS S-NPP (preditor principal) | Ref COM sobreposicao: polar completo | 0,808 [0,791; 0,822] | 0,574 [0,553; 0,594] | 14,96 [14,03; 15,90] |
| MA | Persistencia FIRMS VIIRS S-NPP (preditor principal) | Ref SEM VIIRS S-NPP (polar exceto NPP-375) | 0,752 [0,732; 0,768] | 0,596 [0,573; 0,616] | 19,31 [17,99; 20,57] |
| MA | Persistencia FIRMS VIIRS S-NPP (preditor principal) | Ref SEM plataformas FIRMS (NOAA-20+MetOp) | 0,689 [0,669; 0,707] | 0,620 [0,596; 0,641] | 24,18 [22,49; 25,90] |
| MA | Persistencia FIRMS VIIRS+MODIS (baseline do paper) | Ref COM sobreposicao: polar completo | 0,795 [0,780; 0,810] | 0,653 [0,636; 0,669] | 18,38 [17,38; 19,42] |
| MA | Persistencia FIRMS VIIRS+MODIS (baseline do paper) | Ref SEM VIIRS S-NPP (polar exceto NPP-375) | 0,739 [0,721; 0,756] | 0,677 [0,660; 0,693] | 23,42 [22,01; 24,86] |
| MA | Persistencia FIRMS VIIRS+MODIS (baseline do paper) | Ref SEM plataformas FIRMS (NOAA-20+MetOp) | 0,676 [0,657; 0,695] | 0,703 [0,686; 0,718] | 29,05 [27,25; 30,87] |
| MA | Persistencia INPE polar dia t (baseline do paper) | Ref COM sobreposicao: polar completo | 0,759 [0,743; 0,775] | 0,758 [0,741; 0,774] | 26,27 [25,15; 27,48] |
| MA | Persistencia INPE polar dia t (baseline do paper) | Ref SEM VIIRS S-NPP (polar exceto NPP-375) | 0,702 [0,683; 0,719] | 0,782 [0,765; 0,797] | 32,51 [30,95; 33,95] |
| MA | Persistencia INPE polar dia t (baseline do paper) | Ref SEM plataformas FIRMS (NOAA-20+MetOp) | 0,636 [0,618; 0,654] | 0,803 [0,788; 0,817] | 39,73 [37,56; 41,90] |

**Resumo da queda de precisão e alta de falsos alertas (persistência FIRMS VIIRS+MODIS):**
- **CE:** precisão **62,1% → 47,2%** (só sem S-NPP: 54,0%); falsos alertas/dia **16,45 → 22,94** (só sem S-NPP: 20,00).
- **PI:** precisão **71,0% → 60,1%** (só sem S-NPP: 65,5%); falsos alertas/dia **16,90 → 23,23** (só sem S-NPP: 20,08).
- **MA:** precisão **79,5% → 67,6%** (só sem S-NPP: 73,9%); falsos alertas/dia **18,38 → 29,05** (só sem S-NPP: 23,42).

**Ressalva metodológica indispensável:** ao restringir a referência para remover plataformas FIRMS, muda-se **também o número de focos positivos** (menos satélites observando = mais omissões da própria referência; em CE os positivos da persistência VIIRS+MODIS passam de 32.760 para 22.961). Portanto, parte da queda de precisão e do aumento de falsos alertas decorre da **menor cobertura da referência mais restrita**, não de fogo inexistente. Ainda assim, dois fatos são diretos e não dependem dessa ressalva: (i) **66–91% das detecções FIRMS coincidem na mesma passagem com o INPE** (prova física de sobreposição); e (ii) **quando a referência inclui os próprios sensores da regra avaliada, a concordância é inflada por auto-inclusão** — validação contra o INPE polar completo não é validação independente de um sensor externo.

## 5. O canal com antecipação horária real independente de sensor: GOES-16 antes das 12h locais (intradiário)

Regra operacional testada: alerta intradiário quando o INPE/GOES registra ≥1 foco **antes das 12:00 locais** (antes da passagem principal VIIRS ~13:30 e do pico vespertino), avaliado contra focos polares INPE **no restante do mesmo dia (≥12:00 locais)** — sem sobreposição de sensor entre alerta (geoestacionário ABI) e alvo (orbitais polares):

| Estado | Alertas GOES antes das 12h (3 anos) | Mediana da hora do alerta (UTC−3) | Falsos alertas vs. qualquer foco polar no dia | Falsos alertas vs. foco polar após 12h (mesmo dia) | % com confirmação polar após 12h | Antecipação do GOES até a 1ª polar pós-12h: mediana (p25–p75) |
|---|---|---|---|---|---|---|
| ALL | 13898 | 10,60 h | 4,75% | 6,91% | 93,09% | 2,47 h (1,79–3,50 h) |
| CE | 939 | 10,92 h | 10,33% | 11,50% | 88,50% | 1,93 h (1,41–2,49 h) |
| PI | 5970 | 10,67 h | 6,88% | 9,46% | 90,54% | 2,44 h (1,77–3,34 h) |
| MA | 6989 | 10,58 h | 2,17% | 4,11% | 95,89% | 2,60 h (1,85–3,96 h) |

**Leitura equilibrada:** quando o GOES-16 vê foco antes do meio-dia, ele **antecede em mediana ~2,47 h** a primeira confirmação polar da tarde (CE ~1,93 h, PI ~2,44 h, MA ~2,60 h), com falsos alertas intradiários de **6,91%** no conjunto (**11,50% em CE**, 9,46% em PI, 4,11% em MA; menores se qualquer foco polar no dia contar como confirmação). Porém essa antecipação é **intradiária (~2,5 h), não de dias**, restringe-se à minoria de focos que o GOES detecta cedo (só 7,4% dos eventos de início têm detecção GOES no mesmo dia) e continua medindo **foco por satélite, não incêndio confirmado em campo**.

## 6. Síntese para a inovação `iea725e9899`

1. **Parte do desempenho aparente é sobreposição/auto-inclusão:** antecipação mediana de 0 h (IQR 0–0) contra referência auto-inclusiva e precisões de persistência 10–15 pp mais altas quando o alvo compartilha os sensores do alerta (com a ressalva de mudança de cobertura do alvo).
2. **O que permanece sem sobreposição:**
   - alerta *next-day* dá ~12,8–13,0 h de antecipação até a 1ª detecção do dia seguinte — **igual** com ou sem plataformas compartilhadas (vem do horizonte diário);
   - entre orbitais polares sem sobreposição de plataforma/sensor avaliado, a antecipação extra do VIIRS S-NPP sobre os demais é pequena (**mediana ~0,3 h**) e cobre ~50% dos inícios no mesmo dia;
   - o único canal independente com antecipação horária relevante encontrado é **GOES-16 matinal (antes das 12h locais)**, que antecipa **~2,5 h** a passagem polar da tarde em ~93% dos alertas com ~7% de falsos alertas intradiários (11,5% em CE) — útil como **aviso complementar no próprio dia**, não como prova de antecipação antecipada de incêndio em campo.
3. **Consequência editorial:** sustenta-se a formulação conservadora do manuscrito de 10/12 (benchmark retrospectivo de alertas *next-day* com fontes não independentes e persistência como baseline forte). Não se sustenta alegar antecipação causal independente por sobreposição FIRMS–INPE nem que a integração multi-sensor aumente horas de antecipação — o que pode ser relatado é exatamente a separação acima.
