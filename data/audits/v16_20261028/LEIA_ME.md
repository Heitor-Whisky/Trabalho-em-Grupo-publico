# v16: painel contábil com a Rumo Logística e as correções (Fases 4 e 5, 28 e 29/10/2026)

A Rumo Logística Operadora Multimodal S.A. (BR_CVM_023450) entra no painel contábil, por decisão do pesquisador no plano v16. Foi ela que
absorveu a ALL (BR_CVM_017450, depois Rumo S.A.) por incorporação de ações em 01/04/2015, e depois foi incorporada pela própria Rumo S.A.
no fim de 2016. Esta pasta prepara os insumos e as configurações da rodada contábil completa da Fase 5 e confere o resultado num piloto.
Nada das versões anteriores é editado.

## Passos

| Passo | Script | Resultado |
|---|---|---|
| Universo | [montar_universo_v16.py](../../research/round19/montar_universo_v16.py) | `data/research/round19`: seleção com 429 companhias, universo (marca `new_v16`), referência (complemento no molde da Rumo S.A.) e janelas de ticker (RUMO3) |
| Fontes | [preparar_v16.py](preparar_v16.py) `fontes` | as 6 ZIPs anuais com documento da companhia; o método reproduz o round5 congelado do GATE em todas; 12 documentos e 23.988 linhas |
| Projeção | `projecao` | o código de projeção, com as configurações da v15.1, reproduz no GATE as contas candidatas congeladas (5.828, 14.020 e 19.812 linhas, idênticas); a companhia projeta 396, 922 e 1.434 linhas |
| Anexos | `anexos` | contas candidatas, documentos e controles v11 (1.488 linhas da companhia, catálogo v6 e política de controle da v15); configurações das etapas e das rodadas PIT, ICPC 09 e reapresentada |
| Piloto | `piloto`, [rodar_piloto_v16.sh](rodar_piloto_v16.sh), [conferir_piloto_v16.py](conferir_piloto_v16.py) | PIT do GATE e da companhia, regeneração e reintegração |

**Onde a companhia é anexada.** Em todos os casos, as linhas dela entram depois das linhas anteriores, que não mudam (conferido):

- **PIT e ICPC 09:** os insumos da v15.1.
- **Reapresentado:** os insumos da v15, que não têm as versões do RAD. As configurações das etapas da v15 e da v15.1 diferem só no caminho dos documentos.
- **Saída das rodadas:** `C:/motor_execucoes/v16_20261028`.

As chaves das correções da Fase 1 entram nas configurações na Fase 5 (seção abaixo).

## Piloto: o código de hoje não deriva no motor

Resultado em `conferencia_piloto_v16.json`:

- **GATE:** as 27.900 células das três companhias são idênticas às do painel reintegrado da v15.1, nas 66 colunas e nas mesmas chaves.
  É a primeira prova sobre o risco de deriva de código do plano. A rodada v16 roda num código diferente do da v15.1, por causa das
  mudanças da v15.5 e das Fases 2 e 3.
- **Rumo Logística:** passa pelo motor com os 12 documentos, de 2013-12-31 a 2016-09-30. São 1.800 células, das quais 1.091 têm valor.
- **Comparação das listas:** a conferência compara as colunas de lista pelo conteúdo. Uma coluna sem nenhum elemento no piloto sai
  como `List(Null)`, e a mesma coluna sai como `List(String)` na rodada completa.

## Limites

- **Cancelamento antes do último pregão.** O registro da companhia na CVM foi cancelado em 19/12/2016 ("elisão por incorporação"),
  mas o ISIN BRRUMOACNOR3 negociou até 10/03/2017. A janela do papel segue o ISIN, como as janelas D1 da v12.
- **Conversão RUMO3 → RAIL3, documentada em 28/10/2026.** Os documentos foram baixados do IPE da CVM com autorização do pesquisador:
  - o fato relevante de 30/11/2016 dá a relação de 1 para 1;
  - o aviso de 30/12/2016 dá a eficácia em 31/12/2016;
  - o comunicado de 07/03/2017 dá o último pregão da RUMO3 em 10/03/2017 e a RAIL3 a partir de 13/03/2017.

  A emenda entra no beta da RAIL3 pela correção 5 da Fase 5. Os detalhes estão em
  [sucessao_rumo3_rail3.json](../formacao_v16_20261028/sucessao_rumo3_rail3.json).
- **ITR 2026 da TIM.** Os pacotes do RAD dos ITR 156650 e 159696 estão em `tim_itr_2026/`, com `fontes.json`, para a correção 4
  da Fase 5.
- **Sem capitalização documental.** A companhia não tem capitalização documental (FF3), então fica com B/M nulo e fora do conjunto
  mercado.

## Fase 5: rodada completa e comparador (29/10/2026)

**Configurações.** O `preparar_v16.py` liga, nas configurações das etapas, as chaves das correções:

- **Correção 1:** `method_invariant_cash_flow_totals.effective_scope`.
- **Correção 3:** `deferred_knowledge.replaced_windows_all_rows`.
- **Correção 7:** `prior_year_balance_zero_comparative_rules`.

As outras correções entram como dados, por `curadoria()`:

- **Correção 4 e decisão 1 da Fase 1:** entradas da política de escopo (`scope_policy_v16.json`), lidas no PDF. A correção 4 é o ITR 2026 da TIM; a decisão 1 é o crescimento pelo comparativo individual da TIM S.A. em 2021 e da Unicasa no 2T13.
- **Comparativos zerados da primeira consolidação:** a varredura `varrer_comparativos_zerados_v16.py` achou 85 documentos de 29 companhias. Eles entram no catálogo documental v7 (`documentary_control_rules_v7.json`) em dois blocos:
  - 1.575 regras `REVIEWED_COMPARATIVE_*`, conferidas no PDF;
  - 12.683 regras `MECHANICAL_ZERO_COMPARATIVE_*`, mecânicas.

  A política de escopo v16 tem 17 entradas novas, das quais 11 vêm do bloco mecânico.

**Rodada** ([rodar_v16.sh](rodar_v16.sh), log `rodar_v16.log`): PIT, reapresentado e ICPC 09 em `C:/motor_execucoes/v16_20261028`, de 07:25 a 10:21, cada etapa na primeira tentativa.

- A primeira rodada (28/10, 21:59 a 00:59) foi descartada. Ela mostrou que as regras do bloco mecânico desligavam a regra da v14 do saldo individual do ano anterior, o que tirava da base 6 linhas por falta do ativo médio. Daí a correção 7.
- As saídas e os logs da primeira rodada estão em `C:/motor_execucoes/v16_rodada1_20261029` e nos `*_rodada1.log` desta pasta.
- [copiar_para_o_projeto.py](copiar_para_o_projeto.py) copiou 493 arquivos para esta pasta, todos conferidos por sha256 (`copia_para_o_projeto.json`).

**Comparador v16 × v15.1** ([comparar_v16_v15_1.py](comparar_v16_v15_1.py), saída `comparacao_v16_v15_1.json`):

- **PIT:** 1.348 células diferentes, de 31 companhias, todas com causa.

  | Causa | Células |
  |---|---:|
  | `comparativo_zerado_mecanico` | 1.046 |
  | `curadoria_pdf` com `comparativo_zerado_mecanico` | 165 |
  | `curadoria_pdf` | 88 |
  | `invariancia_escopo_efetivo` | 42 |
  | `invariancia_escopo_efetivo` com `comparativo_zerado_mecanico` | 5 |
  | `janela_substituida` (JBS) | 2 |

- **Reapresentado:** 1.950 células, de 29 companhias, também todas com causa.
- **ICPC 09:** nenhuma célula de variável muda. Mudam só as duas colunas da política de escopo (`scope_policy_version` e `scope_policy_sha256`), porque a política tem outro sha.
- **Linhas novas:** só as da Rumo Logística (12 no PIT e no ICPC 09, 15 no reapresentado).
- A lista das mudanças admitidas é fechada: cada causa vem das trilhas do próprio painel (regras e entradas aplicadas), não da diferença.

**Release** ([painel/release_panel_v16.json](painel/release_panel_v16.json)): passou na primeira tentativa, com 19.229 observações de 429 companhias e a marca `new_v16`.

- O Excel `PAINEL_FUNDAMENTOS_MESTRADO_v16.xlsx` sai à parte: `python -m marketdata.exporting.documented data/exports/v16_20261028/exportacao_documentada.json`. O log fica em `painel/excel_painel_v16.log`.
- O Excel fica fora do git, como o da v15.1.

**Como rejeitar o bloco mecânico.** É preciso tirar as regras `MECHANICAL_ZERO_COMPARATIVE_*` e as 11 entradas mecânicas da política de escopo, e depois refazer esta rodada, cerca de 3 horas. Não é uma chave da base.
