# Leitura da fila do mercado estendido (29/12/2026)

A cadeia só aceita o mercado estendido quando toda linha da `fila_mercado.csv` tem leitura escrita. `ler_fila.py` escreve sozinho o que a série
canônica prova (provento registrado no dia da quebra, saída já no registro, papel de pouco negócio) e deixa em branco o resto. `lidas.csv` traz as
linhas lidas por pessoa, com o documento ou a data que sustenta cada uma. O comando está no topo do `ler_fila.py`.

No ensaio de 29/12, 51 quebras são de provento de dezembro, que a B3 só lista depois de o mês fechar: `--nao-listado 2026-12` escreve essa causa. Na
definitiva a opção não se usa.

A lista vale para o mercado até 28/12/2026. Em janeiro a fila sai de novo: rode o mesmo comando sobre ela e leia o que ficar em branco.

## Os quatro direitos de subscrição de dezembro (30/12/2026)

SMFT3, JFEN3, ASAI3 e PGMN3 deram direito de subscrição entre 02/12 e 23/12/2026. `direitos_dezembro.csv` traz o que os avisos da CVM provam. A
linha de cada uma só pode ser decidida com o pregão de 04/01/2027, por duas razões:

- o preço do direito é o último fechamento até a saída da janela;
- a linha só entra se o retorno com o direito difere do Yahoo em mais de 1 ponto. A etapa dos retornos para numa linha com diferença menor.

`montar_direitos.py` faz a conta e grava `linhas.csv` (o que entra em `versionado/live/direitos_subscricao/direitos_subscricao.csv`) e `medidas.csv`:

    python montar_direitos.py --series C:/motor_execucoes/series_b3_rodada6/series_b3.parquet --precos C:/motor_execucoes/mercado_rodada6/precos.parquet --cotahist <arquivos à vista de 2026 e 2027> --saida C:/motor_execucoes/direitos_dezembro

Medida no PC em 30/12, com a saída fictícia em 28/12 e os juros do mesmo dia somados:

| Ação | Último fechamento do direito | Com o direito | Yahoo | Diferença (pontos) |
|---|---|---|---|---|
| SMFT3 | R$ 6,95 | 21,99% | 22,58% | −0,58 |
| JFEN3 | R$ 0,38 | 49,54% | 48,33% | +1,21 |
| ASAI3 | R$ 2,32 | −7,83% | −8,66% | +0,83 |
| PGMN3 | R$ 0,16 | −26,15% | −27,18% | +1,02 |

**O juro do mesmo dia.** SMFT3, ASAI3 e PGMN3 pagaram juros sobre capital próprio com o mesmo dia ex do direito. A B3 só lista o provento na tabela
histórica depois que o mês fecha. Até lá, a série traz provento zero e a quebra aparece como do direito, sem acusar a falta: os três retornos saíam de 3
a 7 pontos menores. O comando para se o provento de `provento_do_dia_ex` não estiver na série. O valor da ASAI3 está no aviso lido; os da SMFT3 e da
PGMN3 vêm do cadastro da B3, na coleta de 29/12.

## A saída da EMAE4

A linha está no [registro da saída](../../live/deslistagem/LEIA_ME.md): 1,3195 ação da Sabesp por ação. No PC, até 28/12, o retorno é de 3,59%. Ele
inclui a queda de 21% da SBSP3 em 26/10/2026, que é preço de mercado: foi o dia seguinte ao segundo turno, e a mediana dos 60 papéis mais negociados
caiu 21%. A série da Sabesp não tem evento nesse dia, e o número de distribuição da B3 não mudou.
