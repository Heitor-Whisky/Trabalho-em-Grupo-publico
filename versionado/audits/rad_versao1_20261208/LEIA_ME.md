# Versão 1 dos documentos reapresentados (08/12/2026)

O estresse da base de 08/12/2026 (achado A2) achou 309 linhas do painel v17 em que a versão 1 do ITR/DFP não está nos dados abertos da CVM, que guardam só a última versão. A data de conhecimento da linha vira a da reapresentação, até 627 dias depois do prazo (Copel 1T19). Em 21 formações da base, isso fez a formação usar uma demonstração mais velha.

- `versao1_ausente_conhecimento_tardio.csv`: as 309 linhas (companhia, referência, tipo, data de conhecimento hoje, versão que os dados abertos guardam, atraso em dias).
- `base_demonstracao_velha_por_versao1_ausente.csv`: as 21 formações afetadas.

A versão 1 desses documentos existe no RAD da CVM. O complemento baixa cada uma, com sha256, em pasta própria no PC, e registra a data de entrega e os valores para a próxima rodada decidir o que entra (valor sem documento não entra).
