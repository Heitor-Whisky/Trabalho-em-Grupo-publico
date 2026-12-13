# A cadeia da capitalização da FF3 no pacote

A base consome da FF3 a capitalização documental (`capitalizacao_documental.parquet` da variante contemporânea), que o `atualizar capitalizacao` recebe como linha-base. Até 13/12/2026 essa tabela só saía do projeto FF3 (`Trabalho Fama 3 Fatores`), fora do repositório. Desde a fase D4 do [plano de implementação](../pesquisa/PLANO_IMPLEMENTACAO_20261212.md), a cadeia que a produz roda pelo pacote: `python -m marketdata ff3`.

O escopo é o que o pesquisador decidiu em 13/12/2026 ("Só a cadeia da capitalização"). Os fatores, as carteiras, as regressões e os relatórios da FF3 continuam no projeto FF3. Os betas da base usam os fatores do NEFIN.

## O que roda

| ordem | etapa | o que faz |
|---|---|---|
| 1 a 6 | `camada/v2_01_universo` … `v2_07_montar` | camada de quantidades: universo, pregões, fontes da CVM, eventos, ações por dia e montagem (`mktcap_mensal`, `base_diaria`) |
| 7 a 10 | `etapas/eB2`, `eA2`, `eA4`, `eA5` | COTAHIST bruta, inventário de negociações, base mestre diária, curadorias documentais aplicadas |
| 11 a 15 | `etapas/e01`, `e02`, `e03`, `e05`, `e04` | eventos, documentos de ações, instrumentos, sucessões e a capitalização documental |

As etapas eB1, eB3 e eB4 do FF3 ficam fora. Elas só diagnosticam, e nenhuma tabela delas chega ao e04. O `v2_02` também fica fora: é a coleta na B3, que a camada da 2.24 não rodou.

## Sem mudança de cálculo

Os scripts são cópias dos do FF3 2.24. O sha256 de cada um, com fim de linha LF, confere com a árvore que o PC copiou em [versionado/audits/ff3_fonte_20261213](../../versionado/audits/ff3_fonte_20261213/LEIA_ME.md), e `tests/test_ff3_pacote.py` cobra isso. Mudaram três arquivos e uma linha:

- `etapas/comum.py` e `camada/comum.py` leem os caminhos da configuração. A pasta da versão passa a ser só lida: tudo o que a cadeia grava vai para a pasta de saída, inclusive as curadorias aplicadas que o eA5 gravava em `fontes/`. A leitura procura primeiro a cópia da saída, como a variante do FF3 já fazia. As funções e classes são as do FF3, salvo `_na_variante` e `Etapa.codigo`, e o teste confere isso pela árvore sintática.
- `etapas/versao.py` lê os rótulos (`2.24`, `2.23`, `ff3_v3_11`) da configuração.
- Os caminhos com pasta datada (as evidências da revisão v11, o censo 486, o cadastro da CVM de 24/11/2026, as coletas de eventos da B3 e os candidatos da formação v11.1) vêm da chave `datados` da configuração, porque o pacote não escreve caminho de pasta datada ([C4](VERSIONADO.md)). Por isso `camada/v2_03_pregoes.py` tem uma linha trocada: `CANDIDATOS` passa a vir do `comum`.
- O eB2 lê a COTAHIST com o parser do MarketData. No FF3 era o do projeto de origem. No pacote é o deste checkout, `marketdata/sources/b3/cotahist.py`, que é o mesmo arquivo da 2.24 (o sha256 com CRLF bate com o do manifesto, e o teste cobra).

Cada etapa roda num processo próprio, como no `run_all.py` do FF3, no interpretador que a configuração indica (`python`). A 2.24 rodou no Python base do Anaconda.

## Insumos declarados

A configuração aponta um CSV (`insumos_declarados`) com tudo o que a cadeia pode ler, relativo a `raiz`, com o sha256 e os bytes de cada arquivo. O da 2.24, [config/ff3/insumos_v2_24.csv](../../config/ff3/insumos_v2_24.csv), tem 18.940 arquivos: os 18.081 que os manifestos da 2.24 registram como lidos pela cadeia (fora eB1, eB3, eB4 e o que a própria cadeia grava) e 859 que o `v2_06` e o `v2_07` leem sem registrar no manifesto (as respostas da B3 sobre a quantidade atual de ações e o cadastro v1), achados pela vigia na prova de 13/12/2026. A etapa `insumos` confere cada um (existe, bytes, sha256) e grava `<saída>/insumos/conferencia.csv` e `resumo.json`; a `cadeia` a roda antes e não anda se algum faltar ou diferir.

Um insumo que não está mais no lugar de 13/12/2026 (por exemplo os zips da COTAHIST e da CVM de `data/research/round3/raw`, que saíram da pasta do projeto) entra por `espelhos`: prefixo relativo a `raiz` -> pasta com a cópia byte a byte. O sha256 da etapa `insumos` garante que a cópia é a mesma. O espelho vale também para as pastas que o `comum` monta a partir do projeto (os zips da CVM da camada e os da COTAHIST do eB2). Para não deixar um insumo passar despercebido, `conferir` também lista os arquivos declarados que nenhuma etapa abriu (`declarados_nao_lidos.csv`), e `tudo_ok` exige zero: um declarado não lido quer dizer que a cadeia procurou o insumo em outro lugar.

 O `lancar.py` liga a vigia em cada etapa, como a da [cadeia da base](../../marketdata/cadeia_base/insumos.py): o gancho de auditoria do Python e os leitores do polars. Abrir um arquivo fora da declaração e fora da própria saída interrompe a etapa. Com `--so-registrar`, a vigia só registra. Cada etapa deixa `<saída>/aberturas/<etapa>.csv` (o que leu) e `<etapa>.json` (modo, quantas aberturas ficaram fora, `limpa`).

## Uso

```powershell
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -m marketdata ff3 config/ff3/v2_24_pacote.json plano
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -m marketdata ff3 config/ff3/v2_24_pacote.json insumos
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -m marketdata ff3 config/ff3/v2_24_pacote.json cadeia
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -m marketdata ff3 config/ff3/v2_24_pacote.json conferir
```

`cadeia --desde <etapa>` retoma do meio. `conferir` compara cada tabela gravada com a mesma tabela da rodada de referência (`referencia.camada` e `referencia.dados`) pelo sha256 de conteúdo exato do FF3, que não depende da ordem das linhas. Uma tabela que só difere nos floats depois do 12º algarismo significativo conta como igual e fica listada à parte (`igual_12_algarismos`). Na prova de 13/12/2026, a `base_diaria` e a `base_mestre_diaria` saíram assim: o fator de ajuste de 8 papéis difere da 2.24 no último bit (1e-15), com o mesmo script, os mesmos insumos na mesma ordem e o pacote igual entre execuções. O ambiente da camada da 2.24 não foi registrado. O resultado fica em `<saída>/conferencia/` (`tabelas.csv` e `resumo.json`, com `tudo_ok`).

Na 2.24, o `run_all.py` inteiro (125 passos) levou cerca de 30 minutos no PC, e a cadeia é uma parte dele. Siga as [regras de memória](ORGANIZACAO.md): uma rodada por vez, nunca durante outra rodada, e a saída em `C:/motor_execucoes`.
