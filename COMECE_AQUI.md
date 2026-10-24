# Comece aqui

## Quero iniciar os exercícios de regressão em painel

**Base atual: [base v14.1 para Gretl](data/exports/mestrado_didatico_v14_1_20261019/base_gretl.csv)** ([LEIA_ME da v14.1](data/exports/mestrado_didatico_v14_1_20261019/LEIA_ME_BASE_DIDATICA_V14_1.md)).
- **v14.1 (19/10/2026):** 11.124 observações de 346 companhias (ampliado 10.891, mercado 9.002), a v14 consolidada depois da [auditoria independente](data/audits/auditoria_independente_v14_20261019/RELATORIO_AUDITORIA_V14.md):
  - FCO da Sinqia de 03/2022 pela regra uniforme do documento posterior da mesma referência (disponível em 18/03/2022), capitalização por units marcada (52 linhas; Alupar ~10% abaixo do valor das classes) e redação correta da liquidez (90% **e** 182 dias);
  - cenário conjunto dos critérios anteriores como entrega própria: [9.399 observações de 320 companhias](data/exports/mestrado_didatico_v14_1_criterios_anteriores_20261019), estimado com os próprios limites; a escolha da amostra do texto é do pesquisador;
  - estimação em [estimacao_v14_1](data/audits/estimacao_v14_1_20261019); planilha [BASE_ESTUDO_MESTRADO_v14_1.xlsx](BASE_ESTUDO_MESTRADO_v14_1.xlsx).

Base v14 (anterior à auditoria): [base v14 para Gretl](data/exports/mestrado_didatico_v14_20261019/base_gretl.csv) ([LEIA_ME da v14](data/exports/mestrado_didatico_v14_20261019/LEIA_ME_BASE_DIDATICA_V14.md)).
- **v14 (19/10/2026):** 11.124 observações de 346 companhias; ampliado 10.890; conjunto mercado 9.001. A [avaliação dos gaps da v13](data/audits/avaliacao_gaps_v13_20261019/RELATORIO_GAPS_V13.md) revisou cada política que corta observações:
  - correções: JSL pela série B3, candidatos de 2011 e 2026 corrigidos e linha restrita do mesmo período que deixa de bloquear rota válida ([painel v14](data/audits/v14_20261019/LEIA_ME.md));
  - escolhas do pesquisador: sem regra de maturação na principal (cenário `com_maturacao_4`), liquidez flexível (90% e 182 dias) só quando nenhum papel passa na regra da v13 (cenário `liquidez_v13`) e ativo anterior no escopo individual como hipótese marcada;
  - estimação em [estimacao_v14](data/audits/estimacao_v14_20261019); planilha BASE_ESTUDO_MESTRADO_v14.xlsx (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)).

Base v13 (anterior à avaliação dos gaps): [base v13 para Gretl](data/exports/mestrado_didatico_v13_20261018/base_gretl.csv) ([LEIA_ME da v13](data/exports/mestrado_didatico_v13_20261018/LEIA_ME_BASE_DIDATICA_V13.md)).
- **v13 (19/10/2026):** 9.368 observações de 320 companhias; ampliado 9.197; conjunto mercado 8.121. A revisão das ausências da v12.3 corrigiu perdas evitáveis:
  - v12.4: pontas do retorno comprovadas por negócio na B3 quando o volume do Yahoo é zero por artefato (+44 linhas: PDG, Viver, FICA, Inepar), sinais só com janelas encerradas, sucessões no beta, units na capitalização e a safra NEFIN de 18/10;
  - v13: nova rodada contábil ([painel v13](data/audits/v13_20261018/LEIA_ME.md)) com FCO, lucro, ROA e crescimento recuperados por evidência documental (Allpark, Auren, Camil, Engie, Santos Brasil, BrasilAgro, Jalles, PetroRecôncavo, Fleury, Vittia) e barras mensais do momento e do beta comprovadas pela B3.
  - Cada linha recuperada e cada pendência que ficou estão no LEIA_ME; estimação em [estimacao_v13](data/audits/estimacao_v13_20261018); planilha BASE_ESTUDO_MESTRADO_v13.xlsx (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)).

Base v12.3 (anterior à revisão): [base v12.3 para Gretl](data/exports/mestrado_didatico_v12_3_20261018/base_gretl.csv) ([LEIA_ME da v12.3](data/exports/mestrado_didatico_v12_3_20261018/LEIA_ME_BASE_DIDATICA_V12_3.md)).
- **v12.3 (18/10/2026):** as mesmas 9.317 observações da v12.2, com o núcleo básico e ampliado idêntico (salvo o setor de 6 companhias reclassificadas).
  - Correções necessárias: erros de quantidade de ações na capitalização do FF3, corrigidos com evidência ou restritos.
  - Escolhas do pesquisador: B/M nulo com patrimônio <= 0, ON de Gol, Azul e Track & Field pela razão de direitos econômicos e setor por predominância dos "Sem Setor Principal". O conjunto mercado tem 8.005 linhas.
  - Robustez: winsorização 2,5%/97,5%, sem papéis abaixo de R$ 1, mesmas linhas do mercado e limiares de 3 e 10 pp ([estimação v12.3](data/audits/estimacao_v12_3_20261018)).
  - Planilha: BASE_ESTUDO_MESTRADO_v12_3.xlsx (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)).

Base v12.2 (a anterior): [base v12.2 para Gretl](data/exports/mestrado_didatico_v12_2_20261017/base_gretl.csv) ([LEIA_ME da v12.2](data/exports/mestrado_didatico_v12_2_20261017/LEIA_ME_BASE_DIDATICA_V12_2.md)).
- **v12.2 (18/10/2026):** as mesmas 9.317 observações da v12.1, com o núcleo básico e ampliado idêntico.
  - Mudanças: as correções de eventos no momento e nos betas, a capitalização da Copel corrigida e a contagem ex ante do histórico (`prior_eligible_formations`).
  - Planilha: BASE_ESTUDO_MESTRADO_v12_2.xlsx (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)).

Base v12.1 (a anterior): [base v12.1 para Gretl](data/exports/mestrado_didatico_v12_1_20261017/base_gretl.csv) ([LEIA_ME da v12.1](data/exports/mestrado_didatico_v12_1_20261017/LEIA_ME_BASE_DIDATICA_V12_1.md)).
- **v12.1 (17/10/2026):** a v12 com a Rumo pela identidade do emissor, as linhagens da Somos e da Sinqia, a Contax, a maturação pela antecessora do D1 e a marca da transição do IFRS 16.
  - São 9.317 observações de 320 companhias e comum de 9.132.
  - Planilha: BASE_ESTUDO_MESTRADO_v12_1.xlsx (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)).

Base v12 (a anterior, sobre o mesmo painel): [base v12 para Gretl](data/exports/mestrado_didatico_v12_20261017/base_gretl.csv) ([LEIA_ME da v12](data/exports/mestrado_didatico_v12_20261017/LEIA_ME_BASE_DIDATICA_V12.md)).
- **Tamanho:** 9.293 observações de 320 companhias e comum de 9.108. O universo ficou sem o requisito de 5 anos: 13 companhias novas com linhas.
- **Correções contábeis da v12:** cada uma tem marca e cenário `sem_<correção>`.
- **Regressoras de mercado:** `ln_me`, `bm`, `mom_pct` e `beta_capm`, no conjunto `mercado`.
- **Dependentes alternativas:** `ret_capm_pct` e `ret_ff3_pct`.
- **Pendências de retorno:** fechadas.
- **Para ler e apresentar:** abra BASE_ESTUDO_MESTRADO_v12.xlsx (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)). O painel v12 está em PAINEL_FUNDAMENTOS_MESTRADO_v12.xlsx (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)).

Base anterior: **base didática v11.4 para Gretl (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md))** ([LEIA_ME da v11.4](docs/historico/entregas_removidas/mestrado_didatico_v11_4_20261016/LEIA_ME_BASE_DIDATICA_V11_4.md)).
- **Mesmas linhas da v11.3.1:** 9.211 observações de 307 companhias e comum de 9.023 / 304, com os mesmos valores e os mesmos resultados de estimação.
- **Marcas de qualidade por linha:** papéis de centavos, volume baixo, PL negativo, salto do ativo, entrega atrasada, receita negativa e primeira versão ausente. Cada uma tem cenário próprio.
- **Outras novidades:**
  - o setor do FCA vigente na data;
  - o estado do teste de provento;
  - cenários que acrescentam as janelas de deslistagem e as subscrições do E10;
  - o dicionário completo;
  - o [portão de qualidade](data/audits/qualidade_20261016/LEIA_ME.md).
- **Para ler e apresentar:** abra BASE_ESTUDO_MESTRADO_v11_4.xlsx (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)).

Base v11.3.1: base didática v11.3.1 para Gretl (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)). Os dados são os da v11.3 descrita a seguir; só o dicionário de variáveis foi corrigido ([LEIA_ME da v11.3.1](docs/historico/entregas_removidas/mestrado_didatico_v11_3_1_20261016/LEIA_ME_BASE_DIDATICA_V11_3_1.md)).

Base v11.3: base didática v11.3 para Gretl (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)). É a v11.2 com os ajustes da auditoria independente de 06/10/2026 ([LEIA_ME da v11.3](docs/historico/entregas_removidas/mestrado_didatico_v11_3_20261006/LEIA_ME_BASE_DIDATICA_V11_3.md)): 9.211 observações de 307 companhias, amostra comum de 9.023 / 304. A janela da Smiles S.A. de 30/06/2017, posterior à incorporação, sai da principal pela identidade do emissor e fica na sensibilidade `com_continuidade_economica_smiles`. **Para ler e apresentar a base, abra BASE_ESTUDO_MESTRADO_v11_3.xlsx (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md))**, com a apresentação, o dicionário, os critérios, a base, as descritivas, os cenários e os resultados.

Base anterior: **base didática v11.2 para Gretl (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)).** É a v11.1 concluída pela reavaliação independente de 05/10/2026 ([LEIA_ME da v11.2](docs/historico/entregas_removidas/mestrado_didatico_v11_2_20261005/LEIA_ME_BASE_DIDATICA_V11_2.md), [revisão v11.2](data/audits/revisao_v11_2_20261005/LEIA_ME.md)). São 9.212 observações de 307 companhias, com amostra comum de 9.024 e construção/teste de 4.058/5.154. Entram 13 linhas e nenhuma sai: 6 da Smiles S.A. original (CVM 023140, companhia autônoma) e 7 das conversões PN → ON de Ultrapar (2), Eletropaulo (3) e GPA (2). Uma candidata segue pendente (Eletropaulo, 30/06/2018). A comparação do modelo básico com o ampliado na mesma amostra não mostra ganho. O cenário sem a hipótese de continuidade contábil tem 1.412 linhas, e não zero. Os critérios não mudaram: lucro obrigatório, financeiras fora, recuperação judicial dentro e mínimo de 20 só como cenário.

Base anterior: a [v11.1](docs/historico/entregas_removidas/mestrado_didatico_v11_1_20261004/LEIA_ME_BASE_DIDATICA_V11_1.md), abaixo.

**Base v11.1: base didática v11.1 para Gretl (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)).** É a v11 com os ajustes finais da auditoria independente de 04/10/2026 ([LEIA_ME da v11.1](docs/historico/entregas_removidas/mestrado_didatico_v11_1_20261004/LEIA_ME_BASE_DIDATICA_V11_1.md), [revisão v11.1](data/audits/revisao_v11_1_20261004/LEIA_ME.md)). São 9.199 observações de 306 companhias, com amostra comum de 9.011 e construção/teste de 4.046/5.153. As mudanças:
- quatro janelas materiais corrigidas ou suspensas (CVCB3, IFCM3, ONCO3, VVEO3);
- triagem de 114 janelas com quebra da série B3;
- seis sucessões de código ligadas na liquidez (Celesc, Suzano, Santos Brasil, Cambuci, Metal Leve, GPA);
- retirada dos papéis de outro emissor da AES Tietê Energia;
- alertas refeitos por instrumento e pela decisão final;
- marcas e cenários das hipóteses contábeis;
- NA no Gretl para os originais não admissíveis.

A v11, descrita a seguir, continua disponível. **Base v11: base didática v11 para Gretl (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)).** São 9.203 observações de 306 companhias em 54 datas de formação comuns (fim de cada trimestre, de março de 2013 a junho de 2026), derivadas do [painel contábil v11](docs/historico/entregas_removidas/v11_20261004/LEIA_ME_V11.md). A v11 é a revisão completa da v9 ([plano](docs/pesquisa/PLANO_V11.md)): 32 companhias novas e o regime Atom da Fictor, retornos conferidos e corrigidos só com fonte primária e verificação independente (série B3, reconstrução documental, preço de OPA em dinheiro ou suspensão), liquidez medida nos negócios da B3, regressoras com a informação conhecida até a formação, winsorização só com valores admissíveis, alertas de comparabilidade por evento societário e cenários de mínimo de observações. A amostra comum tem 9.015 linhas e a divisão é construção 4.049 / teste 5.154. Das 8.679 linhas da v9, 8.636 continuam; toda diferença tem causa registrada. A partir da v11, o painel, a formação e a base têm o mesmo número ([correspondência das versões](docs/pesquisa/VERSOES.md)). Veja o [LEIA_ME](docs/historico/entregas_removidas/mestrado_didatico_v11_20261004/LEIA_ME_BASE_DIDATICA_V11.md).

Base anterior: a base didática v9 para Gretl (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)). São 8.679 observações de 277 companhias (as 230 da v8 e 47 das companhias recuperadas na [round14](data/research/round14/LEIA_ME.md)) em 54 datas de formação comuns (fim de cada trimestre, de março de 2013 a junho de 2026), derivadas do painel v10g. As regras da v8 continuam: a demonstração mais recente recebida pela CVM até a data, o papel ON da companhia (PN quando a ON não passa na liquidez, Unit por último), o retorno dos 3 meses seguintes, a série de retorno total da B3 para os papéis sem Yahoo (`price_source`, 1.342 linhas), os modelos básico (ROA, PL/ativo, tamanho) e ampliado (+ FCO/ativo, crescimento da receita, dívida/ativo), a amostra comum (`complete_expanded`, 8.504 linhas), a divisão temporal (`split`: construção 3.857, teste 4.822) e o macrossetor. A v9 acrescenta retornos conferidos entre o Yahoo e a B3, winsorização sobre as companhias conhecidas na formação, a data em que o retorno fica conhecido (`return_known_date`), alertas por janela, o período comparado do crescimento da receita e a cobertura por companhia. As recuperadas (`recovered_company`) estão muitas vezes em recuperação judicial e aumentam a dispersão dos indicadores; o cenário `sem_recuperadas` volta às 230 companhias (7.398 linhas). Veja o [LEIA_ME](docs/historico/entregas_removidas/mestrado_didatico_v9_20261003/LEIA_ME_BASE_DIDATICA_V9.md) e o da [v6](docs/historico/entregas_removidas/mestrado_didatico_v6_classe_on_20261002/LEIA_ME_BASE_DIDATICA_V6.md), que descreve as regras.

Base anterior: a [v8](docs/historico/entregas_removidas/mestrado_didatico_v8_20261002/LEIA_ME_BASE_DIDATICA_V8.md), sobre o painel v10f e sem as companhias recuperadas (7.380 observações, 230 companhias). Todas as linhas dela estão na v9.

Base anterior: a [v7](docs/historico/entregas_removidas/mestrado_didatico_v7_20261002/LEIA_ME_BASE_DIDATICA_V7.md), sobre o painel v10d e sem os papéis que saíram da bolsa (6.378 observações, 187 companhias).

Base anterior: a [v6](docs/historico/entregas_removidas/mestrado_didatico_v6_classe_on_20261002/LEIA_ME_BASE_DIDATICA_V6.md), até março de 2026 (6.209 observações).

Base anterior: a [v5](docs/historico/entregas_removidas/mestrado_didatico_v5_datas_comuns_20261002/LEIA_ME_BASE_DIDATICA_V5.md), com o papel escolhido por volume (5.344 observações).

Base anterior: a [v4 sobre a v10d](docs/historico/entregas_removidas/mestrado_didatico_v4_sobre_v10d_20261002/LEIA_ME_BASE_DIDATICA_V4.md), com datas de evento (5.336 observações).

Antes dela, a [v3 sobre a v10b](docs/historico/entregas_removidas/mestrado_didatico_v3_sobre_v10b_20261001/LEIA_ME_BASE_DIDATICA_V3.md).

Bases anteriores: a base didática v2 (4.499 observações de 177 companhias, derivada da v9) e a primeira entrega didática foram aposentadas na limpeza de 01/10/2026. Ficaram a base principal da v2 (`data/exports/mestrado_didatico_v2_20260927/base_principal.parquet`) e os registros de validação. O [guia de reprodução da v2](docs/pesquisa/BASE_DIDATICA_V2.md) e o [registro da limpeza](data/maintenance/limpeza_20261001/LEIA_ME.md) dizem o que foi retirado.

## Quero usar a interface ou rodar etapas da pesquisa

Abra `abrir_interface.cmd`. A página inicial, **Entrega atual**, lê o catálogo da entrega e resume a base (observações, empresas, período), o painel, as planilhas e a última auditoria. No grupo **Pesquisa**: em **Explorar base e painel** você filtra e exporta recortes (inclusive da base dos critérios anteriores); em **Resultados do estudo** escolhe a amostra (principal ou critérios anteriores) e vê estimação, comparação básico × ampliado, cenários, funil e a comparação com os critérios anteriores; em **Tarefas em segundo plano** roda a base didática, a formação, a auditoria de lacunas, as travas e a estimação, com log ao vivo e cancelamento. Os grupos **Ferramentas da pesquisa**, **Extrator de dados** e **Dados locais** vêm depois. O tema claro ou escuro segue o do sistema. Pela linha de comando: `python -m marketdata formation|prepare-estimation|release-panel|staging-copy|staging-remove ...`. As melhorias de 16/10/2026 e o relatório de impacto das alternativas do projeto Fama 3 Fatores estão em [data/audits/melhorias_20261016](data/audits/melhorias_20261016/LEIA_ME.md).

## Quero consultar os dados do mestrado

**Painel atual: [v12](data/exports/v12_20261017/LEIA_ME_V12.md).** São 19.211 observações de 428 companhias. Excel: PAINEL_FUNDAMENTOS_MESTRADO_v12.xlsx (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)), aba Painel.

Painel anterior: [v11.2](docs/historico/entregas_removidas/v11_2_20261005/LEIA_ME_V11_2.md). É o painel v11 mais a Smiles S.A. original: 18.591 observações de 369 companhias. As 368 da v11 saem idênticas. Excel: PAINEL_FUNDAMENTOS_MESTRADO_v11_2.xlsx (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)), aba Painel.

Painel anterior: a [v11](docs/historico/entregas_removidas/v11_20261004/LEIA_ME_V11.md). É a v10g refeita numa rodada contábil única com as correções da revisão v11, mais 33 companhias: 18.572 observações de 368 companhias. Nas chaves da v10g, só mudam os campos da política de escopo e os valores de 17 companhias com mudança documentada. O Excel da v11 saiu na [limpeza de 16/10/2026](data/maintenance/limpeza_20261016/LEIA_ME.md); o painel continua em Parquet e o Excel pode ser refeito com `python -m marketdata.exporting.documented data/exports/v11_20261004/exportacao_documentada.json`.

Painel anterior: a [v10g](docs/historico/entregas_removidas/v10g_20261003/LEIA_ME_V10G.md). É a v10f mais as 58 companhias recuperadas na [round14](data/research/round14/LEIA_ME.md): 17.801 observações de 335 companhias, 3.236 delas novas. Todas as colunas das 14.565 observações das 277 são idênticas às da v10f. As recuperadas não têm mapeamentos contábeis curados, e os controles contábeis delas são os automáticos. O Excel da v10g saiu na [limpeza de 16/10/2026](data/maintenance/limpeza_20261016/LEIA_ME.md); o painel continua em Parquet e o Excel pode ser refeito pela configuração de exportação da pasta.

Painel anterior: a v10f, que é a v10d com os ITR de 2026 (14.565 observações de 277 companhias; os valores point-in-time até 2025 são idênticos aos da v10d). Veja o [LEIA_ME da v10f](docs/historico/entregas_removidas/v10f_20261002/LEIA_ME_V10F.md).

A v10d continua disponível em Parquet ([pasta](data/exports/v10d_20261001)); o Excel saiu na [limpeza de 16/10/2026](data/maintenance/limpeza_20261016/LEIA_ME.md) e pode ser refeito com `python -m marketdata.exporting.documented data/exports/<pasta>/exportacao_documentada.json`. Receita, EBIT, lucros e FCO são os da v10b. A v10d amplia EBITDA (61%), Capex e FCL (48%), arrendamentos e dívida líquida sem arrendamentos, com as hipóteses rotuladas, e traz crescimentos de EBIT, lucro e FCO; mantém as colunas reapresentadas (`*_restated`) e o ICPC 09 da v10c. Veja o [LEIA_ME da v10d](docs/historico/entregas_removidas/v10d_20261001/LEIA_ME_V10D.md).

A v10a está documentada no [LEIA_ME da v10a](docs/historico/entregas_removidas/v10a_20260930/LEIA_ME_V10A.md); o Excel dela foi aposentado na limpeza de 01/10/2026. São as mesmas 277 companhias e 14.106 observações da v9, com menos lacunas e nenhuma lacuna interna silenciosa. As lacunas internas das quatro variáveis obrigatórias caíram de 528 para 335 no trimestral e de 991 para 649 no TTM. Cada variável principal tem colunas `__gap` e `__gap_cause`. Há também o crescimento TTM entre observações (`*_ttm_yoy_panel`). Leia o [LEIA_ME da v10a](docs/historico/entregas_removidas/v10a_20260930/LEIA_ME_V10A.md) e as [definições de lacuna](docs/pesquisa/LACUNAS_INTERNAS.md).

A v9, descrita abaixo, continua disponível em Parquet ([pasta](data/exports/ttm_integrado_20260926)); o Excel saiu na [limpeza de 16/10/2026](data/maintenance/limpeza_20261016/LEIA_ME.md) e pode ser refeito pela exportação documentada da pasta. Há uma única tabela com 277 companhias e 14.106 observações. TTM recuperados, herança individual, indicadores, liquidez e retornos estão incorporados. Não é necessário combinar versões ou outras abas de dados.

Consulte o diagnóstico e alternativas para as lacunas (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)), o Parquet canônico (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)) e a configuração de exportação (removido na [limpeza de 19/10/2026](data/maintenance/limpeza_20261019/LEIA_ME.md)). A v9 incorpora a soma dos quatro trimestres aceitos quando faltava TTM. Os alertas de escopo e disponibilidade temporal permanecem explícitos. Variantes distintas ocupam colunas identificadas na mesma linha.

As versões anteriores permanecem em [Histórico](ENTREGA_FINAL/HISTORICO/LEIA_ME.md). O [atalho da entrega atual](ENTREGA_FINAL/ATUAL/LEIA_ME.md) abre o Excel da v11.

## Quero usar o programa para outra extração

Consulte [o guia do extrator](docs/EXTRACTOR_GUIDE.md) e [instalação/uso técnico](README.md). No Windows, `abrir_interface.cmd` continua disponível. A pesquisa não é requisito para usar o extrator.

## Quero compreender como chegamos à base

Consulte [o histórico da pesquisa](docs/pesquisa/LEIA_ME.md), [o catálogo de auditorias](data/audits/README.md) e [o índice geral da documentação](docs/README.md).

## Quero trabalhar no código ou manter os arquivos

Consulte [o mapa do projeto](docs/operacao/ORGANIZACAO.md), [scripts](scripts/README.md), [exemplos](examples/README.md) e [regras de retenção](docs/operacao/RETENCAO.md).

Não execute scripts de rodadas antigas como se fossem a rotina atual. Não combine variantes de EBITDA, dívida ou ROIC silenciosamente. O ambiente Python é o P314 (`C:/Users/hcarr/anaconda3/envs/P314/python.exe`); o antigo `.test_runs/round11_env` saiu na [limpeza de 16/10/2026](data/maintenance/limpeza_20261016/LEIA_ME.md).

Organização registrada em [RELATORIO_ORGANIZACAO.md](data/maintenance/organizacao_projeto_20260926/RELATORIO_ORGANIZACAO.md). Nenhuma base ou fórmula foi recalculada nesta organização.
