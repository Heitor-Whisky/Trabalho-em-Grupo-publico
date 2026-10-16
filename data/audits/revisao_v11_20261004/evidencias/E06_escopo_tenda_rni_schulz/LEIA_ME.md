# E06: escopo individual, Tenda, RNI e Schulz, Padtec

Evidências da revisão v11 (04/10/2026). Tudo aqui é proposta: nada fora desta pasta foi alterado. Os scripts rodam a partir da raiz do projeto, nesta ordem:

1. `a_escopo/01_levantar_55.py`
2. `b_tenda/01_tenda_125703.py`
3. `c_rni_schulz/01_aritmetica_comparativos.py`
4. `baixar_documentos.py`
5. `b_tenda/02_regra_documental.py`
6. `c_rni_schulz/02_proposta_metadado.py`
7. `d_padtec/01_padtec_giro.py`
8. `a_escopo/02_classificar.py`
9. `registrar_fontes_locais.py`
10. `gerar_resultado.py`

## (a) Escopo individual: 55 documentos, 18 companhias

Os 55 documentos são os da categoria `documented_scope_absence`, com 11.927 regras, em `heranca_escopo_final_B_20260926/documentary_control_rules_v2.json`. Neles o quadro consolidado vem só com zeros de preenchimento, e o próprio protocolo explica a ausência.

**Teste de equivalência, janela por janela** (`a_escopo/janelas_restritas.csv`):
- o documento original do período tem só demonstração individual; ou
- a companhia publica consolidado igual ao individual (`cons_vs_ind_18.csv`); ou
- a única controlada foi incorporada antes da janela.

Esse teste se soma à nota revisada do documento.

**Resultado** (`a_escopo/documentos_55_classificados.csv`):

| Grupo | Docs | Companhias | Documentos |
|---|---:|---:|---|
| Nível da observação (decisão `corrigir`) | 10 | 2 | TIM 2024–2025 e Rio Paranapanema 2024–2025: consolidado ausente no período corrente, depois da incorporação da controlada |
| Nível de operando (decisão `pendente`: falta o mecanismo no motor) | 39 | 17 | Comparativos de períodos sem controladas |
| Limitação | 3 | 2 | CELGPAR 124728 e 135185: CelgT alienada durante 2022, data não conferida. Bemobi 97800: balanço consolidado em 30/09/2020, fluxos só individuais |
| NA | 3 | 1 | Movida: a companhia não existia nas janelas e é uma holding |

**Política proposta:** `escopo_proposto.json`, no formato da política de escopo.
- Mantém `schema_version`, `mode` e uma nova `version`, e carrega no `ScopePolicy`.
- Acrescenta duas listas: `documented_consolidated_absence` (nível da observação) e `operand_level_individual_equivalent` (nível de operando).
- O código atual ignora as listas. Para ativá-las:
  - **Nível da observação:** `ScopePolicy.resolve` deve consumir a lista.
  - **Nível de operando:** o motor precisa de um mecanismo novo, porque `KnowledgeQuarters` filtra todas as linhas pelo escopo da observação.

**Efeito esperado** (`a_escopo/efeito_esperado_escopo.csv`), sobre 47 linhas da v9 que usam um dos 55 documentos:
- **5 linhas da TIM candidatas na principal:** formações 2024-06-30, 2024-09-30, 2024-12-31, 2025-03-31 e 2026-03-31.
- **20 linhas de 7 companhias** candidatas só com o mecanismo de operando, como cenário: Petz 4, Locação das Américas 4, CSU 3, Raia 3, TIM 2, Sabesp 2 e Boa Safra 2.
- **As outras 22 linhas não mudam:** 15 continuam excluídas por mercado, 4 são formações anteriores a 03/2013 e 3 vêm de documentos não elegíveis.

**PDFs:** 52 dos 55 PDFs das regras já não estão no disco. A URL e o sha256 continuam nas regras. Os 5 PDFs da TIM com efeito na principal foram baixados de novo do RAD (`fontes/`). Eles confirmam a incorporação da Cozani em 01/04/2023, a frase "não havendo mais empresa controlada" e que, a partir dessa data, "não há mais balanços consolidados".

## (b) Tenda, documento 125703

O 125703 aparece no índice da CVM como DFP, com DT_REFER 2023-03-31. Foi recebido em 2023-05-03, o mesmo dia do ITR 125713.
- **Coluna ÚLTIMO = ITR 1T23:** 906 de 992 linhas iguais. DRE, BPA, DMPL e DVA são idênticos; a DFC tem os mesmos 40 valores, em outra ordem.
- **Coluna PENÚLTIMO = DFP 2022 (124040):** 994 de 1.011 linhas iguais.
- **PDF:** o release do 125703 tem o mesmo sha256 do release do 125713, e as demonstrações diferem em 1 linha de 2.139.

**Regra proposta** (status `pending`): `b_tenda/regra_documental_125703.json`, no envelope do catálogo documental, com um campo novo `changes.exclude_from` que tira o documento de `document_selection` e de `fiscal_year_inference`. A `evidence_available_date` é 2023-05-03.

**Efeito** (`b_tenda/efeito_esperado_tenda.csv`):

| Formação | Hoje (v9) | Com a regra |
|---|---|---|
| 2023-06-30 | Excluída | Candidata (+1) |
| 2023-09-30 | Crescimento de 13,33% (só o trimestre) | 12,71% (6M23/6M22) |
| 2023-12-31 | Crescimento NA | 20,59% (9M23/9M22) |

## (c) RNI 81209 e Schulz 91218

Os 9 testes de cada companhia passam (`c_rni_schulz/testes_aritmeticos.csv`):
- **ITR do exercício:** começam em 01/01.
- **DFC:** o saldo inicial e o final batem com o caixa dos balanços de 31/12. Na Schulz, o caixa é caixa mais aplicações.
- **DFC × DRE:** o lucro da DFC é igual ao da DRE.
- **DMPL:** os saldos batem com o PL.
- **4º trimestre implícito:** 1,01 (RNI) e 1,08 (Schulz) vezes a média trimestral.

Portanto, os comparativos são anuais.

**O que já existe:** as regras de conta já estão aprovadas no catálogo `documentary_metadata_v2.json` (54 para a RNI e 62 para a Schulz), e são conhecidas antes da formação.

**O que falta:**
- corrigir `economic_starts` no inventário de documentos: 2017-12-01 → 2017-01-01 e 2018-01-31 → 2018-01-01. Ver `c_rni_schulz/proposta_metadado.json`;
- 4 linhas DFC 6.02.01 da Schulz, para as quais há regras pendentes propostas.

**Efeito:** os meses do comparativo passam de 1 e 11 para 12, e o alerta de período irregular desliga. O crescimento não muda: −36,97% na RNI e 12,02% na Schulz.

## (d) Padtec

A conta foi reproduzida exatamente: TTM = receita anual de 2016 reapresentada (941.000) + acumulado de 2017 − acumulado de 2016 original. Resultado: −43.848.000 em 2017-03-31 e −96.923.000 em 2017-06-30. Numa só base, o TTM seria 902.000 e 942.000.

**Proposta** (`d_padtec/correcoes_valor.csv`): NA em `asset_turnover_ttm` e `revenue_ttm` nas referências do painel 2017-03-31 e 2017-06-30, correspondentes às formações 2017-06-30 e 2017-09-30.

## Fontes e limitações

**Fontes:** `fontes.json`. Registra os 7 pacotes ENET baixados (cerca de 55 MB em zips) e as cópias locais lidas, todos com sha256.

**Pendências:** estão em `resultado.json`. As principais:
- a política nova muda o `scope_policy_sha256` de todas as observações, e a exportação recusa mistura de políticas: a rodada contábil v11 tem de ser completa, sem reaproveitar só as companhias afetadas;
- o mecanismo de operando;
- os ITR 2026 da TIM, fora dos 55;
- a data da venda da CelgT;
- o giro da Padtec em 2016-12-31, que não é negativo, mas mistura bases.
