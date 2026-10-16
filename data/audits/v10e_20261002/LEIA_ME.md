# v10e: validação externa (02/10/2026)

Duas frentes, conforme o plano:
1. **Leitura independente com o GetDFPData2**, em escala. Valida o nosso leitor, não a fonte.
2. **Amostra conferida em site público** (Status Invest), com coleta manual concluída em 02/10/2026.

O painel avaliado é o da [v10d](../../exports/v10d_20261001/LEIA_ME_V10D.md).

## 1. GetDFPData2 (R) sobre os mesmos arquivos da CVM

- **Ferramenta:** GetDFPData2 0.6.5, com R 4.6.1; detalhes da sessão em `getdfpdata2/sessao.txt`.
- **Mesmos arquivos:** as funções de listagem e download do pacote foram substituídas por versões locais. Ele leu exatamente os 31 ZIPs (DFP 2010–2025 e ITR 2011–2025) que geraram as nossas contas, com o sha256 conferido contra o registrado em cada linha tratada (`getdfpdata2/zips_usados.csv`). Assim, qualquer diferença aponta para a leitura, não para versões diferentes dos dados abertos.
- **Escopo:** as 277 companhias, nas contas 3.01 (receita), 3.05 (EBIT), 3.11 (lucro líquido) e 6.01 (FCO), consolidado e individual, coluna do exercício corrente.

| Comparação | Células | Idênticas | Diferenças explicadas | Inexplicadas |
|---|---:|---:|---:|---:|
| Leitor DFP, mesma janela exata | 27.848 | 27.846 | 2 | 0 |
| Leitor ITR, amostra de 263 companhia-trimestres (trimestre e acumulado) | 3.201 | 3.201 | 0 | 0 |
| Painel PIT v10d: TTM de dezembro contra o anual do DFP | 14.135 | 13.837 | 298 | **0** |

**Trava (inexplicadas ≤ 5%):** ok, com 0%. Nenhuma diferença de escala, sinal ou versão no leitor.

**As diferenças explicadas**

| Explicação | Células | O que é |
|---|---:|---|
| Exercício não civil | 235 | Companhias com exercício encerrado em março ou junho (ou que mudaram de exercício). O painel tem o TTM de dezembro, mas não existe janela anual de janeiro a dezembro no DFP. |
| Lacuna sinalizada: valor nulo ou conflitante na fonte | 40 | O DFP traz zero ou valores conflitantes; o painel deixa nulo, com causa. |
| Escala rotulada errada na fonte | 8 | CELPE e Westwing, DFP 2019: a CVM rotula "UNIDADE", mas os valores estão em milhares. O painel corrige, como mostram os anos vizinhos; o GetDFPData2 segue o rótulo. |
| Consolidado zerado no DFP | 4 | CELGPAR 2023: o DRE consolidado do DFP veio zerado; o painel deriva o TTM das janelas da mesma data de corte. Explicado pela rota, mas o valor merece conferência humana: o painel dá R$ 24,9 mi de receita consolidada, contra R$ 14,2 mi no individual do DFP. |
| Lacuna sinalizada: rótulo de conta não verificado | 4 | Controle de rótulo do painel. |
| Data de início corrigida | 4 | 014664, DFP 2018: o início declarado é 31/01; o catálogo de datas v2 corrigiu para 01/01. |
| Lacuna sinalizada: restrição documental revisada | 3 | Restrição já documentada. |
| Linhas duplicadas na fonte (leitor) | 2 | 020125, DFP 2023: duas linhas de EBIT para a mesma janela, com valores diferentes (646.051 e 0). O nosso leitor marca conflito e deixa nulo; o GetDFPData2 devolve as duas. |

**Reproduzir:**
1. `Rscript data/audits/v10e_20261002/getdfpdata2/rodar_getdfpdata2.R`;
2. `python data/audits/v10e_20261002/getdfpdata2/comparar_getdfpdata2.py`.

A amostra de ITR usa semente fixa. As saídas célula a célula estão em `comparacao_leitor_dfp.parquet`, `comparacao_leitor_itr.parquet` e `comparacao_painel_dezembro.parquet`.

## 2. Amostra conferida no Status Invest

- **Desenho:** 30 companhia-anos de 2015 a 2024 (`amostra_publica/amostra.csv`). Os estratos são macrossetor (setor declarado à CVM), porte (tercil da receita) e reapresentação.
- **Coleta manual:** feita em 02/10/2026 no Status Invest, com uma captura por companhia-ano em `amostra_publica/capturas/`. Cada captura teve o sha256 registrado e cada valor coletado foi conferido dentro dela. As capturas ficam só na máquina local, fora do versionamento, por serem conteúdo de terceiros; os hashes estão em `comparacao_amostra.parquet`.
- **Volume:** 166 dos 180 valores foram coletados. Os 14 restantes o site mostra como "–", quase sempre EBITDA.
- **Tolerância:** máx(0,5%, R$ 4 mil).

| Variável | Igual ao PIT | Igual ao reapresentado | Definição | Escopo | Sem valor no painel |
|---|---:|---:|---:|---:|---:|
| Receita | 27 | 1 | 2 | 0 | 0 |
| EBIT | 27 | 1 | 2 | 0 | 0 |
| Lucro da controladora | 23 | 0 | 2 | 0 | 3 |
| Lucro total | 28 | 0 | 2 | 0 | 0 |
| FCO | 25 | 2 | 2 | 1 | 0 |
| EBITDA | 3 | 0 | 7 | 0 | 8 |
| **Total (166)** | **133** | **4** | **17** | **1** | **11** |

**Trava (inexplicadas ≤ 5%):** ok, com 0%. A classificação manual está em `amostra_publica/classificacao_manual.csv`.

**O que as diferenças mostram**
- **Variáveis obrigatórias:** nos 148 valores de receita, EBIT, lucros e FCO não há nenhuma divergência sem explicação.
  - 134 batem com o painel: 130 com o PIT e 4 com o reapresentado (o site exibe o valor reapresentado depois).
  - 10 são de período: para companhias com exercício fora de dezembro, o site rotula o exercício pelo ano em que começa. Exemplos: Pettenati "2020" = jul/2020–jun/2021; São Martinho "2017" = abr/2017–mar/2018. Os valores são iguais ao nosso TTM no fim do exercício.
  - 1 é de escopo: Springer 2016, FCO individual no site e consolidado no painel.
  - 3 o painel não tem: o lucro da controladora fica nulo porque a identidade lucro total = controladora + não controladores diverge na fonte (`accounting_reconciliation_divergence`).
- **EBITDA:**
  - O EBIT do site é igual ao nosso, mas o D&A implícito (EBITDA − EBIT) vai de 2 a 9 vezes o D&A da DVA. O EBITDA do site segue outra definição ou ajuste e não é comparável ao `ebitda_ttm` validado.
  - Em 8 casos o site tem EBITDA e o painel validado não; o `ebitda_estimated_ttm` cobre parte deles.
- **Para quem usar dados de site:** confira o rótulo do exercício nas companhias com exercício fora de dezembro e não trate o EBITDA do site como equivalente ao EBITDA contábil.

**Reproduzir:** `python data/audits/v10e_20261002/amostra_publica/comparar_amostra.py`. Ele lê `coleta.xlsx` e `classificacao_manual.csv` e gera `comparacao_amostra.parquet`, `comparacao_amostra.xlsx` e `resumo_amostra.json`.
