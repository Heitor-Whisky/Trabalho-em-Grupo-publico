"""A cadeia da base viva no pacote: formação, camadas, preparo, trava e cópia de uma base sobre um painel novo.

Até 12/12/2026 a cadeia morava em scripts datados de data/audits e data/research (uma pasta por rodada, copiada e adaptada da anterior), que
carregavam scripts de versões antigas por caminho de arquivo (montar.py do Bloco 8, a pilha de travas bloco8 -> v17 -> v16 -> v15.5). Esses
scripts ficavam fora do ruff, do fecho de imports e do CI. Decisão do pesquisador de 12/12/2026 ("Cadeia no pacote, insumos declarados"):
as funções que a cadeia usa viram módulos daqui, configurados por rodada em config/cadeia_base/<rótulo>.json, e cada etapa declara os insumos
que lê. A cadeia numa amostra pequena no CI vem num PR seguinte.

Módulos (comando: ``python -m marketdata cadeia-base <config> <etapa|plano>``, ver ``cli``):
- ``config``: a configuração da rodada (rótulos, pastas, fontes das marcas, amostra esperada);
- ``comum``: constantes, recibos JSON e identidade, checagens de git e do ambiente;
- ``insumos``: o que cada etapa pode ler e a vigia das aberturas;
- ``preflight``, ``celulas_painel``, ``formacao``, ``camadas``, ``base``, ``recontar_cenarios``, ``recalcular_marcas``, ``trava``, ``copiar``: as etapas;
- ``mapa_colunas``: de que colunas da formação ou do painel cada coluna da base vem (o column_map da v17, do Bloco 8 e da rodada5).

Cada função daqui é cópia fiel da do script de origem (data/audits/rodada5_base_20261212), citado no docstring do módulo; tests/test_cadeia_base.py
compara o que dá para comparar sem dado, e a prova por sha256 no PC (versionado/audits/cadeia_base_20261212) compara a base inteira.

Fora do fecho de imports das rodadas e do preparo da base: este pacote chama os serviços, nunca o contrário.
"""
