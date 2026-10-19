# Adequação da base ao objetivo do mestrado (avaliação de 02/10/2026)

**Objetivo do trabalho:** avaliar se indicadores contábeis adicionais ao lucro e ao patrimônio líquido melhoram a explicação e a previsão dos retornos futuros das ações de empresas brasileiras não financeiras, e se o ganho permanece em períodos posteriores.

**Ponto de partida:** a base didática oficial [v4](../historico/entregas_removidas/mestrado_didatico_v4_sobre_v10d_20261002/LEIA_ME_BASE_DIDATICA_V4.md), sobre o painel [v10d](../historico/entregas_removidas/v10d_20261001/LEIA_ME_V10D.md):
- 5.336 observações de 178 companhias;
- regressoras: ROA, dívida/ativo, log do ativo, crescimento da receita e FCO/ativo.

As medições abaixo usam só arquivos existentes. Nenhuma rodada foi refeita.

## Resultado (02/10/2026)

As decisões foram tomadas no mesmo dia: caminho A para os preços, crescimento do mesmo documento, maturação de 4 trimestres, divisão fixa e janela crescente, caixa e giro incluídos. A base resultante é a [v5, com datas de formação comuns](../historico/entregas_removidas/mestrado_didatico_v5_datas_comuns_20261002/LEIA_ME_BASE_DIDATICA_V5.md): 5.344 observações de 175 companhias em 53 datas (31/03/2013 a 31/03/2026), amostra comum de 5.264 linhas, construção até 2019 (2.135) e teste de 2020 em diante (3.209). A tabela abaixo descreve a situação antes dela.

## Segunda rodada (02/10/2026): base v6

A reavaliação dos objetivos levou a mais quatro ajustes, aprovados pelo pesquisador, que formam a [base v6](../historico/entregas_removidas/mestrado_didatico_v6_classe_on_20261002/LEIA_ME_BASE_DIDATICA_V6.md):
- **Papel por classe:** ação ON primeiro, PN quando a ON não passa na liquidez, Unit por último, com a liquidez medida no ano anterior à data de formação (antes era o papel de maior volume, medido antes da entrega do documento).
- **Renomeações:** 51 linhagens de tickers validadas, para que o histórico guardado pelo Yahoo sob o ticker novo cubra o período antigo.
- **Ibovespa:** retorno do índice nas mesmas datas e retorno em excesso, como alternativa à dependente.
- **Macrossetor** explícito (8 grupos) e winsorização alternativa 2,5/97,5.

Resultado: 6.209 observações de 187 companhias (12 a mais, nenhuma perdida), amostra comum de 6.117 linhas, construção 2.580 e teste 3.629. Ficam como limitação a sobrevivência no Yahoo (173 dos 500 papéis candidatos sem série) e a escolha da ON em 25 companhias cuja PN é mais de 5 vezes mais negociada.

## Terceira rodada (02/10/2026): base v7

A [v7](../historico/entregas_removidas/mestrado_didatico_v7_20261002/LEIA_ME_BASE_DIDATICA_V7.md) acrescenta à v6 a data de formação de 30/06/2026 (marcada, porque o painel ainda não tem os ITR de 2026) e o retorno do papel mais negociado como sensibilidade à regra ON. Resultado: 6.378 observações, 187 companhias, teste de 2020 em diante com 3.798 linhas. Ficam para as próximas etapas, a pedido do pesquisador: série livre de risco (CDI/Selic), COTAHIST completa para as companhias deslistadas, ITR de 2026 no painel e o script de estimação e avaliação fora da amostra.

## Quarta rodada (03/10/2026): base v8

A [v8](../historico/entregas_removidas/mestrado_didatico_v8_20261002/LEIA_ME_BASE_DIDATICA_V8.md) executa os itens que tinham ficado para depois, exceto o script de estimação:
- **CDI:** retorno livre de risco da janela e retorno em excesso ao CDI.
- **ITR de 2026 no painel** ([v10f](../historico/entregas_removidas/v10f_20261002/LEIA_ME_V10F.md)): os valores point-in-time até 2025 ficam idênticos aos da v10d. Em 30/06/2026 a informação usada passa a ser o 1º trimestre de 2026 em 166 das 168 linhas, com idade mediana de 91 dias, contra 181 antes.
- **Viés de sobrevivência:** os 132 papéis sem série no Yahoo, quase todos de empresas que saíram da bolsa, ganham uma série de retorno total da B3 (COTAHIST + proventos da B3); 64 deles têm algum retorno observado na formação, e 56 (de 47 companhias) entram na base final. Contra o Yahoo, nas janelas da v7 com as duas fontes, a correlação é de 0,9987, e 97,2% das janelas diferem até 1 ponto percentual. Eventos sem valor conhecido interrompem a série (sem imputação).

**Resultado:** 7.380 observações de 230 companhias. A amostra comum aos dois modelos tem 7.269 linhas, e o teste de 2020 em diante tem 4.128. São 982 linhas com retorno da B3, de 47 companhias, das quais 43 não estavam na v7.

**Cenário de controle:** `sem_retornos_b3` volta essencialmente à amostra da v7, com 6.377 linhas (refaz também a maturação sem a série da B3; só retirar as linhas B3 deixa 6.398).

**Ainda fica de fora:** o retorno da última janela de uma empresa que deixa de negociar no meio dela (retorno de deslistagem). Esse retorno não é imputado.

**Próximo passo:** o script de estimação e avaliação fora da amostra.

## Quinta rodada (03/10/2026): base v9

A [v9](../historico/entregas_removidas/mestrado_didatico_v9_20261003/LEIA_ME_BASE_DIDATICA_V9.md) revisa a v8 nos sete pontos do [plano aprovado pelo pesquisador](PLANO_BASE_V9_ADIADO.md) e mantém as regras da v8 (datas comuns, papel ON > PN > Unit, modelos básico e ampliado, winsorização 1/99 por data, divisão em construção e teste):
- **Universo (ponto 7):** as 60 companhias excluídas na round5 por limites de intervalo de cotação foram reavaliadas na [round14](../../data/research/round14/LEIA_ME.md), e 58 voltam. A contabilidade delas vem do painel [v10g](../historico/entregas_removidas/v10g_20261003/LEIA_ME_V10G.md): 17.801 observações de 335 companhias, com as 277 idênticas à v10f. Detalhes em [o universo](UNIVERSO_277.md).
- **Retornos (ponto 1):** as janelas em que o Yahoo e a B3 diferem mais de 5 pp foram diagnosticadas dia a dia. Só se corrige para a B3 quando a regra mecânica e uma verificação independente concordam: 23 correções, 20 nas 277 e 3 nas recuperadas. A faixa de 1 a 5 pp fica marcada, sem diagnóstico ([revisão](../../data/audits/revisao_v9_20261003/LEIA_ME.md)).
- **Winsorização (ponto 2):** os limites dos indicadores passam a ser calculados sobre as companhias elegíveis com a informação da formação, sem depender do retorno futuro. Os retornos continuam winsorizados sobre a amostra realizada.
- **Tempo do retorno (ponto 3):** `return_known_date` e as marcas da janela anterior. A maturação conta as datas elegíveis na formação, sem exigir retorno observado (18 linhas a mais). Numa janela expansiva, a data t só usa linhas com `return_known_date` até a formação de t.
- **Alertas por janela (ponto 4):** conferência entre as fontes, restituição de capital, provento repetido, marca X sem fator, situação especial e BDI 58, resumidos em `janela_com_alerta`.
- **Crescimento da receita (ponto 5):** período comparado explícito e alertas de período irregular, de base pequena e de mesma demonstração, sem exclusões.
- **Cobertura (ponto 6):** tabelas descritivas por companhia, para as 337 do universo, e por companhia e data.

**Resultado:** 8.679 observações de 277 companhias (as 230 da v8 e 47 recuperadas), nas mesmas 54 datas, de 31/03/2013 a 30/06/2026. As 7.380 linhas da v8 continuam todas; ganham-se 1.281 das recuperadas e 18 da maturação. A amostra comum tem 8.504 linhas; construção e teste, 3.857 e 4.822. São 1.342 linhas com retorno da série B3. O script do Gretl roda no gretlcli.

**Cenários de controle:**

| Cenário | Observações | Companhias |
|---|---:|---:|
| `sem_recuperadas` | 7.398 | 230 |
| `maturacao_v8` | 8.648 | 277 |
| `sem_janelas_com_alerta` | 7.758 | 272 |
| `crescimento_sem_base_pequena` | 8.437 | 273 |

**Atenção às recuperadas:** em boa parte estão em recuperação judicial, várias com patrimônio negativo, e não têm mapeamentos contábeis curados. Elas reduzem o viés de sobrevivência, mas aumentam a dispersão: a média winsorizada de PL/ativo é de 42,5% na v8, 31,2% na v9 e −29,6% só nas recuperadas. Convém estimar com e sem elas (`recovered_company`).

**Travas:** com o código novo e sem as chaves novas, as formações v5 a v8 e as bases v4 a v8 reproduzem as suas tabelas oficiais.

**Ainda fica de fora:** o diagnóstico janela a janela da faixa de 1 a 5 pp; o retorno de deslistagem, que continua sem imputação; Advanced Digital Health e Fictor, que continuam excluídas.

**Próximo passo:** o script de estimação e avaliação fora da amostra.

## Resumo

| Requisito | Situação na v4 | Ajuste indispensável | Custo |
|---|---|---|---|
| 1. Histórico suficiente | Universo atende; 16 companhias com menos de 8 observações | Regra de histórico mínimo que use só o passado | Pequeno (configuração) |
| 2. Datas trimestrais comuns | **Não atende:** datas de evento, 1.269 datas de sinal e 59% das janelas sobrepostas | Formação no fim de cada trimestre, com retornos de 3 meses sem sobreposição | **O único trabalho maior:** exige nova coleta de preços diários |
| 3. Informação disponível na data | Atende por observação (datas de disponibilidade conferidas) | Aplicar a mesma checagem na data de formação | Incluído no item 2 |
| 4. Dois conjuntos de indicadores | Falta PL/ativo; os modelos não são separados | Criar PL/ativo e os conjuntos básico e ampliado | Pequeno |
| 5. Definições consistentes | O crescimento principal mistura bases em 17% dos casos | Crescimento acumulado no ano do mesmo documento | Pequeno |
| 6. Comparação justa e temporal | **Não atende:** a winsorização usa a amostra inteira | Winsorização por data, amostra comum e divisão temporal | Pequeno |

**O que fica para depois:** novos indicadores (beta, momento, valor de mercado), algoritmos e a base B3 diária.

## 1. Amostra com histórico suficiente

**Hoje:**
- O universo de 277 companhias exclui as financeiras e exige 5 exercícios com ITR e 5 com DFP ([UNIVERSO_277](UNIVERSO_277.md)).
- Na v4, as companhias têm de 1 a 54 observações (mediana 27,5; 10% têm até 10). São 16 com menos de 8 observações e 24 com menos de 12.

**O que falta:** nada impede séries muito curtas na base final.

**Ajuste:** uma regra de "maturação" que usa só o passado. A companhia entra numa data de formação depois de ter N datas anteriores utilizáveis (N = 4 ou 8, decisão sua). A distribuição de observações por companhia na amostra inteira fica no relatório como informação.

**Por que não exigir um mínimo na amostra inteira:** contar observações até 2025 usa informação futura e favorece quem sobreviveu, o que distorceria a comparação fora da amostra.

**Limitação a registrar:** o próprio critério do universo (5 anos de ITR e DFP entre 2011 e 2025) é definido com o período todo. Ele foi mantido, como pedido, mas entra nas limitações, junto com a exclusão de janelas incompletas no fim da negociação.

## 2. Observações trimestrais comparáveis

**Hoje:**
- Cada observação começa na data em que a companhia entregou o documento.
- São 1.269 datas de sinal diferentes, cerca de 23 por trimestre.
- Das 5.336 janelas de 3 meses, 3.142 se sobrepõem a outra da mesma companhia: o DFP de março e o ITR de maio ficam a 2 meses um do outro.

**Proposta:**
- **Formação:** no último dia de março, junho, setembro e dezembro.
- **Informação:** em cada data, a demonstração mais recente recebida pela CVM até aquele dia, com todas as variáveis conhecidas até ali e idade máxima de cerca de 200 dias desde a referência.
- **Retorno:** do primeiro pregão após a formação até o primeiro pregão no fim do trimestre seguinte. As janelas são contíguas, sem sobreposição, e só entram janelas completas.
- **Defasagem implícita:** de 6 a 10 semanas entre o fim do trimestre contábil e o uso da informação, coerente com os prazos da CVM.
- **Período:** 58 datas, de 30/06/2011 a 30/09/2025. Os preços terminam em 30/12/2025.

**Tamanho esperado,** estimado com o painel v10d (demonstração mais recente, variáveis do modelo básico e filtro de liquidez de 95%):
- cerca de 8.100 empresa-trimestres, uma média de 140 companhias por data, antes de exigir retorno disponível;
- a v4 tem 5.336 observações, porque as janelas sobrepostas e os sinais repetidos no trimestre são descartados;
- o filtro de liquidez não deixa nenhuma companhia em 2011, porque exige o ano anterior de negociação. Na prática, a série começa em 2012, como na v4.

**Dependência: os preços diários não estão mais no projeto.** As capturas do Yahoo (5.921 arquivos) e os dados da B3 saíram na [limpeza de 01/10/2026](../../data/maintenance/limpeza_20261001/LEIA_ME.md). Restou só a tabela de retornos por observação, com datas de entrada próprias de cada companhia, que não serve para datas comuns. Há dois caminhos:
- **A (atende ao requisito):** coletar de novo o preço ajustado diário do Yahoo para os cerca de 350 instrumentos, uma requisição por instrumento.
  - O extrator existe (`marketdata/sources/yahoo.py`) e cada captura teria sha256, como antes.
  - Seria preciso um construtor novo e pequeno de retornos por data comum.
  - A liquidez seria a medida antes da última entrega, que já respeita a data.
  - A checagem de negócio na B3 (`b3_endpoint_not_observed`) dependia dos arquivos COTAHIST. Ela seria trocada por volume positivo no Yahoo, ou os arquivos COTAHIST seriam baixados de novo (cerca de 1 GB).
- **B (sem coleta):** manter as datas de evento e descartar janelas que se sobrepõem à anterior da mesma companhia. Essa regra usa só datas, então respeita a informação disponível. O trimestre do sinal vira o índice de tempo. A amostra fica menor e isso fica documentado como desvio do requisito 2.

## 3. Informação disponível no momento da análise

**Hoje (atende):**
- Cada regressora tem data de disponibilidade e marca de "conhecida no corte". A base exclui o que só ficou conhecido depois do sinal (`feature_not_known_at_signal`).
- Valores adiados (`deferred_knowledge`) e reapresentações posteriores não entram.
- O crescimento em base única não entra no modelo, porque é conhecido depois.
- Campos complementares, como o ativo de 12 meses antes, entram nas dependências e têm a disponibilidade conferida.

**Ajuste:** com datas comuns, exigir disponibilidade até a data de formação para todas as variáveis da observação escolhida.

**Limitação já documentada:** os dados abertos da CVM guardam só a versão sobrevivente de cada documento. O PIT é a versão disponível na data de recebimento registrada, não necessariamente a primeira divulgação ([variantes](VARIANTES_PIT_RESTATED.md)).

## 4. Dois conjuntos de indicadores

| Conjunto | Variáveis | Situação |
|---|---|---|
| Básico | ROA (lucro líquido total TTM / ativo médio), **PL/ativo** (patrimônio líquido total / ativo) | **PL/ativo não existe na base.** O patrimônio tem cobertura de 100% nas linhas da v4, com 108 valores negativos legítimos, que serão mantidos. |
| Ampliado | Básico + FCO/ativo médio + crescimento da receita + dívida financeira/ativo | Já existem |
| Opcional | Caixa/ativo e giro do ativo (receita TTM / ativo médio) | Cobertura de 100% nas linhas da v4. Podem entrar como terceiro conjunto, rotulado. |
| Controles comuns | Log do ativo, setor CVM e efeito de data | O log do ativo existe. Setor e data entram como identificadores. |

**Ajuste:** acrescentar PL/ativo e marcar, em cada linha, a qual conjunto ela serve.

## 5. Definições consistentes

**Crescimento da receita** (medido na v4, 5.336 linhas):

| Definição | Cobertura | Mesma base contábil? | Conhecido na data? |
|---|---:|---|---|
| Entre observações (principal na v3 e na v4) | 100% | **Não** em 923 linhas (17%): o ano anterior foi reapresentado e a ponte entre bases não existe | Sim |
| No corte, TTM | 83% | Sim | Sim |
| Acumulado no ano, mesmo documento | **99,9%** | Sim, por construção: período atual e comparativo do mesmo arquivo | Sim, com linhagem completa |

**Recomendação:**
- Principal: o crescimento acumulado no ano do mesmo documento (`revenue_ytd_yoy_same_doc`). Ele cobre 99,8% das linhas em que o TTM no corte falta, e a correlação com o TTM no corte é 0,96.
- Robustez: o TTM no corte.
- Sai do modelo principal: o crescimento entre observações, que só é necessário quando não há outro.
- Ressalva: no 1º trimestre a janela acumulada é de 3 meses, mais volátil. A winsorização por data e o efeito de data absorvem isso.

**Zero e ausência:**
- A dívida zero vem de valor reportado em 16 companhias (rota `reported_financial_debt_parents`). Componentes ausentes deixam o valor nulo.
- Os zeros por ausência adotados na v10d (intangível no Capex e arrendamentos) estão em variáveis fora do modelo.
- Prejuízos, FCO negativo e PL negativo são preservados.
- O crescimento só é calculado com denominador positivo.

**Perda pelas variáveis adicionais:** nas linhas da v4, as variáveis do ampliado cobrem de 99,9% a 100%. A perda será medida e publicada na construção da base nova, como diferença entre a amostra do básico e a amostra comum.

## 6. Comparação justa e temporal

**Hoje (não atende):**
- A winsorização (1% e 99%) é calculada sobre a amostra inteira, de 2012 a 2025 (limites (removido na [limpeza de 19/10/2026](../../data/maintenance/limpeza_20261019/LEIA_ME.md))), e por isso usa informação futura.
- Não existe marca de amostra comum aos dois modelos nem divisão temporal.

**Ajustes:**
- **Winsorização** por data de formação, no corte transversal daquela data. A variável dependente fica em duas versões: original e winsorizada por data.
- **Amostra comum:** linhas completas para o modelo ampliado, sobre as quais os dois modelos são estimados. A amostra só do básico fica como secundária.
- **Divisão temporal:** a coluna da data de formação permite janela crescente (estimar até t e prever t+1). Há também uma divisão fixa proposta, construção até 2019 e teste de 2020 a 2025, a confirmar.
- **Filtros só com informação passada.** Já atendem: liquidez medida antes da entrega, regras de duplicidade e checagens de disponibilidade. O histórico mínimo passa a ser a regra de maturação (item 1).

## Esforço

- **Itens 1 e 3 a 6:** configuração e código pequeno em `marketdata/services/estimation_preparation.py`:
  - nova variável PL/ativo;
  - winsorização por data;
  - regra de maturação;
  - marca de amostra comum e divisão temporal;
  - crescimento do mesmo documento;
  - testes.
- **Item 2, caminho A:** a única construção real. São a coleta de preços (cerca de 350 requisições), o construtor de retornos por data comum e a seleção, em cada data, da demonstração mais recente conhecida. A base final sai pelo mesmo `prepare-estimation`, com documentação de companhias, datas, variáveis, exclusões e limitações.
- **Nenhum item exige refazer o motor contábil nem o painel v10d.**
