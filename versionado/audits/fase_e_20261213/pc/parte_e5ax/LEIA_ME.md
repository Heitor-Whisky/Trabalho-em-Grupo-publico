# E5ax: rodada final do PR 147 (head 7db0bdce, regra só na triagem final)

## Como foi feita

**Código.** O head 7db0bdce sucede o 55138dd5 da E5aw. Em `marketdata/ff3`, só o `e02_documentos_acoes.py` muda: a regra do balanço antigo vale só na triagem final, e a tabela `acoes_docs_livrados_triagem` perde a coluna `passada`. O worktree é `C:/motor_execucoes/wt_e5ax`. A configuração (`scripts/v2_25_pacote_pc_e5ax.json`) é a da E5aw, com outra pasta de saída.

**Rodada.** Fiz uma cópia nova da _r52 em `ff3_pacote_v2_25_e5ax` e rodei a cadeia `--desde e02_documentos_acoes`, depois `conferir` e `linhas`, com a trava e o PC na tomada.
- A trava foi tomada às 19:32:51.
- A cadeia terminou com saída 0 em 2.708 s.
- O `conferir` sai com 1, com o mesmo resumo da E5aw (51 tabelas iguais, 32 diferentes, 11 só no pacote), porque compara com a 2.24.
- O `linhas` sai com 0.
- Os detalhes estão em `logs/sob_trava.log` e `logs/tempos.json`.

**Comparação.** Usei `scripts/e5ax_comparar.py` e `scripts/e5ax_registro.py`, sob `python -m marketdata conferir`, contra a _r52 e contra a _e5aw. Os logs são `logs/log_e5ax_*_{r52,e5aw}.txt`, e as diferenças linha a linha estão em `saidas/contra_r52/` e `saidas/contra_e5aw/`.

## Contra a _r52

Das 92 tabelas, 88 são iguais. Diferem só 4: `acoes_docs_emitidas`, `acoes_docs_emitidas_temporal`, `capitalizacao_documental` e `reconciliacao_quantidades`.
- A única tabela que só existe num dos lados é a nova `acoes_docs_livrados_triagem`. Contra a _e5aw, nenhuma tabela está só num lado.
- Nenhum arquivo grande (acima de 20 MB) aparece como de bytes diferentes nas duas comparações: todos têm o mesmo sha256.

- **Quantidade impossível e FRE desmentido:** iguais aos da _r52 (44 e 424 linhas); a `fre_desmentido_so_pela_principal` também é igual.
- **011215:** não aparece em nenhuma diferença. Nenhum documento nem estado dela muda.
- **Livrados:** só os 6 da triagem final, os mesmos da E5aw, listados por script: 016705 ITR 130588, 025160 ITR 159285, 025720 ITR 143987, 027057 ITR 141447, 027626 FRE 145130 e 080152 ITR 115867. Os 6 vão para leitura.
- **Diferenças por companhia:** as das tabelas de documentos são só dessas 6 companhias. A `reconciliacao_quantidades` difere só na 016705 e na 027057 (81.131 → 81.132 linhas).
- **Linhas da capitalização:** as mesmas 6 da E5aw, todas mensais, nenhuma de formação.
  - 016705, 10 e 11/2023: mesmo valor.
  - 027626, 02/2025: NA passa a 274.643.804,69 (série 274.642.414,69).
  - 080152, de 05 a 07/2022: NA antes e depois.
- **NA:** nenhuma nova; some 1 (027626 02/2025).
- **Alertas:** 886 → 886 mensais e 82 → 82 de formação.

## Contra a _e5aw

- **Capitalização:** igual célula a célula (0 linhas mudam). NA e alertas iguais.
- **Tabelas de documentos:** diferem só na 011215 e voltam ao que eram na _r52. Isso vale para emitidas, estados, FRE desmentido (423 → 424), `so_pela_principal`, quantidade impossível (52 → 44) e reconciliação.
- **Livrados (`acoes_docs_livrados_triagem`, 199 → 46 linhas):** a _e5aw tinha 46 linhas da passada final e 153 da primeira.
  - As 46 da final são idênticas às 46 da _e5ax, nas colunas comuns.
  - Pelo diff das colunas comuns, ficam só na _e5aw 109 linhas, todas de documentos livrados só na primeira passada: 011215 FRE 105171, 016306 ITR 141256, 020648 FRE 115478, 025399 FRE 146843, 027650 FRE 156248, e 080152 FRE 116436 e 148438.
  - As outras 44 linhas da primeira passada coincidem com linhas da final quando a coluna `passada` sai.
  - As contagens estão em `scripts/e5ax_contagens.py` e `logs/log_e5ax_contagens.txt`.

## Resultado

Tudo saiu como esperado, contra as duas referências. Esta parte só leu tabelas dos pacotes. A conferência de nomes e CPF de pessoas físicas, pelo script da E5au, deu 0 achados (`logs/log_e5ax_conferir_pf.txt`).

Não apaguei nada:
- o worktree `wt_e5ax`;
- o pacote `ff3_pacote_v2_25_e5ax`;
- a cópia incompleta `ff3_pacote_v2_25_e5aw_incompleta_1823`, que continua no PC. Apagá-la depende do OK escrito do Heitor.
