# Scripts da base v15.4 (28/10/2026)

A v15.4 responde à validação independente da v15.3, de 27/10/2026 (`data/audits/auditoria_independente_v15_3_20261027`). Ela corrige a descrição da versão do documento da observação no dicionário, nos LEIA_ME, no guia de uso e na planilha. Os dados são os da v15.3 e a estimação também; a v15.3 fica intacta. O relatório da entrega está no [LEIA_ME da base](../../exports/mestrado_didatico_v15_4_20261028/LEIA_ME_BASE_DIDATICA_V15_4.md).

| Script | O que faz | Saídas |
|---|---|---|
| `versoes_documento_observacao_v15_4.py` | Acha as linhas da formação v15.3 em que o documento da observação tem uma versão posterior entregue até a data. Confere o padrão da referência repetida, compara as contas das regressoras das duas versões e classifica cada caso (sem diferença, erro comprovado ou escolha metodológica). Trava: as linhas da base são as 4 da validação | `documento_observacao_versao_anterior_v15_4.{csv,json}`, `documento_observacao_contas_v15_4.csv` |
| `gerar_config_v15_4.py` | Gera `examples/prepare_didactic_panel_v15_4.json`, que herda da v15.3. Troca o dicionário de 5 entradas (`dictionary_overrides`) e o texto do cenário `sem_revisao_conhecida_nao_usada` | a configuração |
| `python -m marketdata prepare-estimation examples/prepare_didactic_panel_v15_4.json` | Prepara a base | `data/exports/mestrado_didatico_v15_4_20261028` |
| `trava_v15_4.py` | Confere as 72 saídas contra a v15.3: tabelas célula a célula, a configuração chave por chave e os demais arquivos byte a byte, com as exceções de texto previstas | `trava_v15_4.json` |
| `gerar_abrir_no_gretl_v15_4.py` | Roda o gerador do Gretl da v15.3 com a pasta e o cabeçalho da v15.4, executa o `gretlcli` e confere as 23 contagens | `abrir_no_gretl_v15_4.inp`, `gretl_v15_4.{log,json}` e, na entrega, `abrir_no_gretl.inp` e `calendario_gretl.csv` |
| `montar_gerador_excel_v15_4.py` | Monta `gerar_excel_estudo_v15_4.py` a partir do gerador da v15.3, por substituições conferidas | o gerador |
| `gerar_excel_estudo_v15_4.py` | Gera a planilha `BASE_ESTUDO_MESTRADO_v15_4.xlsx` com a base v15.4 e a estimação v15.3 | a planilha |
| `conferir_planilha_v15_4.py` | Compara a planilha da v15.4 com a da v15.3, aba por aba: só textos e rótulos podem mudar, e os números são os mesmos | `conferencia_planilha_v15_4.json` |
| `selar_entrega_v15_4.py` | Confere byte a byte os manifestos da base v15.4, da base v15.3 (preservada), da formação e da capitalização v15.3 e do painel v15.1 | `selo_v15_4.json` |

A cadeia inteira está em `rodar_base_v15_4.sh`. Depois de escrever o LEIA_ME da base, rode o selo de novo.

**A estimação não roda de novo.** A trava mostra que a base v15.4 tem as mesmas células da v15.3, e os resultados estão em [estimacao_v15_3_20261027](../estimacao_v15_3_20261027/LEIA_ME.md). A planilha lê de lá a estimação, a comparação de resultados e a tabela dos agrupamentos.

**Testes:** `tests/test_v9_execute.py` cobre a chave `dictionary_overrides`: a substituição de campos sem uma segunda entrada e a recusa de entrada inexistente ou de campo desconhecido. A suíte completa do P314 passa.
