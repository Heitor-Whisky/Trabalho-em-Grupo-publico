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
| Modelo básico (linhas / companhias) | 11.124 / 346 | **11.646 / 348** |
| Modelo ampliado, amostra comum | 10.891 | **11.382** |
| Conjunto mercado | 9.002 | **9.398** |
| Primeira formação | 30/06/2011 | 30/06/2011 |
| Painel contábil (observações / companhias) | 19.211 / 428 | 19.217 / 428 |
| Lacunas internas do painel | 28.304 | 28.627 (todas com causa) |

**Mudanças contra a v14.1** ([trava_v15.json](../../audits/didatico_v15_20261025/trava_v15.json), [linhas](../../audits/didatico_v15_20261025/trava_v15_linhas.csv)): entram 539 linhas e saem 17. Cada linha traz a primeira exclusão na entrega em que não está.

| Entram (causa da exclusão na v14.1) | Linhas |
|---|---:|
| Regressora não conhecida no sinal (`feature_not_known_at_signal`) | 196 |
| Demonstração defasada (`sem_demonstracao`) | 149 |
| Liquidez abaixo do limiar | 69 |
| Ponta da janela sem negócio | 54 |
| Regressora ausente ou inválida | 40 |
| Instrumento ou retorno indisponível | 25 |
| Lacuna interna numa regressora | 6 |

| Saem (causa da exclusão na v15) | Linhas |
|---|---:|
| Lacuna interna numa regressora | 10 |
| Regressora ausente ou inválida | 4 |
| Escopo misto | 2 |
| Regressora não conhecida no sinal | 1 |

As saídas vêm do PIT com as versões originais. Quando uma versão conhecida no corte é reapresentada antes da seguinte, a rota do TTM que a v14.1 aceitava com o número reapresentado deixa de ser válida no corte.

## O que muda

1. **Versões originais dos documentos reapresentados (C1).** Os dados abertos da CVM só guardam a última versão de cada ITR/DFP. As versões anteriores foram baixadas do RAD (4.623 pacotes). Cada uma entra no PIT com a data em que foi entregue.
   - Conferência: a última versão montada do RAD é igual ao CSV aberto em 100% dos documentos conferidos.
   - Saem 283 versões com os valores 1000 vezes fora da versão seguinte que fica: a escala declarada estava trocada, às vezes com algumas linhas também reapresentadas. Elas entrariam com os valores errados até a reapresentação. Nas versões do RAD, a fração de linhas a ×1000 fica em até 6% ou a partir de 68%, sem nada no meio ([regra e lista](../../research/round18/contabil_rad_versoes/versoes_escala_trocada.json)).
2. **Regras mal aplicadas corrigidas (A).** Momento na borda da janela e no corte final, beta da PCAR3 pela PCAR4, rótulos de causa das lacunas, antecessoras no detector de lacunas e a DFP 2026, que faltava.
3. **Regras revistas (B), adotadas por decisão do pesquisador:**
   - B1: a presença de liquidez é medida pelos negócios da B3;
   - B2: a ponta sem negócio rola até 3 pregões, com a coluna `entry/exit_roll_sessions_3m` na formação;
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
| `liquidez_flexivel` | 412 | 524 |
| `ativo_anterior_individual` | 52 | 59 |
| `capitalizacao_unit` | 52 | 52 |
| `capitalizacao_quantidade_documental` | — | 2 |

As contagens de todas as marcas e os cenários de exclusão estão em [summary.json](summary.json) e [sensibilidade.csv](sensibilidade.csv).

## Estimação

Estatística t, retorno de 3 meses, winsorização 1/99, amostra completa (v14.1 → v15; [v15](../../audits/estimacao_v15_20261025/v15/dentro_da_amostra.csv), [v14.1](../../audits/estimacao_v14_1_20261019/v14_1/dentro_da_amostra.csv)):

| Regressora | Conjunto | MQO com efeito de data | Fama-MacBeth | Efeitos fixos de companhia e data |
|---|---|---:|---:|---:|
| ROA | básico | 4,20 → 4,79 | 2,86 → 2,90 | −0,34 → −0,63 |
| ROA | ampliado | 3,83 → 3,42 | 3,06 → 2,93 | 0,54 → 0,12 |
| FCO/ativo | ampliado | 2,06 → 2,72 | 0,69 → 1,21 | 0,79 → 0,85 |
| Tamanho (ln ativo) | básico | 0,86 → 1,04 | 0,61 → 0,51 | −4,79 → −4,98 |
| Momento | mercado | 4,19 → 4,14 | 2,59 → 3,05 | 2,65 → 2,56 |
| B/M | mercado | 2,30 → 2,16 | −2,00 → −1,87 | 2,27 → 1,94 |
| ln valor de mercado | mercado | −1,46 → −1,95 | −2,15 → −2,46 | −4,93 → −5,48 |

- **Sinais:** nenhum sinal se inverte numa regressora com t significativo.
- **Comparação nas mesmas observações:** [v15_mesma_amostra](../../audits/estimacao_v15_20261025/v15_mesma_amostra/resumo.json).
- **Fora da amostra:** nenhum modelo bate a média histórica de forma relevante. O R² fora da amostra máximo é +0,005 em 2.016 especificações; na v14.1 era +0,006 em 1.980.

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
| B3 (teste de equivalência de escopo antes de bloquear o escopo misto) e TIM 1T24 | Não implementada; depende das partições do PIT v15, agora disponíveis |
| Marcas por linha das regras B1–B11 | As colunas de rolagem (B2) estão na formação; as demais regras ficam nas trilhas do painel e não viram marca na base |
| Fatores NEFIN, B/M com PL não positivo, beta com menos de 24 meses | Como na v14.1 |

## Como rodar (da raiz, ambiente P314, `MKL_THREADING_LAYER=sequential`)

Painel contábil: `sh data/audits/v15_20261024/rodar_v15.sh`, depois `copiar_para_o_projeto.py`, `comparar_v15_v14_1.py pit icpc09`, `escala/explicar_escala_v15.py` (sobre uma tentativa do release), `painel/gerar_config_release_v15.py` e `python -m marketdata release-panel data/audits/v15_20261024/painel/release_panel_v15.json`. Formação: `python data/audits/formacao_v15_20261024/preparar_formacao_v15.py` e `python -m marketdata formation data/audits/formacao_v15_20261024/formacao_v15.json`. Base, estimação, Gretl e planilha:

```
sh data/audits/didatico_v15_20261025/rodar_base_v15.sh
```
