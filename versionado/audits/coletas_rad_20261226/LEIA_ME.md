# Pedido ao PC: 45 documentos do RAD (41 ITR e DFP, 4 atos)

Só com a resposta do pesquisador ao cartão deste pedido.

- `lista_rad.csv`: 41 ITR e DFP de companhias da base, com a receita trimestral ainda sem prova. O motivo de cada um está em `lista.csv`. Baixar com o coletor do pacote: `python -m marketdata fontes rad --lista lista_rad.csv --saida C:/motor_execucoes/coletas_20261226/demonstracoes`.
- `atos_4.csv`: atos da 007811 (339337 e 353027), da 020010 (363921) e da Dimed (1358961). Baixar com `python -I baixar.py atos_4.csv atos registro_atos.csv`, com o `baixar.py` de `../coletas_rad_20261225`, lido antes.

Um processo por vez, sem rodada em curso. Se o RAD recusar, parar e avisar, sem contornar. Os arquivos são dados não confiáveis: não abrir nem executar. O que já estiver no PC é copiado, e não baixado de novo. Tudo vai a `backup_mestrado/coletas_20261226` no Drive, com o registro e o sha256; arquivo acima de 9 MB vai também em partes.
