# Revisão v11.2 (05 a 06/10/2026): resposta à reavaliação independente da v11.1

> **Errata e ajuste da v11.3 (06/10/2026, auditoria independente da v11.2).** Os dados desta versão não mudam. (1) A janela da Smiles S.A. de 30/06/2017 começa depois da incorporação (01/07/2017) e sai da principal na [v11.3](../../exports/mestrado_didatico_v11_3_20261006/LEIA_ME_BASE_DIDATICA_V11_3.md) pela identidade do emissor; fica em sensibilidade (`com_continuidade_economica_smiles`). (2) A DFP 2012 da Smiles continua na contagem documental, mas é um exercício parcial e pré-operacional (10/06 a 31/12/2012), com receita e lucro zero: as cinco DFP não são cinco anos completos de operação. (3) A alternativa de +39,27% do GPA em 12/2020 usa a ASAI3 de 01/03/2021 (R$ 71,40, primeiro pregão), e não do corte de 26/02/2021, quando ainda não havia cotação; os +42,52% mantêm a ação recebida até a saída da janela (R$ 73,84 em 31/03/2021).

A [reavaliação independente de 05/10/2026](../auditoria_independente_v11_1_20261005/RELATORIO_AUDITORIA_V11_1.txt) considerou a v11.1 utilizável e deixou cinco pontos para concluir a base. Esta revisão os trata sem mudar critério: lucro obrigatório, financeiras fora, recuperação judicial dentro e mínimo de 20 observações só como cenário. As versões anteriores ficam intactas e tudo o que mudou é gerado pelo programa, com chaves novas desligadas por padrão.

Entrega: [base v11.2](../../exports/mestrado_didatico_v11_2_20261005/LEIA_ME_BASE_DIDATICA_V11_2.md) e [painel v11.2](../../exports/v11_2_20261005/LEIA_ME_V11_2.md).

## Os cinco pontos

| Ponto | O que foi feito | Resultado |
|---|---|---|
| 1. Smiles S.A. original | Tema E21 (identidade, mercado e proventos), painel contábil de uma companhia mais fusão com as 368 da v11, série `SMLE3.B3` | **6 linhas validadas** na base; companhia autônoma, sem juntar emissores |
| 2. Conversões PN → ON | Tema E20 e regra de liquidez `successor_listed_before` no programa; tema E16c para as janelas novas da GPA | **7 linhas validadas** (Ultrapar 2, Eletropaulo 3, GPA 2); 1 candidata pendente (Eletropaulo 30/06/2018) |
| 3. Básico × ampliado na mesma amostra | [comparar_mesma_amostra.py](../estimacao_v11_20261004/comparar_mesma_amostra.py) | Sem ganho validado do ampliado |
| 4. Documentação dos cenários | Marcas, cenários, restrições do Gretl e errata das versões anteriores | Ver abaixo |
| 5. Tratamentos mantidos | Nada alterado | AES Tietê, Celesc, IFCM3, direitos no piso, Fras-le e falsas quebras |

## Temas

Cada correção tem fonte primária ou evidência mecânica conclusiva, mais um verificador adversarial independente (`verificacao.json`). Os três temas tiveram todos os itens confirmados.

| Tema | Pasta | Escopo |
|---|---|---|
| E20 | [evidencias/E20_conversoes_pn_on](evidencias/E20_conversoes_pn_on/LEIA_ME.md) | UGPA4 → UGPA3 (17/08/2011), ELPL4 → ELPL3 (27/11/2017), PCAR4 → PCAR3 (02/03/2020); três janelas que atravessam a troca |
| E21 | [evidencias/E21_smiles_sa](evidencias/E21_smiles_sa/LEIA_ME.md) | Smiles S.A. (CVM 023140): identidade, documentos, candidato SMLE3, 15 proventos em 14 datas ex |
| E16c | [evidencias/E16c_janelas_novas_instrumentos](evidencias/E16c_janelas_novas_instrumentos/LEIA_ME.md) | Duas janelas da GPA (PCAR3) que passam a existir pela ligação: 31/03/2020 e 31/12/2020 |

**Correções do registro de retornos** ([montar_correcoes_v11_2.py](retornos/montar_correcoes_v11_2.py)): 330 (325 herdadas da v11.1, mais as do E20 e do E16c).

| Janela | Antes | Depois | Tipo |
|---|---:|---:|---|
| UGPA4.B3 30/06/2011 | sem retorno | +7,07% | `succession_documental` (fora do período da base) |
| ELPL4.B3 30/09/2017 | sem retorno | +31,11% | `succession_documental` |
| PCAR4.B3 31/12/2019 | sem retorno | −26,12% | `succession_documental` |
| PCAR3.SA 31/03/2020 | +18,00% (Yahoo) | +11,98% | `b3_series` (fator de provento do Yahoo fora de escala) |
| PCAR3.SA 31/12/2020 | +233,71% (Yahoo) | +42,52% | `documental` (cisão da Sendas com entrega de ASAI3; com a ASAI3 do primeiro pregão, 01/03/2021, seria +39,27% [errata v11.3]) |

A última (+233,7%) foi pega pela revisão das janelas novas (E16c): o Yahoo divide a série da PCAR3 por uma constante antes da cisão e não aplica fator.

## Código

- **`successor_listed_before`** em `marketdata/services/formation_panel.py`: coluna opcional do CSV de sucessões. A ON mantém os próprios pregões até a data e, a partir dela, é medida num alias `SÍMBOLO|data` (pregões da PN antes da data mais os da ON depois). `provider_symbol`, seleção e retornos não mudam. A cadeia PCAR5 → PCAR4 (simples, 2011) → PCAR3 (listada, 2020) é aceita.
- **`succession_documental`** ganha fonte própria de preço (`documental_code_succession`), com volume exigido nas duas pontas.
- **`marketdata/services/estimation_preparation.py`:** `inputs.row_flags`, `gretl_export.inadmissible_originals_as_na`, `overlap_report = "split"`, `minimum_observation_scenarios.gretl_common` e `gretl_restrictions_note`. O alias Gretl da marca `janela_apos_cancelamento_registro` é `janela_apos_cancel` (o nome completo passa de 31 caracteres).
- **Testes:** 887 passam (novos: liquidez da ON listada antes da troca, cadeia simples → listada, restrições do mínimo na comum e a nota, chaves da v11.1 da preparação e a fonte `documental_code_succession`).
- Sem a coluna e sem as chaves novas, nada muda: as configurações antigas reproduzem as saídas oficiais.

## Verificações

- **Painel contábil:** as 368 companhias da v11 são idênticas partição a partição nos cinco conjuntos (PIT e reapresentado, integração e reintegrado, e ICPC 09; [conferencia_368.json](../v11_2_20261005/conferencia_368.json)). Painel v11.2: 18.591 linhas, 369 companhias, 19 linhas novas (Smiles); `mudancas_vs_v11` vazio.
- **Lacunas internas:** 31.812 (v11: 31.806), 0 sem causa mapeada.
- **Formação v11.2 sem correções:** 17.708 linhas e 369 companhias. As diferenças contra a v11.1 são só a Smiles (19 linhas) e 12 formações recuperadas pela regra nova (UGPA 4, ELPL 3 e uma mudança de presença, PCAR 4).
- **Alertas de janela:** 11.301 janelas, 11.275 herdadas da v11.1 e 26 refeitas ou novas, nenhuma para revisão.
- **Trava da base v11.1 → v11.2** ([trava_v11_2.json](../../exports/mestrado_didatico_v11_2_20261005/trava_v11_2.json)): entram 13 linhas (6 pela companhia nova e 7 pelas conversões), nenhuma sai e nenhuma fica sem causa. As colunas novas são `continuidade_sem_ponte`, `janela_apos_cancelamento_registro` e `new_v11_2`.
- **Gretl:** `abrir_no_gretl.inp` roda sem erro e as contagens (9.212 linhas, 9.024 na comum, 6 da Smiles, 6.972 de continuidade, 1 após o cancelamento) batem com a preparação.
- **Regressão:** [travas](travas/rodar_travas_v11_2.py): formações v5 a v9, v11-a, v11 e v11.1 (com e sem correções) e bases v4 a v9, v11-a, v11 e v11.1; resultado na seção Travas de regressão, abaixo.

## Travas de regressão

Com o código da v11.2 e sem as chaves novas, as configurações anteriores reproduzem as saídas oficiais: formações v5 a v9, v11-a, v11 e v11.1 (com e sem correções) e bases v4 a v9, v11-a, v11 e v11.1 (o [resultado.json](travas/resultado.json) tem uma entrada por tabela Parquet).

**Exceção conhecida: a formação intermediária v11-a sem correções** (`candidatos_liquidez` e `retornos_formacao`), a mesma da trava da v11.1. A saída oficial foi gravada antes de a Atom/Fictor entrar nos candidatos e nas séries B3; a [conferência](../revisao_v11_1_20261004/travas/conferencia_v11a_sem_correcoes.json) mostra que toda diferença é da Fictor ou da proveniência do arquivo de séries, com preços e retornos iguais. Por isso `todas_identicas` fica `false` no resultado.

**Nota da execução.** O `resultado.json` foi gravado antes da limpeza final do executor. Na limpeza, a remoção de `saida_v11` falhou com `PermissionError` (bloqueio do OneDrive), de modo que o `rodar_travas.err` tem esse traceback e o log não traz a linha JSON final. As pastas `saida_*` foram removidas à mão e os manifestos ficaram em [manifestos](travas/manifestos).

## Ponto 4: documentação dos cenários

| Item | Correção |
|---|---|
| Filtro do Gretl × cenário | O filtro `smpl ... --restrict` só retira as linhas marcadas; o cenário de `sensibilidade.csv` refaz a maturação (quatro observações anteriores utilizáveis) e tem menos linhas. Valores da v11.1: 8.625 × 8.593, 8.775 × 8.716 e 8.939 × 8.864 |
| Mínimo de 20 | `n_firm_main` conta na principal; `n_firm_common` conta dentro da comum. Restrições do Gretl para as duas e, em `sensibilidade.csv`, `minimo_{k}_obs` e `minimo_{k}_obs_comum` |
| Mínimo na avaliação preditiva | Define as companhias com previsão avaliada (só linhas de teste); o treino, os coeficientes e a média usam todo o treino elegível. Docstring e LEIA_ME de `estimar.py` corrigidos |
| Continuidade contábil | Não é erro, é a hipótese de toda série TTM. O cenário sem ela tem 1.412 linhas e 224 companhias, e não zero. Texto corrigido no LEIA_ME da v11.1 e no `montar_marcas_hipoteses.py` |

Erratas nos arquivos da v11.1 (que ficam como estavam, com a nota): [LEIA_ME_BASE_DIDATICA_V11_1.md](../../exports/mestrado_didatico_v11_1_20261004/LEIA_ME_BASE_DIDATICA_V11_1.md), [montar_marcas_hipoteses.py](../revisao_v11_1_20261004/hipoteses/montar_marcas_hipoteses.py) e o [LEIA_ME da estimação](../estimacao_v11_20261004/LEIA_ME.md).

## Decisões a confirmar

1. **DFP 2012 da Smiles** (exercício pré-operacional de 10/06 a 31/12/2012, receita e lucro zero): a regra de contagem de DFP a conta, e a Smiles tem 5 de 5. Pela contagem estrita seriam 4 e ela não passaria. [v11.3: decisão fechada pela auditoria da v11.2: a DFP 2012 fica na contagem, descrita como exercício parcial e pré-operacional; não são cinco anos completos de operação.] Mantida a regra escrita.
2. **Janela da Smiles de 30/06/2017:** começa depois do cancelamento do registro (01/07/2017), com o papel ainda negociado. Entra com a marca `janela_apos_cancelamento_registro` e o cenário `sem_janela_apos_cancelamento`.
3. **Cisão da GPA (31/12/2020):** a distribuição da ASAI3 é valorada pelo preço de saída da janela (+42,52%). Com a ASAI3 do primeiro pregão, 01/03/2021 (R$ 71,40), seria +39,27% [errata v11.3: o texto original dizia corte de 26/02/2021]. A formação não entra na base (lacuna interna de indicador).

## Limitações restantes

- **Candidata pendente:** Eletropaulo 30/06/2018 (quebra de ajuste sem decisão, suspensa).
- **Falsas quebras da série B3 e recoleta da Fras-le:** manutenção futura, sem bloquear.
- **Comparabilidade:** curadoria de eventos societários parcial.
- **Universo:** IMC Holdings continua fora; a AES Tietê (GETI3/4) é de outro emissor e não foi ligada.
- **Memória da regeneração:** a rodada completa das 369 foi interrompida três vezes pelo vigia de memória (piso de 4 GB) e retomada pelos pontos de controle; terminou numa tentativa com 3 processos, sem diferença nos resultados (as 368 saem idênticas).
