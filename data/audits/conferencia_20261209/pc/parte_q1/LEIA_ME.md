# Parte Q1: provas que ficaram soltas (11/12/2026)

Esta parte confere, em documentos baixados do RAD da CVM, linhas da capitalização que ficaram sem prova nas partes anteriores. Nada aqui foi gravado em `data/live`. As propostas estão no formato dos registros e só entram se o pesquisador aprovar.

**Estado.** Passos 0 a 3 feitos (commit 06d592d2). Validação das propostas feita (seção "Validação", abaixo). Os passos 4 e 5 vêm nos próximos commits.

## Passo 0: documentos

- Baixei 40 FRE completos do RAD e 10 documentos do IPE (`indice_fre_baixados.csv`, `indice_ipe_baixados.csv`, com sha256).
- Escolhi as versões pelo índice de dados abertos da CVM (`fre_cia_aberta_AAAA.csv`). A versão vigente num mês é a última entregue até aquela data (`q1_0_lista.csv`, `q1_0_lista2.csv`).
- Os arquivos baixados são dados não confiáveis. Ficam em pasta própria (`C:/motor_execucoes/pendencias_quantidade_20261211/baixados*`), são lidos com `python -I` e nada deles é executado.
- O sha256 de um mesmo FRE pode mudar entre downloads, porque o RAD remonta o zip a cada pedido. Por isso o sha256 citado é o do download de hoje.

## Passo 1: 008427 (Estrela), 9 linhas

- **O que o documento diz.** O 18.1 remete ao 18.2. O 18.2 transcreve o art. 7º do estatuto: a PN participa dos lucros "em igualdade de condições" com a ON e tem prioridade de dividendo de 6% sobre o capital da espécie. Não há múltiplo entre as classes. É o mesmo caso da 000094.
- **O texto não mudou.** O 18.2 é idêntico nas quatro versões vigentes, de 10/2013 a 11/2015 (o script confere o sha256 do texto).
- **As quantidades batem.** As da linha são as do 17.1: 5.388.995 ON e 10.777.990 PN. O 17.3 está vazio, e no COTAHIST o fator é 1 e não há marcador.
- **Proposta:** 9 entradas de `liquidez_conferida` em `proposta_liquidez_conferida_q1_1.json`, cada uma com o FRE vigente no mês.

## Passo 2: units e Renova

**Composição das 7 units.** Está em `proposta_composicao_units_q1_2.json` e `units_q1_2.csv`. O script confere que cada frase citada está no texto do documento.

| Unit | Composição | Documento |
|---|---|---|
| VVAR11 | 1 ON + 2 PN | Estatuto no IPE 397082 (art. 7º §1); os FRE antigos não dizem |
| CPLE11 | 1 ON + 4 PNB | FRE 103665 |
| TAEE11 | 1 + 2 | FRE 18266 |
| KROT11 | 1 ON + 6 PN | FRE 2013 |
| ABRE11 | 1 + 2 | FRE 10293 |
| STBP11 | 1 + 4 | FRE 1786 |
| CTAX11 | 1 + 4 | FRE 28811 |

Ainda falta, e depende do PC: o controle de preço com `conferir_units` e a explicação do desvio de cerca de 6% da CTAX11 em 2015–2016. Uma pista para isso: houve desdobramento de 1 para 5 na migração de 2013. Também falta o documento do fim da STBP11 (unificação em 08/2016), que ainda não baixei.

**Renova (021636), 10 linhas** (22 contando as duas tabelas e a dezembro_formacao). O detalhe está em `renova_classificacao_q1_2.csv`. Todos os documentos citados foram entregues antes do mês da linha.

| Mês | Classificação | Por quê |
|---|---|---|
| 2013-08 | desmente | A linha tem 156.508.015 ON e 73.523.850 PN. O FRE 31048 traz o capital de 12/08/2013, com o aumento de 356.849 units e a conversão de 30.552 ON em PN (comunicado IPE 390724). Em 27/08 houve mais 10 conversões (IPE 391974). No fim do mês eram 156.834.302 ON e 74.268.110 PN. |
| 2015-08 a 2015-11 | prova | A quantidade da linha é a da RCA de 06/05/2015 (IPE 469746). A ata homologa o aumento por exercício de opções e dá o novo capital: 236.883.455 ON e 81.889.474 PN. Pela regra A, a ação conta desde a homologação. **Ponto para o pesquisador:** o documento da quantidade é a ata; o FRE estava atrasado. |
| 2015-12 e 2016-01 a 2016-04 | desmente | Em 18/12/2015, 9.424 ON foram convertidas em PN (IPE 495791; FRE 52971 a partir de 2016-01). O total de ações está certo, só a divisão entre as classes muda: 236.874.031 ON e 81.898.898 PN. |

As propostas da Renova:

- `proposta_liquidez_conferida_renova_q1_2.json` traz 4 entradas, uma para cada mês de 2015-08 a 2015-11.
- `renova_erro_provado_sem_valor_q1_2.json` traz 6 meses de erro provado, na camada `conferencia_q1_20261211`. Faltam os valores antes/depois. Eles seguem o método da P12b (quantidade do documento × preço por ação da unit) e saem do motor depois da rodada.
- Nos meses de 2015-12 a 2016-04 o total não muda. Se o preço por ação for o mesmo nas duas classes, o valor de mercado fica igual ao da via da conferida.

## Passo 3: 008605 (Metalgráfica Iguaçu)

**Houve grupamento de 50 para 1 em 2015.** Os documentos e o COTAHIST mostram isso:

- A AGE de 29/04/2015 aprovou o grupamento. O 17.1 do FRE 47733, entregue em 26/05/2015, passa de 104.172.000 para 2.083.440 ON e de 208.344.000 para 4.166.880 PN.
- O aviso IPE 467181 diz que as ações passam a ser negociadas grupadas a partir de 29/05/2015.
- No COTAHIST, a MTIG4 vai de 0,05 em 27/05 para 1,90 em 29/05, com o marcador EG (`cotahist_mtig_2015_2016.csv`).

**As linhas de 2015-05 a 2016-06 estão na mesma base.** Têm a quantidade e o preço posteriores ao grupamento (`linhas_008605_2015_2016.csv`). Logo, não há erro provado a propor para 2015/2016.

Há duas observações que não são erro de base:

- Em 2015-12 e 2016-01 a ON não tem preço próprio. Esse é o tratamento de preço da linha, não um problema de base.
- O grupamento de 30 para 1 de 2016 (linhas de 2016-07 a 2017-01) e a linha 2022-12 já estão em `erro_provado.csv`. As linhas 2016-05 e 2016-06 já estão conferidas.

## Scripts

Ficam em `scripts/`, na ordem de execução:

1. `q1_0_lista.py`: escolhe as versões a baixar.
2. `baixar_lista_rad_v2.py` e `q1_baixar_ipe.py`: baixam os documentos.
3. `q1_0b_inventario.py`, `q1_0c_textos.py`, `q1_0d_textos_web.py` e `q1_pdf_texto.py`: extraem os textos, inclusive os PDFs anexos. Rodam com o anaconda base, que tem o pypdf, sempre com `-I`.
4. `q1_1_008427.py`, `q1_2_units.py`, `q1_2b_renova.py` e `q1_3_008605.py`: fazem a leitura e montam as propostas.

## Validação (depois da rodada5)

Rodei `q1_6_validar.py` pelo `conferir --teto 4`, com o código e os registros do master e1ca0abb, numa pasta de rascunho. Nada foi gravado em `data/live`. O pico de memória foi de 1,48 GB. Os resultados estão em `validacao/`.

**Os leitores aceitam tudo:**
- `liquidez_conferida`: as 13 entradas (9 da 008427 e 4 da Renova). O registro vai de 161 para 174.
- `erro provado` da Renova, camada `conferencia_q1_20261211`: 6 linhas mensais em `erro_provado.csv` e a linha dezembro_formacao de 2015-12 em `erro_provado_dezembro.csv`. Nenhuma delas já estava no registro.

**Só as linhas propostas saem da trava,** nas duas tabelas: as 9 da 008427 e as 10 da Renova. Nenhuma linha entra na trava, e nenhuma outra sai. A trava cai de 51 para 32 linhas na v15.3 e de 53 para 34 na 2.24 bruta.

**Antes e depois da Renova** (`validacao/quadro_erro_provado_q1.csv`). O depois soma, por classe, a quantidade do documento vezes o preço por ação da RNEW11 (unit ÷ 3), como na P12b.

| mês | antes (R$ mi) | depois (R$ mi) | efeito |
|---|---:|---:|---:|
| 2013-08 | 2.463,6 | 3.351,0 | +36% |
| 2015-12 (mensal e dezembro) | 6.694,2 | 2.752,1 | −59% |
| 2016-01 | 6.056,7 | 2.043,3 | −66% |
| 2016-02 | 6.056,7 | 1.185,8 | −80% |
| 2016-03 | 6.056,7 | 1.275,1 | −79% |
| 2016-04 | 6.056,7 | 1.450,4 | −76% |

O efeito vem quase todo do preço. O antes usa o último negócio da ON, pouco negociada; o depois usa a unit, que é o papel líquido. Em 2015-12 e 2016 a quantidade total não muda, só a divisão entre as classes.

**Units: o controle pelos preços (`conferir_units`, uma unit de cada vez):**

| unit | pregões | desvio mediano | resultado |
|---|---:|---:|---|
| VVAR11 | 673 | 0,8% | conferida |
| CPLE11 | 662 | 0,4% | conferida |
| TAEE11 | 2.260 | 0,3% | conferida |
| KROT11 | 9 | 27% | poucos pregões, fica sem conferência pelos preços |
| ABRE11 | 0 | — | sem série da PN, sem conferência |
| STBP11 | 0 | — | sem série da PN, sem conferência |
| CTAX11 | 353 | 2,5% | **reprova** (tolerância de 2%) |

- **CTAX11.** O desvio muda no meio do período: −1,1% em 2013 e −0,5% em 2014, depois +4,3% em 2015 e +5,0% em 2016 (mediana por ano; `validacao/ctax11_precos_diarios.csv`). Os FRE de 12/2015 e 03/2016 (RAD 52443 e 54043) repetem "1 ação ordinária e 4 preferenciais", e nenhum evento do 17.3 muda a proporção depois de 2013. O documento, portanto, não sustenta outra composição. A leitura mais provável é preço velho da ON e da PN: 96% do free float estava em units desde 10/2013, e em 2015–2016 só 69 e 74 pregões tiveram as três negociando. Isso, porém, é hipótese, e não prova. A CTAX11 fica fora da proposta e vai à curadoria.
- **KROT11.** Os FRE de 2010 e de 10/2012 dizem 1 ON + 6 PN. Os 9 pregões com as três negociando não fecham (27%), e a P10 já tinha visto isso. Mantenho a KROT11 na proposta porque o documento é claro, mas com esta ressalva para o pesquisador.
- **Efeito nos casos:** 29 casos mudam, todos de VVAR, KROT e TAEE (`validacao/units_casos_mudam_*.csv`).
  - 18 linhas de VVAR e TAEE deixam de ser caso: a composição registrada resolve o "unit é o papel líquido".
  - 3 linhas de VVAR e 5 de KROT entram na trava, como queda ou alta acima do limite, e só mudam com documento.
  - 3 linhas de KROT ficam como já decididas.

**A proposta final de units é `proposta_composicao_units_q1_6.json`:** VVAR11, CPLE11, TAEE11, KROT11, ABRE11 e STBP11, com `entrega` e `fim`. O fim é a entrega do documento que encerra a unit: comunicado ao mercado ou ata da AGE no IPE, ou o FRE da ABRE11. A TAEE11 segue negociando e fica sem fim.
