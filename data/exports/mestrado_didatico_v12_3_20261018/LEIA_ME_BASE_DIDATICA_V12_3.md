# Base v12.3 (18/10/2026)

A base v12.3 é a [base v12.2](../mestrado_didatico_v12_2_20261017/LEIA_ME_BASE_DIDATICA_V12_2.md) com as correções e as escolhas da auditoria geral de 18/10/2026 (plano v12.3).
- Usa a configuração [prepare_didactic_panel_v12_3.json](../../../examples/prepare_didactic_panel_v12_3.json), que herda da v12.2.
- O painel contábil continua o v12; a formação passa a ser a [v12.3](../../audits/formacao_v12_3_20261018/LEIA_ME.md).
- As versões anteriores ficam preservadas.

**9.317 observações de 320 companhias, as mesmas da v12.2.**

**O núcleo do estudo não muda.** A [trava](../../audits/didatico_v12_3_20261018/trava_v12_3.json) mostra idênticos à v12.2:
- os retornos;
- os fundamentos dos modelos básico e ampliado e as suas cópias winsorizadas;
- os sinais de mercado (momento, betas, retornos ajustados);
- as marcas e cenários anteriores.

Mudam só:
- o valor de mercado corrigido ou restrito, com `ln_me` e B/M (inclusive os limites de winsorização do B/M em cada data);
- o conjunto mercado;
- o setor de 6 companhias.

A estimação do básico e do ampliado é idêntica à da v12.2: a maior diferença no t é 0.

As regras de seleção também continuam as mesmas: lucro obrigatório, financeiras excluídas e companhias em recuperação judicial incluídas.

| Amostra | v12.2 | v12.3 |
|---|---:|---:|
| Modelo básico | 9.317 | 9.317 |
| Modelo ampliado (amostra comum) | 9.132 | 9.132 |
| Conjunto mercado | 8.530 | 8.005 |

## Correções necessárias

### 1. Capitalização do FF3 ([formação v12.3](../../audits/formacao_v12_3_20261018/LEIA_ME.md), [correções](../../research/ff3_capitalizacao_v12_3_20261018/correcoes_capitalizacao.csv))

**O erro:** a auditoria geral achou quantidades de ações erradas nos documentos usados pelo FF3, além das 7 linhas conciliadas na v12.2.
- O caso exemplar é a CSN Mineração em 03/2026: o documento traz 54,3 bilhões de ações em vez de 5,43 bilhões, e o valor de mercado ia a R$ 268,6 bilhões.
- Um detector sistemático procurou quatro sinais: saltos que revertem, resíduo do valor de mercado contra o retorno, nível anômalo e valor repetido.
- Cada caso foi confrontado com o documento vizinho, a COTAHIST e os eventos documentados.

**A regra e o efeito na base:**

| Tratamento | Linhas da base | No conjunto mercado da v12.2 | Casos |
|---|---:|---:|---|
| Quantidade corrigida por potência exata de 10 (marca `capitalizacao_corrigida`) | 7 | 5 | CSN Mineração, Iguatemi, Paranapanema, Telebras, Cruzeiro do Sul, Rossi, IGB |
| Valor de mercado restrito (nulo) | 14 | 9 | Schulz, Usiminas 2016, Marisa 2017, TPI 2024 e 2025, Odontoprev 06/2026, Cosan Logística 2017, Veste 2023, Infracommerce |

Na CSN Mineração, o valor de mercado de 31/03/2026 passa de R$ 268,6 bilhões para R$ 26,9 bilhões.

Nas linhas restritas, só `ln_me` e B/M ficam nulos, e a linha sai só do conjunto mercado. Um salto que reverte só é restrito quando o FF3 mostra a causa (quantidade que muda sem evento ou preço repetido de classe ilíquida). Saltos de preço real ficam.

**Destino de todos os sinais:** dos 167 sinais, 29 foram corrigidos, 15 restritos, 14 resolvidos pela correção do mês vizinho e 109 mantidos com motivo ([classificação](../../audits/didatico_v12_3_20261018/capitalizacao/classificacao.csv)). Os motivos dos mantidos são eventos registrados, conversões de dívida documentadas, o mesmo preço bruto e patrimônio pequeno pelo modelo de negócio.

**Cenário:** `sem_capitalizacao_corrigida`.

## Escolhas metodológicas (decisões do pesquisador de 18/10/2026)

### 2. ON pela razão de direitos econômicos

O FF3 avalia a ON sem negociação ao preço da PN. Em três companhias, a ON vale só uma fração da PN em dividendos e liquidação: Gol (1/35, desde 2016), Azul (1/75, até a conversão de 2026) e Track & Field (1/10). Pela regra, o valor das ON dessas companhias é dividido pela razão.

**Exemplo:** a Azul em 12/2019 passa de R$ 73,3 bilhões para R$ 19,9 bilhões.

**Na base:**
- são 77 linhas (marca `capitalizacao_direitos_economicos`, cenário `sem_direitos_economicos`);
- no conjunto mercado, contam só as 15 linhas da Track & Field, porque as da Gol e da Azul têm patrimônio negativo e saem pelo item 3;
- a variante `convencao_ff3` da estimação usa a convenção do FF3 e dá praticamente os mesmos coeficientes.

### 3. B/M nulo com patrimônio menor ou igual a zero

A regra segue a convenção de Fama-French (`positive_numerator` na regressora `bm`). Na v12.2, 691 linhas com patrimônio negativo dominavam a variância do B/M, e o coeficiente do B/M funcionava como um indicador de PL negativo.

**Na base:**
- essas linhas saem só do conjunto mercado;
- os limites de winsorização do B/M em cada data mudam com a população nova;
- o cenário `bm_com_pl_negativo` da preparação e a variante de mesmo nome da estimação mantêm a regra da v12.2.

### 4. Setor por predominância ([setor_predominancia](../../audits/didatico_v12_3_20261018/setor_predominancia/periodos.py))

Os emissores "Emp. Adm. Part. - Sem Setor Principal" passam ao setor do segmento com mais de 50% da receita líquida. A evidência são as demonstrações anuais completas do IPE: o primeiro, o do meio e o último exercício de cada companhia na base.

| Companhia | Novo setor | Período |
|---|---|---|
| São Carlos | Imobiliário | todo o período |
| BR Properties | Imobiliário | todo o período |
| CSU | Comunicação e informática | todo o período |
| Dexxos | Petroquímicos | todo o período |
| Atom/Fictor | Educação | no regime da Atom |
| Embpar | Comércio | até 09/2023 |

**Continuam sem setor principal:** OSX, GPS, Embpar depois da entrega da Cotrasa e RJ Capital.

A chave nova `sector_periods` muda só o setor e o macrossetor, sem tirar linhas. `setor_fca_na_data` continua o do FCA.

### 5. Preço baixo e winsorização

- **Papéis abaixo de R$ 1:** continuam na principal. A marca `preco_abaixo_1` usa o fechamento bruto por unidade cotada, a medida certa para o peso do tique: o preço ajustado também fica baixo por desdobramentos e proventos posteriores. São 173 linhas pela cotação bruta. A amostra `sem_preco_abaixo_1` entra na estimação.
- **Winsorização:** 1%/99% por data na principal; as cópias `_winsor_w25` (2,5%/97,5%) entram como dimensão de robustez da estimação.

## Estimação ([data/audits/estimacao_v12_3_20261018](../../audits/estimacao_v12_3_20261018/estimar_v12_3.py))

Os modelos são os da v12, com as amostras e dimensões novas. As colunas `winsorizacao` e `variante` estão em `dentro_da_amostra.csv` e `fora_da_amostra.csv`.

**Básico e ampliado:** idênticos à v12.2. O ROA tem t de 2,87 no MQO e de 2,54 no Fama-MacBeth.
- **Sem papéis abaixo de R$ 1:** t de 2,81 e 2,77.
- **Winsorização 2,5%/97,5%:** t de 4,26 e 2,70.

**Conjunto mercado, dependente retorno (t no MQO com efeito de data, nos efeitos fixos e no Fama-MacBeth):**

| Regressora | v12.2 | v12.3 |
|---|---|---|
| ROA | 1,91 / 1,47 / 1,18 | 2,60 / 1,63 / 0,36 |
| ln do valor de mercado | −2,41 / −7,83 / −1,69 | −1,61 / −5,15 / −2,12 |
| B/M | −0,19 / −0,81 / −0,97 | 1,71 / 1,71 / −1,92 |
| Momento | 3,33 / 2,25 / 1,67 | 3,38 / 2,34 / 2,19 |
| Beta | sem significância | sem significância |

- **B/M:** sem o patrimônio negativo, passa a ter o sinal positivo esperado no MQO e nos efeitos fixos. A variante `bm_com_pl_negativo` reproduz o resultado antigo (t de 0,08 no MQO).
- **Robustez:** os limiares de 3 e 10 pp da reconstrução pela B3 e a convenção do FF3 mudam os t só na segunda casa.
- **Mesmas linhas do conjunto mercado:** o ROA do básico tem t de 2,60 no MQO, mas só 1,21 no Fama-MacBeth. A queda do ROA no conjunto mercado é em parte efeito da amostra, não das regressoras de mercado.

**Fora da amostra:**
- nenhuma especificação da amostra completa supera a média histórica na principal;
- o conjunto mercado melhora com o B/M novo (MQO agrupado de −4,52% para −0,96% de R²), mas continua abaixo da média;
- R² positivos aparecem só no Fama-MacBeth, e por frações de ponto: na amostra `sem_sinal_mercado_ajustado` (até 0,55%), com a winsorização 2,5%/97,5% (até 0,13%) e nas mesmas linhas do conjunto mercado (até 0,12%).

**Na mesma amostra** ([v12_3_mesma_amostra](../../audits/estimacao_v12_3_20261018/v12_3_mesma_amostra), 4.506 previsões, dependente retorno):
- as regressoras de mercado deixam de piorar significativamente a previsão do ampliado: Diebold-Mariano p de 0,69 no MQO agrupado (era 0,04 na v12.2);
- nenhum dos pares supera o outro com significância no MQO agrupado e no Fama-MacBeth.

## Arquivos

- Os mesmos da v12.2, com as duas marcas novas.
- O `abrir_no_gretl.inp` roda sem erro ([saida_gretl.txt](saida_gretl.txt)) e traz as contagens e os filtros das marcas novas.
- A planilha de leitura é a [BASE_ESTUDO_MESTRADO_v12_3.xlsx](../../../BASE_ESTUDO_MESTRADO_v12_3.xlsx).

## Limitações que continuam

- **k das janelas da série B3:** a opção nova não teve efeito. Todas as janelas corrigidas de papéis .B3 atravessam uma quebra de segmento da própria série, e 25 momentos continuam nulos.
- **Capitalização:** a correção é feita sobre os documentos que o FF3 usa. Erros sem sinal (nível errado e estável, sem salto) não são detectáveis por esses sinais. Enjoei e Livetech trazem a quantidade em milhares antes de entrarem na base.
- **Classes ON de outras companhias:** valem pela convenção do FF3, a mesma economia da PN. A razão de direitos econômicos só foi documentada para Gol, Azul e Track & Field.
- **Meses antes de 2010** nos betas de 60 meses: sem série B3 de referência.
- **Fim do NEFIN:** os fatores acabam em 03/07/2026, e as janelas de 30/06/2026 ficam sem retorno ajustado.
- **Hipóteses contábeis e alertas:** os da v12.2, cada um com o seu cenário.
- **Cobertura:** não está demonstrado que esta seja a maior amostra possível de toda a B3.

## Como rodar (da raiz)

```
python data/audits/didatico_v12_3_20261018/montar_marcas_v12_3.py
python data/audits/didatico_v12_3_20261018/setor_predominancia/periodos.py
python data/audits/didatico_v12_3_20261018/gerar_config_v12_3.py
python -m marketdata prepare-estimation examples/prepare_didactic_panel_v12_3.json
python data/audits/didatico_v12_3_20261018/trava_v12_3.py
python data/audits/estimacao_v12_3_20261018/estimar_v12_3.py data/exports/mestrado_didatico_v12_3_20261018 data/audits/estimacao_v12_3_20261018/v12_3
python data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py data/exports/mestrado_didatico_v12_3_20261018 data/audits/estimacao_v12_3_20261018/v12_3_mesma_amostra
python data/audits/didatico_v12_3_20261018/gerar_abrir_no_gretl_v12_3.py
python data/audits/didatico_v12_3_20261018/montar_gerador_excel_v12_3.py
python data/audits/didatico_v12_3_20261018/gerar_excel_estudo_v12_3.py
```

Rode antes a formação v12.3 (ver o LEIA_ME dela) e, para a estimação, defina `MKL_THREADING_LAYER=sequential` no ambiente; sem ela, o lstsq do numpy aborta neste computador. A preparação leva cerca de 2 minutos; a estimação, cerca de 11.
