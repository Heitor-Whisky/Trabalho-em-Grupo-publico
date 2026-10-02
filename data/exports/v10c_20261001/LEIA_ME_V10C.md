# Painel de fundamentos v10c (01/10/2026)

O arquivo canônico é [painel_fundamentos.parquet](painel_fundamentos.parquet). O Excel saiu na [limpeza de 02/10/2026](../../maintenance/limpeza_20261002b/LEIA_ME.md); para refazê-lo, rode `python -m marketdata.exporting.documented data/exports/v10c_20261001/exportacao_documentada.json`.

São as mesmas 277 companhias e 14.106 observações (2011T1–2025T4) da [v10b](../v10b_20260930/LEIA_ME_V10B.md). **Os valores point-in-time (PIT) da v10b não mudam:** o script de entrega confere coluna a coluna. A v10c só acrescenta colunas e arquivos.

## O que mudou

**1. Variante reapresentada (*as-restated*).** Para cada janela exata vale o valor mais recente publicado pela companhia até um corte fixo (24/08/2026), inclusive os comparativos reapresentados em documentos posteriores. No PIT, ao contrário, vale o que era conhecido no corte de cada observação.
- **No painel PIT:** 20 colunas `<variável>_restated`, para as obrigatórias (receita, EBIT, lucros, FCO; trimestre e TTM), crescimento da receita, ativo, PL, dívida, dívida líquida, EBITDA, Capex e FCL.
- **Painel reapresentado completo:** [painel_reapresentado.parquet](painel_reapresentado.parquet), com 15.194 linhas e coluna `vintage = as_restated`. São as 14.106 chaves do PIT mais 1.088 trimestres publicados só como comparativos (847 de 2010 e 241 de 2011–2020). As colunas `__gap` dele vêm do diagnóstico da própria variante.
- **Data de disponibilidade:** cada valor reapresentado traz `result_available_from`, o recebimento mais tardio entre os documentos usados, e a lista dos documentos de origem.
- **Comparação célula a célula:** [pit_vs_reapresentado.parquet](pit_vs_reapresentado.parquet), com `restated_available_from` e `restated_documents`. O resumo está em [pit_vs_reapresentado_resumo](pit_vs_reapresentado_resumo.csv) e na aba **PIT x reapresentado** do Excel.

**2. Lucro da controladora pelo ICPC 09, em coluna separada.**
- **Colunas:** `net_income_owners_icpc09_quarter` e `_ttm` trazem o lucro líquido do escopo individual, que pelo ICPC 09 deve igualar o lucro consolidado atribuído aos controladores.
- **Concordância:** a flag `icpc09_agreement_*` compara com a coluna oficial: `concorda` (até R$ 4 mil), `diverge`, `sem_oficial` ou `sem_icpc09`.
- **A coluna oficial `net_income_owners_*` não é preenchida com ela.** O resumo está em [icpc09_concordancia.csv](icpc09_concordancia.csv).

**3. Crescimento comparável, sem misturar bases contábeis.** Cada documento da CVM traz o ano corrente e só **um** ano comparativo. Quando uma companhia reapresenta um ano numa base nova, o ano anterior a ele nunca é publicado nessa base. Dividir dois níveis de documentos diferentes pode, então, comparar bases diferentes.
- **Exemplo, CEMIG 2012:**
  - receita TTM 2012 reapresentada no DFP 2013 = 14,1 bi, contra 15,7 bi de 2011 na base antiga: −10,2%, que é artefato da mudança de base;
  - no próprio DFP 2012, na mesma base: **+17,2%**.
- **`revenue_ttm_yoy_single_basis`:** o crescimento da receita em base única. Usa:
  - primeiro, o crescimento reapresentado com base verificada (`__basis = reapresentada`);
  - senão, o crescimento no corte do PIT, calculado na base do documento da época (`original_no_corte`);
  - nunca níveis de bases diferentes.

  A coluna `__fallback_reason` diz por que o reapresentado não foi usado: `reapresentado_sem_base_verificada` ou `reapresentacao_tardia_do_documento` (ver Limites). São 11.029 valores, mais que o crescimento no corte do PIT (10.442) ou do reapresentado (10.063):

| Base usada | Valores |
|---|---:|
| reapresentada | 10.035 |
| original_no_corte, reapresentado sem base verificada | 986 |
| original_no_corte, reapresentação tardia do documento | 8 |
| sem valor | 3.077 |

- **Exemplo do caso típico, Lojas Americanas 2012:** o DFP 2012 reapresentou 2011. O crescimento correto (2012 contra o 2011 reapresentado, no mesmo documento) é 13,6%, e é o que esta coluna traz. O crescimento entre observações do PIT dá 11,1%, porque divide pelo 2011 original.
- **`revenue_ttm_yoy_panel_restated__basis_alert`:** marca os 2.545 valores do crescimento do painel reapresentado (de 12.545) cuja base não foi verificada. Nos outros 10.000, ele é idêntico ao crescimento no corte reapresentado.
- **`<var>_ttm_yoy_panel__prior_restated` e `__prior_restatement_pct`:** dizem se o TTM do ano anterior usado no crescimento do painel do PIT foi reapresentado depois e em quanto, para receita, EBIT, lucro líquido total e FCO. Nesses casos a taxa pode misturar bases. Na receita, a marca pega 219 dos 221 casos em que o crescimento do painel difere do crescimento no corte em mais de 2 p.p.

| Crescimento do painel (PIT) | Avaliados | Ano anterior reapresentado | Reapresentação > 2% | > 10% |
|---|---:|---:|---:|---:|
| Receita | 12.195 | 2.114 | 1.078 | 442 |
| EBIT | 10.561 | 2.059 | 1.254 | 556 |
| Lucro líquido total | 9.347 | 1.110 | 685 | 343 |
| FCO | 9.948 | 2.924 | 1.902 | 1.087 |

## Quando usar cada variante

- **PIT (colunas principais):** para regressões de retorno e qualquer sinal que precise ter sido conhecido na data. É também o valor absoluto como foi apresentado na época.
- **Reapresentada (`*_restated`):** para **níveis** comparáveis entre anos, por exemplo descrever margens ou comparar tamanhos. **Nunca para prever retornos:** o valor pode ter sido publicado anos depois (`result_available_from`).
- **Crescimento:** use `revenue_ttm_yoy_single_basis`. Não divida `*_ttm_restated` de t pelo de t−4 por conta própria. Nos crescimentos entre observações (`*_ttm_yoy_panel`), confira `__prior_restated`.

## Resultado

Comparação nas mesmas 14.106 chaves do PIT; as 1.088 chaves extras do reapresentado ficam fora. "Igual" significa diferença de até R$ 4 mil (ou relativa ≤ 1e-9 nas razões).

| Variável | Iguais | Reapresentados | Mediana da diferença | Só PIT | Só reapresentado | Disponíveis PIT → reapr. | Lacunas internas PIT → reapr. |
|---|---:|---:|---:|---:|---:|---:|---:|
| Receita trimestral | 12.524 | 1.440 | 4,1% | 13 | 80 | 13.977 → 14.044 | 73 → 53 |
| EBIT trimestral | 12.363 | 1.600 | 7,9% | 17 | 76 | 13.980 → 14.039 | 71 → 58 |
| Lucro líquido total trimestral | 13.075 | 891 | 11,5% | 20 | 76 | 13.986 → 14.042 | 65 → 55 |
| Lucro da controladora trimestral | 10.296 | 619 | 14,7% | 94 | 141 | 11.009 → 11.056 | 558 → 537 |
| FCO trimestral | 11.125 | 2.763 | 12,0% | 28 | 118 | 13.916 → 14.006 | 122 → 74 |
| Receita TTM | 11.655 | 2.223 | 2,2% | 29 | 115 | 13.907 → 13.993 | 145 → 89 |
| EBIT TTM | 11.249 | 2.617 | 4,0% | 50 | 109 | 13.916 → 13.975 | 150 → 114 |
| Lucro líquido total TTM | 12.219 | 1.670 | 5,3% | 40 | 90 | 13.929 → 13.979 | 138 → 110 |
| Lucro da controladora TTM | 9.549 | 1.171 | 5,3% | 114 | 152 | 10.834 → 10.872 | 671 → 671 |
| FCO TTM | 9.799 | 3.964 | 6,3% | 52 | 175 | 13.815 → 13.938 | 240 → 147 |
| Crescimento da receita (painel) | 8.996 | 3.157 | 20,1% | 56 | 392 | 12.209 → 12.545 | 324 → 402 |
| Crescimento da receita no corte | 9.391 | 65 | 0,0% | 986 | 607 | 10.442 → 10.063 | 2.534 → 3.353 |
| EBITDA TTM | 6.209 | 884 | 2,4% | 546 | 374 | — | — |
| EBITDA estimado TTM | 8.863 | 2.011 | 2,8% | 467 | 357 | — | — |
| Capex TTM | 3.725 | 338 | 4,5% | 126 | 271 | — | — |
| FCL TTM | 2.985 | 1.060 | 8,7% | 126 | 285 | — | — |
| Ativo total | 13.656 | 415 | 1,0% | 2 | 4 | — | — |
| PL total | 13.846 | 231 | 2,2% | 2 | 2 | — | — |
| Dívida financeira identificada | 13.905 | 175 | 3,4% | 3 | 3 | — | — |
| Dívida líquida identificada | 13.581 | 255 | 7,4% | 8 | 3 | — | — |

**Leitura.**
- **Variáveis obrigatórias:** em todas, o reapresentado tem mais valores e menos lacunas internas que o PIT, e o lucro da controladora TTM fica igual. Por exemplo, as lacunas da receita TTM caem de 145 para 89 e as do FCO TTM, de 240 para 147. Mudam com a reapresentação de 6% (lucro da controladora trimestral) a 29% (FCO TTM) dos valores obrigatórios presentes nas duas variantes.
- **Crescimento da receita no corte (`revenue_ttm_yoy_restated`):** perde 986 valores e ganha 607. Nos 986 perdidos, o ano corrente foi reapresentado numa base nova e o ano anterior não existe nessa base (a CEMIG 2012 é um deles). A causa principal é de base contábil:
  - operando reapresentado: 647;
  - sobreposição incompatível: 302;
  - outras: 37.

  O nulo está correto. Para esses casos, `revenue_ttm_yoy_single_basis` traz o crescimento na base original. Onde o reapresentado existe, só 65 valores diferem do PIT.
- **Crescimento da receita (painel):** ganha 336 valores, mas 2.545 deles misturam ou podem misturar bases (`__basis_alert`). As lacunas internas sobem de 324 para 402 pelo mesmo padrão de recuperação parcial da v10b: uma ausência que era inicial ou final passa a ser interna.
- **EBITDA, Capex e FCL:** estão fora do diagnóstico de lacunas. Perdem valores em parte das chaves e ganham em outras.
  - **EBITDA TTM:** nas 546 perdas, os motivos mais frequentes são:
    - base comparável incompatível: 209;
    - DVA não reconciliada na versão mais nova: 148;
    - escopo de operações continuadas: 121;
    - D&A de construção própria: 86.
  - **Capex e FCL:** nas 126 perdas, os motivos mais frequentes são base comparável (57 no Capex, 55 no FCL) e contexto de base insuficiente (51).

**ICPC 09 × lucro da controladora oficial**

| Janela | Concorda | Diverge | Sem oficial | Sem ICPC 09 | Concordância onde há os dois |
|---|---:|---:|---:|---:|---:|
| Trimestre | 10.340 | 653 | 3.012 | 101 | 94,1% |
| TTM | 9.629 | 870 | 2.984 | 623 | 91,7% |

As cerca de 3 mil linhas `sem_oficial` são em grande parte as atribuições preenchidas com zero que o controle de identidade rejeita. Ali o ICPC 09 oferece um valor alternativo, rotulado. Use-o só como sensibilidade, já que a concordância medida não atingiu os 98% combinados.

## Verificações

| Trava | Resultado |
|---|---|
| Valores PIT da v10b inalterados (todas as colunas, 14.106 linhas) | ok |
| Todo valor reapresentado com `vintage`, `result_available_from` e documentos de origem (247.344 valores) | ok |
| Toda chave PIT com linha no reapresentado | ok |
| Lacunas internas do reapresentado com causa mapeada (12.727 em todas as chaves, inclusive 2010) | ok, `unmapped = 0` |
| Lacunas internas reapresentado ≤ PIT, nas chaves comuns | ok em 10 de 12 variáveis diagnosticadas; **falha** no crescimento da receita no corte e no do painel. É esperado: o ano anterior não existe na base nova, e o crescimento em base única cobre esses casos |
| Crescimento em base única nunca divide níveis de bases diferentes | ok: cada valor vem do reapresentado com base verificada ou do PIT no corte |
| Testes automatizados | 759 passando |

## Limites

- **Uma versão por documento.** Os dados abertos da CVM guardam só a última versão de cada documento. Por isso "o mais recente" é o mais recente *sobrevivente*, e reapresentações dentro do mesmo documento (versão 2 sobre versão 1) não aparecem como diferença.
- **Controles mantidos na versão mais nova.** Se a versão mais nova de uma janela está restrita pelos controles (conta não verificada, conflito, DVA não reconciliada), o valor reapresentado fica nulo. Ele não volta para a versão anterior.
- **Achados documentais.** Os achados documentais vinculados ao documento da observação não são aplicados no modo reapresentado.
- **TTM nos trimestres 1 a 3 do ano de transição.** O crescimento do TTM do 1º tri de 2012 contra o do 1º tri de 2011 exigiria os trimestres de 2010 na base nova, que nenhum documento traz. Nesses trimestres, a base única fica com o crescimento da base original, quando o PIT o tem.
  - **Medidas que existem na mesma base:** o crescimento do trimestre contra o mesmo trimestre do ano anterior e o do acumulado no ano, ambos do mesmo ITR.
  - **Situação:** ainda não são variáveis do painel; estão previstas para a v10d.
- **Reapresentação tardia do próprio documento.** Em 46 documentos (35 companhias), a versão sobrevivente foi arquivada depois do documento do ano seguinte.
  - **Exemplo:** o DFP 2011 da São Paulo Turismo, reapresentado em setembro de 2014, depois do DFP 2012.
  - **Efeito:** a regra "vence o mais recente" usa esse documento no nível reapresentado.
  - **Na base única:** o crescimento reapresentado só é descartado quando muda a taxa (8 valores, 2 deles com mais de 2 p.p.; na São Paulo Turismo, −0,9% contra +3,7% no DFP 2012). Há ainda 20 valores sem crescimento no corte do PIT, que ficam nulos.
  - **Pendente:** a verificação de base do motor não pegou esse caso; a causa será investigada na v10d.
- **Crescimento verificado só na receita.** EBIT, lucro e FCO têm hoje só o crescimento entre observações, com a marca `__prior_restated`, mas sem verificação de base no motor. O crescimento verificado para eles está previsto para a v10d.
- **Abas do Excel.** As abas Cobertura, Lacunas e Comparação descrevem o PIT, como na v10b. A variante reapresentada está nas colunas `*_restated` e na aba PIT x reapresentado.

## Reproduzir

A rodada reapresentada completa desta versão (`restated_completo`) foi removida em 02/10/2026, substituída pela da v10d; ver data/maintenance/limpeza_20261002/LEIA_ME.md. Ela pode ser refeita com as configurações abaixo.

Ver `data/audits/v10c_20261001/`:
- `executar.sh restated completo`, que roda regeneração, reintegração e lacunas, com `run_restated_completo.json`, `reintegrar_restated_completo.json` e `lacunas_restated_completo.json`;
- `executar.sh icpc09 completo`, com `run_icpc09_completo.json` e `dictionary_icpc09_individual.json`.

Nesta pasta, `entregar.py`; depois, `python -m marketdata.exporting.documented data/exports/v10c_20261001/exportacao_documentada.json`. O run reapresentado completo ocupa cerca de 19 GB.
