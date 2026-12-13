"""A cadeia da capitalização da FF3 no pacote (fase D4 do plano de implementação; decisão do pesquisador de 13/12/2026, "Só a cadeia da capitalização").

- ``camada/``: a camada de quantidades do FF3 (``camada_dados/scripts`` da 2.24): universo, pregões, fontes da CVM, eventos, ações por dia e montagem;
- ``etapas/``: as etapas do FF3 (``scripts/`` da 2.24) que levam à capitalização documental (eB2, eA2, eA4, eA5, e01, e02, e03, e05, e04);
- ``lancar.py``: roda um script como programa principal, com a vigia dos insumos declarados; ``executar.py``: ordem, plano e conferência; ``config.py``.

Os scripts são cópias dos do FF3 2.24 (o sha256 de cada um, com fim de linha LF, confere com ``versionado/audits/ff3_fonte_20261213/arvore.csv``), salvo os
dois ``comum.py`` e o ``versao.py``, que leem os caminhos da configuração. Nada aqui é importado pelo resto do pacote: as etapas rodam em processos
próprios, como no ``run_all.py`` do FF3. Uso: ``python -m marketdata ff3 <configuração> <etapa|cadeia|plano|conferir>``; ver ``docs/operacao/FF3.md``.
"""
