# Teste C no computador sobre a saída com o complemento — 03/12/2026

Este teste repete o de `../teste_c_pc_20261203/` (mesmo script, `teste_c.py.txt`, byte a byte) sobre o parquet do commit 58efae2. Nele, a parte B passou a ler também os FREs do complemento.
- **Capital:** última posição não autorizada com valor dos ZIPs abertos do FRE de 2010 a 2020, entregue até `a`.
- **Patrimônio:** `equity_total` do painel `data/live/bloco8_3` conhecido até `a`.

Arquivos:
- `razoes_teste_c.csv`: as duas razões para as 6 linhas de `c_nao_testadas.csv` e para as **107** linhas mensais de B com valor. As outras 124 de 231 linhas mensais de B são NA.
- `acima_1000.csv`: linhas com alguma razão acima de 1.000.
- `linhas_por_limite_saida_nova.csv` e `ambas_acima_1000_saida_nova.csv`: a medição repetida sobre a saída inteira.
- `domus_cotahist_2011.csv` e `domus_ultimo_negocio.csv`: os negócios da Domus Populi, gerados por `domus_cotahist.py.txt`.

## Resultado

- **6 linhas não testadas:** iguais à rodada anterior, todas abaixo de 1.000 nas duas razões (máximo de 5,7).
- **107 linhas B:** nenhuma passa de 1.000 nas duas razões.
  - As mesmas cinco da rodada anterior passam só na razão sobre o capital: 020370 em 2012-03 e 022330 de 2011-06 a 2012-03.
  - Nelas, a razão sobre o patrimônio vai de 4 a 205.
  - A causa é o capital defasado do índice aberto (ver `../teste_c_pc_20261203/LEIA_ME.md`).
  - O máximo de cada razão é igual ao da rodada anterior: 442 mil sobre o capital e 205 sobre o patrimônio.
- **Saída inteira:** só uma linha passa de 1.000 nas duas razões: 015369 em 2015-12, `dezembro_formacao`.

## Domus Populi (BR_CVM_022284), 2011-06

**O valor de mercado da correção B:** R$ 371,46 mi. É o resultado de 123.000.000 ON emitidas (FRE 6733, versão 1, entregue em 27/04/2011) vezes o preço de R$ 3,02.

**As duas razões:**
- **Capital do índice aberto:** R$ 1,23 mi, do mesmo documento 6733. A razão sobre o capital é **302**, abaixo de 1.000.
- **Patrimônio:** o `equity_total` conhecido até 30/06/2011 é **R$ −94 mil** (referência 31/03/2011). Com patrimônio negativo, **não há razão sobre o patrimônio (NA)**, pela regra do medidor. Por isso o teste C não marca a linha.

**COTAHIST:**
- Arquivo: `data/research/round3/raw/COTAHIST_A2011.ZIP`, sha256 0cf67787…2359. Foi lido como texto, só os registros DOMO.
- A conferência bate com `data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2011.parquet`.
- **Negócios de 04/2011 a 08/2011:** só o ticker DOMO3, no mercado à vista. Houve **4 pregões com negócio**, e são os únicos do ano inteiro: 2010 e 2012 não têm nenhuma linha DOMO no projeto.

| data | fechamento | negócios | quantidade | volume (R$) |
|---|---|---|---|---|
| 17/05/2011 | 3,00 | 5 | 1.000 | 3.000 |
| 18/05/2011 | 3,02 | 3 | 300 | 934 |
| 16/06/2011 | 3,03 | 1 | 100 | 303 |
| 21/06/2011 | 3,02 | 1 | 300 | 906 |

**Último negócio antes de cada mês:**

| mês | antes do dia 1º | até o fim do mês |
|---|---|---|
| 04/2011 | nenhum | nenhum |
| 05/2011 | nenhum | 18/05 |
| 06/2011 | 18/05 | 21/06 |
| 07/2011 | 21/06 | 21/06 |
| 08/2011 | 21/06 | 21/06 |

O preço de R$ 3,02 de 2011-06 vem do pregão de 21/06/2011, com 300 ações e R$ 906 de volume. Nos meses 2011-05, 07 e 08, o parquet repete o mesmo R$ 3,02. No ano todo, foram negociadas 1.700 ações, contra 123 milhões emitidas, num volume de R$ 5.143.
