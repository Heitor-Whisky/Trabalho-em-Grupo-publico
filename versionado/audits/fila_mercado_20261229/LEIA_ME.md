# Leitura da fila do mercado estendido (29/12/2026)

A cadeia só aceita o mercado estendido quando toda linha da `fila_mercado.csv` tem leitura escrita. `ler_fila.py` escreve sozinho o que a série
canônica prova (provento registrado no dia da quebra, saída já no registro, papel de pouco negócio) e deixa em branco o resto. `lidas.csv` traz as
linhas lidas por pessoa, com o documento ou a data que sustenta cada uma. O comando está no topo do `ler_fila.py`.

No ensaio de 29/12, 51 quebras são de provento de dezembro, que a B3 só lista depois de o mês fechar: `--nao-listado 2026-12` escreve essa causa. Na
definitiva a opção não se usa.

A lista vale para o mercado até 28/12/2026. Em janeiro a fila sai de novo: rode o mesmo comando sobre ela e leia o que ficar em branco. As linhas dos
direitos de subscrição e da EMAE4 dizem que falta documento e precisam ser reescritas quando a linha de cada um entrar nas tabelas.
