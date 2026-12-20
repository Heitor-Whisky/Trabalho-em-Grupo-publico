# E5u: as 10 DFP de 31/12 na cadeia FF3 2.25

Rodada em 20/12/2026 no PC. Código: master `d8533d7`, com as duas chaves ligadas, `TESOURARIA_POSICAO_MAIS_RECENTE` e `conversoes_curadas`. A rodada parte de uma cópia da `_e5p`. Nenhum código foi alterado, e a `_e5p` ficou intacta: 190 de 190 arquivos com o mesmo sha depois da rodada.

## 1. Por onde as DFP 2010-2019 entram

O e02 (`itr_dfp_arquivados`) lê documentos arquivados por duas portas, ambas a partir de `FONTES = BASE / "fontes"` (`comum.py`):

- **(a) Lotes de XML do ENET.** São `recuperacoes_v212`, `v213`, `v219` e `v220`, cada um com `composicao/manifesto_coleta.csv` e `composicao/xml/<ID_DOC>/`. A lista desses lotes é fixa no código.
- **(b) Zips arquivados.** São achados pelo glob `recuperacoes_*/**/docs/*.zip`, com nome `<CVM6>_<data_entrega>_<ITR|DFP>_<id>.zip`. Esses entram como `origem_arquivo = zip_arquivado`.

Na `_e5p` há 993 DFP de 2010-2019 com ações emitidas na linha ON: v212 99, v213 327, v219 19, v220 542 e zip 6. Elas cobrem 895 pares companhia-data de 208 companhias.

**Qual contagem vale: 878 ou 895.** Os 878 são da minha E5q (`parte_e5q_dfp_faltantes`, situação `tem`). Lá conto pares companhia-ano de 31/12, de 205 companhias, que atendem a quatro condições:

- a companhia está entre as 452 do universo;
- a DFP traz a quantidade de ações (emitidas e tesouraria);
- existe linha na capitalização que possa usar a posição;
- o exercício termina em 31/12.

Os 895 acima são outra coisa: pares companhia-data de referência de DFP de 2010 a 2019 com emitidas ON na entrada do e02 (`cadeia_entradas_itr`), sem as outras condições. A diferença deve vir de companhias fora do universo ou sem linha que use a posição, de exercícios que não terminam em 31/12 e de pares sem a tesouraria (como o 022055 de 2018). Não reconciliei os 17 um a um. Para dizer o que a base já tem e pode usar, vale o 878. O 895 só descreve o que o e02 lê.

As 10 DFP novas entraram pela porta (b), sem mudar código:

- copiei byte a byte o `ff3_v2_25/fontes` do OneDrive para `C:/motor_execucoes/fontes_e5u_20261220/fontes` (23.889 de 23.889 arquivos com o mesmo sha);
- pus os 10 zips em `recuperacoes_e5u/docs/`;
- apontei a config para a cópia com `"constantes": {"FONTES": ...}`;
- declarei a cópia em `scripts/insumos_e5u_largo.csv`.

O `verificar_fontes.py` provou que `FONTES` apontava para a cópia e que o glob achava os 10 zips. A rodada registrou zero leituras fora da declaração.

A data de publicação e a versão de cada uma vieram do `indice_versoes_cvm`, onde as 10 estão.

## 2. Celgpar 021393: mecanismo, sem decisão

As duas DFP de 31/12/2010 dizem o mesmo, em milhares:

| DFP | versão | entrega | ON integralizadas | ON em tesouraria | PN |
|---|---|---|---|---|---|
| 8617 | v2 | 27/05/2011 | 32.774 | 0 | 0 |
| 9688 | v3 | 13/06/2011 | 32.774 | 0 | 0 |

Os FRE 9042 (2011 v6) e 9772 (2011 v8) trazem, no quadro de movimentação da tesouraria do exercício de 2010, para as ON:

| item | quantidade | valor |
|---|---|---|
| saldo inicial | 32.780.366 | R$ 973.837.590,00 |
| cancelamento | 6.120 | R$ 73.252,47 |
| saldo final | 32.774.246 | R$ 973.764.337,53 |

Esses números são os mesmos do capital social em 22/07/2010 e em 21/12/2010. O preço médio, R$ 29,71, é o capital dividido pelas ações. O mecanismo, portanto, é que **o quadro de tesouraria do FRE foi preenchido com o capital social**. O quadro de negócios com ações em tesouraria está vazio. A mesma posição se repete em 19 FRE, do 9042 ao 31876 (2013 v6), e todos já estão em `acoes_docs_tesouraria_fre_para_leitura`.

## 3. Resultado da rodada

A rodada `cadeia --desde e02_documentos_acoes --so-registrar` levou 1.532 s, com pico de 2,93 GB e saída 0. O e02 abriu os 10 zips, e nenhuma leitura ficou fora da declaração.

### O que o e02 decidiu para cada DFP

Ver `cadeia_entradas_registro_arquivados_10_dfp.csv`. As 10 foram incluídas, todas com evidência de escala contemporânea.

| DFP | companhia | ×1000 aplicado |
|---|---|---|
| 34636 | 011312 | sim |
| 25161 | 014460 | sim |
| 8617 | 021393 | sim |
| 9688 | 021393 | sim |
| as outras 6 | | não, escala 1 |

Esse é o mesmo resultado que a E5t inferiu.

### Linhas de `capitalizacao_documental` que mudam

São 208 linhas, chaveadas por companhia, finalidade e mês. O arquivo é `linhas_que_mudam.csv`.

| efeito | atribuição | linhas |
|---|---|---|
| NA ganha valor | as DFP novas | 159 |
| valor muda | as DFP novas | 8 |
| valor muda | conversões da E5s | 13 |
| só colunas auxiliares | as DFP novas | 19 |
| só colunas auxiliares | conversões da E5s | 6 |
| só colunas auxiliares | sem atribuição | 3 |

- As 19 linhas das conversões da E5s aparecem todas, como deviam, pois a `_e5p` não tinha a chave `conversoes_curadas`. Nenhuma ficou de fora (`e5s_ausentes.csv` = 0).
- As 3 linhas "sem atribuição" estão em `linhas_sem_atribuicao.csv`: 014460 em 2012-11 e 2012-12, e 020842 em 2016-02. Nenhuma tem atribuição mecânica, porque o documento da linha não é uma das 10 DFP. Em nenhuma delas o valor, as quantidades ou o documento mudam. O que muda são as marcas de reconciliação (`recon_*`). A causa está em `reconciliacao_quantidades`: a DFP nova entra no meio da sequência de documentos.
  - Em 014460, o par 22389 → 23962 vira 22389 → 25161 → 23962.
  - Em 020842, o par 52214 → 53214 vira 52214 → 53954 → 53214.

  Com isso mudam as marcas do mês vizinho.

**As 159 linhas que ganham valor:**

- **123 batem com as previstas pela E5t.** Todas ganharam valor, e a diferença ficou em 0 em 006173, 020265 e 021393. As outras diferem pouco: 011312 até 0,00004%, 020931 até 0,05%, 014460 até −1,5% e 020842 de −2% a −7,6%. A diferença na Magnesita é explicada abaixo.
- **36 são da Celgpar** e estão entre 2012-07 e 2019-04. A E5t não as estimou, porque a r3 não tinha preço nesses meses. A cadeia tem preço, mas é um preço repetido mês a mês (17,00 em boa parte de 2012, 13,99 e 9,00 depois), o que sugere ativo sem negócio. Não analisei isso aqui.

**A Celgpar inteira (117 linhas, de 2010-12 a 2020-04) usa a tesouraria zero da DFP 9688** (8617 em 2011-05). Só a tesouraria vem das DFP. As emitidas vêm de outros documentos que já estavam na `_e5p`:

- 32.774.246 ON, sem ×1000;
- `doc_ON` 4038 em dezembro de 2010, 9042 em 2011-05 e 9772 em 2011-06;
- `doc_ON` 92389 em 2020-04, com 77.928.432 emitidas. Com a regra da posição mais recente, a DFP de 31/12/2010 segue como a tesouraria válida até 2020, porque os FRE que dizem o contrário estão em "para leitura". Isso é efeito da regra vigente, não decisão minha.

**As 8 linhas com valor que muda:**

| companhia | meses | variação | causa |
|---|---|---|---|
| 014460 | 2013-03 e 2013-04 | +0,22% | DFP 25161 |
| 020265 | 2011-03 a 2011-05 | +0,12% | DFP 5891 |
| 020842 | 2016-03 a 2016-05 | +3,6% | ver Magnesita abaixo |

### Magnesita 020842, 12/2015 (`magnesita_2015_12.csv`)

- **`dezembro_formacao` 2015-12** era NA, porque o estado estava indeterminado: o documento das emitidas era o 52214 e o da tesouraria era o 57747. Agora usa só a **DFP 53954**:
  - ON emitidas 267.161.334, com referência em 31/12/2015, antes do grupamento 5:1;
  - tesouraria de 1.300.000 na DFP, que a cadeia lê como posição **posterior** ao grupamento (`pos_evento`, referência efetiva 15/01/2016, `origem_base_tesouraria = documento_anterior`) e volta para a base anterior, dando 6.500.000,2;
  - ações em circulação 260.661.333,8;
  - valor de mercado documental **R$ 755.917.868** = (267.161.334 − 6.500.000,2) × 2,90.
- **De onde vem a diferença de −7,6% para a E5t.** A E5t estimou R$ 817.713.388,6 = (283.270.134 − 1.300.000) × 2,90. Ela usou as emitidas antigas da linha (doc 52214), e não as da DFP. A diferença tem duas partes:
  - cerca de −5,7% vem das emitidas, que caem de 283.270.134 para 267.161.334 (16.108.800 a menos);
  - cerca de −2% vem da tesouraria, de 1.300.000 para 6.500.000,2.
- **Nos meses de 2016-06 e 2016-07, a diferença de −2% é a mesma divergência no sentido oposto.** A E5t leu os 1.300.000 como anteriores ao grupamento e dividiu por 5 (260.000). A cadeia os lê como posteriores e usa 1.300.000 sem conversão.
- **Base de cada número, sem decidir.** Dentro da mesma DFP 53954, a cadeia trata:
  - as emitidas como de 31/12/2015, ainda antes do grupamento (`base_do_documento = indeterminada`);
  - a tesouraria como posterior (`pos_evento`, referência efetiva 15/01/2016, `ln_tes_base_pre` = −2,479 e `ln_tes_base_pos` = −0,870 contra o ITR 51710, que tinha 15.508.800).
- **O que a DFP diz.** O XML de composição (`ComposicaoCapitalSocialDemonstracaoFinanceiraNegocios.xml`, `CodigoEscalaQuantidade` 0) traz `QuantidadeAcaoOrdinariaCapitalIntegralizado` 267161334 e `QuantidadeAcaoOrdinariaTesouraria` 1300000. O balanço traz "Ações em tesouraria" de −48.625 mil reais em 31/12/2015. Não li as notas explicativas, que vêm num anexo. A queda de 283.270.134 para 267.161.334 (16.108.800) é compatível com um cancelamento de ações em tesouraria no 4º trimestre. A tesouraria do ITR 51710 era de 15.508.800. Fica a seguinte leitura possível: depois do cancelamento, os 1.300.000 seriam anteriores ao grupamento. Isso não está provado aqui. **Atualização (E5v):** as notas da DFP 53954 provam o cancelamento dos 16.108.800 em 12/11/2015. Também provam que os 1.300.000 foram comprados a R$ 2,80, antes do grupamento. Ver `../parte_e5v/LEIA_ME.md`.
- A reconciliação aponta na mesma direção, mas só para as emitidas:
  - 53954 → 53214 (FRE de 04/02/2016) concorda: 267.161.334 / 5 dá 53.432.265, como publicado;
  - 52214 → 53954 diverge em −16.108.800.
- **`mensal` 2015-12** não muda: valor de mercado 776.507.868,6, ITR 51710 e emitidas 283.270.134.
- **2016-03 a 2016-05** passam a usar a tesouraria 1.300.000 da DFP 53954 no lugar de 3.101.759,9 (ITR 51710 convertido), contra 53,4 e 52,3 milhões de emitidas já agrupadas. Por isso sobem 3,6%.
- **Ponto a olhar:** para a mesma data de 31/12/2015, o documento 57747 (entregue em 17/06/2016) diz 2.804.400 `pos_evento`. A partir de 2016-06 a cadeia ainda usa o 53954, com 1.300.000. Mais detalhes em `acoes_docs_tesouraria` da `_e5u`.

### Outras tabelas

`tabelas_comparadas.csv` lista as 86 tabelas comparadas. As que diferem ficam todas nas 7 companhias das DFP, mais as 3 da E5s em `reconciliacao_quantidades`:

- `acoes_docs_arquivados`, `acoes_docs_emitidas(_temporal)`, `acoes_docs_tesouraria(_temporal)`, `cadeia_entradas_itr` e `cadeia_entradas_registro_arquivados` só ganham linhas das 10 DFP;
- `acoes_docs_tesouraria_fre_para_leitura` muda nas 7 companhias com a mesma contagem de linhas, ou seja, mudam colunas, não linhas.

## Arquivos

- `scripts/`: config `v2_25_pacote_pc_e5u.json`, declaração `insumos_e5u_largo.csv`, `tudo.sh` (preparo, rodada e comparação), `verificar_fontes.py`, `sob_trava_e5u.py`, `e5u_comparar.py`, `rodar.sh`, `esperar_e_rodar.sh`, `recomparar.sh` e `copiar.sh`.
- `saidas/`: as tabelas citadas acima, `log_e5u_comparar_e5u.txt`, `tempo_memoria.json`, `sha_dfp_na_copia.txt`, `sha_e5p_antes.txt` e `tudo.log`. O `tudo.log` vai sem a barra de progresso do git e traz as provas: fontes 23.889 de 23.889, `_e5p` 190 de 190 antes e depois, `FONTES` na cópia, o glob com os 10 zips e as aberturas no e02 com 0 fora da declaração.
- `scripts/ler53954b.py`: lê a composição da DFP 53954 dentro do zip aninhado, com `python -I`.

A comparação falhou duas vezes por nome de coluna repetido no script (`dif_pct` e `ano_mes`). Corrigi os aliases e rodei de novo com a trava livre. A cadeia não foi refeita.

## O que ficou no PC

Nada disso foi apagado. Apagar depende de OK.

| pasta | tamanho |
|---|---|
| `C:/motor_execucoes/ff3_pacote_v2_25_e5u` | 358 MB |
| `C:/motor_execucoes/fontes_e5u_20261220` | 4,1 GB |
| `C:/motor_execucoes/ff3_fonte_20261213/repo_e5u_d853` (worktree) | 554 MB |
