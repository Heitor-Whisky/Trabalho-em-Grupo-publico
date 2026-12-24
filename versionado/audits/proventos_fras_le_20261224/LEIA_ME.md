# Proventos da Fras-le que a B3 não registra (24/12/2026)

A lista de proventos da B3 não traz nenhum da Fras-le depois de 2002. Os sete da FRAS4 de 12/2011 a 12/2013 já tinham vindo das atas da companhia. A COTAHIST marca o dia ex, mas não diz o valor. Sem o valor, a série da B3 para em 41 dias (36 da FRAS3 e 5 da FRAS4), e o retorno da companhia só tem a fonte do Yahoo.

O valor por ação está nos próprios balanços: o quadro "Proventos em Dinheiro" dos ITR e DFP até 2019 e, depois, o comentário do desempenho.

- `proventos.csv`: 30 linhas, no formato de [eventos_documentados.csv](../../live/eventos_documentados/eventos_documentados.csv), onde já entraram. Cada uma traz o documento e o lugar da página.
- `documentos.csv`: os 12 balanços lidos, com sha256.
- `falta_ler.csv`: 17 linhas: as 15 datas em que a série ainda para e duas em que a FRAS3 não teve negócio. São 15 documentos, que só o PC baixa.
- `janelas.csv`: o retorno de cada janela da FRAS3 na v17 contra o da série da B3 (`medir_janelas.py`).

## O que muda

- **Dias em que a série para: de 41 para 15.** Os 15 esperam os documentos de `falta_ler.csv`. Nada foi estimado.
- **Janelas da FRAS3 na v17:** 28 das 41 já têm conferência pela B3. Em 27 a diferença é de até 0,1 ponto percentual.
- **Errata da v17, FRAS3 2021-12-31:** a base diz +7,70% e a B3, +5,07% (13,60 em 03/01/2022 e 14,29 em 31/03/2022). Em 29/03/2022 o Yahoo multiplicou todos os preços anteriores por 0,975625, por causa da oferta restrita de ações com prioridade para os acionistas. A B3 não marca dia ex nessa oferta: o número de distribuição fica em 153 no trimestre inteiro. Quem tinha a ação e não comprou na oferta teve o retorno da B3. A conta do fator fecha com 52,45 milhões de ações novas a R$ 12,00, sobre 214,566 milhões e o fechamento de 13,70. O preço e a quantidade estão na DFP de 2022 (RAD 123730).

## O mesmo fator do Yahoo em outras companhias

A revisão independente procurou outros dias em que o preço do Yahoo muda de escala contra a COTAHIST sem mudança no número de distribuição. São 32 janelas da v17 (`fator_yahoo_sem_ex.csv`):

- **Em 16 a v17 difere da B3 em mais de 0,1 ponto**, de 0,4 a 4,1. Duas já tinham registro: BHIA3 06/2023 e a FRAS3 acima.
- **Em 10 a série da B3 para dentro da janela**, e o retorno ainda depende do Yahoo. São as que importam para a base nova.

A causa só está provada na Fras-le. Nas outras, falta ler se houve oferta com prioridade ou outro evento.

## Como o valor foi conferido

- **Contra as atas.** Em cinco datas (12/2011, 03/2012, 12/2012, 04/2013 e 12/2013) o valor da PN já vinha da ata, e o balanço dá o mesmo. Duas das atas trazem também o da ON, igual. A PN recebe 10% a mais que a ON, por estatuto.
- **A data "com"** é o último pregão antes da marca de ex da COTAHIST. Nos dias em que a ON não teve negócio, vale a data da PN.
- **O dividendo de 14/04/2014** é por ação de antes da bonificação de 25% do mesmo dia, que é como o motor lê.
- **FRE e balanço divergem no dividendo de 2016 e no de 2017.** O valor total do FRE é menor do que o declarado. Ele traz só o dividendo mínimo, sem a parcela que saiu da reserva. Vale o do balanço: em 2017, os R$ 0,05072 por ação são os R$ 10,9 milhões que o fluxo de caixa mostra pagos no trimestre.
- **O de 21/12/2022 é uma conta:** a companhia dá R$ 0,2642 no ano, em dois pagamentos, e o primeiro foi de R$ 0,08920.
