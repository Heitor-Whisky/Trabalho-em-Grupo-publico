# Formação v12.2 (17/10/2026)

A formação v12.2 é a [formação v12.1](../formacao_v12_1_20261017/LEIA_ME.md) com as correções de eventos propagadas aos sinais de mercado e a capitalização da Copel corrigida. Responde aos itens 1 e 2 da [auditoria independente da v12.1](../auditoria_independente_v12_1_20261017/RELATORIO_AUDITORIA_V12_1.md).

O resto não muda:
- instrumentos, janelas e retornos (`retornos_formacao` é idêntico);
- contabilidade;
- correções de retorno.

## O problema

As correções de retorno valiam para a janela trimestral. O momento e os betas, porém, liam a série do provedor sem elas.

O caso documentado é o GPA: a cisão da ASAI em março de 2021 fica como um salto artificial de +202% no mês, no Yahoo.

O problema não era só esse caso. Cerca de 2.000 linhas da base tinham uma janela corrigida ou suspensa no histórico de 60 meses do beta, e 676 no momento.

## A regra (`market_signals.event_corrections`, em [preparar_formacao_v12_2.py](preparar_formacao_v12_2.py))

1. **Reconstrução pela série B3.** Num mês de um papel do Yahoo, quando a série de retorno total da B3 do mesmo ticker tem as mesmas duas datas num só segmento de ajuste, vale o retorno da B3 se:
   - os dois diferem mais de **5 pp**; ou
   - o mês está só em janelas que a formação corrigiu para a série B3 (`b3_series`), cuja correção é essa mesma série.

   A comparação Yahoo × B3 achou 113 meses com mais de 5 pp de diferença fora das janelas já corrigidas. São casos semelhantes ao do GPA que nenhuma correção trimestral cobria; um exemplo é o provento no primeiro pregão do trimestre, que fica entre duas janelas.
2. **Restrição.** Os demais meses de janela corrigida ou suspensa do mesmo papel saem da regressão do beta, qualquer que seja a série B3. Isso vale para correções documentais, de sucessão, de OPA e para as suspensões, quando a correção é material (|ln k| > **1%**, com k = (1 + corrigido) / (1 + provedor) na janela) ou k é desconhecido.

   Nesses tipos, a correção existe porque a série não captou o evento (cisão, direitos), então a B3 não serve de evidência. A [conferência](conferencia_reconstrucao.json) mostra que, nas 6 janelas documentais em que a B3 teria sido usada, ela difere da reconstrução documental em até 4,8 pp (mediana de 1,7 pp). Nas 100 janelas `b3_series`, a série B3 reproduz a correção sem diferença.

   O beta continua exigindo 24 meses. O momento recebe o fator k quando a janela inteira está no intervalo [m−12, m−1] e k é conhecido; nos outros casos, fica nulo.

Os dois limiares (5 pp e 1%) e a separação por tipo de correção são escolhas metodológicas. O código fica desligado por padrão, e as formações v12 e v12.1 se reproduzem sem ele.

**Séries de referência:** todas as construções B3 do projeto (277, recuperadas, v11, sucessões, Fictor, Smiles, v12 e v12.1).

**Testes:** `tests/test_market_signals_events.py` usa uma série sintética e confere três situações:
- uma janela corrigida: o momento recebe k e os 3 meses saem do beta;
- uma janela suspensa no fim do intervalo: o momento fica nulo;
- um mês divergente: o retorno da B3 substitui o do Yahoo.

## Capitalização

O valor de mercado vem de [ff3_capitalizacao_v12_2_20261017](../../research/ff3_capitalizacao_v12_2_20261017/corrigir.py). É a cópia congelada do FF3 com uma correção: na Copel, em 02 e 03/2026, o FF3 contava duas vezes as PN convertidas em ON.
- As ON da DFP 2025 já incluem as PN convertidas.
- O FF3 somava ainda as PN do ITR 3T25, ao preço da ON.
- Resultado: o valor de mercado de 31/03/2026 passa de R$ 71,8 bilhões para R$ 45,8 bilhões.

## Trava contra a v12.1 ([comparar_formacao_v12_2.py](comparar_formacao_v12_2.py), [trava_formacao_v12_2.json](trava_formacao_v12_2.json))

- Os retornos são idênticos.
- No painel de formação, só mudam as colunas dos sinais e o `market_value` da Copel em 31/03/2026.
- Em 2.833 linhas de 147 companhias, o momento ou o beta muda.

**Efeito no momento:**

| Momento | Linhas da formação |
|---|---:|
| Ajustado pela série B3 mensal | 456 |
| Ajustado pelo fator da janela corrigida | 168 |
| Restrito (nulo) | 289 |

**Efeito no beta:** 5.949 meses-linha substituídos pela B3 e 6.669 excluídos; 15 betas ficam nulos por falta de 24 meses.

**GPA** ([gpa_v12_2.csv](gpa_v12_2.csv)):

| Formação | Momento v12.1 | Momento v12.2 | Beta CAPM v12.1 | Beta CAPM v12.2 | Sensibilidade da auditoria |
|---|---:|---:|---:|---:|---:|
| 30/06/2021 | 341,2% | 88,4% | 1,06 | 0,57 | 0,63 |
| 30/09/2021 | 222,6% | 37,8% | 1,17 | 0,66 | 0,72 |
| 31/12/2021 | 137,0% | 1,2% | 1,25 | 0,72 | 0,78 |

A sensibilidade da auditoria trocava só o retorno de março de 2021 pela convenção documental. A regra da v12.2 tira do beta os meses da janela corrigida e usa a B3 nos outros meses divergentes.

Ela também alcança um segundo evento do GPA, em 2023 (separação do Éxito): o momento de 09/2023 fica nulo e o de 12/2023 a 06/2024 é ajustado.

## Limitações

- **Meses antes de 2010:** os betas de 60 meses alcançam 2008, mas não há série B3 de referência antes de 2010; esses meses ficam como o Yahoo os entrega.
- **Correções imateriais:** as janelas com |ln k| ≤ 1% não mudam a série mensal.
- **Um mês só:** a reconstrução vale mês a mês e depende de a B3 ter as mesmas datas num só segmento.
- **Janelas que alcançam o mês seguinte:** as janelas terminam no primeiro pregão depois do trimestre. Por isso o quarto mês também conta como mês da janela; é um tratamento conservador.

## Como rodar (da raiz)

```
python data/research/ff3_capitalizacao_v12_2_20261017/corrigir.py
python data/audits/formacao_v12_2_20261017/preparar_formacao_v12_2.py
cd data/audits/formacao_v12_2_20261017 && python -m marketdata formation formacao_v12_2.json && cd -
python data/audits/formacao_v12_2_20261017/comparar_formacao_v12_2.py
python data/audits/formacao_v12_2_20261017/conferir_reconstrucao.py
```
