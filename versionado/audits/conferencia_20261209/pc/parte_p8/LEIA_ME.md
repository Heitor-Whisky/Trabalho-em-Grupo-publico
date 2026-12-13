# Conferência P8: as 31 candidatas a salto persistente sem registro

Pedido: `pc/pedidos_008605/PEDIDO_P8.md`. As 31 candidatas são as linhas de `saltos_persistentes_candidatos.csv` em que nem o mês nem o anterior estão no erro provado (`candidatas_31.csv`). A conferência leu as duas tabelas: a v15.3 contemporânea e a 2.24 bruta.

Fontes da leitura:
- dados abertos da CVM já baixados (FRE 2010 a 2026, ITR e DFP);
- COTAHIST local, todos os mercados;
- eventos da B3 já baixados (`eventos_b3_20261207_cortado`);
- trechos que a coleta dos FREs já gravou em disco.

Nenhum pedido foi feito ao RAD e nada foi baixado.

## 1. Classificação (`classificacao_p8.csv`)

| classe | linhas | companhias |
|---|---|---|
| (a) evento sem quantidade refeita | 2 | 021440 (Veste); 008605, que a P7 já cobre |
| (b) movimento de mercado | 9 | 009083 (3 meses), 017493, 017914, 020478, 020990, 024961, 025160 |
| (c) troca da classe que dá o preço (mais líquida ou estimada) | 15 | 004693, 005150, 006211, 006629 (4 meses), 007544, 008427, 009857, 011258, 011975, 011991 (2 meses), 014362 |
| (d) outro, com causa | 5 | 005983, 014826, 019569 (2 meses), 021008 |

A causa de cada linha está na coluna `causa`. O valor de mercado coincide nas duas tabelas em 29 das 31 linhas. As 2 que diferem são da GOL (019569, 2025-06 e 2025-07): a 2.24 bruta tem outra escala, mas a razão do salto é a mesma nas duas tabelas (0,0966), e por isso a classe também é a mesma.

Os casos (d) não proponho corrigir:
- **014826 GPA, 2023-08.** A queda vem da cisão do Éxito (ESPECI "EC" a partir de 23/08/2023). Não há grupamento, e a quantidade não muda com a cisão.
- **021008, 2019-03.** A B3 registra uma bonificação de fator 2 aprovada em 26/03/2019, mas o preço cai 5,1 vezes num dia. O capital do FRE de 2019-12 também não casa com a linha. Não há documento que dê a quantidade certa.
- **019569 GOL, 2025-06 e 2025-07.** A conversão de dívida em ações foi aprovada em 06/06/2025 e a quantidade nova só entra em 2025-11. O documento com a quantidade nova é o FRE ref 2025 v11, de 02/03/2026, e nenhum documento entregue até o fim de cada mês a traz. Pela regra do erro provado (documento disponível no mês), estas linhas não entram. **Fica para decisão:** de 2025-06 a 2025-10, a linha usa 2,86 bi de ON com o preço de depois da diluição.
- **005983, 2017-01.** A linha anterior se sustenta num preço de 2010; a ação passou 6 anos sem negócio.

## 2. Proposta (`erro_provado_proposto_p8.csv`, camada `conferencia_p8_20261211`)

A única linha (a) nova é a da **021440 (Restoque, depois Veste)**. A companhia fez duas coisas:
- um aumento de capital em 27/10/2022, de 68.850.829 para 848.591.865 ON;
- um grupamento de 8 ações em 1, aprovado em 14/12/2022 (FRE 17.3: de 848.591.865 para 106.073.983).

A B3 aplicou o grupamento em fevereiro de 2023, quando LLIS3 passou a VSTE3 e o preço foi de 2,09 a 15,10. Em 08/02/2023 houve outro aumento, que levou o capital a 113.426.924 ON.

Na tabela, a quantidade fica em 68.851.000 ON (ITR 121807, posição de 30/09/2022) até 2023-04.

Para cada mês, usei o FRE entregue antes do fim do mês. As versões vieram da coleta local, com o sha256 conferido contra `trechos.csv`:

| mês | FRE ref 2022 | ON integralizadas | antes | depois | variação |
|---|---|---|---|---|---|
| 2022-11 | v5 (RAD 122188, 16/11/2022) | 848.591.865 | 118.423.720 | 1.459.578.008 | +1.132% |
| 2022-12 | v7 (122716, 22/12/2022) | 848.591.865 | 143.898.590 | 1.773.556.998 | +1.132% |
| 2023-01 | v9 (123264, 27/01/2023) | 848.591.865 | 143.898.590 | 1.773.556.998 | +1.132% |
| 2023-02 | v12 (123756, 28/02/2023) | 113.426.924 | 1.039.650.100 | 1.712.746.552 | +64,7% |
| 2023-04 | v12 | 113.426.924 | 1.094.730.900 | 1.803.488.092 | +64,7% |

O `depois` troca só a quantidade e mantém o preço da linha. De 2022-11 a 2023-01, as 848,6 mi ON (antes do grupamento) valem ao preço da LLIS3, que também é de antes do grupamento. De 2023-02 em diante, 113,4 mi ON valem ao preço da VSTE3. Com isso o salto de fevereiro de 2023 some: de 1,77 bi para 1,71 bi.

**2023-03 fica fora.** A v15.3 tem `me_documental` nulo nesse mês, e a 2.24 bruta tem 1.101.616.000, com a mesma quantidade errada. Como o registro só aceita um `antes`, a correção da 2.24 nesse mês fica pendente de decisão.

### Validação (`validacao_p8.json`, master c6e9c0c1 em motor_p6m, mesmo procedimento da P7)

- **Leitor:** aceita a proposta sozinha (5 linhas), somada ao registro do master (412 + 5 = 417) e somada também à P7 (424).
- **`erro_provado_base_inteira`:** aplica as 5 linhas nas duas tabelas e não cria divergência nova. As divergências que já existem no master continuam iguais: 3 na v15.3 e 4 na 2.24.
- **Valor aplicado:** é igual ao `depois`.
- **Trava** (`liquidez_classe_alta/queda_acima_do_limite`):

  | tabela | com o master | com master + P8 | saem | entram |
  |---|---|---|---|---|
  | v15.3 | 43 | 43 | nenhuma | nenhuma |
  | 2.24 | 45 | 45 | nenhuma | nenhuma |

  A 021440 não estava na trava porque o salto é de valor de mercado, não da classe.

## 3. O padrão na base inteira (`padrao_p8_*.csv`, `padrao_p8_resumo.json`)

Medi o padrão sem o filtro dos 3 meses, com uma regra igual para todas as companhias, nas duas tabelas. Uma linha mensal casa com o padrão quando:
- a quantidade de todas as classes é igual à da linha anterior (diferença menor que 0,5%);
- existe um grupamento, desdobramento ou bonificação com fator f (ações depois / ações antes) de pelo menos 2 ou no máximo 1/2. O evento pode vir:
  - do FRE 17.3 (dados abertos de 2010 a 2023; de 2024 em diante a CVM não publica essa tabela);
  - ou da B3 (último dia "com");
- a data do evento é posterior à data de referência do documento da quantidade (`ref_ON`), ou seja, a quantidade é de antes do evento, e não passa da data do preço da linha;
- o salto do valor de mercado fica a menos de 25% de 1/f.

Resultados:
- **Regra principal (25%):** 1 linha em cada tabela, a 021440 2023-02, que é a proposta acima.
- **Sensibilidade (50%):** mais 3 linhas, e nenhuma delas é erro:
  - **011070, 2015-10:** a quantidade já estava multiplicada por 5 desde 2015-09. A PN estava num preço velho de antes do desdobramento (50,5) e voltou a 8.
  - **021636, 2025-07:** o grupamento já estava na quantidade desde 2025-06; o salto de 1,39 vezes é de mercado.
  - **022691, 2020-03:** queda da covid. O desdobramento de 2019 já estava no preço e na quantidade.

Antes de chegar a essa regra, testei uma versão frouxa: fator acima de 20% e janela de 2 anos antes do preço anterior. Ela casava 23 linhas, todas falsas fora da 021440, porque bonificações pequenas e antigas coincidiam por acaso com a variação do mercado. O que separa o erro é exigir a data do evento depois da `ref_ON`.

**Controle proposto:** a regra principal acima, rodada como aviso em cada corte, com estes passos:
1. Cada linha que casar vai para conferência.
2. Se o documento entregue até o fim do mês der a quantidade certa, a linha entra no erro provado.
3. Se não houver documento, a linha fica NA com causa.

A regra não alcança os anos de 2024 em diante pelo FRE 17.3, só pelos eventos da B3. Para cobrir esses anos pelo FRE, seria preciso ler o 17.3 dos trechos do RAD que a coleta guardou. Isso fica para depois da coleta.

## Arquivos

- `classificacao_p8.csv`: as 31 linhas, com classe, causa e valor de mercado nas duas tabelas.
- `erro_provado_proposto_p8.csv`, `quadro_p8_021440.csv`, `validacao_p8.json`: a proposta e sua validação.
- `padrao_p8_v15_3.csv`, `padrao_p8_v2_24_bruta.csv`, `padrao_p8_resumo.json`: a medição na base inteira.
- `metricas_p8.*`, `detalhe_*.txt`, `dossie_p8.txt`: o material de leitura.
- `coleta/`: os insumos lidos (eventos da B3, emissores, FRE resumido e os sha256). Os parquets de linhas e o COTAHIST filtrado ficam em `C:/motor_execucoes/trava_provas_20261210/saida_p8/coleta`.
- `scripts/`: de p8_1 a p8_7. Todos rodaram por `python -m marketdata conferir --esperar --teto 4` a partir de motor_p6m.

Nada entrou em `data/live` e nada foi apagado.
