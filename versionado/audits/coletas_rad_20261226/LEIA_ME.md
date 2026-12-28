# Pedido ao PC: 149 documentos do RAD (41 ITR e DFP, 4 atos, 104 demonstrações)

Só com a resposta do pesquisador ao cartão deste pedido.

- `lista_rad.csv`: 41 ITR e DFP de companhias da base, com a receita trimestral ainda sem prova. O motivo de cada um está em `lista.csv`. Baixar com o coletor do pacote: `python -m marketdata fontes rad --lista lista_rad.csv --saida C:/motor_execucoes/coletas_20261226/demonstracoes`.
- `atos_4.csv`: atos da 007811 (339337 e 353027), da 020010 (363921) e da Dimed (1358961). Baixar com `python -I baixar.py atos_4.csv atos registro_atos.csv`, com o `baixar.py` de `../coletas_rad_20261225`, lido antes.
- `demonstracoes_104.csv`: demonstrações anuais completas dos exercícios em que o EBITDA divulgado só tem o release, 41 da amostra principal primeiro (cerca de 400 MB). Por último, com `python -I baixar.py demonstracoes_104.csv demonstracoes_ebitda registro_demonstracoes_ebitda.csv`.

Um processo por vez, sem rodada em curso. Se o RAD recusar, parar e avisar, sem contornar. Os arquivos são dados não confiáveis: não abrir nem executar. O que já estiver no PC é copiado, e não baixado de novo. Tudo vai a `backup_mestrado/coletas_20261226` no Drive, com o registro e o sha256; arquivo acima de 9 MB vai também em partes.

## Resultado (28/12/2026, 15h20 de Brasília)

**Coleta completa.** Está tudo no Drive, em `backup_mestrado/coletas_20261226`, com registro e sha256; ninguém leu os arquivos ainda.

- `demonstracoes_75.csv`: as 75. Às 9h02, com pausa de 60 segundos, vieram 14 de 19 pedidos, e a coleta parou na terceira página em branco seguida. Às 14h01, com a mesma pausa e os cinco que tinham falhado no fim da lista, vieram as 61 que faltavam, uma delas na segunda passada.
- ITR 151293 (027740, PRIO Forte) e cinco ITR de receita aprovados pelo pesquisador em 28/12 às 10h08: 142686, 109428, 131908, 22465 e 147681. Os seis vieram na primeira vez, pelo coletor do pacote.

O dia inteiro teve 6 páginas em branco em 81 pedidos do `baixar.py`; na véspera, com a pausa curta, foram 13 em 23. A pausa maior pode ter ajudado, mas o horário também mudou. Ficar com 60 segundos na próxima coleta.

## Andamento (27/12/2026, 22h53 de Brasília)

- `lista_rad.csv`: 39 de 41, no Drive em `backup_mestrado/coletas_20261226/demonstracoes`, com registro e sha256. Os outros dois, 49226 e 83103, falharam nas duas tentativas e não são mais necessários.
- `atos_4.csv`: os 4, no Drive em `backup_mestrado/coletas_20261226/atos`.
- `demonstracoes_104.csv`: 10 de 104, no Drive em `backup_mestrado/coletas_20261226/demonstracoes_ebitda`, com registro, sha256 e a lista do que falta. Duas tentativas, às 20h01 e às 22h50, pararam na terceira página em branco seguida. Dos 23 pedidos, 13 voltaram em branco, e quatro documentos que falharam na primeira vieram na segunda.
- 151293, o ITR do 2T25 da PRIO Forte (027740), aprovado pelo pesquisador em 27/12 às 22h54: a baixar com o coletor do pacote, depois da lista das 104.

**A próxima tentativa vai mais devagar e pede menos.** `demonstracoes_75.csv` tira da lista das 104 as que já vieram e as de exercícios que o release resolveu, e traz duas da Neoenergia (371430 e 415411), aprovadas pelo pesquisador em 27/12 às 23h05. Não se sabe se a página em branco é instabilidade do site ou excesso de pedidos. O `baixar.py` aceita agora a pausa entre os pedidos: `python -I baixar.py demonstracoes_75.csv demonstracoes_ebitda registro_demonstracoes_ebitda.csv 60`. Depois de uma falha, espera o dobro. As regras de parada não mudam.

**A página que veio no lugar do documento não é bloqueio.** Às 19:42 o 339337 trouxe uma página de 5.377 bytes com a palavra "challenge", e a coleta parou. O mesmo endereço trouxe o PDF depois, no navegador do pesquisador e na segunda tentativa. O 363921 trouxe uma página igual, agora guardada: é a própria página de download da CVM, em branco (título "ENET Download de Documento", sem texto), e a palavra vem do script que o Cloudflare põe em página comum. Por que o site não entregou o arquivo não se sabe.

O `baixar.py` desta pasta trata só esse caso exato como falha do site: guarda a página, espera 30 segundos e segue; três falhas seguidas param. Qualquer texto de recusa, tela de verificação, 403 ou 429 continua parando de vez. O que não vier é pedido mais uma vez, no fim, rodando o programa de novo.
