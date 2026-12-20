# E5r: conversões curadas versionadas na FF3 2.25 (PR 118)

Código do PR 118 (`35632c6d`), cadeia 2.25 sobre uma cópia da r3 (`ff3_pacote_v2_25_e5r`). A configuração é a da r3 mais a chave `conversoes_curadas`. A regra `TESOURARIA_POSICAO_MAIS_RECENTE`, que a configuração do PR traz ligada, ficou desligada, como na r3: assim a regra não entra na diferença.

Das etapas, só o `e04_capitalizacao` lê o arquivo, e ele é o último da cadeia. A rodada começou nele.

## Resultado

Das 84 tabelas, 82 são iguais. Mudam `capitalizacao_documental` (23 linhas) e `reconciliacao_quantidades` (6 linhas). Nenhuma linha ficou sem atribuição a uma das três conversões.

| companhia | conversão | linhas com mudança de valor | variação |
|---|---|---|---|
| 017892 | PN->ON, comprovada em 16/08/2016 | 12 meses (08/2016 a 07/2017) e o dezembro de 2016 | -0,74% |
| 014826 | PN->ON, 29/02/2020 | 03/2020 | NA na r3, agora com valor |
| 014826 | a mesma | 04/2020 | -0,09% |
| 002429 | PN->ON, 12/12/2020 | 12/2020 e 01/2021 | NA na r3, agora com valor |

São 17 linhas com mudança de valor: 14 trocam de valor e 3 deixam de ser NA.

As outras 6 linhas são os meses anteriores à conversão (002429 10 e 11/2020; 014826 02/2020; 017892 05 a 07/2016). Nelas muda só a etiqueta `recon_seguinte`, porque a passagem para o documento seguinte deixou de constar como divergência.

**Mecanismo.** A última posição de tesouraria é anterior à conversão. As ações emitidas já eram contadas como ON, mas as PN em tesouraria não passavam para a ON. Agora passam 1 para 1: nas 17 linhas a tesouraria ON sobe exatamente a quantidade de PN em tesouraria, e as emitidas ON não mudam.

**Documento posterior.** O FRE com posição de 31/12/2016 (017892, documento 66000) e a DFP de 31/12/2020 (002429, documento 100486) publicam a mesma tesouraria ON que a conversão calcula: 6.138.745 e 2.376.000. Em 014826 o ITR de 31/03/2020 (documento 93073) traz 239.000, contra 233.000 calculados.

**Ligação com o arquivo.** A rodada leu o `conversoes_curadas.csv` do PR (sha256 `58775b29…`, igual ao do commit). Na lista de arquivos abertos pelo e04, a única troca em relação à r3 é a desse arquivo. Nas 6 linhas de `reconciliacao_quantidades`, a PN passa de `extincao_nao_projetada`, sem conversão, para `concordancia_em_zero`, com 1 conversão.

**Arquivos do pacote.** Dos 188, 179 são idênticos byte a byte. Os 9 diferentes são as duas tabelas e os registros da própria execução: três de `aberturas/e04_capitalizacao`, `insumos/resumo.json`, `manifest.json` e dois logs.

**Controle.** A r3 rodou com um código anterior (`36764d6e`), e o e04 mudou entre os dois. `scripts/controle.sh` roda o código do PR sem a chave, para separar o efeito do código do efeito do arquivo. As 84 tabelas saem iguais às da r3, e as duas do e04 são idênticas byte a byte. Toda a diferença vem do arquivo de conversões. Levou 34 s, pico de 1,96 GB.

## Contra a simulação da E5o

A simulação previa 13 meses. Os 13 saíram com a mesma quantidade em tesouraria, e as variações contra a E5o são as previstas (-0,92%, -0,09% e -0,74%).

- **Por que há 3 meses a mais (017892, 05 a 07/2017):** a simulação partiu da E5o, que usa a posição mais recente. Nesses meses ela já usava a posição de 31/12/2016, posterior à conversão. A r3 ainda usa a de 31/12/2015. Com a conversão, as duas dão o mesmo valor.
- **O dezembro de 2016** é a linha de formação do mesmo mês; a simulação listou só linhas mensais.
- **-0,92% não aparece contra a r3**, porque nela os dois meses do 002429 eram NA.

## O que não foi medido

A rodada com `TESOURARIA_POSICAO_MAIS_RECENTE` ligada, que é a configuração do PR. Para ela só há a simulação da E5o. Também não foram medidos fatores e carteiras, que não fazem parte desta cadeia.

## Execução

- Cadeia: 34 s, pico de 1,49 GB, sob a trava pesada. Saída 0.
- Comparação: pelo `conferir`, pico de 2,25 GB (teto 4 GB).
- A cópia conferiu com a r3 antes da rodada, e a r3 ficou intacta depois (188 de 188 arquivos pelo sha256).
- Nada foi apagado. Ficam os pacotes `ff3_pacote_v2_25_e5r` e `ff3_pacote_v2_25_e5r_controle` e o código em `ff3_fonte_20261213/repo_e5r_3563`.

## Arquivos

- `saidas/linhas_que_mudam.csv`: as 23 linhas, com valor antes e depois, variação, conversão e tipo (`valor` ou só etiqueta).
- `saidas/linhas_sem_atribuicao.csv`: vazio, só o cabeçalho.
- `saidas/reconciliacao_quantidades_muda.csv`, `tabelas_comparadas.csv`, `evidencia_tesouraria.csv`, `comparacao.txt`, `tempo_memoria.json`.
- `scripts/`: rodada (`tudo.sh`, `sob_trava_e5r.py`, configuração) e comparação (`e5r_comparar.py`, `e5r_evidencia.py`, `rodar.sh`).
