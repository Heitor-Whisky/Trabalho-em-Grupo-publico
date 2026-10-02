# Painel de fundamentos v10b (01/10/2026)

O arquivo canônico é [painel_fundamentos.parquet](painel_fundamentos.parquet). O Excel saiu na [limpeza de 02/10/2026](../../maintenance/limpeza_20261002b/LEIA_ME.md); para refazê-lo, rode `python -m marketdata.exporting.documented data/exports/v10b_20260930/exportacao_documentada.json`.

São as mesmas 277 companhias e 14.106 observações (2011T1–2025T4); nenhuma linha de 2010 foi incluída. A v10b é a [v10a](../v10a_20260930/LEIA_ME_V10A.md) com três acréscimos.

## O que mudou

**1. DFP 2010 como histórico.** O DFP 2010 da CVM foi tratado com o mesmo parser, a mesma identidade histórica e os mesmos controles do round5, para 207 das 277 companhias. As outras ainda não estavam listadas em 2010.
- **O que ele faz:** completa o TTM de 2011T1–T3 pela rota acumulada FY2010 + YTD2011 − YTD2010, que antes não tinha o FY2010.
- **Quando sai do histórico:** quando um documento da janela de observação já conhecido no corte publica a mesma janela, a linha de 2010 é retirada (`observation_start`). Ela não compete com o comparativo do DFP 2011 nem gera sinal de reapresentação contra ele.

**2. Datas de início corrigidas.** Em 31 janelas anuais de DFP (10 companhias), o arquivo da CVM traz `DT_INI_EXERC` errado, por exemplo 2018-12-01 em vez de 2018-01-01 numa janela que termina em 2018-12-31.
- **Como foi corrigido:** o início foi corrigido para o padrão de 12 meses por regras do [catálogo de metadados v2](../../audits/v10b_20260930/documentary_metadata_v2.json). Valor, conta e escopo não mudam.
- **Evidência exigida**, sempre estruturada e da própria CVM:
  - **E1:** outro documento publica a janela padrão do mesmo período com valores idênticos.
  - **E2:** vale só para o padrão de digitação (janela aparente de até 62 dias, ou início fora do dia 1). A receita da janela é maior ou igual à de 9M do mesmo exercício.
- **Erro corrigido no caminho:** numa primeira rodada, a 019836 e a 023485 tiveram sua transição legítima de exercício (abril–dezembro de 2013) "corrigida". O critério foi restringido e o run foi refeito.

**3. Diagnóstico de escopo.** Quando o documento conhecido publica só o outro escopo (individual × consolidado), a causa passa a ser `scope_transition_blocked`, e não "janela não publicada".

## Resultado (base completa)

| Variável | Disponíveis v9 | v10a | **v10b** | Lacunas internas v9 | v10a | **v10b** |
|---|---:|---:|---:|---:|---:|---:|
| Receita trimestral | 13.903 | 13.976 | 13.977 | 111 | 74 | 73 |
| EBIT trimestral | 13.905 | 13.979 | 13.980 | 110 | 72 | 71 |
| Lucro líquido total trimestral | 13.911 | 13.985 | 13.986 | 104 | 66 | 65 |
| FCO trimestral | 13.799 | 13.915 | 13.916 | 203 | 123 | 122 |
| Receita TTM | 13.243 | 13.332 | **13.907** | 220 | 134 | 145 |
| EBIT TTM | 13.238 | 13.335 | **13.916** | 232 | 138 | 150 |
| Lucro líquido total TTM | 13.271 | 13.343 | **13.929** | 200 | 131 | 138 |
| FCO TTM | 13.132 | 13.228 | **13.815** | 339 | 246 | 240 |
| Crescimento da receita (painel) | — | 11.662 | **12.209** | — | 291 | 324 |

**As lacunas internas do TTM subiram um pouco (649 → 673), embora haja ~580 valores a mais por variável.** O motivo é a recuperação parcial de 2011: quando 2011T1 e T2 passam a existir e 2011T3 não, a ausência de 2011T3, que antes era inicial, fica interna. São 60 células desse tipo nas 4 variáveis.
- **Causa principal:** em 45 delas, a rota acumulada e a soma de quatro trimestres divergem (`route_disagreement`), por reapresentações da transição contábil de 2010/2011. Por regra, nenhuma das duas é escolhida.
- **Efeito nas empresas sem lacuna TTM:** caem de 181 para 163. No trimestral, sobem de 193 para 194.
- **Sinalização:** todas as lacunas internas têm causa mapeada (`unmapped = 0`).

## Verificações

- **Comparação célula a célula com a v10a** (277 companhias, 121 variáveis):

| | Células |
|---|---:|
| Recuperadas | 16.459 |
| Perdidas | 1 |
| Alteradas | 28 |

  - **As 24 alterações acima da tolerância** (5 companhias, todas em 2012) eram valores **adiados** na v10a, conhecidos só depois do corte. Na v10b passam a ser **conhecidos no corte entre as versões sobreviventes**, graças ao FY2010 do DFP 2010.
  - **Efeito na base didática:** essas células passam a poder entrar, porque deixam de ser excluídas por `feature_not_known_at_signal`.
- **A célula perdida** é o YoY no corte da 018414 em 2012T2. O denominador passou a ser conhecido no corte. O numerador ainda exige o corte adiado, e nele o comparativo FY2010 do DFP 2011 substituiria a janela FY2010 já conhecida, com outro valor. A guarda do corte adiado rejeita isso, como deve. Na v10a esse YoY inteiro só era conhecido depois do corte, e o crescimento do painel (`revenue_ttm_yoy_panel`) continua disponível.
- **Trava de lacunas contra a v10a:** 3 falhas, todas dessa mesma célula. Não foi criada exceção.
- **Reclassificações:** 851, todas justificadas ([reclassificacoes.csv](../../audits/v10b_20260930/reclassificacoes.csv)):
  - **R1 (610):** recuperação parcial.
  - **R2 (219):** refinamento do diagnóstico de escopo.
  - **R3 (189):** operando que passou a existir.
- **Controles contábeis de 2010:** sem divergências. Não há atribuição de lucro zerada nos DFPs de 2010.
- **Testes:** 754 testes automatizados passando.

## Lucro líquido da controladora

Não mudou. A rota pelo ICPC 09 (lucro individual = lucro consolidado atribuído aos controladores) foi medida antes de ser usada:
- **Concordância:** 92,8% exata e 94,7% até R$ 4 mil, em 16.664 pares de 248 companhias. Fica abaixo do limite de 98% combinado no plano.
- **Decisão:** fica só como validação.
- **Por que tantas lacunas:** a maioria das lacunas da controladora vem de linhas de atribuição preenchidas com zero pela companhia (3.11.01 = 0 com 3.11 ≠ 0). O controle de identidade corretamente não as aceita.

## Base didática

A base didática oficial continua sendo a [v3](../mestrado_didatico_v3_20260930/LEIA_ME_BASE_DIDATICA_V3.md), sobre a v10a, com 5.158 observações. Aplicada ao painel v10b como sensibilidade, a mesma configuração dá **5.336 observações de 178 companhias** ([saída](../mestrado_didatico_v3_sobre_v10b_20261001/)).

## Reproduzir

Ver `data/audits/v10b_20260930/`:
- `preparar_2010.py`, `gerar_catalogo_datas.py`;
- `run_completo2.json`, `finalizar_completo2.sh`, `gerar_reclassificacoes.py`.

Nesta pasta, `entregar.py`. Antes de cada run completo, confira o disco: ele ocupa cerca de 16 GB.
