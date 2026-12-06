# Trilhas v14.1 a v16.2 movidas para o Google Drive (06/12/2026)

O pesquisador decidiu por escrito, no chat do projeto em 06/12/2026 às 13:47 UTC, mover para o Google Drive as trilhas de releases antigos. O motivo era liberar disco para a rodada4. As pastas são:

`data/audits/v14_1_20261019`, `v15_20261024`, `v15_1_20261026`, `v16_20261028`, `v16_1_20261029` e `v16_2_20261030`.

## Para onde foram

A cópia completa das seis pastas está no Google Drive do pesquisador, em `Meu Drive/Trabalho-em-Grupo/arquivo_audits_20261206/<pasta>`. Ela inclui também os arquivos que ficaram no disco.

- Totais: 3.261 arquivos, 23.514.951.009 bytes.
- Cópia: robocopy `/E /COPY:DAT /R:2 /W:5 /XJ` a partir de `G:\Meu Drive`, com o Google Drive para computador em modo de transmissão, em 06/12/2026, entre 10:52 e 11:05 no horário de Brasília. A fila de envio do Drive ficou vazia às 11:18.
- `manifesto.csv` lista cada arquivo com:
  - `caminho`, relativo a `data/audits`;
  - `bytes`;
  - `sha256`;
  - `versionado`, que vale 1 se o arquivo está no git.

## O que saiu do disco e o que ficou

A regra é a mesma para todos os arquivos. Sai do disco o arquivo que **não é versionado** e que **não é citado por nenhuma fonte atual**. Fontes atuais são:

- os configs da cadeia viva em `C:/motor_execucoes/vivo_*` e em `data/live`;
- a âncora v17 (`data/audits/v17_20261030`, `didatico_v17` menos `_v17.py`);
- o instrumento;
- `docs/`, `examples/` e `ENTREGA_FINAL/catalogo.json`.

Ficaram no lugar dois grupos:

- Os 305 arquivos versionados (56 MB). O git os guarda e as entregas preservadas não mudam.
- Os 36 arquivos não versionados de `mantidos_no_lugar.csv` (0,83 GB), cada um com quem o cita. Entre eles:
  - `v15_20261024/documentary_metadata_v6.json` e `v16_2_20261030/pit/lacunas_final/celulas.parquet`, que os configs do `vivo_rodada3` (base da rodada4) leem pelo caminho absoluto;
  - as regras documentais v6 e v7 e as evidências `c2/evidencias` citadas por `scope_policy_v17.json`;
  - as contas candidatas lidas pelos controles de neutralidade da v17.

Foram para o Drive e saíram do disco dois arquivos citados que a regra não protege:

- `v16_2_20261030/pit/reintegrado/analytical_long.parquet`, citado por `didatico_v17/_v17.py` e `bloco8_20261126/base/controle_camadas.py`;
- `v14_1_20261019/pit/reintegrado/analytical_long.parquet`, que aparece só como exemplo em `docs/ADVANCED_RESEARCH.md`.

## Scripts que só reproduzem depois de restaurar

Estes scripts leem as trilhas pelo caminho e falham enquanto elas estiverem só no Drive:

- `data/audits/didatico_v14_1_20261019` até `didatico_v16_2_20261030` (`montar_marcas_*`, `preparar_metadados_*`, `trava_*`, `gerar_excel_estudo_*`, `gerar_config_*`, `recontar_lacunas_*`, entre outros);
- `data/audits/conferencias_v16_20261028/*`;
- `data/audits/revisao_geral_v16_2_20261030/agentes/motor`;
- `data/audits/bloco8_20261126/base/controle_camadas.py` e `trava.py`;
- `data/audits/didatico_v17_20261030/_v17.py`;
- os `manifest.json` de `data/exports/v14_1` a `v16_2` e os logs das rodadas antigas, que citam os arquivos só como registro.

A cadeia viva (rodada4), a camada de leitura e a âncora v17 não dependem do que saiu.

## Como trazer de volta

Com o Google Drive para computador conectado em `G:`, rode no PowerShell, na raiz do repositório:

```powershell
foreach ($p in 'v14_1_20261019','v15_20261024','v15_1_20261026','v16_20261028','v16_1_20261029','v16_2_20261030') { robocopy "G:\Meu Drive\Trabalho-em-Grupo\arquivo_audits_20261206\$p" "data\audits\$p" /E /COPY:DAT /R:2 /W:5 /XC /XN /XO }
```

As opções `/XC /XN /XO` não sobrescrevem os arquivos que ficaram no lugar. Depois, confira os sha256 contra `manifesto.csv`. Restaurar tudo precisa de cerca de 23 GB livres.

## Conferência feita antes de apagar

Li a cópia em `G:` contra `manifesto.csv`:

- 3.261 arquivos de cada lado; nenhum falta e nenhum sobra.
- Nenhum tamanho diverge.
- sha256 conferido em 3.256 arquivos: todos os de até 200 MB e uma amostra de 6 dos 11 maiores. Nenhuma divergência.
- Pelo conector do Drive, os 10 `analytical_long.parquet` maiores que 200 MB aparecem na nuvem com o mesmo tamanho em bytes do manifesto.

Depois disso apaguei 2.920 arquivos (22,64 GB). Ficaram no disco 341 arquivos: 305 versionados e os 36 de `mantidos_no_lugar.csv`. Saíram também os diretórios que ficaram vazios.
