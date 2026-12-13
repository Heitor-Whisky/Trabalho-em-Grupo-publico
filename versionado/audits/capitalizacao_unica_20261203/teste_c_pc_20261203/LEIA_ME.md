# Teste C da capitalização única no computador do pesquisador — 03/12/2026

O script `teste_c.py.txt` usa a mesma lógica do `valor_mercado_ticker_7d_20261129/limite_escala/medir_limite.py`, só leitura. A entrada é `data/research/ff3_capitalizacao_unica_20261203/capitalizacao_documental_contemporanea.parquet`.
- **Capital:** última posição não autorizada com valor dos ZIPs abertos do FRE de 2010 a 2020, entregue até `a`.
- **Patrimônio:** `equity_total` do painel `data/live/bloco8_3` conhecido até `a`.

Arquivos:
- `razoes_teste_c.csv`: as duas razões (valor de mercado / capital do FRE e valor de mercado / patrimônio) para as 6 linhas de `c_nao_testadas.csv` (grupo `c_nao_testada`) e para as 91 linhas mensais com `correcao_unica` B que têm valor (grupo `B_mensal`). As outras 140 linhas mensais de B são NA e não têm razão.
- `acima_1000.csv`: linhas com alguma razão acima de 1.000.
- `linhas_por_limite_saida_nova.csv` e `ambas_acima_1000_saida_nova.csv`: a medição repetida sobre a saída inteira.

Resultado:
- **As 6 linhas não testadas estão todas abaixo de 1.000 nas duas razões.** A maior é 5,7. A 024392 em 2019-03 não tem capital no índice aberto até a data, então só tem a razão sobre o patrimônio (5,7).
- **Nenhuma das 91 linhas B passa de 1.000 nas duas razões.** Cinco passam só na razão sobre o capital. Nessas cinco, a razão sobre o patrimônio vai de 4 a 205.
  - 020370 em 2012-03: 1.600.
  - 022330 de 2011-06 a 2012-03: de 89 mil a 442 mil.
  - A causa é o capital defasado do índice aberto, não a quantidade. Na 020370, o documento 4789 traz como última posição um aumento pequeno, de R$ 1,3 mi. Na 022330, o índice aberto só tem o capital de R$ 1.000 de 2006 (documento 6579).
  - Com o capital do próprio FRE que a correção B usou, lido no 7d, as razões ficam entre 4 e 105:
    - 15767: R$ 252,9 mi, razão 8,3;
    - 9561: R$ 4,2 mi, razão 105;
    - 13108: R$ 20,4 mi, razão 6,2;
    - 14859: R$ 22,5 mi, razão 4,0.
- **Na saída inteira, só uma linha passa de 1.000 nas duas razões:** 015369 em 2015-12, `dezembro_formacao`. É a linha que a parte C deixou fora de propósito (ver o LEIA_ME da capitalização única). As linhas mensais de 2016-05 a 2016-10 da 015369 não aparecem mais.
