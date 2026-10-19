# Base v13 (19/10/2026)

A base v13 é a [base v12.4](../mestrado_didatico_v12_4_20261018/LEIA_ME_BASE_DIDATICA_V12_4.md) sobre o **painel contábil v13**. A revisão de 18/10/2026 partiu do relatório de ausências e do catálogo de pendências da v12.3 e corrigiu perdas evitáveis de FCO, lucro, ROA e crescimento por uma nova rodada contábil.
- Configuração: [prepare_didactic_panel_v13.json](../../../examples/prepare_didactic_panel_v13.json), que herda da v12.4.
- Painel contábil v13: [LEIA_ME](../../audits/v13_20261018/LEIA_ME.md).
- Formação: [v13](../../audits/formacao_v13_20261018/LEIA_ME.md).
- As versões v12.3 e v12.4 ficam preservadas.

As regras de seleção não mudam:
- lucro obrigatório;
- financeiras excluídas;
- companhias em recuperação judicial incluídas;
- histórico mínimo, liquidez e disponibilidade temporal vigentes;
- nenhuma ausência preenchida com zero.

## Quantidades

| Amostra | v12.3 | v12.4 | v13 | v13 − v12.3 |
|---|---:|---:|---:|---:|
| Modelo básico (linhas) | 9.317 | 9.361 | **9.368** | +51 |
| Modelo básico (companhias) | 320 | 320 | **320** | 0 |
| Modelo ampliado, amostra comum (linhas) | 9.132 | 9.176 | **9.197** | +65 |
| Modelo ampliado (companhias) | 316 | 316 | **316** | 0 |
| Conjunto mercado (linhas) | 8.005 | 8.090 | **8.121** | +116 |
| Conjunto mercado (companhias) | 301 | 301 | **302** | +1 |

**De v12.3 para v12.4** (retornos e mercado, ver o [LEIA_ME da v12.4](../mestrado_didatico_v12_4_20261018/LEIA_ME_BASE_DIDATICA_V12_4.md)): +44 linhas por pontas comprovadas na B3 (PDG 38, Viver 3, FICA 2, Inepar 1).

**De v12.4 para v13:** +7 linhas na base, +21 no ampliado e +31 no conjunto mercado (34 entram, 3 saem). Nenhuma linha sai da base nem do ampliado.

A [trava](../../audits/didatico_v13_20261018/trava_v13.json) aceita só mudanças com causa provada:
- nas linhas comuns, as colunas contábeis só mudam nas companhias com mudança documentada no painel v13;
- os sinais de mercado só mudam pelas barras comprovadas na B3;
- os limites de winsorização só mudam nas datas afetadas;
- cada linha nova tem a causa contábil ou de maturação ([mudancas_de_linhas_v13.csv](../../audits/didatico_v13_20261018/mudancas_de_linhas_v13.csv));
- cada mudança de conjunto tem a regressora, a causa e a data de disponibilidade conferida ([mudancas_de_conjunto_v13.csv](../../audits/didatico_v13_20261018/mudancas_de_conjunto_v13.csv)): nenhuma regressora recuperada fica disponível depois da formação.

## Justificativa de cada recuperação

### Correções necessárias (erros ou limitações de origem, com evidência)

| Caso | Formações recuperadas | Problema | Correção e evidência | Disponível em |
|---|---|---|---|---|
| Allpark: FCO | 9 no ampliado (06, 09 e 12/2022; 06, 09 e 12/2023; 06/2024; 06/2025; 06/2026) | O DFP anual usa o DFC pelo método direto e os ITRs, o indireto. O motor separava os totais por método, e o TTM ficava sem o anual | Totais do DFC (6.01, 6.02, 6.03 e 6.05) comparáveis entre os métodos (`method_invariant_cash_flow_totals`). Os valores conferem com a reconstrução da auditoria (ex.: 298.742 mil em 03/2022) | Data do componente mais recente, antes da formação |
| Auren: FCO | 3 no ampliado (06, 09 e 12/2023) | DFP consolidado pelo método direto | A mesma regra: −225.859 mil, 1.416.067 mil e 2.721.557 mil | idem |
| Camil: crescimento | 1 no ampliado (06/2025) | O comparativo do DFP 147180 traz o fim da janela em 28/02/2024, mas o exercício termina em 29/02/2024 (ano bissexto), como declara o anexo do DFP 136924 | Regra de data dos metadados v5 nas 52 linhas comparativas. Crescimento de 9,0073% | 2025-05-08 |
| Engie: FCO 12/2023 | 1 no ampliado | O comparativo de 2022 foi reapresentado pelo ITR 131790, e a política bloqueava | Waiver (abaixo). 3.337.493 + 3.353.315 − 2.329.387 = 4.361.421 mil | 2023-11-30 |
| Santos Brasil: lucro e ROA 12/2023 | 1 na base | Lucro de 2022 reapresentado e 9M22 revisto | Waiver: 429.450 + 279.298 − 293.929 = 414.819 mil | 2023-11-29 |
| BrasilAgro: lucro e ROA 06/2023 | 1 na base | No ITR 115809, o IR/CS consolidado vem com o sinal trocado (+126.403 mil) | Regras de controle v5: 3.08 = −126.403 mil e 3.09 = 3.11 = 488.989 mil, pelo comparativo republicado no ITR 126049. A atribuição trocada (controladores = 0) fica restrita. Lucro TTM de 56.939 mil | 2023-05-09 (evidência) e 2023-05-15 (resultado) |
| Fleury: ROA 12/2023 | 1 na base | Ativo total comparativo restringido por um controle congelado de código anterior | Controles v9 pelo código vigente (ativo = passivo total). Ativo médio de 9.158.523.500 | data do ITR |
| Vittia: ROA 12/2023 | 1 na base | O mesmo | Ativo médio de 939.842.000 | data do ITR |
| Jalles: lucro 03/2022 | Linha da formação v13 com lucro; entra na base a de 03/2023 (maturação) | As janelas anuais dos DFPs 106100 e 117098 começavam no dia do encerramento anterior | Regra de data: início em 1º de abril (99 linhas). Lucro TTM de 346.102 mil | data do DFP |
| PetroRecôncavo: lucro 09 e 12/2022 | Linhas com lucro, ainda sem histórico mínimo; entram na base as de 06 e 09/2023 (maturação) | 3.09 informado como zero (marcador) | Regras de controle v5: 3.09 = 3.07 + 3.08, pela identidade do mesmo documento. Lucros de 628.092 e 817.049 mil | data do ITR |

**Maturação:** as 3 linhas novas por maturação (Jalles 03/2023, PetroRecôncavo 06 e 09/2023) não tinham histórico mínimo na v12.4. As formações anteriores recuperadas acima passaram a ser elegíveis, e a contagem (`prior_eligible_formations`) passou ao mínimo. O critério de histórico é o mesmo.

### Escolhas metodológicas (decisões do pesquisador)

- **Waiver do operando reapresentado** (18/10/2026): um operando de período reapresentado não bloqueia o TTM quando todos os operandos usados são posteriores à reapresentação.
  - A regra vale para todo o painel e recupera Engie e Santos Brasil. No painel PIT inteiro, somadas todas as causas da v13, 6.176 células passam de NA a valor, todas com causa na trilha ([comparador](../../audits/v13_20261018/comparacao_v13_v12.json)).
  - No mesmo painel, 427 células passam de valor a NA, quase todas por efeito do waiver: com ele, passa a valer uma segunda rota, com todos os operandos na base reapresentada, que diverge da rota antes aceita, e o motor anula a célula, que é a regra vigente para rotas divergentes. No caso conferido da Santos Brasil (03/2023), a rota antes aceita misturava o anual reapresentado com os 9M originais. Nenhuma dessas células está nas regressoras das linhas da base.
  - Muda o valor do FCO sobre o ativo em 8 linhas comuns da base, porque a rota passa a usar só a base reapresentada. A diferença fica abaixo de 0,25 ponto percentual, salvo na Méliuz em 09/2023 (−18,36% → −17,13%). O lucro e o ROA das linhas comuns não mudam.
- **Invariância do DFC entre métodos:** a regra não se aplica a 13 escopos de companhia em que alguma janela foi publicada pelos dois métodos com totais diferentes em mais de 0,5%: Oi, Telemar, Automob, Auren Energia, Azevedo & Travassos, Energisa (individual) e outros ([tabela](../../audits/v13_20261018/dfc_metodos_divergentes.csv)). O piloto mostrou que, sem essa exclusão, o FCO da Oi em 2015 passava a somar trimestres do método direto com o anual do indireto.
- **Barras mensais comprovadas pela B3 no momento e no beta** (`signal_b3_trades`): é a mesma regra das pontas do retorno da v12.4.
  - 52 momentos e 56 betas da formação deixam de ser nulos, 47 dos momentos na PDG, cujo volume no Yahoo é zero em todo o histórico por causa dos grupamentos.
  - 3 momentos da Lupatech (12/2014 a 06/2015) passam a nulos, porque a janela passa a cobrir um evento corrigido com k desconhecido. São as 3 saídas do conjunto mercado.
- **Rótulos de liquidez por causa** (`diagnostic_labels` "v13"): `no_provider_price_series` (instrumento sem série de preços), `liquidity_history_incomplete` e `liquidity_below_threshold`, no lugar do rótulo único. As linhas excluídas são as mesmas.

## Estimação ([estimacao_v13_20261018](../../audits/estimacao_v13_20261018/estimar_v13.py))

**Básico e ampliado:** praticamente iguais aos da v12.4.
- ROA em Fama-MacBeth: t 2,54 no básico e 2,59 no ampliado (2,55 e 2,58 na v12.4).
- Tamanho com efeitos fixos de companhia e data: t −4,07 no básico.

**Conjunto mercado:**
- momento: t 2,24 (Fama-MacBeth) e 2,36 (efeitos fixos);
- `ln_me`: t −2,00 e −4,33;
- B/M: t −2,03 (Fama-MacBeth) e 2,41 (efeitos fixos; era 1,79). É a maior mudança de t, 0,65.

As mudanças no mercado vêm das 34 linhas que entram, 14 delas da PDG com momento.

Fora da amostra, nenhum modelo bate a média histórica: o R² fora da amostra fica entre −0,003 e −0,15.

## Pendências que permaneceram (ausências justificadas)

| Caso | Por que fica fora |
|---|---|
| Sinqia, FCO 03/2022 | O ITR 112664 não traz o total 6.01 nem mesmo no pacote original do RAD ([conferência](../../audits/contabilidade_v13_20261018/sinqia/CONFERENCIA_SINQIA.md)). Somar as sublinhas seria uma derivação fora do contrato, e o DFP do dia seguinte mudaria a data de conhecimento |
| 191 ROA tardios (Braskem, Frasle, Klabin, Copel, Usiminas e outros), Profarma 09/2023, BrasilAgro 12/2022 e 03/2023, Grupo Mateus 12/2025 | A versão anterior do documento existe só nos metadados da CVM. Os dados abertos guardam só a versão sobrevivente, refeita depois da formação. Não se retrodata. Só a transcrição da versão 1 do RAD (`documentary_accounts`) recuperaria esses casos |
| GPA 12/2020, Equatorial 2011 a 2013 | Pacotes refeitos no mesmo dia e revisões grandes (Equatorial 9M11 +55%), que exigem revisão das notas |
| Braskem, Dexxos e BHG 12/2011 | Os trimestres de 2011 não fecham com os 9 meses, e o ativo de 2010-09 falta |
| TIM 2022 e 2024, Locação das Américas 2015 | Escopo misto ou trimestre reapresentado anterior ao anual; mantido conservador |
| Armac 09/2023, Padtec 2017, Alupar 2019-06, Unipar, Telefônica, RJ Capital, Oi | Comparativos reapresentados sem ponte; as rotas divergem |
| Americanas 12/2021 | O ITR não traz o total 6.01 |
| Linhas com saída em 30/09/2026 (208 na formação) | A safra NEFIN de 18/10 termina em 08/09/2026: retornos ajustados por fatores nulos |
| Formações sem negócio comprovado em nenhuma fonte, maturação insuficiente, PL ≤ 0 no B/M, receita comparativa não positiva | Ausências pela definição dos indicadores ou pela falta de evidência |

## Como rodar (da raiz, ambiente P314, `MKL_THREADING_LAYER=sequential`)

```
python data/audits/v13_20261018/preparar_v13.py anexos
sh data/audits/v13_20261018/rodar_v13.sh > data/audits/v13_20261018/rodar_v13.log 2>&1
python -m marketdata audit-gaps data/audits/v13_20261018/configs/lacunas_pit_v13_final.json C:/motor_execucoes/v13_20261018/pit/lacunas_final
python data/audits/v13_20261018/copiar_para_o_projeto.py
python data/audits/v13_20261018/comparar_v13_v12.py pit restated --b data/audits/v13_20261018
python data/audits/v13_20261018/painel/gerar_config_release_v13.py
python -m marketdata release-panel data/audits/v13_20261018/painel/release_panel_v13.json
python data/audits/didatico_v13_20261018/preparar_metadados_v13.py
python data/audits/formacao_v13_20261018/preparar_formacao_v13.py   (e com 3 e 10 para as variantes)
cd data/audits/formacao_v13_20261018 && python -m marketdata formation formacao_v13.json && cd -
python data/audits/formacao_v13_20261018/comparar_formacao_v13.py
python data/audits/didatico_v13_20261018/gerar_config_v13.py
python -m marketdata prepare-estimation examples/prepare_didactic_panel_v13.json
python data/audits/didatico_v13_20261018/trava_v13.py
python data/audits/didatico_v13_20261018/conjuntos_v13.py
python data/audits/didatico_v13_20261018/gerar_abrir_no_gretl_v13.py
python data/audits/estimacao_v13_20261018/estimar_v13.py data/exports/mestrado_didatico_v13_20261018 data/audits/estimacao_v13_20261018/v13
```
