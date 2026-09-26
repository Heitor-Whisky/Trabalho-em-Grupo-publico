# Cenário flexível de fundamentos

As opções são externas e optativas. A ausência das opções conserva o contrato
anterior. O cenário não sobrescreve a candidata v4 nem converte hipóteses em
comprovação documental.

## Conciliação proporcional à escala

Na política de comparabilidade, `comparison_allowance` admite:

```json
{"mode":"source_scale_absolute","version":"research-scale4-v1","source_units":4}
```

O limite de pesquisa é quatro unidades da escala original mais grosseira dos
operandos: UNIDADE = R$ 4; MIL = R$ 4.000; MILHAO = R$ 4.000.000. Aplica-se uma
vez à comparação, não quatro vezes por operando. Não deriva da formatação do
Excel nem de um percentual do valor. Um limite documental já comprovado continua
disponível: utiliza-se o maior entre ele e o limite explicitamente configurado,
sem somá-los. A convenção não afirma que a publicação arredondou dessa maneira.
Como o limite é absoluto, uma diferença aceita pode ser proporcionalmente grande
quando o valor da conta é pequeno. A magnitude original fica na linhagem; não há
um percentual adicional oculto nem substituição de ausências por zero.

Escala desconhecida, valor indisponível, moeda/entidade/escopo incompatíveis,
publicação posterior ou origem não identificada impedem o uso da tolerância.
`display_unit_brl` somente pode substituir a escala estruturada quando há
evidência documental identificada, datada e disponível no corte. O quantum de
arredondamento não é automaticamente convertido em unidade de apresentação.

Os valores originais não mudam. Os resultados conservam a política, versão,
assinatura, limite, motivo e origens das comparações. Diferença tolerada não é
valor imputado nem autorização para somar contas sobrepostas. A tolerância não
transforma uma parcela de construção própria em zero ou em ausência de D&A
capitalizada; essa incerteza pertence à variante estimada.

A mesma opção pode ser passada a `AccountingControls(policy=...)` para
conciliações de contas no mesmo documento. O resultado registra limite e motivo.
Caches de controles não são reaproveitados como se a nova política já tivesse
sido aplicada: o tratamento precisa ser recalculado com as regras documentais e
a disponibilidade histórica originais. Diferenças não reproduzidas exigem
investigação; uma mudança de cache não autoriza apagar restrições documentais.

## Nomenclatura

`description_normalization: nfd_lower_accent_whitespace_v2` acrescenta
equivalência de acentos à normalização de caixa e espaços. O mesmo algoritmo é
utilizado na projeção do cache, mapeamento e comparação de bases. Código,
hierarquia, conceito, período, escopo e sinal continuam controlados. Não remove
palavras como “líquido”, “empresas” ou “arrendamento”, nem sinal negativo.
Sinônimos econômicos e alterações de composição exigem mapeamento externo.

## EBITDA estimado separado

O dicionário pode habilitar:

```json
{"estimated_ebitda":{"enabled":true,"version":"reported-dda-scope-estimate-v1",
"source_priority":["dda_dva","dda_dfc_candidate"]}}
```

Novos campos: `dda_estimated_quarter`, `dda_estimated_ttm`,
`ebitda_estimated_quarter`, `ebitda_estimated_ttm`, `ebitda_margin_estimated` e
`net_debt_ebitda_estimated_{identified,with_leases,without_leases}`.

EBITDA estimado = EBIT + uma única fonte reportada de D&A, normalizada conforme
o sinal do mapeamento. Preserva zeros explícitos e prejuízos; não usa valor
absoluto indiscriminadamente. Não soma DFC e DVA, nem acrescenta novamente direito
de uso já incluído. Uma diferença explicada pelo componente separado de direito
de uso é identificada, sem alterar o total escolhido.

Se o componente validado existe, sua evidência é preservada. Quando apenas a
abrangência da D&A é incerta, a estimativa registra as verificações pendentes de
capitalização e operações continuadas. Conflitos de valores, sobreposição,
períodos incompatíveis e divergências conhecidas entre DFC/DVA além do limite
continuam bloqueados. A hipótese acompanha margens e múltiplos dependentes.
Os campos validados e divulgados não são preenchidos pela estimativa.

## TTM e série histórica

Quatro fluxos trimestrais consecutivos, válidos e compatíveis no mesmo corte
formam o TTM. Datas distintas de publicação não impedem a soma. Valores do painel
em quatro cortes históricos diferentes precisam ser reavaliados no corte da
observação: versões e comparativos podem ter mudado. A existência de uma soma
aritmética não resolve uma contradição material com outra rota válida.

Total anual exato e anual anterior + acumulado atual − comparativo permanecem
alternativas. Posições não são somadas, e TTM de margem, ROIC ou outro quociente
não é a soma dos quatro quocientes trimestrais. Coerência com a série histórica
é diagnóstico, não prova automática de abrangência ou filtro de outliers.

CLI e interface compartilham `derived_regeneration`, `ResearchConventions` e o
exportador documentado. Código, política e dicionário integram as assinaturas:
uma alteração exige saída nova, sem aproveitar checkpoints incompatíveis.
