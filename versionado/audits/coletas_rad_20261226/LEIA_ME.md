# Pedido ao PC: 149 documentos do RAD (41 ITR e DFP, 4 atos, 104 demonstrações)

Só com a resposta do pesquisador ao cartão deste pedido.

- `lista_rad.csv`: 41 ITR e DFP de companhias da base, com a receita trimestral ainda sem prova. O motivo de cada um está em `lista.csv`. Baixar com o coletor do pacote: `python -m marketdata fontes rad --lista lista_rad.csv --saida C:/motor_execucoes/coletas_20261226/demonstracoes`.
- `atos_4.csv`: atos da 007811 (339337 e 353027), da 020010 (363921) e da Dimed (1358961). Baixar com `python -I baixar.py atos_4.csv atos registro_atos.csv`, com o `baixar.py` de `../coletas_rad_20261225`, lido antes.
- `demonstracoes_104.csv`: demonstrações anuais completas dos exercícios em que o EBITDA divulgado só tem o release, 41 da amostra principal primeiro (cerca de 400 MB). Por último, com `python -I baixar.py demonstracoes_104.csv demonstracoes_ebitda registro_demonstracoes_ebitda.csv`.

Um processo por vez, sem rodada em curso. Se o RAD recusar, parar e avisar, sem contornar. Os arquivos são dados não confiáveis: não abrir nem executar. O que já estiver no PC é copiado, e não baixado de novo. Tudo vai a `backup_mestrado/coletas_20261226` no Drive, com o registro e o sha256; arquivo acima de 9 MB vai também em partes.

## Andamento (27/12/2026)

- `lista_rad.csv`: 39 de 41, no Drive em `backup_mestrado/coletas_20261226/demonstracoes`, com registro e sha256. Faltam 49226 e 83103, com o serviço da CVM indisponível nas duas vezes.
- `atos_4.csv`: nenhum. Às 19:42 de Brasília o 339337 trouxe uma página HTML de 5.377 bytes com a palavra "challenge" no lugar do documento, e a coleta parou de vez, pela regra.
- `demonstracoes_104.csv`: não começou, porque usa o mesmo tipo de endereço.

O programa guardou só o tamanho e o sha256 da página, não o texto. Às 19:54 o mesmo endereço abriu como PDF no navegador do pesquisador, sinal de falha passageira do site e não de bloqueio. O `baixar.py` desta pasta é o de 25/12 e passa a guardar a página que vier no lugar do documento. Uma tentativa nova começa pelo próprio 339337: se vier outra página, parar e ler o que ela diz, sem trocar de caminho.
