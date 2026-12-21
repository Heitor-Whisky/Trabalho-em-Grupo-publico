# E5y: prova do PR 127 (ANTECIPADO_PELA_QUANTIDADE). Bloqueada no e02 por um defeito do PR 126.

PR 127 do repositório público: head `c6a5e6a1`. Worktree destacado em `C:/motor_execucoes/ff3_fonte_20261213/repo_e5y_c6a5`. As configs são a da 2.25 do PR, com `saida` própria, `insumos_declarados` no worktree e `ANTECIPADO_PELA_QUANTIDADE` true (ligada) ou false (controle): `scripts/v2_25_pacote_pc_e5y_*.json`. A base é uma cópia da `_e5w` (193 arquivos conferidos), rodada com `--desde e02`.

## 1ª tentativa: o e02 parou em 4 s

`saidas/primeira_tentativa_erro.txt`:
- O `conferencia_coleta.json` não existe na pasta da lista no OneDrive (`fontes/recuperacoes_v225/rad_versoes`).
- A config do PR não tem a chave `rad_conferencia`. A E5u usava `versionado/insumos/ff3/rad_conferencia`, que existe no checkout.
- Acrescentei essa chave às duas configs.

## 2ª tentativa: o e02 do controle quebrou depois de 1.404 s

`saidas/e02_erro_controle.log`:

```
e02_documentos_acoes.py, linha 711, itr_dfp_arquivados:
    "arquivo": str(p.relative_to(_F))
ValueError: '...\ff3_documentos_extra_20261220\docs\CVM006173_2014-03-31_DFP_35957.zip' is not in the subpath of '...\ff3_v2_25\fontes'
```

- O PR 126 acrescentou os zips de `documentos_extra` à lista do `itr_dfp_arquivados` (linha 673).
- Mas o registro do arquivo continua fazendo `p.relative_to(_F)`, com `_F` = a pasta `fontes`. Um zip fora dela quebra o e02.
- A etapa `insumos` passa (E5u2), mas a cadeia não. Nenhuma rodada com `documentos_extra` pode passar do e02 no código de `c86dbab1` ou `c6a5e6a1`.
- A ligada não chegou a rodar: o script para na primeira falha.
- Correção mínima sugerida, que não apliquei: na linha 711, usar o caminho relativo a `_F` quando o arquivo está dentro dela, e o caminho absoluto em posix quando não está.
- Não mudei o código do PR.

## Estado

- `_e5w` intacta: sha conferido depois.
- Nas cópias `ff3_pacote_v2_25_e5y` e `ff3_pacote_v2_25_e5y_controle`, só foram reescritos aberturas, insumos e logs. Os `dados` vêm da `_e5w`, e o e02 não gravou nada.
- Não apaguei nada. Volto a rodar quando o PR tiver a correção (head novo).
