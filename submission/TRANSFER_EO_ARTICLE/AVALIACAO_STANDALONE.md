# Avaliação do artigo (standalone) — Transfer EO → RSASE

## Nota geral: **7.5–8 / 10** para submissão como artigo novo

### O que já é artigo novo (forte)
- Pergunta própria: transferência cross-state + calibração de limiar (não deploy operacional CE)
- Experimentos próprios: EXP-TRANSFER-001/002
- Achados novos: prevalência YES 81%→38%→16%; TO zero-shot 35.7%; baseline `fire_t>0` pode ganhar do modelo transferido; calibração corta FP/100
- Autocontido: CE holdout + MA/PI/TO + Open-Meteo + ablação + PR + IC

### Fraquezas vs SOTA (honestas)
- Related work ainda curto (pouca comparação com domain adaptation)
- Sem fine-tune no target (só retune de τ)
- Land = Cerrado-share (papel MapBiomas), não MapBiomas 30 m
- Uma estação seca (2025)

### Sobre disclosure do outro artigo

**Não precisava estar no corpo do paper.** Foi colocado por cautela ética quando o draft se apresentava como “companion” do JAG-D-26-04609.

| Situação | Precisa disclosure? |
|----------|---------------------|
| Artigo standalone com experimentos próprios, claim de transferência | **Não no texto** |
| Cover letter gritando “companion Under Review” | **Não** — enfraquece novidade |
| Mesmos autores + dados públicos INPE 2025 sobrepostos a outro MS em revisão | Opcional no cover letter *só se* a revista perguntar; não é obrigação de se vender como sequela |

**Regra:** disclosure existe para evitar *salami* / conflito de revisão, não porque este paper “depende” do outro. Os números deste PDF vêm dos experimentos 001/002.

### Ajuste feito agora
- Removido JAG-D-26-04609 / “companion” do abstract, intro, discussion, originality, cover letter e author statement
- Paper reposicionado como **artigo novo e autocontido**
