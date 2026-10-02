# v10e: validação externa (02/10/2026)

Duas frentes, conforme o plano:
1. **Leitura independente com o GetDFPData2**, em escala. Valida o nosso leitor, não a fonte.
2. **Amostra conferida em sites públicos.** A coleta é manual e está pendente.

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

## 2. Amostra para sites públicos (coleta manual pendente)

- **Amostra:** `amostra_publica/amostra.csv` traz 30 companhia-anos de 2015 a 2024, com semente fixa. Os estratos são macrossetor (setor declarado à CVM), porte (tercil da receita) e reapresentação (algum valor anual reapresentado difere do PIT).
- **Planilha de coleta:** `amostra_publica/coleta.xlsx` tem 180 valores: receita, EBIT, lucro da controladora, lucro total, EBITDA e FCO. Já traz os nossos valores PIT e reapresentados em R$ mil.

**Como coletar.** A coleta é manual por causa dos termos de uso e do robots.txt dos sites. Para cada linha:
1. Abra o site, por exemplo Fundamentus ou Status Invest, na página da companhia (ticker em `ticker` ou `tickers_observados`) e no ano indicado.
2. Salve a página (PDF, HTML ou PNG) em `amostra_publica/capturas/` e anote o nome do arquivo em `arquivo_captura`.
3. Preencha `site`, `url`, `data_captura`, `valor_site` (como aparece na página) e `unidade_site` (R$, R$ mil, R$ milhões ou R$ bilhões).
4. Se o site não traz a variável, deixe `valor_site` em branco e explique em `observacao`.

Depois, rode `python data/audits/v10e_20261002/amostra_publica/comparar_amostra.py`.
- **O que o comparador faz:** converte unidades, calcula o hash de cada captura e compara com o PIT e com o reapresentado, com tolerância de máx(0,5%, 4 mil reais).
- **Classes automáticas:** `igual_pit`, `igual_reapresentado` (versão), `escala` e `sinal`. O restante fica `a_classificar`, para a coluna `classe_manual`: definição, escopo, versão, escala, sinal ou inexplicada.
- **Trava:** inexplicadas, somadas às pendentes, ≤ 5%.
