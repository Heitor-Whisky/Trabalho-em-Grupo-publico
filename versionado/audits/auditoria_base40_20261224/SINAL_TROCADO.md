# Lucro publicado com sinal trocado (24/12/2026)

## O mecanismo

Na demonstração do resultado, as despesas são digitadas com sinal negativo. Quando uma entra positiva, o formulário a soma em vez de descontar, e o lucro sai maior pelo dobro dela. O balanço, a receita e o fluxo de caixa são quadros à parte e continuam certos. A companhia corrige numa versão seguinte, às vezes semanas depois, às vezes um ano.

A base usa a versão que o mercado conhecia na data. Ela repete, então, o lucro errado até a correção chegar. Conferir contra o documento da época não acusa, porque o erro está no documento.

## Como foi achado

`procurar_sinal_trocado.py` comparou o lucro de 634 versões substituídas usadas pela rodada5 com o da versão que sobrou. Ficou só com os documentos em que o ativo, o patrimônio e o caixa das operações são iguais nas duas. O sinal está trocado quando a diferença é o dobro exato de uma linha. O quinto caso, o da Equatorial Pará, veio da base, porque falta o pacote.

| Companhia | Documento | Lucro publicado (R$ mil) | Lucro corrigido | A linha trocada | Correção | Formações com o erro |
| --- | --- | ---: | ---: | --- | --- | --- |
| Equatorial Pará (EQPA3) | DFP 2025 v1, 155695 | 19.245.764 | 1.552.654 | Custo, 8.846.555 | 02/10/2026 | 03 e 06/2026 |
| São Carlos (SCAR3) | DFP 2024 v1, 145381 | 292.762 | −32.922 | Despesas financeiras, 162.842 | 22/04/2025 | 03/2025 |
| Multiplan (MULT3) | ITR 03/2023 v2, 126564 | 355.880 | 207.238 | Custo, 74.321 | 09/02/2024 | 06/2023 |
| Biomm (BIOM3) | DFP 2024 v1, 145888 | −59.254 | −77.238 | Outras despesas, 8.992 | 17/04/2026 | 03, 06, 09 e 12/2025 |
| BrasilAgro (AGRO3) | ITR 09/2021 v1, 109445 | 125.401 | 107.871 | Provisão de produtos agrícolas, 8.765 | 13/01/2022 | 12/2021 |

São nove formações. O efeito é no lucro e no ROA. O EBIT também erra quando a linha vem antes do resultado financeiro, que é o caso de todas menos a São Carlos. A pior é a Equatorial Pará, com ROA de 105% e 104%. Na coluna `_winsor`, o corte deixa 37,8% e 30,9%.

## O que ainda não está provado

- **Dentro do próprio documento: provado.** O fluxo de caixa dos cinco traz o lucro certo já na data da entrega. O da Equatorial Pará foi lido nas tabelas da v17, e o 155695 não precisa mais ser baixado. A leitura está em [sinal_trocado_20261224](../sinal_trocado_20261224/LEIA_ME.md).
- **Outros lucros que mudaram com o resto igual.** Estão em `lucro_mudou_na_versao_seguinte.csv` com `dobro_de` vazio: Whirlpool 2023, Cosan 09/2022, Magazine Luiza 09/2023 e outros. Podem ser reapresentação legítima, e aí vale o que o mercado conhecia. Faltam as leituras.
- **Erro que nunca foi corrigido** não aparece nesta busca. A busca nos dados abertos, na mesma pasta nova, cobre os que o fluxo de caixa denuncia: acrescentou Padtec, Guararapes, Bioma, Tenda, Ybyrá, Trevisa, Blau e Mahle, e a data certa da BrasilAgro de 03/2022.

## Decisão

O pesquisador escolheu em 24/12/2026 (cartão "Corrigir lucro que a companhia publicou com sinal trocado?"): **corrigir só o resultado**. Vale o lucro que o fluxo de caixa do mesmo documento traz, na mesma data. Sem essa prova, a versão inteira sai. A correção são as regras `SIGN_FLIP_`, descritas na pasta nova.
