# Base didática v17 (30/10/2026)

A revisão final da base, a partir da revisão geral e da auditoria independente da v16.2. **Depois da v17 a base fica congelada**, salvo erro novo comprovado. Planilha: `BASE_ESTUDO_MESTRADO_v17.xlsx`, na raiz, com a aba Hipóteses.

## Contagens

| Conjunto | Linhas | Companhias | Desde 2012 (principal) | Na v16.2 |
|---|---|---|---|---|
| Básico | 11.768 | 352 | 11.762, de 351 | 11.762 |
| Ampliado | 11.519 | 347 | 11.513, de 346 | 11.500 |
| Mercado | 9.518 | 318 | 9.518 | 9.510 |
| Mercado anterior (robustez) | 9.520 | 318 | 9.520 | |

Entram 10 linhas e saem 4. **Entram:** Raia Drogasil em 2012 (3), Smiles 2018-03, TIM em 2020-12 e 2021-03, Auren Participações 2021-06, Mater Dei 2022-06 e Auren Energia em 2022-03 e 2022-06. **Saem:** as janelas suspensas de KLBN4 2013-09, ENEV3 2014-03, PRIO3 2014-09 e GSHP3 2018-12.

## O que mudou

| Tema | Mudança |
|---|---|
| Mercado | `ln_bm` no lugar de B/M em nível, e só `ln_me` como tamanho |
| B/M | Patrimônio dos controladores (`2.03 − 2.03.09`) no numerador. O PL total fica em `bm_pl_total` |
| FCO | Três níveis: 32 linhas pela ponte do mesmo documento, 12 NA com marca, 23 como estão |
| Valor de mercado | 77 formações corrigidas por documento |
| Sucessões | 5 pares nos sinais e na liquidez: TIMS3, AESB3, SRNA3, AURE3, SMLS3 |
| Retornos | 7 janelas novas, com as suspensões |
| Painel | 24 entradas de escopo, janelas consolidadas zeradas por modelo de arquivo, escala de Springer e IGB, guardas do motor e conta 2.03.09 |
| Alvo fora da amostra | Treino por `formation_known_date`: o alvo winsorizado só entra depois que os limites da formação são conhecidos |

A especificação foi escrita e versionada antes de estimar ([ESPECIFICACAO_V17.md](../../../docs/pesquisa/ESPECIFICACAO_V17.md)). **Não é um pré-registro de estudo virgem:** ln(B/M), um só tamanho e as 26 datas fora da amostra vêm depois de resultados já vistos, e isso tem de constar do texto.

## Resultado: a família de 8 hipóteses

Desde 2012, retorno de 3 meses winsorizado. A regra exige BH abaixo de 5%, sinal e 10% com a dependente bruta e o sinal mantido na robustez.

| # | Hipótese | Coef. | t | p BH | p Holm | Bruta (p) | Leitura |
|---|---|---|---|---|---|---|---|
| H1 | ROA, MQO, ampliado | 0,100 | 3,53 | 0,003 | 0,006 | 0,003 | **Resultado** |
| H2 | ROA, Fama-MacBeth, ampliado | 0,086 | 2,78 | 0,012 | 0,029 | 0,053 | **Resultado** |
| H3 | FCO/ativo, MQO, ampliado | 0,082 | 2,06 | 0,050 | 0,088 | 0,119 | Sensível: BH e bruta |
| H4 | FCO/ativo, Fama-MacBeth, ampliado | 0,047 | 1,28 | 0,206 | 0,206 | 0,479 | Sensível: BH e bruta |
| H5 | Momento, MQO, mercado | 0,030 | 3,02 | 0,008 | 0,019 | 0,015 | **Resultado** |
| H6 | Momento, Fama-MacBeth, mercado | 0,031 | 3,25 | 0,005 | 0,011 | 0,018 | **Resultado** |
| H7 | ln(B/M), MQO, mercado | 1,847 | 3,78 | 0,003 | 0,003 | 0,001 | **Resultado**, com ressalva |
| H8 | ln(B/M), Fama-MacBeth, mercado | 1,315 | 2,44 | 0,024 | 0,053 | 0,031 | Sensível: robustez |

O p ajustado de H3 é 0,05004, e a regra pede abaixo de 5%.

**Três ressalvas que acompanham a tabela:**
- **B/M depende da especificação, não dos dados.** Na especificação antiga, o B/M em nível tem t = 1,14 na base v16.2 e 1,17 na v17 (MQO), e no Fama-MacBeth o sinal é negativo (t = −2,11 na v17). A troca para ln(B/M), um só tamanho e PL dos controladores leva a t = 3,78 e 2,44. H7 passa porque a condição 3 só pede o sinal, mas a significância vem da especificação escolhida depois dos resultados. O texto deve dizer isso. `decomposicao_v17.csv` traz a conta.
- **ROA no Fama-MacBeth depende das linhas da transição do IFRS 16.** Sem elas, o t de H2 cai para 0,20, e o do MQO fica em 3,30.
- **ROA não sobrevive à média da empresa.** Nos efeitos fixos do ampliado, o coeficiente é 0,003 (t = 0,10). A leitura é entre empresas, não dentro da mesma empresa ao longo do tempo.

**Efeitos fixos.** Fora da família. `ln_me` e `ln_assets` nesses modelos são mecânicos e não são lidos. Sem tamanho, nas mesmas linhas, o momento não muda e ln(B/M) passa de 2,27 para 6,23.

**FCO antigo (`estimate_v17_fco_antes_ponte.json`).** A ponte quase não move os coeficientes: H3 vai de 0,079 (t = 2,00) para 0,082 (t = 2,06).

**GPA a +39,27%.** Sem efeito visível: H7 vai de 1,8467 para 1,8461.

## Fora da amostra

26 datas desde 2020, que **não são teste virgem**. **Nenhum modelo supera a média.** O R² fora da amostra é negativo em todos os conjuntos, sem exceção. Clark-West não rejeita em nenhum deles com mínimo de treino zero, e o melhor p é 0,16. O R² transversal fica perto de zero (0,3% no melhor caso, p = 0,39). O IC médio é positivo (0,07 no mercado, t = 3,27), então a ordenação das empresas tem algum conteúdo que o nível não tem. O long-short bruto é a melhor de uma família e não tem custos: não é evidência de estratégia.

## Conferências

- **Comparador da rodada contábil:** nenhuma célula sem causa nas três rodadas ([v17_20261030](../../audits/v17_20261030/LEIA_ME.md)).
- **Trava da formação:** 7 tabelas, nenhuma célula sem causa, 354 exceções nominais ([formacao_v17_20261030](../../audits/formacao_v17_20261030/LEIA_ME.md)).
- **Trava da base:** 21.430 células com causa e 19.696 recalculadas, nenhuma sem causa; 258 exceções, todas com origem lida na formação. Gretl igual à base (153 colunas).
- **Reprodução independente:** `v1_` a `v4_` da revisão reexecutados na v17, com o controle de `t_duplo` batendo sem o módulo de estimação.

## Limitações

- **IGB 2011** (só o painel, sem linha na base), **TIET 2017**, **119 rótulos `concordante`** e **cerca de 30 janelas E10 "manter"**: ver [PENDENCIAS](../../../docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md), seção 0i.
- **Escolha das linhas do FCO:** o valor respeita o corte de informação, mas a escolha usou o reapresentado. É validação curada, não regra mecânica.
- **Quebras de apresentação do FCO** (Magazine Luiza, Casas Bahia, Allied, Vamos, JHSF, Whirlpool): valores altos ficam, com alerta de comparabilidade.
- **Retorno:** Adjusted Close, sem custos de transação. Não é retorno total auditado.
