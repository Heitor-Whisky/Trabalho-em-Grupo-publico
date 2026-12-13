# Curadoria de escopo e zerados da v17 (Fase 2, 30/10/2026)

Nenhum dado foi corrigido. Esta pasta traz a lista de entradas de política e de regras para a Fase 3. Os efeitos são **simulados em memória** (etapa `current` do motor, com o lucro conferido na `basic`), sem soma aceita nem conhecimento diferido. A rodada real é quem confirma.

## Critério único

Uma janela recebe entrada quando três coisas valem juntas:

1. Nenhum documento do acervo publicou consolidado não zero naquela janela.
2. Um documento lido diz por que: data da primeira controlada, ou "não existia consolidado", ou comparativo consolidado igual ao individual.
3. A prova existe até o corte da primeira observação que usa a janela.

Depois disso, entra só o que a simulação mostra ser necessário. Faltando qualquer um dos três, fica NA com motivo.

## Categorias

| Categoria | O que significa | Janela | Onde entra |
|---|---|---|---|
| `documented_consolidated_absence` | O documento é só individual: não havia consolidado no período | ÚLTIMO | `operand_level_individual_equivalent`, com `evidence_category` |
| `operand_level_individual_equivalent` | Há consolidado, com comparativo zerado ou ausente, e o individual equivale | PENÚLTIMO (Rio: saldo ÚLTIMO) | `operand_level_individual_equivalent` |
| `regra_zero` | Modelo zerado a anular | qualquer | catálogo, prefixo `MECHANICAL_ZERO_WINDOW_` |

**Atenção:** a lista `documented_consolidated_absence` da política tem outro papel: tira do inventário um consolidado de zeros. Num documento já só individual ela não muda nada. Por isso a janela ÚLTIMO vai na lista de operandos.

**Texto de `basis` para janela ÚLTIMO:** "Janela ÚLTIMO de documento só individual: o consolidado não existia no período (*detalhe do caso*). Não há modelo zerado a anular nem comparativo a substituir; a linha individual do próprio documento entra como operando de observação consolidada posterior, com a marca `scope_operand_individual_equivalent`, só nesta janela e só a partir da data de disponibilidade da prova. Registro em `operand_level_individual_equivalent` com `evidence_category=documented_consolidated_absence`."

## Resultado

| Decisão | Linhas em `decisoes.csv` | Documentos |
|---|---|---|
| entrada, `documented_consolidated_absence` | 10 | 10 |
| entrada, `operand_level_individual_equivalent` | 18 | 14 |
| entrada, regra de escala | 3 | 3 |
| `regra_zero` | 83 | 52 |
| `na_justificado` | 3 | 3 |
| `nao_alterar` | 18 | 18 |

Linhas: **+4 no básico, +26 no ampliado, +14 no mercado** (`linhas_recuperadas.csv`). Uma das +4 é provável, não certa: a Mater Dei da formação 2022-06 depende de sair a marca `mixed_scope_feature`, que a simulação não calcula.

- **As 21 linhas de FCO nulo:** 17 voltam ao ampliado. A CCX ganha o FCO, mas não volta, porque a receita é zero. TIM (2) e Unipar (1) ficam NA.
- **Um operando só:** em quase todas basta a DFP do ano anterior (`FY_prior_DFP`), só no DFC. A soma aceita da DRE não muda.
- **Locamerica:** 65995 mais 73882. A entrada na versão fixada recupera também o crescimento, por isso 64636 fica dispensada.
- **Méliuz:** a entrada 107957 estava correta, mas listava DFC_MD, e o individual está em DFC_MI.
- **Raia 2012:** o critério aceita. O próprio ITR diz que não existia consolidado. O alerta é forte: TTM e crescimento misturam perímetros.
- **Mater Dei:** voltam as formações 2022-03, 2022-06 e 2022-09. A de 2021-12 fica NA: não há balanço em 30/09/2020 para o ativo médio.
- **Zerados:** 596 blocos do detector, sendo 426 já tratados, 163 a anular e 7 falsos positivos (Cobrasma, EQI, Azevedo): a demonstração tem outras linhas não zero. Sem regra anterior são 170 blocos, 57 documentos e 23 companhias; a revisão citava 184 linhas, 62 documentos e 22 companhias, contagem que não reproduzi a partir dos artefatos dela.
- **Rio:** com a entrada de saldo, o ativo de 31/12/2023 vai de 0 a 3,69 bi e o PL de 0 a 1,82 bi. A linha segue fora da base por liquidez.
- **Ativo zero:** CELG Par 2026 é formulário zerado de companhia em liquidação (NA, não zero). Belora e Revee são zero real, pré-operacional.
- **Primeira versão:** 73882, 63891 e 32655 precisam de entrada (crescimento). 99174, da Sendas, não.
- **Escala:** Springer 1T20 com 818 regras. O 2T20 está certo. IGB já tem as regras, mas datadas de 2013: mudam a data, a localização e o motivo, sem regra nova. A prova é do próprio documento: conta 2.03.01 de 41.000 sob UNIDADE e capital de R$ 41.000.000,00 na nota.
- **`origin_methods`:** 3.095 ids nos 13 escopos, não 3.800. Conferi a cobertura contra as origens do painel.

## Arquivos

- `decisoes.csv`, `candidatos_zero.csv`, `linhas_recuperadas.csv`, `operandos_21.csv`.
- Para a Fase 3: `entradas_politica_v17.json`, `regras_zero_v17.json` (966), `regras_fator_v17.json` (818), `ajustes_regras_igb.json`, `origin_methods.json` e `.parquet`.
- `fontes/<caso>/` (433 MB): pacotes do RAD e texto extraído. O `sha256` é da cópia guardada: o RAD remonta o pacote a cada download. Os PDFs saem dos pacotes; a página citada é a do PDF.
- Scripts `e1` a `e15`, `sim.py`, `comum.py`. Rodar `e4_*` com `python -I`.

## Riscos para a Fase 3

1. **Versão:** a entrada vai na versão mais recente no corte do consumidor. 65995 e 102758 não são a versão fixada. Na v1, a simulação não recupera. Espere o alerta `operand_equivalent_on_later_version` em 65995.
2. **Reapresentado:** a Petz lê a v3 (109623), sem entrada. Conferir o FCO do 3T21 nesse painel.
3. **Detector:** roda sobre as candidatas e só vê as contas do dicionário. Use `regras_zero_v17.json`, conferido em todas as contas.
4. **Regra sem entrada apaga valor:** Armac, Smiles Fidelidade e CCX 27002 precisam das duas juntas.
5. **Prefixo:** acrescentar `MECHANICAL_ZERO_WINDOW_` a `prior_year_balance_zero_comparative_rules`. Sem isso, a regra do saldo individual desliga e perdem ROA as linhas da TIM 2022-06 e 2022-09, Auren 2021-12 e CCX 2012-09 a 2013-03. O efeito no ativo médio não foi simulado.
6. **Comparador:** esperar valor para valor em Armac, Smiles Fidelidade e CCX 2013-03.
7. **Piloto:** Altona, Locamerica, Petz, Telebras, Raia, Mater Dei, Armac, CCX, Méliuz, Rio. A soma aceita pode reagir ao FCO novo.
8. **Confiança média:** Telebras (havia investida, sem efeito) e Smiles Fidelidade (perímetro).
9. **CCX:** o FCO de 9M12 tem linhas atípicas. O valor é o do formulário.
10. **Regras de zero:** cobrem só as contas do dicionário (911), que é o que o motor lê; a v16 marcava todas as linhas do bloco. As 55 da CELG usam o mesmo prefixo para ficar sob a chave da Fase 1, mas não vêm do detector: são do escopo individual, com `reason` próprio.
