# Base v12.2 (17/10/2026)

A base v12.2 é a [base v12.1](../mestrado_didatico_v12_1_20261017/LEIA_ME_BASE_DIDATICA_V12_1.md) revista pelos achados da [auditoria independente da v12.1](../../audits/auditoria_independente_v12_1_20261017/RELATORIO_AUDITORIA_V12_1.md).
- Usa a configuração [prepare_didactic_panel_v12_2.json](../../../examples/prepare_didactic_panel_v12_2.json), que herda da v12.1.
- O painel contábil continua o v12; a formação passa a ser a [v12.2](../../audits/formacao_v12_2_20261017/LEIA_ME.md).
- As versões anteriores ficam preservadas.

**9.317 observações de 320 companhias, as mesmas da v12.1.**

**O núcleo do estudo não muda.** A [trava](../../audits/didatico_v12_2_20261017/trava_v12_2.json) mostra idênticos à v12.1:
- os retornos;
- os fundamentos dos modelos básico e ampliado e as suas cópias winsorizadas;
- as amostras básica (9.317) e ampliada (9.132);
- as marcas e cenários anteriores.

Só mudam as colunas do conjunto de mercado e o valor de mercado de uma linha.

As regras de seleção também continuam as mesmas: lucro obrigatório, financeiras excluídas e companhias em recuperação judicial incluídas.

| Amostra | v12.1 | v12.2 |
|---|---:|---:|
| Modelo básico | 9.317 | 9.317 |
| Modelo ampliado (amostra comum) | 9.132 | 9.132 |
| Conjunto mercado | 8.757 | 8.530 |

## Correções necessárias

### 1. Correções de eventos propagadas ao momento e aos betas

**O erro:** o momento e os betas liam a série de preços do provedor sem as correções que já valiam para o retorno trimestral. O caso documentado é o GPA, na cisão de março de 2021. Não era um caso isolado: cerca de 2.000 linhas tinham uma janela corrigida no histórico do beta.

**A regra:**
- quando o Yahoo diverge mais de 5 pp da série B3 do mesmo ticker nas mesmas datas, vale o mês da B3; o mesmo vale para os meses de janelas corrigidas para a própria série B3;
- os meses das outras janelas corrigidas ou suspensas (documentais, de sucessão, de OPA e as suspensões) saem do beta. Neles a B3 não é evidência suficiente: a conferência mostra até 4,8 pp de diferença contra a reconstrução documental;
- o momento recebe o fator da janela corrigida, ou fica nulo quando a janela é cortada pelo intervalo do momento.

O detalhe está no [LEIA_ME da formação v12.2](../../audits/formacao_v12_2_20261017/LEIA_ME.md).

**Na base:**
- 2.416 linhas mudam de momento ou beta (marca `sinal_mercado_ajustado`, cenário `sem_sinal_mercado_ajustado`);
- 233 momentos e 9 betas ficam nulos, e o conjunto mercado perde 227 linhas;
- os retornos ajustados por CAPM e FF3 seguem os betas novos; o retorno da janela não muda.

**GPA, formação de 30/06/2021:** o momento passa de 341% para 88% e o beta CAPM de 1,06 para 0,57.

### 2. Capitalização conciliada ([ff3_capitalizacao](../../audits/didatico_v12_2_20261017/ff3_capitalizacao/conciliacao.csv))

As 7 linhas em que o FF3 difere da composição do capital da CVM foram classificadas uma a uma. A evidência é a negociação das classes na COTAHIST e os documentos de cada classe.

| Classificação | Linhas | Casos |
|---|---:|---|
| Explicada: evento de capital posterior ao documento da CVM | 5 | Telefônica 12/2020 (PN convertidas em ON); Eletrobras/AXIA 12/2025 (classe PNC); Copel 12/2025 (PN convertidas, preço defasado); Localiza 12/2025 e Cyrela 03/2026 (PN novas) |
| Corrigida: erro do FF3 | 1 | Copel 03/2026, dupla contagem das PN convertidas. O valor de mercado passa de R$ 71,8 bilhões para R$ 45,8 bilhões (Δln = −0,45) |
| Sem efeito | 1 | Cyrela 12/2025: a linha não usa a classe divergente |

**Sensibilidade da regressão** do conjunto mercado ([sensibilidade_regressao.csv](../../audits/didatico_v12_2_20261017/ff3_capitalizacao/sensibilidade_regressao.csv)). Variantes:
- a v12.2;
- a Copel com o valor errado;
- os valores implícitos nos documentos da CVM nas 7 linhas;
- a base sem as 7 linhas.

Entre elas, o t de `ln_me`, de B/M e do ROA só muda na terceira casa decimal. As 5 linhas explicadas têm a marca `capitalizacao_pos_documento` e o cenário que as retira.

## Escolhas metodológicas

### 3. Históricos curtos ([historico_curto](../../audits/didatico_v12_2_20261017/historico_curto/resultado.json))

**A regra:** a companhia entra numa data depois de 4 formações anteriores elegíveis, uma contagem conhecida na formação. **Não há mínimo de observações finais.** Esse número depende do futuro: do fim da negociação ou do fim da janela da pesquisa.

**Consequência:**
- 134 das 320 companhias têm menos de 20 linhas; somam 1.482 linhas;
- 31 têm menos de 8.

**Por que é assim:** exigir um mínimo de observações finais seleciona pela sobrevivência. Os modelos não precisam de séries longas por empresa:
- o MQO com efeito de data e o Fama-MacBeth usam o corte transversal;
- os erros-padrão são agrupados por companhia;
- nos efeitos fixos de companhia, as séries curtas pesam pouco.

**Na previsão,** o mínimo é sempre contado com o histórico conhecido em cada data:
- no treino conhecido até t (mínimos 0, 16 e 20 da estimação);
- ou pela nova coluna `prior_eligible_formations`, a contagem da maturação na data.

**Comparação:** t do ROA, dependente retorno.

| Amostra | Linhas (básico) | MQO com efeito de data | Fama-MacBeth | Efeitos fixos |
|---|---:|---:|---:|---:|
| Principal | 9.317 | 2,87 | 2,54 | −0,73 |
| Ex post, ≥ 8 observações | 9.183 | 2,89 | 2,68 | −0,65 |
| Ex post, ≥ 20 observações | 7.835 | 2,17 | 2,34 | −0,58 |
| Ex ante, ≥ 8 formações anteriores | 8.091 | 2,69 | 2,40 | −0,87 |
| Ex ante, ≥ 16 formações anteriores | 5.871 | 1,42 | 1,41 | −0,97 |

- **Com os mínimos ex post e com o mínimo ex ante de 8:** o ROA continua significativo no corte transversal.
- **Com o mínimo ex ante de 16:** a amostra cai a 63% e se concentra nas companhias mais antigas e no período final, e o ROA perde significância.

**Fora da amostra:** nenhuma das três regras supera a média histórica.

### 4. Cobertura ([cobertura](../../audits/didatico_v12_2_20261017/cobertura/resultado.json))

A amostra é a maior possível dentro do universo documentado e das regras vigentes. Isso não equivale a um censo da B3.

**Rumo Logística (CVM 23450) como emissora própria:** avaliada e não incluída.
- Ela tem documentos próprios de 2014 ao 3T16, e o RUMO3 negocia de 01/04/2015 a 10/03/2017.
- O teto é de **3 linhas** (formações de 06, 09 e 12/2016), 0,03% da base.
- Nenhuma tem 4 formações anteriores próprias. Só entrariam com uma regra nova de antecessora (ALL > Rumo Logística > Rumo S.A.), uma rodada contábil e uma correção de sucessão.

## Estimação ([data/audits/estimacao_v12_2_20261017](../../audits/estimacao_v12_2_20261017))

Os modelos são os da v12. Há duas amostras a mais: `sem_sinal_mercado_ajustado` e `sem_capitalizacao_pos_documento`.

**Básico e ampliado:** idênticos à v12.1 com o retorno e o excesso; o ROA tem t de 2,87 no MQO e de 2,54 no Fama-MacBeth. Com CAPM e FF3, mudam só na segunda casa, porque os betas mudaram.

**Conjunto mercado, dependente retorno:**
- o momento continua positivo (t de 3,33 no MQO; era 3,52);
- o tamanho de mercado fica mais negativo (t de −2,41 no MQO e −7,83 nos efeitos fixos; eram −1,75 e −7,26);
- o beta continua sem significância;
- o ROA tem t de 1,91 no MQO (era 2,37).

**Fora da amostra:**
- nenhuma especificação da amostra completa supera a média histórica;
- na mesma amostra, as regressoras de mercado continuam piorando a previsão do ampliado (Diebold-Mariano p ≈ 0,04 no MQO agrupado; era 0,03);
- só na amostra `sem_sinal_mercado_ajustado`, que retira as 2.416 linhas de companhias com eventos corrigidos, o Fama-MacBeth com mínimo de treino tem R² fora da amostra levemente positivo (até 0,55%). Isso é seleção da amostra, não um resultado da principal.

## Arquivos

Os mesmos da v12.1. O `abrir_no_gretl.inp` roda sem erro ([saida_gretl.txt](saida_gretl.txt)) e traz as contagens e os filtros das marcas novas e do histórico ex ante. A planilha de leitura é a [BASE_ESTUDO_MESTRADO_v12_2.xlsx](../../../BASE_ESTUDO_MESTRADO_v12_2.xlsx).

## Limitações que continuam

- **Meses antes de 2010:** entram nos betas de 60 meses das primeiras formações, sem série B3 de referência.
- **Limiares:** os de 5 pp e de 1% da propagação são escolhas metodológicas.
- **Hipóteses contábeis e alertas:** os da v12.1 e da v12 continuam marcados, cada um com o seu cenário, entre eles:
  - individual presumido, TTM de trimestres aceitos e continuidade sem ponte;
  - primeira versão ausente;
  - alertas de janela e de comparabilidade.
- **Fim do NEFIN:** os fatores acabam em 03/07/2026, e as 210 janelas de 30/06/2026 ficam sem retorno ajustado.
- **Cobertura:** não está demonstrado que esta seja a maior amostra possível de toda a B3.
