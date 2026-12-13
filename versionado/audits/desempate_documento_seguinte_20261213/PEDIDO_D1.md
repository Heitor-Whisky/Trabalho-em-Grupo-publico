# Pedido D1 ao PC: prova do desempate pelo documento seguinte contra o m1b (13/12/2026, revisto depois da revisão do PR 91)

Tópico "Programar o desempate pelo documento seguinte". Só leitura, uma conferência leve. Não rodar durante rodada pesada nem junto de outra conferência.

**Código:** branch `claude/project-thread-ey62gg` do repositório público (PR 91), no último commit. Num worktree próprio em `C:/motor_execucoes` (por exemplo `wt_desempate`), sem tocar no worktree da fase E.

**Entradas** (as mesmas da M1 estendida, conferência E2):
- trilha: `C:/motor_execucoes/vivo_rodada5` (tabelas de contas em `insumos/`);
- extração: `C:/motor_execucoes/fase_e_20261213` (`m1_conflito_restated.parquet`, de `extrair_celulas.py`);
- m1b: `m1b_desempate_celulas.csv` (o grande, em `C:/motor_execucoes/fase_e_20261213`, ou o versionado em `versionado/audits/fase_e_20261213/pc/parte_e2` do branch `claude/fase-e-medicoes-20261213`);
- documentos: os padrões de `marketdata/live/update.py` (DOCUMENTS e DOCUMENTS_RESTATED). Se a rodada5 usou outra lista, passe-a como 5º e 6º argumentos.

**Comando** (do worktree):

    python -m marketdata conferir --esperar --teto 4 versionado/audits/desempate_documento_seguinte_20261213/prova_m1b.py C:/motor_execucoes/vivo_rodada5 C:/motor_execucoes/fase_e_20261213 <m1b_desempate_celulas.csv> versionado/audits/desempate_documento_seguinte_20261213/pc/parte_d1

**O que se espera:**
- a trava monta sem erro e diz quantas linhas, listas e documentos tem (tamanho do pedaço que vai ao contrato reapresentado);
- `prova_m1b_resumo.json`: `soma_regra` abaixo de 505 (`soma_m1b`) pelas correções da revisão: `outra_perna_sem_confirmacao` (A2, a revisão contou 32), vereditos `same_document_*` onde o m1b deu soma (A3, testemunha que é outra versão de um documento; até 90), e `soma_com_outra_causa_dura` (M1);
- `prova_m1b_divergencias.csv`: para cada divergência fora dessas três, a causa;
- `prova_q1_metodo.csv` e o bloco `q1` do resumo (questão de método para o Heitor): de que documento vêm o anual e o acumulado do ano anterior nas células que vão para a soma, e se a linha original do período bate com a testemunha.

**Saída:** `versionado/audits/desempate_documento_seguinte_20261213/pc/parte_d1` (CSV acima de 5 MB fica em `C:/motor_execucoes/desempate_20261213`), com um `LEIA_ME.md` curto (pico de memória, tempo, números). Commit num branch novo `claude/desempate-prova-20261213` do público e push; não mexer no branch do PR.
