# Achados de pesquisa

O que a pesquisa concluiu, com que força, e o que não se sustentou. A fonte de tudo é a v17: [LEIA_ME da base](../../versionado/exports/mestrado_didatico_v17_20261030/LEIA_ME_BASE_DIDATICA_V17.md) e [especificação](../pesquisa/ESPECIFICACAO_V17.md). Amostra desde 2012, retorno de 3 meses, 11.513 linhas no ampliado e 9.518 no mercado.

## O que se sustenta

**ROA prevê retorno entre empresas.** H1 (MQO): 0,100, t 3,53, p BH 0,003. H2 (Fama-MacBeth): 0,086, t 2,78, p BH 0,012. Com duas ressalvas: o t de H2 cai para 0,20 sem as linhas da transição do IFRS 16, e nos efeitos fixos o coeficiente é 0,003 (t 0,10). A leitura é entre empresas, não dentro da mesma empresa no tempo.

**Momento 12-1 prevê retorno.** H5: 0,030, t 3,02. H6: 0,031, t 3,25. É o achado mais estável: passa nas três condições nos dois modelos e não muda nos efeitos fixos sem tamanho.

**A ordenação tem algum conteúdo, a magnitude não.** O IC médio é positivo (0,07 no mercado, t 3,27) enquanto o R² fora da amostra é negativo.

## O que é frágil

**ln(B/M) depende da especificação, não dos dados.** H7 passa (1,847, t 3,78), H8 fica sensível (1,315, t 2,44). Na especificação antiga, com B/M em nível e dois tamanhos, o t é 1,17 na v17 e o Fama-MacBeth tem sinal negativo (t −2,11). A significância vem de uma escolha feita depois de ver resultados. **Não descreva como achado robusto.**

**FCO/ativo não é robusto.** H3: 0,082, t 2,06, p BH 0,05004, p bruta 0,119. H4: 0,047, t 1,28. A ponte do FCO quase não move o coeficiente (de 0,079 para 0,082).

## O que não se sustentou

**Nenhum modelo supera a média fora da amostra.** O R² é negativo em todos os conjuntos, e o melhor p de Clark-West é 0,16. O R² transversal fica perto de zero (0,3% no melhor caso, p 0,39). As 26 datas desde 2020 não são teste virgem: foram vistas da v11 à v16.2.

**Tamanho nos efeitos fixos é mecânico.** `ln_me` é a soma dos retornos passados, e a média da empresa usa o futuro. Um placebo sem previsibilidade dá −5,97 ± 0,39, contra −5,53 observado. Com média só do passado, −0,09. O mesmo problema explica −3,10 em `ln_assets`.

**B/M em nível ao lado de `ln_me` e `ln_assets` gera sinal espúrio.** O sinal negativo do Fama-MacBeth era forma funcional.

**Quase tudo cai com disciplina de múltiplos testes.** Na v16.2, 14 significativos viravam 9 por BH e 4 por Holm, e 3 dos 4 eram os mecânicos.

**A amostra importa mais do que parecia.** Na v14.1, o t de ROA era 4,20 na base principal e 2,66 nos critérios anteriores.

## EBITDA calculado contra o divulgado

Esta seção não vem da v17. Ela vem da calibração de 06/12/2026, que comparou o EBITDA que o programa calcula com o EBITDA que as próprias companhias imprimiram em releases e demonstrações do RAD/IPE. Fonte: [RELATORIO_6A.md](../../versionado/audits/ebitda_divulgado_calibracao_20261129/RELATORIO_6A.md), com as tabelas em [ponderado_resumo.csv](../../versionado/audits/ebitda_divulgado_calibracao_20261129/medicao/ponderado_resumo.csv) e a regra dos pesos em [REGRA_PONDERACAO.md](../../versionado/audits/ebitda_divulgado_calibracao_20261129/REGRA_PONDERACAO.md). Nenhum valor do painel ou da base mudou por causa dela.

**O que a comparação mede.** O erro é (calculado − divulgado) / |divulgado|, por companhia e exercício. A população é a base de estudo (2.516 linhas em seis estratos, um exercício por companhia), nas rodadas `bloco8_3` e `dfc2`. Cada linha é medida no nível em que o painel a deixou: `ebitda_ttm` onde ele existe (nível validado, EBIT mais a D&A da DRE) e `ebitda_estimated_ttm` onde só há a estimativa (EBIT mais uma única D&A da DVA ou da DFC). Foram sorteados 100 exercícios; 72 titulares e 18 reservas foram lidos, cada um por dois leitores independentes, e 10 vagas ficaram sem reserva.

**Os pesos (W1).** Cada caso pesa o inverso da chance de ter sido sorteado, calibrado uma vez para que cada estrato some o seu tamanho na base. A calibração não é refeita depois das faltas, e a reserva herda o peso do titular que substitui. W1 é o resultado principal. Ao lado saem W2 (cada estrato sempre com o tamanho da base), o peso próprio das reservas, só os titulares e sem pesos; a leitura é a mesma em todos, com e sem as companhias de administração de participações.

**As três referências, nunca misturadas.** O EBITDA divulgado sem ajuste vai para `cvm` quando prova a definição da CVM (a companhia declara seguir a norma ou a conta impressa fecha nas quatro linhas dela) e para `cvm_sem_prova` quando é só "EBITDA", sem qualificador. O EBITDA ajustado vai para `ajustado`. Dos 62 valores sem ajuste, só 8 provam a norma (6 por declaração e 2 pela conta); os outros 54 são `cvm_sem_prova`.

**Resultado (W1, todas as companhias; entre colchetes, intervalo aproximado de 95% por bootstrap no estrato, 2.000 réplicas):**

| Rodada | Medida | Referência | Casos | Erro mediano | Dentro de 1% | Dentro de 5% |
|---|---|---|---|---|---|---|
| bloco8_3 | `ebitda_ttm` | cvm_sem_prova | 21 | 0,0% | 92,2% [76,9; 100] | 93,1% |
| dfc2 | `ebitda_ttm` | cvm_sem_prova | 25 | 0,0% | 92,5% [78,7; 100] | 93,7% |
| dfc2 | `ebitda_ttm` | cvm | 6 | 0,0% | 100% | 100% |
| bloco8_3 | `ebitda_estimated_ttm` | cvm_sem_prova | 18 | 0,0% | 76,3% [51,8; 92,2] | 81,1% |
| dfc2 | `ebitda_estimated_ttm` | cvm_sem_prova | 8 | 0,0% [−0,4; 0,5] | 69,9% [25,5; 100] | 69,9% |
| bloco8_3 | `ebitda_estimated_ttm` | cvm | 3 | 0,0% | 100% | 100% |

**O que se pode dizer.** Contra o EBITDA sem ajuste, o `ebitda_ttm` coincide em cerca de 92% do peso e o erro mediano é zero. O `ebitda_estimated_ttm` coincide em 70% a 76%, também com mediana zero, e erra muito em poucos casos (por exemplo, −739% em 021440/2020 e +269% em 016292/2018 no `dfc2`; a lista está em [detalhe_por_vaga.csv](../../versionado/audits/ebitda_divulgado_calibracao_20261129/medicao/detalhe_por_vaga.csv)). Contra o ajustado, a diferença absoluta mediana vai de 9,5% a 20,4%, como esperado: o ajustado tira itens que a definição do projeto mantém, e por isso não mede o erro do programa. Nas células que o painel deixa vazias, EBIT mais a D&A da DVA bateria dentro de 1% em cerca de 54% do peso e EBIT mais a D&A da DFC em 29% (`bloco8_3`) a 38% (`dfc2`). Cerca de metade das células vazias teria o valor certo pela DVA, e a outra metade não; isso é insumo para a regra de bloqueio, mas não a decide.

**Limites.** (1) A prova é fraca: 87% dos valores sem ajuste não provam a definição da CVM, e o resultado com prova (`cvm`) tem de 1 a 6 casos por célula; ele concorda com o resto, mas sozinho não sustenta nenhuma taxa. (2) O n efetivo vai de 1 a 23, e os intervalos são largos, sobretudo no estimado do `dfc2`. (3) Só mede quem divulga EBITDA; os pesos não são recalibrados depois das faltas, então, se quem não divulga erra diferente, a comparação não vê. (4) Não há titular de 2014, e a precisão por ano, setor ou norma é baixa. (5) W2 sem as companhias de administração de participações não foi calculado, porque dez linhas da base não têm setor do FCA na data.

**Como usar.** O `ebitda_ttm` pode ser descrito como próximo do EBITDA que a companhia chama assim, não como EBITDA da norma provado. O `ebitda_estimated_ttm` é uma aproximação que acerta na maior parte do peso e tem uma cauda de poucos erros grandes; um estudo que o use deve dizer isso. O EBITDA divulgado ainda não é variável do pacote: fica nos arquivos da calibração.

## O que escrever junto de qualquer resultado

1. A especificação da v17 não é pré-registro de estudo virgem: ln(B/M), um só tamanho e as 26 datas vêm depois de resultados vistos.
2. A escolha das linhas do FCO usou o reapresentado para validar. O valor respeita o corte, mas é curadoria, não regra mecânica.
3. O retorno é Adjusted Close, sem custos. Não é retorno total auditado.
4. Long-short é a melhor de uma família, sem custos: t 3,40 com retorno winsorizado e 2,54 com bruto, na v16.2.
5. Cerca de 13% das linhas não têm a primeira versão do documento, medido na v16.2.

## Estudos feitos com o kit

| Estudo | Pergunta | Resultado | Fonte |
|---|---|---|---|
| Accruals, exemplo de 31/10/2026 | A parte do lucro que não virou caixa prevê retorno? | Sinal negativo. MQO: −0,083, p BH 0,034, resultado. Fama-MacBeth: −0,057, p BH 0,104, sensível. Demonstração do kit: a especificação foi escrita já com os resultados da v17 à vista | [examples/estudo_accruals](../../examples/estudo_accruals/ESPECIFICACAO.md) |
