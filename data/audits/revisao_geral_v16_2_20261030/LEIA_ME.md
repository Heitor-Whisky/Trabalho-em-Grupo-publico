# Revisão geral da v16.2: base, programa, travas, políticas e decisões (30/10/2026)

Revisão **só de leitura**. Nenhum dado, código, política ou documento foi alterado. Os scripts desta pasta só leem; `agentes/` guarda os
scripts das quatro frentes de código. A pasta ainda não está versionada; entra com a versão que sair das escolhas do pesquisador.

## Conclusão

**A base não tem erro generalizado e não precisa de nova coleta.** Filtros, marcas de corte, look-ahead, retornos, momentum e inferência
resistiram à revisão. A auditoria independente de hoje
([RELATORIO_AUDITORIA_V16_2.md](../auditoria_independente_v16_2_20261030/RELATORIO_AUDITORIA_V16_2.md)) chega à mesma conclusão.

**Mas quatro leituras da tabela principal não deveriam ir para o texto como estão:**

1. O tamanho nos efeitos fixos (`ln_me`, `ln_assets`) é em grande parte mecânico.
2. O sinal negativo do book-to-market depende da forma funcional.
3. O FCO/ativo não é robusto.
4. Sem disciplina de múltiplos testes, 14 significativos caem para 9 (Benjamini-Hochberg) ou 4 (Holm).

Os resultados que sobrevivem são **ROA e momento**, e book-to-market com sinal positivo se a especificação mudar.

Também há erros reais e localizados: valor de mercado em 60 linhas, FCO TTM em pelo menos 6 linhas de varejo com reflexo no limite de
winsorização, e 5 sucessões entre emissores não cadastradas.

## Como ler a verificação

- **[R]** reproduzido nesta revisão com código próprio (`v1_`, `v2_`, `v3_`).
- **[D]** medido pelos scripts desta pasta.
- **[A]** medido pela frente de código; conferido por amostra ou leitura, não refeito por inteiro.
- **[AI]** vem da auditoria independente.

## 1. Resultados: mudam a leitura, não os dados

| Id | Achado | Evidência | Status |
|---|---|---|---|
| R1 | **`ln_me` e `ln_assets` nos efeitos fixos são mecânicos.** A média da empresa usa o futuro, e `ln_me` é a soma dos retornos passados (viés de Nickell/Stambaugh). | `ln_me`: −5,26 (t −7,05) vira −0,09 (t −0,17) com média só do passado. `ln_assets`: −3,10 vira +1,53. Placebo sem previsibilidade: −5,97 ± 0,39, contra −5,53 observado na especificação principal. | [R]; placebo [A] |
| R2 | **B/M em nível junto com `ln_me` e `ln_assets` gera sinal espúrio.** | Fama-MacBeth: −1,03 (t −2,21) vira +2,43 (t 1,68) com ln(B/M) e +1,27 (t 2,54) sem `ln_assets`. Afeta 3 dos 7 significativos do mercado. | [R] |
| R3 | **FCO/ativo não é robusto.** | Ampliado no MQO: t 2,02 (p 0,048) cai para 1,55 com retorno bruto (1,57 na reprodução), 1,97 sem as linhas suspeitas do achado D2. Sobe para 2,32 com macrossetor × data. | Bruto [R]; demais [A] |
| R4 | **Sem disciplina de múltiplos testes.** Tabela com 57 testes; grade com 5.268 coeficientes. | 14 significativos → 9 (BH) → 4 (Holm). Dos 4 de Holm, 3 são os mecânicos de R1. | [R] |
| R5 | **ROA do mercado sensível à população dos limites.** | Com limites refeitos dentro de `complete_mercado`: t 2,12 cai para 1,93 (1,95 na reprodução); o coeficiente do crescimento troca de sinal, sem significância. | [R] |
| R6 | **Long-short citado usa retorno winsorizado.** É a melhor de 18 células, sem custos. | t 3,40 no winsorizado; 2,54 no bruto. | [A] |
| R7 | **Alvo winsorizado entra no treino antes de os limites serem conhecidos.** | 44 observações, 12 cortes desde 2020; efeito numérico em 1 caso na variante 2,5/97,5 (Pettenati). Impacto pequeno. | [AI] |
| R8 | **Teste fora da amostra não é virgem.** As 26 datas desde 2020 foram vistas da v11 à v16.2, e `desde_2012` e `t_duplo` foram adotados com elas à vista. | Declarar no texto. | [A] |
| R9 | **R² fora da amostra mede sobretudo o mercado.** O IC é positivo (até 0,110) com R² negativo. | Oportunidade: R² transversal, com y e previsão centrados na data. | [A] |
| R10 | Magnitude dos efeitos fixos usa o desvio dentro da data: −5,33 pp contra cerca de −1,36 pp no desvio de dois sentidos. O LEIA_ME só cita o MQO, então o texto não está errado. | `analyses.py:211-215`. | [A] |

## 2. Dados: correções que mudam valores

| Id | Achado | Alcance | Status |
|---|---|---|---|
| D1 | **Valor de mercado errado.** A correção da v15.3 e o portão só enxergam erro de 10^k. Passam uma classe fora da soma e quantidades fora por 11×, 5× ou 3×. Schulz soma só a ON. Altona cai de 1,52 bi para 189 mi de um trimestre para o outro, com B/M de 0,11 para 0,89, sem marca. | 60 linhas (SHUL4 48), 56 no mercado. Muda `ln_me`, `bm` e limites. | Altona [R]; Schulz: valor da base [R], valor certo a conferir; demais [A] |
| D2 | **FCO TTM soma bases diferentes após reclassificação do DFC.** O 4T derivado absorve a reclassificação do ano inteiro, e os três TTM seguintes contam em dobro. Magazine Luiza vai a 65,4% do ativo e Casas Bahia a 65,5%, e esses valores fixam o limite de winsorização de 31/12/2025 em 56,3. O FCO não tem marca equivalente à do lucro. | 6 linhas conferidas; triagem de 66 acima de 5 pp do ativo (40 no mercado), não é lista de erros. | Valores [R]; mecanismo [A], conferido no arquivo da CVM |
| D3 | **5 sucessões entre emissores não cadastradas:** TIMS3←TIMP3, AESB3←TIET, SRNA3←OMGE3, AURE3←CESP3, SMLS3←SMLE3. Cada par exige prova de relação de troca. Smiles precisa respeitar a decisão da v11.3 sobre identidade de emissor. | 27 betas e 14 momentos nulos na base; 10 formações sem instrumento. | Nulos [R]; pares [A] |
| D4 | **Comparativo consolidado zerado ainda lido como zero real.** É o defeito da v16, fora do bloco mecânico. A janela zerada vence como linha válida. Armac 1T22: receita TTM de 585 mi; simulada, 533 mi. FCO TTM de −706 mi; simulado, −600 mi. | 184 linhas de 62 documentos em 22 companhias, 80 células centrais. Armac: 1 linha da base. O alcance total na base não foi medido. | Armac: valor do painel [R]; simulação [A] |
| D5 | **FCO nulo por escopo: 21 linhas da base** (Boa Safra, CCX, Sabesp, Locamerica, Altona, Mills, Méliuz, Petz, Smiles, Telebras, TIM, Três Tentos, Unipar). Em Locamerica, entradas nas janelas ÚLTIMO corretas recuperam `cfo_ttm` de 2T17, 3T17 e 1T18 (simulado). | Até 21 linhas de volta ao ampliado. Cada caso exige triagem; a recuperação não foi simulada nos outros 12. **Decisão pendente:** nos documentos só individuais da Locamerica (65995 e 64636) o consolidado não existia, sem modelo zerado; a categoria honesta pode ser `documented_consolidated_absence`, não equivalência, e o texto de `basis` para janela ÚLTIMO está em aberto. | 21 linhas [D]; simulação [A], convergente com [AI] |
| D6 | **Raia 2012 e Mater Dei.** O critério da v16.2 (ano comparativo só individual) não foi aplicado a elas: 5 linhas fora do básico e 2 fora do ampliado. Ver a decisão correspondente na seção 4. | 7 linhas. | [D] |
| D7 | **B/M usa PL total, com não controladores.** O ME só cobre a controladora. GOAU3 fica cerca de 3× acima. Exige levar a conta `2.03.09` ao painel. | Cerca de 15% das companhias; linhas não medidas. | [A] |
| D8 | **Retorno suspeito sem alerta.** GSHP3 2018-12-31: −54,1%, sem comparação B3 e sem alerta. O controle fica cego no mês do evento. | 304 janelas na base com barra de quebra; 29 com movimento forte. GSHP3 certo; outras a conferir. | GSHP3 [R] na base; mecanismo [A] |
| D9 | **Raia: perímetro sem alerta.** 5 formações de 2016-03 a 2017-03 sem marca, apesar da 4Bio. Inclui as 2 linhas que a v16.2 recuperou. | 5 linhas; sem mudança de valor. | [AI] |
| D10 | **5 falsos positivos de período irregular** (Azevedo, Gafisa, Cosan Logística, Schulz, Jalles): data de início digitada errada na DFP. | Até 5 linhas voltam a ter crescimento. | [A] |
| D11 | **Rio Paranapanema, DFP 2023:** ativo e PL consolidados zerados lidos como real, e a linha cai. Outros casos com ativo zero: 7 linhas no painel, a conferir. | 1 linha. | [R] |
| D12 | **4 entradas de equivalência em versão posterior à fixada:** 64774, 77086, 38137 e 99878. Só a Locamerica foi medida. | Até 4 documentos. | [A] |
| D13 | **Momento nulo penaliza as saídas da bolsa:** 2,1% das linhas Yahoo, 12,9% das B3. | Até 254 linhas; cenário, não correção. | [A] |
| D14 | **Escala declarada errada** em Springer 1T20 e IGB 2011: só no painel. | 0 linhas da base. | [R] |
| D15 | **Preço de classe fina faz o ME saltar** (HETA4, EMAE4). Decisão de método. | 35 linhas na base, 19 no mercado. | [A] |

## 3. Travas e portões

| Id | Fraqueza | Efeito hoje | Status |
|---|---|---|---|
| T1 | **`trava_v16_2.py` falha aberto.** `except SystemExit: pass` engole também a guarda da série B3, que para antes de gravar. Numa nova execução, o invólucro lê o `trava_v16_2.json` antigo e passa. O mesmo vale na v16.1. | Nenhum: a rodada foi limpa. | Leitura de código |
| T2 | **O `ok` recalculado deixa de comparar tipos** (`a.schema`). | Nenhum: esquema igual, conferido. | [D] |
| T3 | **`limites_por_data` e `historico_da_companhia` aceitam qualquer valor** nas datas ou companhias com causa. Falta recalcular o esperado. | 130 das 174 células; a auditoria independente recalculou os limites sem erro. | Leitura de código |
| T4 | **A causa `contabil` é por linha, não por célula, e não tem limite de magnitude.** | 18 linhas com causa; só 2 mudaram. | Leitura de código |
| T5 | **O comparador aceita valor→valor sem limite** se um dos documentos estiver na trilha. | 27 células, no máximo 2 mil. | [R] |
| T6 | **Cenários conferem nomes, não contagens.** | 5 contagens mudaram, todas pequenas. | [D] |
| T7 | **Portões só veem 10^k**, e `indicadores_recalculados` não recalcula dos componentes: D1 e D2 passam. `disponibilidade_regressoras` não cobre `ln_assets` e `ln_me`. | É por isso que D1 e D2 sobreviveram. | [A] |
| T8 | **Cenário some em silêncio** se a marca faltar (`grid.py:65`). | Nenhum: todas existem. | [A] |
| T9 | **Selo prova integridade, não texto.** A planilha saiu com data e contagem erradas, e nada acusou. | Corrigido hoje. | Vivido nesta entrega |
| T10 | Rótulos herdados: "v15_5" e "v16" significam v16.1 e v16.2 nos logs. | Confunde a leitura. | [D] |

## 4. Políticas e decisões anteriores

| Decisão | Situação na v16.2 | Parecer |
|---|---|---|
| Período desde 2012, `t_duplo`, Student | Reproduzidos pela auditoria; inferência correta | **Manter** |
| Convenção do primeiro divulgado | Vale, mas 1.503 linhas (13%) não têm a primeira versão, e há cenário | **Manter** e declarar |
| B/M NA com PL ≤ 0 | Sem violação | **Manter**; opção de dummy recupera 782 linhas |
| Preço abaixo de 1 mantido | Cenário existe | **Manter** |
| Winsorização 1/99 por data | 970 limites recalculados sem erro | **Manter**; falta variante dentro do conjunto |
| Razão de direitos econômicos (ON) | 88 linhas; cenário `sem_direitos_economicos` existe | **Manter** |
| Bloco mecânico dos zerados | Funciona, mas não cobre D4 | **Manter e generalizar** num detector |
| "Raia 2012 e Mater Dei não são recuperáveis" | Usa o critério antigo (acumulado igual), que a v16.2 abandonou. A Raia absorveu a Drogasil em 2011: o valor pode voltar, com alerta forte | **Reabrir**, com leitura do PDF |
| "Locamerica é outro mecanismo" (PENDENCIAS §4 e LEIA_ME da base) | **Impreciso, e o texto é meu.** O papel `YTD_prior` é do mesmo ano, e as entradas miraram janelas PENÚLTIMO; a auditoria independente aponta o `FY_prior` em 2T17 e 3T17. O LEIA_ME da base é selado | **Corrigir** o texto, com selo refeito |
| TIM e Sendas como ausência justificada | Evidência se mantém | **Manter** |
| Soma aceita que preenche TTM com rotas divergentes | 1.503 células; o código contradiz `accepted_quarters.py:4-5` e duas documentações; `route_disagreement_action` nunca roda | **Decidir** e alinhar a doc |
| B5 (PENDENCIAS §3) | Aberta desde a v15; ligada ao item acima | **Decidir junto** |
| Liquidez em dois níveis (v14) | Escolha de implementação nunca confirmada por você; cenário `liquidez_v13` existe (11.208 linhas) | **Confirmar** |
| Formação com 4 sucessões e `maturity_predecessors` com 3 | Sem efeito hoje: a maturação saiu da base | **Limpar** |
| Abertos das v11.x | Celesc (2013-09 e sucessão) não aparece em nenhum guia vigente; GPA 2020, Eletropaulo 2018-06, Smiles e direitos no preço mínimo só aparecem na planilha ou em pontos soltos | **Conferir** e registrar |
| `continuidade_sem_ponte` | Marca 75% da base; o cenário cai para 2.936 linhas | **Revisar** o papel da marca |
| Cenários mortos | `sem_mills`, `sem_escala_suspeita` e `sem_datas_alem_do_painel` não tiram nenhuma linha | **Retirar** ou justificar |

## 5. Programa

| Id | Achado | Esforço | Status |
|---|---|---|---|
| P1 | **Tarefas** oferece só `estimar*.py`, superado desde a v16; `estimate` não está lá. | Pequeno | Confirmado no código |
| P2 | **Resultados** abre em `completa`, com t por empresa, sem `t_duplo` nem a tabela principal. | Pequeno | Confirmado no código |
| P3 | **Exportação** entrega a amostra de 6 papéis sem aviso. | Pequeno | [A] |
| P4 | `rglob` trata `rejected/` e `history/` como fontes ativas. Latente: essas pastas não existem hoje. | Pequeno | [A] |
| P5 | `PAINEL_*_export/`: 5 pastas, 430 MB de lixo no OneDrive. | Pequeno | [A] |
| P6 | Nada impõe "uma rodada por vez" na interface; o vigia de memória mora numa pasta de auditoria antiga. | Médio | [A] |
| P7 | `research` sai com código 0 mesmo com partição falhada. | Pequeno | [A] |
| P8 | Mudança de layout da CVM pode passar em silêncio: sem `ESCALA_MOEDA`, assume UNIDADE. | Pequeno | [A] |
| P9 | Repositório: pack de 1,45 GB, `previsoes` com 637 MB, `.git` dentro do OneDrive. | Médio | [A] |
| P10 | **Maior ganho de tempo:** 22 dos 28 scripts da v16.2 repetem os da v16.1 (similaridade 0,84). Um comando `nova-versao` teria evitado o erro da planilha. | Grande | [A] |
| P11 | Documentação: `estimate`, `formation`, `release-panel` e outros ausentes dos guias; `GIT_VERSIONAMENTO.md` contradiz a prática. | Pequeno | [A] |
| P12 | CI: Python flutuante, sem cache, sem lint, roda em commit só de dados. `deliver` e `execute` sem teste. | Pequeno | [A] |
| P13 | `abrir_no_gretl.inp` termina com a amostra completa e cita 03/07/2026 como fim dos fatores. | Pequeno | [AI] |

## 6. Hipóteses descartadas

- **Janelas sobrepostas:** nenhuma; duração de 81 a 95 dias. O nome da métrica engana.
- **Escala na base:** só um salto grande de ativo, OGX em 2014, que é real.
- **ROA de ±2.000%:** companhias em colapso, tratadas pela winsorização.
- **Exclusões por variável:** 563 das 590 são de 2011.
- **Crescimento nulo fora do ampliado:** 191 dos 223 têm ano anterior zero (holdings sem receita).
- **`correcao_valor: 2` na trava:** Padtec e RJ Capital, constante.
- **Segurança:** sem zip-slip, `pickle`, `eval` ou segredos.
- **Inferência e look-ahead:** cluster duplo, Newey-West, Clark-West e datas corretos.
- **Yahoo × B3:** mediana 0 em 9.458 janelas.

## 7. Caminho recomendado

| Pacote | Conteúdo | O que exige | Recomendação |
|---|---|---|---|
| **1. Leitura dos resultados** | R1 a R8, P2, P13 | Só estimação e texto; sem rodada contábil | **Antes de escrever** |
| **2. Mercado e travas** | D1, D2 (marca e regra), D3, D8, D9, D10, T1 a T8 | Formação, base e estimação | **Recomendado** |
| **3. Contábil** | D4, D5, D6, D7, D11, D12 e a decisão da soma aceita | Rodada contábil (cerca de 2,5 h) e cadeia | Opcional; fecha a classe de erro |
| **4. Programa** | P1, P3 a P12 | Código, sem mudar dados | Em paralelo; P10 só se houver mais versões |

## Evidências

- `a1_ausencias.py`, `a2_candidatos.py` e `a3_detalhes.py`: causas de ausência e candidatos.
- `b1_travas_decisoes.py`, `b2_marcas.py` e `b3_escala_liquidez.py`: travas, marcas, escala e liquidez.
- `v1_reproducao.py`, `v2_mercado.py`, `v3_motor.py` e `v4_robustez.py`: reprodução independente. Em `v4_robustez.py`, o controle com a dependente winsorizada reproduz o `t_duplo` publicado (2,04 contra 2,02).
- `agentes/`: scripts das quatro frentes.

**Limites.** O erro padrão de `v1_reproducao.py` é simplificado (cluster só por companhia), então vale a mudança de sinal e escala, não o t exato. As contagens D2,
D4 e D8 são triagem. O valor certo de D1 e os pares de D3 exigem conferência documental. Não rodei simulações da recuperação fora da
Locamerica e da Armac. `fundamental_continuity.py` e o caminho DuckDB não foram revisados a fundo.
