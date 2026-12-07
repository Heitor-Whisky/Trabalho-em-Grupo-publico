# Preparo da FF3 2.25: regra ITR × FRE e defeitos da série B3 (07/12/2026)

Este é um trabalho só de leitura e medição.

- Não criei a pasta 2.25 nem alterei a 2.24, a 2.23 ou a `ff3_v2`. Também não rodei nada pesado.
- O pesquisador já decidiu a regra para a 2.25: "quando o ITR traz uma quantidade de ações impossível e um FRE entregue até a data tem a quantidade certa, vale o FRE", igual para todas as companhias.
- Este relatório propõe uma definição operacional dessa regra, mede o efeito dela e lista onde o código muda.

Fontes:

- Código da 2.24 (`Trabalho Fama 3 Fatores/ff3_v2_24`), com sha256:
  - `scripts/e02_documentos_acoes.py`: `754c41a9…`;
  - `scripts/e04_capitalizacao.py`: `73f9e659…`;
  - `camada_dados/scripts/v2_06_acoes.py`: `4f6537f8…`;
  - `camada_dados/scripts/v2_07_montar.py`: `b15e6d01…`.
- Saída contemporânea da 2.24: `variantes/contemporanea/dados/capitalizacao_documental.parquet`, sha256 `b838dab897ee95d563b5e11b02f5dc62652035cf7b8ad896f619840979c20b97`.
- Tabelas do e02 na mesma pasta: `acoes_docs_emitidas(_temporal)`, `acoes_docs_fluxos`, `eventos_ledger`, `conversoes_classe`.
- `camada_dados/dados/fre_capital.parquet`, de onde vem o valor do capital em reais.
- `data/live/capitalizacao/erro_provado.csv` do master `eb0f764c`: 361 linhas, sha256 `c30747d2…`.
- Script da medição: `scripts/medir_regra_itr_fre.py.txt`, só de leitura.

## 1. Onde a quantidade de cada mês é escolhida hoje

O processo tem duas etapas: o e02 decide quais documentos valem, e o e04 escolhe um deles por mês.

**e02 (`scripts/e02_documentos_acoes.py`)**

- **Livro de documentos.** Cada documento entra no livro com a quantidade emitida por espécie:
  - ITR/DFP, da composição do capital dos dados abertos ou do XML arquivado;
  - FRE 17.1, posição do ano na data de entrega: `fre_emitidas`, linha 43; a referência do FRE é a própria entrega, linhas 72–75;
  - lotes curados.
- **`cadeia`, linha 1081.** Para cada documento, decide:
  - a escala x1/x1000 contra o FRE: `escala`, linha 300;
  - a base antes ou depois de um evento: `alinhar_base`, linha 524;
  - os descartes antes da triagem, linhas 1116–1133:
    - composição total zero;
    - PN igual à ON no mesmo documento (`dup`, linha 1118, que só pega a PN **igual** à ON);
    - errata por reapresentação;
    - lote de descartes documentais.
  - a **triagem de coerência**: `triagem`, linhas 397–427.
- **Como a triagem decide.** Ela compara cada documento com os vizinhos, já normalizados pelos eventos.
  - Um valor é descartado quando está mais de 5 vezes acima ou abaixo dos dois vizinhos, e os vizinhos concordam entre si dentro de 2 vezes.
  - Ou quando está mais de 50 vezes longe do único vizinho.
- **Por que a IMC passa.** A triagem não pega dois ITR seguidos com o mesmo erro.
  - O ITR 3T26 162471 tem por vizinho o 2T26 160721, com o mesmo x100.
  - Assim que o 3T26 entra, o 2T26 deixa de ser "isolado": o vizinho seguinte concorda com ele.
- **Contemporânea.** `estados_contemporaneos`, linha 1179, refaz a `cadeia` em cada corte só com os documentos entregues até ele. Cada documento passa a ter estados por intervalo (`acoes_docs_emitidas_temporal`).

**e04 (`scripts/e04_capitalizacao.py`)**

- **`escolher`, linhas 55–81, chamada na linha 875.** Para cada mês, a âncora é o documento não descartado no estado válido em `a`, entregue até `a`.
  - Ganha a menor distância |referência − d|, com até 200 dias de referência depois de d.
  - Desempates: referência ≤ d, entrega mais recente, ITR/DFP antes de FRE, maior versão, `doc_id`.
- **O FRE não tem prioridade de conteúdo.** Ele só ganha quando a referência dele, que é a data de entrega, está mais perto de d. Um ITR com quantidade absurda, mas não descartado, ganha do FRE sempre que está mais perto.
- **Projeção.** A âncora escolhida é levada até d por `motor_quantidades.projetar`, com eventos, aumentos e conversões.

## 2. Definição operacional proposta e medição

### Definição

É uma regra igual para todas as companhias. Vale para cada espécie (ON, PN) cuja âncora do mês é um ITR ou DFP.

1. **FRE de comparação.** É o FRE da mesma espécie entregue até `a`, no estado válido em `a`, não descartado, o de entrega mais recente.
   - A referência dele deve estar a até 400 dias da referência do ITR.
   - Não pode haver conversão entre espécies (`conversoes_classe`) entre as duas referências.
2. **Quantidade esperada na referência do ITR.**
   - Em geral, é a do FRE pela mesma normalização de eventos do e02 (`q_normalizada`, que respeita a base de cada documento).
   - Quando há aumento ou redução de capital da espécie (`acoes_docs_fluxos`, entregue até `a`) entre as duas referências, é a do FRE mais os fluxos, ajustada pelos eventos.
3. **Quantidade impossível.** Basta um dos três critérios:
   - **(i) escala:** ITR ÷ esperada = 10^k, com k ≠ 0, dentro de 2% (x10, x100, x1000…);
   - **(ii) classe que o FRE não tem, copiada de outra espécie:** o FRE traz zero na espécie, o ITR traz quantidade positiva, não há aumento da espécie entre as referências, e a quantidade do ITR é a da outra espécie do **mesmo documento** vezes 10^k, dentro de 2%. É o caso da PN da IMC, que vale a ON × 10;
   - **(iii) capital em reais no campo de quantidade:** a quantidade do ITR é igual, dentro de 0,5%, ao valor do capital do FRE em reais ou em milhares de reais, e difere da esperada por 2 vezes ou mais. É o caso da Revee.
4. **Efeito.** O ITR é descartado nessa espécie (nova evidência `interna_quantidade_impossivel_contra_fre`), e vale a quantidade do FRE.
   - Na medição, troquei a quantidade da linha pela do FRE projetada.
   - No código, o ITR descartado sai da escolha do e04, e entra o documento seguinte mais perto. Em geral é o FRE ou outro documento com a mesma quantidade; na IMC de novembro, por exemplo, entra a nota explicativa curada.

**O que fica de fora, de propósito:** uma divergência grande que não é potência de 10, sem cópia e sem capital em reais. A medição abaixo mostra que quase sempre ela é mudança real de capital que o FRE de comparação ainda não trazia.

### Resultado sobre a contemporânea da 2.24 (toda a história)

**Universo:**

- 58.088 linhas com `me_documental`, das quais 53.523 mensais;
- 59.946 combinações de linha e espécie com âncora ITR/DFP;
- 55.236 delas têm FRE na janela de 400 dias.

**Regra proposta, critérios (i) a (iii):**

| | Linhas | Mensais | Companhias | Meses mensais | Período |
|---|---|---|---|---|---|
| Regra proposta | 53 | 49 | 17 | 37 | 2016-08 a 2026-11 |

- Disparos por espécie:
  - escala: 39 (28 x10, 7 x100 na ON; 3 x10 e 1 x1000 na PN);
  - classe copiada: 7, todas da IMC;
  - capital em reais: 11, que são Revee, Marisa (022055) e RNI (020451).
- Conferência posterior, só como diagnóstico: comparei com o primeiro documento da espécie entregue **depois** de `a`.
  - Em 49 dos 53 disparos por espécie, o documento seguinte confirma o FRE.
  - Nos 4 restantes, o documento seguinte repete o mesmo erro do ITR: a PN da IMC de 2026-08 a 2026-10 e uma ON da Fica (020630) em 2026-10.

**Alternativas medidas e não propostas:**

- **Classe sem a exigência de cópia** (`casos_regra_ampla.csv`): dá 64 linhas, mas soma 11 disparos por espécie. Dois deles são cópias negativas:
  - Localiza (019739): a PN foi criada de verdade em 29/12/2025 e o FRE seguinte confirma;
  - Sabesp: a PN = 1 é a ação de classe especial.
- **Só o fator, sem escala, cópia ou capital** (`so_fator_X*.csv`): o documento seguinte quase sempre confirma o ITR. Ou seja, é mudança real de capital que o FRE ainda não trazia. A Gol (019569) em 2025, depois da recuperação judicial, está entre esses casos.

| X | Mensais | Companhias | Seguinte confirma ITR | Seguinte confirma FRE |
|---|---|---|---|---|
| 2 | 239 | 42 | 254 | 13 |
| 5 | 98 | 17 | 98 | 2 |
| 10 | 67 | 10 | 67 | 0 |
| 50 | 5 | 2 | 8 | 0 |

### Os 20 maiores casos (mensais, pela diferença de valor de mercado)

O arquivo é `top20_regra_proposta.csv`. VM é o valor de mercado em R$, e "seguinte" é o documento entregue depois de `a`.

| Companhia | Mês | ITR/DFP (ID, quantidade) | FRE (ID, quantidade) | Critério | VM antes | VM depois | Seguinte |
|---|---|---|---|---|---|---|---|
| CSN Mineração 025585 | 2026-03 | DFP 155318, ON 54.320.445.380 | 148524, 5.485.338.835 | escala x10 | 268,6 bi | 26,9 bi | FRE |
| Grupo Mateus 025186 | 2022-10 | ITR 119647, ON 22.093.460.790 | 114142, 2.209.346.079 | escala x10 | 161,3 bi | 16,1 bi | FRE |
| Grupo Mateus 025186 | 2022-09 | idem | idem | escala x10 | 145,8 bi | 14,6 bi | FRE |
| Grupo Mateus 025186 | 2022-08 | idem | idem | escala x10 | 141,8 bi | 14,2 bi | FRE |
| Automob 027707 | 2026-04 | ITR 152990, ON 3.788.605.704 | 144559, 1.894.302.852 (antes do grupamento 1/50) | escala x100 | 53,7 bi | 0,54 bi | FRE |
| Automob 027707 | 2026-02 | idem | idem | escala x100 | 50,6 bi | 0,51 bi | FRE |
| Automob 027707 | 2026-01 | idem | idem | escala x100 | 50,2 bi | 0,50 bi | FRE |
| Automob 027707 | 2025-11 | idem | idem | escala x100 | 48,9 bi | 0,49 bi | FRE |
| Automob 027707 | 2026-03 | idem | idem | escala x100 | 48,9 bi | 0,49 bi | FRE |
| Automob 027707 | 2025-12 | idem | idem | escala x100 | 47,2 bi | 0,47 bi | FRE |
| IMC 023574 | 2026-11 | ITR 162471, ON 28.667.654.000 e PN 2.866.765.400 | 155177, ON 286.676.540 e PN 0 | escala x100 + classe copiada | 19,9 bi | 0,18 bi | (sem documento ainda) |
| Cruzeiro do Sul 025526 | 2024-03 | DFP 135364, ON 3.645.425.520 | 127069, 367.048.752 | escala x10 | 17,4 bi | 1,75 bi | FRE |
| Marisa 022055 | 2017-09 | ITR 67798, ON 899.597.000 | 65370, 204.085.999 | capital em reais | 8,44 bi | 1,91 bi | FRE |
| Marisa 022055 | 2017-08 | idem | idem | capital em reais | 6,41 bi | 1,46 bi | FRE |
| Afluente T 022179 | 2023-12 | ITR 131594, ON 630.850.000 | 125920, 63.084.700 | escala x10 | 5,42 bi | 0,54 bi | FRE |
| Afluente T 022179 | 2024-01 | idem | idem | escala x10 | 5,11 bi | 0,51 bi | FRE |
| Afluente T 022179 | 2023-11 | idem | idem | escala x10 | 5,00 bi | 0,50 bi | FRE |
| Afluente T 022179 | 2023-10 | idem | idem | escala x10 | 4,86 bi | 0,49 bi | FRE |
| Telebras 011258 | 2016-10 | ITR 59131, ON 97.437.783 e PN 21.002.999 (base anterior ao grupamento 1/10 de 04/04/2016) | 47975, mesmas quantidades | escala x10 nas duas | 4,05 bi | 0,40 bi | FRE |
| RNI 020451 | 2017-01 | ITR 60651, ON 512.438.000 | 56029, 43.769.808 | capital em reais | 3,45 bi | 0,19 bi | FRE |

Na Automob e na Telebras, o ITR e o FRE trazem o mesmo número, ou números que diferem por um fator, mas um grupamento separa as duas referências. A normalização de eventos do e02 mostra que o ITR continuou na base anterior ao evento, e o documento seguinte confirma a quantidade do FRE ajustada.


### Quantas das 361 linhas do `erro_provado.csv` a regra resolveria sozinha

O cruzamento está em `erro_provado_x_regra_proposta.csv`.

- Em 353 das 361 linhas, o `antes` casa com o `me_documental` da contemporânea 2.24. Outras 4 não têm linha mensal nela.
- **A regra dispara em 10 linhas e resolve 9**, com o valor dentro de 1% do `depois` do registro:
  - 6 da Automob, 2025-11 a 2026-04 (camada `correcao_v15_3`);
  - IMC 2026-10 e 2026-11 e Revee 2026-11 (camada `curadoria_mes_novo_20261207`).
- **Dispara sem resolver: RNI (020451) 2016-12** (camada `correcao_v17`). O registro dá 231.073.503,60; a regra dá 151.236.453,60, com o FRE 56029 de 43.769.808 ON. O registro usa outra quantidade documentada, e essa linha fica com o registro.
- **As outras 351 linhas são de outros mecanismos.** Nenhuma regra de "ITR impossível" as alcança:
  - versão de FRE ausente nos dados abertos;
  - documento entregue depois com referência anterior;
  - tesouraria;
  - sucessões;
  - PN fantasma da camada, entre outros.
  Três linhas do mês novo são desse tipo: OceanPact, PDG e Gafisa.
- **Achado:** 39 das 49 linhas mensais em que a regra dispara **não estão no registro**. São erros na contemporânea da 2.24 sem correção, por exemplo:
  - CSN Mineração 2026-03;
  - Grupo Mateus 2022-08 a 2022-10;
  - Cruzeiro do Sul 2024-03;
  - Marisa 2017;
  - Afluente T (022179) de 2023-10 a 2024-01.
  A 2.25 corrige essas linhas pela regra. Sem a 2.25, elas precisariam entrar no registro uma a uma.

## 3. Os quatro defeitos da série `mktcap_serie_v2` (camada_dados)

A série é a quantidade diária por espécie que `v2_06_acoes.py` monta a partir de âncoras (ITR/DFP, FRE, B3 atual), eventos e aumentos. `v2_07_montar.py` a valoriza.

**(a) PN fantasma: as âncoras zero são jogadas fora.**

- Trecho, em `v2_06_acoes.py`, linhas 328–330:
  ```
  if g["emitidas"].max() <= 0:
      continue
  g = g.filter(pl.col("emitidas") > 0)
  ```
- Efeito: depois que a PN é extinta, a última PN positiva continua na série. Em `v2_07_montar.py`, linhas 226–233, ela vira `_sem` (espécie sem classe cotada) e é valorizada pelo preço da classe mais líquida, com a marca `especie_sem_cotacao_estimada_pela_mais_liquida(PN)`. Casos: Contax, Manguinhos e Azul.
- Mudança:
  - manter as âncoras com zero;
  - em `serie` (linhas 128–239), tratar `v == 0` como passo para zero (`trat = "zero_documentado"`, `q = 0`) antes de `math.log(v / q)`;
  - com `q == 0`, uma âncora positiva seguinte reinicia a série (`q = v`);
  - em `v2_07`, linha 231, uma espécie com circulação zero não gera `_sem`.

**(b) O FRE só é usado antes do primeiro ITR/DFP.**

- Trecho, em `v2_06_acoes.py`, linhas 299–301:
  ```
  # FRE só antes do primeiro ITR/DFP da companhia
  ini_itr = itr.group_by("company_id").agg(pl.col("data").min().alias("ini_itr"))
  fre = fre.join(ini_itr, on="company_id", how="left").filter(pl.col("ini_itr").is_null() | (pl.col("data") < pl.col("ini_itr"))).drop("ini_itr")
  ```
- Efeito: um aumento de capital que só aparece no FRE não entra na série até o ITR seguinte. Casos: Gafisa, PDG e Viveo.
- Mudança:
  - apagar o filtro das linhas 300–301, para que o FRE entre como âncora em toda a história, datado na entrega;
  - na conferência de âncoras (linhas 213–233), o FRE passa pelos mesmos testes do ITR;
  - com a regra da seção 2 aplicada também aqui, um ITR impossível contra o FRE vira `itr_impossivel_contra_fre_ignorado`.

**(c) Grupamento aplicado duas vezes.**

- Trechos, em `v2_06_acoes.py`:
  - `ancoras_itr`, linhas 37–46: a âncora ITR/DFP só tem `data` (= `data_ref`), sem a data de entrega;
  - o ramo do resíduo em `serie`, linhas 213–233: `explicado_por_evento`, com `TOL_EVENTO = 0.02` na linha 29.
- Efeito: um ITR com referência antes da data ex, entregue depois dela e já na base posterior, entra como `mudanca_de_capital_nao_datada`. Isso acontece porque o resíduo junta o evento com um aumento e passa da tolerância de 0,02. Depois disso, o evento é aplicado de novo. O ITR seguinte vira `defasagem_de_base_ignorada`, e a B3 atual vira `escala_suspeita_ignorada`. Caso: AZTE.
- Mudança:
  - incluir `DT_RECEB` na âncora (de `cvm_composicao` ou `indice_versoes_cvm`);
  - em `serie`, antes do ramo `explicado_por_evento`: se há evento com data ex entre a referência e a entrega e `v` está mais perto de `q × razão` do que de `q`, a âncora passa para a data ex. É a mesma decisão de `alinhar_base` no e02, linha 524.

**(d) Capital em reais posto no campo de quantidade.**

- Trecho, em `v2_06_acoes.py`, linhas 213–233: o último ramo (`trat = "mudanca_de_capital_nao_datada"; q = v`, linha 233) aceita qualquer quantidade sem evento, salto ou potência de 10.
- Efeito: o ITR com 120.115.000 (o capital em R$ mil) entra como mudança de capital. Caso: Revee.
- Mudança: antes desse ramo, um `elif` que compara `v` com `Valor_Capital` do FRE mais recente entregue até a data (`fre_capital.parquet`), em reais e em milhares, com tolerância de 0,5%. Se for igual, `trat = "capital_em_reais_ignorado"` e `q` fica. É o critério (iii) da seção 2.

## 4. Onde a regra entra no código da 2.25 (proposta)

- **e02, em `cadeia`.** Um novo descarte antes da triagem, junto dos de `pre` (linhas 1116–1133), com evidência `interna_quantidade_impossivel_contra_fre`.
  - Aplica os critérios (i), (ii) e (iii) contra o FRE entregue até `data_pub` do ITR, com a normalização de `triagem` e os fluxos de `fluxos`.
  - Como `estados_contemporaneos` refaz a `cadeia` só com os documentos entregues até cada corte, a exigência "FRE entregue até a data" sai de graça.
  - O e04 não muda.
- **camada_dados.** As quatro mudanças da seção 3, a (d) com o mesmo critério (iii).
- **Testes.** Os 53 casos de `casos_regra_proposta.csv` e as 9 linhas do registro resolvidas viram conferência da 2.25. As alternativas não propostas (`casos_regra_ampla.csv` e `so_fator_X*.csv`) viram controle negativo: Localiza, Sabesp e Gol não podem mudar.

## Arquivos

- `casos_regra_proposta.csv`: as 53 linhas, com antes e depois, documentos, critério e confirmação posterior.
- `top20_regra_proposta.csv`: a tabela acima.
- `casos_regra_ampla.csv`: classe sem a exigência de cópia.
- `so_fator_X2.csv`, `so_fator_X5.csv`, `so_fator_X10.csv`, `so_fator_X50.csv`: só o fator, não proposto.
- `erro_provado_x_regra_proposta.csv`: as 361 linhas do registro contra a regra.
- `resumo.json`: as contagens.
- `scripts/medir_regra_itr_fre.py.txt`: a medição, com `python -I`, só leitura.

**Limites da medição.**

- O VM depois é aproximado:
  - a quantidade emitida da linha é escalada pela razão FRE/ITR;
  - a tesouraria e o preço são os da linha;
  - na PN, o valor das classes é escalado pela circulação.
- Não refiz a escolha de âncora do e04. No código, o documento que entra no lugar do ITR descartado pode ser outro, com a mesma quantidade, como a nota curada da IMC.
