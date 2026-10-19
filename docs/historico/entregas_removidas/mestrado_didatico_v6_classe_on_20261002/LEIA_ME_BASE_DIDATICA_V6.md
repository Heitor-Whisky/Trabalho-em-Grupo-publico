# Base didática v6: ação ON primeiro, liquidez medida na formação e Ibovespa (02/10/2026)

**Substituída em 02/10/2026 pela [v7](../mestrado_didatico_v7_20261002/LEIA_ME_BASE_DIDATICA_V7.md)**, que acrescenta a data de 30/06/2026 e o retorno do papel mais negociado; as regras descritas aqui continuam valendo na v7. A anterior é a [v5](../mestrado_didatico_v5_datas_comuns_20261002/LEIA_ME_BASE_DIDATICA_V5.md), que tem as mesmas datas de formação e as mesmas regressoras e escolhia o papel pelo volume.

Abra [base_gretl.csv](base_gretl.csv) no Gretl ou execute [abrir_no_gretl.inp](abrir_no_gretl.inp) a partir desta pasta. O script foi testado no gretlcli: 6.209 linhas, painel montado, 6.117 na amostra comum e 6.209 com o retorno do Ibovespa.

## O que mudou em relação à v5

| | v5 | v6 |
|---|---|---|
| Papel de cada companhia | O de maior volume em R$ na COTAHIST, sem olhar a classe | **ON** quando tem série no Yahoo e passa na liquidez; senão **PN** (PN, PNA, PNB...); **Unit** por último |
| Liquidez | Medida no ano anterior à entrega do documento, com a COTAHIST | Medida no ano anterior à **data de formação**, com os preços do Yahoo, para todas as classes |
| Tickers renomeados | Período antigo sem série no Yahoo | 51 linhagens: a série do ticker novo cobre o período do antigo |
| Índice de referência | Não havia | Retorno do Ibovespa nas mesmas datas e retorno em excesso |
| Setor | 36 setores CVM | Também 8 macrossetores, com mapeamento explícito |
| Winsorização | Percentis 1/99 por data | Também 2,5/97,5 por data, em colunas à parte |
| Observações / companhias | 5.344 / 175 | **6.209 / 187** |
| Amostra comum | 5.264 | **6.117** |
| Construção / teste | 2.135 / 3.209 | **2.580 / 3.629** |

As datas de formação (53, de 31/03/2013 a 31/03/2026), a regra de escolha da demonstração, a maturação de quatro datas e a divisão temporal não mudaram. Detalhes na [comparação v5 × v6](../../audits/didatico_v6_20261002/comparacao_v5_v6/).

## 1. Escolha do papel

**Candidatos.** Todas as ações ON, PN e Units das 277 companhias na aba `Tickers` da planilha de referência (500 intervalos de listagem, com 4 recibos de subscrição descartados). A classe vem da especificação da B3, com o sufixo do ticker como alternativa ([candidatos](../../audits/formacao_v6_20261002/candidatos/)).

**Renomeações.** O Yahoo guarda o histórico sob o ticker novo. Por isso, 53 sucessões da planilha (mesma companhia e classe, sem intervalo entre os pregões, como DROG3→RADL3 e AMBV3→ABEV3) e 2 renomeações achadas no Yahoo (ODPV3→SAUD3, pelo mesmo ISIN, e GUAR3→RIAA3, pelo nome) viraram linhagens únicas. Todas foram aceitas pelo pesquisador; PETZ3→AUAU3 (fusão Petz + Cobasi) foi recusada. A lista está em `renomeacoes_validadas.csv`.

**Liquidez na data de formação** (ano anterior à formação, até a véspera, dentro do período de listagem do papel):
- presença = pregões com volume positivo no Yahoo / pregões do calendário; precisa ser de pelo menos 95%;
- cobertura = pregões com preço / pregões do calendário; precisa ser 100%;
- histórico completo: o papel precisa estar listado desde o início da janela. Papéis listados desde o início da COTAHIST (03/01/2011) podem usar a primeira barra do Yahoo.

**Regra.** Entre os candidatos que passam, vence a ON; sem ON elegível, a PN mais negociada; depois a Unit. Na amostra:

| Classe | Observações | Companhias | Fração |
|---|---:|---:|---:|
| ON | 5.542 | 173 | 89,3% |
| PN | 475 | 25 | 7,7% |
| PNA | 136 | 4 | 2,2% |
| UNT | 38 | 3 | 0,6% |
| PNB | 18 | 1 | 0,3% |

**Efeito da regra ON.** Em 744 companhia-datas presentes nas duas versões, o papel mudou, quase sempre para a ON (731). A diferença mediana de retorno trimestral nessas linhas é de 3,2 pontos percentuais. Nas 4.501 linhas com o mesmo papel e as mesmas datas, o retorno é idêntico ao da v5.

**Cuidado: ON muito menos negociada que a PN.** Em 673 linhas de 25 companhias, outra classe elegível é mais de 5 vezes mais negociada que a ON escolhida (mediana de 45 vezes nas linhas com outra classe elegível). Os maiores casos são Bradespar (BRAP3, PN 67×), Gerdau (GGBR3, 157×), Metalúrgica Gerdau (GOAU3, 125×), Usiminas (USIM3, 39×), Marcopolo (POMO3, 28×), Cemig (CMIG3, 18×), Klabin (KLBN3 vs KLBN11, 76×) e Unipar (UNIP3, 17×). A ON passa no filtro de presença, mas o preço dela pode refletir menos informação. As colunas `best_other_class_ticker` e `best_other_class_volume_ratio` permitem um teste de robustez excluindo essas linhas.

**Ganhos.** Doze companhias entram na base: onze por linhagem renomeada (Eletrobras, Guararapes, ISA Energia, Motiva, Embraer, Odontoprev, Marfrig, Azzas 2154, Brava, Grupo Toky e Fica Empreendimentos) e a Copel, cuja ON passou na liquidez medida na formação. Nenhuma companhia da v5 saiu.

## 2. Retornos e Ibovespa

O retorno da ação é o mesmo da v5: fechamento ajustado do Yahoo, do primeiro pregão após a formação ao primeiro pregão no fim do trimestre seguinte, com volume positivo nos dois extremos.

- **`ibov3m_pct`** (`benchmark_return_pct`): retorno do ^BVSP nas mesmas datas de entrada e saída. A série do índice não tem barra em 02/01/2012, o que só afeta datas de 2011, fora da amostra.
- **`exc3m_pct`** (`excess_return_pct`) e **`exc3m_w`**: retorno em excesso ao Ibovespa, original e winsorizado por data. É uma alternativa; a dependente oficial continua sendo o retorno bruto (`ret3m_pct`, `ret3m_w`).
- Na amostra, o retorno médio é de 3,3% ao trimestre (mediana 0,9%), o Ibovespa médio é de 2,8% e o excesso médio, 0,5%.

## 3. Macrossetor e winsorização alternativa

**`macro_sector`**: os 41 setores CVM do universo agrupados explicitamente em 8 grupos; holdings ("Emp. Adm. Part. - X") vão para o grupo do setor X. O mapeamento está em [config_used.json](config_used.json) e a composição em [composicao_macrossetor.csv](composicao_macrossetor.csv):

| Macrossetor | Companhias | Observações |
|---|---:|---:|
| Consumo | 54 | 1.464 |
| Commodities e insumos | 28 | 1.132 |
| Indústria e transporte | 30 | 1.031 |
| Construção e imobiliário | 28 | 968 |
| Utilidades | 21 | 776 |
| Saúde e educação | 12 | 386 |
| Tecnologia e telecom | 11 | 348 |
| Holdings sem setor principal | 3 | 104 |

**Winsorização 2,5/97,5** (colunas `*_w25`, limites em [limites_winsorizacao_w25.csv](limites_winsorizacao_w25.csv)). Também é por data. Ela corta mais a cauda: o crescimento da receita winsorizado chega a 4.610% nos percentis 1/99 e a 211% nos 2,5/97,5.

## 4. Tamanho da amostra

Por data: de 49 a 171 companhias (mediana 110). Por companhia: mediana de 41 observações; 10 companhias têm menos de 8.

| Ano | Obs. | Companhias | | Ano | Obs. | Companhias |
|---|---:|---:|---|---|---:|---:|
| 2013 | 242 | 72 | | 2020 | 464 | 123 |
| 2014 | 350 | 96 | | 2021 | 497 | 131 |
| 2015 | 383 | 102 | | 2022 | 550 | 154 |
| 2016 | 377 | 99 | | 2023 | 610 | 170 |
| 2017 | 386 | 103 | | 2024 | 659 | 173 |
| 2018 | 403 | 110 | | 2025 | 678 | 175 |
| 2019 | 439 | 116 | | 2026 (março) | 171 | 171 |

**Filtros**, das 13.714 companhia-datas do painel de formação, em [filtros_perdas.csv](filtros_perdas.csv):

| Passo | Removidas | Restantes |
|---|---:|---:|
| Nenhum papel listado na data | 1.032 | 12.681 |
| Nenhum papel passa na liquidez (2.532 abaixo do limiar, 2.292 sem série no Yahoo, 380 sem um ano de histórico) | 5.203 | 7.478 |
| Sem volume num dos extremos | 34 | 7.444 |
| Lacuna interna do lucro TTM | 42 | 7.402 |
| Regressora obrigatória ausente (226 em 2011: o ROA exige o ativo de 2010) | 294 | 7.108 |
| Regressora não conhecida na formação | 144 | 6.964 |
| Escopo misto | 2 | 6.962 |
| Maturação: menos de 4 datas anteriores | 753 | **6.209** |

A checagem de que entrada e saída ficam dentro do período de listagem do papel volta a valer (a ocorrência agora é a listagem B3, não a série do Yahoo) e não removeu nenhuma linha.

**Cenários** ([sensibilidade.csv](sensibilidade.csv)): main 6.209; crescimento TTM no corte 6.209; sem maturação 6.962; ampliado obrigatório 6.103; sem exigir volume nos extremos 6.237; idade máxima de 120 dias 5.945; referências 2012–2024 5.461.

## 5. Informação futura e limitações

**Só usam o passado:** escolha da demonstração; disponibilidade de cada regressora; liquidez e escolha do papel (ano anterior à formação); winsorização (corte da própria data); maturação.

**Usam o período inteiro, e ficam como limitações:**
- o universo de 277 companhias (cinco exercícios de ITR e DFP entre 2011 e 2025);
- **sobrevivência no Yahoo**: 173 dos 500 candidatos não têm série no Yahoo ([instrumentos_sem_yahoo.csv](../../audits/formacao_v6_20261002/resultado/instrumentos_sem_yahoo.csv)), quase todos papéis que saíram de bolsa ou mudaram de ticker sem linhagem conhecida. Companhias deslistadas ficam sub-representadas, sobretudo no início do período;
- as linhagens validadas usam o conhecimento de renomeações até 2026;
- os ajustes do Yahoo por proventos refletem o histórico conhecido em 02/10/2026.

**Outros cuidados:**
- a presença usa o volume do Yahoo (quantidade de papéis), não o número de negócios da B3; o volume financeiro é fechamento × quantidade;
- 371 linhas usam escopo individual herdado por continuidade;
- a última data (31/03/2026) usa o DFP 2025 ou o ITR do 3º trimestre de 2025.

**Para a comparação preditiva:** estime os dois modelos sobre `complete_expanded = 1`; na janela crescente, use as datas até t−1 para prever t; avalie na dependente original (`ret3m_pct`), não na winsorizada. Robustez sugerida: retorno em excesso (`exc3m_*`), winsorização 2,5/97,5 (`*_w25`), macrossetor e exclusão das linhas com `best_other_class_volume_ratio > 5`.

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"
$py = "$env:USERPROFILE\anaconda3\envs\P314\python.exe"
# 1. candidatos (a proposta de renomeações consulta o Yahoo)
& $py data/audits/formacao_v6_20261002/candidatos/preparar_candidatos.py propose   # depois validar renomeacoes_validadas.csv
& $py data/audits/formacao_v6_20261002/candidatos/preparar_candidatos.py apply
# 2. preços (rede): ver data/research/precos_yahoo_20261002/LEIA_ME.md, seção Coleta v6
# 3. painel de formação, liquidez e escolha do papel
& $py -m marketdata.services.formation_panel data/audits/formacao_v6_20261002/formacao.json
# 4. base (usa os metadados de linhagem da v5)
& $py -m marketdata prepare-estimation examples/prepare_didactic_panel_v6_share_class.json
```

Com o mesmo código, as configurações da v4 e da v5 reproduzem as suas saídas oficiais célula a célula, e a formação da v5 também ([travas](../../audits/didatico_v6_20261002/travas/resultado.json)).
