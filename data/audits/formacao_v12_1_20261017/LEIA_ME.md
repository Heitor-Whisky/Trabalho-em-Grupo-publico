# Formação v12.1 (17/10/2026)

A formação v12.1 é a [formação v12](../formacao_v12_20261017/LEIA_ME.md) com quatro mudanças de instrumento e de retorno, do bloco A do [plano da próxima etapa](../../../docs/pesquisa/PROXIMA_ETAPA_V12.md). O painel contábil continua o v12; não houve rodada contábil.

**Resultado:** 18.299 linhas de 427 companhias, com 11.375 retornos observados (a v12 tinha 11.362).

## Mudanças ([preparar_formacao_v12_1.py](preparar_formacao_v12_1.py))

| Mudança | O que é | Efeito na formação |
|---|---|---|
| Rumo (BR_CVM_017450), D1 | O RAIL3 começa no próprio ISIN (13/03/2017), sem antecessor. De 01/04/2015 a 10/03/2017 o RUMO3 era da Rumo Logística (CVM 23450), outra emissora (E13 da revisão v11), e a série do Yahoo (RAIL3.SA) só tem barras desde 02/04/2015, que são as do RUMO3. Entra o ALLL3, a ação própria até 31/03/2015 | +14 janelas com retorno (2011 a 2014), −7 (06/2016 a 12/2017, sem um ano de negociação própria do RAIL3) |
| Sinqia (BR_CVM_022799) | Candidato SNSL3M (Bovespa Mais, mesmo ISIN do SNSL3) e sucessão de liquidez SNSL3M > SQIA3 em 03/02/2014 | +2 janelas com retorno (30/09 e 31/12/2014) |
| Somos (BR_CVM_022551) | Sucessão de liquidez ABRE11 > SEDU3 em 26/09/2014 (FR de 08/09/2014, E08: units extintas e PN convertidas em ON). A janela de 30/06/2014, que atravessa a troca, continua sem saída | +4 janelas com retorno (30/09/2014 a 30/06/2015) |
| Contax 31/12/2019 | A correção da v12 (saída no ATMP3 mais os direitos LIQO1) passa ao tipo novo `succession_documental_rights`, com os mesmos números | Mesmo retorno (−38,64%); fonte `documental_code_succession` |

**Insumos:**
- **Séries B3 novas:** [serie_b3_v12_1_20261017](../../research/serie_b3_v12_1_20261017/construir.py), com as regras das séries das 277.
  - ALLL3: 1.222 pregões e 5 dividendos ligados, que a B3 lista sob o código atual da emissora (RAIL). A identidade foi conferida em 5 de 5 registros.
  - SNSL3M: 198 pregões, sem provento no período.
- **Volumes de liquidez:** os da v12, mais os pregões dos dois símbolos, pela mesma regra.
- **Sucessões de liquidez:** as da v11.2, mais as duas acima ([sucessoes_liquidez_v12_1.csv](sucessoes_liquidez_v12_1.csv)).

**Código:** o tipo `succession_documental_rights` (`marketdata/services/formation_panel.py` e `return_crosscheck.py`, com teste) usa a fonte e as conferências da sucessão documental, inclusive volume B3 nas duas pontas. Como a base aceita a saída no código sucessor só nas correções de sucessão, a Contax entra na base v12.1. O tipo não aparece nos arquivos antigos, então as travas antigas não mudam.

## Trava contra a v12 ([comparar_formacao_v12_1.py](comparar_formacao_v12_1.py), [trava_formacao_v12_1.json](trava_formacao_v12_1.json))

A comparação é célula a célula no painel de formação e nos retornos. Nenhuma diferença ficou sem causa.

| Causa | Células (painel / retornos) |
|---|---:|
| `rumo_d1` (61 linhas) | 1.485 / 406 |
| `linhagem_sinqia` (41 linhas) | 267 / 170 |
| `linhagem_somos` (19 linhas) | 206 / 140 |
| `contax_tipo` (tipo e fonte da correção) | 2 / 3 |
| `insumo_v12_1` (identificação do arquivo de séries B3, com o retorno igual) | 0 / 9.752 |

Nas três companhias, toda janela observada na v12 fica com o mesmo papel e o mesmo retorno. As únicas exceções são as 7 da Rumo que perdem o instrumento.

## Alertas, teste de provento e cenários

- **Teste de provento repetido** ([pendencias/provento_repetido_v12_1](pendencias/provento_repetido_v12_1/testar_v12_1.py)): o método da v9 com uma oitava construção, aplicado às 20 janelas B3 que nenhuma versão tinha testado (14 do ALLL3, 4 da Somos e 2 da Sinqia). As 20 dão `sem_repeticao`, e a reprodução da v9 confere.
- **Alertas de janela** ([alertas](alertas/montar_alertas_janela_v12_1.py)): o montador da v12 sem mudança de regra. São 11.512 janelas. Contra a v12, só diferem as 20 novas (`somente_b3`) e as 7 que saem da Rumo.
- **Marcas de cenário** (E14, direito no preço mínimo): iguais às da v12 ([didatico_v12_1/cenarios](../didatico_v12_1_20261017/cenarios)).

## Como rodar (da raiz)

```
python data/research/serie_b3_v12_1_20261017/construir.py
python data/audits/formacao_v12_1_20261017/preparar_formacao_v12_1.py
cd data/audits/formacao_v12_1_20261017 && python -m marketdata formation formacao_v12_1.json && cd -
python data/audits/formacao_v12_1_20261017/comparar_formacao_v12_1.py
python data/audits/formacao_v12_1_20261017/pendencias/provento_repetido_v12_1/testar_v12_1.py
python data/audits/formacao_v12_1_20261017/alertas/montar_alertas_janela_v12_1.py
```
