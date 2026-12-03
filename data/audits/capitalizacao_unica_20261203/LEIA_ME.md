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

O escopo (`ESCOPO_B`) são as linhas mensais de 2011-06, 2011-09, 2011-12 e 2012-03, os meses que a formação lê, que ficaram sem valor depois da parte A: 231 linhas (66, 58, 55 e 52). A alternativa do cartão pendente, recuar até 12/2010, é só acrescentar `2010-12` e `2011-03` à constante. A formação não lê esses meses.

1. **Posição:** consideram-se as posições de todos os FREs lidos da companhia entregues até `a`, de tipo emitido, integralizado ou subscrito, com total maior que zero e aprovação até a entrega do próprio FRE. Vale a de aprovação mais recente. Na mesma data, a ordem é emitido, depois integralizado, depois subscrito, como na auditoria de 2011 a 2019. Depois vale a entrega mais recente. O autorizado nunca entra.
2. **Filtro de aumento** (`K_AUMENTO = 0,5`): uma posição é "só aumento" se outra posição conhecida (entregue até `a`, com aprovação até a dela) tem mais que o dobro do total de ações e mais que o dobro do capital em reais. A posição marcada sai, e vale outra posição não marcada da mesma data. Se não houver, a linha fica NA com a causa `posicao_so_aumento`. Parcelas não são somadas, e a regra não volta a uma data anterior.
3. **Documento mais novo:** se a própria linha da capitalização cita um documento de quantidade entregue depois do FRE escolhido e até `a`, e esse documento não foi lido aqui, a linha fica NA com a causa `documento_mais_novo_nao_lido`.
4. **Eventos da B3** (desdobramento, grupamento e bonificação, com data ex entre a aprovação da posição e `d`):
   - aprovado e com data ex depois da entrega do FRE, até `d`: o fator é aplicado à classe do ISIN;
   - data ex mais de 30 dias (`JANELA_EX_DIAS`) antes da entrega: o evento já está no FRE;
   - janela ambígua (aprovado até a entrega com data ex depois dela, data ex nos 30 dias antes da entrega, ou sem data ex): só passa com prova. A prova é outro FRE, entregue até `a` e antes da data ex, cuja quantidade da classe vezes a razão do evento dá a da posição (a 0,5%). Sem prova, a linha fica NA com a causa `evento_sem_prova`.
5. **Classes de PN:** a divisão vem do próprio FRE. Cada classe com ações precisa de preço próprio na linha: `p_ON`, `p_PN` quando o FRE não divide as PN, e `p_PNA` a `p_PND` quando divide. Um preço marcado `estimada_*` é de outra classe e não vale. Sem preço próprio, a linha fica NA com a causa `classe_sem_preco`. Nunca se usa o preço de outra classe.
6. **Tesouraria** (`TESOURARIA = "T2"`): ações em tesouraria iguais a zero, com a marca `sem_tes` em `tesouraria_unica`, como a capitalização atual já faz em 10.578 linhas. A alternativa T1 (NA com a causa `tesouraria_sem_documento`) está implementada. Basta trocar a constante.
7. **Valor:** soma de quantidade vezes preço, classe por classe.

Outras causas de NA:

- `sem_fre_lido`: nenhum FRE da companhia entregue até `a` foi lido.
- `sem_quantidade`: há FRE, mas só com autorizado ou com zero.
- `posicao_ambigua`: o mesmo documento, tipo e data com duas quantidades. Não ocorreu.

### Parte C: escala que contradiz o capital

Vale para toda linha mensal com valor depois de A e B. A linha fica NA, com a causa `escala_contradiz_capital`, quando duas condições valem ao mesmo tempo e nenhum documento prova o fator de cotação (`FATOR_PROVADO`, vazio hoje):

- valor de mercado / capital social em reais > 1.000 (`LIMITE_C`);
- valor de mercado / patrimônio líquido positivo > 1.000.

O capital é o da última posição com valor do FRE entregue até `a`. O patrimônio é o `equity_total` do painel `bloco8_3` conhecido até `a`. O painel `bloco8_3` e os ZIPs de dados abertos do FRE não estão neste computador. Por isso, as razões das linhas que já tinham valor vêm de `insumos_7d/limite_escala/casos_extremos.csv`, gerado por `medir_limite.py` sobre a mesma origem. Esse arquivo traz toda linha com alguma razão acima de 100 ou abaixo de 1/100, e o script confere que o valor dele é o da origem. Uma linha fora do arquivo tinha as duas razões até 100, ou uma delas vazia. Se o valor dela não mudou, ou mudou menos de 10 vezes, ela não passa de 1.000.

Nas linhas novas da parte B, o capital vem dos FREs lidos. A maior razão valor/capital é 105 (022330 em 2011-06 e 2011-09), longe de 1.000. Então o teste de B não depende do patrimônio. Se uma regra nova levar alguma linha de B acima do limite, o script para, porque o patrimônio não está aqui.

## Contagens

| Parte | Mudança | Linhas |
|---|---|---:|
| A | valor para valor | 119 |
| A | vazio para valor | 5 |
| A | vazio continua vazio | 2 |
| B | `recuo_fre`, vazio para valor | 91 |
| B | NA `sem_fre_lido` | 80 |
| B | NA `sem_quantidade` | 31 |
| B | NA `classe_sem_preco` | 19 |
| B | NA `posicao_so_aumento` | 7 |
| B | NA `documento_mais_novo_nao_lido` | 3 |
| C | NA `escala_contradiz_capital`, valor para vazio | 6 |

B por mês:

| Resultado | 2011-06 | 2011-09 | 2011-12 | 2012-03 |
|---|---:|---:|---:|---:|
| `recuo_fre` | 25 | 23 | 21 | 22 |
| `sem_fre_lido` | 23 | 20 | 19 | 18 |
| `sem_quantidade` | 11 | 7 | 7 | 6 |
| `classe_sem_preco` | 5 | 5 | 5 | 4 |
| `posicao_so_aumento` | 2 | 2 | 2 | 1 |
| `documento_mais_novo_nao_lido` | 0 | 1 | 1 | 1 |

- **Eventos no escopo:** nenhum foi aplicado e nenhum ficou sem prova. Em 5 linhas, a data ex é antiga e o evento já está no FRE: 014451 em 2011-06 e 020036 em 2011-06 e 2011-09. Em 4 casos (2 linhas da 009539, ON e PN), o desdobramento 1:4 teve data ex em 14/01/2011, sete dias antes da entrega do FRE 4358. A prova é o FRE 3655, de 30/11/2010, que traz um quarto das ações. A trava exige essas contagens.
- **Só aumento:** 020370 em 2011-06, 2011-09 e 2011-12, e 022365 nos quatro meses. Em 2012-03, a 020370 já tem a posição total num FRE mais novo.
- **Classe sem preço próprio:**
  - 013439 e 021148, e 011070 em 2011-12: falta o preço de ON.
  - 016993 e 017639: falta o preço da PN.
  - 018309: faltam os preços de ON, PNA, PNB e PNC.
  - 009539: o FRE diz que as PN são PNA, e só há preço de ON.
- **Documento mais novo:** 017639 de 2011-09 a 2012-03. A linha cita o FRE 7951, de 13/05/2011, que não está entre os FREs lidos.
- **C:** só a Centro-Atlântica (015369), nas linhas mensais de 2016-05 a 2016-10, com as duas razões entre 85 mil e 403 mil. A medição de 29/11 contava 7 linhas porque incluía a linha `dezembro_formacao` de 2015-12. Essa linha não foi tocada, porque a parte C vale só para linhas mensais e a formação não lê a linha de dezembro.
- **Faixa de C:** 91 linhas de B com capital até o limite; 705 linhas testadas por `casos_extremos.csv` (6 pegas); 52.566 linhas com as duas razões até 100 na origem; e 6 não testadas aqui (próxima seção).

## Efeito na v17 (só contagem; a v17 não muda)

- **Painel de formação da v17:**
  - Ele lê 217 linhas do escopo de B. Delas, 146 têm algum FRE lido: 143 das 144 do resumo do 7d (a outra, 020931 em 2012-03, ganhou valor na parte A e saiu do escopo) e 3 da 017639, fora do resumo. As outras 71 são `sem_fre_lido`.
  - Com `market_value` aplicado à capitalização nova, 93 formações ganham valor: 88 de B e 5 de A. Duas perdem valor (015369 em 2016-06 e 2016-09, parte C).
- **Base v17** (`data/exports/mestrado_didatico_v17_20261030/base_principal.parquet`):
  - 20 formações ganham valor por B: 3 em 2011-06, 1 em 2011-09 e 16 em 2012-03. Outras 5 ganham por A, uma delas a 020931 em 2012-03. Nenhuma perde.
  - Das 24 esperadas antes (3, 2 e 19), entram 21, contando a 020931, que veio da parte A. Ficam fora 009539 em 2011-09 (PNA sem preço próprio), 016993 em 2012-03 (ON e PN sem preço próprio) e 022365 em 2012-03 (posição só aumento).
  - Das 20 de B, 12 têm também `complete_ampliado`, momentum, beta e patrimônio dos controladores positivo. É o teto de ganho em `complete_mercado`, sem rodar a formação.

## Revisão sem mudança de valor

`revisao_b_documento_seguinte.csv` lista as 19 linhas de B com posição do FRE cujo total fica fora de [0,5; 2] contra as ações emitidas da primeira linha mensal seguinte com valor. O documento seguinte é posterior a `a`, então serve só para revisão e não muda valor.

- **Linhas com valor, todas explicadas por evento depois de `d`:**
  - 008575: ×3, desdobramento líquido com data ex em 15/05/2012. O FRE seguinte já traz a quantidade nova antes da data ex.
  - 019771: ×5, o preço cai de 76,99 para 16,5 em 04/2012, sem evento na lista da B3.
  - 022330 em 2011-06 e 2011-09: desdobramento com data ex em 14/10/2011.
- **As outras já estão NA:** 016993 em 2011-06 (×0,001, o FRE da época com três zeros a mais), 018309 e 021148.

## O que falta, e o que precisa rodar no computador do pesquisador

1. **Teste C das 6 linhas de A sem razão aqui** (`c_nao_testadas.csv`): 014320 em 2016-09, 020931 em 2012-03, 023485 em 2017-06 e 2017-09, e 024392 em 2019-03, que eram vazias na origem; e 022500 em 2016-03, cujo valor de A é 15,6 vezes o da origem. Rodar `medir_limite.py` (`insumos_7d/limite_escala/medir_limite.py.txt`), que precisa dos ZIPs do FRE de `capital_2011_2019_20261129/fontes` e do painel `data/live/bloco8_3`, sobre a saída nova. Depois, conferir que nenhuma linha passa das duas razões. Vale também repetir a medição inteira na saída final.
2. **`sem_fre_lido`, 80 linhas (71 lidas pela formação, 3 na base v17: 012696, 021636 e 022551 em 2012-03):** são companhias cujo FRE nunca foi baixado, porque o lote do 7d cobria só as linhas da lista dele. Para recuperá-las, é preciso baixar do RAD, em `C:/motor_execucoes`, o último FRE entregue até cada data. A decisão é do pesquisador.
3. **017639:** o FRE 7951 (13/05/2011), citado pela capitalização, não foi lido.
4. **Cartões pendentes, trocáveis por constante:** escopo até 12/2010 (`ESCOPO_B`), tesouraria T1 ou T2 (`TESOURARIA`) e a janela de 30 dias antes da entrega (`JANELA_EX_DIAS`), que foi escolha de implementação. Com outra opção, as contagens de `EXPECTED` mudam e o script para até elas serem conferidas.
5. **`rascunho_A/`:** é o rascunho da parte A, com as colunas antigas. A parte A da saída completa é idêntica a ele, linha a linha e coluna a coluna. Rodar `--parte A` sozinho para, porque o rascunho existente é diferente do recalculado, que traz as colunas novas de registro. Apagar o rascunho precisa de autorização.
6. **Ligar a capitalização nova à formação e reestimar** (H5 a H8, busca de saltos): ainda não foi feito.

## Insumos (sha256 no `manifest.json`)

- `data/research/ff3_capitalizacao_auditoria_20261128/capitalizacao_documental_contemporanea.parquet` (origem)
- `data/audits/capital_2011_2019_20261129/revisao_36.csv` (parte A)
- `insumos_7d/fre_capital_lido.csv` e `insumos_7d/fre_capital_documentos.csv` (parte B; FREs lidos dos pacotes do RAD por `ler_fre.py`)
- `data/research/eventos_b3_20261126/eventos_acoes.parquet` e `emissores.parquet` (eventos da B3)
- `insumos_7d/limite_escala/casos_extremos.csv` (parte C)
- Só para contar o efeito: `data/audits/formacao_v17_20261030/resultado/painel_formacao.parquet` e a base v17.
