# Conferências antigas (Fase 1 da v16, 28/10/2026)

Fecha os itens "a conferir" do §4 do [PENDENCIAS](../../../docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md).

**Como foi feito**

- Cada item tem um script só de leitura, que roda da raiz do projeto (`python data/audits/conferencias_v16_20261028/<script>.py`).
- Cada script grava a evidência (JSON, CSV e log) nesta pasta.
- Nada fora desta pasta foi alterado: nem código, nem dados, nem entregas.
- Base conferida: v15.5 (painel v15.1, formação v15.5).

A tabela completa, caso a caso, está em [classificacao_v16.csv](classificacao_v16.csv). Cada caso recebe uma de quatro classes:

- `ok`;
- `ausencia_justificada`;
- `erro_para_v16`: a correção entra na Fase 5, atrás de uma chave nova, desligada por padrão;
- `decisao_do_pesquisador`: não é defeito, é uma extensão de regra que depende de decisão.

## Resumo por item

| Item | Script | Resultado | Efeito na base v15.5 |
|---|---|---|---|
| ROA tardios | `conferir_roa_tardios.py` | ok: as 14 linhas foram recuperadas pela versão 1 do RAD | 0 |
| ROA tardios, achado lateral | idem | ausência justificada (revisto na Fase 5): BrasilAgro, formação 31/03/2023. O FCO/ativo datado pela DFP v2 (15/05/2023) está correto, ver a correção 6 abaixo | 0 |
| Betas curtos | `conferir_betas_curtos.py` | ok: IGTI3 e RAIL3. Ausência justificada: AMBV3, JPSA4 e ALLL3 em 2011, e IMCH3. Erro: ABEV3, MEAL3 e TIET, cuja antecessora é de outra companhia e não está ligada | beta de 19 linhas, das quais até 11 entram no mercado |
| Invariância do DFC | `conferir_dfc_invariancia.py` | ok fora dos 13 escopos: 60 pares, nenhum divergente. Erro em 4 escopos individuais excluídos e herdados: a exclusão não vale e o TTM soma os métodos MI e MD. Mais 1 caso na rota dos trimestres aceitos | 6 linhas, nenhuma no ampliado nem no mercado |
| Reapresentações sem ponte | `conferir_reapresentacoes_sem_ponte.py` | 6 ok, 10 ausências justificadas, RJ Capital (mesmo erro do DFC), TIM S.A. 2021 e Unicasa 06/2013 (decisão) | 0 nas correções; 4 linhas no ampliado se a decisão for sim |
| Eletropar 2014-06 | `conferir_eletropar_2014.py` | ausência justificada: o ITR do 1T14 veio datado de 30/03 por erro de preenchimento na CVM | 0 (a companhia não tem linha na base, presença 0,10) |
| Regras E06 e Padtec no E05 | `conferir_regras_e06.py` | ok: Bemobi e Padtec no E05. Ausência justificada: CelgT. Erro: ITR 2026 da TIM (comparativo consolidado zerado). Decisão: giro da Padtec 2016-12 | TIM: 1 linha ganha crescimento. Padtec: 1 linha perde uma regressora opcional |
| Limite da mesma referência | `conferir_limite_mesma_referencia.py` | o caso passou a ocorrer. 2 células deveriam ter sido recusadas (JBS 2016-03-31, capex de imobilizado do v2 contra o v1 fixado) | 0 (capex não é regressora) |
| Desempenho do motor | `conferir_desempenho_motor.py` | a trilha por referência entrou (5a61b63). Sem o arquivo longo e com grupos de linhas maiores: não entraram, são otimizações opcionais | 0 (só tempo e memória) |

Conferi as afirmações centrais dos agentes no código e nos dados:

- **Invariância do DFC:** [knowledge_quarters.py:95](../../../marketdata/analytics/knowledge_quarters.py) calcula a invariância com o escopo pedido, antes de `scope_policy.resolve` (L124). O caso da Telebras de 30/06/2011 soma `DFC_MD+DFC_MI`.
- **Limite da mesma referência:** `history` (L147-150) exclui linhas da mesma referência com versão maior, e `replaced_windows` só procura nesse histórico ([deferred_knowledge.py:56](../../../marketdata/analytics/deferred_knowledge.py)). As 2 células da JBS (020575) estão no CSV.
- **Betas curtos:**
  - as linhas da ABEV3 e da MEAL3 têm beta nulo com 6 a 23 meses e estão fora do mercado;
  - a série RUMO3.B3 existe, com 481 pregões entre 01/04/2015 e 10/03/2017. O relatório de betas dizia o contrário, e isso foi corrigido aqui.

## Correções agendadas para a Fase 5

**Correções no motor contábil.** Elas mudam células do painel nas 428 companhias da v15.1.

1. **Invariância do DFC pelo escopo efetivo** (`knowledge_quarters.py`): recalcular `method_invariant` com `effective_consolidated`, depois da resolução do escopo. Atinge 19 células do painel em 4 escopos.
2. **Método do DFC na rota dos trimestres aceitos** (`accepted_quarters.accept_key`): exigir o mesmo método nos trimestres somados. Atinge 1 observação, a RJ Capital de 31/03/2013.
3. **Janela substituída por documento de versão maior** (`deferred_knowledge.replaced_windows`): procurar a origem em `later.rows`, com um teste que tenha v1 e v2. Atinge 2 células da JBS. O limite sai do docstring.
4. **ITR 2026 da TIM** (`scope_policy_v15.json`): pôr os comparativos de 2025 dos documentos 156650 e 159696 em `operand_level_individual_equivalent`, depois de ler o PDF do 1T26, e acrescentar uma marca de comparabilidade (controlada nova).

**Consequência para o plano:** o comparador v16 × v15.1 da Fase 5 não pode mais exigir as 428 companhias idênticas com `allowed_changes` vazio. A lista de mudanças admitidas passa a ser fechada: exatamente as células das correções 1 a 4 e as linhas novas da 023450. Qualquer outra diferença para a rodada.

**Correções na formação e na base:**

5. **Betas com antecessora de outra companhia** (`estimation_preparation.py`): estender `signal_previous_selection` pelas `maturity_predecessors`. Atinge ABEV3, MEAL3 e TIET.
6. **Data de conhecimento do FCO da BrasilAgro: retirada na Fase 5, não é erro.**
   - O ITR 2022-12-31 v2 (15/02/2023) reapresentou o comparativo do primeiro semestre do exercício: 219.362 → 204.106.
   - Somar a ele o anual FY22 da DFP v1, que está na base original, misturaria bases. A prova de que o FY22 não mudou (205.178)
     só veio com a DFP v2, em 15/05/2023.
   - O motor recusa a rota de propósito (`accounting_basis_unproven_after_restatement`). Pela convenção do primeiro divulgado, a
     data de 15/05/2023 está certa.
7. **Rumo Logística (Fase 4):** as linhas da RUMO3 entram com a série RUMO3.B3. A emenda RUMO3 → RAIL3, que fecharia os 23 meses do beta da RAIL3, só entra com conversão documentada.

## Achado da Fase 5: comparativo consolidado zerado lido como zero real

O piloto das correções do motor mostrou um erro que nenhuma das conferências antigas pegava.

**O erro.** No primeiro consolidado de uma companhia, o comparativo consolidado do ano anterior vem todo zerado, porque não foi
apresentado. A rota "anual anterior + acumulado corrente − acumulado anterior" lia esse zero como um valor e somava o acumulado do ano
anterior inteiro.

**Exemplo, TIM S.A. em 2021:**

| Medida | v15.1 | Correto |
|---|---|---|
| Receita TTM em 30/09/2021 | 30,5 bi | 17,9 bi |
| ROA | 9,0% | 7,1% |
| Crescimento da receita em 2022 | −25% e −33% (artefatos) | +9% e +14% |

**Tamanho.** A varredura (`data/audits/v16_20261028/varrer_comparativos_zerados_v16.py`) achou 85 documentos de 29 companhias com o
bloco consolidado comparativo da DRE todo zerado e o individual não. A linhagem das células do painel v15.1 mostra:

- 71 células com valor calculado sobre um operando zerado, das quais 59 em documentos sem tratamento até a v15;
- zeros falsos marcados como "disponível" nos comparativos, por exemplo a receita do ano anterior no mesmo documento.

**Correção (v16):** o tratamento fica na preparação da rodada, em `preparar_v16.py` (curadoria).

- **Regra.** Em todo bloco consolidado comparativo todo zerado com o individual não zerado (DRE, DRA, DFC, DVA e balanço), a regra
  `mark_not_reported_window`. Ela é curada, com PDF, nos 6 documentos lidos e mecânica nos demais.
- **Equivalência.** O individual entra como equivalente quando o acumulado corrente é igual nos dois escopos (critério B da regra B3).
  É documental na TIM e na Unicasa e mecânica nos outros. As entradas mecânicas ficam rotuladas, para que possam ser recusadas em bloco.

## Decisões do pesquisador

1. **Crescimento da receita pelo comparativo individual quando o consolidado vem zero.** São 4 linhas, que entrariam no ampliado (nenhuma no mercado): TIM S.A. 1T21 a 3T21, com +2,95%, +6,64% e +5,31%, e Unicasa 06/2013. Nos 4 casos o acumulado corrente é igual nos dois escopos. É uma extensão da regra B3, que hoje cobre só os TTM somados.
2. **Giro da Padtec 2016-12-31** (formação 2017-03-31) como NA em `correcoes_valor.csv`, como já é nos casos de 2017-03 e 2017-06. Atinge 1 linha.
3. **Data do ITR 1T14 da Eletropar** (de 30/03 para 31/03): opcional e sem efeito na base. A recomendação é manter, pela regra de não deslocar datas.

## Limites

- **DFC:** o teste de pares não separa divergência de método de reapresentação, por isso é conservador e tende a excluir a mais. Quatro escopos fora da lista não têm par nenhum, e nenhum deles chega à base.
- **Reapresentações:**
  - o catálogo da v12.3 não existe mais, e os casos foram reconstruídos pelos nomes;
  - "Locação" foi lida como Locamerica;
  - as rodadas reapresentada e ICPC 09 não foram conferidas.
- **Mesma referência:** a réplica não reaplica metadados documentais nem equações de controle. Ela se apoia na calibração, que deu zero marcas nas 5.103 origens que o motor de fato conferiu.
