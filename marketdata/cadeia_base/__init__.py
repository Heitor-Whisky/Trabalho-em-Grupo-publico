"""A cadeia da base viva no pacote: formação, camadas, preparo, trava e cópia de uma base sobre um painel novo.

Até 12/12/2026 a cadeia morava em scripts datados de data/audits e data/research (uma pasta por rodada, copiada e adaptada da anterior), que
carregavam scripts de versões antigas por caminho de arquivo (montar.py do Bloco 8, a pilha de travas bloco8 -> v17 -> v16 -> v15.5). Esses
scripts ficavam fora do ruff, do fecho de imports e do CI. Decisão do pesquisador de 12/12/2026 ("Cadeia no pacote, insumos declarados"):
as funções que a cadeia usa viram módulos daqui, cada etapa declara os insumos que lê, e o CI roda a cadeia numa amostra pequena.

Módulos:
- ``mapa_colunas``: de que colunas da formação ou do painel cada coluna da base vem (o column_map da trava da v17, do Bloco 8 e da rodada5);
- ``causas``: as peças da configuração da trava-mestra (causa, dia, tolerâncias);
- ``comparar``: comparação exata de tabelas e de campos (formação, camadas, células);
- ``caminhos``: o caminho como os manifests o gravam, nas duas formas (absoluta de antes de 12/12/2026 e relativa);
- ``fontes_marcas``: as tabelas curadas que as marcas da base leem.

Os scripts antigos ficam onde estão, como registro: a reprodução de uma rodada antiga vem do commit que a rodou. Cada função daqui é cópia fiel
da do script de origem, citado no docstring, e tests/test_cadeia_base_funcoes.py prova que dá o mesmo resultado.

Fora do fecho de imports das rodadas e do preparo da base: este pacote chama os serviços, nunca o contrário.
"""
