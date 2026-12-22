# E5ah: provas para corrigir (só leitura) — PARCIAL

Escopo: o do pedido de 22/12, reduzido às 03:46. Os FRE de 2011 da 021636 e os casos 007870 e 008672 passaram para a FF3 (regra geral do 17.1).

Já pronto:

- **Item 2.** `saidas/pares_ledger_especie.csv` tem 23 pares de eventos na mesma companhia e espécie (UNT conta como PN, como em `e01_eventos.py:143`), com data ex a até 10 dias e razão igual a 1%.
  - `saidas/pares_linhas_que_aplicam.csv` lista as 81 linhas da capitalização documental (só `emitidas_PN`) que projetam através de um desses pares.
  - Em 23 delas a razão entra ao quadrado, sempre com `evento_classe_sem_divisao_PN`:
    - 021636 PN×UNT, de 2018-11 a 2020-05, 20 linhas;
    - 021490 PN×UNT, 2016-04;
    - 012696 PNA×PNB, 2020-07;
    - 014320 PNA×PNB, 2010-09.
  - O mecanismo está em `motor_quantidades.projetar`: o ramo `else` aplica a razão a todas as classes quando a classe do evento não está no estado, e o segundo evento do par aplica de novo.
  - O evento UNT da 021636 vem de `fontes/recuperacoes_v25/aplicar/eventos_curados_v25.csv` (linha 96, CURADO). O evento PN vem do quadro 17.3 do FRE, com data ex estimada pelo salto de preço.
- **Scripts:** `scripts/` (rodar por `rodar.sh`, que usa `python -m marketdata conferir`).

Falta: `descartes_proposta.csv` e os itens 3 a 5. O script `e5ah_descartes.py` está escrito e espera a vez da trava, que está com a FF3.
