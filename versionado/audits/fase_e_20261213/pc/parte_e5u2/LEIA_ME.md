# E5u2: pasta declarada das 10 DFP para o PR 126 (`documentos_extra`)

PR 126 do repositório público: head `8f055271`. A config da 2.25 lê as 10 DFP da E5u por uma pasta declarada, a chave `documentos_extra` = `C:/motor_execucoes/ff3_documentos_extra_20261220`.

## O que fiz

1. Criei `C:/motor_execucoes/ff3_documentos_extra_20261220/docs/`. Copiei para lá (sem mover) os 10 zips de `C:/motor_execucoes/dfp_rad_e5t_20261220`, com os nomes da E5u (`pc/parte_e5u/saidas/sha_dfp_na_copia.txt`). A pasta de origem continua igual. Total: 63,6 MB.
2. Conferi sha256 e bytes das 10 cópias contra as linhas de `config/ff3/insumos_v2_25.csv` do PR: 10/10 iguais (`saidas/sha_bytes_docs.txt`). Também batem com o `sha_dfp_na_copia.txt` da E5u.
3. Rodei só a etapa `insumos`, sem cadeia, no código do PR: worktree destacado em `8f0552718b83…`, em `C:/motor_execucoes/ff3_fonte_20261213/repo_e5u2_8f05`.
   - A config é a do PR (`scripts/v2_25_pacote_e5u2.json`), com uma mudança: `saida` = `C:/motor_execucoes/ff3_pacote_v2_25_e5u2`. A etapa grava `<saída>/insumos/conferencia.csv`, e a saída original do PR é a pasta da rodada oficial `ff3_pacote_v2_25`, que eu não quis sobrescrever.
   - `insumos_declarados` aponta para o csv do próprio worktree.

## Resultado

`saidas/resumo.json`:

| declarados | ok | falta | sha256 diferente | aprovado |
|---|---|---|---|---|
| 18.952 | 18.952 | 0 | 0 | **true** |

- As 10 DFP aparecem como `ok`, com o sha esperado igual ao lido (`saidas/conferencia_10_dfp.csv`).
- A única linha sem sha esperado é a pasta `C:/motor_execucoes/fre_versoes_rad_20261207/`, situação `ok`. É uma linha de pasta: o e02 confere essa coleta pelo `conferencia_coleta.json`.

| sha256 | bytes | arquivo |
|---|---|---|
| `ac18c9205a8a04c8c1636757687f235af9107eca815fc494cb2ed2753df2a302` | 6367218 | CVM006173_2014-03-31_DFP_35957.zip |
| `f55e24ed6b10351901db3d5029f57c338e473ce8104b44116933ee569d95d076` | 8979463 | CVM011312_2014-02-19_DFP_34636.zip |
| `3605794d43cf1bebaad60dac083c8980f95b2300f3f78996784ea04659748731` | 7320725 | CVM014460_2013-03-21_DFP_25161.zip |
| `17c3fd2d27b78e9faa4f49b56b50e5774372bb82729034652bc5c74fb8a86a0a` | 6074792 | CVM020265_2011-03-29_DFP_5891.zip |
| `e4cfe7610a13cda8b8b7de8195b6b9090b0969b8ebf99b711cf6cb8f13067519` | 6191140 | CVM020842_2016-03-09_DFP_53954.zip |
| `ea4767676cfb4e55f0b976135b8207fbbe01ac33b5fd6f3505e477ea48e4e9fe` | 5728787 | CVM020931_2011-03-21_DFP_5365.zip |
| `b4aad979c3d0ea22df78b23b5c73d20d93e2cb152e9d8466a7442f3d995d6c23` | 5693168 | CVM020931_2011-04-29_DFP_6769.zip |
| `25311065b6171c831526c33f1b91ea70bd57b63b3b570b22e26ec1f996658e9c` | 6067933 | CVM020931_2011-05-30_DFP_8800.zip |
| `f94545829d6cf529ce672059c779a68569e859dfad8128e5ed44756b2a907e6d` | 5592787 | CVM021393_2011-05-27_DFP_8617.zip |
| `92b8036f2dba6cf2de853840e2e0f5138e3384bf4d629335793b9c68b6c6a818` | 5590774 | CVM021393_2011-06-13_DFP_9688.zip |

## O que ficou no PC

Não apaguei nada.

| pasta | tamanho |
|---|---|
| `C:/motor_execucoes/ff3_documentos_extra_20261220/docs` | 63,6 MB, a pasta que o PR declara |
| `C:/motor_execucoes/ff3_pacote_v2_25_e5u2/insumos` | só a conferência |
| `C:/motor_execucoes/ff3_fonte_20261213/repo_e5u2_8f05` | worktree |

Log em `C:/motor_execucoes/fase_e_20261214/e5u2/insumos.log`.
