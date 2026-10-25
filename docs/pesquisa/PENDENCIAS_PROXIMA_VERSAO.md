# Pendências e decisões abertas

Lista vigente do que falta para fechar a v15, que substitui a v14.1. Cada item sai daqui quando é resolvido; o registro do que
foi feito fica nos commits e nos LEIA_ME das entregas. A entrega vigente, até a validação da v15, é a
[v14.1](../../ENTREGA_FINAL/ATUAL/LEIA_ME.md).

## 1. Cadeia da v15 que falta rodar

Em ordem. As rodadas pesadas ficam fora do OneDrive (`C:\motor_execucoes`), com `REGEN_WORKERS=2`, no Python do P314
(`C:/Users/hcarr/anaconda3/envs/P314/python.exe`) e com `MKL_THREADING_LAYER=sequential` e `PYTHONUTF8=1`.

1. Terminar a coleta das versões originais do RAD (`data/research/rad_versoes_20261024/coletar.py`). A coleta retoma sozinha e
   para depois de 15 falhas seguidas; basta rodar de novo, que ela tenta outra vez as que falharam.
2. `data/research/rad_versoes_20261024/montar_versoes.py --registro`, com uma cópia do registro da coleta (a coleta em andamento
   regrava o dela).
3. `data/audits/v15_20261024/preparar_v15.py anexos`, que exige a conferência 100% idêntica da montagem do RAD.
4. Piloto (`data/audits/v15_20261024/configs/run_pit_piloto_v15.json`).
5. `data/audits/v15_20261024/rodar_v15.sh` (PIT, reapresentado e ICPC 09).
6. `data/audits/v15_20261024/copiar_para_o_projeto.py`.
7. `data/audits/v15_20261024/comparar_v15_v14_1.py pit icpc09`. O comparador lê as saídas reintegradas, porque os trimestres
   aceitos entram na reintegração.
8. `data/audits/v15_20261024/painel/gerar_config_release_v15.py`. A configuração já descarta, das orientações herdadas da v14.1,
   as entradas de histórico de versões (`guide.drop_subject_prefixes`).
9. `release-panel`.
10. Formação v15 (`data/audits/formacao_v15_20261024/preparar_formacao_v15.py` e `data/audits/formacao_v15_20261024/formacao_v15.json`).
11. Base v15, clonando os scripts de `data/audits/didatico_v14_1_20261019`, sem o cenário dos critérios anteriores.
12. Estimação, Excel e documentação, com o LEIA_ME da v15 em `data/audits/v15_20261024`.
13. Recontagem das lacunas pela taxonomia A/B/C/D: A, regra mal aplicada (corrigir); B, regra rígida por escolha (decisão do
    pesquisador); C, recuperação de dados (RAD, curadoria, proventos); D, ausência justificada com causa registrada. A meta é que
    toda lacuna restante fique em D. A tabela antes e depois por causa é a conferência dos itens marcados "a conferir na recontagem"
    abaixo.

## 2. Curadoria que continua

- **B3, equivalência de escopo misto:** o escopo misto ainda bloqueia sem testar se os valores dos dois escopos são iguais. Falta
  o catálogo de equivalência (teste pela receita e pelo acumulado no ano do documento corrente), que depende das partições PIT da
  rodada completa.
- **C2, curadoria documental: feita em 24/10/2026** (`data/audits/v15_20261024/c2`, com o LEIA_ME da pasta). Entram no passo
  `anexos`: PL da Viver (ITR 3T21), da CBA (ITR 3T22) e da CESP (ITR 2T22); escala dos três ITR de 2012 da Sergen; comparativos
  consolidados zerados da Sabesp e da CSU (política de escopo v15). Fora do motor contábil: capitalização da Azul em 2018-03 e
  2026-03 (`data/research/ff3_capitalizacao_v15_20261024`, já ligada na formação v15; a marca nova está em `marcas_pendentes_v15.md`
  da pasta, para a etapa da base) e os eventos da FRAS4 (2011-12 e 2013-04) e da BRST3 (2025-01) na série B3 v15. Ficam em
  `c2/casos_pendentes.json`: TIM 1T24 (entra com a regra B3), Locamerica 2015 e CELGPAR 2022 (ausências justificadas) e
  Americanas 3T21 (total do FCO ausente do formulário; ausência justificada, com a opção de código registrada).

## 3. Decisões abertas do pesquisador

- **B5, rota acumulada do documento corrente** (`route_disagreement_action`): fica desligada. O pesquisador aprovou uma variante
  restrita (só preencher lacunas e só com o comparativo do ano anterior igual ao publicado), com a condição de os valores baterem
  com o reapresentado. No piloto, todas as 151 células passam na guarda, e mesmo assim a rota bate com o reapresentado em 8 de 81
  (a v14.1 em 55): o acumulado do ano do ITR corrente não fecha com a soma dos trimestres já publicados. Evidência em
  `data/audits/v15_20261024/piloto/b5_guarda_comparativo.json`. As lacunas dessas células ficam como ausência justificada.
- **Cenário dos critérios anteriores e seletor de amostra da interface:** saem depois da validação da v15. Já está aprovado e é
  uma etapa, não uma decisão em aberto; com isso, a amostra principal do trabalho passa a ser a base v15.

## 4. Itens antigos ainda abertos

**Esperados da v15, a conferir na recontagem (etapa 13):**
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
