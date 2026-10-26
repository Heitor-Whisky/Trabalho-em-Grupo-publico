# Base v15.1 (26/10/2026)

A v15.1 responde à [auditoria independente da v15](../../audits/auditoria_independente_v15_20261026/RELATORIO_AUDITORIA_V15.md). Ela corrige os pontos apontados e preserva os ganhos de cobertura da v15. A [v15](../mestrado_didatico_v15_20261025/LEIA_ME_BASE_DIDATICA_V15.md) fica intacta: nenhum arquivo dela foi editado, e todos os passos da v15.1 partem dos produtos da v15.

- Configuração: [prepare_didactic_panel_v15_1.json](../../../examples/prepare_didactic_panel_v15_1.json), que herda da v15.
- Painel contábil: [v15.1](../v15_1_20261026/manifest.json), com a configuração do release em [release_panel_v15_1.json](../../audits/v15_1_20261026/painel/release_panel_v15_1.json).
- Formação: [v15.1](../../audits/formacao_v15_1_20261026/formacao_v15_1.json).
- Scripts: [v15_1_20261026](../../audits/v15_1_20261026/LEIA_ME.md) (versões e painel), [didatico_v15_1_20261026](../../audits/didatico_v15_1_20261026/LEIA_ME.md) (base, conferências e comparação) e [estimacao_v15_1_20261026](../../audits/estimacao_v15_1_20261026/LEIA_ME.md).
- Regras de amostra, marcas, cenários e estimação: as mesmas da v15. Só mudam a escolha das versões contábeis e o corte temporal dos sinais de mercado.

## Resumo

| Amostra | v15 | **v15.1 (principal)** |
|---|---:|---:|
| Modelo básico (linhas / companhias) | 11.744 / 351 | **11.762 / 351** |
| Modelo ampliado, amostra comum | 11.458 | **11.496** |
| Conjunto mercado | 9.443 | **9.501** |
| Painel contábil (observações / companhias) | 19.217 / 428 | 19.217 / 428 |
| Versões de ITR/DFP no inventário | 23.439 | 20.614 |
| Lacunas internas do painel (células, todas com causa) | 28.627 | 28.088 |

**Linhas** ([trava_v15_1.json](../../audits/didatico_v15_1_20261026/trava_v15_1.json), [linhas](../../audits/didatico_v15_1_20261026/trava_v15_1_linhas.csv)): entram 18 linhas e não sai nenhuma. As 18 estavam excluídas na v15 por:
- lacuna interna numa regressora: 13;
- regressora ausente ou inválida: 3;
- escopo misto: 1;
- regressora não conhecida no sinal: 1.

Nos 18 casos, a lacuna vinha de uma versão que sai na v15.1. Todas as 18 linhas são de companhias com mudança contábil documentada no release.

## O que mudou, por ponto da auditoria

### 1. Versões contábeis

Regra nova em [version_selection.py](../../../marketdata/sources/cvm/version_selection.py), com teste em [test_version_selection.py](../../../tests/test_version_selection.py). Lista das versões que saem, com a evidência de cada uma: [versoes_fora_v15_1.csv](../../audits/v15_1_20261026/versoes_fora_v15_1.csv).

- **Sai a versão substituída antes da primeira formação depois da sua entrega (2.824 versões).** Nenhuma formação a viu como a versão mais recente. A versão seguinte entra na mesma formação.
- **Sai a versão com erro evidenciado no próprio documento (1 versão).** O trimestre não fecha com o próprio acumulado, e a versão seguinte corrige a linha com o mesmo acumulado. O caso é a Celesc (ITR 3T21 v1).
- **Ficam as versões revisadas depois da sua primeira formação.** São revisões legítimas: a versão foi a informação das formações em que era a mais recente. Nas formações seguintes, a série segue a convenção do primeiro divulgado, como na v15.

Casos prioritários, iguais aos contrafactuais da auditoria ([lucros_correcao_prioritaria.csv](../../audits/auditoria_independente_v15_20261026/lucros_correcao_prioritaria.csv)):

| Caso | Documento da observação v15 → v15.1 | Lucro TTM v15 → v15.1 | ROA v15 → v15.1 |
|---|---|---:|---:|
| Iochpe-Maxion, formação de 30/06/2023 | ITR 1T23 v1 → v2 (substituída no mesmo dia, 08/05/2023) | 7.563.465 mil → 215.862 mil | 52,12% → 1,49% |
| Coelce, formação de 31/12/2021 | ITR 3T21 v1 → v3 (substituída em 04/11/2021) | 5.135.585 mil → 467.749 mil | 49,55% → 4,51% |

**As 116 formações da triagem (61 companhias)** estão classificadas uma a uma, com 336 pares de documento componente × versão posterior ([por formação](../../audits/v15_1_20261026/triagem_116_v15_1.csv), [por par](../../audits/v15_1_20261026/triagem_116_pares_v15_1.csv), [script](../../audits/v15_1_20261026/triagem_116_v15_1.py)). Dos 336 pares, 110 eram de versão substituída antes da primeira formação e 226 de revisão posterior à primeira formação.

| Resultado | Formações | O que acontece na v15.1 |
|---|---:|---|
| Erro de aproveitamento corrigido, com o lucro TTM alterado | 43 | O componente sai, e o valor passa a ser o da versão conhecida na formação. Exemplos: Iochpe, Coelce, PRIO Forte 2022-06, Ourofino 2025-03 e 2025-06 |
| Erro de aproveitamento corrigido, só na linhagem | 17 | O componente era documento de conferência, não operando do TTM. Exemplo: na Multiplan, o ITR 3T23 v1, com o lucro acumulado de 13,8 bilhões (718 milhões na v2), foi consultado numa comparação rejeitada, e o trimestre veio da v2. A linhagem da v15.1 não cita mais o componente; o valor é o mesmo |
| Revisão legítima no par, com outra versão corrigida na formação | 27 | O par da triagem fica como primeiro divulgado. A linhagem da v15 citava outra versão que sai. Só um caso muda de valor: PRIO, formação de 30/09/2020, com a observação passando do ITR 2T20 v1 para a v2, lucro TTM de 471.346 mil para 639.225 mil e ROA de 8,51% para 11,57% |
| Revisão legítima, primeiro divulgado | 29 | Nada muda. A versão citada era a mais recente na sua primeira formação, e a revisão veio depois |

Nenhuma formação corrigida cita ainda o componente que saiu. Nenhum par ficou sem classe. As 116 formações estão na base da v15 e na da v15.1.

### 2. Corte temporal dos sinais de mercado

A formação v15.1 desliga `known_at_rolled_exit` ([preparar_formacao_v15_1.py](../../audits/formacao_v15_1_20261026/preparar_formacao_v15_1.py)). Agora o diagnóstico de uma janela de correção só entra quando a janela sai até a data de formação. Momentum, betas CAPM e Fama–French, retornos ajustados, limites de winsorização e conjuntos foram recalculados. Nenhuma linha foi excluída.

Conferência das 128 observações de 87 companhias da auditoria ([corte_estrito_128_v15_1.json](../../audits/didatico_v15_1_20261026/corte_estrito_128_v15_1.json), [por célula](../../audits/didatico_v15_1_20261026/corte_estrito_128_v15_1.csv)):
- **Valores:** as 773 células são iguais ao valor com o corte estrito da auditoria. Na v15, as mesmas 773 eram iguais ao valor oficial que a auditoria reproduziu. Exemplo: o beta CAPM da PCAR3 em 30/09/2023 vai de 1,0667 para 1,2581.
- **Permanência:** as 128 linhas ficam na base, e 124 delas na amostra comum, como na v15.
- **Conjunto mercado:** passa de 60 para 91 dessas linhas. Com o corte estrito, 39 momentos e 4 betas que eram ausentes passam a existir. Na v15, o diagnóstico da janela ainda aberta na formação deixava a série restrita (`mom_adjustment = restrito`) e anulava o indicador. Agora a janela não é conhecida. Dos 39 momentos, 35 ficam com o retorno do fornecedor, como em qualquer janela ainda aberta, 3 com a série mensal da B3 e 1 com a janela corrigida.
- **Nenhum indicador** dessas linhas passa de disponível a ausente.

### 3. Rastreabilidade documental

Das 534.199 referências documentais da linhagem, que citam 20.401 documentos, 20.399 documentos estão no inventário da v15.1 ([rastreabilidade_documental_v15_1.json](../../audits/didatico_v15_1_20261026/rastreabilidade_documental_v15_1.json), [documentos](../../audits/didatico_v15_1_20261026/documentos_complementares_v15_1.csv)).

Os 2 restantes são as cinco referências de FCO/ativo apontadas pela auditoria:

| Documento | Referências |
|---|---:|
| Vale, ITR 2T19 v2 (85973) | 2 |
| WEG, ITR 1T18 v1 (73346) | 3 |

O relatório da auditoria chama a segunda de Gerdau, mas o código CVM 005410 do arquivo de evidência é da WEG.

Os dois documentos estão no catálogo documental revisado (`documentary_accounts_reviewed.json`, status `validated`). Por isso não aparecem no inventário de documentos. Os valores conferem com os pacotes do RAD (diferença máxima de 0). Nenhuma referência ficou sem fonte, e nenhum valor foi alterado.

### 4. Consistência da entrega

- **Manifesto.** `dicionario.csv` e `sensibilidade.csv` divergiam do manifesto da v15 só pelo fim de linha: o checkout do git (`core.autocrlf`) os regravou com CRLF. O [.gitattributes](../../../.gitattributes) marca `data/**` como `-text`, e os bytes originais voltaram. Os 122 arquivos registrados nos manifestos da v15 conferem ([manifesto_v15_conferido.json](../../audits/didatico_v15_1_20261026/manifesto_v15_conferido.json)): 71 saídas, 34 insumos e 17 do painel.
- **Selo da v15.1.** O [selo](../../audits/didatico_v15_1_20261026/selo_v15_1.json) é o último passo da cadeia. Ele confere, byte a byte, as saídas e os insumos da base e os arquivos do painel, e registra o sha256 dos arquivos escritos depois do manifesto (este LEIA_ME e o script do Gretl).
- **Colunas novas.** As três colunas que a trava da v15 listava como inesperadas são as marcas das regras B2 e B3. A trava da v15.1 valida cada uma delas e a `capitalizacao_quantidade_documental`: dicionário, tipo, domínio e contagem (`colunas_da_v15_validadas`). Uma coluna fora disso faz a trava falhar.

| Coluna | Linhas marcadas |
|---|---:|
| `entry_roll_sessions` | 64 |
| `exit_roll_sessions` | 74 |
| `escopo_equivalente_b3` | 30 |
| `capitalizacao_quantidade_documental` | 2 |

### 5. Cobertura

Medidas em [cobertura_v15_1.json](../../audits/didatico_v15_1_20261026/cobertura_v15_1.json), [por formação](../../audits/didatico_v15_1_20261026/cobertura_por_formacao_v15_1.csv) e [por companhia](../../audits/didatico_v15_1_20261026/historico_por_companhia_v15_1.csv).

- **2011 é residual.** São seis observações: quatro em 30/06/2011 e duas em 30/09/2011. Não há nenhuma em 31/12/2011, onde as 188 candidatas com regressora ausente não têm o ativo médio. O ativo médio (B10, mantida) exige o balanço de um ano antes, e os ITRs de 2010 não estão nos dados abertos. A primeira data com 100 companhias ou mais é 31/03/2012. Das 61 datas do calendário, 60 têm linhas.
- **Companhias com poucas observações finais:**

  | Observações finais por companhia | v15 | v15.1 |
  |---|---:|---:|
  | Menos de 8 | 30 | 30 (110 linhas) |
  | De 8 a 19 | 80 | 78 |
  | 20 ou mais | 241 | 243 |

  A mediana é de 30 observações por companhia (quartis 18 e 56).
- **Três medidas diferentes.** Uma companhia pode ter muitos anos de listagem e poucas linhas finais (por prejuízo, liquidez ou documentos), e o inverso:
  - tempo de listagem: 222 linhas de papel listado há menos de 365 dias;
  - histórico disponível antes da previsão: 1.327 linhas com menos de 4 formações anteriores da companhia na base, e 2.618 com menos de 8;
  - quantidade final de linhas: a tabela acima.

## Impacto nos resultados

**Painel contábil** ([comparacao_v15_1_v15.json](../../audits/v15_1_20261026/comparacao_v15_1_v15.json)):
- PIT: 9.056 células em 210 companhias. São 5.766 valores alterados, 2.839 de ausente para valor e 451 de valor para ausente.
- ICPC 09: 171 células em 81 companhias.
- Todas as células têm a causa `versao_fora_v15_1`, lida na trilha. Nenhuma ficou sem causa.
- Metadados que o comparador não vê (documento e recebimento da observação, rotas, rótulos de lacuna): 2.946 células em 181 companhias, com a mesma causa ([metadados_com_causa.csv](../../audits/v15_1_20261026/painel/metadados_com_causa.csv)).

**Base:**
- 283 dos 970 limites de winsorização (variável × data) mudam, em 46 datas ([comparacao_limites_winsorizacao_v15_1_v15.csv](../../audits/didatico_v15_1_20261026/comparacao_limites_winsorizacao_v15_1_v15.csv)).
- A camada 2 da recontagem (lacunas das variáveis de mercado) cai de 624 para 600, puxada pelo momentum (389 → 363).
- A camada 3 (formações intermediárias excluídas) cai de 859 para 841: 13 por lacuna interna, 3 por regressora ausente, 1 por escopo misto e 1 por regressora não conhecida no sinal ([camada 3](../../audits/didatico_v15_1_20261026/recontagem_camada_3_v15_1.csv)).

**Estimação.** Estatística t, retorno de 3 meses, winsorização 1/99, amostra completa, v15 → v15.1 ([coeficientes lado a lado](../../audits/didatico_v15_1_20261026/comparacao_coeficientes_v15_1_v15.csv), [resumo](../../audits/didatico_v15_1_20261026/comparacao_resultados_v15_1_v15.json)):

| Regressora | Conjunto | MQO com efeito de data | Fama-MacBeth | Efeitos fixos de companhia e data |
|---|---|---:|---:|---:|
| ROA | básico | 4,73 → 4,85 | 2,86 → 2,95 | −0,66 → −0,57 |
| ROA | ampliado | 3,41 → 3,52 | 2,95 → 2,92 | 0,12 → 0,22 |
| FCO/ativo | ampliado | 2,79 → 2,71 | 1,31 → 1,22 | 0,87 → 0,82 |
| Tamanho (ln ativo) | básico | 0,95 → 0,96 | 0,40 → 0,40 | −4,81 → −4,84 |
| Momento | mercado | 4,12 → 4,18 | 3,01 → 2,99 | 2,49 → 2,56 |
| B/M | mercado | 2,15 → 2,17 | −2,05 → −2,48 | 1,94 → 1,93 |
| ln valor de mercado | mercado | −2,00 → −1,83 | −2,55 → −2,55 | −5,50 → −5,43 |

- **Sinais:** em 4.584 especificações, 96 coeficientes trocam de sinal, e nenhum deles é significativo a 5% em qualquer das duas versões.
- **Significância:** 78 especificações cruzam o limiar de 5%, e a maior mudança absoluta de t é 0,47. Os cruzamentos são de coeficientes que já estavam perto do limiar:
  - `ln_me` deixa de ser significativo sobretudo nas especificações de MQO do conjunto mercado (t de −2,00 para −1,83) e em algumas de Fama-MacBeth da variante `bm_com_pl_negativo` (−2,10 para −1,89);
  - o B/M passa a significativo em parte das de Fama-MacBeth (t de −1,7 a −1,9 para −2,0 a −2,3);
  - os demais são FCO/ativo, ROA e momento em cenários e variantes.
- **Fora da amostra:** nenhum modelo bate a média histórica de forma relevante. O R² máximo vai de +0,0049 para +0,0047, com 79 de 2.088 especificações positivas (eram 76).
- **Mesmas observações:** [v15_1_mesma_amostra](../../audits/estimacao_v15_1_20261026/v15_1_mesma_amostra/resumo.json).

## Validações

- **Painel:**
  - comparador sem célula sem causa;
  - nenhuma chave nova;
  - escala suspeita: 54 linhas, todas explicadas ([explicacao_escala_suspeita_v15_1.csv](../../audits/v15_1_20261026/escala/explicacao_escala_suspeita_v15_1.csv)), herdando as explicações da v15 e da v12.
- **Base:**
  - qualidade sem falhas;
  - alertas de escala do painel (explicados) e de fontes de retorno, como na v15;
  - trava sem problema estrutural.
- **Gretl:** `abrir_no_gretl.inp` foi executado com o `gretlcli` ([gretl_v15_1.json](../../audits/didatico_v15_1_20261026/gretl_v15_1.json)). O retorno é 0, sem erro no log, e as 9 contagens (básico 11.762, comum 11.496, mercado 9.501, escopo B3 30, rolagem da entrada 64 e as demais) são iguais às da base.
- **Planilhas:** [BASE_ESTUDO_MESTRADO_v15_1.xlsx](../../../BASE_ESTUDO_MESTRADO_v15_1.xlsx), conferida com a base (maior diferença numérica de 3,6e-12), e `PAINEL_FUNDAMENTOS_MESTRADO_v15_1.xlsx`, ambas na raiz.

## Limitações que permanecem (justificadas)

| Caso | Por que fica |
|---|---|
| Revisões posteriores à primeira formação (226 pares da triagem, 29 formações sem mudança) | A versão foi a informação conhecida nas formações que serviu. A série segue a convenção do primeiro divulgado; trocar pelo número revisado usaria informação posterior |
| Janelas de correção que saem depois da formação (160 na auditoria, 151 materiais) | Com o corte estrito, a correção não se aplica nessa formação, e o retorno do fornecedor fica, como em qualquer janela aberta. Os valores com o corte estrito mostram o efeito da regra, não certificam todos os eventos societários |
| Dois documentos só no catálogo documental revisado (Vale e WEG) | Conferidos com o pacote do RAD. Ficam fora do inventário por construção do catálogo, não por erro de valor |
| 2011 residual e 30 companhias com menos de 8 observações | Efeito da definição do ativo médio (B10), da liquidez e dos documentos disponíveis. Nenhuma ausência foi preenchida |
| B5, Viver, CBA, Locamerica, CELGPAR, Americanas, fatores NEFIN, B/M com PL não positivo, beta com menos de 24 meses | Como na v15 |

## Como rodar (da raiz, ambiente P314, `MKL_THREADING_LAYER=sequential`)

1. Versões e rodada contábil:

   ```
   python data/audits/v15_1_20261026/preparar_v15_1.py
   sh data/audits/v15_1_20261026/rodar_v15_1.sh
   ```

   A rodada vai em `C:/motor_execucoes`.
2. Cópia, comparador, release do painel, formação, variantes e base (estimação, Gretl, planilha e, por último, o selo):

   ```
   sh data/audits/v15_1_20261026/cadeia_v15_1.sh
   ```

3. Comparações com a v15:

   ```
   python data/audits/v15_1_20261026/triagem_116_v15_1.py
   python data/audits/didatico_v15_1_20261026/corte_estrito_128_v15_1.py
   python data/audits/didatico_v15_1_20261026/comparar_resultados_v15_1_v15.py
   python data/audits/didatico_v15_1_20261026/conferir_manifesto_v15.py
   ```

   Depois, `python data/audits/didatico_v15_1_20261026/selar_entrega_v15_1.py` de novo, para registrar o sha256 deste LEIA_ME.
