# Capitalização única no pacote

Parte das [pendências abertas](../PENDENCIAS_PROXIMA_VERSAO.md). Seção 0o, parte da capitalização única: o que falta conferir na rodada inteira, as decisões que valem, as erratas e a tesouraria. Revisto em 24/12/2026.

## 0o. Levar ao pacote o que ainda vive em scripts (decisão de 05/12/2026)

**Situação: feito.** As etapas 1 a 7 (07 e 08/12/2026) levaram as regras a `marketdata/live/capitalizacao.py` e a [versionado/live/capitalizacao](../../../versionado/live/capitalizacao/LEIA_ME.md), onde estão os registros, as constantes e a origem de cada camada. O passo a passo está em [ATUALIZACAO.md](../../operacao/ATUALIZACAO.md). A cadeia da FF3 roda pelo pacote ([FF3.md](../../operacao/FF3.md)). A formação da base recebe a capitalização pelo passo `configurar-capitalizacao` da cadeia, e a execução da base inteira já confere a cobertura dos meses da formação. As 8 regras anteriores à v15.3 têm documento em `estruturais.json` (PRs 146 e 149).

### O que falta, para a Base 4.0

Tudo abaixo depende da saída definitiva da FF3 2.25, que só existe no computador do pesquisador, salvo quando está dito que dá para adiantar na nuvem.

- **O registro contra a FF3 2.25.** Os dois registros foram escritos sobre as tabelas da v15.3 e da 2.24. Sobre a rodada final4 da 2.25 (código 5cef5375), 468 linhas dão um terceiro valor, e não só as 17 da GOL. Decidido pelo pesquisador em 24/12/2026 ("O documento mais novo na data"): o desfecho de cada uma está em `versionado/live/capitalizacao/erro_provado_contra_base.csv` ([auditoria](../../../versionado/audits/erro_provado_ff3_20261224/LEIA_ME.md)).
- **Tesouraria conferida na 2.25.** O controle da tesouraria em escala trocada parava em 199 linhas mensais de 66 documentos. Lidos em 24/12/2026, todos certos como estão ([auditoria](../../../versionado/audits/tesouraria_conferida_20261224/LEIA_ME.md)). A rodada definitiva pode usar outros documentos, que terão de ser lidos.
- **Errata do registro (24/12/2026).** Na 005983 (Tecelagem São José, 80 linhas) e na 016861 (4 linhas), o `depois` conta as ações a um preço que é a soma das duas classes, e o valor (ou o do aumento) sai em dobro. Na lista vale a base. A 022500 de 2016-01 saiu do registro: as ações novas só negociaram em 02/02/2016 ("Contar desde a entrega").
- **As 40 linhas de [linhas_para_o_registro.csv](../../../versionado/audits/capitalizacao_base_inteira_20261208/LEIA_ME.md)** têm documento e conta. Conferidas sobre a rodada definitiva da 2.25 (24/12/2026): 39 já saem certas e a 025747 de 2026-02 fica como está, porque o documento que prova o capital maior chegou em março. Nenhuma entra no registro. **Resolvida.**
- **020257 (Taesa), 2012-07.** Os dois aumentos da oferta de 2012 (atas IPE 345194 e 348974) já entram na 2.25 a partir de 2012-08. Só falta 2012-07, em que a ata do primeiro foi entregue no próprio mês (20/07/2012): 263.498.907 ações na linha contra 335.498.907. A ata foi lida e a linha está curada ([atos dos 16 aumentos](../../../versionado/audits/ff3_atos_16_aumentos_20261224/LEIA_ME.md)), e a rodada definitiva dá 227.517.711 ON e 107.981.196 PN, a soma certa. **Resolvida.**
- **025747 (Infracommerce), 2026-04.** A linha da 2.25 tem 131.528.524 ações, e o ITR seguinte, 137.793.747 (4,8% a mais). **Está certa assim:** a ata de 29/04/2026 dá até três dias úteis para creditar as ações, ou seja, até 05/05, depois do último pregão de abril. As linhas de 2025-12 a 2026-03 já estão nas 40 acima.
- **027677 (Atom Educação), de 2024-12 em diante.** A 2.25 já conta o desdobramento de 04/09/2024. A dúvida que resta é a tesouraria: a DFP 144697 diz 1.318 mil ações, mas o balanço tem os mesmos 1.318 em milhares de reais, o que sugere o custo digitado no lugar da quantidade. Sem a nota explicativa nada muda.
- **025208 (Track & Field), 2020-10.** O ITR que a tabela antiga lê é de antes da oferta e não traz a PN. A 2.25 tem a PN da oferta em `fluxos_curados_2_25.csv`; conferir a linha.
- **Outras linhas mensais que a triagem da P11 apontou como erradas** ([triagem_dezembro_p11.csv](../../../versionado/audits/conferencia_20261209/pc/parte_p11/triagem_dezembro_p11.csv)) e que não estão no registro: 004146 2014-12, 011762 2013-12, 011991 2011-12, 013765 2011-12, 014133 2015-12, 021482 2013-12, 023426 2017-12, 024260 2021-12, 025160 2025-12, 026069 2021-12 e 027740 2017-12. A maioria tem documento curado na 2.25. Conferir cada uma na saída definitiva.
- **021148 (Tenda), ITR 2T26 v2 (ID 160192).** A composição do capital está em milhares. É o único caso em `pendentes` de `estruturais.json`: a linha do mês novo fica sem valor, com a causa, até a triagem.
- **Linhas que divergiam da 2.24:** 021148 2026-09, 014320 2016-09 e 023485 2017-06 e 2017-09. Conferir junto com o `antes`.

**Fechados em 24/12/2026, conferidos na saída `_r69` da 2.25:** a Alphaville (025275), com 22.415.794 ON e R$ 0,53 bilhão no lugar de R$ 29,7 bilhões, e a Taesa de 2012-08 em diante.

Se a base sair pelo mês novo, e não pela base inteira, a `dezembro_formacao` de 2026-12 não entra, porque ela só existe em junho de 2027. Na base inteira ela entra.

### Decisões do pesquisador que valem

- **05/12/2026:** levar ao pacote tudo o que vivia em scripts.
- **07/12/2026, etapa 4 (D1, D2, D3 e D5):** no mês novo, os meses até o último completo ficam congelados; o mês é completo quando o preço é do último pregão da B3; correção de estrutura vai a `estruturais.json` e erro provado, ao registro único.
- **07/12/2026, etapa 5 (D7 e D8):** a parte C vale nas linhas novas, com o FRE dos dados abertos e o patrimônio conhecidos até a data.
- **07/12/2026, "Só quando a base for refeita":** correção provada de mês congelado entra no registro e só vale quando a base inteira é refeita, para todas as companhias de uma vez.
- **07/12/2026, "Exigir sempre":** toda linha do registro tem sha256, também a que fica sem valor.
- **07/12/2026, FF3 2.25:** quando o ITR traz uma quantidade impossível e um FRE entregue até a data tem a certa, vale o FRE. Regra igual para todas, ligada pela chave `QUANTIDADE_IMPOSSIVEL_CONTRA_FRE`.
- **07/12/2026:** refazer a base inteira a partir da FF3 2.25, sem congelar nada.
- **08/12/2026, "Parar e listar para curadoria":** linha do registro cujo `antes` não bate com a linha-base nova para a execução.
- **08/12/2026, "Regras no pacote, com documento":** units e direitos econômicos viram regra em `estruturais.json`; as linhas isoladas vão ao registro.
- **23/12/2026, "Devolver o valor provado":** 020125 em 2026-06, que a v12.3 anulou, fica com o valor da linha-base.

### Erratas

- **Schulz (014664) nos meses sem formação.** A v17 e o Bloco 8 somaram a PN de classe U só nos meses de formação (março, junho, setembro e dezembro, 49 linhas de 2013-06 a 2026-09). As outras 136 linhas mensais de 2011-05 a 2026-09 com a classe fora do conjunto ficam sem a PN: por exemplo, 2026-07 e 2026-08 com R$ 0,68 e 0,69 bilhão, entre 2026-06 com 1,71 e 2026-09 com 1,59 bilhão. A base inteira soma a PN em todo mês; vale a partir da Base 4.0.
- **Teste C de 2021 a 2026-09 (D8).** O teste de 03/12/2026 usou nesses meses o capital dos FREs de 2010 a 2020, que pode estar velho. A base inteira refaz o teste com os FREs atuais, o que pode tirar ou devolver valor a algumas linhas. Na rodada, listar as que mudam.
- **Estrutura na `dezembro_formacao` (22/12/2026).** A regra de `estruturais.json` só alcançava a linha mensal. Corrigido: na GOL (019569), as 11 linhas de 2015 a 2025 passam a ter a ON a 1/35 da PN (2019-12 vai de R$ 115,3 para 13,0 bilhões); na Schulz (014664), a PN entra de 2012 em diante. **A formação lê só as linhas mensais** (`market_signals.market_value`), então o valor de mercado da v17 e das bases publicadas não muda por isto.

### Limites que ficam

- **Versões do FRE no teste C:** a leitura supõe que o pacote dos dados abertos traz todas as versões de cada FRE. A CVM às vezes deixa só a última. Nesse caso a linha fica com o capital da versão anterior, nunca com o do futuro.
- **Calendário da B3:** um fechamento extraordinário no fim de um mês futuro pede ajuste em `capitalizacao.dias_sem_pregao`.
- **Linha retirada depois do congelado:** no mês novo, a companhia que some da linha-base fica sem linha, listada em `diferencas_passado.csv`.
- **Série `mktcap_serie_v2`:** é só a referência do detector e nada nela muda valor. Os quatro defeitos achados em 07/12/2026 têm regra na 2.25 (PR 141).
- **Pastas do computador que não podem ser apagadas**, porque os sha256 do registro citam arquivos delas: `C:/motor_execucoes/fre_capital_20261207`, `curadoria_mes_novo_20261207/rad`, `curadoria_mes_novo_20261207/rad_161294_t2` e `trava_provas_20261210/rad`.

## Tesouraria por prova automática (fase E, E5, 14/12/2026)

O documento suspeito de tesouraria mil vezes maior é decidido por duas provas independentes da linha digitada: o balanço (custo médio da conta de ações em tesouraria contra a faixa de preço da ação nos cinco anos anteriores) e o FRE datado do RAD. A composição dos documentos vizinhos não decide sozinha, porque repete o erro do formulário (CEG 016616 e Wetzel 011991). O FRE é julgado na data da posição da tesouraria, não na entrega. O código está em `marketdata/live/tesouraria_prova.py` e `tesouraria_registro.py`, e a regra, em `versionado/live/capitalizacao/tesouraria_prova.json`. O gerador nunca sobrescreve o registro.

Os seis documentos com posição superada foram corrigidos (camada `conferencia_e5d_20261214`, 36 linhas). A posição superada no resto da tabela ganhou regra na 2.25 (`TESOURARIA_POSICAO_MAIS_RECENTE`, PR 114).

Abertos:
- **019100 (Contax), FRE 7683 e 8138.** O fator 4 vem do desdobramento de 200 e do grupamento de 50 do mesmo ato, de 18/01/2010. Nenhum documento diz em que base estão as 169.220 ações em tesouraria de 31/12/2010, e o caso segue como `pendente` em `eventos_fora_do_razao_lidos_2_25.csv`.
- **011991 (Wetzel), PN com quantidade zero de 2020-06 a 2022-02.** Na v15.3 a PN fica fora do valor de mercado nesses 21 meses. Conferir na saída da 2.25 se a quantidade da PN voltou; se voltou, as 21 linhas da camada `conferencia_t2_20261211` pedem a tesouraria da PN na escala certa (217 ações, pelo item 15.1 dos FRE 95205 e 105335).

## Tesouraria na base das emitidas do mesmo documento (fase E, E5v/E5w, 20/12/2026)

- **Decidido (20/12/2026, cartão "A mesma base das emitidas"):** no ITR ou DFP com evento de ações entre o balanço e a entrega, a tesouraria segue a base provada para as emitidas do mesmo documento; sem prova, fica na data do balanço (`TESOURARIA_BASE_DAS_EMITIDAS`, PR 124).
- **Decidido (20/12/2026, cartão "Tratar como já na base nova"):** o documento entregue antes da data ex e já com a quantidade nova é tratado como antecipado (`ANTECIPADO_PELA_QUANTIDADE`, PR 127). Isso corrige 025399 (2024-09 e de 2024-11 a 2025-02) e 016101. A 011258 foi corrigida no PR 128 e a 012653 de 2014-03, no PR 130.

Ficam como estão:
- **011975, dezembro de 2018:** o documento anterior que provaria a base tem 727 dias. É linha de dezembro, que a formação não lê.
- **021180, DFP 131109 v2:** a data efetiva vai para a reapresentação, 8 meses depois, sem efeito relevante no valor.
- **004650 e 017671:** sem prova direta da base.

As pendências de quantidade da FF3 2.25 estão em [ff3_2_25_quantidade.md](ff3_2_25_quantidade.md) e [ff3_2_25_alertas.md](ff3_2_25_alertas.md).

## Tesouraria do ITR/DFP conferida pelas vizinhas (fase E, E5z, 21/12/2026)

Decisões do pesquisador de 21/12/2026, todas programadas na 2.25 (PRs 129 e 132; as chaves estão em [FF3.md](../../operacao/FF3.md)):

- **Escala, "O valor que bate com os vizinhos"** (`TESOURARIA_ESCALA_PELOS_VIZINHOS`). Sem vizinha na mesma ordem de grandeza, a linha fica sem valor, com a causa.
- **Espécie, "A do FRE ou do anterior"** (`TESOURARIA_ESPECIE_DO_FRE_OU_ANTERIOR`).
- **Sinal, "Sem sinal, se um vizinho confirmar"** (`TESOURARIA_NEGATIVA_PELO_MODULO`).
- **Acima de 10% das emitidas, "NA até um documento confirmar"** (`TESOURARIA_ACIMA_DE_10PCT_CONFIRMADA`). Algumas posições reais ficam sem valor até o documento seguinte: 006173 (4 linhas), 016632 (3) e 011312 em 2022-05.

Os casos lidos depois estão corrigidos ou certos: 020028 e 022365 (PR 137), 021180 (curada), 004537 (PR 144), 002429 e 011991 (PR 132), 019909 e 014826 (certas em milhares).

Abertos:
- **Linhas sem valor por tesouraria indeterminada:** 41 linhas de 12 companhias na prova E5aa2. Ler o item 15.1 das que faltam pede 18 documentos do RAD (cerca de 133 MB), só no computador. Ficam sem valor, com a causa.
- **22 posições negativas de FRE:** seguem para leitura.
- **027910, PN de 2025-06 e 2025-09:** campos trocados no documento. Fica como limitação; as linhas de 2025-10 a 2026-02 que os usam estão sem valor.
- **Quadro com zero em tesouraria e conta diferente de zero no balanço:** 311 documentos de 87 companhias, tratados em [ff3_2_25_alertas.md](ff3_2_25_alertas.md).

## Leitura da tabela da Base 4.0 (F2, 26/12/2026)

Tabela de 64.715 linhas (sha256 5c526124…), comparada com a `ff3_capitalizacao_unica_20261203`. Nada parou na lista do erro provado, a cobertura de 09/2026 é de 282 companhias, as mesmas de agosto, e as 12 linhas da Schulz saíram como na prova.

- **Mudanças nas formações da `rodada5_base`.** 763 linhas de 210 companhias mudam mais de 20%, 471 ganham valor e 49 perdem (45 pela regra da liquidez). Li pelos dados, sem abrir documento, as 195 sem correção do pacote que mais que dobram ou caem mais da metade: em todas em que há preço da ON nas duas tabelas (174) o preço é o mesmo, e o que muda é a quantidade. Em 169 ela vem de documento entregue depois do que a tabela antiga usava, e nenhuma usa documento posterior ao mês. Nas 23 com documento anterior ao da tabela antiga, 19 ficam a menos de 2% da série independente (`mktcap_serie_v2`); as outras são 011975 12/2020, 022055 09/2024, 025160 12/2025 e 025526 03/2021, a ler.
- **Aumento de capital contado antes de o preço cair.** Em 016101 06/2026, 020060 09/2014, 020478 10/2022 e 11/2023 e 025160 01/2026, a quantidade sobe de 5 a 500 vezes num mês e a cotação só cai no seguinte. A conta segue a regra (ações do documento vigente vezes o preço do fim do mês), mas o valor do mês fica de 3 a 5 vezes o do seguinte. **Duas são meses de formação, lidas em 27/12/2026 e certas pela regra que vale (a ação conta desde a homologação):** na 020060, a ata do conselho de 30/09/2014, entregue no mesmo dia (IPE 440749), homologa a emissão; na 016101, a homologação é de 26/06/2026 (IPE 1539104), retificada em 07/07/2026 para 157.368.947 ações (IPE 1542591). Nas duas o aumento é do próprio mês, e o preço é o do último pregão dele. Nenhuma ata diz o dia do crédito. A auditoria da base (F6) deve listar as duas como capitalização de um mês só: o valor cai a cerca de um quarto e um terço no mês seguinte.
- **Os outros três meses que destoam** já vinham assim: em 004782 08/2019 e 021725 05/2014 o preço oscila com a quantidade parada, e em 024112 12/2025 o preço da PN cai antes de a emissão de 01/2026 entrar.
- **Schulz, 10 e 11/2026:** R$ 5,42 e 5,44 bilhões, por um negócio de 100 ações ordinárias a R$ 30. Ficam na trava, como previsto, e são posteriores à cobertura da base.
- **Refeita em 27/12/2026 sobre a FF3 do PR 259** (`capitalizacao_rodada6_pr259`, sha256 6c376872…): só mudam as 16 linhas da 007811 entre 05/2012 e 07/2013, com o valor da prova; os casos para curadoria, o erro provado e as correções são iguais byte a byte. A leitura acima vale para ela.
