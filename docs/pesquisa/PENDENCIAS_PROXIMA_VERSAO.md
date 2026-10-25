# Pendências e decisões abertas

Lista vigente do que falta depois da v15, entregue em 25/10/2026 no lugar da v14.1. Cada item sai daqui quando é resolvido; o
registro do que foi feito fica nos commits e nos LEIA_ME das entregas. A entrega vigente é a
[v15](../../ENTREGA_FINAL/ATUAL/LEIA_ME.md).

## 1. Feito na v15

- **Cadeia da v15, etapas 1 a 12 do plano:** coleta e montagem das versões originais do RAD, passo `anexos`, piloto, rodadas PIT,
  reapresentada e ICPC 09, cópia conferida, comparador v15 × v14.1, release-panel, formação v15, base v15 sem o cenário dos
  critérios anteriores, estimação, Excel e documentação (commits fb96cc4 e f3c14fe). O LEIA_ME da v15 ficou na base
  ([LEIA_ME_BASE_DIDATICA_V15.md](../../data/exports/mestrado_didatico_v15_20261025/LEIA_ME_BASE_DIDATICA_V15.md)) e nos scripts
  ([didatico_v15_20261025](../../data/audits/didatico_v15_20261025/LEIA_ME.md)); `data/audits/v15_20261024` não tem LEIA_ME próprio.
- **C1, C2 e C3:** versões originais dos documentos reapresentados no PIT (283 versões com escala trocada ficam fora), curadoria
  documental (PL da Viver, da CBA e da CESP; escala da Sergen; comparativos da Sabesp e da CSU; capitalização da Azul, com a marca
  `capitalizacao_quantidade_documental`) e 34 eventos de provento documentados na série B3 (entre eles os da FRAS4 e da BRST3).
- **Regras A e B:** as regras mal aplicadas (A) foram corrigidas, e as regras B1, B2, B4, B6, B7, B8 e B11 foram adotadas por decisão
  do pesquisador (ver o LEIA_ME da base).
- **Recontagem das lacunas** nas três camadas da auditoria ([recontar_lacunas_v15.py](../../data/audits/didatico_v15_20261025/recontar_lacunas_v15.py),
  seção "Recontagem" do LEIA_ME da base): formações intermediárias excluídas 1.190 → 879, todas em D menos as 25 de escopo misto (B3).
  A recontagem achou que a checagem de datas da preparação e o portão de qualidade rejeitavam a saída recuada pela B2 (89 janelas);
  corrigido, com as marcas `entry_roll_sessions` e `exit_roll_sessions` na base.
- **Cenário dos critérios anteriores e seletor de amostra da interface:** retirados. A amostra principal do trabalho é a base v15; a
  v14.1 e o cenário conjunto ficam preservados ([histórico](../../ENTREGA_FINAL/HISTORICO/LEIA_ME.md)).

## 2. Cadeia e curadoria que continuam

- **B3, equivalência de escopo misto, e TIM 1T24:** o escopo misto ainda bloqueia sem testar se os valores dos dois escopos são
  iguais. Falta o catálogo de equivalência (teste pela receita e pelo acumulado no ano do documento corrente). Não foi implementada
  na v15; dependia das partições PIT da rodada completa, agora disponíveis. O FCO TTM da TIM de 31/03/2024 (ITR 136514) entra com
  essa regra.
- **Casos documentados de `data/audits/v15_20261024/c2/casos_pendentes.json`:** TIM 1T24 (aguarda a regra B3), Locamerica 2015 e
  CELGPAR 2022 (ausências justificadas) e Americanas 3T21 (total do FCO ausente do formulário; ausência justificada, com a opção de
  código registrada). O LEIA_ME da base lista também o PL ambíguo da Viver e da CBA como ausência justificada.
- **Marcas por linha das regras B1–B11 na base:** a rolagem das pontas (B2) tem marca na base; as demais regras ficam nas trilhas
  do painel e não viram marca na base.
- **Área de espera da limpeza de 24/10/2026** (`C:\motor_execucoes\limpeza_20261024`): esvaziar o grupo C (intermediários de
  pesquisa) agora que a cadeia da v15 rodou. Precisa da confirmação do pesquisador.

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
  Locação, Armac, Padtec, Alupar, Unipar, Telefônica, RJ Capital, Oi e Americanas. Parte depende do RAD e parte da regra B3 de escopo misto (seção 2).
- Beta com menos de 24 meses por antecessoras não emendadas (AMBV3, IMCH3, JPSA, ALLL3): a v15 liga o beta pela seleção anterior
  da companhia e pelas sucessões datadas; conferir quais continuam curtos.
- Limite registrado do motor: na regra da mesma referência, um documento posterior com versão maior que a do documento fixado não
  passa pela conferência de janela substituída. Com as versões do RAD no PIT, conferir se o caso passa a ocorrer.

**Abertos, sem tratamento na v15:**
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
  guardada para a próxima formação nova, que é a v15 (a conferir).
- Teste da leitura de `inputs.signal_reference_series` pela formação: exige uma formação sintética com fatores e capitalização
  (a conferir).
- Envio ao GitHub: os commits desde a v13 são locais; o envio precisa de autorização do pesquisador.

**Dependem de calendário:**
- Fatores do NEFIN para as janelas com saída depois de 08/09/2026: renovar a safra quando o NEFIN publicar.
- ITR do 3T26 (novembro de 2026): a formação de 30/09/2026 só tem retorno completo em janeiro de 2027.
