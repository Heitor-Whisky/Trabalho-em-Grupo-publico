# Conferências E6, E7 e E8: provas de linha que ainda faltam (13/12/2026)

Resumo do pedido recebido no PC em 13/12/2026 (21:41Z), pelo recado do coordenador; não é o texto literal. O original fica em /mnt/project-files/fase_e_20261213/PEDIDO_E678.md.

Tarefas E6, E7 e E8 do plano (docs/pesquisa/PLANO_IMPLEMENTACAO_20261212.md). São provas de linha e nada muda regra. Cada linha termina com documento (prova ou desmentido) ou NA com causa. Nada grava em versionado/live: a nuvem leva as propostas ao registro por PR.

**Base e saída:**
- Base: master do público (be0ddb4 ou mais novo), worktree C:/motor_execucoes/wt_fase_e, atualizado.
- Saída no branch claude/fase-e-medicoes-20261213, em versionado/audits/fase_e_20261213/pc/parte_e7, parte_e8 e parte_e6, sem PR.
- Downloads (autorização geral do Heitor de 29/11/2026): pasta própria C:/motor_execucoes/provas_e678_20261213, python -I, nunca executar, só ler, sha256 de tudo.
- Conferência do motor só por python -m marketdata conferir, uma por vez, teto 4 GB.
- Ordem: E7, E8, E6.

**Critérios que já valem (não reabrir):**
- Regra A (11/12): a ação emitida conta desde a data do ato que a homologa. A ata de exercício de opções é o ato; o documento entregue depois prova.
- Erro provado:
  - depois = quantidade provada × preço da linha;
  - camadas conferencia_e6_20261213, conferencia_e7_20261213 e conferencia_e8_20261213, com documento, sha256 e data da prova (a data do último documento citado, regra de 13/12);
  - propor só diferenças >= 0,01%; as menores ficam listadas à parte.
- Trava da liquidez:
  - estatuto igual dos dois lados da janela não barra;
  - assembleia só de capital ou grupamento, com a ata mostrando o artigo das vantagens intacto, não barra;
  - o critério b2 aceita referência do mês anterior sem evento (ESPECI, FRE 17.3, B3).

## E7. Trava da liquidez (comece aqui)

1. Refazer a lista das linhas que a trava ainda segura sem prova no master atual (v15.3 e 2.24), como na P10 (versionado/audits/conferencia_20261209/pc/parte_p10/). Esperado: perto de 32 linhas, mais as 10 RNEW de 2016-17 (P12) e as 6 de 2010 pela COTAHIST de 2009 (005207, 012262, 006629).
2. Para as que pedem estatuto (cerca de 44), baixar do RAD o estatuto vigente antes e depois da janela e as atas de assembleia no meio, e aplicar as duas regras acima.
3. As 6 de 2010: ler a janela com a COTAHIST de 2009 (cotahist_20261208 no PC) e dizer se a classe tinha negócio em 9 de 11 meses.

**Saída:**
- classificacao_e7.csv: linha, critério, documento, sha256 e resultado (prova, desmente, ou sem prova com motivo);
- proposta_liquidez_conferida_e7.json, no formato das O3/O4;
- erro_provado_proposto_e7.csv, para as quantidades desmentidas;
- validação com os leitores do master;
- efeito na trava.

## E8. Saltos de preço com a mesma quantidade

**Casos** (PENDENCIAS_PROXIMA_VERSAO.md item 5, varredura de 11/12):
- 004693 2021-01;
- 003549 2017-02;
- 005983 2017-01;
- 019569 2025-06 e 2025-07;
- 024961 2025-10;
- MTIG4F com PN em 2015;
- 021440 2023-03;
- GOL de 2025-06 a 2025-10 (documento só de 02/03/2026).

**Para cada um, ler:**
- preço e quantidade da linha;
- COTAHIST do mês e dos meses vizinhos;
- eventos da B3 (ESPECI, proventos, grupamento ou desdobramento);
- FRE 17.3 e IPE do período.

**Causa:** evento não aplicado na quantidade (erro provado), preço de outra classe, mercado raso real, ou sem causa achada.

**Saída:** casos_e8.csv e LEIA_ME, mais erro_provado_proposto_e8.csv se houver quantidade desmentida.

## E6. Quantidade de ações, provas soltas

1. **32 linhas multiclasse do caso inverso** (Q2; privado, branch claude/project-thread-8p7x8w, data/audits/conferencia_20261209/pc/parte_q2, lotes 1 a 5: 007595, A&T 011975, Bombril 012190, J.B. Duarte 012319, 016861 e outras).
   - A ata já prova o ato. Ler na ata, ou no FRE 17.2, a classe das ações emitidas.
   - Propor depois = quantidade por classe com as emitidas × preço de cada classe.
   - Classe não dita no documento fica NA com causa.
2. **21 aumentos sem documento e 361 sem ata do ato** (mesma pasta, sem_prova_lote*.csv).
   - Procurar outros documentos com o ato: comunicado, aviso aos acionistas, FRE seguinte (17.2 com data), formulário de valores mobiliários, DMPL ou nota do capital do ITR seguinte.
   - Mesmo teste estrito da Q2: número exato das emitidas, data do ato, par antes e depois.
   - O que não fechar fica sem prova, com motivo.
3. **Units.** CTAX11 (a composição reprova por 2,4% a 2,5%), KROT11 (sem conferência pelos preços, 5 linhas na trava), RNEW11 (10 sem prova) e 6 units sem composição (item 18 do FRE em PDF no RAD; lista em parte_p10). Composição pelo estatuto ou FRE com data, e conferência pelos preços (conferir_units).
4. **Biomm 2016-12:** a linha conta ações antes da deliberação? Achar a data do ato e dizer se a linha de dezembro de 2016 está certa.
5. **Americel 2010-12:** o passo 4 da Q1 deixou NA. Confirmar se há documento que prove a quantidade e o preço carregado, ou se fica NA com causa.

**Saída:**
- linhas_e6.csv: linha, item, documento, sha256, data do ato e resultado;
- erro_provado_proposto_e6.csv e erro_provado_proposto_dezembro_e6.csv;
- composicao_units_e6.json, no formato de proposta_composicao_units_p10.json;
- validação com os leitores do master, sozinhas e somadas ao registro;
- LEIA_ME com contagens.

Ao terminar cada parte, suba o commit e avise com o hash e as contagens.

## Acréscimo E9 (recado do coordenador de 13/12/2026, 21:46Z; resumo, não literal)

Depois da E7 e da E8, antes da E6. Só leitura; saída em `versionado/audits/fase_e_20261213/pc/parte_e9`, no mesmo branch; conferência por `python -m marketdata conferir`.

- **E9a.** Toda célula com receita trimestral < 0 no master atual (com o PR 91) sobre a rodada5:
  - companhia, data e visão;
  - rota: ITR isolado, acumulado menos o anterior, trava do 1T ou soma;
  - documentos;
  - se um documento independente posterior confirma ou desmente, a 5%;
  - se a célula entra num TTM.
  Destaque para 025704 1T20. O objetivo é separar receita negativa real de artefato da rota. A M1 contou 63 no PIT e 86 no reapresentado.
- **E9b.** Células de equity_total e equity_owners com sinal diferente da conta 2.03 (2.07 no formato antigo) do documento lido; holdings no primeiro ano; Springer. A causa de cada uma.
- **E9c.** De 2020 em diante: linhas em que a composição do capital do ITR/DFP difere do capital social do balanço ou da DMPL por ações subscritas e não integralizadas, com a data de homologação. Importa só quando a homologação é posterior à linha.
- **E9d.** 003190, ITR 3T12 e DFP 2012: 6 células (mais uma de caixa) usam a versão posterior pela hipótese `operand_surviving_version_filed_after_cutoff`, com component_documents vazio. Rodar o motor só nessas observações e explicar por quê.
- Reportar o hash e as contagens.

## Acréscimo E1M (recado de 13/12/2026, 22:01Z)

Feito antes de retomar a E7, no branch `claude/project-thread-zh5vpt` (commits 3194c2c5 e a47b1b89). A Magnesita foi avaliada pela cotação de Londres e pela PTAX da libra, pela decisão C1 do Heitor: "Cotação de fora, se houver".
