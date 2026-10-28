# Pendências e decisões abertas

Lista vigente do que falta depois da v15.5, entregue em 28/10/2026 (painel da v15.1, formação v15.5 refeita com o código
corrigido). Cada item sai daqui quando é resolvido; o
registro do que foi feito fica nos commits e nos LEIA_ME das entregas. A entrega vigente é a
[v15.5](../../ENTREGA_FINAL/ATUAL/LEIA_ME.md).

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
  comprovado ([lista](../../data/audits/didatico_v15_4_20261028/documento_observacao_versao_anterior_v15_4.csv)). Dados iguais aos da v15.3.
- **Propostas metodológicas ao pesquisador, não aplicadas:** (1) período principal desde 2012; (2) t agrupado por companhia e data
  como principal; (3) manter a convenção do primeiro divulgado (a alternativa exigiria mudar a regra das observações e refazer a rodada).

## 0b. Feito na v15.3 (resposta à auditoria da base v15.2, de 27/10/2026)

- **Escala do valor de mercado:** 8 linhas de 6 companhias com o valor de mercado cerca de 1000 vezes abaixo (ou 100 vezes acima)
  corrigidas na [capitalização v15.3](../../data/research/ff3_capitalizacao_v15_3_20261027/LEIA_ME.md) (127 meses de 11 companhias);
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
  ([didatico_v15_20261025](../../data/audits/didatico_v15_20261025/LEIA_ME.md)); `data/audits/v15_20261024` não tem LEIA_ME próprio.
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

## 2. Cadeia e curadoria que continuam

- **Casos documentados de `data/audits/v15_20261024/c2/casos_pendentes.json`:** TIM 1T24 (resolvido pela B3), Locamerica 2015 e
  CELGPAR 2022 (ausências justificadas) e Americanas 3T21 (total do FCO ausente do formulário; ausência justificada, com a opção de
  código registrada). O LEIA_ME da base lista também o PL ambíguo da Viver e da CBA como ausência justificada.
- **Marcas por linha das regras B1–B11 na base:** a rolagem das pontas (B2) tem marca na base; as demais regras ficam nas trilhas
  do painel e não viram marca na base.

## 3. Decisões abertas do pesquisador

- **B5, rota acumulada do documento corrente** (`route_disagreement_action`): ficou desligada na v15 e volta a ser decisão do
  pesquisador. Ele aprovou uma variante restrita (só preencher lacunas e só com o comparativo do ano anterior igual ao publicado),
  com a condição de os valores baterem com o reapresentado. No piloto, todas as 151 células passam na guarda, e mesmo assim a rota
  bate com o reapresentado em 8 de 81 (a v14.1 em 55): o acumulado do ano do ITR corrente não fecha com a soma dos trimestres já
  publicados. Evidência em `data/audits/v15_20261024/piloto/b5_guarda_comparativo.json`. As lacunas dessas células ficam como
  ausência justificada.

## 4. Itens antigos ainda abertos

**Esperados da v15, a conferir caso a caso (a recontagem por causa está no LEIA_ME da base):**
- ROA tardios, Profarma 09/2023, BrasilAgro 12/2022 e 03/2023 e Grupo Mateus 12/2025: a primeira versão do documento só existia
  nos metadados da CVM; as versões originais do RAD devem recuperá-los.
- Reapresentação sem ponte, escopo misto ou total ausente: GPA 12/2020, Equatorial 2011-2013, Braskem, Dexxos e BHG 2011, TIM,
  Locação, Armac, Padtec, Alupar, Unipar, Telefônica, RJ Capital, Oi e Americanas. Parte depende do RAD e parte da regra B3 de escopo misto (feita; ver a recontagem).
- Beta com menos de 24 meses por antecessoras não emendadas (AMBV3, IMCH3, JPSA, ALLL3): a v15 liga o beta pela seleção anterior
  da companhia e pelas sucessões datadas; conferir quais continuam curtos.
- Limite registrado do motor: na regra da mesma referência, um documento posterior com versão maior que a do documento fixado não
  passa pela conferência de janela substituída. Com as versões do RAD no PIT, conferir se o caso passa a ocorrer.

**Abertos, sem tratamento na v15** (triagem de 28/10/2026: nenhum afeta a base vigente; seguem abertos):
- Invariância do DFC fora dos 13 escopos de companhia com totais divergentes entre métodos (a conferir).
- Referência ambígua da Eletropar 2014-06 (a conferir).
- Rumo Logística (CVM 23450) como antecessora da Rumo S.A.: exigiria pôr a companhia no painel contábil.
- E06 (CelgT, Bemobi, ITR 2026 da TIM, giro da Padtec) e Padtec no E05: o catálogo de regras documentais vigente
  (`data/audits/v15_20261024/documentary_control_rules_v6.json`) já tem regras da CelgT, da Bemobi e da Padtec; a conferir se
  fecham os quatro.
- Desempenho do motor: deduplicar a trilha de cálculo, integrar sem gravar o painel longo duas vezes e usar grupos de linhas
  maiores na consolidação (este é o A7 antigo, de desempenho; não confundir com o A7 do plano da v15, a DFP 2026, já feito). A
  conferir se alguma das três entrou desde a v12.
- Higiene de código da formação: um só ponto para o símbolo B3 (`ticker + ".B3"`), uma só lógica de antecessora
  (`predecessor_maturity` e `prior_eligible_formations`) e proteção contra símbolo repetido entre arquivos de referência. Estava
  guardada para a próxima formação nova. Conferido em 28/10/2026: o símbolo B3 é montado em 2 pontos e as duas lógicas de
  antecessora continuam em estimation_preparation.
- Teste da leitura de `inputs.signal_reference_series` pela formação: exige uma formação sintética com fatores e capitalização.
  Conferido em 28/10/2026: ainda sem teste.
- Estimação como módulo do pacote (`marketdata/estimation`, com testes), no lugar da cadeia de 10 scripts encadeados: fica para a
  próxima versão (consolidação leve feita na v15.5, por decisão do pesquisador).
- Wild cluster bootstrap dos efeitos fixos (exige refazer a dupla projeção a cada réplica); na v15.5 ficaram com Driscoll-Kraay.

**Dependem de calendário:**
- Fatores do NEFIN para as janelas com saída depois de 08/09/2026: renovar a safra quando o NEFIN publicar.
- ITR do 3T26 (novembro de 2026): a formação de 30/09/2026 só tem retorno completo em janeiro de 2027.
