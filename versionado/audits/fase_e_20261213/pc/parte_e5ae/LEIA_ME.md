# E5ae: atos de cancelamento de ações das reduções da E5ad. Preparo, sem download.

**Situação:** só leitura. Não baixei nem apaguei nada.

**Por que parou:** o pedido autoriza o download citando uma mensagem antiga do Heitor, de 29/11, em outro tópico. A regra deste tópico é baixar só com OK escrito nele, e a nota manda não baixar nesse caso. Por isso parei antes do download.

## Universo

**Origem:** `e5ad_universo.csv`, classe diferente de contradita, agrupado por (company_id, espécie, ref_tes, |Delta|).
- São 65 grupos; 2 são só contraditas (020710 2018-12 e 022799 2014-12).
- Ficam **63 grupos**.

**Atos no índice do IPE:**
- 60 grupos têm ato com assunto de cancelamento no índice.
- 3 não têm: 013773 2021-03/04, 020788 2024-08 a 10 e 020575 2012-03/04.

**O que procurei para os 3 sem ato:** outros atos da companhia (AGO/E, fato relevante, comunicado, reunião, aviso) entre ref_tes e ref_anc.

**Listas em `saidas/protocolos.csv`:**

| critério | pares grupo×ato | protocolos |
|---|---|---|
| assunto de cancelamento | 126 | 116 |
| outro assunto, nos 3 grupos sem ato | 37 | 37 |
| assunto em branco (008672 e 024295) | 10 | 10 |
| **total** | | **163** |

**Já no PC:** só 1 dos 163 protocolos (322992, da 020575), e não trata de cancelamento.

## Arquivos

- `saidas/grupos.csv`: os 63 grupos, com linhas, datas e se há ato.
- `saidas/protocolos.csv`: os protocolos candidatos, com o critério e se já estão no PC.
- `scripts/e5ae_grupos.py` e `scripts/rodar.sh`.
- `logs/`.
