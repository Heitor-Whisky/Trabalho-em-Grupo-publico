# Saídas e fontes no Google Drive, com índice sha256

Decisão do pesquisador de 12/12/2026 (plano de implementação, [C2](../pesquisa/PLANO_IMPLEMENTACAO_20261212.md)): o dado curado fica no git, em `versionado/` ([VERSIONADO.md](VERSIONADO.md)); as saídas das rodadas e os documentos baixados ficam fora do git, guardados no Google Drive. O que prova que a cópia é a mesma é o índice, um CSV com o sha256 de cada arquivo, que entra no git em [versionado/indices_drive](../../versionado/indices_drive/LEIA_ME.md).

## Onde fica

- No PC, o Drive é a pasta do app Google Drive para desktop: `G:/Meu Drive/backup_mestrado/`.
- `fontes_20261212/`: documentos baixados e fontes brutas (10.626 arquivos, 23,4 GB), copiados em 12/12/2026.
- `saidas_20261213/<origem>/`: saídas das rodadas (`C:/motor_execucoes/vivo_*`, `data/live`), pastas de trabalho das provas e os arquivos de `data/audits` que o git não guarda.

O app envia em segundo plano e guarda no `C:` um cache do que ainda não subiu. Por isso a cópia anda em lotes e espera o disco voltar acima de um piso (20 GB) antes do lote seguinte.

## Comandos

```
python -m marketdata backup inventario --origem vivo_rodada5=C:/motor_execucoes/vivo_rodada5=rodada5=3.0 --repo . --saida data/indices_drive/saidas_AAAAMMDD.csv.gz --destino "G:/Meu Drive/backup_mestrado/saidas_AAAAMMDD"
python -m marketdata backup copiar  data/indices_drive/saidas_AAAAMMDD.csv.gz --origem vivo_rodada5=C:/motor_execucoes/vivo_rodada5 --destino "G:/Meu Drive/backup_mestrado/saidas_AAAAMMDD"
python -m marketdata backup conferir data/indices_drive/saidas_AAAAMMDD.csv.gz --destino "G:/Meu Drive/backup_mestrado/saidas_AAAAMMDD"
```

- `--origem rotulo=pasta[=release=versao_base]`: o rótulo vira a pasta no destino. `release` e `versao_base` vão em colunas do índice (ver [Base X.Y](COMO_FAZER_UMA_VERSAO.md)).
- `inventario` não segue junção nem link e, com `--repo`, pula o que o git rastreia. Grava o índice (CSV.gz reprodutível, ordenado por origem e caminho) e um `.resumo.json` com arquivos, bytes e sha256 do índice por origem.
- `copiar` copia o que falta ou difere, num arquivo `.parcial` que só troca de nome depois de completo. Recomeça de onde parou. Arquivo de origem que mudou desde o inventário não é copiado: refaça o inventário. Sai com código 3 (pausado) durante rodada pesada (`pesado.lock`, a mesma trava de `conferir`) ou se o disco não voltar acima do piso em 6 horas.
- `conferir` relê todos os arquivos do destino, não uma amostra, e compara bytes e sha256. Grava `<índice>.conferencia.csv` (ausente, tamanho ou sha256) e sai com código 1 se houver diferença.

Nada aqui apaga ou move arquivo na origem. Tirar uma pasta do PC depois da cópia conferida (o arquivo morto, item C6 do plano) é decisão do pesquisador, pasta por pasta.

## Para baixar de volta

Copie a pasta de `G:/Meu Drive/backup_mestrado/<cópia>/<origem>` para o lugar original e rode `conferir` com o índice versionado e `--destino` apontando para a pasta mãe. Código 0 quer dizer que cada arquivo é o mesmo, byte a byte, do inventário.
