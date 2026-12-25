# Quantidades lidas no segundo lote do RAD (24/12/2026)

Foram lidos 77 documentos baixados do RAD no computador do pesquisador: atas, avisos, formulários mensais de negociação e notas de balanço. **Eles mudam 58 linhas de 25 companhias da FF3 2.25: 41 estavam sem valor e passam a ter, e 17 trocam de valor.** Duas das linhas são de formação de dezembro: 006211 de 2013, que troca de valor, e 021440 de 2012, que ganha.

`valores_esperados.csv` traz, por companhia, mês e finalidade, as emitidas e a tesouraria depois, a quantidade em circulação e o valor antes e depois, o documento e a data da prova. O "antes" é a rodada definitiva (commit e8307ebf). O "depois" é conta feita fora do motor, com o preço da própria rodada; a prova é a rodada extra no computador. Os preços da GOL em 2015 usam a ON pelo preço da PN, como a saída bruta do e04; a base aplica depois a relação de 35 para 1.

## Como entraram

| Arquivo | Linhas novas | O que é |
| --- | --- | --- |
| `quantidades_curadas_2_25.csv` | 70 | o total escrito no ato, no formulário ou na nota |
| `leituras_curadas_2_25.csv` | 11 | FRE, ITR e DFP que já traziam ações que ainda não valiam (007595, 017434 e 006211), e um FRE com o quadro de antes da oferta (022470) |
| `descartes_curados_2_25.csv` | 1 | 013986: tesouraria do ITR de 03/2026 com um dígito a mais |

## As regras, iguais para todas

- **Quando as ações novas contam.** Primeiro pregão escrito; sem ele, crédito ou liquidação, ou o último dia do prazo; sem nenhum, a entrega do ato que homologa (decisão "Contar desde a entrega", [16 aumentos](../ff3_atos_16_aumentos_20261224/LEIA_ME.md)). A linha curada leva essa data.
- **Quando a quantidade velha ainda valia.** Um FRE posterior data o aumento da aprovação e fazia a linha perder o valor. A linha curada `mantidas_<documento>` diz que até ali valia a quantidade antiga, e a linha volta a ter valor sem antecipar as ações.
- **Tesouraria.** Vale o saldo da nota do próprio documento; sem ela, o saldo final do formulário mensal, desde a entrega.

## O que merece atenção na revisão

- **006211 (Fras-le), 11 e 12/2013.** A assembleia de 28/11/2013 converteu as PN em ON, mas a FRAS4 negociou até 07/01/2014 (aviso IPE 406245). Os FRE e a DFP de dezembro já traziam tudo como ON. Até o último pregão da PN, cada espécie vale o seu preço. Desde 08/01/2014 valem as 99.981.000 ON, por linha curada do aviso; sem ela, a DFP corrigida marcaria 01 e 02/2014 como desmentidos.
- **007595 (Inepar), 08 a 12/2019.** O FRE somava 398.266 ON do aumento de 12/08/2019. Em 12/11/2019 só 1.782 tinham sido subscritas em dinheiro, e as outras 396.484 ainda estavam em escrituração. Voltam as 4.414.119 ON, com a data da prova na linha (-5%). Os dois ITR de 30/09/2019 (90014 e 90047) são corrigidos junto: nenhum mês os usa, mas, sem o acerto, eles marcariam 09 a 11/2019 como desmentidos por documento posterior.
- **007595, 07 a 10/2023.** A conversão de debêntures de 25/07/2023 (IPE 1125312) criou 6.712.872 ON, e o balanço de 30/06, entregue em agosto, ainda não as trazia: as linhas estavam 20% abaixo.
- **017434 (Longdis), 04 a 07/2016.** Dois aumentos na mesma assembleia: 575.184 ON homologadas em 29/04, e 225.000 ON que só acabaram de ser subscritas em 24/06 (aviso de 07/07). Abril sobe, maio e junho descem, julho fica igual. **Junho ganha a marca de quantidade desmentida por documento posterior, e isso é esperado:** o ITR de 30/06 (58788) já traz as 225.000 ON, mas o aviso só foi entregue em 07/07. A diferença é de 4,6%.
- **019569 (GOL), 03/2015.** A linha curada leva 31/03/2015 como entrega, e não 23/03, para ficar depois da DFP de 30/03, que traz o capital de dezembro. Com 23/03 a triagem tiraria a ata por isolada.
- **008753 (Metisa), 04/2015.** O cancelamento das PN em tesouraria foi aprovado em 28/04, mas a ata só foi entregue em 20/05: até lá valem as emitidas e a tesouraria antigas. O saldo usado, de 608.320 PN, é o de 31/12/2014; as 627.220 só aparecem no ato entregue em 20/05.
- **027910 (OranjeBTC), 09/2026.** A ata de 04/09 (IPE 1565373, entregue em 06/09) cancela 22.000.000 ON e 3.000.000 PNA e escreve o que fica: 146.608.200 ON com 556.767 em tesouraria, e 146.005.500 PNA mais 40 PNB com 10.701.500. A prova é do próprio mês.
- **022470 (Magazine Luiza), 05/2011.** O FRE 9247, entregue em 31/05/2011, ainda traz o quadro de 01/04, com 150.000.000 ON. O anúncio de início da oferta (IPE 288915, entregue em 03/05) escreve a emissão de 33.750.000 ON, com liquidação em até três dias úteis: valem 183.750.000. As 2.744.467 ON do lote suplementar vêm da RCA de 31/05, entregue em 03/06, e só contam em junho. **A linha deve sair com a marca de quantidade desmentida por documento posterior (FRE 9811, 1,5% a mais), e isso é esperado.**
- **014133, 05/2015.** A ata foi entregue no mesmo dia do FRE 47887, que tem o quadro velho; a linha leva o dia seguinte para a ata valer.

## O que segue sem valor, e por quê

| Linha | Causa |
| --- | --- |
| 019569, 06/2025 | A quantidade antiga é a certa (as ações novas só negociam desde 15/07/2025), mas uma linha curada em 30/06 ficaria entre dois FRE com a quantidade nova. A triagem a tiraria e ainda poderia derrubar 07/2025 |
| 027910, 10/2025 | Houve conversão e vendas em tesouraria durante todo o mês, e o formulário com o saldo final só foi entregue em 10/11 |
| 009989, 03 a 11/2014 | Os três atos lidos (IPE 407167, 411920 e 446980) anunciam o aporte, o prazo e um plano de aumento, sem a quantidade que passou a valer; a ata com o total só foi entregue em 02/12/2014 |
| 025640, 11/2024 | O ato só foi entregue em 27/12/2024 |
| 006173, 11/2011 a 02/2012 | O ITR 12752 escreve dois números: 12.436.107 ações em tesouraria no quadro do capital (2.827.206 ON e 9.608.901 PN) e 9.965.702 nas notas, sem dividir por espécie. A diferença é de 1,9% da circulação. O quadro só se confirma com a DFP de 27/03/2012, que já dá valor à formação de 12/2011 e às linhas desde 03/2012 |

## Só para a base

- **020630 (CR2), 03/2021.** A nota 12 do ITR 104134 confirma que a cessão de créditos com coobrigação é dívida (R$ 16 mil: 11 no circulante e 5 no não circulante). A de 06/2021 (ITR 108003) diz o mesmo: R$ 9 mil, 8 no circulante e 1 no não circulante. As duas saem de `ler_antes_da_rodada.csv` quando a chave da dívida for refeita.
- **027626 (Azevedo & Travassos Energia), 09 e 12/2025.** A nota 15 fecha com a conta de empréstimos: R$ 1.830 mil e R$ 2.182 mil. Nada a corrigir.
- **012572 (Recrusul), 03/2013.** O fator do Yahoo sem data ex coincide com o aumento privado aprovado em 27/09/2012, com preferência: de 104.829.446 para 233.303.810 ações por R$ 12 milhões (proposta IPE 372045 e ata IPE 377598).
- **003190 (Rede Energia), DFP de 2012, versão 2.** Lida; só interessa à leitura de época.

## Como conferir na rodada

**Prova no computador (24/12/2026), no commit a8162637:** contra a e8307ebf, 64.715 linhas cruzadas coluna por coluna, mudaram as 57 linhas daquele commit e nenhuma outra. A única diferença foi a 021440 em 04/2013, com 254 ações a mais (o FRE 26095 traz a quantidade exata), já acertada na lista. Entraram depois, e a rodada final as confirmou: 022470 05/2011, 027910 09/2026 e as marcas da 007595 e da 006211.

**Rodada final (24/12/2026), no commit 5cef5375:** contra a e8307ebf, mudaram as 58 linhas desta lista e nenhuma outra, com os valores esperados; 41 ganharam valor e nenhuma perdeu. Outras 13 linhas trocam só o documento citado: 006211 01 a 04/2014, 007595 formação de 12/2019, 017434 07 a 10/2016 e 023248 11/2013 a 02/2014. Publicada no privado, branch `claude/project-thread-nw6ypo`, `data/audits/conferencia_20261209/pc/parte_ff3_v2_25_final4`.

- Contra a e8307ebf, por causa destas curadorias só devem mudar as 58 linhas. Outra linha que mude pede leitura.
- A triagem do e02 foi refeita na nuvem com os documentos de antes e de depois dessas 25 companhias, em cada data de informação: nenhum descarte novo e nenhum que saia. A âncora de cada mês também foi escolhida de novo com a regra do e04, e só mudam as linhas da lista (e outras em que o documento muda e a quantidade não).
- Os textos ficam fora do repositório, porque trazem dados de pessoas.
