# O que foi feito até a v17 (registro)

Seções retiradas de [PENDENCIAS_PROXIMA_VERSAO.md](PENDENCIAS_PROXIMA_VERSAO.md) na reorganização de 12/12/2026, sem edição. Os links para pastas que saíram do master valem na tag `arquivo-pre-reorganizacao`.

## 0h. Feito na v16.2 (30/10/2026)

- **Decisão do pesquisador (30/10/2026):** das 9 entradas antigas restritas à DRE que a v16.1 não estendeu, as 7 cujo ano comparativo
  só tem documentos individuais passam a cobrir os fluxos (Raia 2, Locamerica 3, Bemobi e Boa Safra), e o ITR 1T16 da Raia ganha uma
  entrada nova. Critério e evidência em `versionado/audits/v16_2_20261030`.
- **Revisão fechada para as outras 2:** TIM DFP 2022 (os ITR de 2021 publicam os dois escopos e as subcontas do DFC diferem; o 4T21
  não é conferível) e Sendas DFP 2019 (sem documento de 2018 no acervo). O NA fica como ausência justificada.
- **Rodada contábil inteira refeita.** Contra a v16.1, 98 células do PIT (71 de NA para valor e 27 de arredondamento na Raia) e 74 do
  reapresentado mudam, em 4 companhias, todas com a causa `escopo_estendido_v16_2`; nenhuma observação entra ou sai.
- **Base:** as mesmas 11.762 linhas. Raia Drogasil 2016-06 e 2016-12 voltam ao ampliado (11.500) e ao mercado (9.510).
- **Aba Como usar do Excel do painel:** 5 orientações antigas atualizadas (`versionado/audits/v16_2_20261030/painel/corrigir_orientacoes_v16_2.py`).
  As próximas entregas herdam o texto corrigido; as preservadas ficam como estão.
- **Do plano v16, fica só a Fase 6** (calendário, §4).

## 0g. Feito na v16.1 (29/10/2026)

- **Decisão do pesquisador (29/10/2026):** o bloco mecânico dos comparativos zerados fica, e as 12 entradas antigas de equivalência
  individual restritas à DRE que seguem o critério da decisão 1 (primeira consolidação, acumulado corrente igual nos dois escopos) são
  estendidas aos fluxos (DFC, DVA, DRA) das mesmas janelas. Os saldos continuam com a correção 7.
- **Rodada contábil inteira refeita** com a política de escopo v16.1 (`data/audits/v16_1_20261029`). Contra a v16, 100 células do PIT
  e 192 do reapresentado passam de NA para valor, em 7 companhias, todas com a causa `escopo_estendido_v16_1`; nenhuma observação
  entra ou sai.
- **Base:** as mesmas 11.762 linhas. Sabesp 2024-06 e 2024-09 e TIM 2023-06 voltam ao ampliado (11.498) e ao mercado (9.508).
- **Errata da v16:** o texto de `beta_capm` no dicionário citava a Méliuz entre as sucessoras da correção 5; é a IMC. Corrigido na v16.1.
- **Do plano v16, fica só a Fase 6** (calendário, §4).

## 0f. Feito na v16 (Fase 5, 29/10/2026)

- **Rodada contábil inteira refeita**, com:
  - a Rumo Logística;
  - as correções 1, 3, 4 e 7 do motor;
  - a decisão 1 (crescimento pelo comparativo individual: TIM S.A. 2021 e Unicasa 2T13).

  Comparador v16 × v15.1: nenhuma célula sem causa. O PIT tem 1.348 células alteradas, de 31 companhias, e o reapresentado, 1.950, de 29.
- **Achado dos comparativos zerados da primeira consolidação:** 85 documentos de 29 companhias. Entram no catálogo v7 em dois blocos:
  - conferido no PDF: 1.575 regras;
  - mecânico: 12.683 regras.

  A política de escopo v16 tem 17 entradas novas, das quais 11 mecânicas.
- **Formação e base:**
  - **Correção 5:** betas com antecessora de outra companhia, em 59 linhas da base (Ambev, IMC, AES Tietê e Rumo S.A.). Ambev e IMC entram no mercado.
  - **Correções de valor:** Padtec 2016-12 e RJ Capital 2013-03 ficam NA.
- **Base v16:** 11.762 linhas e 352 companhias.
  - Entram as 4 linhas da Rumo e saem 4 linhas do bloco mecânico: Raia Drogasil 2012 (×3) e Mater Dei 2022-06.
  - Ampliado: 11.495 linhas. Mercado: 9.505.
- **Estimação pelo módulo:** com o bootstrap selvagem também nos efeitos fixos. A especificação principal é a da v15.5: 8 de 38 coeficientes em painel significativos com o t duplo.
- **Planilha e cadeia:**
  - planilha v16;
  - Excel do painel v16;
  - cadeia de 26 passos (`versionado/audits/didatico_v16_20261028/cadeia_v16.json`);
  - selo.
- **Gerador da planilha:** o fim do NEFIN voltou a ser lido do dicionário. Na planilha v15.5, preservada, a aba Resultados mostra "None" no lugar de 08/09/2026, e a aba Limitações diz "Fim do NEFIN não encontrado".

## 0e. Feito no plano da v16 antes da rodada, sem mudar valores (28/10/2026)

- **Fase 1:** conferências antigas classificadas (ver §4).
- **Fase 2, higiene da formação:**
  - símbolo B3 num só lugar;
  - uma só contagem de antecessora;
  - erro explícito para símbolo em dois arquivos de `signal_reference_series`;
  - teste de ponta a ponta da leitura pela formação.
  - Trava: a formação e a base v15.5 refeitas saem iguais, dentro de 1e-12 nas regressões, com o código anterior como controle
    (`data/audits/higiene_formacao_v16_20261028/`).
- **Fase 3, estimação como módulo:** `marketdata/estimation` com `python -m marketdata estimate <config>`, no lugar da cadeia de 14
  scripts.
  - Configuração da v15.5 em `examples/estimate_v15_5.json`.
  - Os scripts e os testes deles ficam como registro.
  - Para a Fase 5:
    - `compare_tables` admite linhas novas, mas recusa toda célula mudada. A comparação v16 × v15.5 precisa de um modo que
      classifique as mudanças por causa: especificações cujo n mudou pelas linhas da Rumo ou pelas correções da Fase 1.
    - O gerador da planilha v16 lê `bootstrap_selvagem.csv` pelo nome das colunas, que agora inclui `modelo`, e o resumo
      `analises.json`, que substitui `analises_v15_5.json`.
  - Bootstrap selvagem por data também nos efeitos fixos.
  - Trava: o módulo reproduz a estimação v15.5 (17 saídas, 1e-9 relativo ou 1e-12 absoluto), em
    `data/audits/estimacao_modulo_v16_20261028/`.

- **Fase 4, Rumo Logística:** universo, seleção e referência v16 (`versionado/research/round19`).
  - Insumos da rodada contábil, com as conferências do método e da projeção no GATE.
  - Piloto do PIT idêntico à v15.1 no GATE: 27.900 células.
  - Candidato, série e volumes da RUMO3 para a formação.
  - Regra e espelho dos alertas de comparabilidade.

## 0d. Feito na v15.5 (revisão geral do projeto de 28/10/2026)

- **Correções de dados:**
  - beta das sucessões com o sucessor já listado (ELPL3, PCAR3; 28 linhas): o mês da sucessão contava duas vezes;
  - crescimento da receita de período irregular fora dos conjuntos (6 linhas);
  - variantes de limiar com a escala da capitalização v15.3;
  - coluna bruta do Gretl com disponibilidade posterior (1 célula);
  - textos do dicionário e colinearidade por conjunto.
- **Decisões adotadas:** período principal desde 2012; t agrupado por companhia e data com p pela t de Student; primeiro
  divulgado. A tabela principal e as análises (magnitudes, wild bootstrap, Driscoll-Kraay, Clark-West, IC, quintis) estão em
  `data/audits/estimacao_v15_5_20261028/analises_v15_5`.
- **Projeto:**
  - portão com disponibilidade, meses do beta, limites da winsorização e liquidez flexível;
  - hash da configuração com LF e fins de trimestre numa função;
  - configuração achatada, ponto de entrada único e gerador da planilha próprio;
  - insumos da base no git e previsões fora dele;
  - teste dos links no CI e 37 testes novos;
  - relatórios das auditorias no git.

## 0c. Feito na v15.4 (resposta à validação independente da v15.3, de 27/10/2026)

- **Versão do documento da observação:** a descrição absoluta (sempre a versão mais recente) foi corrigida no dicionário, nos LEIA_ME,
  no guia de uso, no guia do método e na planilha. Em 4 linhas da base (Tecnosolo, Blue Tech, Marisa e Grupo Toky) a referência se
  repete de uma formação anterior e fica a versão da primeira formação, pela convenção do primeiro divulgado; todas já tinham a marca
  `revisao_conhecida_nao_usada`. Duas são reapresentações (escolha metodológica) e duas não mudam as regressoras; nenhuma é erro
  comprovado ([lista](../../versionado/audits/didatico_v15_4_20261028/documento_observacao_versao_anterior_v15_4.csv)). Dados iguais aos da v15.3.
- **Propostas metodológicas ao pesquisador, não aplicadas:** (1) período principal desde 2012; (2) t agrupado por companhia e data
  como principal; (3) manter a convenção do primeiro divulgado (a alternativa exigiria mudar a regra das observações e refazer a rodada).

## 0b. Feito na v15.3 (resposta à auditoria da base v15.2, de 27/10/2026)

- **Escala do valor de mercado:** 8 linhas de 6 companhias com o valor de mercado cerca de 1000 vezes abaixo (ou 100 vezes acima)
  corrigidas na [capitalização v15.3](../../versionado/research/ff3_capitalizacao_v15_3_20261027/LEIA_ME.md) (127 meses de 11 companhias);
  mudam também o `bm_winsor` e o `bm_winsor_w25` das 5 datas afetadas. Checagem nova `escala_valor_mercado` no portão de qualidade.
- **Inferência:** t agrupado por data e por companhia e data (Cameron, Gelbach e Miller) no MQO com efeito de data e nos efeitos fixos;
  o t por companhia de antes não muda. Com o agrupamento duplo, 227 dos 861 coeficientes significativos a 5% deixam de ser.
- **Decisão proposta ao pesquisador:** relatar o t duplo como principal, mantendo o t por companhia para comparar com as versões
  anteriores. Continuam abertas as duas da v15.2 (período desde 2012; convenção do primeiro divulgado).

## 0a. Feito na v15.2 (resposta à auditoria independente da v15.1)

- **Revisões contábeis:** convenção do primeiro divulgado descrita e medida; os 226 pares da auditoria classificados (todos escolha
  metodológica); marca `revisao_conhecida_nao_usada` (347 linhas) e cenário `sem_revisao_conhecida_nao_usada`.
- **Gretl:** calendário civil preservado (2011T4 vazio), conferido no Gretl.
- **Período e cobertura:** período desde 2012 recomendado, com o impacto medido; companhias com poucas observações classificadas.
- **Decisões propostas ao pesquisador:** adotar o período desde 2012 como principal; manter (recomendado) ou trocar a convenção do
  primeiro divulgado pela última versão disponível em cada formação (exigiria mudar a regra dos trimestres aceitos e refazer a rodada).

## 0. Feito na v15.1 (resposta à auditoria independente da v15)

- **Versões contábeis:** saem 2.824 versões substituídas antes da primeira formação e 1 com erro evidenciado no próprio documento
  ([version_selection.py](../../marketdata/sources/cvm/version_selection.py)). Iochpe-Maxion e Coelce iguais aos contrafactuais da
  auditoria; as 116 formações da triagem classificadas ([triagem_116_v15_1.csv](../../data/audits/v15_1_20261026/triagem_116_v15_1.csv)).
- **Corte estrito dos sinais de mercado:** `known_at_rolled_exit` desligado; as 773 células das 128 observações iguais ao corte
  estrito da auditoria, sem exclusão de linha.
- **Rastreabilidade, manifesto, colunas novas e cobertura:** conferidos e descritos no
  [LEIA_ME da base v15.1](../../data/exports/mestrado_didatico_v15_1_20261026/LEIA_ME_BASE_DIDATICA_V15_1.md).
- A auditoria independente da v15.1 foi feita em 26/10/2026; a v15.2 responde a ela.

## 1. Feito na v15

- **Cadeia da v15, etapas 1 a 12 do plano:** coleta e montagem das versões originais do RAD, passo `anexos`, piloto, rodadas PIT,
  reapresentada e ICPC 09, cópia conferida, comparador v15 × v14.1, release-panel, formação v15, base v15 sem o cenário dos
  critérios anteriores, estimação, Excel e documentação (commits fb96cc4 e f3c14fe). O LEIA_ME da v15 ficou na base
  ([LEIA_ME_BASE_DIDATICA_V15.md](../../data/exports/mestrado_didatico_v15_20261025/LEIA_ME_BASE_DIDATICA_V15.md)) e nos scripts
  ([didatico_v15_20261025](../../data/audits/didatico_v15_20261025/LEIA_ME.md)); `versionado/audits/v15_20261024` não tem LEIA_ME próprio.
- **C1, C2 e C3:** versões originais dos documentos reapresentados no PIT (283 versões com escala trocada ficam fora), curadoria
  documental (PL da Viver, da CBA e da CESP; escala da Sergen; comparativos da Sabesp e da CSU; capitalização da Azul, com a marca
  `capitalizacao_quantidade_documental`) e 34 eventos de provento documentados na série B3 (entre eles os da FRAS4 e da BRST3).
- **Regras A e B:** as regras mal aplicadas (A) foram corrigidas, e as regras B1, B2, B3, B4, B6, B7, B8 e B11 foram adotadas por decisão
  do pesquisador (ver o LEIA_ME da base).
- **Recontagem das lacunas** nas três camadas da auditoria ([recontar_lacunas_v15.py](../../data/audits/didatico_v15_20261025/recontar_lacunas_v15.py),
  seção "Recontagem" do LEIA_ME da base): formações intermediárias excluídas 1.190 → 859, todas ausência justificada (D).
  A recontagem achou que a checagem de datas da preparação e o portão de qualidade rejeitavam a saída recuada pela B2 (89 janelas);
  corrigido, com as marcas `entry_roll_sessions` e `exit_roll_sessions` na base.
- **B3, equivalência de escopo misto, e TIM 1T24** (25/10/2026): catálogo gerado por
  [equivalencia_escopo_b3.py](../../data/audits/didatico_v15_20261025/equivalencia_escopo_b3.py) com os documentos conhecidos no corte
  (275 das 494 somas mistas do PIT), lido pela preparação da base; 24 formações voltam, com a marca `escopo_equivalente_b3` e o cenário
  `sem_escopo_equivalente_b3`. O FCO TTM da TIM de 31/03/2024 passa (trimestres consolidados iguais aos individuais). Achado à parte, sem
  tratamento: a TIM de 31/03/2026 usa um trimestre individual de documento que tem o consolidado (fica D).
- **Variantes de limiar da formação v15** (3 e 10 pp): faltavam (a estimação pulava a variante ausente); geradas por
  [gerar_variantes_v15.py](../../data/audits/formacao_v15_20261024/gerar_variantes_v15.py) e estimadas.
- **Limpeza de 25/10/2026:** a área de rodadas (28,7 GB) e o material da v14.1 que a v15 não lê (2,38 GB; conferida e apagada com a confirmação do
  pesquisador).
- **Cenário dos critérios anteriores e seletor de amostra da interface:** retirados. A amostra principal do trabalho é a base v15; a
  v14.1 e o cenário conjunto ficam preservados ([histórico](../../ENTREGA_FINAL/HISTORICO/LEIA_ME.md)).

