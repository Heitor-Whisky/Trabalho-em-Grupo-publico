# Medições de 08/12/2026: rota única da DRE e liquidez de doze meses da classe

Duas medições pedidas no tópico em 08/12/2026, só leitura. Nenhum valor, regra, arquivo da rodada4, `erro_provado.csv` ou `estruturais.json`
foi mudado. As duas medem regras iguais para todas as companhias e deixam a escolha para o pesquisador.

- Entradas: trilha da rodada4 (`pit/reintegrado/analytical_long.parquet` da release; os valores da linhagem da release batem com ela em
  136.759 células, 0 diferenças), base viva `viva_20261125_rodada4/base_principal.parquet`, capitalização documental contemporânea da v17
  (`data/research/ff3_capitalizacao_v17_20261030`, a que a base usa) e a COTAHIST da B3 de 2010 a 2026.
- Código: `scripts/` (salvos como `.py.txt`; rodam com o Python do P314). Saídas: `parte1_rota_unica_dre/` e `parte2_liquidez_classe/`.

## Parte 1: rota única da DRE

### O mecanismo, em português simples

O valor de doze meses (TTM) de cada conta da DRE pode sair de quatro rotas:

- **R**: os doze meses publicados no documento;
- **A**: o anual anterior mais o acumulado do ano menos o acumulado do ano anterior;
- **Q**: a soma dos quatro trimestres no corte;
- **S**: os trimestres aceitos.

Hoje cada conta escolhe a própria rota. Numa mesma linha a receita pode vir de Q e o lucro de S. Aí a margem mistura duas aritméticas, e o
lucro pode não fechar com o LAIR menos o IR. A regra medida põe todas as contas de um conjunto na **mesma** rota: a primeira, numa ordem
fixa, que tem valor válido (candidato sem motivo de recusa; S sem bloqueio) para todas as contas do conjunto. O resultado descontinuado
acompanha como na regra da identidade do lucro: só restringe quando tem valor em alguma rota. O lucro dos controladores vai para a rota do
lucro total e fica NA sem candidato nela.

Conjuntos: **dre** (receita, EBIT, LAIR, IR e lucro) e **alternativa** (receita, EBIT e lucro, como pedido). Uma mudança é material
quando passa de 4.000 e de 0,5% (a tolerância da identidade do lucro).

### Três escolhas que mudam o resultado (iguais para todas as companhias)

1. **Ordem das rotas.** RQAS é a ordem do motor: publicados; entre a soma no corte e o acumulado, a soma, salvo evidência melhor do
   acumulado; os aceitos só onde o motor deixou vazio. RAQS é a ordem da regra da identidade do lucro. Com RAQS, 11.748 linhas do painel
   passam para uma rota que nenhuma conta delas usa hoje (quase sempre de Q para A). Isso é efeito da ordem, não da rota única: com RQAS são
   59 linhas.
2. **Conta sem valor válido em nenhuma rota.** "Restringe": a linha inteira do conjunto fica NA. "Livre": a conta não restringe a escolha,
   como o descontinuado, e só ela fica NA. **Esta escolha decide quase todo o NA**: 110 linhas NA no painel contra 8; 66 na base contra 4.
3. **Validade.** "Estrita": só os candidatos limpos. "Publicado": também o valor que a célula publica hoje, na rota de onde veio. A
   diferença é pequena (110 contra 109 linhas NA no painel).

### Números (painel da trilha: 19.537 linhas, 19.424 com valor; base viva rodada4: 11.663 linhas)

Linhas com rotas misturadas hoje: dre 1.380 no painel e 737 na base; alternativa 1.276 e 685.

| Variante (conjunto dre) | Escopo | Linhas NA | Cias | Células viram NA | Células mudam (material) | Linhas com valor mudado | Células ganham valor |
|---|---|---|---|---|---|---|---|
| RQAS, estrita, vazia restringe | painel | 110 | 64 | 527 | 210 | 190 | 168 |
| RQAS, estrita, vazia restringe | base | 66 | 43 | 333 | 100 | 93 | 0 |
| RQAS, estrita, **vazia livre** | painel | 8 | 5 | 52 | 210 | 190 | 168 |
| RQAS, estrita, **vazia livre** | base | 4 | 3 | 29 | 100 | 93 | 0 |
| RAQS, estrita, vazia restringe | painel | 110 | 64 | 527 | 1.679 | 718 | 168 |
| RAQS, estrita, vazia restringe | base | 66 | 43 | 333 | 724 | 318 | 0 |
| RQAS, publicado, vazia restringe | painel | 109 | 64 | 521 | 210 | 190 | 168 |

Com RAQS também mudam no arredondamento 8.700 células no painel (5.089 na base). O conjunto alternativa fica perto do dre: com RQAS,
estrita e vazia restringe, 324 células viram NA no painel (201 na base) e 188 mudam (89 na base). Todas as variantes estão em `resumo.csv`.

Causas do NA na base (RQAS, estrita, vazia restringe):

| Causa | Linhas | Cias |
|---|---|---|
| receita sem candidato válido | 50 | 37 |
| receita e EBIT sem candidato | 6 | 6 |
| EBIT sem candidato | 6 | 2 |
| rotas sem interseção | 4 | 3 |

Das 50 linhas da receita, só 15 tinham receita com valor na base. Nas outras, a regra apaga EBIT, LAIR, IR e lucro por causa de uma receita
que já era NA. É por isso que a escolha 2 pesa tanto.

**Lucro dos controladores.** Exigir a rota do lucro total já hoje, com as rotas atuais, deixa 520 células NA no painel (186 cias) e 333 na
base (137). O mecanismo: o lucro dos controladores tem candidato em A ou S, e o lucro total está em Q. Depois da rota única:

| Variante | NA no painel | Cias | NA na base | Cias | Mudanças materiais no painel |
|---|---|---|---|---|---|
| RQAS, vazia restringe | 589 | 214 | 387 | 161 | 13 |
| RQAS, vazia livre | 524 | 185 | 335 | 137 | 13 |
| RAQS, vazia restringe | 698 | 181 | 420 | 139 | 357 |

**Maiores efeitos** (`maiores_efeitos.csv`, os 20 maiores de cada conjunto):

- 009512 (2019-09): EBIT, LAIR e lucro somem porque a receita, já vazia hoje, não tem candidato (vazia restringe).
- 014826 (2021-09): a receita some porque o EBIT não tem candidato válido (vazia restringe).
- 002437 (2018-09): rotas sem interseção.
- 024392 (2024 a 2026): a receita só tem candidato em Q, e as outras contas estão em S.
  - Com vazia livre, a receita de 2025 e 2026 cai de cerca de 31 para 18 bilhões, porque o candidato Q limpo não é o valor publicado.
  - Este caso merece conferência no documento antes de qualquer decisão.

NA por conta e por ano: `na_por_conta_{painel,base_viva_rodada4}.csv` e `na_por_ano_*.csv` de cada variante. A célula a célula de RQAS
estrita está em `celulas_efeito.csv` (vazia restringe e vazia livre), e a linha a linha em `linhas_rotas.csv`.

## Parte 2: liquidez de doze meses da classe

### O mecanismo

Hoje, a classe sem negócio no mês vale pelo preço da mais líquida (`estimada_*`; o `me_*` da capitalização já vem a esse preço). A regra
medida olha os doze meses até o mês do valor de mercado e compara com um limite L. A classe que atinge L vale pelo próprio último preço da
janela, mesmo sem negócio no mês. A que não atinge vale pelo preço da mais líquida, mesmo com negócio no mês. Limites medidos:

- **L1**: pelo menos 1 pregão com negócio;
- **L2**: negócio em pelo menos 6 dos 12 meses;
- **L3**: negócio nos 12 meses;
- **L4**: pelo menos 60 pregões.

### COTAHIST

`C:/motor_execucoes/cotahist_20261208/` tem os ZIPs de 2010 a 2026, 619 MB. Nada foi baixado: todos os anos já estavam no repositório e
foram copiados, com sha256 e origem em `cotahist_indice.csv`. O arquivo de 2026 é o de 07/12/2026.

A leitura (`ler_cotahist.py`, com `python -I`) guarda o mercado à vista (TPMERC 010) em `cotahist_vista_2010_2026.parquet`.

### Como a classe é achada na B3

Uma série da B3 é o ISIN da ação sem o dígito. A série de cada companhia-classe é casada pelo preço: o fim de mês da série igual, ao
centavo, ao `p_*` da capitalização em pelo menos 2 meses, e em pelo menos metade dos meses em que as duas negociam. Isso cobre:

- as trocas de nome: ELET3 para AXIA3, TRPL4 para ISAE4;
- os rótulos diferentes: Petrobras PNA contra PETR4; Celesc PNA/PNB contra CLSC4.

Foram aceitas 703 séries (434 companhias) e rejeitadas 1.832, casamentos de preço por acaso. O resultado está em `mapa_classe_serie_b3.csv`.

### Conferências (`conferencias.csv`)

- Formações com duas classes ou mais: 3.094, em 106 companhias, com 6.807 classes.
  - A formação é companhia, data de referência e data do valor de mercado: a base tem duas formações para algumas datas, uma por calendário.
- O último preço próprio é igual ao da capitalização quando a classe negocia: 5.822 de 5.824.
- **Classes não medidas: 512.** Delas, 325 não têm série aceita. Em 187, a capitalização diz que a classe negociou no mês, mas a série não
  negociou. A regra não mexe nelas, que ficam como hoje.
  - Sonda pelo ticker (raiz mais o dígito da classe) nas não medidas sem negócio no mês: 294 sem nenhum negócio na janela, 4 com algum.
- Σ q × preço de hoje confere com `me_documental` em 3.077 formações e difere em 17 (`conferencia_soma_q_x_p_diferente_me_documental.csv`):
  - 005380, de 2018-09 a 2019-12: exatamente 11 vezes, porque a quantidade por classe e a de `me_documental` diferem por um fator 11. É
    achado da camada de capitalização, a conferir.
  - 011207: cerca de 3%.
  - Os efeitos abaixo usam Σ q × preço dos dois lados.

### Distribuição (`distribuicao_liquidez.csv`, só classes medidas)

- As 471 classes medidas sem negócio no mês:
  - 315 sem nenhum pregão em doze meses;
  - q75 de 2 pregões e q90 de 6;
  - volume q90 de R$ 74 mil.
- As outras 2.809 classes, que não são a mais líquida: mediana de 237 pregões, q10 de 42.

### Limites (`limites.csv`; efeito por formação em `efeito_vm_por_formacao.csv`)

| Limite | Sem negócio no mês que passam ao preço próprio (cias) | Com negócio que passam ao preço da mais líquida (cias) | Formações com VM muda > 1% / > 5% / > 20% | Cias com VM > 1% | Razão mediana quando muda | complete_mercado com VM > 5% |
|---|---|---|---|---|---|---|
| L1 | 144 (25) | 0 | 78 / 67 / 44 | 19 | 1,26 | 56 |
| L2 | 22 (13) | 101 (31) | 62 / 48 / 24 | 22 | 0,93 | 37 |
| L3 | 0 | 414 (51) | 186 / 142 / 66 | 40 | 0,89 | 110 |
| L4 | 0 | 361 (46) | 172 / 128 / 58 | 36 | 0,90 | 102 |

Com a regra medida, nenhuma linha fica NA: a classe abaixo do limite cai no preço da mais líquida. Nove classes em L1 têm o último negócio
antes de uma mudança de quantidade (grupamento ou desdobramento: q no mês do negócio difere em mais de 1% do q da formação). Elas ficam como
hoje e estão marcadas em `classes_formacoes.csv` (`q_mudou_desde_ultimo`).

Os efeitos grandes de L1 são preços reais da B3, não erro de leitura:

- 006629 (2021): a ON negociou a R$ 120 em 4 pregões, e a PN valia R$ 9,20.
- 008427: a ON negociou uma vez a R$ 1,86, e a PNA valia R$ 0,41.

O preço de uma classe com um ou dois negócios no ano pode ficar muito longe do da classe líquida. É exatamente o que o limite decide.

**Alternativa estrita**, para comparar: classe medida abaixo de L deixa o valor de mercado da formação NA.

| Limite | Formações NA | complete_mercado NA | Cias com alguma formação NA | Cias que perdem todas |
|---|---|---|---|---|
| L1 | 280 | 198 | 25 | 2 |
| L2 | 486 | 383 | 38 | 4 |
| L3 | 763 | 602 | 57 | 7 |
| L4 | 718 | 576 | 52 | 5 |

### Proposta de limites para decidir

L3 e L4 dão quase o mesmo resultado. Ficam três opções de natureza diferente:

- **L1**: um negócio em doze meses basta. É o mínimo, quase só ativa o preço próprio da classe sem negócio no mês e leva o VM para cima
  (razão mediana 1,26).
- **L2**: negócio em 6 de 12 meses. Faz as duas coisas: 22 classes passam ao preço próprio e 101 ao da mais líquida.
- **L4**: 60 pregões. É o mais exigente: 361 classes passam ao preço da mais líquida e leva o VM para baixo (razão mediana 0,90).

## Limites desta medição

- Parte 1: o efeito é medido célula a célula sobre a trilha. Não roda o motor, nem a formação, nem a estimação.
- Parte 2: a janela termina no mês do valor de mercado (data de formação), não na data de referência. O último preço próprio não é ajustado
  por proventos (só a marca de mudança de quantidade). As 512 classes não medidas ficam fora da regra.
- O 024392 (Parte 1) e o fator 11 do 005380 (Parte 2) pedem conferência no documento.
