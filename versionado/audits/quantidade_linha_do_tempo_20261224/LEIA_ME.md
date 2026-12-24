# Quantidade de ações contra a linha do tempo do capital (24/12/2026)

Só leitura. Pergunta: em que meses a linha da FF3 2.25 ainda usa a quantidade antiga, quando o capital já tinha mudado?

## O que foi feito

`medir.py` compara a quantidade emitida de cada linha mensal com o último capital emitido aprovado até o fim do mês, segundo qualquer versão de qualquer FRE nos dados abertos da CVM. Vira caso o bloco de meses em que a linha difere mais de 5% desse total e a própria série chega a ele em até 18 meses, sem outra aprovação no meio. A conferência usa documento posterior ao mês, então ela só aponta: a data do FRE pode ser a da assembleia, e não a da homologação.

Cada caso foi então cruzado com o índice do IPE dos dados abertos (título e data de entrega do ato).

    python medir.py <linhas .parquet ou .csv.gz> <pasta com fre_cia_aberta_AAAA.zip> <saida.csv>

## Resultado na saída `_r69` da 2.25

| Grupo | Blocos |
| --- | --- |
| Comparados à mão | 91 |
| Linha certa: assembleia antes da homologação, bonificação com data ex posterior, incorporação consumada depois do último pregão, linha de formação já certa | 75 |
| Ato que homologa ou verifica o aumento entregue até o último pregão do mês, e a linha com a quantidade antiga | 16 |

As 16 estão em `atos_a_ler_r69.csv`, uma linha mensal cada, nenhuma de formação. A diferença vai de 4,8% (Infracommerce, 2026-04) a 298% (CM Hospitalar, 2026-10). As colunas trazem a quantidade da linha, a do quadro do FRE, o protocolo do ato e o endereço dele.

## O que não está provado

**Os textos foram lidos depois, no mesmo dia:** 11 das 16 linhas se corrigem ([resultado](../ff3_atos_16_aumentos_20261224/LEIA_ME.md)). Esta medição só viu o título e a data de entrega dos atos. O que conferir em cada ato: a quantidade homologada por espécie e a data em que as ações novas começam a negociar. Se o ato for do último dia do mês e disser que elas negociam depois, vale a data da negociação (decisão de 13/12/2026, "Contar desde a entrega").

Na Taesa (2012-07), o total certo já soma as 48.000.000 PN do FRE 37873; o quadro do FRE 28073 traz 16.000.000.

## Na rodada inteira

Rodar de novo sobre a saída definitiva da 2.25. Bloco novo, que não esteja entre os 91, pede leitura.
