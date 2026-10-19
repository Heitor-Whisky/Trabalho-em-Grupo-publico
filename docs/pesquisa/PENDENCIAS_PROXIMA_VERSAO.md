# Pendências para a próxima versão (registradas em 16/10/2026)

> **Situação em 19/10/2026 (v14.1):** a base vigente é a [v14.1](../../data/exports/mestrado_didatico_v14_1_20261019/LEIA_ME_BASE_DIDATICA_V14_1.md); a lista do que fica aberto é a da [seção 10](#10-situação-depois-da-v141-19102026). Registro anterior: a base vigente é a [v14](../../data/exports/mestrado_didatico_v14_20261019/LEIA_ME_BASE_DIDATICA_V14.md); a lista do que fica aberto é a da [seção 9](#9-situação-depois-da-v14-19102026). Registro anterior: a base vigente é a [v13](../../data/exports/mestrado_didatico_v13_20261018/LEIA_ME_BASE_DIDATICA_V13.md); a lista do que fica aberto é a da [seção 8](#8-situação-depois-da-v124-e-da-v13-19102026). Registro anterior: a base era a [v12.3](../../data/exports/mestrado_didatico_v12_3_20261018/LEIA_ME_BASE_DIDATICA_V12_3.md). A v12 executou o pacote das seções 1 a 3 ([seção 4](#4-situação-depois-da-v12-17102026)); a v12.1, a v12.2 e a v12.3 fecharam os blocos sem rodada contábil ([seções 5](#5-situação-depois-da-v121-17102026), [6](#6-situação-depois-da-v122-18102026) e [7](#7-situação-depois-da-v123-18102026)). **A lista vigente do que fica aberto é a da seção 7**; as seções anteriores são o registro de cada versão.

As seções 1 a 3 guardaram, em 16/10/2026, os itens para uma versão nova do painel e da base (a v12); o texto delas é o daquela data.

## 1. Da revisão de desempenho e qualidade (16/10/2026)

Origem: [desempenho](../../data/audits/desempenho_20261016/LEIA_ME.md) e [qualidade](../../data/audits/qualidade_20261016/LEIA_ME.md).

**Correções de dados no painel** (mudam valores; exigem painel novo):
- **Erros de escala:** 70 linhas de 21 empresas com ativo mais de 200 vezes fora da mediana da companhia (62 ITR e 8 DFP; 3 com ativo zero). Hoje nenhuma chega à base, porque outros filtros as retiram. A lista está em `data/audits/qualidade_20261016/saida_v11_4/painel_escala_suspeita.parquet`, e as transições de documento (73, em 17 empresas) em `painel_escala_transicoes.parquet`.
- **Lucro dos controladores:** 2.913 células vazias por divergência de identidade contábil (6.423 contas restritas pela atribuição do lucro), em `painel_identidade_contabil.parquet` e `painel_lacunas_identidade.parquet`.
- **Dicionário do painel:** 189 colunas sem descrição.

**Itens do plano de 16/10 que ficaram parciais:**
- **B2:** levar ao pacote a conferência Yahoo × B3 por janela (hoje ela vive em `montar_alertas_janela_*.py` por versão; o portão só lê a coluna `return_cross_check`).
- **B6:** chamar o portão de qualidade também no `release-panel`.
- **Política de CSV no painel:** chave `csv_outputs` no `panel_release` (painel reapresentado só em Parquet).
- **Orçamento de memória da regeneração** (`memory_budget_gb` com `memory_weights`): exercitar numa rodada real, com os pesos de `data/audits/desempenho_20261016/rodada_completa/registros`.
- **CI** (`.github/workflows/testes.yml`): conferir a primeira execução depois do primeiro envio ao GitHub.

**Desempenho não feito** (com o motivo no LEIA_ME do desempenho):
- **A6:** integração sem gravar o painel longo duas vezes (cerca de 20 min no reapresentado).
- **A7:** grupos de linhas maiores na consolidação (muda os bytes, não o conteúdo).
- **Trilha de cálculo e semente:** deduplicar a trilha (cerca de metade dos bytes) e corrigir a raiz da dependência de semente (ordem de `precision_comparisons`). As duas mudam a trilha de todas as rodadas: só numa versão nova.

**Regra operacional:** nesta máquina, a regeneração roda com 2 processos (`REGEN_WORKERS=2`) ou com orçamento de memória.

## 2. Pendências antigas ainda abertas (levantamento de 16/10/2026 nos registros v11 a v11.4)

As siglas de origem seguem o levantamento: R = `data/audits/revisao_v11*/LEIA_ME.md`; E = evidências da revisão v11; A = relatórios de auditoria independente; IMP = `data/audits/melhorias_20261016/RELATORIO_IMPACTO.md`.

**Retornos e formação:**
- Eletropaulo 30/06/2018 sem decisão (+1 linha se resolvida).
- 16 conferências vindas do FF3: 2 janelas com provento, 2 junções sem razão e 12 continuidades.
- 149 janelas da série B3 com o teste de provento repetido nunca feito (`nao_testado`).
- 10 omissões totais de provento do E03 ainda com o Yahoo (VALE3 2011, KEPL3, SAPR4 ×2, BRAP4 2012, LEVE3 ×2, MULT3, DXCO3 2013, ABEV3 2025), mais 5 diferenças além do provento.
- Fictor 30/06/2024: lucro inflado por IR/CS diferido revertido na DFP seguinte; pede marca ou cenário.
- Rumo 2015–2017: instrumentos a conferir.
- Sensibilidades citadas e nunca criadas: regra completa COTAHIST × Yahoo do E14 (8.886 linhas contra 8.827), direito no piso com banda até 1 pp (12 casos) e Azul 30/09/2025 a −92,62%.
- Manutenção da série B3, sem efeito hoje na base: falsas quebras da regra `marker_breaks` (8), recoleta dos proventos da Fras-le e erros latentes (Klabin, FIQE3, RECV3, IFCM3 2022, VLID3).

**Contábil e motor** (exigem rodada contábil):
- Escopo individual no nível do operando: 20 linhas de 7 companhias candidatas a cenário; CSU, EMAE e Mills.
- Lucros nulos do E07: 31 formações NA e tarefas de motor (rota fiscal para exercício em março, tolerância a divergências imateriais, metadado da Camil, comparativos da Cemig 3T21).
- Pendências do E06 (CelgT, Bemobi, ITR 2026 da TIM, giro da Padtec) e da Padtec no E05.
- Curadoria de comparabilidade parcial: 245 saltos de ativo sem curadoria, 56 alcançando linhas da base (181 linhas).

**Universo e metodologia** (decisões do pesquisador):
- Requisito de 5 anos de DFP/ITR olha para o futuro: 75 companhias negociadas fora do universo (2.385 meses no FF3).
- Valor de mercado, book-to-market e retorno ajustado por fatores (NEFIN): medidos e não aplicados. Com o ajuste Fama-French 3, o ROA perde força (t = 2,15 no MQO e 1,40 no Fama-MacBeth).
- Momento e beta como regressoras: citados e nunca medidos.
- Regra de predominância acima de 50% da Fictor como precedente para os 11 emissores "Sem Setor Principal".

**Documentação:**
- VARIANTES_PIT_RESTATED.md e LACUNAS_INTERNAS.md citam números da v10.
- docs/pesquisa/LEIA_ME.md para na v11.3.
- Os LEIA_ME dos temas E16 e E17 ainda dizem "falta verificação independente", que já existe.

**Fora de alcance agora:** a amostra não pode avançar no tempo antes de 2027. A formação de 30/09/2026 só tem retorno completo em janeiro de 2027, e o ITR do 3T26 sai em novembro.

## 3. Decisões do pesquisador para a v12 (16/10/2026)

Entram todos numa só versão nova do painel e da base, a ser planejada antes da execução:
1. Os pontos da seção 1: escala, lucro dos controladores, dicionário do painel, B2, B6, CSV do painel e orçamento de memória.
2. **Valor de mercado, book-to-market e fatores.**
   - As ações em circulação são extraídas aqui (`marketdata/sources/cvm/parser_shares.py`), pelas regras do FF3: tesouraria, ON/PN da capa, capa desatualizada, escala ×1000 do ITR, defasagem.
   - Tamanho de mercado e B/M entram como regressoras.
   - O retorno ajustado por CAPM e Fama-French 3, com os fatores do NEFIN atualizados, entra como dependente alternativa.
3. **Momento (12-1) e beta (24 a 60 meses)**, conhecidos na formação.
4. **Pendências de retorno:**
   - Eletropaulo 2018;
   - as 16 conferências do FF3;
   - as 149 janelas sem teste de provento;
   - as 10 omissões de provento do E03;
   - a marca da Fictor 2024;
   - as três sensibilidades prometidas.
5. **Motor contábil e infraestrutura:**
   - escopo individual por operando;
   - lucros nulos do E07;
   - curadoria dos 56 saltos que alcançam a base;
   - raiz da dependência de semente;
   - trilha de cálculo deduplicada;
   - integração sem dupla gravação.
6. **Universo: mudar a regra.** O requisito ex post de 5 anos de DFP/ITR é trocado por um critério conhecido na formação, e as 75 companhias negociadas fora do universo atual entram na cadeia contábil. Isso muda a amostra principal e todas as comparações com a v11.

**A definir no plano:**
- o critério novo do universo (por exemplo, o histórico conhecido até a data, junto com a maturação de quatro observações anteriores que já existe);
- as coletas novas (COTAHIST e Yahoo das 75, fatores do NEFIN posteriores a 03/07/2026);
- a ordem das rodadas (motor e painel, formação, base);
- as travas contra a v11.4, com a diferença de amostra explicada por causa.

## 4. Situação depois da v12 (17/10/2026)

Registro da execução: [v12](../../data/audits/v12_20261016/LEIA_ME.md); entregas: [painel](../../data/exports/v12_20261017/LEIA_ME_V12.md), [formação](../../data/audits/formacao_v12_20261017/LEIA_ME.md) e [base](../../data/exports/mestrado_didatico_v12_20261017/LEIA_ME_BASE_DIDATICA_V12.md).

**Feito na v12:**
- **Correções do painel:**
  - escala: 59 linhas de escala suspeita explicadas, 3 delas ainda com erro (ver abaixo);
  - lucro dos controladores;
  - dicionário completo;
  - B2 (`return_crosscheck`);
  - B6 (portão no `release-panel`);
  - `csv_outputs`;
  - trilha determinística, com a evidência por verificação;
  - integração a partir das partições por companhia.
- **Mercado:** valor de mercado, B/M, momento, beta e retornos ajustados por CAPM e FF3, como regressoras e dependentes alternativas.
- **Pendências de retorno:**
  - Eletropaulo 2018 corrigida;
  - as 16 do FF3, com a Contax corrigida na formação;
  - as 149 janelas testadas, e mais 358 nunca testadas;
  - as 10 do E03 confirmadas por fonte primária;
  - a marca da Fictor;
  - as três sensibilidades.
- **Motor:** escopo por operando (com a Mills) e as tarefas do E07: rota fiscal, tolerância de 0,5%, Camil, Cemig e datação E2.
- **Comparabilidade:** curadoria dos 56 saltos de ativo, com 8 quebras documentadas.
- **Universo:** sem o requisito de 5 anos, com 59 companhias novas.
- **Documentação:** variantes, lacunas, LEIA_ME da pesquisa e as notas dos temas E16 e E17.

**Fica aberto, com o motivo:**
- **Sergen (BR_CVM_010596), ITR de 2012:** erro de escala de cerca de 1000 vezes sem regra. A companhia nunca tem papel líquido, então não há efeito na base. A regra exige uma nova rodada contábil.
- **Contax 31/12/2019:** a correção está na formação, mas a linha fica fora da base. A janela termina no código sucessor, e a base só aceita isso nas correções de sucessão ou de OPA. Pede um tipo de correção de sucessão com direito de subscrição.
- **Somos (ABRE11 → ABRE3) e Sinqia (SNSL3M → SNSL3):** pedem mudar a linhagem dos candidatos de companhias antigas; seriam até +5 e +2 linhas. Ficaram registradas como sensibilidade ([ff3_conferencias](../../data/audits/formacao_v12_20261017/pendencias/ff3_conferencias/LEIA_ME.md)).
- **Azul 30/09/2025:** foi mantida a decisão do E09 (só em cenário, a −92,62%). Reverter, pondo a linha na principal com um cenário que a retira, é decisão do pesquisador.
- **Decisões do pesquisador na curadoria dos saltos:**
  - mudança de base contábil (IFRS 16, Bradespar 2T11, General Shopping 4T14, IGB 4T14): 20 linhas da base sem alerta, pelo precedente da Jereissati;
  - OSX 3T21 sem evidência;
  - a desconsolidação da OGX Maranhão no 1T14 fica fora da faixa triada.
- **Teste de provento:** a EUCA4 de 30/09/2011 fica `inconclusivo` (+4,7 pp na alternativa), como os 13 casos da v9.
- **Capitalização do FF3:** 8 pares documento-classe diferem da composição do capital da CVM sem evento registrado. São curadoria do próprio FF3 em classes PN, e o efeito na base não foi medido.
- **NEFIN:** os fatores vão até 03/07/2026, então 210 janelas de 30/06/2026 não têm retorno ajustado. Atualizar quando o NEFIN publicar.
- **D1:** 6 linhas da Ambev S.A. e da IMC saem da base pela maturação, consequência da identidade do emissor.
- **Itens da seção 2 que o pacote não incluiu:**
  - Rumo 2015–2017 (instrumentos);
  - manutenção da série B3 (falsas quebras, Fras-le, erros latentes);
  - pendências do E06 e da Padtec no E05;
  - regra de predominância para os "Sem Setor Principal";
  - A7, CI e o exercício do orçamento de memória.


## 5. Situação depois da v12.1 (17/10/2026)

Plano e decisões: [PROXIMA_ETAPA_V12.md](PROXIMA_ETAPA_V12.md). Entregas: [formação v12.1](../../data/audits/formacao_v12_1_20261017/LEIA_ME.md) e [base v12.1](../../data/exports/mestrado_didatico_v12_1_20261017/LEIA_ME_BASE_DIDATICA_V12_1.md). Sem rodada contábil: o painel continua o v12.

**Feito na v12.1:**
- **Contax 31/12/2019:** tipo de correção `succession_documental_rights`; a linha entra na base (+1), com a marca de direito no preço mínimo.
- **Somos e Sinqia:** sucessões de liquidez ABRE11 > SEDU3 e SNSL3M > SQIA3 (+4 e +2 linhas).
- **D1 e maturação:** a sucessora conta as formações da antecessora (decisão do pesquisador). São +12 linhas: Ambev S.A., IMC e AES Tietê Energia, esta última não prevista. Têm a marca `maturity_via_predecessor` e o cenário `sem_maturacao_antecessora`.
- **Rumo 2015–2017:** a conferência dos instrumentos achou um caso de D1 (o RUMO3 era da Rumo Logística, CVM 23450). Aplicada a regra (decisão do pesquisador): ALLL3 próprio até 2015 e RAIL3 desde o próprio ISIN, +8 −3 linhas.
- **IFRS 16:** marca `transicao_ifrs16` pelo mecanismo, com a mesma regra para todas as companhias (666 linhas), e o cenário `sem_transicao_ifrs16`. A principal não muda.
- **Azul 30/09/2025:** mantida só em cenário (decisão do pesquisador).
- **OGX Maranhão 1T14:** CUR09, perda de controle da Parnaíba Gás Natural em 19/02/2014 (Fato Relevante baixado). Gera 8 formações de alerta, 4 delas juntas às do CUR01.
- **OSX 3T21:** documentada (reavaliação a valor justo da propriedade para investimento, nota 9 do ITR). É crescimento sem quebra, sem alerta.
- **Capitalização do FF3:** efeito medido. Os 8 pares alcançam 7 linhas da base; nas 3 com preço da classe, nenhuma muda de lado na mediana de tamanho. A Telefônica 12/2020 favorece o FF3 (unificação das classes em ON). Nada mudou.
- **Manutenção da série B3:** medida. Nenhuma linha da base usa a série B3 dessas companhias numa janela com o pregão problemático. Nada mudou.

**Fica aberto, com o motivo:**
- **Rumo Logística (CVM 23450) como antecessora da Rumo S.A.:** exige pôr a companhia no painel contábil (rodada nova).
- **Itens com rodada contábil** (bloco B do plano): Sergen 2012, E06, Padtec no E05 e A7.
- **NEFIN depois de 03/07/2026** e o ITR do 3T26: dependem de calendário.
- **"Sem Setor Principal":** a regra de predominância não foi decidida.
- **Bradespar, General Shopping, IGB e Porto do Açu:** mudança de política contábil de uma companhia só; seguem sem alerta, pelo precedente da Jereissati.
- **EUCA4 30/09/2011:** continua `inconclusivo` no teste de provento.

## 6. Situação depois da v12.2 (18/10/2026)

Origem: [auditoria independente da v12.1](../../data/audits/auditoria_independente_v12_1_20261017/RELATORIO_AUDITORIA_V12_1.md). Entregas: [formação v12.2](../../data/audits/formacao_v12_2_20261017/LEIA_ME.md) e [base v12.2](../../data/exports/mestrado_didatico_v12_2_20261017/LEIA_ME_BASE_DIDATICA_V12_2.md).

**Correções feitas:**
- **Sinais de mercado:** as correções de eventos passam a valer no momento e nos betas (`event_corrections`, com 5 pp e 1%):
  - 2.416 linhas da base mudam de sinal;
  - o caso do GPA está resolvido;
  - 233 momentos e 9 betas ficam nulos por falta de reconstrução.
- **Capitalização:** as 7 linhas foram conciliadas: 5 explicadas, 1 sem efeito e 1 corrigida (dupla contagem da Copel em 03/2026). A sensibilidade da regressão não muda o t de `ln_me` nem o de B/M de forma relevante.

**Escolhas documentadas:**
- **Históricos curtos:** não há mínimo de observações finais. A contagem ex ante `prior_eligible_formations` foi exportada e há uma comparação com os mínimos ex post e ex ante. O ROA perde significância só com o mínimo ex ante de 16 formações.
- **Rumo Logística:** avaliada e não incluída (teto de 3 linhas).

**Fica aberto, com o motivo:**
- **Meses antes de 2010** nos betas de 60 meses: não há série B3 de referência.
- **Limiares de 5 pp e de 1%:** são escolhas e não têm cenário de limiar alternativo. O cenário `sem_sinal_mercado_ajustado` retira todas as linhas afetadas.
- **Os demais itens da seção 5:** bloco B, NEFIN e 3T26, "Sem Setor Principal" e a Rumo Logística como antecessora.

## 7. Situação depois da v12.3 (18/10/2026)

Origem: auditoria geral de 18/10/2026 (inventário dos registros, auditoria de dados da v12.2 e de código e documentação) e o plano aprovado no mesmo dia. Entregas: [formação v12.3](../../data/audits/formacao_v12_3_20261018/LEIA_ME.md), [base v12.3](../../data/exports/mestrado_didatico_v12_3_20261018/LEIA_ME_BASE_DIDATICA_V12_3.md) e [estimação v12.3](../../data/audits/estimacao_v12_3_20261018/estimar_v12_3.py).

**Correções feitas:**
- **Capitalização do FF3:** o detector sistemático e a classificação de todos os 167 sinais.
  - 7 linhas têm a quantidade corrigida por potência de 10 (CSN Mineração 03/2026, Iguatemi 12/2021 e outras).
  - 3 linhas da Iguatemi têm a PN avaliada pela unit IGTI11 (achado E1 da [auditoria independente da v12.3](../../data/audits/auditoria_independente_v12_3_20261018/RELATORIO_AUDITORIA_V12_3.md)).
  - 14 linhas têm o valor de mercado restrito com evidência (marca `capitalizacao_restrita`).
  - A Odontoprev 06/2026 é a incorporação com a Bradesco Saúde (achado E2), marcada como `evento_societario_sem_alerta`.
- **Documentação, interface e atalho:**
  - catálogo apontando para a v12.3;
  - página Tarefas com as versões ordenadas por número e o script de estimação da versão;
  - página Resultados com o conjunto mercado, CAPM, FF3, as amostras e as dimensões novas;
  - `ABRIR_EXCEL.cmd` abrindo o Excel do painel v12 e a planilha v12.3;
  - links mortos e os README de `data/audits`, `data/exports` e `data/maintenance` atualizados.
- **Reprodutibilidade:** "Como rodar" na formação e na base v12.3 e `MKL_THREADING_LAYER=sequential` nas docstrings.
- **Testes novos:** `positive_numerator`, `sector_periods` e `prior_eligible_count` pelo `execute()`, e o k das janelas .B3.

**Escolhas do pesquisador aplicadas:**
- B/M nulo com patrimônio menor ou igual a zero;
- ON de Gol, Azul e Track & Field pela razão de direitos econômicos;
- setor por predominância acima de 50% (6 companhias reclassificadas; OSX, GPS e RJ Capital continuam sem setor principal);
- papéis abaixo de R$ 1 na principal, com a amostra de robustez;
- winsorização 1%/99%, com a de 2,5%/97,5% como robustez.

**Fica aberto, com o motivo** (lista consolidada; cada item uma vez):

| Item | Categoria | Motivo |
|---|---|---|
| Sergen 2012, E06 (CelgT, Bemobi, ITR 2026 da TIM, giro da Padtec), Padtec no E05, A7 | rodada contábil | Exigem uma rodada contábil completa (v13). Nenhum tem efeito relevante na base. |
| Rumo Logística (CVM 23450) como emissora ou antecessora | rodada contábil e regra nova | Teto de 3 linhas, avaliado na v12.2. |
| NEFIN depois de 03/07/2026; ITR do 3T26 | calendário | Dependem de dado ainda não publicado. |
| Ponte do momento nas janelas .B3 (25 momentos nulos) | melhoria possível | `provider_return_from_series` não tem efeito: as janelas atravessam uma quebra de segmento da própria série. Uma ponte composta pelos trechos de cada segmento pediria uma regra nova. |
| Erros de quantidade sem sinal (nível errado e estável) | limite do método | O detector só vê saltos, resíduos, níveis extremos e repetições. |
| Quantidade em milhares nos primeiros documentos da Enjoei e da Livetech | fora da base | Antes da primeira linha da base; sem efeito. |
| Classes sem preço próprio avaliadas ao preço de outra classe (38 companhias, 540 linhas, 353 no conjunto mercado; achado R3) | limite documentado | Só Gol, Azul e Track & Field (razão de direitos econômicos) e Iguatemi (unit) foram tratadas. As demais seguem a convenção do FF3; em alguns casos, a razão entre as classes fica longe de 1. |
| B/M com patrimônio total, inclusive não controladores (achado R4) | limite do painel | O painel não tem o patrimônio dos controladores. |
| Coeficientes do conjunto mercado que mudam de sinal entre estimadores (achado R6) | interpretação | É assunto da etapa de pesquisa: a especificação final e a leitura dos resultados. |
| Meses antes de 2010 nos betas de 60 meses | limite do método | Sem série B3 de referência. |
| Bradespar, General Shopping, IGB e Porto do Açu (política contábil de uma companhia só); EUCA4 30/09/2011 (teste de provento inconclusivo) | sem ação | Pelo precedente da Jereissati; seguem sem alerta. |
| Higiene de código: um só ponto para o símbolo B3 (`ticker + ".B3"`), uma só lógica de antecessora (`predecessor_maturity` e `prior_eligible_formations`) e uma proteção contra símbolo repetido entre arquivos de referência | manutenção | Mexem no código que as formações v12.2 e v12.3 usam; ficam para quando houver motivo para nova formação, com a trava. |
| Teste da leitura de `inputs.signal_reference_series` pela formação | teste | Exige uma formação sintética com fatores e capitalização; o caminho do código está coberto pelos testes de `add_market_signals`. |
| Envio ao GitHub e primeira execução do CI | publicação | Precisa de autorização do pesquisador e da decisão sobre o rastreio de `data/` (os parquets de previsões têm de 14 a 17 MB por versão). |

Esta é a lista consolidada do que fica aberto. O inventário da auditoria geral também contava os itens já decididos e as duplicatas entre seções, que aqui não se repetem.

## 8. Situação depois da v12.4 e da v13 (19/10/2026)

A revisão das ausências da v12.3 ([relatório](../../data/audits/ausencias_v12_3_20261018/RELATORIO_AUSENCIAS_V12_3.md), [catálogo](../../data/audits/ausencias_v12_3_20261018/PENDENCIAS_CASO_A_CASO.csv)) foi executada em duas versões: a v12.4 (retornos e mercado) e a v13 (rodada contábil). Base v13: 9.368 linhas de 320 companhias, ampliado 9.197, mercado 8.121 ([LEIA_ME](../../data/exports/mestrado_didatico_v13_20261018/LEIA_ME_BASE_DIDATICA_V13.md)).

**Resolvido:** pontas e barras mensais comprovadas pela B3; FCO de Allpark e Auren; crescimento da Camil; FCO da Engie e lucro da Santos Brasil (waiver); lucro e ROA de BrasilAgro 06/2023, Jalles, PetroRecôncavo, Fleury e Vittia; rótulos de liquidez; fatores NEFIN até 08/09/2026; sucessões no beta; units na capitalização.

**Fica aberto (ausências justificadas ou que exigem fonte nova):**
- Sinqia 03/2022: o ITR 112664 não traz o total do FCO ([conferência](../../data/audits/contabilidade_v13_20261018/sinqia/CONFERENCIA_SINQIA.md)).
- ROA tardios (191 casos), Profarma 09/2023, BrasilAgro 12/2022 e 03/2023, Grupo Mateus 12/2025: a primeira versão só existe nos metadados da CVM; só a transcrição do RAD (`documentary_accounts`) recuperaria.
- GPA 12/2020, Equatorial 2011-2013, Braskem/Dexxos/BHG 2011, TIM, Locação, Armac, Padtec, Alupar, Unipar, Telefônica, RJ Capital, Oi e Americanas: reapresentação sem ponte, escopo misto ou total ausente.
- Invariância do DFC fora de 13 escopos de companhia com totais divergentes entre métodos (dfc_metodos_divergentes.csv).
- Janelas com saída em 30/09/2026 sem fatores NEFIN (a safra termina em 08/09/2026).
- Itens antigos das seções 1 a 7 que não dependiam da revisão (deduplicação da trilha, A6/A7, CI) seguem como estavam.

## 9. Situação depois da v14 (19/10/2026)

A [avaliação dos gaps da v13](../../data/audits/avaliacao_gaps_v13_20261019/RELATORIO_GAPS_V13.md) revisou cada política que corta observações. Base v14: 11.124 linhas de 346 companhias, ampliado 10.890, mercado 9.001 ([LEIA_ME](../../data/exports/mestrado_didatico_v14_20261019/LEIA_ME_BASE_DIDATICA_V14.md)).

**Resolvido:** JSL pela série B3; censura de 2011 e fim de cobertura de 2026; linha restrita do mesmo período (`restricted_context_action`); ativo anterior na passagem ao consolidado (hipótese marcada); maturação fora da principal; liquidez flexível; rótulo do histórico incompleto.

**Para o pesquisador confirmar:** a liquidez flexível foi implementada em dois níveis (só quando nenhum papel passa na regra da v13). A leitura direta trocava o papel de 134 linhas já selecionadas ([formação v14](../../data/audits/formacao_v14_20261019/LEIA_ME.md)).

**Fica aberto:**
- Eventos não registrados na série B3 (JBS, LAME3, BRPR3, BLUT3; 45 linhas): os proventos da JBS de 2020 a 2025 não estão na API da B3; falta outra fonte (RI) com evidência.
- Cenário com tolerância de 5 pregões na ponta sem negócio (54 linhas; 51 com negócio na B3 perto da ponta).
- Beta com menos de 24 meses (67 linhas): antecessoras não emendadas (AMBV3, IMCH3, JPSA, ALLL3).
- Referência ambígua da Eletropar 2014-06.
- As pendências justificadas da seção 8 continuam.

## 10. Situação depois da v14.1 (19/10/2026)

A v14.1 respondeu à [auditoria independente da v14](../../data/audits/auditoria_independente_v14_20261019/RELATORIO_AUDITORIA_V14.md) ([LEIA_ME](../../data/exports/mestrado_didatico_v14_1_20261019/LEIA_ME_BASE_DIDATICA_V14_1.md)).

**Resolvido:** FCO da Sinqia de 03/2022 (regra uniforme do documento posterior da mesma referência); capitalização por units marcada e testada (sem efeito relevante nos coeficientes); cenário conjunto dos critérios anteriores como entrega própria e estimado; redação da liquidez e de `full_history`; cobertura de 2011 registrada e cenário `sem_formacoes_2011`; NEFIN conferido (sem safra nova).

**Decisão do pesquisador pendente:** qual amostra o texto do trabalho usa como principal (v14.1 com 11.124 linhas ou o cenário conjunto com 9.399). As duas estão prontas.

**Fica aberto:**
- Fatores NEFIN para as 213 linhas com saída depois de 08/09/2026 (renovar a safra quando o NEFIN publicar).
- Eventos não registrados na série B3 (JBS e outros), pontas sem negócio, beta com menos de 24 meses e sucessões não verificadas (seção 9).
- Limite registrado do motor: na regra da mesma referência, um documento posterior com versão maior que a do documento fixado não passa pela conferência de janela substituída (não ocorre nesta entrega).
