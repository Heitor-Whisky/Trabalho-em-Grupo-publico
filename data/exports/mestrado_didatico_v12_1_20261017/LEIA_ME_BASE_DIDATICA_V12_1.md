# Base v12.1 (17/10/2026)

A base v12.1 é a [base v12](../mestrado_didatico_v12_20261017/LEIA_ME_BASE_DIDATICA_V12.md) refeita sobre a [formação v12.1](../../audits/formacao_v12_1_20261017/LEIA_ME.md). Usa a configuração [prepare_didactic_panel_v12_1.json](../../../examples/prepare_didactic_panel_v12_1.json), que herda da v12 (`extends`) e foi gerada por [gerar_config_v12_1.py](../../audits/didatico_v12_1_20261017/gerar_config_v12_1.py).

- **Painel contábil:** continua o v12; não houve rodada contábil.
- **Plano e decisões do pesquisador:** [PROXIMA_ETAPA_V12.md](../../../docs/pesquisa/PROXIMA_ETAPA_V12.md).

**9.317 observações de 320 companhias.** A v12 tinha 9.293 de 320.

| Amostra | Linhas |
|---|---:|
| Modelo básico | 9.317 |
| Modelo ampliado (amostra comum) | 9.132 |
| Opcional | 9.125 |
| Mercado | 8.757 |
| Construção / teste | 4.146 / 5.171 |

O portão de qualidade é exigido e passou sem falha ([qualidade](qualidade/qualidade.json)). Nenhuma janela fica com o teste de provento `nao_testado`.

## O que muda

- **Rumo, pela identidade do emissor (D1):**
  - de 01/04/2015 a 10/03/2017 o RUMO3 era da Rumo Logística (CVM 23450), outra emissora;
  - a Rumo S.A. (CVM 17450) passa a usar a ação própria ALLL3 até 2015 e o RAIL3 desde 13/03/2017;
  - efeito: entram 8 linhas (03/2013 a 12/2014) e saem 3 (06, 09 e 12/2017, sem um ano de negociação própria do RAIL3);
  - nas linhas de 2018 em diante, os betas e os retornos ajustados deixam de usar o histórico do RUMO3.
- **Maturação pela antecessora do D1** (decisão do pesquisador):
  - a sucessora conta as formações elegíveis da antecessora (`maturity_predecessors`);
  - entram 12 linhas: Ambev S.A. de 12/2014 a 09/2015, IMC Alimentação em 2016 e AES Tietê Energia em 2017. A AES não estava prevista: é a mesma regra, aplicada aos três pares do D1;
  - as 12 têm a marca `maturity_via_predecessor`; o cenário `sem_maturacao_antecessora` (9.305 linhas) é a configuração sem a chave.
- **Somos e Sinqia:** as sucessões de liquidez da formação trazem 4 linhas da Somos (09/2014 a 06/2015) e 2 da Sinqia (03 e 06/2016, pela maturação).
- **Contax 31/12/2019:**
  - entra com o tipo de correção `succession_documental_rights`, a −38,64%;
  - tem a marca `direito_no_preco_minimo_ate_1pp`, porque os direitos LIQO1 estão no preço mínimo, com banda de 0,82 pp.
- **Transição do IFRS 16** (decisão do pesquisador): marca `transicao_ifrs16`, com a mesma regra para todas as companhias.
  - Regra: a demonstração da formação e a de 12 meses antes estão em regimes de arrendamento diferentes (`lease_regime`).
  - São 666 linhas na base: as de referência em 2019 e algumas de exercício não civil em 2020.
  - Cenário `sem_transicao_ifrs16`: 8.611 linhas. Ele retira 706, porque 40 linhas posteriores perdem a maturação sem as de 2019.
  - A principal não muda.
- **Comparabilidade:**
  - CUR09: a perda de controle da Parnaíba Gás Natural (ex-OGX Maranhão) pela OGPar em 19/02/2014, pelo Fato Relevante desta data (Δln do ativo −0,126). Alcança 8 formações; 4 delas já tinham alerta do CUR01. Ver [curadoria_v12_1](../../audits/didatico_v12_1_20261017/comparabilidade/curadoria_v12_1/montar_curadoria_v12_1.py).
  - A base passa de 280 para 284 linhas com alerta.
  - O salto da OSX no 3T21 ficou documentado: é a reavaliação a valor justo da propriedade para investimento, sem quebra.
- **Azul 30/09/2025:** continua só no cenário `incluir_azul_20250930` (decisão do pesquisador).

## Medições sem mudança

- **Capitalização do FF3** ([ff3_capitalizacao](../../audits/didatico_v12_1_20261017/ff3_capitalizacao/resultado.json)):
  - os 8 pares documento-classe sem evento registrado alcançam 7 linhas da base;
  - nas 3 com preço da classe, nenhuma muda de lado na mediana de tamanho da data;
  - o caso maior é a Telefônica em 12/2020. Ali o documento da CVM é anterior à unificação das classes em ON, que o FF3 já reflete.
- **Série B3** ([serie_b3_manutencao](../../audits/didatico_v12_1_20261017/serie_b3_manutencao/resultado.json)):
  - casos verificados: as falsas quebras da regra `marker_breaks`, a Fras-le, a Klabin de 16/12/2025 e os erros latentes;
  - nenhum alcança uma linha da base que use a série B3 numa janela com o pregão problemático.

## Trava v12 → v12.1 ([trava_v12_1.json](../../audits/didatico_v12_1_20261017/trava_v12_1.json))

Toda diferença tem causa classificada; "outra" é zero.

**Linhas novas (27):** 8 `rumo_d1`, 12 `maturacao_antecessora`, 4 `linhagem_somos`, 2 `linhagem_sinqia` e 1 `contax_tipo`.

**Linhas que saem (3):** `rumo_d1`.

**Células alteradas nas linhas comuns:**

| Causa | Células |
|---|---:|
| Identificação do arquivo de séries B3, com o retorno igual (`insumo_v12_1`) | 6.548 |
| Winsorização (os limites por data mudam com a população) | 2.972 |
| Rumo | 416 |
| Sinqia (início da liquidez) | 217 |
| Contagens por companhia | 216 |
| Somos | 74 |
| CUR09 | 62 |

**Colunas novas:** `transicao_ifrs16` e `maturity_via_predecessor`.

## Estimação ([data/audits/estimacao_v12_1_20261017](../../audits/estimacao_v12_1_20261017))

Os modelos e as medidas são os da v12 (`estimar_v12.py` e `comparar_mesma_amostra_v12.py`, sem mudança). Os resultados praticamente não mudam:

**Dentro da amostra:**
- ROA no modelo básico: t de 2,87 no MQO com efeito de data e de 2,54 no Fama-MacBeth (v12: 2,85 e 2,55);
- no conjunto mercado, o momento continua positivo (t de 3,52 no MQO) e o tamanho de mercado negativo, forte nos efeitos fixos (t de −7,26).

**Fora da amostra:**
- nenhuma das 324 especificações supera a média histórica;
- na mesma amostra, as regressoras de mercado continuam piorando a previsão do ampliado (Diebold-Mariano p ≈ 0,03 no MQO agrupado).

## Arquivos

São os da v12:
- `base_principal`, `base_gretl.csv` e `abrir_no_gretl.inp`, que roda sem erro ([saida_gretl.txt](saida_gretl.txt)) e traz as contagens e os filtros das duas marcas novas;
- `restricoes_gretl.inp`, `sensibilidade.csv`, `cenarios_linhas_adicionais.csv`, `dicionario` e `qualidade/`.

Planilha de leitura: [BASE_ESTUDO_MESTRADO_v12_1.xlsx](../../../BASE_ESTUDO_MESTRADO_v12_1.xlsx).

## Limitações

- **Rumo Logística:** a Rumo Logística (CVM 23450) não está no painel contábil. Contá-la como antecessora da Rumo S.A. exige uma rodada contábil.
- **Herdadas da v12:** as da [base v12](../mestrado_didatico_v12_20261017/LEIA_ME_BASE_DIDATICA_V12.md#limitações), como o fim do NEFIN em 03/07/2026 e as hipóteses contábeis com marca e cenário.
