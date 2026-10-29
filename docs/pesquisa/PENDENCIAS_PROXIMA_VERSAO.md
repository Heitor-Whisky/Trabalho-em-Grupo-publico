# Pendências e decisões abertas

Lista vigente do que falta depois da v15.5, entregue em 28/10/2026 (painel da v15.1, formação v15.5 refeita com o código
corrigido). Cada item sai daqui quando é resolvido; o
registro do que foi feito fica nos commits e nos LEIA_ME das entregas. A entrega vigente é a
[v15.5](../../ENTREGA_FINAL/ATUAL/LEIA_ME.md).

## 0e. Feito no plano da v16, sem mudar valores (28/10/2026)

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

- **Fase 4, Rumo Logística:** universo, seleção e referência v16 (`data/research/round19`).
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

**Conferidos na Fase 1 da v16 (28/10/2026).** A evidência caso a caso está em
`data/audits/conferencias_v16_20261028/` ([LEIA_ME](../../data/audits/conferencias_v16_20261028/LEIA_ME.md) e
`classificacao_v16.csv`).

Fechados, sem pendência:
- ROA tardios (Profarma, BrasilAgro, Grupo Mateus): recuperados pela versão 1 do RAD.
- Reapresentações sem ponte: 6 casos ok e 10 ausências justificadas.
- Betas curtos AMBV3, JPSA4, ALLL3 (2011) e IMCH3: ausências justificadas. IGTI3 e RAIL3: ok.
- Eletropar 2014-06: ausência justificada. O ITR veio datado de 30/03 por erro de preenchimento, e a companhia não tem linha na base.
- E06: CelgT (ausência justificada), Bemobi e Padtec no E05 (ok).
- Invariância do DFC fora dos 13 escopos: ok, 60 pares e nenhum divergente.
- Desempenho do motor: a trilha por referência já entrou. Integrar sem o arquivo longo e usar grupos de linhas maiores são
  otimizações opcionais, sem efeito nos valores.

Correções agendadas para a Fase 5, cada uma atrás de chave nova:
- Motor contábil:
  - invariância do DFC pelo escopo efetivo (4 escopos individuais herdados, 19 células);
  - método do DFC na rota dos trimestres aceitos (RJ Capital 03/2013);
  - janela substituída por documento de versão maior (JBS 2016-03-31, 2 células de capex);
  - comparativos do ITR 2026 da TIM na política de escopo, depois de ler o PDF.
  - Com elas, o comparador v16 × v15.1 passa a ter uma lista fechada de mudanças admitidas.
- Formação e base:
  - betas com antecessora de outra companhia (ABEV3, MEAL3, TIET; 19 linhas);
  - BrasilAgro em 03/2023: retirada (revisão da Fase 5). O ITR v2 reapresentou o comparativo, e a base do FY22 só ficou provada
    com a DFP v2 em 15/05/2023, então a data do motor está certa.

Decisões do pesquisador (28/10/2026, aprovadas como recomendado):
- crescimento pelo comparativo individual quando o consolidado vem zero e o acumulado corrente é igual nos dois escopos
  (TIM S.A. 2021 e Unicasa 06/2013, 4 linhas): entra na Fase 5, atrás de chave nova;
- giro da Padtec 2016-12 como NA (1 linha): entra na Fase 5;
- data do ITR da Eletropar: fica como está, pela regra de não deslocar datas.

**Abertos, com execução no plano da v16:**
- Rumo Logística (CVM 23450) como antecessora da Rumo S.A.: os insumos estão prontos (Fase 4, `data/audits/v16_20261028` e
  `data/audits/formacao_v16_20261028`); o piloto do PIT deu o GATE idêntico à v15.1 e a companhia passou pelo motor. Faltam a rodada
  completa e a entrega (Fase 5).
  - O trecho RUMO3 estava dentro da série RAIL3.B3 e não pertencia a nenhuma companhia.
  - Emenda RUMO3 → RAIL3: documentada em 28/10/2026, com o IPE da CVM baixado com autorização: relação de 1 para 1, RUMO3 até
    10/03/2017 e RAIL3 desde 13/03/2017 (`data/audits/formacao_v16_20261028/sucessao_rumo3_rail3.json`). Entra no beta da RAIL3 pela
    correção 5, como par Rumo S.A. ← Rumo Logística.
  - NEFIN conferido em 28/10/2026: o arquivo publicado é idêntico ao de 18/10/2026 (até 08/09/2026). A renovação fica para a Fase 6.
- Para a Fase 5:
  - os alertas de comparabilidade da Rumo Logística, pelo espelho do EVT023 da Cosan Logística sobre a formação v16;
  - a amostra `sem_novas_v16` na estimação;
  - `new_flag = new_v16` no release-panel;
  - a marca `new_v16` na base.
- Formação reproduzível byte a byte (opcional, antes da rodada da Fase 5). As regressões da formação variam no último dígito entre
  rodadas: até 1e-12, com o mesmo código, por causa da ordem de soma. Fixar a ordem permitiria selar a formação pelo sha256. A
  medição está em `data/audits/higiene_formacao_v16_20261028/`.

**Dependem de calendário:**
- Fatores do NEFIN para as janelas com saída depois de 08/09/2026: renovar a safra quando o NEFIN publicar.
- ITR do 3T26 (novembro de 2026): a formação de 30/09/2026 só tem retorno completo em janeiro de 2027.
