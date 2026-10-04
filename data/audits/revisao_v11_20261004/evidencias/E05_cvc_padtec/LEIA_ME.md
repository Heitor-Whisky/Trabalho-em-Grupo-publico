# E05 — CVC e Padtec: regras documentais propostas (não aplicadas)

## O que foi feito

1. **Fontes primárias.** Pacotes originais do ENET/CVM de 7 documentos, baixados na tentativa anterior e reaproveitados aqui. Os 56 registros de `fontes.json` foram conferidos pelo sha256, sem divergência; os 7 ZIPs somam 50,6 MB. De cada pacote foram extraídos:
   - o XML estruturado entregue pela companhia;
   - o formulário renderizado pela CVM;
   - os PDFs anexados (notas e release).

   As páginas citadas estão em `paginas/`.
2. **Conferência mecânica** (`propor_regras.py`). O XML original foi comparado, conta a conta, com as linhas liberadas que alimentam o painel e são idênticas. Os valores das notas e dos anexos também foram conferidos contra o XML.
3. **Regras novas** no formato exato do `documentary_control_rules_v2.json` (mesmas chaves e na mesma ordem dos precedentes `DOC-140549`, `DOC-107648` e `SCALE-V4`), gravadas em `regras_propostas.json`.
4. **Simulação** com `AccountingControls` sobre as linhas das duas companhias, rodada duas vezes: com o catálogo v2 e com a proposta.
   - O v2 reproduz os controles congelados (`account_controls_reviewed_v5`): 1.043 linhas comuns idênticas.
   - A única diferença é de formato: a chave `control_warnings`, mais nova, foi ignorada na comparação.
5. `gerar_resultado.py` monta o `resultado.json`.

Os dois scripts rodam da raiz do projeto e só gravam nesta pasta.

## Documentos e datas de disponibilidade

A data de disponibilidade é o recebimento na CVM (`documents_v10g.filing_date`).

| Doc. | Companhia | Documento | Disponível em | Formações afetadas |
|---|---|---|---|---|
| 112557 | CVC | DFP 2021 v1 | 2022-03-15 | 2022-03-31 a 2022-12-31 |
| 114651 | CVC | ITR 1T22 | 2022-05-10 | 2022-06-30 |
| 119365 | CVC | ITR 2T22 | 2022-08-09 | 2022-09-30 |
| 121454 | CVC | ITR 3T22 | 2022-11-08 | 2022-12-31 |
| 124434 | CVC | DFP 2022 **v2** | 2023-03-21 | 2023-03-31 a 2023-12-31 (pelo 3.11 anual de 2022) |
| 145753 | Padtec | DFP 2024 | 2025-03-25 | 2025-03-31 a 2025-12-31 |
| 154916 | Padtec | DFP 2025 | 2026-02-25 | 2026-03-31 e 2026-06-30 |

A DFP 2023 da CVC (135166) e os ITRs de 2023 estão corretos, com 3.09 = 3.11. As formações de 2023 dependem apenas do 3.11 anual de 2022.

## Achados e decisões

### CVC (23 regras)

**Achado.** Em 28 colunas conferidas, o XML original tem 3.10 = 3.10.01 = 3.10.02 = 0 e 3.07 + 3.08 = 3.11 com diferença exata de zero. Em 23 dessas colunas (12 consolidadas e 11 individuais), 3.09 vem zerado.

As notas confirmam esses números:
- nota de segmentos: prejuízo antes do IR, IR e prejuízo do período;
- nota de prejuízo por ação: prejuízo atribuível, igual ao 3.11 individual.

Nenhuma das notas tem linha de operações descontinuadas. Exemplo, DFP 2021: −545.304 + 58.662 = −486.642 mil.

**Decisão: corrigir.** Cada regra `DOC-…` (`source_value_inconsistency`) leva 3.09 ao valor do 3.11 da mesma coluna. Pela identidade do modelo CVM (3.11 = 3.09 + 3.10) e com 3.10 = 0, os dois têm de ser iguais.

**Por que corrigir em vez de restringir.** Restringir o 3.09 também liberaria o 3.11, mas deixaria o 3.09 nulo para sempre numa companhia sem operações descontinuadas. Nenhuma variável do painel usa o 3.09.

**Resultado da simulação.** Os três controles da DRE passam e 115 linhas saem de `accounting_reconciliation_divergence`.

### Padtec (14 regras, 11 regras do v2 substituídas)

**Achado.** O formulário declara escala UNIDADE (`CodigoEscalaMoeda=1`), mas o anexo diz "milhares de reais". Valores confirmados no anexo:

| Item | Valor (R$ mil) |
|---|---|
| 3.11 consolidado 2024 | −27.838 |
| 3.11 consolidado 2025 | 6.961 |
| 3.11 individual 2024 | −27.809 |
| 3.11 individual 2025 | 7.002 |
| Ativo total consolidado em 31/12/2023 (coluna "reapresentado", igual ao da DFP 2023) | 516.506 |
| Ativo total consolidado em 31/12/2024 | 719.682 |

Os releases confirmam o resultado: "prejuízo de R$ 27,8 milhões em 2024" e "resultado líquido de R$ 6,9 milhões" em 2025.

**Decisão: corrigir.**
- **11 regras `SCALE-V11-<canonical_id>`** (fator `1E+3`, `corrected_scale` MIL). Cada uma substitui a restrição `SCALE-V4` do mesmo seletor; manter as duas geraria `correction_rule_conflict`.
- **3 regras `DOC-`** para o 3.11.01 consolidado, que vem zerado no formulário. O anexo imprime "Acionistas controladores" com o mesmo valor do 3.11 e não tem linha de não controladores.

**Por que as regras do 3.11.01 são necessárias.** Sem elas, o controle `income_attribution` diverge e derruba o 3.11 corrigido. A simulação mostrou isso.

### Efeito nas 14 formações

Todas as linhas de que o lucro TTM (e, nas DFPs, o ativo médio) depende ficam disponíveis até a data de formação. A simulação não gerou conflito nem divergência. O motor recalcula os valores; os abaixo foram calculados com os números documentados:

- **CVC:** lucro TTM entre −571.975 e −394.581 mil.
- **Padtec:** −27.838 mil (2025-03-31) e 6.961 mil (2026-03-31). O ativo comparativo é 516.506 e 719.682 mil, respectivamente.

## Limitações e pendências

- **Nada foi aplicado.** Para aplicar:
  - copiar a proposta para `data/audits/v11_20261004/regras_v11/`;
  - montar o catálogo v3: o v2 sem as 11 regras listadas em `supersedes_rule_ids`, mais as 37 regras novas;
  - rodar `preparar_v11.py anexos` e a rodada v11.

  A entrada efetiva das linhas, até +8 CVC e +6 Padtec, depende dos demais filtros.
- **Bloqueio na aplicação: o portão de `preparar_v11.anexos()`.** Esse portão compara, por igualdade estrita, os controles recalculados com o v2 e o `account_controls_reviewed_v5`. Para CVC e Padtec ele vai acusar erro mesmo sem estas regras, por três motivos:
  - o congelado guarda só as linhas tocadas: 9.577 linhas intactas da simulação não estão nele;
  - o congelado inclui 1.494 linhas restritas por `SCALE-V4` em contas fora das equações, que `controls_for` não carrega;
  - as linhas antigas não têm a chave `control_warnings`.

  A comparação de `propor_regras.py` trata esses três pontos e dá 1.043 linhas iguais e nenhuma diferença. O portão precisa comparar do mesmo jeito; o código não foi alterado.
- **Padtec: outras contas continuam restritas pelo v2.** Ficam fora desta proposta a receita, o EBIT, 3.07–3.09, o FCO, os passivos e o PL comparativos e o balanço individual. Por isso o crescimento de receita (2025-03-31 e 2026-03-31), o giro do ativo e o FCO/ativo seguem NA. São regressoras não obrigatórias.
- **CVC: versão da DFP 2022.** Os dados abertos guardam só a versão 2 (124434). A versão 1 não está disponível.
- **Trimestres de 2021 (CVC).** Calculado como acumulado menos acumulado do ITR anterior, o trimestre difere do reportado em 1 mil nos dois escopos, por arredondamento da companhia. Cada regra usa o 3.11 da própria coluna.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `regras_propostas.json` | As 37 regras propostas e as 11 regras do v2 a substituir |
| `conferencia_cvc.csv` | Conferência do XML e das notas, por coluna |
| `conferencia_padtec.csv` | XML × anexo e regra substituída, por linha |
| `simulacao_controles.csv` | Estado de cada linha com o v2 e com a proposta |
| `simulacao_checks.csv` | Controles da DRE e do balanço, por documento e coluna |
| `dependencias_formacao.csv` | Linhas de que cada formação depende |
| `simulacao_resumo.json` | Resumo da simulação |
| `propor_regras.log` | Saída da execução |
| `resultado.json` | Resultado estruturado (mesmo conteúdo do retorno) |
| `fontes/` | Pacotes ENET e arquivos extraídos |
| `paginas/` | Páginas citadas, em PNG |
