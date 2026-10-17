# v12 — plano revisado das fases 2 a 6 (17/10/2026)

Revisão do plano aprovado em 16/10 (`C:\Users\hcarr\.claude\plans\objetivo-do-projeto-criar-typed-truffle.md`) depois da fase 1 (commits 78dc642 e d364c1b). Parte de quatro fontes:
- os levantamentos de 17/10 sobre o universo, mercado e retornos, a rodada completa e a base;
- os tempos medidos nas rodadas da v11 e da v11.2;
- as decisões do pesquisador de 17/10 (tolerância de 0,5% e Mills pelo individual);
- os ajustes que a revisão da fase 1 deixou para antes da fase 4.

O escopo é o mesmo do plano aprovado. O que muda é a ordem, o detalhe e alguns pontos que o levantamento corrigiu.

## O que o levantamento mudou

| Ponto do plano | O que se viu | Ajuste |
|---|---|---|
| Universo: "51 de fora só pelos 5 anos" | Na aba de referência, 56 companhias têm o motivo "Menos de 5 anos com ITR e DFP" e não estão na v11.2. Delas, 51 têm preço no FF3, com mediana de 20 meses (de 1 a 64). As outras 5 saíram de bolsa em 2011–2013 (MCM Cimentos, Pronor, Pró Metalurgia, Telemar Participações, Vivo Participações). | Entram as 56 no universo. A maturação decide quem chega à base. As 5 sem preço ficam no painel contábil, mas sem linha na base. |
| "22 com motivo documentado" | `melhorias_20261016/impacto/f_universo_sem_requisito.csv` não traz motivo. Das 75 do FF3, 21 nem estão na aba de referência, 1 é a Redecard (adquirência), 1 a Wiest (sem ITR/DFP) e 1 a OranjeBTC (pendente). Entre as 21 há casos grandes: Equatorial Maranhão (180 meses), MRS Logística (179), AES Tietê (55), IMC (45) e Ambev antiga (29). | Tabela de decisão por companhia, com o registro da CVM (categoria, mercado, situação) e os documentos que existem. O critério continua o da aba (balcão, outro emissor, estrangeira etc.); onde a aba é omissa, a decisão vai ao pesquisador com a evidência. |
| Maturação | Fica em `estimation_preparation` (`minimum_prior_usable_quarters=4`, `maturity_basis="formation_eligible"`). Conta as formações da própria companhia e não depende do universo. | Nenhuma mudança de código. Basta tirar o requisito de 5 anos do universo. |
| Tempo das fontes e da projeção | Fontes cerca de 2 min e projeção cerca de 3 min (v11, 32 companhias). | A fase 2 é curta em máquina; o tempo vai para a curadoria das 21. |
| Coleta de mercado | O ciclo das 32 companhias novas da v11 levou cerca de 11 min: candidatos, Yahoo, eventos B3, séries B3 e volumes. Os eventos B3 já viraram módulo (`sources/b3/listed_companies.py`). | Usar os scripts da v11 como modelo, com o módulo de eventos. |
| Momento, beta, valor de mercado e B/M | Só há medição fora do pacote (`melhorias_20261016/impacto/medir_impacto.py`). O beta usa o painel mensal do projeto FF3, numa pasta irmã fora do repositório. Momento não tem código. | Código novo em `formation_panel` (bloco `signals` e entradas `market_factors` e `market_capitalization`). Retornos mensais a partir das próprias séries de preço; mercado e fatores do NEFIN congelado. Nada lido da pasta irmã. |
| Retornos ajustados | `alternative_returns` já existe em `estimation_preparation` (colunas `<x>_{h}m`). Na formação, o prefixo `alt_` é da sensibilidade de classe de ação. | `ret_capm` e `ret_ff3` são criados na formação, com nome sem o prefixo `alt_`, e chegam à base só por configuração. |
| Conferência de retornos (B2) | Três scripts em cadeia: `montar_alertas_janela` v11, v11.1 e v11.2, com 11.301 janelas. `return_crosscheck.py` não existe. | Módulo novo com as regras da cadeia. A trava compara o módulo com o `resumo_v11_2.json` nas janelas antigas. |
| Rodada completa | Na v11.2, com 3 processos: PIT 24 min, reapresentado 71 min, ICPC 09 2 min, mais reintegrações e lacunas; cerca de 2 h no total. O vigia de memória disparou com 4 processos. `REGEN_WORKERS` só é lido por `desempenho_20261016/rodada_completa/rodar.sh`. Houve um travamento em 17/10, no piloto. | Rodar com o lançador limitado (`executar_limitado.py`, retomada por ponto de controle) e 2 processos. Estimativa de 3 a 3,5 h. Nada pesado em paralelo. |
| Portão de qualidade no release (B6) | O `release-panel` não chama o portão; só a base chama. | Chave `quality_gate` no fim de `panel_release.deliver()`, chamando `research_gate.run`. |
| Política de CSV do painel | `panel_release.save()` grava sempre Parquet e CSV, inclusive o painel reapresentado. | Chave `csv_outputs`, como a da base (`parquet_only`). |
| Dicionário do painel | Nenhum código gera o dicionário: ele é copiado da v11.2 (163 linhas para 398 colunas; 189 sem entrada). | Gerador do dicionário a partir do dicionário de indicadores e das regras de sufixo do portão, com conferência de cobertura total. |
| Variáveis de mercado na base | Toda feature passa pela linhagem contábil (`prepare_frame`, l.315–343), e uma coluna sem linhagem falha. | Tipo novo de feature (`origin: market`), conhecida na formação e sem linhagem. B/M fica como razão com o PL da linhagem e o ME de mercado. O mesmo tipo entra em `research_gate.recompute_feature`, no dicionário e nos aliases do Gretl. |
| Estimação | `estimar.py` e `comparar_mesma_amostra.py` têm `SETS` e `DEPENDENT` fixos no código. | Pasta `estimacao_v12` com `SETS["mercado"]` e as dependentes CAPM e FF3. A comparação entre básico, ampliado e mercado é feita na mesma amostra. |

## Fases, em ordem

### Fase 2 — Universo e insumos contábeis das companhias novas (0,5 a 1 dia)

1. **`data/research/round17/montar_universo_v12.py`:** tabela de decisão por companhia para as 56 da aba e as 24 restantes do FF3, com motivo, evidência (registro da CVM, documentos ITR e DFP nas ZIPs locais, janelas BDI) e decisão. Pela decisão de 16/10, entram as 56; as 24 seguem a aba, e onde a aba é omissa a decisão fica pendente do pesquisador (ponto de decisão D1, abaixo).
2. **`preparar_v12.py fontes` e `projecao`:** reaproveitam os passos da v11, com o GATE das 3 companhias. Saída em `round17/contabil_*`.
3. **`preparar_v12.py anexos`:** refeito com as companhias novas anexadas depois das linhas da v11.2. Os controles v8 das novas são calculados com o catálogo v4 e a regra dos controladores. A política de escopo, os metadados e as configurações não mudam.
4. **Piloto curto:** as companhias novas com preço mais longo, mais o GATE, só no PIT. Conferência da identidade e da cobertura.

### Fase 3 — Mercado, retornos e formação v12 (1 a 1,5 dia)

1. **Coletas das companhias novas** (cerca de 15 min de máquina): candidatos pelas janelas da aba Tickers, pedido ao Yahoo, eventos B3 pelo módulo, séries de retorno total B3 e volumes do cache COTAHIST.
2. **`marketdata/services/return_crosscheck.py` (B2):** as regras da cadeia de alertas; a trava reproduz as 11.301 janelas da v11.2.
3. **Pendências de retorno**, cada uma com registro:
   - Eletropaulo 30/06/2018 (E20);
   - as 16 conferências do FF3: além do CSV das 2 janelas com provento, as 2 junções e as 12 continuidades, que hoje só estão em `resultados.json`;
   - o teste de provento repetido nas 149 janelas `nao_testado`, pelo método da v9;
   - as 10 omissões do E03 pela fonte primária;
   - a marca da Fictor;
   - os três cenários de sensibilidade: E14, direito no piso e Azul. No direito no piso, o `resultado.json` do E10 tem 22 ocorrências e a pendência cita 12; antes de montar o cenário, a lista precisa ser deduplicada.
4. **`formation_panel`** (chaves desligadas por padrão, com testes):
   - momento 12-1;
   - beta CAPM com 24 a 60 meses até o mês anterior à formação;
   - ME no mês da formação, da capitalização congelada do FF3;
   - B/M;
   - `ret_capm` e `ret_ff3` pelas pontas da janela.

   Os fatores do NEFIN acabam em 03/07/2026, então as 209 janelas de 30/06/2026 ficam NA, com a causa registrada.
5. **Formação v12:** trava contra a formação v11.2 com as chaves desligadas, e diferenças só por companhia nova ou por pendência fechada.

### Fase 4 — Rodada contábil completa e painel v12 (0,5 a 1 dia; 3 a 3,5 h de máquina)

Ajustes antes de rodar, vindos da revisão:
- as configurações completas com 2 processos (feito);
- o comparador v12 × v11.2 com causa provada na trilha, como no piloto;
- espaço em disco: 62,7 GB livres, e a rodada da v11.2 ocupou cerca de 28 GB.

1. **Rodada:** PIT, reapresentado e ICPC 09, com reintegração e lacunas, pelo lançador limitado com retomada.
2. **Comparador** sobre os painéis longos e largos da v11.2: cada diferença com causa. Nas companhias antigas, só as causas da fase 1; nas novas, a marca de companhia nova. "Outra" tem de ser zero.
3. **`release-panel` v12:** portão de qualidade (B6), `csv_outputs`, dicionário gerado com cobertura total e escala suspeita zerada ou explicada.
4. **Cópia para o projeto** conferida por sha256 e staging apagado com registro.

### Fase 5 — Base v12, estimação e entregáveis (1 dia)

1. **`estimation_preparation`:**
   - feature de mercado (`origin: market`);
   - conjunto `mercado`;
   - dependentes alternativas `ret_capm` e `ret_ff3`;
   - um cenário por correção, por nome de hipótese (não por `evidence_class`): sem escopo por operando, sem Mills, sem controladores, sem tolerância e sem escala.

   Fica uma decisão para quando o cenário for montado: tirar as células que trazem a hipótese, ou só as que ela mudou. Na Cosan há células com a hipótese de tolerância e valor igual ao da v11.2. A recomendação é tirar por presença da hipótese, que é o caso mais conservador, e registrar quantas células não mudaram de valor.
2. **Configuração v12** por `extends` da v11.4, com `quality_gate.require`.
3. **Trava v11.4 → v12:** linhas novas só de companhias novas e linhas alteradas só por causa classificada.
4. **Estimação** (`estimacao_v12`): básico, ampliado e mercado na mesma amostra, mais o efeito do universo novo (v12 contra v12 sem as novas).
5. **Gretl e planilha de estudo:** os geradores da v11.4 adaptados; as constantes de colunas, marcas e cenários são editadas à mão.

### Fase 6 — Documentação e fechamento (0,5 dia)

LEIA_ME do painel, da formação e da base v12; índices (VERSOES, COMECE_AQUI, catálogo, ENTREGA_FINAL); documentos desatualizados (VARIANTES_PIT_RESTATED, LACUNAS_INTERNAS, `docs/pesquisa/LEIA_ME`, notas do E16 e do E17); pendências; memória; commits por fase.

## Pontos de decisão do pesquisador previstos

- **D1 (fase 2):** as companhias do FF3 que a aba de referência não cobre, com a evidência de cada uma.
- **D2 (fase 3):** só se alguma pendência de retorno não tiver evidência que decida sozinha. Eletropaulo é a candidata.
- **D3 (fase 5):** o critério de retirada nos cenários por hipótese, se a recomendação acima não for aceita.

## Riscos

- **Travamento da máquina:** rodadas pesadas sempre pelo lançador com retomada, 2 processos e nada em paralelo.
- **Curadoria que revela casos novos** (como a Mills e a escala na fase 1): cada caso novo vai com evidência e, se mudar regra, para o pesquisador.
- **Diferenças sem causa no comparador da fase 4:** cada uma pode custar outra rodada completa, de 3 h.
- **Coletas na internet** (Yahoo, B3): o ritmo depende das fontes; respostas guardadas com sha256 e retomada sem repetir pedido.
