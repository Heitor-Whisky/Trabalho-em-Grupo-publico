# Painel de fundamentos v10a (30/09/2026)

Abra [PAINEL_FUNDAMENTOS_MESTRADO_v10a.xlsx](../../../PAINEL_FUNDAMENTOS_MESTRADO_v10a.xlsx), aba **Painel**. O arquivo canônico é [painel_fundamentos.parquet](painel_fundamentos.parquet).

## Base

- Mesmas **277 companhias** e **14.106 observações** trimestrais da v9, de 2011T1 a 2025T4.
- Nenhuma linha foi incluída nem removida.
- As colunas de identidade, liquidez e retornos vêm da v9 sem alteração.
- As colunas contábeis vêm do run v10a, recalculado integralmente a partir dos mesmos insumos congelados da v9.

## O que mudou

**1. Recebimento posterior (A1).** A CVM guarda só a versão sobrevivente de cada documento. Quando um ITR de período anterior foi reapresentado depois do corte (por exemplo, depois do DFP), o Q4 ou o TTM ficava sem operando. Agora a célula é recalculada no primeiro recebimento posterior que a completa.

- **Rastreio:** esses valores ficam marcados em `result_available_from` e em `variables_known_later` / `has_values_known_after_cutoff`.
- **Flag de linha:** `knowledge_date_after_next_observation` indica quando o valor só ficou disponível depois do corte da observação seguinte. Isso acontece em 237 linhas.
- **Uso em estudos de retorno:** exclua essas linhas ou reancore o sinal.

**2. Crescimento entre observações (A3).** São quatro colunas novas: `revenue_ttm_yoy_panel`, `ebit_ttm_yoy_panel`, `net_income_total_ttm_yoy_panel` e `cfo_ttm_yoy_panel`.

- **Fórmula:** TTM publicado em t ÷ TTM publicado em t−4 − 1.
- **Não substituem o YoY no corte:** o `revenue_ttm_yoy` continua na mesma linha.
- **Denominador ≤ 0:** o crescimento fica nulo, com causa `ratio_undefined_nonpositive_denominator`. Isso é comum em EBIT, lucro e FCO.

**3. Ano fiscal fora de dezembro (A4).** A CAMIL (ano fiscal de março a fevereiro) passou a ter trimestres e TTM calculados, com os mesmos controles das demais.

**4. Nenhuma lacuna silenciosa.**

- **Por variável principal:** `__gap` (estado), `__gap_cause` (causa), `__gap_operand` (operando ausente) e `__route_class` (família da rota).
- **Por linha:** `core_internal_gap_count` e `core_internal_gap_variables`.
- **Documentação:** o vocabulário está em [docs/pesquisa/LACUNAS_INTERNAS.md](../../../docs/pesquisa/LACUNAS_INTERNAS.md).

## Resultado contra a v9 (base completa)

| Variável | Disponíveis v9 | Disponíveis v10a | Lacunas internas v9 | Lacunas internas v10a |
|---|---:|---:|---:|---:|
| Receita trimestral | 13.903 | 13.976 | 111 | 74 |
| EBIT trimestral | 13.905 | 13.979 | 110 | 72 |
| Lucro líquido total trimestral | 13.911 | 13.985 | 104 | 66 |
| FCO trimestral | 13.799 | 13.915 | 203 | 123 |
| Receita TTM | 13.243 | 13.332 | 220 | 134 |
| EBIT TTM | 13.238 | 13.335 | 232 | 138 |
| Lucro líquido total TTM | 13.271 | 13.343 | 200 | 131 |
| FCO TTM | 13.132 | 13.228 | 339 | 246 |
| Crescimento da receita no corte | 10.221 | 10.418 | 2.749 | 2.554 |
| Crescimento da receita (painel, novo) | — | 11.662 | — | 291 |

**As quatro variáveis obrigatórias juntas:**

| | v9 | v10a |
|---|---:|---:|
| Células internas, trimestral | 528 | 335 |
| Células internas, TTM | 991 | 649 |
| Companhias sem lacuna interna, trimestral | 158 | 193 |
| Companhias sem lacuna interna, TTM | 160 | 181 |

Todas as lacunas internas restantes têm causa mapeada (`unmapped = 0`). A tabela completa está em [comparacao_v9.csv](comparacao_v9.csv); as causas por variável e trimestre, em [lacunas_taxonomia.csv](lacunas_taxonomia.csv).

## Causas das lacunas internas restantes (4 variáveis obrigatórias, trimestral + TTM)

| Causa principal | Células | Leitura |
|---|---:|---|
| `source_window_never_published` | 363 | O documento era conhecido no corte, mas não publica a janela ou conta. |
| `source_value_null_or_conflict` | 199 | Valor nulo ou conflitante na fonte. |
| `basis_operand_restated` | 153 | Um período-operando foi reapresentado entre documentos. |
| `source_refiled_after_cutoff` | 107 | Reapresentação posterior que o corte adiado não pôde usar (por exemplo, substituiria uma janela já conhecida). |
| `source_document_absent` | 62 | Não há documento do período. |
| demais | 100 | Rótulo, rotas em conflito, restrição documental etc. |

## Verificações

- **Regressão:** com as rotas novas desligadas, o piloto de 12 companhias reproduz a v9 valor a valor (70.668 linhas: valor, motivos, fórmula, rota e disponibilidade).
- **Nenhum valor perdido:** nenhum valor disponível na v9 ficou indisponível.
- **Valores que mudaram:** foram 28 no piloto, todos no nível de arredondamento (diferença relativa ≤ 0,0001 e no máximo R$ 3 mil, dentro da tolerância de 4 unidades de escala). São TTMs que passaram da soma de trimestres aceitos para a rota prioritária do motor.
- **Trava de lacunas contra a v9:** zero falhas. As 26 células da CAMIL que passaram a internas estão justificadas em `data/audits/v10a_20260929/reclassificacoes.csv`.
- **Testes:** 748 testes automatizados passando.

## Não incluído nesta versão

- A dispensa de reapresentação de operando (A2) foi implementada, mas ficou desligada: gerou conflitos entre rotas.
- DFP 2010, lucro da controladora, variante *as-restated*, novos indicadores e validação externa estão nas próximas versões (v10b–v10e).

## Reproduzir

Ver `data/audits/v10a_20260929/` (`run_completo.json`, `policy_B_v10a.json`, `dependency_contract_v10a.json`, `executar_um.sh`) e `entregar.py` nesta pasta.
