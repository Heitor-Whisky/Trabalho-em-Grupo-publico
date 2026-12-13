# Capitalização única (03/12/2026)

Uma capitalização nova, feita numa só passada a partir da capitalização da auditoria de 28/11/2026, com as três partes combinadas no plano: A (erros provados de 2011 a 2019), B (recuo do valor de mercado com os FREs de 2010 a 2012) e C (escala de preço que contradiz o capital). Nada da v17 mudou. A origem não é alterada.

- Script: `data/research/ff3_capitalizacao_unica_20261203/corrigir.py`, executado da raiz do repositório.
- Saída: `capitalizacao_documental_contemporanea.parquet` na mesma pasta, com `correcoes_capitalizacao_unica.csv`, `revisao_b_documento_seguinte.csv`, `c_nao_testadas.csv` e `manifest.json`, que traz o sha256 de todos os insumos e das saídas.
- O script é idempotente e para (SystemExit) se qualquer insumo ou contagem mudar.

## O mecanismo, em português simples

O valor de mercado de uma companhia é a soma, classe por classe (ON, PN, PNA, PNB...), do número de ações vezes o preço da classe no último pregão do mês (data `d`). A formação da carteira lê só a linha `mensal` da capitalização, no próprio mês da formação, e dela só o valor de mercado (`me_documental`) e a data `d` (`marketdata/services/market_signals.py`, `market_value`). Por isso, a capitalização única muda só `me_documental`. As quantidades usadas ficam em colunas de registro acrescentadas ao fim.

O número de ações vem de um documento entregue à CVM até a data da formação (`a`). Nada entregue depois de `a` entra no valor.

Em 2010 e 2011, muitas companhias ainda não têm quantidade de ações nos dados abertos da CVM. A quantidade está no Formulário de Referência (FRE), no quadro de capital (17.1). Esse quadro é um histórico. Cada linha é uma posição numa data de aprovação, e há quatro tipos:

- **autorizado:** é só um limite e nunca é usado;
- **emitido:** as ações criadas;
- **subscrito:** as ações que alguém se comprometeu a comprar;
- **integralizado:** as ações já pagas.

Sem aumento de capital em andamento, emitido, subscrito e integralizado são iguais. Algumas companhias preenchem a linha de uma aprovação só com o aumento daquela data, e não com o total. O sinal contábil é simples. O capital em reais só cai com uma redução de capital, e o número de ações só cai com grupamento ou cancelamento. Então, uma posição que tem, ao mesmo tempo, menos da metade das ações e menos da metade do capital de outra posição anterior conhecida é o retrato de um aumento, não do total.

Desdobramentos, grupamentos e bonificações mudam o número de ações e o preço na data ex. A quantidade do FRE vale na data de entrega, não na data de aprovação: um evento com data ex antes da entrega costuma já estar no número.

## As regras (iguais para todas as companhias)

### Parte A: erros provados de 2011 a 2019

A parte A não mudou. Ela aplica os 126 vereditos `erro_provado` de `data/audits/capital_2011_2019_20261129/revisao_36.csv`. Em cada linha, `me_documental` passa do valor antes para o valor depois, com documento e sha256.

### Parte B: recuo com os FREs

Os FREs são a união de dois conjuntos lidos pelo mesmo leitor (`ler_fre.py`), com as mesmas colunas:

- `insumos_7d/` (o lote do 7d: 419 documentos, 1.326 posições);
- `complemento_fre_20261203/` (207 documentos, 674 posições, de 23 das 25 companhias que davam `sem_fre_lido` ou `documento_mais_novo_nao_lido`; baixados e lidos no computador do pesquisador em 03/12/2026, ver o `LEIA_ME.md` de lá).

O script confere o sha256 dos quatro arquivos e para se um mesmo documento aparecer nos dois conjuntos com conteúdo diferente; com conteúdo idêntico, ele entra uma vez. Hoje nenhum documento está nos dois. As regras abaixo não mudaram com o complemento.

**Os dois conjuntos não têm a mesma cobertura.** No 7d foi baixada só a última versão do FRE entregue até cada fim de trimestre (`insumos_7d/fre_a_baixar_se_aprovado.csv`). No complemento foram baixadas todas as versões (`complemento_fre_20261203/indice_25.csv`). A regra 1 escolhe a aprovação mais recente entre todos os FREs lidos, e as regras 2 e 4 olham as outras posições conhecidas. Então o resultado pode depender de quais versões foram lidas. O caso conhecido é a 017710 em 2011-06: com todas as versões, vence o documento 3155 (versão 2, de 06/10/2010), com aprovação em 31/12/2009 e as PN na classe 1 (PNA); as versões 3 a 12 e o FRE 8977 corrigem a aprovação para 27/09/2009. Com só a última versão por trimestre, como no 7d, venceria o FRE 8977, cuja linha "emitido" não divide as PN (a "integralizado" do mesmo FRE diz PNA), e a linha ganharia valor com o preço da PN, contra a regra 5. Ela fica NA (`classe_sem_preco`) nos dois casos certos. Para que isso não mude um valor sem aviso, há uma trava: **numa linha com valor, o FRE escolhido tem de ser o último FRE lido da companhia entregue até `a`**; se não for, o script para para conferência. Hoje vale nas 107 linhas com valor. A auditoria de 04/12/2026 conferiu também que esse último FRE é o último do índice da CVM entregue até `a` (contra `fre_a_baixar_se_aprovado.csv` no 7d e `indice_25.csv` no complemento). Para igualar de vez os dois conjuntos, seria preciso baixar as versões intermediárias das companhias do 7d.

O escopo (`ESCOPO_B`) são as linhas mensais de 2011-06, 2011-09, 2011-12 e 2012-03, os meses que a formação lê, que ficaram sem valor depois da parte A: 231 linhas (66, 58, 55 e 52). O pesquisador decidiu em 04/12/2026 ficar só nos meses lidos. A alternativa recusada, recuar até 12/2010, seria acrescentar `2010-12` e `2011-03` à constante; a formação não lê esses meses.

1. **Posição:** consideram-se as posições de todos os FREs lidos da companhia entregues até `a`, de tipo emitido, integralizado ou subscrito, com total maior que zero e aprovação até a entrega do próprio FRE. Uma posição com aprovação depois da entrega não é conhecida na entrega e sai, também do filtro de aumento e do capital da parte C. É o caso das posições de 02/09/2010 da 017973 nos documentos 2013 (entregue em 23/08/2010) e 2171 (30/08/2010): nenhuma linha as usa; a mesma posição volta a valer pelo documento 2999, entregue em 20/09/2010. Vale a de aprovação mais recente. Na mesma data, a ordem é emitido, depois integralizado, depois subscrito, como na auditoria de 2011 a 2019. Depois vale a entrega mais recente. O autorizado nunca entra.
2. **Filtro de aumento** (`K_AUMENTO = 0,5`): uma posição é "só aumento" se outra posição conhecida (entregue até `a`, com aprovação até a dela) tem mais que o dobro do total de ações e mais que o dobro do capital em reais. Se a posição escolhida pela regra 1 é só aumento, ela sai, e vale outra posição não marcada da mesma data de aprovação, na ordem emitido, integralizado, subscrito, depois a entrega mais recente (`AUMENTO_OUTRA_POSICAO = True`, decisão do pesquisador de 05/12/2026). Nas linhas com valor, a trava do último FRE lido (acima) faz dela uma posição do mesmo FRE. Sem outra posição não marcada, a linha fica NA com a causa `posicao_so_aumento`. Parcelas não são somadas, e a regra não volta a uma data anterior.
   - **Mudou em 04/12/2026.** Até 03/12, o script descartava a posição marcada e usava outra posição não marcada da mesma data. Isso ia além da regra então decidida e dava valor a 4 linhas, todas da 022454: o FRE 9510 (aprovação de 11/04/2011) traz "emitido" com 11.724.138 ações e R$ 1,88 milhão (só o aumento) e "integralizado" e "subscrito" com 69.190.450 ações e R$ 237,1 milhões; os FREs 11222 e 14600 (aprovação de 21/07/2011) trazem "emitido" com 100.170 ações e "integralizado" com 69.290.620. As linhas de 2011-06, 2011-09, 2011-12 e 2012-03 tinham 972, 783, 793 e 1.157 milhões, e passaram a NA. A de 2012-03 é lida pela base v17.
   - **Decidido em 05/12/2026.** O pesquisador escolheu a alternativa (`AUMENTO_OUTRA_POSICAO = True`): "a posição marcada sai, e vale outra posição não marcada do mesmo FRE e da mesma data". As quatro linhas voltam a ter valor, pela posição "integralizado" (69.190.450 ações no FRE 9510; 69.290.620 nos FREs 11222 e 14600), e a saída ficou idêntica à de 03/12 (commit 58efae2: as quatro saídas com o mesmo sha256). Os valores batem com o documento seguinte (FRE 16969, 69.290.620 ações) e com `mktcap_serie_v2`. Nenhuma outra linha depende dessa escolha.
3. **Documento mais novo:** se a própria linha da capitalização cita um documento de quantidade entregue depois do FRE escolhido e até `a`, e esse documento não foi lido aqui, a linha fica NA com a causa `documento_mais_novo_nao_lido`.
4. **Eventos da B3** (desdobramento, grupamento e bonificação, com data ex entre a aprovação da posição e `d`):
   - aprovado e com data ex depois da entrega do FRE, até `d`: o fator é aplicado à classe do ISIN;
   - data ex mais de 30 dias (`JANELA_EX_DIAS`) antes da entrega: presume-se que o evento já está no FRE (decisão do pesquisador de 05/12/2026). É uma presunção, não uma prova documental (ver "Janela de 30 dias", abaixo);
   - janela ambígua (aprovado até a entrega com data ex depois dela, data ex nos 30 dias antes da entrega, ou sem data ex): só passa com prova. A prova é outro FRE, entregue até `a` e antes da data ex, cuja quantidade da classe vezes a razão do evento dá a da posição (a 0,5%). Sem prova, a linha fica NA com a causa `evento_sem_prova`.
5. **Classes de PN:** a divisão vem do próprio FRE. Cada classe com ações precisa de preço próprio na linha: `p_ON`, `p_PN` quando o FRE não divide as PN, e `p_PNA` a `p_PND` quando divide. Um preço marcado `estimada_*` é de outra classe e não vale. Sem preço próprio, a linha fica NA com a causa `classe_sem_preco`. Nunca se usa o preço de outra classe.
6. **Tesouraria** (`TESOURARIA = "T2"`): ações em tesouraria iguais a zero, com a marca `sem_tes` em `tesouraria_unica`, como a capitalização atual já faz em 10.578 linhas (decisão do pesquisador de 04/12/2026). A alternativa recusada, T1 (NA com a causa `tesouraria_sem_documento`), continua implementada na constante.
7. **Valor:** soma de quantidade vezes preço, classe por classe.
8. **Trava de continuidade de preço** (`FATOR_SALTO = 2`): a lista de eventos da B3 é incompleta (ver "Limites conhecidos"), e um desdobramento fora dela entre a entrega do FRE e `d` passaria sem aviso pela regra 4. Por isso, numa linha com valor, o preço de cada classe usada é comparado mês a mês, do mês anterior à entrega do FRE até o mês de `d`. Um salto de mais de 2 vezes entre dois meses seguidos, sem evento da lista com data ex entre eles, para o script, salvo linha conferida uma a uma em `SALTO_CONFERIDO`. O fator 2 (o menor desdobramento usual, 1:2) é escolha de implementação, não validada. Hoje há um salto, conferido: **007544 em 2011-06**, ON de 0,41 em 05/2011 a 2,98 em 06/2011 e 3,10 em 07/2011, de volta a 0,57 em 08/2011, sem salto na PN. O FRE 9378 traz 14.566.031 ON e 28.026.779 PN, as mesmas do FRE 11631, usado pela capitalização de 09/2011 em diante. Não é evento não aplicado: a quantidade não muda; o salto é do preço, e a linha fica com o valor (60,5 milhões). O salto seguinte é de 1,93 vez (022330, ON de 0,58 em 10/2011 a 0,30 em 11/2011).

Outras causas de NA:

- `sem_fre_lido`: nenhum FRE da companhia entregue até `a` foi lido.
- `sem_quantidade`: há FRE, mas só com autorizado ou com zero.
- `posicao_ambigua`: o mesmo documento, tipo e data com duas quantidades. Não ocorreu.

### Parte C: escala que contradiz o capital

Vale para toda linha mensal com valor depois de A e B. A linha fica NA, com a causa `escala_contradiz_capital`, quando duas condições valem ao mesmo tempo e nenhum documento prova o fator de cotação (`FATOR_PROVADO`, vazio hoje):

- valor de mercado / capital social em reais > 1.000 (`LIMITE_C`);
- valor de mercado / patrimônio líquido positivo > 1.000.

O capital é o da última posição com valor do FRE entregue até `a`. O patrimônio é o `equity_total` do painel `bloco8_3` conhecido até `a`. O painel `bloco8_3` e os ZIPs de dados abertos do FRE não estão neste computador. Por isso, as razões das linhas que já tinham valor vêm de `insumos_7d/limite_escala/casos_extremos.csv`, gerado por `medir_limite.py` sobre a mesma origem. Esse arquivo traz toda linha com alguma razão acima de 100 ou abaixo de 1/100, e o script confere que o valor dele é o da origem. Uma linha fora do arquivo tinha as duas razões até 100, ou uma delas vazia. Se o valor dela não mudou, ou mudou menos de 10 vezes, ela não passa de 1.000.

Nas linhas da parte B, o capital vem dos FREs lidos (7d e complemento). As 107 linhas de B com valor passam pela mesma trava: todas ficam com a razão valor/capital até 1.000. A maior é 302 (022284 em 2011-06, ver "O que chama atenção"); a seguinte é 105 (022330 em 2011-06 e 2011-09). Então o teste de B não depende do patrimônio. Se uma regra nova levar alguma linha de B acima do limite, o script para, porque o patrimônio não está aqui.

**O capital tem fontes diferentes.** Nas linhas de B ele vem dos FREs lidos; nas demais (`casos_extremos.csv`) e no teste do computador (`teste_c_pc_*`), vem do índice aberto do FRE. Na mesma linha, a razão pode mudar muito: na 022330 em 2011-06, ela é 105 com o capital do FRE 9561 (R$ 4,2 milhões) e 442 mil com o capital do índice aberto (R$ 1.000, documento 6579). Por isso a razão valor/capital das linhas de B não é comparável à de `casos_extremos.csv`. O resultado não muda, porque a regra exige as duas razões acima de 1.000, e a razão sobre o patrimônio dessa linha é 116.

**Linhas fora do alcance da regra C.** A regra precisa das duas razões. Uma linha com patrimônio negativo ou ausente não tem razão sobre o patrimônio, e a regra C não tem como marcá-la. Isso vale para 5 das 107 linhas de B com valor, todas de 2011-06: 007544 e 022284 (patrimônio negativo: −R$ 114 milhões e −R$ 94 mil) e 008672, 014451 e 020036 (sem patrimônio conhecido até `a`). As cinco são lidas pelo painel de formação e não estão na base v17.

## Contagens

| Parte | Mudança | Linhas |
|---|---|---:|
| A | valor para valor | 119 |
| A | vazio para valor | 5 |
| A | vazio continua vazio | 2 |
| B | `recuo_fre`, vazio para valor | 107 |
| B | NA `sem_fre_lido` | 11 |
| B | NA `sem_quantidade` | 58 |
| B | NA `classe_sem_preco` | 46 |
| B | NA `posicao_so_aumento` | 9 |
| B | NA `documento_mais_novo_nao_lido` | 0 |
| C | NA `escala_contradiz_capital`, valor para vazio | 6 |

Sem o complemento eram 91, 80, 31, 19, 7 e 3. De 04/12 até a decisão de 05/12/2026, com a posição só aumento sempre NA, eram 103 e 13: as 4 linhas da 022454 ficaram em `posicao_so_aumento` e voltaram a `recuo_fre` com a decisão (regra 2). A e C não mudaram.

B por mês:

| Resultado | 2011-06 | 2011-09 | 2011-12 | 2012-03 |
|---|---:|---:|---:|---:|
| `recuo_fre` | 29 | 27 | 25 | 26 |
| `sem_fre_lido` | 4 | 3 | 2 | 2 |
| `sem_quantidade` | 19 | 14 | 13 | 12 |
| `classe_sem_preco` | 12 | 11 | 12 | 11 |
| `posicao_so_aumento` | 2 | 3 | 3 | 1 |

### O que o complemento mudou (72 linhas de 21 companhias, todas da parte B)

Comparação linha a linha com a saída anterior (commit 0f82d94), feita em 03/12/2026. A saída de 05/12 é idêntica à de 03/12, então a comparação vale para ela. Nenhuma linha de A ou C mudou, e nenhuma linha que já tinha valor em B mudou.

| Antes | Agora | Linhas | Companhias |
|---|---|---:|---|
| `documento_mais_novo_nao_lido` | `recuo_fre` | 3 | 017639 (2011-09 a 2012-03) |
| `sem_fre_lido` | `recuo_fre` | 13 | 008893 (3), 010596 (1), 014605 (4), 018139 (4), 022284 (1) |
| `sem_fre_lido` | `sem_quantidade` | 27 | 004723, 006017, 012840, 013412, 013854 e 014524 (4 cada), 008893 (2011-06) e 009415 (2011-06 e 2011-09) |
| `sem_fre_lido` | `classe_sem_preco` | 27 | 005991, 015369, 020257 e 021636 (4 cada), 010596, 022551 (3 cada), 009415 (2), 012220, 017710 e 017973 (1 cada) |
| `sem_fre_lido` | `posicao_so_aumento` | 2 | 017973 (2011-09 e 2011-12) |

As 16 linhas que ganham valor, conferidas contra o documento seguinte e contra preço × quantidade:

- **008893** (2011-09 a 2012-03): 11.298.298 ON, a mesma quantidade do FRE 18169 que a capitalização usa desde 2012-05. O valor é igual ao `mktcap_serie_v2` da linha.
- **014605** (quatro meses): 41.017.775 ON e 77.835.530 PN (aprovação de 31/10/2007), as mesmas do FRE 36912 de 2014. Valor igual ao `mktcap_serie_v2`; valor/capital entre 0,86 e 0,98.
- **018139** (quatro meses): 129.746.219 ON, 20.606.128 PNA e 17.721.681 PNB, as mesmas do FRE 26653 de 2013, cada classe com preço próprio. Valor igual ao `mktcap_serie_v2`.
- **017639** (2011-09 a 2012-03): o FRE 7951 entrou e, com ele, os FREs seguintes. Em 22/06/2011 a assembleia converteu as PN em ON: 843.986.515 ON e 1.633.818.420 PN viraram 2.217.374.279 ON (0,8406 ON por PN). Em 04/10/2011 o total passa a 2.408.171.137 ON. A linha de 2012-04, que já tinha valor, usa o FRE 16506, com 2.417,6 milhões de ON emitidas (0,4% a mais), 27,4 bilhões a 11,34. Os valores (19,3, 22,3 e 28,1 bilhões) ficam de 2,7% a 4% abaixo do `mktcap_serie_v2`. A PN ainda tem preço em 2011-09 (7,82, repetido de agosto a outubro), mas o FRE já não tem PN; sem ações, a classe não entra.
- **010596** (2011-06): 15.807.460.935 ON a R$ 0,005 e 8.467.571.070 PN a R$ 0,0014, 90,9 milhões, valor/capital 2,6. A posição é de 16/08/1966, a única do quadro de capital. Não há documento seguinte com quantidade, e nos outros meses falta o preço da ON.
- **022284** (2011-06): 123.000.000 ON a R$ 3,02, 371 milhões. Ver "O que chama atenção".

Sem quantidade: as seis companhias do complemento sem nenhum documento com quantidade (004723, 006017, 012840, 013412, 013854 e 014524) têm só capital autorizado nos FREs entregues até cada data. A 008893 e a 009415 só têm quantidade a partir de FREs entregues depois de 2011-06 (008893) e de 2011-09 (009415).

### Detalhes por causa

- **Eventos no escopo (iguais com o complemento):** nenhum foi aplicado e nenhum ficou sem prova. Há 5 eventos em 3 linhas com data ex antiga, em que se presume que o evento já está no FRE: o grupamento 500:1 da 014451 com data ex em 15/06/2007, em ON, PNA e PNB (3 eventos, linha de 2011-06), e o desdobramento 1:100 da 020036 com data ex em 31/10/2007 (linhas de 2011-06 e 2011-09; a de 2011-09 é lida pela base v17). Essas 3 linhas dependem da presunção. As quantidades são iguais às dos documentos seguintes (FREs 11390 e 12464), e, na 020036, também às do FRE 3676, de 01/12/2010. Em 4 casos (2 linhas da 009539, ON e PN), o desdobramento 1:4 teve data ex em 14/01/2011, sete dias antes da entrega do FRE 4358. A prova é o FRE 3655, de 30/11/2010, que traz um quarto das ações; as duas linhas ficam NA por `classe_sem_preco`. A trava exige essas contagens.
- **Só aumento:** 020370 em 2011-06, 2011-09 e 2011-12, e 022365 nos quatro meses (regra 2). A 022454 tem a posição escolhida marcada nos quatro meses, mas a mesma data traz uma posição não marcada no mesmo FRE, que vale. Em 2012-03, a 020370 já tem a posição total num FRE mais novo. A 017973 em 2011-09 e 2011-12: a aprovação mais recente, de 30/06 e 02/08/2011, só traz a subscrição do aumento (138.265.400 ações, R$ 395,6 milhões), contra 466.239.622 ações e R$ 873,8 milhões da posição de 24/09/2010. Em 2012-03 ela já tinha valor antes da parte B.
- **Classe sem preço próprio:**
  - 013439 e 021148, e 011070 em 2011-12: falta o preço de ON.
  - 016993: falta o preço da PN. (A versão anterior deste texto citava também a 017639, que nunca teve essa causa: as linhas dela eram `documento_mais_novo_nao_lido`.)
  - 018309: faltam os preços de ON, PNA, PNB e PNC.
  - 009539: o FRE diz que as PN são PNA, e só há preço de ON.
  - Do complemento: 015369, 017973 (2011-06), 020257, 021636 e 022551 não têm preço de nenhuma classe na linha; 005991 (ON, PNA e PNB pelo FRE, com uma ou duas classes com preço em cada mês); 009415 (falta o preço de ON em 2011-12, e em 2012-03 não há preço); 010596 de 2011-09 a 2012-03 (falta o preço de ON); 012220 (falta o preço de ON); 017710 (o FRE diz que as PN são PNA, e o preço é de PN).
- **Documento mais novo:** nenhum. As três linhas da 017639 citavam o FRE 7951, de 13/05/2011, que agora foi lido.
- **C:** só a Centro-Atlântica (015369), nas linhas mensais de 2016-05 a 2016-10, com as duas razões entre 85 mil e 403 mil. A medição de 29/11 contava 7 linhas porque incluía a linha `dezembro_formacao` de 2015-12. Essa linha não foi tocada, porque a parte C vale só para linhas mensais e a formação não lê a linha de dezembro.
- **Faixa de C:** 107 linhas de B com capital até o limite; 705 linhas testadas por `casos_extremos.csv` (6 pegas); 52.566 linhas com as duas razões até 100 na origem; e 6 não testadas aqui (próxima seção).

## Efeito na v17 (só contagem; a v17 não muda)

- **Painel de formação da v17:**
  - Ele lê 217 linhas do escopo de B: 104 `recuo_fre`, 56 `sem_quantidade`, 44 `classe_sem_preco`, 9 `posicao_so_aumento` e 4 `sem_fre_lido` (as quatro da 012696). Antes do complemento, 71 eram `sem_fre_lido`.
  - Com `market_value` aplicado à capitalização nova, 109 formações ganham valor: 104 de B (26, 27, 25 e 26 por mês) e 5 de A, como em 03/12. De 04/12 até a decisão de 05/12, com a posição só aumento sempre NA, eram 105 (100 de B); antes do complemento, 93 (88 de B). Duas perdem valor (015369 em 2016-06 e 2016-09, parte C).
- **Base v17** (`data/exports/mestrado_didatico_v17_20261030/base_principal.parquet`):
  - 21 formações ganham valor por B: 3 em 2011-06, 1 em 2011-09 e 17 em 2012-03 (de 04/12 até a decisão de 05/12 eram 20, com a 022454 em 2012-03 NA pela regra 2). Outras 5 ganham por A, uma delas a 020931 em 2012-03. Nenhuma perde.
  - Das 24 esperadas antes (3, 2 e 19), entram 21, contando a 020931, que veio da parte A. Ficam fora 009539 em 2011-09 (PNA sem preço próprio), 016993 em 2012-03 (ON e PN sem preço próprio) e 022365 em 2012-03 (posição só aumento). O complemento acrescenta uma, fora das 24: 017639 em 2012-03. São 22 agora.
  - As outras linhas de B lidas pela base seguem NA: 003069, 013030, 014176 e 019917 (`sem_quantidade`), 021636 e 022551 (`classe_sem_preco`: o complemento trouxe o FRE, mas a linha não tem preço), 012696 (`sem_fre_lido`) e as três já citadas, todas em 2012-03 menos a 009539.
  - Das 21 de B, 12 têm também `complete_ampliado`, momentum, beta e patrimônio dos controladores positivo. A 017639 em 2012-03 não tem momentum (`mom_12_1` vazio), e a 022454 em 2012-03 não tem momentum nem beta. Então o teto de ganho em `complete_mercado` continua 12, sem rodar a formação.

## Revisão sem mudança de valor

`revisao_b_documento_seguinte.csv` lista as linhas de B com posição do FRE cujo total fica fora de [0,5; 2] contra as ações emitidas da primeira linha mensal seguinte com valor, ou sem linha seguinte: 27 linhas (eram 22; nem a mudança de 04/12 nem a decisão de 05/12 alteraram o arquivo). O documento seguinte é posterior a `a`, então serve só para revisão e não muda valor. As linhas sem documento seguinte saem com as colunas vazias (só `company_id` e `ano_mes`): 010596 (quatro meses), 017710 e 022284 em 2011-06. Antes, as três linhas assim eram da 017639, que agora têm documento seguinte dentro de [0,5; 2] e saem da lista.

- **Linhas com valor, todas explicadas por evento depois de `d`:**
  - 008575: ×3, desdobramento líquido aprovado em 10/04/2012, com data ex depois de 14/05/2012. O FRE seguinte já traz a quantidade nova antes da data ex. O valor de B (42.769.500 ON a preço não ajustado) é o certo nas quatro linhas; a referência `mktcap_serie_v2` dessas linhas está 3 vezes acima, porque usa a quantidade futura.
  - 019771: ×5, o preço cai de 76,99 para 16,5 em 04/2012, sem evento na lista da B3 (o desdobramento 1:5 de 04/2012 falta na lista).
  - 022330 em 2011-06 e 2011-09: mudança de quantidade vista no FRE 13108 (aprovação de 14/10/2011), de 24.001.000 ON (FRE 9561) para 629.025.000 ON, sem evento na lista da B3. A razão, 26,2, inclui 69.025.000 ações subscritas; 14/10/2011 é a data de aprovação no FRE, não uma data ex. O preço cai de 18,43 em 09/2011 para 0,58 em 10/2011. A linha de 2011-12 já usa o FRE 13108.
- **As outras já estão NA:** 016993 em 2011-06 (×0,001, o FRE da época com três zeros a mais), 018309 e 021148, e, do complemento, 021636 em 2011-09 e 2011-12 (×4,3 contra o FRE de 2013).

## O que chama atenção

- **022284 (Domus Populi) em 2011-06** (a única linha nova de B com razão valor/capital acima de 105): 123.000.000 ON a R$ 3,02, 371 milhões, contra capital de R$ 1,23 milhão no FRE 6733 (razão 302). O teste C repetido no computador (`teste_c_pc_20261203b/`) mostra que o patrimônio conhecido até 30/06/2011 é −R$ 94 mil, então não há razão sobre o patrimônio e a regra C não tem como marcar a linha. O preço de R$ 3,02 vem do pregão de 21/06/2011, com 300 ações e R$ 906 de volume; no ano todo foram negociadas 1.700 ações, contra 123 milhões emitidas. A linha é lida pelo painel de formação e não está na base v17. **Decisão pendente:** se a Domus fica como está (nenhuma regra decidida a tira) ou se é preciso uma regra de liquidez igual para todas, que hoje não existe. Até lá, a linha fica como está.
- **007544 em 2011-06:** o preço da ON salta de 0,41 para 2,98 e volta a 0,57 em agosto (regra 8, conferido). O patrimônio é negativo (−R$ 114 milhões), então a regra C também não alcança a linha. Lida pelo painel, fora da base v17.
- **015369 (Centro-Atlântica):** todos os FREs de 2010 a 2012 trazem 210.197.577.031.248 ações ON (210 trilhões) e 66.665.012 PN, com capital de R$ 1,72 bilhão. É a mesma companhia da parte C. As quatro linhas de B ficam NA por `classe_sem_preco` (a linha não tem preço), então o número não entra em nenhum valor.
- **017639:** a conversão de PN em ON de 22/06/2011 não é desdobramento, grupamento nem bonificação, então não passa pelos eventos da B3. Ela entra porque o FRE escolhido já foi entregue depois da aprovação (o primeiro com a posição nova é de 04/07/2011, antes de todas as datas `a` afetadas).
- **010596:** a posição usada é de 1966, a única do quadro de capital da companhia; os preços são de fração de centavo (R$ 0,005 e R$ 0,0014). A razão valor/capital (2,6) não indica erro de escala.
- **Classe sem preço sem nenhum preço:** em 17 das 27 linhas novas de `classe_sem_preco` a linha não tem preço de classe nenhuma. Com ou sem FRE, elas não teriam valor; a causa só passou de `sem_fre_lido` para `classe_sem_preco`.
- **`revisao_b_documento_seguinte.csv`:** linhas sem documento seguinte saem com as colunas de B vazias, porque a junção perde as colunas da linha. Isso já acontecia antes; não muda valor.

## O que falta, e o que precisa rodar no computador do pesquisador

1. **Teste C das 6 linhas de A sem razão aqui e das linhas de B** (`c_nao_testadas.csv`): 014320 em 2016-09, 020931 em 2012-03, 023485 em 2017-06 e 2017-09, e 024392 em 2019-03, que eram vazias na origem; e 022500 em 2016-03, cujo valor de A é 15,6 vezes o da origem. **Feito no computador do pesquisador em 03/12/2026** (`teste_c_pc_20261203/`, `razoes_teste_c.csv`, grupo `c_nao_testada`): as seis estão abaixo de 1.000 nas duas razões; a maior é 5,7 (valor/capital de 023485 em 2017-09 e valor/patrimônio de 024392 em 2019-03, que não tem capital no índice aberto até a data). Por isso nenhuma delas deveria ficar NA pela parte C. O script continua listando as seis em `c_nao_testadas.csv` e contando `nao_testada_aqui: 6`, porque o painel e os ZIPs não estão neste repositório; o resultado do teste fica registrado aqui, não como constante no script. O mesmo teste repetiu a medição na saída inteira: só a linha `dezembro_formacao` de 2015-12 da 015369 passa nas duas razões, deixada fora de propósito. **O teste foi repetido sobre a saída com o complemento** (commit 58efae2, `teste_c_pc_20261203b/`, mesmo `teste_c.py`). Ele traz as 107 linhas de B com valor e as 6 não testadas; os 113 valores são iguais aos da saída de 03/12, que é idêntica à atual (decisão de 05/12/2026). Então os 107 valores de B do teste são os valores atuais. Nenhuma linha passa de 1.000 nas duas razões. A maior razão sobre o patrimônio é 205 (022330 em 2011-09). Cinco linhas de B não têm razão sobre o patrimônio (ver "Linhas fora do alcance da regra C", na parte C).
2. **`sem_fre_lido`, 11 linhas (eram 80):**
   - **004758 e 012696 não têm nenhum FRE no índice aberto da CVM de 2010 a 2012**, então não há o que baixar (8 linhas; as quatro da 012696 são lidas pela formação, e a de 2012-03 está na base v17).
   - 008427 em 2011-06 e 012181 em 2011-06 e 2011-09: o primeiro FRE dessas companhias foi entregue depois da data da formação.
3. **017639:** resolvido. O FRE 7951 foi baixado no complemento, e as três linhas ganham valor.
4. **Cartões decididos:** em 04/12/2026, escopo só nos meses lidos (`ESCOPO_B`) e tesouraria zero com `sem_tes` (`TESOURARIA = "T2"`); em 05/12/2026, outra posição não marcada da mesma data quando a escolhida é só aumento (`AUMENTO_OUTRA_POSICAO = True`, regra 2) e a presunção de que o evento com data ex mais de 30 dias antes da entrega já está no FRE (`JANELA_EX_DIAS = 30`). Continua sem validação o fator da trava de preço (`FATOR_SALTO = 2`), escolha de implementação. Com outra opção em qualquer constante, as contagens de `EXPECTED` mudam e o script para até elas serem conferidas.
5. **`rascunho_A/`:** é o rascunho da parte A, com as colunas antigas. A parte A da saída completa é idêntica a ele, linha a linha e coluna a coluna. Rodar `--parte A` sozinho para, porque o rascunho existente é diferente do recalculado, que traz as colunas novas de registro. Apagar o rascunho precisa de autorização.
6. **Ligar a capitalização nova à formação e reestimar** (H5 a H8, busca de saltos): ainda não foi feito.

## Janela de 30 dias

A janela de 30 dias (`JANELA_EX_DIAS`) não decide nenhuma linha hoje. Conferência da auditoria de 04/12/2026, refazendo a parte B por outro caminho:

- qualquer valor de 8 a 1.211 dias dá a mesma saída (mesmas causas, mesmos valores, mesmas contagens de eventos);
- abaixo de 8 dias os valores também não mudam; só o evento da 009539 (data ex 7 a 8 dias antes da entrega do FRE 4358) passa de "provado" a "já no FRE", e essas duas linhas já são NA por classe sem preço;
- sem janela (sempre exigir prova), 3 linhas viram `evento_sem_prova`: 014451 em 2011-06 e 020036 em 2011-06 e 2011-09 (a de 2011-09 é lida pela base v17). As datas ex são de 2007, de 1.212 a 1.419 dias antes da entrega, e as quantidades são iguais às dos documentos seguintes.

O número 30 não foi medido: nos FREs lidos só há 2 eventos com FRE antes e depois da data ex (009539, 8 dias; 011762, 9 dias), e os dois já trazem a quantidade nova. "Já no FRE" é presunção, não prova. Entre essa presunção e "sempre prova", o pesquisador escolheu a presunção em 05/12/2026.

## Limites conhecidos

- **Lista de eventos da B3 incompleta.** Das 36 companhias com valor em B, a 018350 (4 linhas) não tem código em `emissores.parquet`, e 17 têm código e nenhum desdobramento, grupamento ou bonificação na lista: 004057, 010596, 011070, 014605, 017639, 018139, 019313, 019658, 019771, 020621, 021946, 022012, 022136, 022284, 022330, 022454 e 022519 (com a 022454, que voltou a ter valor em 05/12/2026, eram 35 e 16). Faltam na lista, pelo menos, a mudança de quantidade da 022330 (FRE 13108, de 24.001.000 para 629.025.000 ON, com queda do preço de 18,43 para 0,58 em 10/2011) e o desdobramento 1:5 da 019771 de 04/2012 (o preço cai de 76,99 para 16,5, e o documento seguinte traz 5 vezes as ações). A regra 8 é a proteção contra isso; a auditoria de 04/12 conferiu os preços mensais das linhas com valor e não achou salto compatível com evento não aplicado.
- **Colunas antigas não enxergam B.** Nas linhas `B:recuo_fre`, só `me_documental` muda. `tem_documento`, `quantidade_comprovada_completa` e `sem_tesouraria_publicada` continuam False, os estados continuam "ausente", e as quantidades e valores por classe (`q_*`, `me_*`) continuam vazios. A quantidade usada está em `fre_quantidades_unica`, e a marca de tesouraria zero, em `tesouraria_unica` (`sem_tes`). Um filtro pelas colunas antigas (por exemplo, contar tesouraria zero por `sem_tesouraria_publicada`) não vê essas linhas. A formação lê só `me_documental` e `d`.
- **Divisão das PN lida só da posição escolhida.** Se a posição escolhida for a linha "emitido" sem divisão, e a "integralizado" do mesmo FRE trouxer a classe, o script trata as PN como sem divisão e aceita `p_PN`. Nas 74 linhas com PN e posição escolhida, só uma está assim (021636 em 2011-06, já NA), e nenhuma linha com valor é afetada. Falta trava; fica para a próxima mudança de código.

## Insumos (sha256 no `manifest.json`)

- `data/research/ff3_capitalizacao_auditoria_20261128/capitalizacao_documental_contemporanea.parquet` (origem)
- `data/audits/capital_2011_2019_20261129/revisao_36.csv` (parte A)
- `insumos_7d/fre_capital_lido.csv` e `insumos_7d/fre_capital_documentos.csv` (parte B; FREs lidos dos pacotes do RAD por `ler_fre.py`)
- `complemento_fre_20261203/fre_capital_lido.csv` e `complemento_fre_20261203/fre_capital_documentos.csv` (parte B, unidos aos do 7d; mesmo leitor)
- `data/research/eventos_b3_20261126/eventos_acoes.parquet` e `emissores.parquet` (eventos da B3)
- `insumos_7d/limite_escala/casos_extremos.csv` (parte C)
- Teste C no computador do pesquisador (não entra no valor; registrado aqui): `teste_c_pc_20261203/` (sobre a saída anterior ao complemento) e `teste_c_pc_20261203b/` (sobre a saída com o complemento, commit 58efae2).
- Só para contar o efeito: `data/audits/formacao_v17_20261030/resultado/painel_formacao.parquet` e a base v17.
