# Eventos documentados para as séries novas da B3 (23/12/2026)

`eventos_documentados.csv` é o arquivo da v15 (`../../research/eventos_documentados_v15_20261024/`, que não muda) com 374 linhas a mais, no mesmo formato: as 21 da tabela abaixo, as 50 da Fras-le lidas nos balanços ([proventos_fras_le](../../audits/proventos_fras_le_20261224/LEIA_ME.md): 49 proventos e a bonificação de 50% da ON em 04/2010), o grupamento de 8 para 1 da Veste (VSTE3, ex em 09/02/2023, IPE 1056955), as 273 de desdobramentos, grupamentos e bonificações que a B3 não devolve mais ([eventos_acoes_b3_20261223](../../audits/eventos_acoes_b3_20261223/LEIA_ME.md)), a bonificação de 1 para 10 da Dexco (DXCO3, ex em 15/12/2021, IPE 923981; [leitura](../../audits/janelas_yahoo_b3_20261228/LEIA_ME.md)), as 12 que faltavam ler nos avisos aos acionistas ([avisos_ipe_20261224](../../audits/avisos_ipe_20261224/LEIA_ME.md)) e, no fim, as 16 da classe que ficou sem negócio no dia ex ([distribuicao_sem_marca_20261224](../../audits/distribuicao_sem_marca_20261224/LEIA_ME.md)). É ele que as séries da B3 da base 4.0 devem ler (`marketdata.live.market.documented_records`). A prova do Bloco 8 segue com o da v15.

| Papel | Data com | O que falta na coleta da B3 | Efeito sem a linha |
|---|---|---|---|
| ETER3 | 25/04/2007 | o desdobramento de 1 para 2, na mesma assembleia da bonificação de 5% que a B3 registra | a série não quebra e o dia seguinte fica com queda falsa de cerca de 50% |
| CMIG3 e CMIG4 | 26/04/2007 | a bonificação de 50% | a série quebra ou fica com queda falsa de cerca de 33% |
| CMIG3 e CMIG4 | 26/04/2007 | metade do valor do dividendo por ação antiga | o provento entra por dois terços do que a ação antiga recebeu |
| COGN3 (então KROT3) | 11/09/2014 | o desdobramento de 1 para 4 (comunicado de 11/09/2014, RAD 439282) | a série quebra, e a saída da Anhanguera fica sem valor |
| SMLE3 | 15 datas | os proventos da antiga Smiles S.A. (CVM 023140), que a B3 não devolve; são os documentos da v11.2 | a série quebra nos 14 dias ex |

O dividendo da Cemig é um caso à parte. O motor lê o provento pago na mesma data da bonificação como valor por ação antiga, e é assim que a B3 grava. O aviso da Cemig dá o valor por ação já bonificada, e a B3 copiou esse número. Quem tinha uma ação passou a ter 1,5 e recebeu 1,5 vez o valor gravado: a linha de dinheiro acrescenta a metade que falta (R$ 2,49399248835 por mil ações). Esse complemento entra no `total_data` da tabela de parcelas iguais, para a trava da cadeia acusar se as parcelas ou o complemento faltarem na série. A linha depende de a tabela de parcelas iguais contar as duas parcelas de cada dividendo (`../parcelas_b3/parcelas_iguais.csv`).

## Os outros proventos na mesma data de uma mudança de quantidade

`../../audits/parcelas_b3_20261223/base_do_provento.csv` traz os 19 casos lidos no RAD: 18 estão na base antiga e só o da Cemig está na nova. São os casos em que a razão de quantidade muda mais de 5% (e a da ETER3, de 5%) e a data cai numa janela, no beta ou no momento da v17. Ficam fora os dias em que a série já quebra porque a ação recebe outra espécie, como a CTSA3 de 01/07/2020 (bonificação de 183,21% em PN; o dividendo vem por ação antiga, RAD 771414). A conta que decide é o total pago dividido pelo valor por ação, contra o número de ações de antes e de depois.
