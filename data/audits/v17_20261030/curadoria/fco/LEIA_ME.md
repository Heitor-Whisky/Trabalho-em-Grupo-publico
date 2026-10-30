# Curadoria do FCO (D2), Fase 2 da v17

Nenhum dado foi alterado. A ponte é `cfo_ttm` contra YTD corrente + exercício anterior − YTD comparativo do mesmo documento, pela regra `ttm_bridge`, sobre a média do ativo. Reproduzi a contagem: **63 linhas de 40 companhias, 58 no ampliado e 37 no mercado**, entre 8.538 linhas com ponte.

## Tolerância recomendada: 5 pp do ativo médio

| Tolerância | Linhas | Companhias | Ampliado | Mercado | Falsos positivos conhecidos |
|---:|---:|---:|---:|---:|---:|
| 3 pp | 130 | 70 | 123 | 89 | 20 (só acima de 5 pp foi lido) |
| **5 pp** | **63** | **40** | **58** | **37** | **20** |
| 8 pp | 27 | 19 | 23 | 15 | 9 |
| 10 pp | 20 | 14 | 16 | 9 | 8 |

A curva está em `curva_tolerancia.csv`. A escolha não usou nenhum resultado de regressão:
- **A distribuição não tem degrau.** 81,5% das linhas têm diferença zero. O quantil 99% é 4,2 pp, e 5 pp fica logo acima dele. A densidade cai sem salto: 38 linhas por pp entre 3 e 4, 29 entre 4 e 5, 17 entre 5 e 6, 9,5 entre 6 e 8. Nenhum valor se impõe pela forma da curva.
- **8 pp deixaria passar erro comprovado.** Magalu 1T25 (6,9 pp), Allied 1T22 (6,0 pp), JHSF (7,7 pp) e Whirlpool (7,7 pp) têm reclassificação conferida na fonte.
- **3 pp dobraria a perda sem leitura.** Entre 3 e 5 pp há 67 linhas, 26 delas (39%) com a assinatura do falso positivo. Acima de 5 pp a proporção é 32%.
- **Escala.** 5 pp equivale a 0,58 desvio-padrão do FCO/ativo por data (mediana 8,6 pp).
- Só as linhas acima de 5 pp foram lidas uma a uma.

## Classificação das 63 linhas

| Classe | Decisão | Linhas | Companhias | Ampliado | Mercado |
|---|---|---:|---:|---:|---:|
| `reclassificacao_real` | `marcar` | 35 | 26 | 35 | 26 |
| `falso_positivo_ponte` | `dispensar_marca` | 20 | 13 | 17 | 10 |
| `ttm_errado` | `corrigir_valor_fase3` | 2 | 2 | 2 | 0 |
| `sem_prova` | `marcar` | 6 | 4 | 4 | 1 |

O critério que separa as classes é a **ponte na mesma base**, com o exercício reapresentado na DFP seguinte (`dif_mesma_base_pp`):
- **Falso positivo:** o exercício mudou e a diferença cai a 3 pp ou menos. O TTM está certo; o operando velho é o exercício da ponte, que o painel guarda na primeira versão. Exemplos: Taesa 2012 (ponte com −731,8 mi; a DFP traz 750 mi; a diferença cai de 20,3 a 0,0 pp) e Yduqs 2014 (de −27,4 a −1,5 pp: títulos e valores mobiliários entram no FCO no comparativo e no ano, e a ponte mistura os dois). Nesses dois casos, o que parecia comparativo errado é o exercício.
- **Reclassificação real:** o comparativo muda e o caixa líquido não. A contrapartida está em FCI ou FCF, em linha identificada.

A coluna `evidencia` traz os totais da DFC e as maiores linhas.

**Casos altos conferidos nos ZIPs da CVM (`data/research/round3/raw`):**
- **Magazine Luiza, Casas Bahia e Allied:** a linha é Fornecedores, com contrapartida em FCF.
- **Allied, 2022:** o comparativo do 3T21 vai de 76 a 1.259 mi. O exercício de 2021 só foi reapresentado na DFP 2022 (de 124 a 2.130 mi), então a própria ponte mistura bases. Na mesma base, o TTM de 3T22 seria 2.451 mi, 62% do ativo. O erro da linha é maior que os 30 pp indicados.
- **Pettenati:** exercício em junho, então a regra `ttm_bridge` **não a alcança**. O TTM de 12/2025 é 350,6 mi contra 118,3 mi na ponte (21,1 pp, no ampliado e no mercado). O FCO do semestre foi de −203,0 a +29,3 mi, com contrapartida no FCI. É correção pontual, não mudança de apresentação: nove meses de 2024/25 já acumulam +46,6 mi. Por isso a classe é `comparativo_reapresentado`, com decisão `marcar_fora_da_regra`, e não há alerta de comparabilidade.
- **OSX, 1T20:** o ITR 1T19 traz FCO de 1.451.456 mil, contra 0,5 mi no comparativo. O TTM de −1,45 bi (−55,9% do ativo) é artefato. A correção de valor cabe na Fase 3.

Além das 63, quatro linhas fora da regra (companhias sem exercício em dezembro) estão em `decisoes.csv` com `na_regra_ponte=false`: Pettenati e três da AGRO3. A AGRO3 ficou sem explicação.

## Pontos para decidir

1. **`ttm_bridge` não tem exceção por linha.** Sem ela, os 20 falsos positivos saem dos conjuntos `complete_*` junto com os reais. Testei trocar o exercício por companhia e ano via `annual_input`, e não serve: saem 21 linhas, mas entram 10 novas, porque os trimestres anteriores ao novo comparativo passam a misturar bases (`exercicios_reapresentados.csv`). As saídas são uma lista por linha na camada de marcas, ou aceitar a perda.
2. **Companhias sem exercício em dezembro** ficam fora da regra: 247 linhas da base e 4 acima de 5 pp. Pettenati não será marcada pela regra.
3. **`sem_prova`** continua com `marcar`, porque a marca só afirma uma conta (TTM diferente da ponte). O valor não muda. Motivos na `evidencia`.

## Quebras de apresentação

Alertas em `../comparabilidade/alertas_novos.csv`: Magazine Luiza (cerca de 8% para 42% do ativo entre as formações de 2024-12 e 2025-03), Casas Bahia (2% para 32%), Allied (3% para 62%), Vamos (entrada e saída), JHSF e Whirlpool.

## Receita TTM negativa: 16 linhas de 5 companhias

`receita_negativa.csv`. **O crescimento não é afetado:** `revenue_growth_pct` usa YTD do mesmo documento.

| Caso | Classe | Decisão |
|---|---|---|
| AES Tietê 2016-09-30 (−3,87 bi; ponte +2,06 bi) | artefato | `asset_turnover` NA |
| Gafisa 2017-12-31 (−57,9 mi; ponte +708 mi) | artefato | `asset_turnover` NA |
| Viver (9), Rossi (4), Recrusul (1) | real | manter |

- **AES Tietê:** o ITR 06/2015 trazia 7.290 mi, e o comparativo do ITR 06/2016 traz 1.357 mi. Ligo a diferença à saída da Eletropaulo na reorganização, mas não li o documento.
- **Gafisa:** o ITR 09/2016 trazia 1.418 mi, e o comparativo do ITR 09/2017 traz 652 mi. Ligo a diferença à Tenda como operação descontinuada, mas não li o documento.
- **Viver, Rossi e Recrusul:** a ponte é igual ao TTM, ou a própria DFP traz o valor.

**ROA não é afetado:** a ponte do lucro TTM dessas duas linhas difere 0,0 pp (AES Tietê 568,2 mi, Gafisa −1.386,8 mi).

## Limites

- Os ZIPs de ITR e DFP de 2020 e 2023 **não estão** em `round3/raw`. Linhas que dependem deles têm confiança média ou baixa. Mantive os downloads dentro de RAD/IPE dos casos listados e não baixei esses anos.
- O arquivo CVM guarda só a versão sobrevivente. CMIG3 2017 e GRND3 2012 são revisão entre versões, sem comparação de linha.
- A faixa até 3 pp de `dif_mesma_base_pp` conta como falso positivo; quem fica entre 1,5 e 3 pp tem confiança média.

## Arquivos

- `decisoes.csv`: 67 linhas.
- `curva_tolerancia.csv`, `receita_negativa.csv`, `exercicios_reapresentados.csv`.
- `ponte_linhas.parquet`, `ponte_operandos.parquet`, `ponte_nao_dezembro.parquet`, `fonte_cvm_triagem.parquet`, `dfc_triagem.parquet`: intermediários.
- `scripts/`: `ponte.py`, `operandos.py`, `extrair_dfc.py`, `linhas_dfc.py`, `ponte_extras.py`, `casos_extras.py`, `decidir_fco.py`, `exercicios_reapresentados.py`.
