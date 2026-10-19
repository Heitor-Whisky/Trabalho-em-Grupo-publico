# Base didática v11.2: revisão final da v11.1 (05 a 06/10/2026)

> **Errata e ajuste da v11.3 (06/10/2026, auditoria independente da v11.2).** Os dados desta versão não mudam. (1) A janela da Smiles S.A. de 30/06/2017 começa depois da incorporação (01/07/2017) e sai da principal na [v11.3](../mestrado_didatico_v11_3_20261006/LEIA_ME_BASE_DIDATICA_V11_3.md) pela identidade do emissor; fica em sensibilidade (`com_continuidade_economica_smiles`). (2) A DFP 2012 da Smiles continua na contagem documental, mas é um exercício parcial e pré-operacional (10/06 a 31/12/2012), com receita e lucro zero: as cinco DFP não são cinco anos completos de operação. (3) A alternativa de +39,27% do GPA em 12/2020 usa a ASAI3 de 01/03/2021 (R$ 71,40, primeiro pregão), e não do corte de 26/02/2021, quando ainda não havia cotação; os +42,52% mantêm a ação recebida até a saída da janela (R$ 73,84 em 31/03/2021).

A v11.2 é a [base v11.1](../mestrado_didatico_v11_1_20261004/LEIA_ME_BASE_DIDATICA_V11_1.md) com os cinco pontos da [reavaliação independente de 05/10/2026](../../audits/auditoria_independente_v11_1_20261005/RELATORIO_AUDITORIA_V11_1.txt), que já a considerava utilizável. As evidências, os vereditos e as pendências estão no [LEIA_ME da revisão v11.2](../../audits/revisao_v11_2_20261005/LEIA_ME.md). O painel contábil v11.2 é o v11 mais a Smiles S.A. original ([painel v11.2](../v11_2_20261005/LEIA_ME_V11_2.md)).

**Continuam as regras da v11 e da v11.1:**
- lucro obrigatório, financeiras excluídas, históricos muito curtos excluídos, companhias em recuperação judicial incluídas;
- datas de formação comuns;
- papel ON > PN > Unit, com liquidez de 95% medida nos negócios da B3;
- modelos básico e ampliado;
- winsorização 1/99 por data, só com valores admissíveis;
- construção até 2019 e teste de 2020 em diante.

O mínimo de 20 observações por companhia continua só como cenário, não critério. Nenhum critério foi mudado para favorecer resultado econométrico.

Abra [base_gretl.csv](base_gretl.csv) no Gretl ou execute [abrir_no_gretl.inp](abrir_no_gretl.inp) a partir desta pasta. A saída do gretlcli está em [saida_gretl.txt](saida_gretl.txt) e as contagens batem com a preparação.

| | v11.1 | v11.2 |
|---|---:|---:|
| Datas de formação | 54 (03/2013 a 06/2026) | 54 (03/2013 a 06/2026) |
| Observações | 9.199 | **9.212** (+13) |
| Companhias | 306 | **307** |
| Amostra comum (modelo ampliado) | 9.011 / 303 | **9.024 / 304** |
| Construção / teste | 4.046 / 5.153 | **4.058 / 5.154** |
| Linhas com retorno da série B3 | 1.475 | 1.484 |
| Linhas com retorno de sucessão de código (`succession_documental`) | 2 | 4 |
| Janelas suspensas | 96 | 96 |

## Ganhos validados e candidatos pendentes

O ganho só é contado depois de passar por todos os filtros: indicadores admissíveis, liquidez, maturação (quatro observações anteriores utilizáveis) e retorno observado. A [trava v11.1 → v11.2](trava_v11_2.json) atribui uma causa a cada linha e a cada célula que muda ([linhas](trava_v11_2_linhas.csv)).

**Entram 13 linhas e nenhuma sai. Das 9.199 linhas da v11.1, todas continuam.**

| Ponto | Candidatas nominais | Ganho validado na base | Observação |
|---|---:|---:|---|
| 1. Smiles S.A. (CVM 023140) | até 9 (pedido) | **6** | Formações de 31/03/2016 a 30/06/2017. Dez formações têm retorno medido; 4 caem por maturação (`insufficient_prior_history`: 30/06 e 30/09/2014, 31/03 e 31/12/2015). O ROA fica em branco nas referências 09/2014, 03/2015 e 06/2015 (sem média do ativo do ano anterior no mesmo escopo) |
| 2. Ultrapar (UGPA4 → UGPA3, 17/08/2011) | até 2 | **2** | 31/03 e 30/06/2013. As formações de 31/03 a 31/12/2012 passam a ter retorno observado, mas caem por maturação (`insufficient_prior_history`); as de 2011 não têm indicador. Elas só dão a história que torna 2013 madura |
| 2. Eletropaulo (ELPL4 → ELPL3, 27/11/2017) | até 4 | **3** | 30/09/2017 (a janela que atravessa a troca, +31,11%), 31/12/2017 e 31/03/2018 |
| 2. GPA (PCAR4 → PCAR3, 02/03/2020) | até 2 | **2** | 31/12/2019 (a janela que atravessa a troca, −26,12%) e 31/03/2020 (+11,98% pela série B3). As formações de 30/06, 30/09 e 31/12/2020 passam a ter instrumento, mas ficam fora por indicador (`feature_not_known_at_signal` e `core_internal_gap_in_feature`) |

**Candidata pendente: Eletropaulo, 30/06/2018.** A janela de retorno tem quebra de ajuste sem decisão (`adjustment_break_in_window`) e fica suspensa, como as outras do mesmo tipo (melhoria das falsas quebras, que não bloqueia a base). Se for resolvida, a base ganha 1 linha; o programa não a conta.

**Da Smiles:** a 31/03/2016 a 30/06/2017 são 6 linhas, e a janela de 30/06/2017 tem a marca `janela_apos_cancelamento_registro` e o cenário `sem_janela_apos_cancelamento` (o registro foi cancelado em 01/07/2017 e o papel seguiu negociado até 20/10/2017). A janela de 30/09/2017 não tem ponta de saída: o último pregão do SMLE3 foi 20/10/2017.

## O que muda

### 1. Smiles S.A. original (tema E21)
Companhia autônoma, sem juntar emissores: a Smiles S.A. (CVM 023140, CNPJ 15.912.764/0001-20, SMLE3) e a Smiles Fidelidade (CVM 024252) continuam separadas. A 023140 foi incorporada pela 024252 em 01/07/2017, 1 ON por 1 ON.
- **Contabilidade:** 5 DFP (2012 a 2016; a de 2012 é parcial e pré-operacional, com receita e lucro zero) e 5 anos de ITR (2013 a 2017) próprios, pela rodada de uma companhia mais a fusão com as 368 da v11 (as 368 saem idênticas; ver o [painel](../v11_2_20261005/LEIA_ME_V11_2.md)).
- **Preço:** o Yahoo não tem o SMLE3 (404). A série é a B3 total return (`SMLE3.B3`), com 15 proventos em dinheiro documentados em 14 datas ex (a B3 não os devolve).
- **Sem dupla contagem:** a 024252 não tem linha nas formações de 2015 a 2017.
- **Decisão a confirmar:** a DFP 2012 (10/06 a 31/12/2012, pré-operacional) tem receita e lucro zero. A regra de contagem de DFP a conta (5 de 5). Pela contagem estrita seriam 4 e a Smiles não passaria. Mantida a regra escrita; a decisão é do pesquisador.

### 2. Conversões PN → ON com a ON já listada (tema E20)
Três conversões compulsórias de toda a PN em ON, 1 para 1, com a ON já negociando antes da troca: Ultrapar (17/08/2011), Eletropaulo (27/11/2017) e GPA (02/03/2020). Datas e proporção pelos fatos relevantes (protocolos 299526, 587312 e 740566, conferidos pelo sha256).
- **Regra nova de liquidez** (`inputs.liquidity_successions`, coluna `successor_listed_before`): antes da data, a ON usa os próprios pregões; a partir dela, usa os pregões da PN antes da data mais os da ON depois (uma série de alias `SÍMBOLO|data`). O papel escolhido, os preços e os retornos não mudam. Sem a coluna, nada muda e as configurações antigas reproduzem as saídas oficiais.
- **Janelas que atravessam a troca** (`succession_documental`): a entrada é a da PN, a saída é a da ON vezes a proporção, mais os proventos em caixa. UGPA 30/06/2011 +7,07% (fora do período da base), ELPL 30/09/2017 +31,11% e PCAR 31/12/2019 −26,12%. Cada uma tem verificador independente.
- **Janelas novas da GPA** (E16c): 31/03/2020 tinha +18,00% no Yahoo e passa a **+11,98%** (provento do Yahoo fora de escala; série B3). 31/12/2020 tinha +233,71% e passa a **+42,52%** (cisão da Sendas com entrega de ASAI3 sem fator no Yahoo; reconstrução documental; com a ASAI3 do primeiro pregão, 01/03/2021 (R$ 71,40), seria +39,27% [errata v11.3: o texto original dizia corte de 26/02/2021]). Essa formação não entra na base (lacuna interna de indicador, `core_internal_gap_in_feature`), mas a correção fica no registro de retornos.
- **Sem conversão com a ON já listada nas outras companhias:** a varredura do E19 só achou esses três casos.

### 3. Comparação do básico e do ampliado na mesma amostra
[comparar_mesma_amostra.py](../../audits/estimacao_v11_20261004/comparar_mesma_amostra.py): mesma amostra (`complete_ampliado`), mesmo treino e teste em cada data, mesmo alvo winsorizado e uma só média histórica de referência; só informação disponível em cada formação; o mínimo de observações nas duas formas (só no teste e no treino e no teste). Resultado em [v11_2_mesma_amostra](../../audits/estimacao_v11_20261004/v11_2_mesma_amostra/resumo.json) e no [LEIA_ME da estimação](../../audits/estimacao_v11_20261004/LEIA_ME.md):
- variação do R² fora da amostra entre −0,46 e +0,18 ponto percentual;
- Diebold-Mariano sem rejeição em nenhuma das 60 linhas (p mínimo 0,08);
- Clark-West unilateral abaixo de 0,05 só em duas linhas (efeitos fixos, excesso sobre o Ibovespa, mínimo 0), com DM p de 0,44 e 0,52: não sustenta ganho.

**Não há ganho validado do ampliado sobre o básico.**

### 4. Documentação dos cenários (errata das versões anteriores)
- **Restrição do Gretl × cenário.** Os filtros `smpl ... --restrict` de [restricoes_gretl.inp](restricoes_gretl.inp) e do `abrir_no_gretl.inp` só retiram as linhas marcadas e **não refazem a maturação**. Os cenários de [sensibilidade.csv](sensibilidade.csv) refazem a maturação e têm menos linhas. Na v11.1: `sem_individual_presumido` 8.625 no filtro e 8.593 no cenário; `sem_ttm_trimestres_aceitos` 8.775 e 8.716; `sem_quebra_comparabilidade` 8.939 e 8.864. Para reproduzir um cenário use `sensibilidade.csv`.
- **Mínimo de 20 contado em duas amostras.** `n_firm_main` conta na amostra principal; `n_firm_common` conta dentro da amostra comum (`complete_expanded == 1`). Na v11.2: `minimo_20_obs` 7.816 linhas e 186 companhias na principal; na comum, 7.681 e 185 contando na principal (`minimo_20_obs_principal_na_comum`) e 7.658 e 183 contando dentro da comum (`minimo_20_obs_comum`). As restrições do Gretl para as duas estão em `restricoes_gretl.inp` (chave `minimum_observation_scenarios.gretl_common`).
- **Mínimo na avaliação preditiva.** O mínimo histórico de `estimar.py` define quais companhias têm previsão avaliada (só as linhas de teste); o treino, os coeficientes e a média usam todo o treino elegível. Não é a mesma restrição dos cenários, que retiram a companhia também da estimação. A versão com treino e teste restritos está na comparação na mesma amostra.
- **Hipótese de continuidade contábil entre documentos sem ponte.** É a hipótese de toda série TTM construída de documentos sucessivos, não um erro. A afirmação da v11.1 de que "um cenário sem ela não teria amostra" estava errada: a marca `continuidade_sem_ponte` (6.972 linhas) e o cenário `sem_continuidade_sem_ponte` dão **1.412 linhas e 224 companhias** depois da maturação (a auditoria independente reconstruía cerca de 1.410 e 224). A amostra cairia muito e mudaria de composição, mas não se anularia. Cenário só de sensibilidade.

### 5. Tratamentos mantidos
- 15 linhas da AES Tietê retiradas (identidade: GETI3/4 são da AES Tietê S.A., CVM 18350);
- Celesc 30/09/2013 em −3,31% (série B3), com o valor em caixa de −2,84% documentado;
- IFCM3 31/12/2024 corrigido, com a marca `subscricao_banda_maior_1pp` e o cenário `sem_subscricoes_incertas`;
- direitos no piso com impacto até 1 pp na amostra principal;
- recoleta da Fras-le e melhoria das falsas quebras: manutenção futura, sem bloquear.

## Hipóteses declaradas (marcas por linha e cenários)

| Hipótese | Linhas na base | Coluna / cenário |
|---|---:|---|
| Individual usado porque o inventário não tem consolidado (ausência de controladas presumida) | 577 | `individual_presumido` / `sem_individual_presumido`: 8.601 linhas, 293 companhias |
| Individual equivalente por documento | 5 | `individual_documentado` (sem cenário) |
| Lucro TTM do ROA com quatro trimestres aceitos de cortes ou versões diferentes | 426 | `ttm_trimestres_aceitos` / `sem_ttm_trimestres_aceitos`: 8.727 linhas, 307 companhias |
| Continuidade da base contábil entre documentos sem ponte (lucro TTM) | 6.972 | `continuidade_sem_ponte` / `sem_continuidade_sem_ponte`: 1.412 linhas, 224 companhias (só sensibilidade) |
| Janela de retorno depois do cancelamento do registro do emissor | 1 | `janela_apos_cancelamento_registro` / `sem_janela_apos_cancelamento`: 9.211 linhas, 307 companhias |

## Histórico por companhia e mínimo de 20 observações

Contagem ex post na amostra principal ([impacto_minimo_20](../../audits/didatico_v11_2_20261005/impacto_minimo_20.json)):

| Mínimo | Linhas | Companhias | Construção | Teste | Amostra comum (linhas / companhias) | Companhias novas da v11 |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 9.212 | 307 | 4.058 | 5.154 | 9.024 / 304 | 28 |
| 8 | 9.110 | 284 | 4.031 | 5.079 | 8.925 / 281 | 19 |
| 16 | 8.160 | 206 | 3.908 | 4.252 | 7.992 / 204 | 0 |
| 20 | 7.816 | 186 | 3.832 | 3.984 | 7.681 / 185 | 0 |

Há 121 companhias com menos de 20 linhas (1.396 linhas); 91 começam em 2020 ou depois. Cedro Cachoeira e Afluente Transmissão têm uma só linha cada.

## Cenários

| Cenário | Observações | Companhias |
|---|---:|---:|
| `sem_novas_v11` | 8.949 | 279 |
| `sem_novas_v11_2` (Smiles) | 9.206 | 306 |
| `sem_quebra_comparabilidade` | 8.875 | 303 |
| `sem_janelas_com_alerta` | 8.478 | 303 |
| `sem_gol_20250630` | 9.211 | 307 |
| `sem_subscricoes_incertas` | 9.207 | 307 |
| `sem_individual_presumido` | 8.601 | 293 |
| `sem_ttm_trimestres_aceitos` | 8.727 | 307 |
| `sem_continuidade_sem_ponte` (novo, só sensibilidade) | 1.412 | 224 |
| `sem_janela_apos_cancelamento` (novo) | 9.211 | 307 |
| `minimo_20_obs` / comum | 7.816 / 7.658 | 186 / 183 |
| `minimo_16_obs` / comum | 8.160 / 7.970 | 206 / 201 |

Os demais estão em [sensibilidade.csv](sensibilidade.csv). Numa estimação por janela expansiva, a data t só pode usar linhas com `return_known_date` ≤ formação de t (no Gretl, `ret_known_date`).

## Limitações

- **Comparabilidade:** a curadoria de eventos societários continua parcial.
- **Cenário sem a hipótese de continuidade:** ele existe só para sensibilidade e tem 1.412 linhas; não é uma base alternativa de trabalho.
- **Eletropaulo 30/06/2018:** candidata pendente (quebra de ajuste sem decisão).
- **Direito no preço mínimo com banda até 1 pp:** fica como preço observado, fora de `sem_subscricoes_incertas`.
- **Proventos:** a série B3 reinveste no ex; as reconstruções documentais somam o provento em caixa, sem reinvestir. A diferença costuma ser de décimos de ponto.
- **Smiles:** a DFP 2012 é pré-operacional; ver a decisão a confirmar.
- **Universo:** amplo para não financeiras negociadas no período, mas não é um censo demonstrado. Das três candidatas fora do alcance da v11.1 (Smiles, AES Tietê, IMC Holdings), a Smiles entrou; a AES Tietê (GETI3/4) é de outro emissor (CVM 18350) e a IMC Holdings continua fora.

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"
$py = "$env:USERPROFILE\anaconda3\envs\P314\python.exe"
# evidências e verificações: data/audits/revisao_v11_2_20261005/evidencias (E16c, E20, E21)
# painel contábil v11.2: data/audits/v11_2_20261005 (preparar_v11_2.py, rodada em C:\motor_execucoes) e data/exports/v11_2_20261005 (entregar.py)
& $py data/audits/formacao_v11_2_20261005/preparar_formacao_v11_2.py
& $py -m marketdata.services.formation_panel data/audits/formacao_v11_2_20261005/formacao_v11_2_sem_correcoes.json
& $py data/audits/revisao_v11_2_20261005/retornos/montar_correcoes_v11_2.py
& $py -m marketdata.services.formation_panel data/audits/formacao_v11_2_20261005/formacao_v11_2.json
& $py data/audits/revisao_v11_2_20261005/alertas/montar_alertas_janela_v11_2.py
& $py data/audits/revisao_v11_2_20261005/alertas/montar_alertas_comparabilidade_v11_2.py
& $py data/audits/revisao_v11_2_20261005/hipoteses/montar_marcas_hipoteses_v11_2.py
& $py data/audits/didatico_v11_2_20261005/preparar_metadados_v11_2.py
& $py data/audits/didatico_v11_2_20261005/gerar_config_v11_2.py
& $py -m marketdata.services.estimation_preparation examples/prepare_didactic_panel_v11_2.json
& $py data/audits/didatico_v11_2_20261005/trava_v11_2.py
& $py data/audits/didatico_v11_2_20261005/gerar_abrir_no_gretl_v11_2.py
& $py data/audits/didatico_v11_2_20261005/impacto_minimo_20.py
& $py data/audits/estimacao_v11_20261004/estimar.py data/exports/mestrado_didatico_v11_2_20261005 data/audits/estimacao_v11_20261004/v11_2
& $py data/audits/estimacao_v11_20261004/comparar_mesma_amostra.py data/exports/mestrado_didatico_v11_2_20261005 data/audits/estimacao_v11_20261004/v11_2_mesma_amostra
```

**Travas.** Com o código desta versão e sem as chaves novas, as configurações anteriores reproduzem as saídas oficiais ([resultado](../../audits/revisao_v11_2_20261005/travas/resultado.json)): as formações v5 a v9, v11-a, v11 e v11.1 e as bases v4 a v9, v11-a, v11 e v11.1 (a exceção conhecida é a formação v11-a sem correções, por causa da Fictor; ver a seção Travas de regressão do [LEIA_ME da revisão](../../audits/revisao_v11_2_20261005/LEIA_ME.md)). A suíte de testes passa por inteiro (887 testes).
