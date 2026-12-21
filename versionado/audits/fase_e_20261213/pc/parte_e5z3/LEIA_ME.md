# E5z3: condição C1 da revisão do PR 129 (head 151504d3, guarda da espécie, com o PR 130)

## O que mudou desde a E5z2

O head 151504d3 do PR 129 traz três mudanças em relação ao 468829bf da E5z2:
- **Merge da master com o PR 130 (ce1a0b5c):** o `marketdata` é idêntico ao do 907e626e, o código da _r28b.
- **Guarda na regra da espécie (38463459):** o saldo não vai para a espécie que o próprio documento não emite.
- **Documentação (151504d3).**

## Como rodou

- **Controle:** a _r28b.
- **Config:** a da _r28b, com as 25 chaves dela, entre elas `VERSOES_ENET_COM_17_3_DA_ULTIMA`. Liguei também as quatro chaves da tesouraria, o que dá 29 chaves verdadeiras. A declaração larga é a mesma da _r27.
- **Arquivos:** `scripts/v2_25_pacote_pc_e5z3.json`, `scripts/sob_trava_e5z3.py` e `scripts/tudo_e5z3.sh`.
- **Cópia:** cópia limpa da _r28b em `C:/motor_execucoes/ff3_pacote_v2_25_e5z3`, com 198 arquivos e sha256 conferido.
- **Trava e rodada:** a fila esperou a r29/r29x do FF3 e pegou a trava às 13:57:16. Depois rodou `cadeia --so-registrar --desde e02_documentos_acoes`, `conferir` e `linhas`. A queda da sessão às 16:33 UTC não interrompeu nada: os processos seguiram vivos e terminaram às 14:17 (horário do PC).

| passo | saída | tempo | pico de memória |
|---|---|---|---|
| cadeia | 0 | 1.169 s (e02 1.103 s) | 2,79 GB |
| conferir | 1 | 38 s | 4,32 GB |
| linhas | 0 | 18 s | 3,37 GB |

- **conferir:** saiu com `tudo_ok false`, com 57 tabelas iguais, 26 diferentes e 9 só no pacote. É o mesmo quadro da _r28b contra a 2.24.
  - O pico de 4,32 GB é do `ff3 conferir` do próprio pacote, que roda dentro da rodada sob a trava. O teto de 4 GB vale para as consultas, e as minhas ficaram abaixo de 2,3 GB.
- **Conferências finais:** a _r28b ficou intacta (sha256) e o e02 leu 0 arquivos fora da declaração.

## Resumo

- **A guarda faz o que se pede.** Entre as posições conferidas, só o par ON e PN da 024112 ITR 03/2026 muda: o saldo volta à espécie do documento.
  - A nota pedia que "as outras 25 trocas de espécie" seguissem iguais. As trocas são 26 posições em 13 documentos, ou seja, 13 pares ON e PN. Tirando a 024112, sobram **24 posições em 12 documentos**, e todas seguem iguais.
- **Só 2 das 3 linhas do PR 130 são iguais à _r28b:** 011312 2024-05 e 016101 2025-06.
  - A 012653 2014-03 dá 10,612 bi, contra 10,585 bi na _r28b.
  - A diferença é exatamente a troca de espécie do PR 129 no DFP 2013. As 13 colunas que mudam e os deltas são idênticos aos da E5z2 contra a _r27, com documento, emitidas e base iguais aos da _r28b. Ver a seção da _r28b.
- **Fora isso, a diferença entre a E5z2 e a E5z3 é o PR 130.**

## (a) Só a 024112 ITR 03/2026 muda entre as posições conferidas (`saidas/e5z3_comparar.txt`, `e5z3_consulta3.txt`)

**`acoes_docs_tesouraria`:** das 59.101 posições, só 2 diferem da E5z2, o par ON e PN da 024112 ITR 156794 (03/2026):

| espécie | E5z2 | E5z3 |
|---|---|---|
| ON | 0, zero_documentado, especie_do_documento_anterior | **88.679, positivo, sem conferência** |
| PN | 88.679, positivo, especie_do_documento_anterior | **0, zero_documentado, sem conferência** |

- O saldo volta à espécie do documento.
- **Comparando em todas as colunas,** difere também uma terceira linha: a 024112 PN ITR 160990 (06/2026). A tesouraria continua 0, mas o campo `tesouraria_corroborada` passa a verdadeiro, corroborado pelo zero PN do ITR 156794. É consequência da mesma volta.
- Agora há 115 posições conferidas, contra 117 na E5z2. Só a causa especie_do_documento_anterior muda, de 20 para 18; todas as outras causas têm as mesmas contagens.
- **Trocas de espécie:** a E5z2 tinha 26 posições em 13 documentos e a E5z3 tem 24 em 12. As 24 restantes são idênticas, em valor, estado e causa. Nenhuma posição entra na E5z3 sem estar na E5z2.

**Temporal:** as 59.214 linhas são as mesmas. Só as 2 da 024112 ITR 156794 diferem, a partir do corte de 2026-05, com o mesmo par ON e PN trocado de volta.

## (b) O resto não muda, salvo o que vem do PR 130 (`saidas/e5z3_consulta2.txt`)

**Tabelas:** 41 de 63 tabelas são iguais à E5z2.
- As diferenças fora da tesouraria são as do PR 130 e todas são iguais às da _r28b. São as tabelas `acoes_docs_emitidas`, `acoes_docs_emitidas_temporal`, `acoes_docs_descartados`, `acoes_docs_fre_*_so_pela_principal`, `acoes_docs_versoes_rad`, `cadeia_entradas_fre` e `reconciliacao_quantidades`, e a tabela nova `acoes_docs_fre_rad_distribuicao`.
- A `capitalizacao_documental` ganha as duas colunas do M1, `fre_rad_distribuicao_*`.

**`capitalizacao_documental`:** comparei célula a célula, nas colunas comuns, as duas diferenças.

| comparação | células | linhas |
|---|---|---|
| E5z2 → E5z3 | 269 | 19 |
| PR 130 sozinho (_r27 → _r28b) | 247 | 16 |

- **Todas as células que o PR 130 muda também mudam da E5z2 para a E5z3.**
- **As duas colunas do M1,** `fre_rad_distribuicao_*`, que ficam fora da interseção das quatro rodadas, são iguais às da _r28b nas 64.715 linhas.
- **O que muda a mais** são as 3 linhas da 024112 (2026-05 a 2026-07). Nelas a tesouraria ON volta a 0,59 ação depois do grupamento, que é o valor da _r27 e da _r28b. As colunas que mudam são circ, me e q da ON.
- **Nas 16 linhas do PR 130,** a E5z3 é igual à _r28b em todas as colunas, menos a 012653 de 2014-02 e 2014-03. Lá a diferença é a troca de espécie do PR 129 (o DFP 2013 passa para PN), que já aparecia na E5z2.
- **Nas 231 linhas que o PR 129 mudava sobre a _r27:** a E5z3 muda 228 sobre a _r28b. As 3 que saem são as da 024112. Nenhuma linha entra.
- **Nas 117 posições:** as outras 115 não mudam.

## Contra a _r28b: as 3 linhas do PR 130 (`saidas/tres_linhas_pr130.csv`)

| linha | _r27 | _r28b | E5z2 | E5z3 |
|---|---|---|---|---|
| 011312 2024-05 | 374,89 mi (doc 136742) | 374,89 mi (doc 138401) | 374,89 mi (doc 136742) | **374,89 mi (doc 138401), igual à _r28b** |
| 016101 2025-06 | 121,1 mi (doc 148981) | 140,6 mi (doc 149426) | 121,1 mi (doc 148981) | **140,6 mi (doc 149426), igual à _r28b** |
| 012653 2014-03 | 10,939 bi, tes ON 166,7 mi | 10,585 bi, tes ON 166,7 mi | 10,966 bi, tes PN 153,1 mi | **10,612 bi, tes PN 153,1 mi** |

**Sobre a 012653 2014-03:**
- O documento é o mesmo nas quatro rodadas (34988).
- O valor da E5z3 soma as duas mudanças:
  - a chave ENET do PR 130, que faz 10,939 → 10,585 bi, como na _r28b;
  - a espécie do PR 129, a mesma +0,25% da E5z2 sobre a _r27.
- **Os deltas exatos são idênticos** nas 13 colunas, em 2014-02 e em 2014-03. As colunas são circ, q, me e tes de ON e PN, mais me_documental e me_reconstruida.
  - 2014-03: me_documental +26.826.000 na E5z3 contra a _r28b, e o mesmo na E5z2 contra a _r27.
  - 2014-02: +28.164.420.
- **Documento, emitidas e base são iguais aos da _r28b** (`doc_*`, `emitidas_*` e `base_documento_*`).

## Arquivos

- **`scripts/`:**
  - config, declaração, scripts da rodada e `rodar.sh`;
  - consultas, que rodaram só por `conferir`, com até 2,3 GB:
    - `e5z3_comparar.py`
    - `e5z3_consulta2.py`
    - `e5z3_consulta3.py`, com tesouraria em todas as colunas, M1 contra a _r28b e deltas exatos da 012653
- **`saidas/`:**
  - `e5z3_comparar.txt`
  - `e5z3_consulta2.txt`
  - `e5z3_consulta3.txt`
  - `linhas_e5z2_vs_e5z3.csv`
  - `tres_linhas_pr130.csv`
- **`logs/`:** os logs da rodada e `tempo_memoria.json`.

**Pastas novas no PC, nada apagado:**
- worktree `ff3_fonte_20261213/repo_e5z3_1515`;
- pacote `ff3_pacote_v2_25_e5z3`;
- logs em `fase_e_20261214/e5z3`.
