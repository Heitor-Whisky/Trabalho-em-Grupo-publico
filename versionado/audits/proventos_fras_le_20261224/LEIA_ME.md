# Proventos da Fras-le que a B3 não registra (24/12/2026)

A lista de proventos da B3 não traz nenhum da Fras-le depois de 2002. Os sete da FRAS4 de 12/2011 a 12/2013 já tinham vindo das atas da companhia. A COTAHIST marca o dia ex, mas não diz o valor. Sem o valor, a série da B3 para em 41 dias (36 da FRAS3 e 5 da FRAS4), e o retorno da companhia só tem a fonte do Yahoo.

O valor por ação está nos próprios balanços: o quadro "Proventos em Dinheiro" dos ITR e DFP até 2019 e, depois, o comentário do desempenho.

- `proventos.csv`: 49 linhas, no formato de [eventos_documentados.csv](../../live/eventos_documentados/eventos_documentados.csv), onde já entraram. Cada uma traz o documento e o lugar da página.
- `documentos.csv`: os 27 balanços lidos, com sha256.
- `janelas.csv`: o retorno de cada janela da FRAS3 na v17 contra o da série da B3 (`medir_janelas.py`).

## O que muda

- **Dias em que a série para: de 41 para nenhum.** Todo dia ex da COTAHIST tem valor em documento. Nada foi estimado.
- **Janelas da FRAS3 na v17:** as 41 têm conferência pela B3. Em 39 a diferença é de até 0,1 ponto percentual, e em 06/2016 é de -0,11, que vem da fórmula do dia ex (a ação subiu 5,9% nele) e não do provento. A que sobra é a errata de 12/2021, abaixo.
- **Bonificação de 50% da ON em 07/04/2010.** Só a da PN estava registrada. A ON não teve negócio entre 23/03/2010 e 07/12/2011, e nenhuma janela da base cai ali, mas a série da FRAS3 trazia a queda da bonificação como perda.
- **Errata da v17, FRAS3 2021-12-31:** a base diz +7,70% e a B3, +5,07% (13,60 em 03/01/2022 e 14,29 em 31/03/2022). Em 29/03/2022 o Yahoo multiplicou todos os preços anteriores por 0,975625, por causa da oferta restrita de ações com prioridade para os acionistas. A B3 não marca dia ex nessa oferta: o número de distribuição fica em 153 no trimestre inteiro. Quem tinha a ação e não comprou na oferta teve o retorno da B3. A conta do fator fecha com 52,45 milhões de ações novas a R$ 12,00, sobre 214,566 milhões e o fechamento de 13,70. O preço e a quantidade estão na DFP de 2022 (RAD 123730).

## O mesmo fator do Yahoo em outras companhias

A revisão independente procurou outros dias em que o preço do Yahoo muda de escala contra a COTAHIST sem mudança no número de distribuição. São 32 janelas da v17 (`fator_yahoo_sem_ex.csv`):

- **Em 16 a v17 difere da B3 em mais de 0,1 ponto**, de 0,4 a 4,1. Duas já tinham registro: BHIA3 06/2023 e a FRAS3 acima.
- **Em 10 a série da B3 para dentro da janela.** Nenhuma fica com erro por causa do fator (ver o segundo grupo abaixo).

O índice de documentos da CVM dá o evento de 31 das 32 (`fator_yahoo_causas.csv`, com o protocolo). Só na Fras-le o documento foi lido; nas outras vale o assunto que a companhia registrou e a coincidência das datas. Em sete janelas o assunto não nomeia o evento. Em OIBR3, RAPT3, MOVI3 12/2025, VAMO3 12/2025 e SIMH3 o direito negociado na B3 confirma o aumento de capital. Em RECV3 ("Lançamento") e CVCB3 06/2022 ("Fato Relevante") a causa é provável, e falta ler o documento. A RCSL4 de 01/03/2013 fica sem causa.

- **Oferta pública de ações, 19 janelas.** O Yahoo corta os preços anteriores no lançamento da oferta. A B3 não marca dia ex, e quem só tinha a ação teve o retorno da B3. A regra de 08/12/2026 (B3 quando as duas fontes divergem mais de 1 ponto e a série é completa) já corrige as maiores. Abaixo de 1 ponto seguem no Yahoo: LPSB3, LREN3, DIRR3, CVCB3 03/2022, VAMO3 03/2023 e SOJA3, todas daqui, e a PRNR3 do grupo seguinte.
- **Aumento de capital com direito de preferência, 12 janelas.** O Yahoo aplica o fator de cinco a sete pregões antes do dia ex da B3 e o desfaz no dia ex. Só pesa quando a entrada ou a saída da janela cai nesse intervalo: ONCO3 06/2025, já corrigida na v17, e PRNR3 03/2025 (0,44 ponto).

As dez em que a série para têm direito de subscrição negociado, e a base já fez a conta de cada uma (E10: preço da ação mais a relação vezes o último preço do direito). Cinco usam essa conta na v17: OIBR3, BEEF3, REDE3, MOVI3 12/2025 e SIMH3. Nas outras cinco o Yahoo ficou porque a diferença é menor que 1 ponto: MOVI3 06/2026 0,54, SMFT3 0,50, VAMO3 0,13, EALT4 0,06 e RAPT3 0,01.

**Direitos sem conta nenhuma.** Outras 26 janelas da v17 têm direito de subscrição dentro delas, usam o Yahoo e não estão na tabela do E10 (`direitos_fora_do_e10.csv`, com o último preço do direito na B3). Falta a relação de direitos por ação, que está no aviso aos acionistas. O preço do direito é alto para o da ação em JALL3 06/2023, EQTL3 12/2012, RSID3 e VIVR3 09/2012, CBAV3 09/2023, PFRM3 12/2016 e IFCM3 12/2025: ler essas primeiro. Na IFCM3 09/2025 o grupamento e a subscrição têm o mesmo dia ex (12/11/2025), e o retorno só pelo preço dá os mesmos -70,75% da v17: o valor do direito ficou de fora.

**CSAN3 09/2014 é cisão, e não direito.** A ação ficou ex em 06/10/2014, quando o acionista recebeu ações da Cosan Logística (RLOG3). A v17 usa o Yahoo, -15,98%. Se a proporção foi de 1 para 1, a conta da B3 dá cerca de -17,3% ((27,80 + 0,37 + 2,93) / 37,60). Falta ler a proporção no ato de 01/10/2014.

## Como o valor foi conferido

- **Contra as atas.** Em cinco datas (12/2011, 03/2012, 12/2012, 04/2013 e 12/2013) o valor da PN já vinha da ata, e o balanço dá o mesmo. Duas das atas trazem também o da ON, igual. A PN recebe 10% a mais que a ON, por estatuto.
- **A data "com"** é o último pregão antes da marca de ex da COTAHIST. Nos dias em que a ON não teve negócio, vale a data da PN.
- **O dividendo de 14/04/2014** é por ação de antes da bonificação de 25% do mesmo dia, que é como o motor lê.
- **FRE e balanço divergem no dividendo de 2016 e no de 2017.** O valor total do FRE é menor do que o declarado. Ele traz só o dividendo mínimo, sem a parcela que saiu da reserva. Vale o do balanço: em 2017, os R$ 0,05072 por ação são os R$ 10,9 milhões que o fluxo de caixa mostra pagos no trimestre.
- **O de 21/12/2022** é R$ 0,17503, da tabela do ITR de 09/2023. Antes era uma conta, R$ 0,2642 no ano menos os R$ 0,08920 do primeiro pagamento, e dava R$ 0,1750.
- **O JCP de 16/07/2026** é R$ 0,251577 bruto: R$ 69.771 mil sobre 277.335 mil ações. A nota do ITR escreve o total bruto com R$ 0,207551 por ação, que é o valor já sem os 17,5% de imposto. Nenhum outro JCP da ON desde 06/2014 tem essa diferença, e o Yahoo também desconta R$ 0,2516.
- **O dividendo de 07/04/2010** é por ação de antes da bonificação do mesmo dia: vezes as ações de antes dá R$ 4,20 milhões, a soma dos R$ 2.112 mil aprovados no dia com os R$ 2.089 mil do mínimo de 2009.
