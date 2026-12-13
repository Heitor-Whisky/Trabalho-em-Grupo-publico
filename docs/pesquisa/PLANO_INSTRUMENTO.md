# Plano: de entrega de pesquisa a instrumento permanente de fundamentos

## Situação em 31/10/2026

Fases 0 a 6 feitas, com o escopo reduzido da Fase 6: Ficha da companhia, Triagem e as planilhas delas. Por decisão do pesquisador, o núcleo da Fase 5 veio antes da Fase 4, e a Fase 7 só começa quando forem precisos dados depois de 2026-06-30. O conector do NEFIN, o comando do BCB e a decomposição generalizada, da Fase 3, ficam para a Fase 7 ou para o estudo que pedir.

## Contexto

Não haverá entrega do trabalho. O objetivo passa a ser um instrumento durável para extrair indicadores e fundamentos em situações futuras, com o conhecimento acumulado reaproveitável. **O uso mais provável no curto prazo continua sendo pesquisa acadêmica no mestrado.** Consulta pontual, triagem e séries para valuation vêm depois.

**Decisões do pesquisador (30/10/2026):** todos os usos importam, com pesquisa primeiro; financeiras ficam fora; atualização sob demanda; acesso por Python, interface, Excel e sessões do Claude.

**Diagnóstico, com evidência:**

| Problema | Evidência |
|---|---|
| Dois sistemas que não se falam | `marketdata/api.py` lê a geração antiga (860 companhias, 2020 a 2023, 6 tickers com preço). O painel v17 tem 429 companhias até 2026-06-30, sem API |
| Consulta por ticker quebrada | `ticker` nulo em 896 de 896 linhas depois de 2025-09-30 e em 7.653 linhas no total. O release só carrega a coluna adiante. A base não sofre: usa `provider_symbol` |
| Indicador novo custa uma rodada | O dicionário entra no `run_id` (`derived_regeneration.py:187`) |
| Nenhuma atualização incremental | Dado novo significa 170 minutos e a cadeia inteira. As partições por companhia não foram guardadas |
| Conhecimento preso em pastas | 94 entradas de escopo, 130.697 regras, 147 pastas de auditoria, sem dossiê por companhia nem manual da CVM |
| Fontes vulneráveis | `/data/` fora do git, ZIPs brutos sem cópia independente, `downloader.py:43-46` sobrescreve, e a CVM guarda só a versão sobrevivente. Disco com 72 GB livres (93% cheio) |
| Pesquisa nova custa caro | Cada estudo exige configuração à mão, e variante nova exige código |

## Regras

- **A v17 é a âncora acadêmica.** Pesquisa fixa `release="v17"`. O que for novo vive em `versionado/live/`.
- **O limite da âncora é o selo:** arquivo listado em `manifest.json` nunca muda. `orientacoes.json`, `cadeia_v17.json`, `PENDENCIAS` e LEIA_MEs ficam fora do selo e podem ser corrigidos.
- **Código novo fica fora do fecho de imports da rodada** (`marketdata/utils/code_identity.py`). `api.py`, `update_service.py` e `marketdata/__init__.py` estão dentro: não editar. Conferir com `import_closure` antes de tocar em qualquer arquivo existente.
- Uma rodada pesada por vez. Commit e push ao fim de cada fase, com suíte e CI verdes.
- Toda fase entrega algo utilizável sozinha. A Fase 7 pode parar sem prejudicar as anteriores.

## Ordem e tamanho

Tamanho aproximado de trabalho, sem contar suas respostas nem rodadas repetidas. A pesquisa vem cedo porque é o uso de curto prazo.

| Fase | Entrega | Tamanho |
|---|---|---|
| 0 | Proteção e correções | Horas, mais o tempo da cópia |
| 1 | Camada única de leitura | 1 dia |
| 2 | Mecanismo de indicadores sem rodada | Horas |
| 3 | Kit de pesquisa | 1 a 2 dias |
| 4 | Catálogo de indicadores | 1 dia |
| 5 | Base de conhecimento | 2 a 3 dias |
| 6 | Interface e Excel | 1 a 2 dias |
| 7 | Atualização sob demanda | 1 semana ou mais, a maior e a mais incerta |
| 8 | Higiene opcional | Conforme sobrar valor |

## Fase 0. Proteger o que existe

1. Tag `v17-final` no commit `7009d86`.
2. As correções pendentes, nenhuma em arquivo selado:
   - `PENDENCIAS` seção 4, com Locamerica, Raia e Mater Dei fechadas;
   - aviso da IGB 2011 na aba Como usar, com o Excel do painel gerado de novo;
   - `ler_familia`, `decompor` e a reprodução na cadeia;
   - **limitação nova no `PENDENCIAS` 0i e na aba Como usar:** `ticker` nulo em 7.653 de 19.229 linhas do painel, inclusive todas as 896 depois de 2025-09-30. O release só carrega a coluna adiante, desde a v12. Consulte por `company_id` até a Fase 1.
3. **Inventário de `data/`:** classificar cada pasta em insubstituível (ZIPs brutos, RAD, IPE, PDFs, curadoria), reconstruível ou descartável, com tamanho e sha256. Saída em `data/maintenance/inventario_20261031/`.
4. **Cópia do insubstituível fora do OneDrive.** OneDrive sincroniza, não é cópia de segurança. O destino (HD externo ou nuvem) é escolhido por você quando o inventário mostrar o tamanho. Conferência por sha256.
5. **Tirar o `.git` do OneDrive** (`git init --separate-git-dir`), depois da cópia e com o clone conferido. **Isto reverte uma decisão do plano v17**, que deixava a mudança para depois da defesa. Sem defesa, a condição caiu, e o `.git` de 1,46 GB sincronizado segue sendo risco de corrupção.
6. `ruff` no ambiente local, para pegar localmente o que hoje só o CI pega.

## Fase 1. Camada única de leitura

Pacote novo `marketdata/fundamentals/` (`release.py`, `instruments.py`, `reader.py`), sobre polars lazy. Medido no levantamento: célula em 0,06 s, pico de 0,75 GB. O arquivo longo tem 51,9 GB descomprimido, 48 GB dele em `calculation_json`, que só é lido com `provenance(full=True)`.

| Função | Uso |
|---|---|
| `value(empresa, variavel, reference, as_of, basis)` | Um valor, com a data em que era conhecido |
| `series(empresa, variaveis, inicio, fim, as_of)` | Série histórica |
| `cross_section(variaveis, reference ou as_of, where)` | Corte para triagem e pesquisa |
| `company_sheet(empresa)` | Ficha: identidade, indicadores, cobertura, alertas |
| `provenance(empresa, reference, variavel, full)` | Documento e cálculo por trás da célula |
| `search_dictionary(texto)` | Achar a variável certa |

- **`as_of`:** usa `result_available_from` de `disponibilidade_temporal.parquet`, ou `knowledge_date`. Colunas com look-ahead (reapresentado, base única, retornos futuros) são bloqueadas sob `as_of`.
- **Ticker:** `ticker_at(empresa, data)` e `resolve(identificador, data)` por intervalos datados de `candidatos_v16.csv` e cadeias de `predecessor_ticker`. A ambiguidade (RUMO3, AMBV3) gera erro. Sucessão entre emissores só com `follow_succession=True`. O painel não é editado.
- **Seleção de release:** `ENTREGA_FINAL/catalogo.json` segue como âncora; `release="v17"` é fixo, e `latest` virá de `data/live/catalogo_live.json`.
- **`MarketData`:** não editar. Documentar como obsoleta para fundamentos e mantê-la para preços.
- **CLI:** comando `consulta`, se `cli.py` estiver fora do fecho; caso contrário, módulo próprio.

## Fase 2. Mecanismo de indicadores sem rodada

`marketdata/fundamentals/derived.py`: registro versionado (operandos, expressão, definição, versão), mais razões livres em aritmética restrita. Nada é gravado, então o dicionário e o `run_id` ficam intactos.

- `known_from` é o máximo dos operandos, e operando oculto dá nulo.
- Lacuna se propaga; misturar PIT e reapresentado é recusado.

## Fase 3. Kit de pesquisa

O uso de curto prazo, sobre as Fases 1 e 2. Não depende do catálogo da Fase 4.

- `python -m marketdata estudo novo <nome>`: cria pasta com especificação no molde de `ESPECIFICACAO_V17.md`, configuração, `release` fixo e registro.
- **Regressora derivada sem refazer a base:** `estimate` aceita indicadores do registro, unidos à base por chave e winsorizados pela regra da preparação (`core.winsor_on_population`).
- Exemplo funcional de ponta a ponta, com a hipótese de um indicador que a v17 não testou.
- Fontes de pesquisa: NEFIN com conector de renovação e CLI para o BCB (`sources/bcb/sgs.py`).
- Generalizar para estudos o que nasceu para entregas: `delivery_lock`, regra de leitura (`ler_familia_v17.py`) e decomposição.

## Fase 4. Catálogo de indicadores

Pode correr em paralelo à Fase 3.

- **Não financeiras:** rentabilidade e DuPont, margens, alavancagem, liquidez, giro, capital de giro, geração de caixa e crescimento.
- **Múltiplos** (P/L, EV/EBITDA, dividend yield) usam preço e capitalização datados e só valem onde o valor de mercado tem documento. Fora disso, nulo.

## Fase 5. Base de conhecimento

Em `docs/conhecimento/`, com dados gerados a partir dos catálogos.

| Peça | Conteúdo |
|---|---|
| `MANUAL_CVM.md` | Peculiaridades da fonte: versão sobrevivente, escala declarada errada, comparativos zerados, troca de método do DFC, escopo individual e consolidado, RAD, IPE. Cada uma com exemplo e como detectar |
| `INDICADORES.md` | Gerado do dicionário e do registro: fórmula, contas, armadilhas, cobertura |
| `DECISOES.md` | Decisões metodológicas por tema, com motivo e evidência, cobrindo v10 a v17 |
| `ACHADOS.md` | O que a pesquisa concluiu e o que não se sustentou: placebo dos efeitos fixos, B/M dependente da especificação, nada supera a média fora da amostra |
| `versionado/conhecimento/registro_curadoria.parquet` | Registro único: escopo, regras, correções de valor, capitalização, sucessões, retornos e alertas, por companhia, período, tema e evidência |
| `empresas/<id>.md` | Dossiê gerado para as 429: identidade no tempo, sucessões, cobertura, lacunas, curadoria e alertas |

O gerador falha se uma fonte citada faltar. Dossiês e manual de indicadores saem de script, nunca à mão.

**Para sessões do Claude:** `CLAUDE.md` na raiz do projeto (hoje não existe), skill `.claude/skills/fundamentos/` com como consultar e como citar a origem, e a memória condensada.

## Fase 6. Interface e Excel

- **Interface:** páginas Empresa (ficha), Setor e Triagem e Indicadores, com a origem da célula a um clique, todas pelo leitor da Fase 1. Páginas presas à geração antiga saem do menu.
- **Excel:** ficha da companhia e corte de triagem, com fórmulas vivas, série e origem, por `marketdata/exporting`.
- **Documentação de entrada:** `README` e `COMECE_AQUI` reescritos para quem chega com uma pergunta, não para quem audita uma entrega.

## Fase 7. Atualização sob demanda (maior risco)

**Ponto de parada no passo 2.** Se a ingestão não reproduzir a v17, a fase para aí, e o produto das Fases 1 a 6 fica intacto sobre a v17.

1. **Baixar sem sobrescrever:** `raw_dir` datado, porque `downloader.py:43-46` grava em caminho fixo e a CVM só guarda a versão sobrevivente.
2. **Promover a ingestão** de scripts de auditoria para `services/live_ingest.py` (`treat`/`project` de `preparar_v11.py`, controles de `preparar_v16.py`). **Critério:** reproduzir os candidatos da v17 e o GATE.
3. **Detectar** companhias com documento novo, sumido ou reversionado, pelos índices dos ZIPs.
4. **Recalcular a companhia inteira** em `services/live_update.py`, reusando `_company_partition`, `_integrate_company_from_parts` e `_one`. `derived_regeneration.py` não é editado.
5. **Cache por companhia:** sha256 de vintage, resumo compartilhado (configurações, políticas, catálogos, código) e resumo da companhia. Mudança compartilhada força rodada completa. Curadoria entra em lotes. Cerca de 12 a 15 GB, fora do OneDrive.
6. **Consolidar** em `data/live/<data>/`, com `audit-gaps`, portões e `allowed_new_keys` gerado, cada chave citando o documento novo.
7. **Gate novo `pit_no_rewrite`:** célula anterior alterada só pode ter sido nula ou ficar disponível depois do corte anterior. `escala_suspeita` em linha nova vira fila de revisão.
8. **Reapresentado:** recalcular as mesmas companhias, se a equivalência provar que basta. Pular só como rascunho `pit_only`, nunca `latest`, porque dado velho gera `__prior_restated=False` falso (`panel_release.py:138-142`).
9. **Linhas novas saem com `curation_pending`:** não têm nenhuma das 130.697 regras feitas à mão. Pesquisa continua fixada na v17.
10. **Companhias novas:** proponente por cadastro e índices da CVM, sem financeiras, com confirmação humana.

**Custo esperado:** cerca de 50 segundos de processamento por companhia, ou 8 minutos para 20 companhias. Em temporada de balanços, com 265 a 282 companhias, são cerca de 2 horas: o ganho vem entre temporadas e nas consultas pontuais.

## Fase 8. Higiene opcional

Só o que sobrar de valor: dividir `estimation_preparation.py` com a trava-mestra como rede, formação reproduzível por sha256, tela Tarefas abrindo na configuração principal e `derivar_excel_v17.py` alinhado ou removido.

## Verificação

- **Fase 0:** restauração de amostra a partir da cópia, com sha256; clone limpo com `verificar_clone` e suíte.
- **Fases 1 e 2:** v17 como gabarito: `value` e `cross_section` batem célula a célula com o painel; `ticker_at` cobre as 260 de 290 companhias estimadas para 2026-06-30, e as demais dão nulo com motivo; testes de look-ahead que falham se uma coluna proibida vazar; RUMO3 e AMBV3 geram erro de ambiguidade; indicador derivado confere contra coluna existente do painel (`roe_total_ttm`, `ebitda_margin`, `net_debt_ebitda`).
- **Fase 3:** estudo de exemplo roda do zero; reproduzir a família da v17 pelo kit dá os mesmos coeficientes.
- **Fase 4:** cada indicador confere com um cálculo manual em amostra de companhias.
- **Fase 5:** gerador reprodutível, links conferidos por `test_docs_links.py`, dossiês por amostra contra o painel.
- **Fase 6:** interface aberta em cada página com dados reais; Excel recalculado sem erro de fórmula.
- **Fase 7, replay com holdout:** partir só de documentos entregues até 31/07/2026, aplicar os retidos em incrementos e comparar com a v17 como oráculo, célula a célula (`comparar_v17_v16_2.py` e `compare_previous`). Primeiro as 16 companhias do piloto, depois todas. Dois incrementos têm de dar o mesmo que um. A passagem vira o cache inicial.

## Fora deste plano

Financeiras, execução agendada sem supervisão e edição da v17.
