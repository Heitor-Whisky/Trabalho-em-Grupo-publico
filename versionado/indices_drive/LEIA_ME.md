# Índices das cópias no Google Drive

Cada cópia no Drive tem aqui o seu índice (`<cópia>.csv.gz`: origem, caminho, bytes, sha256, mtime, release, versao_base) e o resumo (`<cópia>.resumo.json`). O índice é a prova de que a cópia é a mesma: `python -m marketdata backup conferir <índice> --destino <pasta>` relê cada arquivo e compara. Como fazer e onde fica: [BACKUP_DRIVE.md](../../docs/operacao/BACKUP_DRIVE.md).

Os índices são gravados pelo PC; a coluna `versao_base` é provisória até o registro da Base X.Y no catálogo.
