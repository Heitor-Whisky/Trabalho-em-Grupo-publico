# Painel de fundamentos v10d (02/10/2026)

Abra [PAINEL_FUNDAMENTOS_MESTRADO_v10d.xlsx](../../../PAINEL_FUNDAMENTOS_MESTRADO_v10d.xlsx), aba **Painel**. O arquivo canônico é [painel_fundamentos.parquet](painel_fundamentos.parquet).

São as mesmas 277 companhias e 14.106 observações (2011T1–2025T4).

**Receita, EBIT, lucros, FCO, ativo, PL e dívida identificada são idênticos à v10b.** O script de entrega confere coluna a coluna todas as variáveis que a v10d não deveria mudar. As lacunas internas dessas variáveis também são as mesmas 11.042.

A v10d é a [v10c](../v10c_20261001/LEIA_ME_V10C.md) com indicadores adicionais, crescimentos novos e duas rodadas novas, PIT e reapresentada.

## O que mudou

**1. EBITDA.** O D&A da DVA (7.04.01) passa a ser aceito quando a receita de construção de ativos próprios (7.01.03) não é zero, desde que o D&A seja igual ao somado de volta na DFC.
- **Por que funciona:** a DFC pelo método indireto soma de volta só o D&A que passou pelo resultado. Se ela bate com a DVA, a DVA não traz depreciação capitalizada.
- **Evidência de validação:** nas células que já eram aprovadas na v10b, os dois coincidem em 98,6% dos casos.
- **Rótulo:** a origem fica em `ebitda_ttm__dda_scope` (`validado` ou `confirmado_pela_dfc`), e a hipótese aparece na linhagem.
- **Por que não a hipótese do plano:** tratar a linha 7.01.03 ausente como zero recuperaria praticamente nada, porque ela existe e não é zero em quase todos os bloqueios.
- **Exemplos:** Petrobras 2024 tem EBITDA TTM de R$ 204,2 bi e Suzano 2023, de R$ 19,5 bi; ambos estavam bloqueados e foram confirmados pela DFC.

**2. Capex e FCL.**
- **Catálogo de rótulos v2:** gerado por regras explícitas a partir do censo dos rótulos do grupo de investimentos da DFC nas 277 companhias, incluindo 2010.
  - Acrescenta 71 rótulos de imobilizado, 87 de intangível e 64 combinados.
  - Nos rótulos já revisados à mão, as regras reproduzem a lista v1 sem nenhuma divergência.
  - Detalhe: [catalogo_rotulos_v2.csv](../../audits/v10d_20261001/catalogo_rotulos_v2.csv).
- **Intangível zero por ausência:** quando o grupo de investimentos do documento não tem nenhuma linha de intangível, o intangível do Capex é zero. Fica rotulado em `capex_ttm__intangible = zero_por_ausencia_de_linha`.
- **Capex ampliado, em coluna separada (`capex_extended_ttm`):** soma imobilizado, intangível, propriedade para investimento, ativos biológicos e ativos de contrato ou financeiros da concessão. A origem dos itens ampliados fica em `capex_extended_ttm__extended_items`. O Capex principal continua sendo imobilizado mais intangível.

**3. Arrendamentos e dívida líquida.**
- **`lease_liabilities_identified`:** passivo de arrendamento total, dentro e fora das linhas de empréstimo.
- **`net_debt_without_leases`:** dívida líquida sem arrendamentos.
- **Correções:** o rótulo antigo das contas fixas de arrendamento ("Financiamento por Arrendamento Financeiro") passou a ser reconhecido, e entraram 113 rótulos de passivo de arrendamento fora dos empréstimos.
- **Fora da dívida, zero por ausência:** quando não há nenhuma linha de arrendamento no passivo fora dos empréstimos, esse valor é zero, rotulado em `lease_liabilities_identified__outside`.
- **`lease_regime`:** `cpc06_r1_arrendamento_financeiro` antes do IFRS 16 e `ifrs16_todos_arrendamentos` a partir do exercício iniciado em 2019. Antes de 2019 o passivo de arrendamento é só o financeiro, então as duas fases não são o mesmo escopo.

**4. Crescimentos novos.**
- **No corte, com base contábil verificada:** `ebit_ttm_yoy`, `net_income_total_ttm_yoy` e `cfo_ttm_yoy`, como o `revenue_ttm_yoy`.
- **No mesmo documento:** `<var>_quarter_yoy_same_doc` (trimestre contra o mesmo trimestre do ano anterior) e `<var>_ytd_yoy_same_doc` (acumulado no ano contra o do ano anterior), para receita, EBIT, lucro total e FCO.
- **Em base única para as quatro variáveis:** `<var>_ttm_yoy_single_basis`, com `__basis` e `__fallback_reason`. É a regra da v10c estendida: o reapresentado com base verificada e, se não houver, o crescimento no corte do PIT. Nunca divide níveis de bases contábeis diferentes.
- **Sinalizações do crescimento entre observações (`*_ttm_yoy_panel`):** `__prior_restated` e `__prior_restatement_pct` no PIT; `_restated__basis_alert` no reapresentado.
- **`growth_standard_adoption_alert`:** marca crescimentos que atravessam a adoção do IFRS 9 e IFRS 15 (2018) ou do IFRS 16 (2019), anos em que os comparativos podem não ter sido reapresentados.

**5. Variante reapresentada refeita.** No modo reapresentado, quando mais de um documento publica a mesma janela, vence o demonstrativo mais recente (data de referência) e, no empate, o arquivado por último.
- **Exemplo:** antes, o DFP 2011 da São Paulo Turismo, reapresentado em 2014, vencia o comparativo do DFP 2012. Agora o crescimento de 2012 dá +3,7%, o mesmo do DFP 2012, e não −0,9%.
- **Alcance contra a v10c:** 135 células principais mudam, todas por essa regra; 124 envolvem documentos reapresentados tardiamente. As outras 11 são saldos de dezembro: na v10c vencia o comparativo de um ITR do ano seguinte reapresentado depois do DFP; agora vence o DFP, o demonstrativo mais recente.

## Resultado (base completa, 14.106 observações)

| Variável | v10b | v10d | Cobertura v10d |
|---|---:|---:|---:|
| EBITDA TTM | 7.639 | **8.604** | 61,0% |
| EBITDA do trimestre | 8.549 | **9.608** | 68,1% |
| Capex TTM | 4.189 | **6.823** | 48,4% |
| Capex do trimestre | 4.400 | **7.567** | 53,6% |
| FCL TTM | 4.171 | **6.799** | 48,2% |
| Capex ampliado TTM | — | 5.922 | 42,0% |
| Passivo de arrendamento | 1.821 | **13.862** | 98,3% |
| Dívida líquida sem arrendamentos | 6.584 | **13.841** | 98,1% |
| Crescimento no corte: EBIT / lucro total / FCO | — | 8.819 / 8.444 / 7.853 | 62,5% / 59,9% / 55,7% |
| Crescimento em base única: receita / EBIT / lucro / FCO | — | 11.036 / 9.371 / 8.767 / 8.730 | 78,2% / 66,4% / 62,2% / 61,9% |
| Acumulado no ano, mesmo documento: receita / EBIT / lucro / FCO | — | 13.478 / 11.588 / 10.260 / 10.386 | 95,5% / 82,1% / 72,7% / 73,6% |
| Trimestre, mesmo documento: receita / EBIT / lucro / FCO | — | 10.056 / 8.602 / 7.617 / 2.328 | 71,3% / 61,0% / 54,0% / 16,5% |

- **Companhias com valor:** com Capex TTM, de 143 para 242; com EBITDA TTM, de 232 para 259.
- **FCO do trimestre no mesmo documento:** a cobertura é baixa porque a DFC dos ITRs é só acumulada no ano. O trimestre isolado só existe no 1º trimestre; para o FCO, use o acumulado no ano.

**Quanto cada hipótese rotulada responde, nos valores do painel**

| Variável | Sem hipótese nova | Com hipótese nova |
|---|---:|---:|
| EBITDA TTM | 7.639 (`validado`) | 965 (`confirmado_pela_dfc`) |
| Capex TTM | 6.207 (intangível reportado) | 616 (intangível `zero_por_ausencia_de_linha`) |
| Capex ampliado TTM | 618 (itens reportados) | 5.304 (itens zero por ausência) |
| Passivo de arrendamento | 3.173 (fora da dívida reportado) | 10.689 (fora da dívida zero por ausência) |

O ganho de Capex vem principalmente do catálogo de rótulos: são 2.635 valores novos, dos quais só 616 dependem do intangível zero.

## Verificações

| Trava | Resultado |
|---|---|
| Variáveis que não deveriam mudar idênticas à v10b (todas as colunas numéricas fora das famílias D&A, EBITDA, Capex, FCL, arrendamento e derivados) | ok |
| Lacunas internas das variáveis da v10b | 11.042 → 11.042 |
| Trava contra a v10b (valores perdidos, novas lacunas internas, causas) | ok, 0 falhas, com 35 reclassificações justificadas em [reclassificacoes.csv](../../audits/v10d_20261001/reclassificacoes.csv) |
| Lacunas internas sem causa mapeada (PIT, 22.876 no total, incluindo os crescimentos novos) | 0 |
| Lacunas internas sem causa mapeada (reapresentado, 26.570 no total) | 0 |
| Testes automatizados | 766 passando, 7 deles das rotas novas |

- **Reclassificações (R4):** são 35 células em 3 companhias com ano fiscal não civil ou transição de exercício. Só a causa da lacuna muda, por causa da correção do diagnóstico feita na v10c; valor, estado e motivos são os mesmos.
- **Perdas (6 células):** os rótulos novos passaram a enxergar linhas que antes não apareciam, e as checagens existentes bloqueiam por cautela:
  - Capex/FCL da 020648 em 2012T2: reapresentação sem ponte entre documentos;
  - capital investido da 020354, em 3 células: definição de conta que muda entre períodos.
- **Correções:** 139 valores de arrendamento fora da dívida, em 17 companhias, sobem. Agora entram as duas linhas (curto e longo prazo), e a v10b só reconhecia uma delas.

## Limites

- **Hipóteses por ausência de linha.** Intangível, itens ampliados e arrendamento fora da dívida são assumidos zero quando nenhuma linha do documento casa com um padrão amplo de palavras. Uma linha com rótulo inesperado ainda pode escapar. Todo valor nessa situação está rotulado.
- **EBITDA confirmado pela DFC.** Supõe que a DFC soma de volta apenas o D&A reconhecido no resultado; as notas explicativas não foram revisadas.
- **Crescimento no mesmo documento.**
  - Em 2018 e 2019, os comparativos podem não estar reapresentados (ver `growth_standard_adoption_alert`).
  - O crescimento do trimestre não existe no 4º trimestre, porque o DFP não traz o trimestre isolado.
  - No modo reapresentado, essas variáveis ficam nulas por definição.
- **Denominadores não positivos.** Crescimentos com ano anterior zero ou negativo ficam nulos, sem reparo por valor absoluto. Isso pesa no lucro e no FCO.
- **Ordenação no reapresentado.** Vence o demonstrativo mais recente. Uma reapresentação tardia de um documento antigo pode trazer correções que o demonstrativo seguinte não incorporou; a regra prioriza a base do demonstrativo mais recente, coerente com o uso da variante para comparar níveis.
- **Critério de reapresentação tardia.** A salvaguarda do crescimento em base única (`reapresentacao_tardia_do_documento`) compara cada documento só com o documento do mesmo tipo do ano seguinte. Um ITR reapresentado depois do DFP, por exemplo, não entra nesse critério; a ordenação do reapresentado já trata esse caso nos níveis.
- **ST_CONTA_FIXA.** Não foi incorporado: só 43 lacunas internas se devem a rótulo, abaixo do limite de 100 combinado no plano.
- **Excel.** As abas Cobertura, Lacunas e Comparação descrevem o PIT. A aba PIT x reapresentado resume as variáveis com coluna `*_restated`.

## Execução

- **Travamento em 02/10/2026:** duas rodadas pesadas rodaram ao mesmo tempo e esgotaram a memória da máquina.
- **Mudanças no contrato de dependências:** passou a liberar a partição de entrada e a montar a saída em blocos. A saída é idêntica à do código anterior, conferida em 8 companhias (PIT e reapresentado), e o pico de memória caiu pela metade.
- **Reintegração:** rodou com `executar_limitado.py`, com 1 processo e um vigia de memória.

## Reproduzir

Ver `data/audits/v10d_20261001/`:
- `censo_rotulos.py` e `preparar_v10d.py`: catálogo v2, dicionários, configurações, contrato e contas candidatas;
- `executar.sh pit|restated completo`: regeneração, reintegração e lacunas. Reintegre com `executar_limitado.py reintegrar <config> --workers 1 --piso 2`;
- `lacunas_pit_completo_final.json`, com a trava contra a v10b e `reclassificacoes.csv`;
- `comparar.py pit|restated completo`.

Nesta pasta, `entregar.py`; depois, `python -m marketdata.exporting.documented data/exports/v10d_20261001/exportacao_documentada.json`. As duas rodadas completas ocupavam cerca de 40 GB (PIT 19 GB, reapresentado 21 GB).

**Desde 03/10/2026** a linhagem reintegrada e as partições das duas rodadas saíram na [limpeza de 03/10/2026](../../maintenance/limpeza_20261003/LEIA_ME.md), depois da entrega v10f, que tem os mesmos valores PIT até 2025. `entregar.py`, a reintegração, as lacunas e `comparar.py` deixam de rodar sem refazer as rodadas (numa pasta nova). As saídas desta pasta continuam e o Excel pode ser refeito pelo comando acima.
