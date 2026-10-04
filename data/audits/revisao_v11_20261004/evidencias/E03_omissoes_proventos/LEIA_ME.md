# E03 — Omissões de proventos em dinheiro pelo Yahoo

Revisão v11, 04/10/2026. Evidência somente leitura: nada fora desta pasta foi alterado.

## O que foi feito

1. **Série B3 reconstruída** (`serie_b3_v11.py`). Usa a COTAHIST do mercado à vista com todos os papéis e as linhagens dos candidatos da formação v9: ticker atual e antecessores, com os pregões do antigo valendo até o primeiro pregão do novo. Os proventos vêm das duas coletas da B3, ligados por todos os códigos de 4 letras da companhia; ELET e AXIA, por exemplo, ficam ligados à mesma Eletrobras. A regra é a das séries oficiais.
2. **Métricas** (`metricas.py`). Cobrem as 8.857 janelas Yahoo de `retornos_formacao.parquet`. Nas 23 corrigidas na v9, o lado Yahoo vem do valor original. Para cada pregão de (entrada, saída] a varredura calcula:
   - o fator implícito do Yahoo, `ln(ajustado/fechamento)`;
   - o provento da B3, `−ln(1 − D/P)`;
   - a diferença diária entre as duas séries ajustadas.
3. **Classificação e critérios** (`varrer_omissoes.py`). Cada janela com provento B3 recebe uma classe de omissão: total, parcial ou nenhuma. Em seguida a varredura aplica os seis critérios fechados.
4. **Fonte primária da JHSF3** (`fonte_jhsf3.py`). Os metadados vêm do índice IPE 2014 já baixado pelo E15 (leitura local). Do RAD/CVM foi baixado um único documento: a ata do CA de 07/11/2014.
5. **As 47 e as 13** (`listas_v11.py`) e **o resultado** (`gravar_resultado.py`).

## Critérios fechados (todos mecânicos, tolerância 1e-6 em log)

| | Critério |
|---|---|
| C1 | O evento está registrado pela B3, uma vez por código, e a série o soma uma vez. |
| C2 | A COTAHIST traz a marca ex da letra do provento e a mudança do número de distribuição no mesmo pregão. |
| C3 | O fechamento pré-ex informado pela B3 é igual ao da COTAHIST no pregão anterior. |
| C4 | O fator do Yahoo fica constante no trecho do evento. |
| C5 | O resíduo em log da janela, depois de somar os proventos omitidos, é ≤ 1e-6. |
| C6 | A série inteira foi conferida: **C6a**, a série B3 vem da COTAHIST, com um segmento, sem quebra e com todas as marcas explicadas; **C6b**, o Yahoo é igual à B3 fora dos trechos de evento. |

A formação também exige volume B3 nas duas pontas.

**Decisão:**

- **corrigir:** omissão total com os seis critérios atendidos;
- **corrigir por fonte primária:** quando só o C6b falha e um documento oficial confirma o valor e a data ex (CPFE3, MEAL3, TAEE11 do E15 e JHSF3 daqui);
- **manter com alerta:** os demais casos.

## Resultado (conferido)

| | Janelas |
|---|---:|
| Janelas Yahoo | 8.857 |
| Com provento em dinheiro da B3 na janela | 3.165 |
| Sem omissão | 2.974 |
| Omissão total | 43 |
| Omissão parcial | 148 |
| **Corrigir** | **15** (11 mecânicas e 4 por fonte primária) |
| Já corrigidas na v9 | 11 |
| Manter com alerta | 165 (20 totais e 145 parciais) |

As 15 correções estão em `correcoes_omissoes.parquet`, no formato de `load_return_corrections`, com `correction_type = b3_series`:

| Janela | Yahoo | Série B3 |
|---|---:|---:|
| AXIA3 31/03/2012 | −17,89% | −10,58% |
| TAEE11 30/06/2014 | −1,61% | 4,20% |
| JHSF3 30/09/2014 | −34,02% | −33,77% |
| POMO3 31/12/2014 | −35,00% | −33,24% |
| POMO3 31/03/2015 | 0,00% | 1,15% |
| KLBN4 31/03/2017 | 6,49% | 6,90% |
| MEAL3 30/06/2017 | 48,02% | 52,43% |
| NATU3 30/09/2017 | 5,45% | 6,06% |
| MEAL3 31/12/2018 | −5,89% | 3,30% |
| SLCE3 31/03/2020 | 6,64% | 8,29% |
| PNVL3 30/06/2023 | −9,23% | −8,85% |
| CPFE3 31/03/2025 | 6,13% | 14,30% |
| CPLE3 31/03/2025 | 22,61% | 27,42% |
| MOTV3 31/03/2025 | 18,47% | 19,93% |
| SAUD3 31/03/2025 | 13,56% | 15,14% |

**Autoconferência.** As funções da própria formação aplicam as 15 linhas aos retornos sem correções. O resultado é igual ao retorno B3, com `status = observed`, e as 15 entram junto das 23 da v9 sem chave repetida (38 no total).

`load_return_corrections` carrega o parquet entregue direto, inclusive com a coluna extra `correction_type`, que o `correcoes.parquet` da v9 não tem. A diferença máxima entre o retorno aplicado e o da B3 é 0.

**Janelas citadas na tarefa.**

- **CPFE3, MEAL3 e TAEE11:** corrigir, pela fonte primária do E15. A MEAL3 2018 e a TAEE11 têm C6 falso só no lado Yahoo. Na TAEE11, o fechamento do Yahoo na véspera do ex já vem rebaixado: R$ 19,67 contra R$ 20,84 da COTAHIST em 26/09/2014.
- **NATU3 30/09/2017:** corrigir, com os seis critérios. JCP de R$ 0,1818967, ex em 26/12/2017; diferença de 0,60 pp.
- **JHSF3 30/09/2014:** corrigir, por fonte primária. A ata do CA de 07/11/2014 traz:
  - dividendos intermediários de R$ 5.000.000,00, ou R$ 0,011570416 por ação, igual ao registro da B3;
  - posição de 07/11/2014, ex a partir de 10/11/2014 e pagamento em 19/11/2014.

  C1 a C5 valem (resíduo de 2,6e-7). C6b falha por 5 barras do Yahoo fora da COTAHIST que voltam, por exemplo R$ 2,98 contra R$ 3,00 em 07/11/2014.
- **AXIA3 31/03/2012** (ELET3 na época) não é a janela de 30/09/2025 cuja suspensão foi aprovada (E02).

**As 47 recuperações temporais:**

- 10 já usam a série B3;
- das 37 janelas Yahoo, 21 não têm provento na janela, 15 refletem o provento e 1 tem omissão parcial: NATU3 30/06/2014, com 0,85 pp, mantida com alerta.

**As 13 falsas ausências:** nenhuma tem provento na janela, então não há omissão possível (`listas_v11_47_13.csv`).

## Datas

- O retorno corrigido é conhecido na saída da janela (`return_known_date` = `exit`). O provento nunca entra na formação.
- `data_disponibilidade_evidencia`:
  - nas correções mecânicas, é a data ex, quando o registro da B3 e a marca da COTAHIST já existem;
  - nas correções por fonte primária, é a data do documento: 29/04/2025 (CPFE3), 28/01/2019 (MEAL3), 26/09/2014 (TAEE11) e 07/11/2014 (JHSF3).

## Limitações e pendências

- **Candidatas à rota de fonte primária.** Dez omissões totais falham só em C6b e continuam com o Yahoo:
  - VALE3 2011;
  - KEPL3 2012, SAPR4 2012 (×2) e BRAP4 2012;
  - LEVE3 2013 (×2), MULT3 2013 e DXCO3 2013;
  - ABEV3 2025.
- **Diferença além do provento** (C5): LREN3, PETR3, SAUD3 2014, EVEN3 e HYPE3. Fica para o E14.
- **C1 falso:** CLSC4 (×2) e EUCA4 2011.
- **Fora do escopo:**
  - BRAP3 2011 está sem volume B3 numa ponta;
  - OIBR3 2012 está sem retorno B3 comparável.
- **Contagem do plano.** O plano citava "17 de 1 a 5 pp". A varredura acha 23 omissões totais nessa faixa (15 na base v9) e 28 parciais. As 17 não foram reproduzidas.
- **Divergências de preço.** Seis das 13 falsas ausências têm divergência de preço acima de 1 pp, sem provento na janela. Isso é tema do E14.
- **Omissões parciais.** Ficam com o Yahoo e alerta. As cinco que se sobrepõem ao E04 são decididas lá.
- **Arquivos intermediários.** `tmp/` (61 MB) guarda os intermediários reprodutíveis: série B3, grade diária e métricas.

## Fontes

- `fontes.json`: um documento baixado nesta pasta, a ata da JHSF de 07/11/2014 (RAD/CVM, protocolo 445182, sha256 `639a4ebb…`).
  - O RAD responde com `content-type: text/html`, mas o arquivo é um PDF: começa com `%PDF-1.5`.
  - O texto foi extraído com `pdftotext` (`textos/`) e conferido em `fonte_jhsf3.json`.
- Os demais insumos são locais:
  - COTAHIST v11;
  - `eventos_b3_20261002` e `eventos_b3_recuperadas_20261003`;
  - Yahoo `precos_yahoo_20261003`;
  - formação v9;
  - índice IPE 2014 do E15 (sha256 `ec6ac4b2…`).

## Como reexecutar (da raiz do projeto, P314)

```
python data/audits/revisao_v11_20261004/evidencias/E03_omissoes_proventos/fonte_jhsf3.py
python data/audits/revisao_v11_20261004/evidencias/E03_omissoes_proventos/varrer_omissoes.py
python data/audits/revisao_v11_20261004/evidencias/E03_omissoes_proventos/listas_v11.py
python data/audits/revisao_v11_20261004/evidencias/E03_omissoes_proventos/gravar_resultado.py
```

O script `varrer_omissoes.py` roda `metricas.py`. Ele refaz `tmp/serie_b3_v11.parquet` só se o arquivo faltar.
