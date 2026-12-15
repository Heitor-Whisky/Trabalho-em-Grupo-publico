# Índices das cópias no Google Drive

Cada cópia no Drive tem aqui o seu índice (`<cópia>.csv.gz`: origem, caminho, bytes, sha256, mtime, release, versao_base) e o resumo (`<cópia>.resumo.json`). O índice é a prova de que a cópia é a mesma: `python -m marketdata backup conferir <índice> --destino <pasta>` relê cada arquivo e compara. Como fazer e onde fica: [BACKUP_DRIVE.md](../../docs/operacao/BACKUP_DRIVE.md).

Os índices são gravados pelo PC; a coluna `versao_base` é provisória até o registro da Base X.Y no catálogo.

## Cópias

| Índice | Destino no Drive | Arquivos | Tamanho | Conferência |
|---|---|---|---|---|
| [backup_drive_20261215.csv.gz](backup_drive_20261215.csv.gz) ([resumo](backup_drive_20261215.resumo.json)) | `backup_mestrado/fontes_20261212` e `backup_mestrado/saidas_20261213` | 56.526 | 113,85 GB | todas as origens iguais por sha256 (13 a 15/12/2026) |

O índice de 15/12/2026 junta as fontes de 12/12 e as saídas das rodadas. A coluna `origem` é a pasta no Drive e `caminho` é relativo a ela. O resumo diz também o que já saiu do PC depois de conferido (vivo_rodada4 e a limpeza C6) e os 11 zips de `data/audits` que ficaram sem cópia no Drive, porque têm arquivo só na nuvem do OneDrive.
