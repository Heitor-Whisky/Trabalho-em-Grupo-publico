# Causas dos casos de estresse da v17 (23/12/2026)

Os controles de estresse do `quality-gate` só soltam o alerta com causa e documento. Esta pasta traz as causas lidas sobre a v17 e o programa que leva ao registro as que ainda valem na base nova. **Nada foi gravado em `versionado/live/causas_controles_estresse.json`**: a causa vale para o valor da v17, e a rodada6 pode mudar o valor.

```
python versionado/audits/causas_estresse_20261223/registrar_causas.py <pasta de --saida do quality-gate> --gravar versionado/live/causas_controles_estresse.json
```

O programa só aceita a causa quando controle, companhia, data e valor batem. O que não bate sai em `causas_que_nao_batem.csv`, e o que falta ler em `casos_sem_causa.csv`. Na v17, as 373 propostas batem e 84 casos ficam sem causa: 55 janelas de saída da bolsa (51 o registro da deslistagem cobre ou substitui; 4 não são saída, ver as pendências), 14 do painel, 11 proventos errados no Yahoo, 3 quedas que a B3 não confirma e 1 versão tardia que a regra A2 muda.

## `causas_propostas.csv` (373)

| Controle | Casos | Causa |
| --- | ---: | --- |
| `versao_tardia` | 112 de 113 | Reapresentação. A versão 1 foi entregue antes, com id e data no RAD, e nenhuma formação cai entre as duas entregas. A que falta é a 006815 (DFP 2012), que a regra A2 muda |
| `queda_extrema` | 215 de 218 | Queda real: o retorno refeito com o fechamento bruto da COTAHIST e os eventos da B3 difere no máximo 0,45 p.p. da base |
| `provento_fora_da_janela` | 24 de 35 | FRAS3: a COTAHIST marca o dia ex na data do Yahoo; a lista da B3 para em 2002 |
| Cinco controles do painel | 22 de 36 | O valor está certo: custo a amortizar que deixa a debênture negativa, arrendamento negativo, PL maior que o ativo por passivo negativo e outros, cada um lido no documento |

`tolerancia` é a diferença aceita entre o valor lido e o da base nova, na unidade do controle: 1 real no painel, 1 p.p. na queda, 0,01 p.p. no provento.

## Casos que não se justificam: há valor errado ou falta prova

- **`valores_a_corrigir.csv` (14).** Treze são erro sem regra que os corrija, e um (Iochpe, 2020-12) ficou sem prova.
  - Caixa só com o dinheiro em banco (5): a companhia lançou fundos e CDB de liquidez imediata em 1.01.02. A Sinqia de 2020-12 está na base com R$ 998 mil, e o certo é R$ 321.063 mil.
  - Conta-mãe da dívida zerada ou menor que as filhas (4), na CESP e na Mosaico.
  - Dívida só na nota (3, por curadoria): Pomifrutas, Tecblu e Blue Tech. A Blue Tech está na base. **Corrigidas para a próxima base**, com a Auren, em [versionado/live/correcoes_valor](../../live/correcoes_valor/LEIA_ME.md).
  - Componente de longo prazo repetido, na Auren (1).
- **`proventos_errados_no_yahoo.csv` (14).** Nas onze da v17, em sete falta um provento no Yahoo, em três há provento a mais, e na POMO3 de 2014-09 as duas coisas. A maior é a OIBR3 de 2012-06, com 3,1% do preço.
  **Conferidos com a COTAHIST completa (23/12/2026):** os onze se confirmam. `retorno_b3_pct` traz o retorno certo. O da OIBR3 é 8,60%, e não 1,73%: faltam no Yahoo o dividendo e o resgate de uma ação distribuída no mesmo dia.
  **Mais três (24/12/2026):** AXIA3 2013-09, BRKM3 2013-12 e CMIG3 2012-09, apontadas quando o controle passou a ler as janelas da B3. O Yahoo ajusta um dia sem marca ex. O retorno da v17 já é o da B3 e está certo.
- **`quedas_sem_conferencia.csv` (3).** As 107 quedas que esperavam cotação foram refeitas com a COTAHIST completa: 106 são reais e entraram nas causas, sete delas com o grupamento que a B3 não lista ([eventos_acoes_b3_20261223](../eventos_acoes_b3_20261223/LEIA_ME.md)). Restam:
  - TEKA4 2015-12: a base diz −50,91% e o certo é −46,00%. O preço do Yahoo parou em 30/03/2016 (R$ 5,40), e a B3 fechou a R$ 5,94 em 31/03.
  - BHIA3 2023-06: a base diz −66,97% e **o certo é −71,10%**. O Yahoo multiplica os preços até 01/09/2023 por 21,873 e os seguintes por 25, um corte de 12,5% sem evento na B3.
  - BRPR3 2023-09: saída por OPA.

  A regra "B3 quando a série for completa" corrige as duas primeiras na base nova.

A leitura foi feita na nuvem em 23/12/2026, com 30 documentos do RAD, a COTAHIST versionada, o `precos_yahoo_v12_20261017` (com o instantâneo de 26/11, o controle de proventos soma 107 casos `sem_serie_yahoo`) e as coletas de eventos da B3 de 02/10 e de 26/11/2026.
