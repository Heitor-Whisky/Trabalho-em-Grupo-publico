# Base v15 (25/10/2026)

A base v15 substitui a [v14.1](../mestrado_didatico_v14_1_20261019/LEIA_ME_BASE_DIDATICA_V14_1.md) como amostra principal do estudo. Ela segue o plano de 24/10/2026: revisão das lacunas internas (*sandwich gaps*) da v14.1, com as regras mal aplicadas corrigidas e as versões originais dos documentos reapresentados recuperadas.
- Configuração: [prepare_didactic_panel_v15.json](../../../examples/prepare_didactic_panel_v15.json), que herda da v14.1.
- Painel contábil: [v15](../v15_20261024/manifest.json) (release-panel v15, configuração em [painel/release_panel_v15.json](../../audits/v15_20261024/painel/release_panel_v15.json)).
- Formação: [v15](../../audits/formacao_v15_20261024/formacao_v15.json).
- Scripts da cadeia: [didatico_v15_20261025](../../audits/didatico_v15_20261025/LEIA_ME.md); estimação em [estimacao_v15_20261025](../../audits/estimacao_v15_20261025/LEIA_ME.md).
- Por decisão do pesquisador, saem o cenário conjunto dos critérios anteriores e o seletor de amostra da interface. A v14.1 fica preservada.

Continuam como antes:
- lucro obrigatório;
- financeiras excluídas;
- companhias em recuperação judicial incluídas;
- ausências justificadas preservadas;
- nenhuma ausência preenchida com zero;
- idade máxima da demonstração de 200 dias (B9) e definição do ativo médio (B10).

## Resumo

| Amostra | v14.1 | **v15 (principal)** |
|---|---:|---:|
| Modelo básico (linhas / companhias) | 11.124 / 346 | **11.744 / 351** |
| Modelo ampliado, amostra comum | 10.891 | **11.458** |
| Conjunto mercado | 9.002 | **9.443** |
| Primeira formação | 30/06/2011 | 30/06/2011 |
| Painel contábil (observações / companhias) | 19.211 / 428 | 19.217 / 428 |
| Lacunas internas do painel | 28.304 | 28.627 (todas com causa) |

**Mudanças contra a v14.1** ([trava_v15.json](../../audits/didatico_v15_20261025/trava_v15.json), [linhas](../../audits/didatico_v15_20261025/trava_v15_linhas.csv)): entram 636 linhas e saem 16. Cada linha traz a primeira exclusão na entrega em que não está.

| Entram (causa da exclusão na v14.1) | Linhas |
|---|---:|
| Regressora não conhecida no sinal (`feature_not_known_at_signal`) | 197 |
| Demonstração defasada (`sem_demonstracao`) | 152 |
| Ponta da janela sem negócio (recuperada pela rolagem B2) | 118 |
| Liquidez abaixo do limiar | 70 |
| Regressora ausente ou inválida | 40 |
| Instrumento ou retorno indisponível | 31 |
| Escopo misto (recuperada pela equivalência B3) | 22 |
| Lacuna interna numa regressora | 6 |

| Saem (causa da exclusão na v15) | Linhas |
|---|---:|
| Lacuna interna numa regressora | 10 |
| Regressora ausente ou inválida | 4 |
| Escopo misto | 1 |
| Regressora não conhecida no sinal | 1 |

As saídas vêm do PIT com as versões originais. Quando uma versão conhecida no corte é reapresentada antes da seguinte, a rota do TTM que a v14.1 aceitava com o número reapresentado deixa de ser válida no corte.

## O que muda

1. **Versões originais dos documentos reapresentados (C1).** Os dados abertos da CVM só guardam a última versão de cada ITR/DFP. As versões anteriores foram baixadas do RAD (4.623 pacotes). Cada uma entra no PIT com a data em que foi entregue.
   - Conferência: a última versão montada do RAD é igual ao CSV aberto em 100% dos documentos conferidos.
   - Saem 283 versões com os valores 1000 vezes fora da versão seguinte que fica: a escala declarada estava trocada, às vezes com algumas linhas também reapresentadas. Elas entrariam com os valores errados até a reapresentação. Nas versões do RAD, a fração de linhas a ×1000 fica em até 6% ou a partir de 68%, sem nada no meio ([regra e lista](../../research/round18/contabil_rad_versoes/versoes_escala_trocada.json)).
2. **Regras mal aplicadas corrigidas (A).** Momento na borda da janela e no corte final, beta da PCAR3 pela PCAR4, rótulos de causa das lacunas, antecessoras no detector de lacunas e a DFP 2026, que faltava.
3. **Regras revistas (B), adotadas por decisão do pesquisador:**
   - B1: a presença de liquidez é medida pelos negócios da B3;
   - B2: a ponta sem negócio rola até 3 pregões (a entrada para a frente, a saída para trás), com as marcas `entry_roll_sessions` (64 linhas) e `exit_roll_sessions` (74) na base; com a saída recuada, `exit_date` fica antes de `target_date`;
   - B3: equivalência de escopo. A regressora que soma trimestres aceitos dos dois escopos (individual e consolidado) deixa de ser excluída quando os documentos conhecidos no corte provam os escopos iguais no trimestre, com a tolerância da v12: cada trimestre individual com o consolidado do mesmo trimestre igual; ou, com documentos só individuais, o documento da observação com o consolidado igual ao individual no acumulado e nos comparativos; ou cada trimestre consolidado com o individual igual (o TTM misto igual ao só individual). Das 494 somas mistas do PIT, 275 passam ([catálogo](../../audits/didatico_v15_20261025/equivalencia_escopo_b3.csv), [teste completo](../../audits/didatico_v15_20261025/equivalencia_escopo_b3_teste.csv)), entre elas a Sabesp do 3T23 e o FCO da TIM do 1T24. Nas outras, o consolidado difere de fato, porque as controladas pesam na receita ou no caixa, e a exclusão continua. Marca `escopo_equivalente_b3` (29 linhas da base) e cenário `sem_escopo_equivalente_b3` (11.715 linhas);
   - B4: o PL é mantido quando fecha com as subcontas;
   - B6: sucessões documentadas no beta e na liquidez;
   - B7: momento encadeado entre segmentos de ajuste documentados;
   - B8: proventos com curadoria;
   - B11: o comparativo zero é substituído pelo documento do próprio período.
   - **B5 fica desligada:** a rota do documento corrente se afastou do reapresentado no piloto, e a variante com guarda também falhou o critério aprovado.
4. **Curadoria documental (C2) e proventos (C3):** PL da Viver, da CBA e da CESP; escala da Sergen; comparativos da Sabesp e da CSU; capitalização da Azul; e 34 eventos de provento documentados na série B3, entre eles os da FRAS4 e da BRST3 ([eventos_documentados.csv](../../research/eventos_documentados_v15_20261024/eventos_documentados.csv)).

## Marcas e hipóteses

As marcas da v14.1 continuam, recalculadas sobre a formação v15. A marca nova é `capitalizacao_quantidade_documental` (2 linhas da Azul).

| Marca | v14.1 | v15 |
|---|---:|---:|
| `liquidez_flexivel` | 412 | 552 |
| `ativo_anterior_individual` | 52 | 81 |
| `capitalizacao_unit` | 52 | 53 |
| `capitalizacao_quantidade_documental` | — | 2 |
| `escopo_equivalente_b3` | — | 29 |

As contagens de todas as marcas e os cenários de exclusão estão em [summary.json](summary.json) e [sensibilidade.csv](sensibilidade.csv).

## Estimação

Estatística t, retorno de 3 meses, winsorização 1/99, amostra completa (v14.1 → v15; [v15](../../audits/estimacao_v15_20261025/v15/dentro_da_amostra.csv), [v14.1](../../audits/estimacao_v14_1_20261019/v14_1/dentro_da_amostra.csv)):

| Regressora | Conjunto | MQO com efeito de data | Fama-MacBeth | Efeitos fixos de companhia e data |
|---|---|---:|---:|---:|
| ROA | básico | 4,20 → 4,73 | 2,86 → 2,86 | −0,34 → −0,66 |
| ROA | ampliado | 3,83 → 3,41 | 3,06 → 2,95 | 0,54 → 0,12 |
| FCO/ativo | ampliado | 2,06 → 2,79 | 0,69 → 1,31 | 0,79 → 0,87 |
| Tamanho (ln ativo) | básico | 0,86 → 0,95 | 0,61 → 0,40 | −4,79 → −4,81 |
| Momento | mercado | 4,19 → 4,12 | 2,59 → 3,01 | 2,65 → 2,49 |
| B/M | mercado | 2,30 → 2,15 | −2,00 → −2,05 | 2,27 → 1,94 |
| ln valor de mercado | mercado | −1,46 → −2,00 | −2,15 → −2,55 | −4,93 → −5,50 |

- **Sinais:** nenhum sinal se inverte numa regressora com t significativo.
- **Variantes de limiar:** a formação com o limiar de divergência das correções de evento de 3 e de 10 pp, no lugar de 5 pp ([gerar_variantes_v15.py](../../audits/formacao_v15_20261024/gerar_variantes_v15.py)), entra na estimação como `limiar_3pp` e `limiar_10pp`, como na v14.1.
- **Comparação nas mesmas observações:** [v15_mesma_amostra](../../audits/estimacao_v15_20261025/v15_mesma_amostra/resumo.json).
- **Fora da amostra:** nenhum modelo bate a média histórica de forma relevante. O R² fora da amostra máximo é +0,005 em 2.088 especificações, com as variantes de limiar; na v14.1 era +0,006 em 1.980.

## Recontagem das lacunas internas

As três camadas da auditoria que motivou o plano v15, recontadas na v14.1 e na v15 pelo mesmo critério ([recontar_lacunas_v15.py](../../audits/didatico_v15_20261025/recontar_lacunas_v15.py); tabelas por causa em [camada 1](../../audits/didatico_v15_20261025/recontagem_camada_1.csv), [camada 2](../../audits/didatico_v15_20261025/recontagem_camada_2.csv) e [camada 3](../../audits/didatico_v15_20261025/recontagem_camada_3.csv)). A conta da v14.1 reproduz a do plano: 1.190 formações intermediárias, ou 991 nas linhas observadas mais 199 sem demonstração.

| Camada | v14.1 | v15 |
|---|---:|---:|
| 1. Lacunas internas do painel contábil (células) | 28.304 | 28.627 |
| 2. Lacunas internas das variáveis de mercado na base | 654 | 624 |
| 3. Formações intermediárias excluídas da base | 1.190 | **859** |

**Camada 3, por causa** (classificação do plano: A defeito, B regra por escolha, C recuperação de dados, D ausência justificada):

| Exclusão | v14.1 | v15 | Classe na v15 |
|---|---:|---:|---|
| Liquidez abaixo do limiar | 514 | 562 | D (nenhum papel passa; as linhas que deixaram de cair em outras causas chegam a esta) |
| Retorno suspenso por curadoria | 78 | 80 | D |
| Demonstração defasada (mais de 200 dias) | 199 | 68 | D (B9 mantida; o rótulo era `sem_demonstracao`) |
| Sem papel listado | 51 | 52 | D |
| Instrumento ou retorno indisponível | 55 | 39 | D |
| Escopo misto | 19 | 5 | D (consolidado diferente do individual de fato; B3 não prova a equivalência) |
| Regressora ausente ou inválida | 17 | 19 | D |
| Lacuna interna numa regressora | 3 | 13 | D (lacuna contábil com causa; efeito das versões originais) |
| Histórico de liquidez incompleto | 9 | 9 | D |
| Ponta sem negócio | 97 | 7 | D (sem negócio nem em 3 pregões) |
| Regressora não conhecida no sinal | 147 | 4 | D (entrega tardia de fato) |
| Preços ou datas inválidos | 1 | 1 | D |

- **Camada 1:** o total sobe 323 células, todas com causa. Somem 693 `source_refiled_after_cutoff`: a versão original do RAD passa a ser conhecida no corte. Sobem `basis_operand_restated` (+329), `source_window_never_published` (+370) e `scope_transition_blocked` (+412, também pela correção A5 do rótulo). Com a versão original, uma reapresentação entre ela e a seguinte invalida a rota que a v14.1 aceitava com o número reapresentado.
- **Camada 2:** o beta cai de 38 para 4 (B6); o momento de 397 para 389; o B/M sobe de 205 para 218, pelo PL não positivo (D).
- **Classes na v15:** com a B3, toda formação intermediária excluída que resta é ausência justificada (D).

## Validações

- **Painel:**
  - o comparador v15 × v14.1 não deixa célula sem causa no PIT nem no ICPC 09;
  - as mudanças das chaves anteriores têm todas causa: as do comparador e as dos metadados que ele não vê (documento e recebimento da observação, classes de rota, rótulos de lacuna, alertas de conhecimento), com 2.576 células em 117 companhias ([metadados_com_causa.csv](../../audits/v15_20261024/painel/metadados_com_causa.csv));
  - as 6 chaves novas são todas da DFP 2026;
  - escala suspeita: 53 linhas, todas explicadas ([explicacao_escala_suspeita_v15.csv](../../audits/v15_20261024/escala/explicacao_escala_suspeita_v15.csv));
  - cópia da rodada conferida (492 arquivos, nenhum divergente).
- **Base:**
  - qualidade sem falhas;
  - alertas de escala do painel (explicados) e de fontes de retorno (como na v14.1).
- **Exportações:** Gretl executado; planilhas [BASE_ESTUDO_MESTRADO_v15.xlsx](../../../BASE_ESTUDO_MESTRADO_v15.xlsx) e `PAINEL_FUNDAMENTOS_MESTRADO_v15.xlsx` na raiz.

## Limitações restantes

| Caso | Situação |
|---|---|
| B5 (rota acumulada do documento corrente em `route_disagreement`) | Desligada; volta a ser decisão do pesquisador |
| Viver e CBA (PL ambíguo), Locamerica, CELGPAR, Americanas | Ausências justificadas ([c2/casos_pendentes.json](../../audits/v15_20261024/c2/casos_pendentes.json)) |
| Marcas por linha das regras B1–B11 | A rolagem (B2) tem marca na base; as demais regras ficam nas trilhas do painel e não viram marca na base |
| Fatores NEFIN, B/M com PL não positivo, beta com menos de 24 meses | Como na v14.1 |

## Como rodar (da raiz, ambiente P314, `MKL_THREADING_LAYER=sequential`)

Painel contábil: `sh data/audits/v15_20261024/rodar_v15.sh`, depois `copiar_para_o_projeto.py`, `comparar_v15_v14_1.py pit icpc09`, `escala/explicar_escala_v15.py` (sobre uma tentativa do release), `painel/gerar_config_release_v15.py` e `python -m marketdata release-panel data/audits/v15_20261024/painel/release_panel_v15.json`. Formação: `python data/audits/formacao_v15_20261024/preparar_formacao_v15.py` e `python -m marketdata formation data/audits/formacao_v15_20261024/formacao_v15.json` e as variantes de limiar de 3 e 10 pp da estimação, `python data/audits/formacao_v15_20261024/gerar_variantes_v15.py` (a formação recusa pasta de saída existente; a preparação da base também). Base, estimação, Gretl e planilha:

```
sh data/audits/didatico_v15_20261025/rodar_base_v15.sh
```
