# Base didática v11: revisão completa da v9 sobre o painel contábil v11 (04/10/2026)

A v11 é a revisão completa da [base v9](../mestrado_didatico_v9_20261003/LEIA_ME_BASE_DIDATICA_V9.md), aprovada pelo pesquisador no [plano v11](../../../docs/pesquisa/PLANO_V11.md). A partir dela, o painel contábil, a formação e a base didática têm o mesmo número ([correspondência das versões](../../../docs/pesquisa/VERSOES.md)).

**Continuam as regras da v9:**
- lucro obrigatório, financeiras excluídas, históricos muito curtos excluídos, companhias em recuperação judicial incluídas;
- datas de formação comuns;
- papel ON > PN > Unit, com liquidez de 95%;
- modelos básico e ampliado;
- winsorização 1/99 por data;
- construção até 2019 e teste de 2020 em diante.

O mínimo de 20 observações por companhia é cenário, não critério.

Abra [base_gretl.csv](base_gretl.csv) no Gretl ou execute [abrir_no_gretl.inp](abrir_no_gretl.inp) a partir desta pasta. A saída do gretlcli está em [saida_gretl.txt](saida_gretl.txt).

| | v9 | v11 |
|---|---:|---:|
| Datas de formação | 54 (03/2013 a 06/2026) | 54 (03/2013 a 06/2026) |
| Observações | 8.679 | **9.203** |
| Companhias | 277 | **306** |
| Amostra comum (modelo ampliado) | 8.504 | **9.015** |
| Construção / teste | 3.857 / 4.822 | **4.049 / 5.154** |
| Linhas com retorno da série B3 | 1.342 | 1.483 |
| Linhas com retorno corrigido (B3, documental ou OPA) | 19 | 180 |

**Das 8.679 linhas da v9, 8.636 continuam.** Saem 43: 40 por suspensão do retorno e 3 pela regra de liquidez.

As duas etapas estão travadas:
- **v9 → marco v11-a** ([trava_v9.json](../../audits/didatico_v11_20261004/marco_v11a/trava_v9.json)): correções que não dependem da rodada contábil, sobre o painel v10g; 8.733 linhas e 277 companhias;
- **v11-a → v11** ([trava_v11a.json](trava_v11a.json)).

Nas duas, toda linha que entra ou sai e toda célula original que muda tem causa, sem exceção.

## O que muda

### 1. Universo e painel contábil v11
- **32 companhias novas** ([round15](../../research/round15/montar_universo.py)): 12 por correção da contagem de DFP e 20 pela safra 2025. Delas, 28 têm linhas, 266 no total, quase todas no período de teste. Coluna `new_v11` e cenário `sem_novas_v11` (8.937 linhas, 278 companhias).
- **Atom/Fictor** (tema E12): só o regime Atom, de 2020-06-30 a 2024-12-10, por `company_periods`. Tem 13 linhas, com o setor do FCA do período (Holdings sem setor principal, pela regra geral do setor por período).
- **Painel contábil v11** ([LEIA_ME_V11](../v11_20261004/LEIA_ME_V11.md)):
  - catálogo documental v3 (CVC, Padtec e lucros nulos);
  - escopo individual da TIM e do Rio Paranapanema, com a ausência do consolidado documentada;
  - inventário sem o DFP repetido da Tenda;
  - economic_starts de RNI e Schulz.

  Essas mudanças trazem 54 linhas novas de companhias da v9.
- **Mantidas fora** ([mantidas_fora_v11.csv](../../research/round15/mantidas_fora_v11.csv)): Brisanet, Notre Dame Intermédica e Vitru pela regra escrita; Habitasul, com presença medida e 0 linhas mesmo reclassificada; ADH.

### 2. Informação conhecida na formação (D3)
Cada regressora usa o valor conhecido até a formação, inclusive (`feature_knowledge = available_by_signal`), entrando também valores da rota adiada e de versões reapresentadas. Colunas `<variável>_cutoff_mark` (o valor é o do corte do documento) e `<variável>_routes` (a rota usada).

### 3. Retornos
Todas as correções são da [revisão v11](../../audits/revisao_v11_20261004/LEIA_ME.md), com fonte primária ou evidência mecânica conclusiva e verificador adversarial independente. Por tipo:
- **Série de retorno total da B3** (80 linhas na base): falsas ausências de negócio, omissões de proventos pelo Yahoo (E03, E03b e E16), grupamento da JFEN3 e janelas da v9;
- **documental** (87): distribuições sem fator (E02), subscrições pelo preço observado do direito (E10), bonificações não registradas (E03b, Fictor) e reconstruções do E16;
- **OPA em dinheiro** (13): saída de bolsa pelo preço da oferta, como regra geral (E08);
- **suspensão** (92 janelas na formação): sem preço observado utilizável, como direito no piso, valor contingente da OPA ou saída por incorporação com troca de ações. Saem da base.

O retorno original fica em `return_original_3m` e a correção em `return_correction_3m`, com o tipo em `return_correction_type_3m` e a evidência em `return_correction_evidence_3m`. Todas essas colunas vão também ao Gretl.

**Liquidez pela COTAHIST** (tema E14): a presença e o volume médio do filtro de 95% passam a vir dos negócios da B3, com a política de BDI v2 para todas as companhias, e não mais do volume do Yahoo. O preço e as pontas do retorno não mudam.
- **Efeito na formação:** 235 linhas ganham liquidez e nenhuma perde; 22 trocam de papel em 8 companhias (por exemplo, BRKM5 → BRKM3 de 2013 a 2016, pela regra ON > PN). Detalhe em [efeito_liquidez_cotahist](../../audits/formacao_v11_20261004/efeito_liquidez_cotahist/resumo.json).
- **Novas janelas:** as janelas que passam a existir e divergem entre o Yahoo e a B3 foram revisadas pelo E16.

**Sucessões** (E09):
- **GOL:** GOLL4 > GOLL54. A GOL de 30/06/2025 entra com alerta (`janela_reorganizacao_gol`, cenário `sem_gol_20250630`); a de 30/09/2025 entra.
- **Azul:** AZUL4 > AZUL54 > AZUL53 > AZUL3, com a conversão compulsória de classe. A Azul de 30/06/2026 entra.

### 4. Winsorização (D8)
Os limites são calculados só com os valores admissíveis. Os não admissíveis ficam NA na cópia winsorizada, e a coluna `<variável>_admissible` (no Gretl, `<alias>_ok`) marca 0 ou 1.

**Correções de valor** ([correcoes_valor.csv](../../audits/revisao_v11_20261004/correcoes/correcoes_valor.csv)): só NA, nunca imputação. Na Padtec de 2017, o TTM mistura bases e a receita fica negativa; ficam NA o giro, a receita TTM e o FCO TTM.

### 5. Alertas e comparabilidade
- **Alertas por janela** ([alertas_janela_v11](../../audits/revisao_v11_20261004/alertas/alertas_janela_v11.parquet)): os da v9, com as classes novas `corrigido_documental` e `saida_opa_dinheiro`, mais `subscricao_banda_maior_1pp` (cenário `sem_subscricoes_incertas`). `janela_com_alerta`: 854 linhas.
- **Comparabilidade** ([alertas_comparabilidade_v11](../../audits/revisao_v11_20261004/alertas/alertas_comparabilidade_v11.csv)): eventos societários com `data_evento_economico` por fonte primária (temas E13 e E13b, mais TIM e Rio Paranapanema do E06). As bandeiras são `quebra_comparabilidade_crescimento` e `quebra_comparabilidade_nivel`, com a união em `quebra_comparabilidade`: 260 linhas. O cenário `sem_quebra_comparabilidade` tem 8.868 linhas. **A curadoria é ampla, mas parcial**: há saltos de ativo sem evento curado, listados no LEIA_ME da revisão.

### 6. Cenários novos

| Cenário | Observações | Companhias |
|---|---:|---:|
| `sem_novas_v11` | 8.937 | 278 |
| `sem_quebra_comparabilidade` | 8.868 | 302 |
| `sem_gol_20250630` | 9.202 | 306 |
| `sem_subscricoes_incertas` | 9.199 | 306 |
| `minimo_20_obs` / comum | 7.801 / 7.643 | 186 / 183 |
| `minimo_16_obs` / comum | 8.164 / 7.974 | 207 / 202 |
| `demonstracao_anterior_R1` (D5, só sensibilidade) | 9.249 | 306 |
| `demonstracao_anterior_R2` (só sensibilidade) | 9.250 | 306 |

O mínimo de observações é contado na amostra final, ou seja, é informação ex post: serve só como cenário. Na estimação fora da amostra, conte-o apenas no treino. Restrições prontas estão em [restricoes_gretl.inp](restricoes_gretl.inp); os demais cenários, em [sensibilidade.csv](sensibilidade.csv).

**Tempo do retorno.** Numa estimação por janela expansiva, a data t só pode usar linhas com `return_known_date` ≤ formação de t (no Gretl, `ret_known_date`).

## Limitações

- **Comparabilidade:** curadoria parcial (ver acima e o [LEIA_ME da revisão](../../audits/revisao_v11_20261004/LEIA_ME.md)).
- **Sucessões:** nas linhas históricas, a Azul aparece com o rótulo ON (AZUL3) e a GOL como GOLL54; só o rótulo muda. A sucessão CLSC6 > CLSC4 da Celesc, de 2012, não foi ligada e fica para uma v11.1.
- **Janelas sem cobertura:** algumas janelas novas da v11 com subscrição e quebra da série B3 (por exemplo ONCO3 de 30/09/2025 e IFCM3 de 2025 a 2026) não foram cobertas pelo E10 nem pelo E16. Elas ficam marcadas como `sem_comparacao_b3_quebra`.
- **Volume nas correções:** a unidade de volume difere entre os temas (ações ou R$). Só se exige volume positivo.
- **Convenções:** b3_series reinveste o provento no ex; o documental não reinveste.

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"
$py = "$env:USERPROFILE\anaconda3\envs\P314\python.exe"
# painel contábil v11: data/audits/v11_20261004/preparar_v11.py (fontes, fictor, projecao, anexos, piloto), rodada e data/exports/v11_20261004/entregar.py
& $py data/research/serie_b3_sucessoes_v11_20261004/construir.py
& $py data/audits/formacao_v11_20261004/candidatos/aplicar_sucessoes_v11.py
& $py data/audits/formacao_v11_20261004/liquidez_cotahist/montar_volumes.py
& $py -m marketdata.services.formation_panel data/audits/formacao_v11_20261004/formacao_v11_sem_correcoes.json
& $py data/audits/revisao_v11_20261004/retornos/montar_correcoes.py v11
& $py -m marketdata.services.formation_panel data/audits/formacao_v11_20261004/formacao_v11.json
& $py data/audits/revisao_v11_20261004/correcoes/montar_correcoes_valor.py
& $py data/audits/revisao_v11_20261004/alertas/montar_alertas_janela.py v11
& $py data/audits/revisao_v11_20261004/alertas/montar_alertas_comparabilidade.py v11
& $py data/audits/didatico_v11_20261004/preparar_metadados.py
& $py data/audits/didatico_v11_20261004/gerar_config_v11.py v11
& $py -m marketdata prepare-estimation examples/prepare_didactic_panel_v11.json
& $py data/audits/didatico_v11_20261004/trava_v11.py
```

**Travas.** Com o código desta versão e sem as chaves novas, as formações v5 a v9 e as bases v4 a v9 reproduzem todas as tabelas Parquet das saídas oficiais ([resultado](../../audits/revisao_v11_20261004/travas/resultado.json)). A suíte de testes passa por inteiro (877 testes).
