# Séries canônicas da B3 e registro da saída da bolsa medido com elas (23/12/2026)

Feito na nuvem, com cópia só de leitura das cotações e das séries do PC. Fecha a construção das séries que `retornos_novos` lê (bloqueio B11), a condição da revisão do PR 159 (medir o registro inteiro com as séries) e a contagem do B10.

## O que foi montado

`scripts/montar_series_canonicas.py config/fase_f/series_canonicas.json <pasta nova>` refaz inteiras as séries que a v17 leu: 639 símbolos, 1.224.862 pregões de 04/01/2010 a 25/11/2026, em cerca de 10 segundos e 2,1 GB. O parquet não vai ao git: a pasta de saída fica em `data/research/`, e `saidas/manifest.json` traz os sha256 das fontes e das saídas.

- **Mesmos preços.** Os 1.210.624 pregões das oito séries da v17 foram lidos de novo na COTAHIST. Fechamento, volume, ISIN e número de distribuição são iguais em todos; a montagem para se um não for.
- **O que muda, e por quê.** 8.373 dias mudam pela fórmula do dia-ex (mediana de 0,018%) e 287 por provento (parcelas iguais somadas e registros que faltavam). Nenhum dia muda sem causa. Uma quebra sai, a do desdobramento da Kroton, e nenhuma entra.
- **Prova com as regras antigas.** Com a fórmula antiga e sem somar parcelas, as séries da v17 saem iguais, salvo a quebra da Kroton e um dia da PNVL3 (25/09/2026, valor que a B3 revisou, diferença de um milionésimo).
- **Seis papéis a mais**, que as saídas da bolsa pedem e nenhuma série tinha: AUAU3, BPAN4, BPAN12, EVTC31, JBSS32 e RUMO3.
- **Dois códigos continuados com documento.** GUAR3 virou RIAA3 em 05/02/2026 (RAD 1470785) e ODPV3 virou SAUD3 em 05/05/2026 (RAD 1507466). As séries da v17 paravam no código antigo; agora seguem (`codigos_novos` na configuração), e as cinco janelas de 2026 passam a ter comparação com a B3.

### Eventos

As duas coletas da B3 não bastam. Entram também as de 04/10 e 17/10/2026, copiadas byte a byte para `versionado/research/eventos_b3_v11_20261004` e `eventos_b3_v12_20261017`: sem a primeira, a IFCM3 perde o grupamento de 20 para 1. Em `eventos_documentados.csv` entram 15 proventos da Smiles S.A. (os da v11.2) e o desdobramento de 1 para 4 da Kroton, de 11/09/2014, que a B3 não devolve.

### A fila (`saidas/fila_series.csv`)

- 156 proventos repetidos sem prova, contados uma vez, como manda a decisão de 23/12/2026.
- 35 saltos depois de 01/10/2026, medidos contra a mediana do dia. Nenhum tem evento registrado; 18 são de 26/10/2026, em que o Ibovespa caiu 13,88% segundo a imprensa (conferido na revisão do PR 170). Os outros 17 (14 papéis) foram lidos em seguida: o índice de documentos da CVM (IPE de 2026, entregas até 18/12) não traz, de 25 dias antes a 12 dias depois de cada um, grupamento, desdobramento ou bonificação que a série não tenha. Os grupamentos da Sequoia (03/11) e da Contax (31/07) já estão nela, e a PDG homologou um aumento de capital em 05/10, dias antes da queda. Seis são de papel que quase não negocia (CEDO3, GPAR3, TXRX3, ESTR4, CEGR3, GSHP3). Ficam como preço de mercado, sem correção. A leitura foi pelos assuntos do índice, não pelo texto de cada documento.

## O registro da saída da bolsa

A primeira medição recusou 7 das 60 linhas. Uma linha recusada derruba o registro inteiro. Depois dos acertos, as 59 que ficaram passam (`saidas/medicao_janelas_rodada.csv`).

| Linha | Por que foi recusada | O que foi feito |
|---|---|---|
| AMBV3, RUMO3 | a série da sucessora (ABEV3, RAIL3) começa no código antigo, e a regra lia o último pregão dele como o primeiro da ação nova | a regra pula os pregões da própria ação que saiu |
| SMLS3 | a GOLL4 está em duas séries, a dela e o começo da GOLL54 | vale a série com o nome do ativo recebido |
| AEDU3 | a KROT3 quebrava no desdobramento de 2014 | desdobramento documentado. Lendo o caso, apareceu outro erro: as ações novas da Kroton não receberam o dividendo de R$ 1,80 com ex em 04/07/2014 (fato relevante, RAD 431280). O registro ganhou `ativo_desde`, e o retorno passa de 8,0% para 4,9% |
| LAME3, LCAM3 | AMER3 e RENT3 deram direito de subscrição dentro da janela | o direito entra pela relação do aviso vezes o último fechamento dele até a saída, a mesma conta das outras janelas da base (E10). Pesa 0,4% e 0,1% da ação recebida |
| BISA3 | a ação negociou até o próprio dia da saída da janela (02/01/2015) | saiu do registro: não é saída dentro da janela, como as outras seis de 13/12/2026. A janela segue sem retorno, como na v17, porque a série quebra no direito de subscrição de 05/12/2014. Pode entrar pela conta do E10 |

### O provento do último pregão

A revisão independente do PR 170 achou um dinheiro que se perdia sem aviso. Quem tem a ação no fechamento do último pregão recebe o provento com data com nesse dia, mas a ação só ficaria ex no pregão seguinte, que não existe para ela: a série não tem o dia, e a conta perdia o valor.

| Linha | Provento por ação | Retorno sem ele | Retorno com ele |
|---|---|---|---|
| LCAM3, formação 2022-06-30 | R$ 0,8374919192 (RAD 994891) | 11,73% | 15,20% |
| GNDI3, formação 2021-12-31 | R$ 1,613026961 (RAD 934641 e 942547) | 14,47% | 17,22% |

A PARD3 já trazia o dela somado. Os três entram em `valor_dinheiro` e ficam declarados em `provento_final`. A montagem agora para quando a B3 registra um provento assim e a linha não o declara com o mesmo valor. A trava só vê o que a B3 devolve.

## A contagem do B10

`contar_formula.py` roda a conta de `configurar-retornos` sobre a v17 (`saidas/contagem.json`, `janelas_formula_antiga.csv`). Das 2.518 janelas que já estão na B3 pela fórmula antiga:

- **106 mudam mais de 0,1 ponto percentual**, todas com provento na janela; 21 mudam mais de 0,5 e 10 mais de 1. As duas maiores são TCNO4 2015-03 (8,7, porque o dividendo eram oito parcelas) e BRPR3 2023-06 (5,9, restituição de capital junto com grupamento).
- 5 não têm pregão numa das pontas (SCLO4, IGBR3, TCNO4 duas vezes, JSLG3) e nenhum provento na janela: a fórmula não as muda.
- 302 janelas do Yahoo a B3 não compara: 296 por quebra na série e 6 sem pregão numa ponta (`janelas_sem_comparacao.csv`).

São poucas. Pelo roteiro, refazem-se: é aplicar a elas a fórmula que o pesquisador já decidiu em 08/12/2026 (B4). Feito no mesmo dia, em `versionado/audits/b10_formula_dia_ex_20261223`: o passo refaz as 106 e, desde então, `contar_formula.py` só lista as quatro sem pregão na ponta (a quinta, JSLG3, era uma troca e foi ao registro). As saídas desta pasta são da contagem anterior a isso.

## As séries refeitas com os eventos do PR 174

O PR 174 pôs em `eventos_documentados.csv` 273 desdobramentos, grupamentos e bonificações que a B3 não devolve mais. As séries foram refeitas no mesmo dia, com os mesmos 639 símbolos e 1.224.862 pregões; `com_273_eventos/manifest.json` traz os sha256. Depois delas vieram as da seção seguinte.

| Item | Antes | Agora |
|---|---|---|
| Quebras por evento em ação sem registro | uma sai | 247 saem, nenhuma entra |
| Janelas do Yahoo sem comparação com a B3 | 302 | 225 (`com_273_eventos/janelas_sem_comparacao.csv`) |
| Delas, com divergência maior que 1 ponto | 204 | 136 |
| Janelas que `retornos_novos` corrige | 525 | 531 |
| Janelas do B10 | 106 | as mesmas 106, com o mesmo valor |
| Saídas da bolsa que passam em `medir_saida.py` | 60 de 60 | 60 de 60, com o mesmo retorno |

As seis correções novas estão em `com_273_eventos/correcoes_novas.csv`: CMIG3 2012-03 (de 4,8% para 6,7%), OIBR3 2012-06 (1,7% para 8,6%) e 2012-12 (−18,3% para −16,4%), TEKA4 2015-12 (−50,9% para −46,0%), ROMI3 2020-09 e TRIS3 2025-09, estas duas abaixo de 0,3 ponto. Nenhuma correção que já existia muda.

## As séries refeitas com os proventos da Fras-le (PRs 181 e 186)

Em 24/12/2026 os PRs 181 e 186 puseram em `eventos_documentados.csv` 49 proventos da Fras-le lidos nos balanços e a bonificação de 50% da ação ordinária, de 04/2010. As séries foram refeitas com eles, com os mesmos símbolos e pregões; `com_proventos_fras_le/manifest.json` traz os sha256. Valeram até a correção da seção seguinte.

- **Só a FRAS3 e a FRAS4 mudam.** Comparadas linha a linha com as anteriores, as outras 637 séries são iguais.
- **A Fras-le fica sem nenhum dia parado** (eram 41). As paradas por dinheiro sem registro, na base inteira, caem de 143 para 102.
- **A FRAS3 quase não negociava em 2010 e 2011.** Os eventos de 04/2010 a 12/2011 entram juntos no pregão de 07/12/2011, o primeiro depois deles.
- **Janelas do Yahoo sem comparação com a B3: de 225 para 201** (`com_proventos_fras_le/janelas_sem_comparacao.csv`), 119 delas com divergência maior que 1 ponto. As 24 que saem são da FRAS3.
- **Correções de `retornos_novos`:** eram 531 pela regra antiga. Pela regra do PR 184 (a B3 em toda janela com a série completa) são 9.735, das quais 9.675 pela série da B3 e 60 por saída da bolsa.

## A letra que sobra no papel, e os doze eventos do PR 188

No dia em que a ação passa a ser negociada sem direito a um evento, a B3 marca o papel com uma letra (D de dividendo, J de juros, R de rendimento, C de cisão, S de subscrição) e muda o número da distribuição. A letra fica no papel por mais alguns pregões. Se nesses pregões sai outro evento, o número muda de novo, e a montagem lia a letra velha como um segundo evento, sem registro. A série parava ali, embora não faltasse nada.

**A regra agora:** num pregão com evento registrado, letras iguais às do pregão anterior são do evento velho e não param a série.

- Letra de provento (D, J, R): vale no pregão com bonificação, desdobramento ou grupamento registrado.
- Letra de cisão ou de subscrição (C, S): vale também no pregão com provento em dinheiro registrado. A série já parou no dia ex da cisão ou da subscrição, e não para de novo.
- Letra nova, ou pregão sem evento registrado, para como antes.
- O número da distribuição tem de subir exatamente 1. Subida maior esconde outro evento sem registro, e para como antes (revisão do PR 193; nas séries atuais nada muda, e o arquivo sai com o mesmo sha256).

Vale para toda companhia, só nas séries da fórmula canônica (`carried_marks` em `b3_total_return.total_return`); a leitura da v17 não muda.

As séries foram refeitas com a regra e com os doze eventos em ação que o PR 188 leu nos documentos. `letra_que_sobra/manifest.json` traz os sha256.

| Item | Antes | Só com os 12 eventos | Com a regra também |
|---|---|---|---|
| Paradas por evento em ação sem registro | 21 | 9 | 9 |
| Paradas por dinheiro sem registro | 102 | 103 | 66 |
| Paradas por cisão ou subscrição | 684 | 685 | 679 |
| Correções de `retornos_novos` | 9.735 | 9.740 | 9.758 |
| Janelas do Yahoo sem comparação com a B3 | 201 | 196 | 178 |

- **Saem 43 paradas e não entra nenhuma** (`letra_que_sobra/quebras_que_saem.csv`). 37 são letra de provento em dia de bonificação ou desdobramento registrado; o retorno do dia, já com o evento, fica entre −6,7% e +3,6% (em logaritmo), ou seja, o evento explica o preço.
- **As outras seis são letra de cisão ou de subscrição**, lidas uma a uma: AMER3 28/03/2011, ISAE4 02/05/2011, DXCO3 17/02/2012, CSAN3 15/10/2014, GFSA3 23/03/2017 e EPAR3 27/12/2023. Em todas a série já tinha parado de um a sete pregões antes, no dia ex da cisão ou da subscrição, e o pregão que sai tem provento ou grupamento registrado. Nenhum retorno trimestral muda por elas, porque a parada verdadeira está na mesma janela.
- **As 23 janelas novas** (`letra_que_sobra/correcoes_novas.csv`) ficam a no máximo 0,55 ponto do Yahoo, que é a prova de fora: cinco vêm dos eventos e 18 da regra.
- **Nenhuma correção que já existia muda ou sai**, e as 60 saídas da bolsa dão o mesmo retorno.
- **Com a tabela dos direitos de subscrição (PR 190)**, as nove janelas dela saem da lista: são 9.767 correções (sete com o valor do direito somado e duas suspensas) e 169 janelas sem comparação, 163 por parada da série e seis sem pregão na ponta. Em 90 a divergência passa de 1 ponto.
- **Entram 55 pregões que as séries pulavam.** A Taurus (FJTA3 e FJTA4, 38 pregões de 09 e 10/2013) e a PRIO (HRTP3, 15 de 02 e 03/2014) negociaram por uns dias no boletim 58 da B3, que só duas das oito receitas aceitavam. Agora todas aceitam. A regra é igual para todas: entra o pregão do mesmo código e do mesmo ISIN que cai entre duas barras da série (`skipped_bars`). Ela trouxe também dois pregões da Wetzel ON (MWET3, 26 e 27/09/2016), do boletim 08.
- **A fila de leitura ganha quatro dias "sem causa"**, um por símbolo (MWET3 17/07/2018, PRIO3 21/03/2014, TASA3 e TASA4 17/10/2013). É o primeiro pregão depois dos que entraram: antes o retorno dele cobria o intervalo inteiro.
- **Com eles, duas janelas a mais passam a ter a B3**: TASA3 06/2013 (−10,479%) e TASA4 09/2013 (5,882%), iguais ao Yahoo até a sexta casa. O total final é de **9.769 correções e 167 janelas sem comparação** (`letra_que_sobra/janelas_sem_comparacao.csv`), quatro sem pregão na ponta, e nenhuma outra correção muda.
- **As saídas agora se repetem byte a byte.** Antes, a soma de proventos do mesmo dia e a ordem dos empates variavam com o número de threads.

## As séries com a Veste e a contagem com as ações recebidas (24/12/2026)

As séries foram refeitas com o grupamento da Veste (PR 192). `com_veste_e_acoes_recebidas/manifest.json` traz os sha256. **São estas as que valem até a safra da rodada.** Os 639 símbolos e os 1.224.917 pregões são os mesmos, e sai uma parada (VSTE3).

A contagem usa também as três ações de outra companhia do PR 197. São **9.773 correções e 163 janelas sem comparação** (159 por parada da série e quatro sem pregão na ponta). Entram quatro correções, e nenhuma das que já existiam muda ou sai:

| Janela | Yahoo | Novo | Por quê |
|---|---|---|---|
| ENEV3 03/2012 | −16,16% | −24,05% | recebeu CCXC3 |
| CSAN3 09/2014 | −15,98% | −17,52% | recebeu RLOG3 |
| BRAP3 09/2021 | 11,42% | 9,65% | recebeu VALE3 |
| VSTE3 12/2022 | 8,11% | 8,11% | a série deixou de parar no grupamento |

## O que falta

Refazer com a safra da rodada, que vai até 04/01/2027, com a tabela das parcelas gerada de novo se houver coleta nova da B3. A trava da cadeia tem de rodar no PC com elas.
