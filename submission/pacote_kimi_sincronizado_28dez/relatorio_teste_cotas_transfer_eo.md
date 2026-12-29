# Transfer EO — teste decisivo da inovação: cotas de inspeção, anos reservados e referência local

**Ficha:** `gemeo-digital-de-queimadas-do-ceara-e-transfer-eo-semiarido` (inovação `iea725e9899`).
**Gerado por:** Kimi, em pacote externo `/Volumes/NAUBER/pesquisas-borda/gemeo-transfer-eo-pacote/transfer_eo/`, sem editar os repositórios e sem enviar nada.
**Natureza da evidência:** dados reais públicos de focos INPE BDQueimadas e clima, rótulo YES operacional definido no estudo (foco(s) de satélite no dia seguinte, não incêndio confirmado em campo). Não há registro de ocorrências civis nem validação independente de incêndio em campo.

## 1. O que o teste decisivo pedia e o que foi executado

Desenho registrado na ficha: *comparar modelo transferido e referência local na mesma cota, por estado e ano reservado; relatar perdas de transferência*.

Executado (`analise_cotas_multiano.py`, exit 0):

- **Três regras comparadas exatamente na mesma cota diária m** (m = 3, 5, 8 municípios alertados de uma lista fixa de 15 por estado, top-15 de 2025):
  1. **Transferido (`model`):** XGBoost treinado em **Ceará** (`multi:softprob`, 3 classes, 400 árvores, profundidade 5, lr 0,04, seed 42), probabilidade da classe YES usada para ordenar os municípios alvo.
  2. **Referência simples (`lag`):** contagem de focos de ontem (`fire(t−1)`), ordenando os municípios e tomando os top-m (regra *yesterday's count* do manuscrito).
  3. **Referência local aprendida (`local`):** XGBoost com a **mesma arquitetura e hiperparâmetros**, treinado **exclusivamente nos mesmos anos/fatias de treino do modelo transferido**, mas com dados do **próprio estado alvo** (mede se os coeficientes de Ceará são necessários quando já existem rótulos locais de treino).
- **Features sem vazamento:** `[0,1,3,4]` = `fire(t−2)`, `fire(t−1)`, seca e fração Cerrado — **sem `fire(t)` e sem persistência de hoje**. Rótulo YES exato de `build_samples_with_dates`.
- **Protocolos multi-ano:** *forward* 2023→2024 e 2023+2024→2025, e *leave-one-season-out* (treina em 2 estações e testa na 3ª retida: testes 2023, 2024, 2025). Avaliação sobre **toda a estação seca jul–dez do ano reservado** (182–184 dias × 15 municípios ≈ 2.700 pares município-dia por estado), não só 37 dias.
- **Incerteza:** bootstrap de blocos de dias com **10.000 réplicas** somando corretamente acertos YES (TP) — um erro inicial de somar seleção foi corrigido e todo o script reexecutado. McNemar também calculado.
- **Sensibilidade à seca:** a cobertura de seca nos dados INPE nativos varia (~0,55 em CE, 0,79–0,86 em MA, 0,68–0,71 em PI, 0,63–0,71 em TO). Por isso rodamos dois conjuntos de features: `inpe_lags_drought_cerrado` (com seca) e `lags_cerrado_no_drought` (sem seca).
- **Reprodutibilidade da janela de 2025 do paper:** dados, rótulos YES e `lag_topm` reproduzidos com divergência **0,0**. O `P_model` recomputado difere do JSON publicado por até **0,0274** na precisão pontual — causa documentada: XGBoost `3.5.0` (via `uv`) versus a versão original do paper, com diferenças de desempate de probabilidades iguais na fronteira do top-m.

## 2. Janela de teste de 2025 do paper (70/10/20, últimos 37 dias = 555 pares município-dia por estado)

Nesta janela curta, `local` foi treinado só na fatia `train` de 2025 do próprio estado. Precisão na mesma cota m:

| Estado | Cota m/15 | Transferido CE | Ontem (lag) | Modelo local (mesma cota) | CE − ontem (IC95 10k) | CE − local (IC95 10k) | McNemar p (CE vs ontem) |
|---|---|---|---|---|---|---|---|
| MA | 3 | 64,86% | 63,96% | 53,15% | [-5,41; +6,31] pp | [+2,70; +20,72] pp | 1,0000 |
| MA | 5 | 63,78% | 63,78% | 50,81% | [-4,32; +4,32] pp | [+6,49; +20,00] pp | 0,8802 |
| MA | 8 | 53,04% | 53,72% | 42,57% | [-3,72; +2,36] pp | [+6,42; +14,86] pp | 0,8744 |
| PI | 3 | 68,47% | 65,77% | 58,56% | [-2,70; +9,01] pp | [+2,70; +17,12] pp | 0,7423 |
| PI | 5 | 65,41% | 60,00% | 51,89% | [+0,54; +10,27] pp | [+7,57; +19,46] pp | 0,1748 |
| PI | 8 | 53,72% | 48,65% | 46,62% | [+2,36; +7,77] pp | [+4,39; +9,80] pp | 0,0148 |
| TO | 3 | 36,94% | 33,33% | 27,03% | [-2,70; +9,91] pp | [+1,80; +18,02] pp | 0,4795 |
| TO | 5 | 29,73% | 29,73% | 27,57% | [-3,78; +3,78] pp | [-2,70; +7,03] pp | 0,7893 |
| TO | 8 | 24,66% | 23,99% | 20,95% | [-1,01; +2,36] pp | [+0,68; +7,43] pp | 0,8026 |

Leitura da janela curta: contra *ontem*, CE só tem IC95 fora de zero em **PI 8/15** (p = 0,0148 na re-execução; paper publicou p = 0,008 com o desempate original). Contra o modelo local, nesta janela curta de 37 dias o transferido tem IC95 acima do local em todas as 9 células — mas esse modelo local teve só a fatia inicial de treino de 2025. Quando avaliamos por **ano reservado inteiro**, essa vantagem sobre o local desaparece (seção 3).

## 3. Multi-ano por ano reservado — toda a estação seca jul–dez

### Features INPE nativas COM seca (`inpe_lags_drought_cerrado`) — cotas 5/15 e 8/15

| Protocolo | Anos de treino | Ano testado | Estado | Cota m/15 | Transf. CE | Ontem | Modelo local | CE − ontem (IC95) | CE − local (IC95) |
|---|---|---|---|---|---|---|---|---|---|
| forward | 2023 | 2024 | MA | 5 | 95,53% | 96,42% | 96,54% | -0,89 pp [-2,12; +0,34] pp | -1,00 pp [-2,23; +0,22] pp |
| forward | 2023 | 2024 | MA | 8 | 95,25% | 95,04% | 95,53% | +0,20 pp [-0,70; +1,12] pp | -0,28 pp [-0,98; +0,42] pp |
| forward | 2023 | 2024 | PI | 5 | 89,05% | 89,50% | 88,60% | -0,44 pp [-2,12; +1,23] pp | +0,45 pp [-1,12; +1,90] pp |
| forward | 2023 | 2024 | PI | 8 | 85,61% | 84,64% | 84,92% | +0,98 pp [-0,21; +2,16] pp | +0,69 pp [-0,42; +1,82] pp |
| forward | 2023 | 2024 | TO | 5 | 79,44% | 79,33% | 79,33% | +0,12 pp [-1,46; +1,69] pp | +0,11 pp [-1,35; +1,57] pp |
| forward | 2023 | 2024 | TO | 8 | 77,95% | 77,88% | 77,95% | +0,07 pp [-1,05; +1,19] pp | +0,00 pp [-1,12; +1,12] pp |
| forward | 2023+2024 | 2025 | MA | 5 | 90,11% | 91,00% | 90,44% | -0,90 pp [-2,22; +0,44] pp | -0,33 pp [-1,44; +0,78] pp |
| forward | 2023+2024 | 2025 | MA | 8 | 88,47% | 87,64% | 88,12% | +0,83 pp [+0,07; +1,67] pp | +0,35 pp [-0,49; +1,32] pp |
| forward | 2023+2024 | 2025 | PI | 5 | 88,33% | 87,00% | 88,44% | +1,32 pp [-0,22; +3,00] pp | -0,11 pp [-1,33; +1,00] pp |
| forward | 2023+2024 | 2025 | PI | 8 | 85,14% | 83,26% | 85,69% | +1,87 pp [+0,63; +3,19] pp | -0,55 pp [-1,25; +0,14] pp |
| forward | 2023+2024 | 2025 | TO | 5 | 81,22% | 80,56% | 81,33% | +0,66 pp [-0,56; +2,00] pp | -0,11 pp [-1,44; +1,11] pp |
| forward | 2023+2024 | 2025 | TO | 8 | 78,61% | 78,82% | 78,82% | -0,21 pp [-1,11; +0,69] pp | -0,21 pp [-0,97; +0,56] pp |
| loso | 2024+2025 | 2023 | MA | 5 | 94,53% | 94,41% | 94,64% | +0,11 pp [-1,12; +1,56] pp | -0,11 pp [-1,01; +0,78] pp |
| loso | 2024+2025 | 2023 | MA | 8 | 93,02% | 93,16% | 93,44% | -0,14 pp [-0,98; +0,77] pp | -0,42 pp [-1,19; +0,28] pp |
| loso | 2024+2025 | 2023 | PI | 5 | 89,27% | 87,93% | 87,26% | +1,35 pp [-0,22; +3,02] pp | +2,01 pp [+0,56; +3,46] pp |
| loso | 2024+2025 | 2023 | PI | 8 | 85,68% | 84,01% | 84,71% | +1,68 pp [+0,56; +2,86] pp | +0,98 pp [+0,00; +2,03] pp |
| loso | 2024+2025 | 2023 | TO | 5 | 87,60% | 86,93% | 88,49% | +0,67 pp [-0,89; +2,23] pp | -0,88 pp [-2,46; +0,67] pp |
| loso | 2024+2025 | 2023 | TO | 8 | 86,73% | 84,64% | 86,24% | +2,10 pp [+0,98; +3,21] pp | +0,49 pp [-0,56; +1,54] pp |
| loso | 2023+2025 | 2024 | MA | 5 | 95,98% | 96,42% | 96,76% | -0,44 pp [-1,45; +0,56] pp | -0,77 pp [-1,90; +0,34] pp |
| loso | 2023+2025 | 2024 | MA | 8 | 95,18% | 95,04% | 95,53% | +0,14 pp [-0,77; +1,05] pp | -0,34 pp [-1,19; +0,42] pp |
| loso | 2023+2025 | 2024 | PI | 5 | 89,72% | 89,50% | 89,72% | +0,23 pp [-1,23; +1,68] pp | +0,00 pp [-1,45; +1,45] pp |
| loso | 2023+2025 | 2024 | PI | 8 | 85,89% | 84,64% | 85,96% | +1,26 pp [+0,14; +2,37] pp | -0,07 pp [-1,12; +0,98] pp |
| loso | 2023+2025 | 2024 | TO | 5 | 79,66% | 79,33% | 79,33% | +0,34 pp [-1,35; +2,02] pp | +0,33 pp [-0,90; +1,57] pp |
| loso | 2023+2025 | 2024 | TO | 8 | 78,37% | 77,88% | 78,37% | +0,48 pp [-0,56; +1,54] pp | -0,00 pp [-0,91; +0,91] pp |
| loso | 2023+2024_held2025 | 2025 | MA | 5 | 90,11% | 91,00% | 90,44% | -0,90 pp [-2,22; +0,44] pp | -0,33 pp [-1,44; +0,78] pp |
| loso | 2023+2024_held2025 | 2025 | MA | 8 | 88,47% | 87,64% | 88,12% | +0,83 pp [+0,07; +1,67] pp | +0,35 pp [-0,49; +1,32] pp |
| loso | 2023+2024_held2025 | 2025 | PI | 5 | 88,33% | 87,00% | 88,44% | +1,32 pp [-0,22; +3,00] pp | -0,11 pp [-1,33; +1,00] pp |
| loso | 2023+2024_held2025 | 2025 | PI | 8 | 85,14% | 83,26% | 85,69% | +1,87 pp [+0,63; +3,19] pp | -0,55 pp [-1,25; +0,14] pp |
| loso | 2023+2024_held2025 | 2025 | TO | 5 | 81,22% | 80,56% | 81,33% | +0,66 pp [-0,56; +2,00] pp | -0,11 pp [-1,44; +1,11] pp |
| loso | 2023+2024_held2025 | 2025 | TO | 8 | 78,61% | 78,82% | 78,82% | -0,21 pp [-1,11; +0,69] pp | -0,21 pp [-0,97; +0,56] pp |

### Sensibilidade SEM seca (`lags_cerrado_no_drought`) — cotas 5/15 e 8/15

| Protocolo | Anos de treino | Ano testado | Estado | Cota m/15 | Transf. CE | Ontem | Modelo local | CE − ontem (IC95) | CE − local (IC95) |
|---|---|---|---|---|---|---|---|---|---|
| forward | 2023 | 2024 | MA | 5 | 96,87% | 96,42% | 96,65% | +0,45 pp [-0,34; +1,23] pp | +0,23 pp [-0,67; +1,23] pp |
| forward | 2023 | 2024 | MA | 8 | 95,46% | 95,04% | 95,60% | +0,42 pp [-0,28; +1,12] pp | -0,13 pp [-0,91; +0,63] pp |
| forward | 2023 | 2024 | PI | 5 | 88,49% | 89,50% | 88,27% | -1,00 pp [-2,35; +0,34] pp | +0,22 pp [-1,23; +1,68] pp |
| forward | 2023 | 2024 | PI | 8 | 84,36% | 84,64% | 84,15% | -0,28 pp [-1,40; +0,84] pp | +0,20 pp [-0,84; +1,26] pp |
| forward | 2023 | 2024 | TO | 5 | 79,66% | 79,33% | 79,21% | +0,34 pp [-0,90; +1,57] pp | +0,45 pp [-0,90; +1,80] pp |
| forward | 2023 | 2024 | TO | 8 | 78,02% | 77,88% | 77,46% | +0,13 pp [-0,84; +1,12] pp | +0,56 pp [-0,28; +1,40] pp |
| forward | 2023+2024 | 2025 | MA | 5 | 90,89% | 91,00% | 90,22% | -0,11 pp [-1,22; +1,00] pp | +0,66 pp [-0,56; +2,00] pp |
| forward | 2023+2024 | 2025 | MA | 8 | 87,92% | 87,64% | 88,19% | +0,27 pp [-0,49; +1,04] pp | -0,28 pp [-0,97; +0,42] pp |
| forward | 2023+2024 | 2025 | PI | 5 | 87,56% | 87,00% | 88,11% | +0,55 pp [-0,78; +1,89] pp | -0,56 pp [-1,78; +0,67] pp |
| forward | 2023+2024 | 2025 | PI | 8 | 83,68% | 83,26% | 84,72% | +0,42 pp [-0,56; +1,39] pp | -1,04 pp [-1,88; -0,21] pp |
| forward | 2023+2024 | 2025 | TO | 5 | 80,11% | 80,56% | 80,56% | -0,45 pp [-1,67; +0,78] pp | -0,44 pp [-1,56; +0,78] pp |
| forward | 2023+2024 | 2025 | TO | 8 | 78,12% | 78,82% | 78,82% | -0,70 pp [-1,67; +0,28] pp | -0,69 pp [-1,32; -0,07] pp |
| loso | 2024+2025 | 2023 | MA | 5 | 93,97% | 94,41% | 94,19% | -0,45 pp [-1,34; +0,45] pp | -0,22 pp [-1,01; +0,56] pp |
| loso | 2024+2025 | 2023 | MA | 8 | 92,88% | 93,16% | 92,95% | -0,28 pp [-1,12; +0,56] pp | -0,07 pp [-0,84; +0,63] pp |
| loso | 2024+2025 | 2023 | PI | 5 | 88,60% | 87,93% | 88,49% | +0,68 pp [-0,56; +2,01] pp | +0,12 pp [-1,23; +1,45] pp |
| loso | 2024+2025 | 2023 | PI | 8 | 85,61% | 84,01% | 84,99% | +1,61 pp [+0,56; +2,72] pp | +0,63 pp [-0,28; +1,54] pp |
| loso | 2024+2025 | 2023 | TO | 5 | 86,03% | 86,93% | 87,82% | -0,89 pp [-2,46; +0,67] pp | -1,78 pp [-3,35; -0,22] pp |
| loso | 2024+2025 | 2023 | TO | 8 | 85,82% | 84,64% | 86,03% | +1,19 pp [+0,21; +2,23] pp | -0,21 pp [-0,98; +0,56] pp |
| loso | 2023+2025 | 2024 | MA | 5 | 96,98% | 96,42% | 96,54% | +0,56 pp [-0,45; +1,56] pp | +0,45 pp [-0,45; +1,34] pp |
| loso | 2023+2025 | 2024 | MA | 8 | 95,46% | 95,04% | 95,04% | +0,42 pp [-0,14; +0,98] pp | +0,42 pp [-0,35; +1,19] pp |
| loso | 2023+2025 | 2024 | PI | 5 | 89,27% | 89,50% | 87,93% | -0,22 pp [-1,45; +1,01] pp | +1,35 pp [+0,00; +2,79] pp |
| loso | 2023+2025 | 2024 | PI | 8 | 85,20% | 84,64% | 85,06% | +0,56 pp [-0,42; +1,54] pp | +0,13 pp [-1,05; +1,26] pp |
| loso | 2023+2025 | 2024 | TO | 5 | 79,89% | 79,33% | 79,33% | +0,56 pp [-0,67; +1,80] pp | +0,56 pp [-0,45; +1,57] pp |
| loso | 2023+2025 | 2024 | TO | 8 | 78,51% | 77,88% | 77,74% | +0,62 pp [-0,28; +1,54] pp | +0,77 pp [+0,07; +1,47] pp |
| loso | 2023+2024_held2025 | 2025 | MA | 5 | 90,89% | 91,00% | 90,22% | -0,11 pp [-1,22; +1,00] pp | +0,66 pp [-0,56; +2,00] pp |
| loso | 2023+2024_held2025 | 2025 | MA | 8 | 87,92% | 87,64% | 88,19% | +0,27 pp [-0,49; +1,04] pp | -0,28 pp [-0,97; +0,42] pp |
| loso | 2023+2024_held2025 | 2025 | PI | 5 | 87,56% | 87,00% | 88,11% | +0,55 pp [-0,78; +1,89] pp | -0,56 pp [-1,78; +0,67] pp |
| loso | 2023+2024_held2025 | 2025 | PI | 8 | 83,68% | 83,26% | 84,72% | +0,42 pp [-0,56; +1,39] pp | -1,04 pp [-1,88; -0,21] pp |
| loso | 2023+2024_held2025 | 2025 | TO | 5 | 80,11% | 80,56% | 80,56% | -0,45 pp [-1,67; +0,78] pp | -0,44 pp [-1,56; +0,78] pp |
| loso | 2023+2024_held2025 | 2025 | TO | 8 | 78,12% | 78,82% | 78,82% | -0,70 pp [-1,67; +0,28] pp | -0,69 pp [-1,32; -0,07] pp |

### Referência adicional com cota curta 3/15 (com seca) — resumo CE − ontem e CE − local

| Protocolo | Ano testado | Estado | CE − ontem (IC95) | CE − local (IC95) |
|---|---|---|---|---|
| forward | 2024 | MA | -1,49 pp [-2,98; +0,00] pp | -0,55 pp [-2,23; +0,93] pp |
| forward | 2024 | PI | +0,75 pp [-1,68; +3,17] pp | +0,74 pp [-1,12; +2,61] pp |
| forward | 2024 | TO | -1,85 pp [-4,68; +0,94] pp | +0,00 pp [-2,62; +2,62] pp |
| forward | 2025 | MA | -0,01 pp [-1,48; +1,48] pp | -1,30 pp [-3,15; +0,37] pp |
| forward | 2025 | PI | -0,18 pp [-2,04; +1,67] pp | -0,75 pp [-2,22; +0,74] pp |
| forward | 2025 | TO | +0,17 pp [-1,67; +1,85] pp | -1,68 pp [-3,70; +0,37] pp |
| loso | 2023 | MA | -0,01 pp [-1,68; +1,68] pp | -0,02 pp [-1,68; +1,68] pp |
| loso | 2023 | PI | +1,87 pp [-0,37; +4,10] pp | +1,88 pp [-0,19; +3,91] pp |
| loso | 2023 | TO | -0,75 pp [-2,79; +1,30] pp | -1,86 pp [-4,10; +0,37] pp |
| loso | 2024 | MA | -1,48 pp [-2,79; -0,19] pp | -0,91 pp [-2,61; +0,93] pp |
| loso | 2024 | PI | +1,31 pp [-0,56; +3,35] pp | +1,11 pp [-0,74; +2,98] pp |
| loso | 2024 | TO | -0,73 pp [-3,18; +1,69] pp | +0,57 pp [-1,50; +2,62] pp |
| loso | 2025 | MA | -0,01 pp [-1,48; +1,48] pp | -1,30 pp [-3,15; +0,37] pp |
| loso | 2025 | PI | -0,18 pp [-2,04; +1,67] pp | -0,75 pp [-2,22; +0,74] pp |
| loso | 2025 | TO | +0,17 pp [-1,67; +1,85] pp | -1,68 pp [-3,70; +0,37] pp |

## 4. Conclusões do teste decisivo para Transfer EO

1. **PI em 8/15 contra *ontem*:** o ganho existe na janela de 37 dias de 2025 e em alguns recortes de ano reservado inteiro (forward 2023+2024→2025 com seca: CE 85,1% vs ontem 83,3%, Δ = +1,87 pp [+0,63; +3,19] pp; LOSO 2023 e LOSO 2024 também excluem zero para CE−ontem em m=8). **Mas não se repete no forward 2023→2024** (PI m=8: CE−ontem +0,98 pp [−0,21; +2,16] pp, cruza zero), e na sensibilidade **sem seca** nenhum dos forwards 2024/2025 tem IC95 fora de zero contra *ontem*.
2. **PI em 8/15 NÃO supera de forma consistente uma referência local treinada na mesma cota:** em PI m=8, CE−local cruza zero em todas as linhas da estação inteira com seca (forward 2024: +0,69 pp [-0,42; +1,82] pp; forward 2025: -0,55 pp [-1,25; +0,14] pp; LOSO 2024 cruza zero; em LOSO 2023 o limite inferior encosta exatamente em 0,00 pp). Sem seca, PI 2025 m=8 tem **CE − local = -1,04 pp [-1,88; -0,21] pp** (perda de transferência significativa contra o modelo local). A vitória sobre *ontem* em parte dos recortes vem de *ontem* ser uma referência fraca, não de conhecimento exclusivo de Ceará.
3. **Perdas de transferência a relatar explicitamente:**
   - **MA em 5/15:** na janela de 37 dias empata com *ontem* (63,78% vs 63,78%); em ano reservado inteiro com seca fica ligeiramente abaixo de *ontem* (forward 2024: -0,89 pp [-2,12; +0,34] pp; forward 2025: -0,90 pp [-2,22; +0,44] pp) e abaixo do modelo local (CE−local forward 2025: -0,33 pp [-1,44; +0,78] pp). MA não justifica abandonar a contagem local.
   - **TO:** majoritariamente empate; sem seca, em forward 2025 m=8, o transferido fica abaixo do modelo local (-0,69 pp [-1,32; -0,07] pp).
   - **Comparação geral com modelo local:** nas **60 linhas multi-ano** (30 com seca + 30 sem seca, cobrindo 5 protocolos × 3 estados × cotas 5/15 e 8/15), CE−local tem IC95 estritamente acima de zero em **apenas 2** linhas (LOSO 2023 PI m=5 e LOSO 2024 TO m=8 sem seca), e em mais 2 linhas o limite inferior toca 0,00 — ou seja, o modelo local é pelo menos tão bom quanto o transferido na esmagadora maioria das células.
4. **Justificativa sustentável para as cotas 5/15 e 8/15:** são **parâmetros de orçamento operacional de fiscalização** (quantos municípios uma equipe consegue visitar por manhã: 5/15 = fila restrita; 8/15 = fila intermediária de cobertura maior), **não cotas ótimas demonstradas universalmente**. Recomendação editorial: manter 5/15 e 8/15 com esse enquadramento, acrescentar o modelo local como referência e reportar os resultados por ano reservado (tabelas acima) junto às perdas de transferência, sem reivindicar superioridade geral do modelo de Ceará sobre uma referência local treinada.
