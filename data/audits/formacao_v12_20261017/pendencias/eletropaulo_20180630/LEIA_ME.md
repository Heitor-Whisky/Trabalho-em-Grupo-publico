# Pendência: Eletropaulo (BR_CVM_014176), formação 30/06/2018

Formação v12, 17/10/2026. Nada fora desta pasta foi alterado.

## Decisão

**Corrigir a janela com reconstrução documental (`correction_type = documental`), pela regra e pela fórmula do E10 da revisão v11** (subscrições pelo preço observado dos direitos).

| Campo | Valor |
|---|---|
| Janela (3 meses) | entrada 02/07/2018, saída 01/10/2018, `ELPL3.B3` |
| Estado na v11.2 e na trava v12 | `adjustment_break_in_window` |
| Entrada | R$ 40,26 (fechamento bruto, R$ 4.569.322 de volume) |
| Saída | R$ 26,85 × 1 + 0 de proventos + 0,201911410043 × R$ 0,05 (ELPL1, 23/08/2018) = R$ 26,86009557 (R$ 309.600 de volume) |
| **Retorno proposto** | **−33,2834 %** (sem o direito: −33,3085 %) |
| Ibovespa na janela | +7,94 %; excesso −41,22 % |

A linha está em [correcao_proposta.parquet](correcao_proposta.parquet). O esquema e a ordem das colunas são os de `correcoes_v11_2.parquet` e de `correcoes_retorno_v12.parquet`.

**Efeito esperado: +1 linha na base.** Na v11.4, a linha 30/06/2018 só sai por motivo de retorno (`instrument_or_return_unavailable`, `invalid_prices_or_dates`). As formações vizinhas (31/03 e 30/09/2018) estão na principal. Isso vale se a v12 não mudar outro filtro desta linha. O número final sai da rodada da fase 5.

## Origem da pendência

- O E20 da v11.2 recuperou a liquidez desta formação (de `below_threshold`, ELPL3 com presença 0,834, para 1,000 pela regra `successor_listed_before`). Com isso, a janela passou a existir.
- O E10, que trata as quebras por subscrição, rodou sobre a formação v9, em que esta formação não existia. Por isso a quebra nunca foi avaliada. A auditoria independente da v11.2 (`RELATORIO_AUDITORIA_V11_2.txt`, seção 6) a deixou como "quebra de ajuste sem retorno validado", não como suspensão.

## O que está na janela

**1. A quebra é a subscrição.** A série B3 do ELPL3 tem uma única quebra na janela:
- data: 01/08/2018;
- marca ex S, `spinoff_or_subscription`;
- segmento de ajuste 0 → 1; distribuição na COTAHIST 130 → 131.

Ela vem do aumento de capital por subscrição privada aprovado na RCA de 26/07/2018:
- R$ 1,5 bi, por capitalização dos créditos de AFAC da Enel;
- 33.171.164 ações a R$ 45,22;
- data com 31/07/2018, ex a partir de 01/08/2018;
- **0,201911410043 nova ação por ação** (Aviso aos Acionistas de 27/07/2018, item 5.2). É igual aos 20,19114100430 % do suplemento da B3.

O direito ELPL1 (DIR ORD NM, BRELPLD02OR2) negociou de 02/08 a 23/08/2018: 16 pregões e 374 negócios. O último fechamento foi R$ 0,05 (15 negócios, COTAHIST_A2018.ZIP linha 371402). O direito estava muito fora do dinheiro: subscrição a R$ 45,22 contra a ação a cerca de R$ 30.

**2. Não há saída por OPA na janela.**
- O leilão de 04/06/2018 foi a OPA voluntária de aquisição de controle. A Enel comprou 73,4 % a R$ 45,22.
- Pelo art. 32-A da ICVM 361, a Enel ficou obrigada a comprar as ações remanescentes pelo mesmo preço, mais Selic, por 30 dias. Os pedidos iam até 04/07/2018. As compras foram pagas em 27/06, 06/07 e 13/07/2018, e a Enel chegou a 93,3 % (comunicados abaixo).
- O papel continuou listado e negociado, com volume B3 nas duas pontas. A OPA de saída é a de 2019 (leilão 21/11/2019), já corrigida com `opa_cash_exit` na formação 30/09/2019 (E08).
- `opa_cash_exit` não se aplica: ele pressupõe ação retirada do mercado e saída pelo preço pago em dinheiro, e aqui a saída é um fechamento negociado.

**Fato a registrar, sem efeito na regra.** A entrada (02/07/2018, R$ 40,26) cai nos últimos dias do prazo da obrigação de compra (até 04/07/2018, a R$ 45,22 + Selic). A queda de 02/07 a 06/07 (R$ 40,26 → R$ 32,37) é o fim desse piso.

- Pela convenção da base (comprar e manter o papel), o retorno é o do papel, e o direito opcional de vender à Enel não entra.
- Se o pesquisador quiser isolar a linha, o precedente de marca por janela é `janela_apos_cancelamento_registro` (inputs.row_flags e scenario_flags). Esta pasta não cria essa marca.

**3. Não há outros eventos.**
- Nenhum provento do ELPL em 2018: `cash_ELPL_1.json` não tem datas de 2018, e `cash_per_share` é zero na janela.
- Nenhum evento em ações e nenhuma outra marca ex na janela.

## As cinco condições do E10

O detalhe está em [resultado.json](resultado.json).

| Condição | Valor | Resultado |
|---|---|---|
| 1. O direito negociou até a saída | ELPL1 até 23/08/2018, antes da saída. O "desvio" do E10 (direito ainda negociado na saída) não se aplica | ok |
| 2. Fora do piso | R$ 0,05 é 5 tiques; um tique × proporção ÷ entrada = 0,0050 pp, abaixo de 1 pp | ok |
| 3. Proporção em documento da CVM | Aviso 634167, item 5.2: "Cada 1 (uma) ação ordinária conferirá ao seu titular o direito à subscrição de 0,201911410043 nova ação ordinária" | ok |
| 4. Tique × proporção ÷ véspera ≤ p95 do \|retorno anormal\| | 6,94e-05 contra 0,0837 (250 pregões antes do ex, contra o ^BVSP, sem dias com evento ou quebra) | ok |
| 5. Nenhuma outra quebra sem valor | uma quebra só, `spinoff_or_subscription` com S, sem C/D/J/R/B/G; dois segmentos; razão de ações 1 | ok |

**Datas.** A evidência está disponível desde 27/07/2018 (Data_Entrega do IPE), dentro da janela e antes do ex. O retorno é conhecido na saída (01/10/2018).

## Verificação

[verificar.py](verificar.py) grava [verificacao.json](verificacao.json), com `tudo_ok: true`.

- **Recálculo independente.** Usa só a COTAHIST à vista v11 e a proporção relida do texto do aviso. Dá o mesmo retorno (diferença < 1e-12).
- **Esquema.** É idêntico ao de `correcoes_v11_2.parquet` e ao de `correcoes_retorno_v12.parquet` (329 linhas). A chave não está na v12.
- **Aplicação pelo programa.** `marketdata.services.formation_panel.apply_return_corrections`, só importado e com `strict=True`, aplica as correções da v12 mais esta linha às 61 janelas da Eletropaulo na trava v12.
  - A janela de 30/06/2018 passa de `adjustment_break_in_window` para `observed`, com −33,2834 %, e `technical_available` vira true.
  - As outras janelas da companhia não mudam.
  - Todas as checagens do programa passam: datas, símbolo, volumes, razão dos valores e chave repetida.
  - O processo rodou com `-B` (sem `__pycache__` em `marketdata/`).

## Para aplicar na fase 5

Acrescentar a linha de `correcao_proposta.parquet` a `correcoes_retorno_v12.parquet`, que passa de 329 a 330 linhas, antes da rodada da formação/base. Esta pasta não altera esse arquivo.

## Fontes

Os documentos são do RAD/ENET da CVM, baixados em 17/10/2026 por [baixar_lote.py](baixar_lote.py) e [baixar.py](baixar.py).
- Cada um está em [fontes.json](fontes.json), com URL, sha256, bytes, tipo conferido e data de disponibilidade (Data_Entrega do IPE).
- O índice usado é `ipe_cia_aberta_2018.zip` do E08 (sha256 `8bc30f64ec4e2b2e…`), recortado em [ipe_eletropaulo_2018.csv](ipe_eletropaulo_2018.csv).
- Os textos em `textos/` vêm de `pdftotext -enc UTF-8 -layout` (Git Bash/mingw64).

| Documento | Protocolo | Entrega | sha256 (16) |
|---|---|---|---|
| FR resultado do leilão (art. 32-A, 30 dias) | 626969 | 2018-06-04 | 011a1ec9ec3e9200 |
| CM ações remanescentes (até 22/06, 76,2 %) | 630444 | 2018-06-27 | 3a00a174f5988bbb |
| CM ações remanescentes (23/06 a 02/07, 87,8 %) | 631766 | 2018-07-06 | cc86160dbbf8670c |
| CM ações remanescentes (03 e 04/07, fim do prazo, 93,3 %) | 632893 | 2018-07-13 | 9bf5ae9598224fdf |
| FR aumento de capital | 634131 | 2018-07-26 | 1d78e342afd36dc0 |
| Aviso: comunicação sobre aumento de capital (anexo 30-XXXII) | 634166 | 2018-07-27 | 2efd999648e061c5 |
| **Aviso aos Acionistas: aumento de capital (item 5.2, proporção)** | 634167 | 2018-07-27 | 2050af16e8bd777e |
| Aviso rateio de sobras | 640084 | 2018-09-04 | a30dfa4ba402db23 |
| Aviso fim do período de sobras | 642189 | 2018-09-18 | 87ade95557e1c588 |

**Dados do repositório (só leitura)**, com o sha256 completo em `resultado.json`:
- trava v12 `resultado_trava/retornos_formacao.parquet` (4922235…);
- `candidatos/series_b3_formacao_v12.parquet` (4cde0ef…);
- `serie_b3_20261002/series_b3.parquet` (5113dbe…);
- `precos_yahoo_20261003/precos.parquet` (294be9d…);
- `COTAHIST_VISTA_2018.parquet` (7aedbed…);
- `supplement_ELPL.json` (051dd03…) e `cash_ELPL_1.json` (7e0e7dd…);
- `correcoes_v11_2.parquet` (ed7a959…).

## Como rodar (da raiz)

```
python data/audits/formacao_v12_20261017/pendencias/eletropaulo_20180630/baixar_lote.py      # idempotente; já feito
pdftotext -enc UTF-8 -layout <fontes/X.pdf> <textos/X.txt>                                  # um por PDF
python data/audits/formacao_v12_20261017/pendencias/eletropaulo_20180630/reconstruir.py
python -B data/audits/formacao_v12_20261017/pendencias/eletropaulo_20180630/verificar.py
```

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `correcao_proposta.parquet` | a linha da correção (sha256 22659b663bd1d4b4…) |
| `resultado.json` | números, condições do E10 e sha256 das entradas |
| `verificacao.json` | recálculo e aplicação pelo programa |
| `precos_janela.csv` | série B3 do ELPL3 na janela |
| `direito_elpl1.csv` | pregões do ELPL1 na COTAHIST, com linha e sha256 |
| `fontes/`, `textos/`, `fontes.json`, `ipe_eletropaulo_2018.csv` | documentos da CVM |
