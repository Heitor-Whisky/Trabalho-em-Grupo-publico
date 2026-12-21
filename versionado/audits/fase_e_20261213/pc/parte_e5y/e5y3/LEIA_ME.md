# E5y3: PR 127 no head eb78f589 (variante D)

O head eb78f589 implementa a variante D. Ao procurar o anterior, a busca para, sem marcar, no primeiro documento mais recente que já tem a mesma quantidade (a 1%).

## Como rodou

- **Só a ligada**, numa posse da trava, a partir de cópia limpa da `_e5w`: 193 arquivos, sha256 conferido antes e depois.
- **Controle:** reutilizei o `_e5y2_controle` (head 238dcc85). A diferença entre 238dcc85 e eb78f589 no `e02_documentos_acoes.py` é um só trecho, na linha 1335. Ele fica dentro do `if _cm_b2.ANTECIPADO_PELA_QUANTIDADE and base == "sem_evento_no_intervalo"` da linha 1322; com a chave desligada, o código é o mesmo. A config da ligada só muda em descrição, saída e insumos em relação à do PR.
- **Execução da cadeia:** rc 0, 2.675 s, pico de 2,96 GB. Na E5y2 foram 1.006 s; a diferença é de tempo de parede, e o pico é o mesmo. Nenhuma leitura fora da declaração. `_e5w` intacta.
- **Scripts:** `../scripts/sob_trava_e5y3.py`, `rodar3.sh`, `tudo_e5y3.sh` e `v2_25_pacote_pc_e5y3_ligada.json`; a comparação é a mesma `e5y_comparar.py` / `e5y_revisao.py`.
- **Saídas:** em `saidas/`.

## Resultado: o esperado, sem desvio

- **Tabela de documentos:** 1 documento marcado, o 025399 FRE 141742. Muda também o ITR 142510 do 025399, que passa de pré a pós; a tesouraria dele segue as emitidas.
- **Tabela temporal:** 2 marcados, o 025399 FRE 141742 e o 016101 FRE 149426 (corte de 30/06 a 31/08/2025).
- **000094, 021091 e 021490:** nenhum documento marcado, e nenhuma linha muda contra o controle. A tesouraria do ITR 121172 do 021091 também fica como no controle.
- **Linhas que mudam:** 7, em 2 companhias, todas certas. Os valores são os mesmos da E5y2.

| companhia | linha | controle | ligada |
|---|---|---|---|
| 025399 | 2024-09 | 10,4 mi | 260,5 mi |
| 025399 | 2024-11 a 2025-02 | | −0,60% em cada linha |
| 016101 | 2025-06 | 7,0 mi | 140,6 mi |
| 016101 | 2025-07 | 5,1 mi | 102,7 mi |

- **Tabelas:** das 90 comparadas, 16 diferem. Dez só pela ordem das linhas; as 6 que mudam de conteúdo são emitidas, emitidas temporal, tesouraria, tesouraria temporal, capitalização e reconciliação.
- **Falsos positivos:** 0. A simulação da variante D sobre o controle (E5y2) previa exatamente estes 2 documentos.

## Conferência extra: E5y3 contra a ligada da E5y2

Passei a ligada da E5y2 como "controle" no `e5y_comparar` (saída em `x_e5y2/`).

- **Mudam 13 linhas em valor, todas de 000094, 021091 e 021490.** São as 13 linhas falsas da E5y2, e cada uma volta ao valor do controle.
  - 000094: 2013-12 dezembro, 2014-03 e 2014-04.
  - 021091: 2022-10 a 2023-02, incluindo a tesouraria do ITR 121172.
  - 021490: 2024-01 a 03 e 2025-02 e 03.
- **025399 e 016101 não mudam.** As 11 linhas da tabela temporal estão nessas 3 companhias.
- **Tempo:** o e02 levou 2.441 s, contra 924 s na E5y2 (`rodar.log`). As outras etapas levaram o mesmo tempo. Não investiguei a causa: o `break` novo só tira trabalho, e o pico de memória ficou igual.
