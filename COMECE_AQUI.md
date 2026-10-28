# Comece aqui

## Quero iniciar os exercícios de regressão em painel

**Base atual: [base v15.5 para Gretl](data/exports/mestrado_didatico_v15_5_20261028/base_gretl.csv)**, aberta por [abrir_no_gretl.inp](data/exports/mestrado_didatico_v15_5_20261028/abrir_no_gretl.inp) ([LEIA_ME da v15.5](data/exports/mestrado_didatico_v15_5_20261028/LEIA_ME_BASE_DIDATICA_V15_5.md)).
- **v15.5 (28/10/2026):** a revisão geral do projeto. São 11.762 observações de 351 companhias (ampliado 11.490, mercado 9.498); no período principal, desde 2012, 11.756:
  - **beta das sucessões corrigido** (ELPL3 e PCAR3, 28 linhas: o mês da sucessão contava duas vezes) e **crescimento da receita de período irregular fora dos conjuntos** (6 linhas);
  - **especificação principal adotada**: desde 2012, t agrupado por companhia e data com p pela t de Student, primeiro divulgado. Tabela principal, magnitudes, wild bootstrap, Driscoll-Kraay e testes fora da amostra em [estimacao_v15_5](data/audits/estimacao_v15_5_20261028/LEIA_ME.md);
  - configuração achatada, ponto de entrada único (`scripts/rodar_entrega.py`), insumos da base no git (`scripts/verificar_clone.py`) e portão de qualidade ampliado;
  - planilha [BASE_ESTUDO_MESTRADO_v15_5.xlsx](BASE_ESTUDO_MESTRADO_v15_5.xlsx).
- **v15.4 (28/10/2026), preservada:** os mesmos dados, marcas, cenários e resultados da v15.3, a resposta à validação independente da v15.3 de 27/10/2026, que considerou a base apta para o estudo:
  - **descrição da versão do documento da observação corrigida.** Ela é a mais recente entregue até a formação, salvo em 4 linhas em que a referência se repete de uma formação anterior e uma revisão foi entregue entre as duas. Nessas linhas fica a versão da primeira formação, pela convenção do primeiro divulgado; todas já tinham a marca `revisao_conhecida_nao_usada`. Duas são reapresentações (escolha metodológica) e duas não mudam as regressoras; nenhuma é erro comprovado;
  - dicionário, LEIA_ME, guia de uso e planilha harmonizados; o período desde 2012 e o t agrupado por companhia e data apresentados como **propostas metodológicas**, não aplicadas;
  - planilha [BASE_ESTUDO_MESTRADO_v15_4.xlsx](BASE_ESTUDO_MESTRADO_v15_4.xlsx); a estimação continua a [estimacao_v15_3](data/audits/estimacao_v15_3_20261027/LEIA_ME.md).
- **v15.3 (27/10/2026), preservada:** as mesmas 11.762 observações de 351 companhias da v15.2 (ampliado 11.496, mercado 9.501), a resposta à auditoria da base v15.2 de 27/10/2026:
  - **escala do valor de mercado corrigida** em 8 linhas de 6 companhias, fora do conjunto mercado, que estavam cerca de 1000 vezes abaixo (ou 100 vezes acima): o FF3 lia em unidades os ITR em milhares anteriores ao primeiro FRE ([capitalização v15.3](data/research/ff3_capitalizacao_v15_3_20261027/LEIA_ME.md), [formação v15.3](data/audits/formacao_v15_3_20261027/LEIA_ME.md)). O B/M winsorizado muda nas 5 datas afetadas, e o portão de qualidade ganhou a checagem `escala_valor_mercado`;
  - **t agrupado por data e por companhia e data** na estimação: o ROA no básico continua significativo (t de 4,85 para 3,18), e o B/M e o FCO/ativo do conjunto mercado deixam de ser a 5%. Básico e ampliado ficam iguais aos da v15.2;
  - estimação em [estimacao_v15_3](data/audits/estimacao_v15_3_20261027/LEIA_ME.md); planilha [BASE_ESTUDO_MESTRADO_v15_3.xlsx](BASE_ESTUDO_MESTRADO_v15_3.xlsx).
- **v15.2 (26/10/2026), preservada:** as mesmas 11.762 observações de 351 companhias da v15.1 (nenhuma linha ou valor muda), a consolidação a partir da [auditoria independente da v15.1](data/audits/auditoria_independente_v15_1_20261026/RELATORIO_AUDITORIA_V15_1.md):
  - **período principal recomendado: desde 2012** (cenário `sem_formacoes_2011`, amostra `desde_2012`; no Gretl, `smpl ano_2011 == 0 --restrict`). A base completa fica;
  - o Gretl preserva os trimestres civis (2011T4 como período vazio): defasagens e diferenças respeitam a distância correta;
  - a convenção do primeiro divulgado está descrita e medida (marca `revisao_conhecida_nao_usada`, 347 linhas); o fora da amostra não mostra capacidade preditiva relevante (R² máximo +0,0047);
  - estimação em [estimacao_v15_2](data/audits/estimacao_v15_2_20261026/LEIA_ME.md); planilha [BASE_ESTUDO_MESTRADO_v15_2.xlsx](BASE_ESTUDO_MESTRADO_v15_2.xlsx).
- **v15.1 (26/10/2026), preservada; painel vigente:** 11.762 observações de 351 companhias (ampliado 11.496, mercado 9.501), a resposta à [auditoria independente da v15](data/audits/auditoria_independente_v15_20261026/RELATORIO_AUDITORIA_V15.md):
  - saem as versões do RAD que nenhuma formação viu como a mais recente (2.824) e uma com erro evidenciado no próprio documento; os lucros da Iochpe-Maxion (30/06/2023) e da Coelce (31/12/2021) passam aos valores conhecidos na formação, e as 116 formações da triagem estão classificadas uma a uma;
  - sinais de mercado com o corte estrito (a janela de correção só entra quando sai até a formação), recalculados sem excluir linhas;
  - rastreabilidade documental completa, manifesto conferido e cobertura descrita (2011 residual, companhias com poucas observações e as três medidas de histórico); contra a v15, entram 18 linhas e não sai nenhuma;
  - base v15.1 em [LEIA_ME](data/exports/mestrado_didatico_v15_1_20261026/LEIA_ME_BASE_DIDATICA_V15_1.md); estimação em [estimacao_v15_1](data/audits/estimacao_v15_1_20261026/LEIA_ME.md); planilha [BASE_ESTUDO_MESTRADO_v15_1.xlsx](BASE_ESTUDO_MESTRADO_v15_1.xlsx).
- **v15 (25/10/2026), preservada:** 11.744 observações de 351 companhias (ampliado 11.458, mercado 9.443), a revisão das lacunas internas da v14.1:
  - versões originais dos documentos reapresentados recuperadas do RAD, regras mal aplicadas corrigidas, regras B adotadas por decisão do pesquisador (B5 desligada) e curadoria documental e de proventos; contra a v14.1, entram 636 linhas e saem 16, cada uma com a causa;
  - sem o cenário conjunto dos critérios anteriores (decisão do pesquisador); a v14.1 fica preservada no [histórico](ENTREGA_FINAL/HISTORICO/LEIA_ME.md);
  - estimação em [estimacao_v15](data/audits/estimacao_v15_20261025/LEIA_ME.md); planilha [BASE_ESTUDO_MESTRADO_v15.xlsx](BASE_ESTUDO_MESTRADO_v15.xlsx).

## Quero usar a interface ou rodar etapas da pesquisa

Abra `abrir_interface.cmd`. A página inicial, **Entrega atual**, lê o catálogo da entrega e resume a base (observações, empresas, período), o painel, as planilhas e a última auditoria. No grupo **Pesquisa**: em **Explorar base e painel** você filtra e exporta recortes da base e dos painéis; em **Resultados do estudo** vê, na amostra principal, estimação, comparação básico × ampliado, cenários e funil; em **Tarefas em segundo plano** roda a base didática, a formação, a auditoria de lacunas, o portão de qualidade, a estimação e a comparação básico × ampliado na mesma amostra, com log ao vivo e cancelamento. Os grupos **Ferramentas da pesquisa**, **Extrator de dados** e **Dados locais** vêm depois. O tema claro ou escuro segue o do sistema. Pela linha de comando: `python -m marketdata formation|prepare-estimation|release-panel|staging-copy|staging-remove ...`.

## Quero consultar os dados do mestrado

**Painel atual: v15.1**, também o da base v15.5 (descrito no [LEIA_ME da base v15.1](data/exports/mestrado_didatico_v15_1_20261026/LEIA_ME_BASE_DIDATICA_V15_1.md); rodada em `data/audits/v15_1_20261026`, com o reapresentado da v15; Parquet em `data/exports/v15_1_20261026`). São 19.217 observações de 428 companhias. Excel: [PAINEL_FUNDAMENTOS_MESTRADO_v15_1.xlsx](PAINEL_FUNDAMENTOS_MESTRADO_v15_1.xlsx), aba Painel. O atalho `ENTREGA_FINAL/ATUAL/ABRIR_EXCEL.cmd` abre esse Excel e a planilha da base; como ler as colunas está na [entrega atual](ENTREGA_FINAL/ATUAL/LEIA_ME.md).

## Quero usar o programa para outra extração

Consulte [o guia do extrator](docs/EXTRACTOR_GUIDE.md) e [instalação/uso técnico](README.md). No Windows, `abrir_interface.cmd` continua disponível. A pesquisa não é requisito para usar o extrator.

## Quero compreender o método da base

Consulte [o método da pesquisa](docs/pesquisa/LEIA_ME.md), [o índice da documentação](docs/README.md) e [as pastas de auditoria](data/audits/README.md).

## Quero trabalhar no código ou manter os arquivos

Consulte [o mapa do projeto](docs/operacao/ORGANIZACAO.md), [scripts](scripts/README.md), [exemplos](examples/README.md), [regras de retenção](docs/operacao/RETENCAO.md) e [dependências do P314](docs/operacao/DEPENDENCIAS_P314.md).

Não execute scripts de rodadas antigas como se fossem a rotina atual. Não combine variantes de EBITDA, dívida ou ROIC silenciosamente. O ambiente Python é o P314 (`C:/Users/hcarr/anaconda3/envs/P314/python.exe`).
