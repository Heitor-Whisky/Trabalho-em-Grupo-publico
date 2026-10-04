# Candidato de instrumento da Atom/Fictor (BR_CVM_015423) para a formação v11 (04/10/2026)

Dados de mercado da companhia que a verificação [E12](../../../revisao_v11_20261004/evidencias/E12_fictor_atom/LEIA_ME.md) recuperou por `company_periods` (start 2020-06-30, end 2024-12-10). É o mesmo padrão da [fase 4 das 32 companhias novas](../LEIA_ME.md), aplicado a uma companhia. Script: [preparar_candidatos_fictor.py](preparar_candidatos_fictor.py), cópia adaptada de [preparar_candidatos_v11.py](../preparar_candidatos_v11.py). Nenhum arquivo existente foi alterado.

## O que foi feito

1. **Candidato** (`base`): `normalize_candidates` sobre as três linhas da aba Tickers da 015423, com as janelas da própria aba, a cobertura de 2011-01-03 a 2025-12-30 e a tolerância padrão.

   | Linha da aba | Janela | Decisão |
   |---|---|---|
   | INET3 (Inepar Telecom) | 2011-01-03 a 2014-08-29 | fora: antes do período |
   | **ATOM3** (BRATOMACNOR1, ON) | **2017-03-23 a 2024-12-18** | **candidato** |
   | FICT3 (BRFICTACNOR3) | 2024-12-19 a 2025-12-30 | fora: depois do end (regime Fictor, E12-06) |

   - A validade do ATOM3 fica a da aba. Quem corta o período é o `company_periods` (E12-04).
   - **Sucessão ATOM3 → FICT3:** `propose_successors` a propõe (1 pregão, ln −0,024) e ela é **recusada**. A troca de código e ISIN é de 19/12/2024, depois do end. Ver [sucessores_propostos_fictor.csv](sucessores_propostos_fictor.csv).
   - **ATED3:** nenhuma linhagem (Atom Educação, CVM 027677, outro emissor, nascido da cisão de 11/12/2024).
   - **Troca de código ou de ISIN no período:** nenhuma. Na COTAHIST à vista, de 2019-06-28 a 2024-12-18, só há ATOM3/BRATOMACNOR1 no BDI 02 ([codigos_isin_no_periodo_fictor.csv](codigos_isin_no_periodo_fictor.csv)). FICT3 (19/12/2024) e FASA3 (31/08/2026) vêm depois.
   - **Pregões fora das janelas da aba:** são os do BDI 08 de 2014-2017 (INET3 e ATOM3), todos antes do período ([fora_das_janelas_fictor.csv](fora_das_janelas_fictor.csv)). O script falha se algum cair a partir de 2019-06-28.
   - **Renomeação pelo Yahoo:** a regra das 32 só se aplica a papéis negociados em 2025, e não é o caso do ATOM3.
2. **Yahoo** ([precos_yahoo_fictor_v11_20261004](../../../../research/precos_yahoo_fictor_v11_20261004/LEIA_ME.md)):
   - **ATOM3.SA:** não encontrado.
   - **FICT3.SA** (pedido só como diagnóstico): 54 barras, de 17/07/2026 a 01/10/2026, sem eventos. O Yahoo **não** migrou o histórico do ATOM3.
3. **Eventos da B3** ([eventos_b3_fictor_v11_20261004](../../../../research/eventos_b3_fictor_v11_20261004/LEIA_ME.md)): 3 dividendos e nenhum evento em ações.
4. **Série B3** ([serie_b3_fictor_v11_20261004](../../../../research/serie_b3_fictor_v11_20261004/LEIA_ME.md)): ATOM3.B3, construída como nas 32.
5. **Fonte** (`final`, regra da v8): **ATOM3.B3** (`b3_cotahist_total_return`), porque o ATOM3.SA não tem barras.

## Proventos apontados pela E12

| Data ex | Evento | Na B3 | Na série ATOM3.B3 | No Yahoo |
|---|---|---|---|---|
| 29/04/2021 | dividendo de R$ 0,30 (data com 28/04) | sim | ligado (9,45 → 9,11; dia −0,4%) | não há série |
| 02/05/2022 | dividendo de R$ 0,06898 (data com 29/04) | sim | ligado | não há série |
| 02/05/2022 | **bonificação de 0,1390451617** ação por ação (AGO/AGE de 29/04/2022) | **não** (`stockDividends` vazio) | **quebra** `unrecorded_stock_event` (marca EDB) | não há série |
| 25/04/2023 | dividendo de R$ 0,32038 (data com 24/04) | sim | ligado (3,12 → 2,68; dia −4,3%) | não há série |

- Os fechamentos anteriores informados pela B3 (9,45, 2,97 e 3,12) são iguais aos da COTAHIST.
- **Quebra da bonificação:** pela regra da série, ela tira o retorno da janela da formação de 2022-03-31, como a bonificação do PORT3 em 2022 nas 32.
- **Reconstrução documental (proposta, não aplicada):** a fonte é o FRE 2022 v5, quadro 796, item 3.3, guardado na E12. O detalhe está em [correcao_documental_proposta_fictor.csv](correcao_documental_proposta_fictor.csv), no esquema de `correcoes_v11.parquet` (`correction_type = documental`).
  - O dia 02/05/2022 rende +2,48% (2,61 × 1,1390451617 / (2,97 − 0,06898)). A E12 dizia "exatamente o fator", mas desconsiderava o dividendo.
  - A janela de 2022-04-01 a 2022-06-30 rende −12,79%.
  - A linha passa nas conferências de `apply_return_corrections`.
  - `entry_volume` e `exit_volume` são quantidades de ações da COTAHIST (83.000 e 29.800), não volume financeiro; a conferência só exige que sejam positivos.
  - Entrar em `montar_correcoes.py` é decisão de quem mantém as correções.

## Resultado

- [candidatos_fictor.csv](candidatos_fictor.csv): 1 candidato, com as mesmas colunas e a mesma ordem de `candidatos_v11.csv`. `load_candidates` lê o arquivo sozinho e também anexado a `candidatos_v11.csv` e a `candidatos_formacao_v11.csv` (o arquivo de `formacao_v11a.json`): são 645 linhas e 368 companhias em cada um.
- [series_b3_fictor.parquet](series_b3_fictor.parquet): 2.279 pregões do ATOM3.B3 (2015-10-14 a 2024-12-18), 1.360 deles de 2019-06-28 a 2024-12-10. Esquema idêntico ao de `series_b3_sem_yahoo_v11.parquet` e de `series_b3_formacao_v11.parquet`.
- **Nenhuma colisão:**
  - ATOM3.B3 e ATOM3.SA não existem na coleta Yahoo da v11, nas séries B3 já usadas (277, 58, 32, sucessões) nem nos arquivos suplementares;
  - company_id, ticker, provider_symbol e instrument_id não existem em `candidatos_v11.csv` nem em `candidatos_formacao_v11.csv`;
  - os códigos ATOM, FICT e FASA não estavam em nenhuma coleta de eventos.
- [janelas_fictor.csv](janelas_fictor.csv): 18 formações trimestrais, de 2020-06-30 a 2024-09-30.
  - **Presença no ano anterior:** 100% em todas as 18, pela série (`yahoo_liquidity` sobre a série preenchida no calendário, como `with_supplementary`) e pela COTAHIST (pregões do calendário da v9 com quantidade > 0). Todas passam de 0,95 e são iguais às da E12.
  - **Retorno de 3 meses:** a entrada é o primeiro pregão depois da formação. A saída é o primeiro pregão na data da formação seguinte ou depois dela, como em `build_returns`; por isso a formação de 2024-09-30 sai em 2025-01-02. A fonte escolhida é a própria B3, então as duas colunas coincidem.
    - 16 janelas observadas;
    - 2022-03-31: `adjustment_break_in_window` (a bonificação); a coluna `retorno_3m_b3_bonificacao_documental` traz a reconstrução;
    - 2024-09-30: sem pregão de saída e com a cisão de 11/12/2024 na janela. Fica fora pelo end (E12-05).
  - **Linhas finais estimadas pela E12** (2021-06-30 a 2024-06-30): 12 de 13 com retorno. A 13ª depende da correção proposta.
- [resumo.json](resumo.json) e [resumo_base.json](resumo_base.json): sha256 de insumos e saídas, decisões e limitações.

## Limitações

- **Fonte única:** sem Yahoo, as janelas não têm conferência entre provedores.
- **Saltos sem evento** (ficam registrados, como nas 32):
  - 31/03/2021, de 3,82 para 8,84, com volume cerca de 100 vezes o usual e sem marca ex. É o último pregão da janela de 2020-12-31, que é de maturidade e não linha final;
  - 18/10/2024, de 2,48 para 4,05 (AGE da cisão), na janela de 2024-09-30, fora pelo end.
- **Pregões fora do calendário:** 2017-05-29 e 2020-11-20 não estão no calendário da formação v9 e saem no preenchimento, como em `with_supplementary`.
- **Formação:** este arquivo não entra sozinho na formação. Anexar o candidato e a série aos insumos da v11 é um passo à parte.
- **Logs:** `base.log` e `final.log`.

## Ordem de execução

Rodar da raiz, com `PYTHONUTF8=1`:

`preparar_candidatos_fictor.py base` → `precos_yahoo_fictor_v11_20261004/gerar_pedido.py` → `python -m marketdata extract …` → `consolidar.py` → `eventos_b3_fictor_v11_20261004/coletar_eventos.py` → `serie_b3_fictor_v11_20261004/construir.py` → `preparar_candidatos_fictor.py final`
