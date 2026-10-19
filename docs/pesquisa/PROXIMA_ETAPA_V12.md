# Próxima etapa depois da v12 (preparação de 17/10/2026)

> **Situação em 18/10/2026:** o bloco A foi executado pela v12.1, e a v12.2 e a v12.3 fecharam as revisões sem rodada contábil. A base vigente é a [v12.3](../../data/exports/mestrado_didatico_v12_3_20261018/LEIA_ME_BASE_DIDATICA_V12_3.md), com 9.317 observações de 320 companhias e o conjunto mercado de 8.005. A lista vigente do que fica aberto está na [seção 7 das pendências](PENDENCIAS_PROXIMA_VERSAO.md#7-situação-depois-da-v123-18102026). Os blocos B a D continuam como abaixo, e o bloco E passa a usar a v12.3.

Ponto de partida:
- **Entrega vigente:** v12 ([painel](../../data/exports/v12_20261017/LEIA_ME_V12.md), [formação](../../data/audits/formacao_v12_20261017/LEIA_ME.md), [base](../../data/exports/mestrado_didatico_v12_20261017/LEIA_ME_BASE_DIDATICA_V12.md)).
- **Commit:** `df1e2e2` no `master`, sem push. O repositório está limpo.
- **Máquina:** o staging `C:\motor_execucoes` está vazio e o disco tem 62 GB livres.
- **Pendências:** a lista completa, com o motivo de cada uma, está na [seção 4 das pendências](PENDENCIAS_PROXIMA_VERSAO.md#4-situação-depois-da-v12-17102026).

As pendências se dividem pelo custo de execução. É isso que define o tamanho da próxima etapa.

## A. Sem rodada contábil (v12.1: formação e base, minutos de máquina)

| Item | O que fazer | Efeito esperado | Precisa de decisão? |
|---|---|---|---|
| Contax 31/12/2019 | Tipo de correção de sucessão com direito de subscrição (`succession_documental` com o valor do direito), no `formation_panel` e na regra da base | +1 linha | Não: segue a regra do E10 e do E20 |
| Somos (ABRE11 → ABRE3) e Sinqia (SNSL3M → SNSL3) | Linhagem dos candidatos de companhias antigas, com a trava da formação explicando as mudanças | Até +5 e +2 linhas | Não: documentado nas conferências do FF3 |
| Azul 30/09/2025 | **Decidido: manter só em cenário (E09)** | 0 linha | Decidido |
| Transição do IFRS 16 | **Decidido: cenário geral `sem_transicao_ifrs16`** (linhas de referência 2019 de todas as companhias); sem alerta individual | Só cenário (663 linhas) | Decidido |
| D1 e maturação (6 linhas) | **Decidido em 17/10: contar as formações da antecessora na maturação** (continuidade econômica, como as sucessões da v11.1), com marca e cenário | +6 linhas | Decidido |
| OSX 3T21 e OGX Maranhão 1T14 | Busca de documento; alerta se houver evidência | Só marca | Não |
| Rumo 2015–2017 | Conferir os instrumentos (pendência antiga) | A medir | Não |
| Manutenção da série B3 | Falsas quebras da regra `marker_breaks` (8), recoleta dos proventos da Fras-le e erros latentes (Klabin, FIQE3, RECV3, IFCM3 2022, VLID3) | Hoje nenhum na base | Não |
| Capitalização do FF3 | Medir na base o efeito dos 8 pares sem evento registrado | A medir | Não |
| "Sem Setor Principal" | Regra de predominância acima de 50%, como na Fictor, para os 11 emissores | Muda o setor e o macrossetor | Sim, se for adotada |

## B. Com rodada contábil completa (v13; cerca de 2 h 20 min de máquina e a cadeia inteira de travas)

- **Sergen, ITR de 2012:** regra de escala (×1000) com evidência. Não tem efeito na base.
- **Pendências do E06** (CelgT, Bemobi, ITR 2026 da TIM, giro da Padtec) **e da Padtec no E05:** regras documentais e de catálogo.
- **A7:** grupos de linhas maiores na consolidação. Muda os bytes, não o conteúdo.

Vale juntar esses itens numa versão só, quando houver motivo para outra rodada (por exemplo, o ITR do 3T26).

## C. Depende de dado externo (calendário)

- **NEFIN:** os fatores vão até 03/07/2026, então 210 janelas de 30/06/2026 não têm retorno ajustado. Basta conferir a página quando ela for atualizada e refazer a formação e a base.
- **ITR do 3T26:** sai em novembro de 2026. A formação de 30/09/2026 só tem retorno completo em janeiro de 2027.

## D. Infraestrutura

- **CI** (`.github/workflows/testes.yml`): conferir a primeira execução depois do primeiro envio ao GitHub. Nada foi enviado desde a v11.4; o envio precisa de autorização e da decisão sobre o rastreio de `data/`.
- **Orçamento de memória da regeneração** (`memory_budget_gb` com `memory_weights`): exercitar numa rodada real.
- **Comparador por companhia:** passa a ser a regra para todo script de painel inteiro (lição do 17/10, na memória do projeto).

## E. Etapa de pesquisa (análise e texto da dissertação)

A base v12.3 serve para os exercícios de regressão em painel.
- **Leitura:** BASE_ESTUDO_MESTRADO_v12_3.xlsx (removido na [limpeza de 19/10/2026](../../data/maintenance/limpeza_20261019/LEIA_ME.md)).
- **Gretl:** `abrir_no_gretl.inp` da [entrega v12.3](../../data/exports/mestrado_didatico_v12_3_20261018).
- **Estimação:** [estimacao_v12_3_20261018](../../data/audits/estimacao_v12_3_20261018), com as dimensões de robustez (winsorização, preço baixo, mesmas linhas do mercado, B/M com PL negativo, convenção do FF3 e limiares).

Resultados até aqui:
- dentro da amostra, o ROA segue significativo no básico e no ampliado; no conjunto mercado da v12.3, o momento continua positivo, e o B/M sem patrimônio negativo passa a ter o sinal esperado no MQO e nos efeitos fixos;
- fora da amostra, nada supera a média histórica na principal; o conjunto mercado melhora com o B/M novo, mas continua abaixo da média.

O que essa etapa pediria:
- definir as especificações finais;
- escolher as tabelas e os testes de robustez com os cenários já prontos;
- documentar o método para o texto.

## Decisões de 17/10/2026

- **Próxima etapa:** v12.1, sem rodada contábil (bloco A).
- **D1 e maturação:** contar a antecessora.
- **Azul 30/09/2025:** fica fora da principal e só no cenário `incluir_azul_20250930`. É a mesma regra das 59 janelas suspensas do E10.
- **IFRS 16:** o IFRS 16 atingiu todas as companhias, e não só a PRIO e a OSX.
  - Na base v12, 663 linhas de 177 companhias têm referência em 2019. Nelas, o ativo médio e o ativo de 12 meses antes ficam dos dois lados da adoção.
  - A PRIO e a OSX só apareceram porque a curadoria triou saltos de |Δln ativo| ≥ 0,40.
  - Decisão: a principal não muda, e entra um cenário geral `sem_transicao_ifrs16` que retira as linhas de referência 2019 de todas as companhias. Não há alerta individual.
  - Os outros quatro casos de mudança de política (Bradespar, General Shopping, IGB e Porto do Açu) seguem o precedente da Jereissati, sem alerta.

## Ordem recomendada

1. **Decisões do pesquisador:** Azul, IFRS 16 e D1 foram tomadas em 17/10. Falta decidir a regra do "Sem Setor Principal". Sem decisão, ela fica fora da v12.1.
2. **v12.1 com o bloco A**, como na v11.1 e na v11.2: formação e base refeitas, travas contra a v12, estimação e entregáveis. Cerca de meio dia, sem rodada contábil.
3. **Etapa de pesquisa** sobre a v12.1.
4. **v13 (bloco B)** só quando houver motivo para outra rodada contábil.
