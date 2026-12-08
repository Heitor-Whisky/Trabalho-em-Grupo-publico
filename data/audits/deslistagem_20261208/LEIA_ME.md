# Fila de documentos da saída da bolsa (B1, 08/12/2026)

Decisão do pesquisador de 08/12/2026 (cartão, [PENDENCIAS 0q](../../../docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md)): a janela em que a ação sai da bolsa entra com o valor que o acionista recebeu, provado em documento. A regra está em `marketdata/services/return_rules.py` (`delisting_corrections`); este arquivo é a fila do registro que ela lê.

`fila_documentos.csv` traz as 65 janelas que a segunda bateria de estresse achou sem retorno na saída (tabela `janela_de_deslistagem_ausente.csv` da pasta do projeto `estresse_base_2_20261208`): 58 a documentar e 7 da última data (30/06/2026), em que a saída ainda tem de ser confirmada. As colunas são as do registro (`REGISTRY_COLUMNS`), mais o nome, o último pregão na B3 e a situação.

Para cada janela, achar no RAD ou no site de RI o documento da saída (edital e resultado do leilão da OPA, protocolo e justificação da incorporação, sentença de falência, ata de liquidação) e preencher:

- `tipo`: `dinheiro` (OPA ou incorporação em dinheiro; `valor_dinheiro` = preço pago por ação, na escala do fechamento do último pregão), `troca` (incorporação por ações; `relacao_troca` = ações da incorporadora por ação e `simbolo_incorporadora` = símbolo B3 da série dela), `sem_valor` (falência, liquidação ou cancelamento sem oferta: o último negócio, marcado, com o cenário de −100%) ou `sem_documento` (NA com causa).
- `documento`, `sha256` e `publicado_em`: o arquivo baixado (dado não confiável: pasta própria, só lido), seu sha256 e a data em que ficou público. A regra recusa uma linha sem eles, exceto `sem_documento`.

A janela continua sendo a de 3 meses da formação; o valor recebido é mantido até a saída da janela, sem juros, como na OPA em dinheiro da v17.
