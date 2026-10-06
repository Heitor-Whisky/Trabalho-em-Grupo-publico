# E20: conversões de PN em ON com a ON já negociada antes da troca

Revisão v11.2, 05/10/2026. O resultado completo está em [resultado.json](resultado.json). Nada fora desta pasta foi alterado.

## Escopo

A varredura (b) do E19 achou três conversões de PN em ON que a v11.1 não ligou. Nelas, a ON já existia e negociava pouco antes da troca:

| Caso | Companhia | Troca | Formações da v11.1 sem instrumento depois da troca |
|---|---|---|---|
| E20-01 | Ultrapar (BR_CVM_018465) | UGPA4 (PN), último pregão 16/08/2011 → UGPA3 (ON) a partir de 17/08/2011 | 2011-09-30 a 2012-06-30 |
| E20-02 | Eletropaulo (BR_CVM_014176) | ELPL4 (PN), último pregão 24/11/2017 → ELPL3 (ON) a partir de 27/11/2017 | 2017-12-31 a 2018-06-30 |
| E20-03 | GPA (BR_CVM_014826) | PCAR4 (PN), último pregão 28/02/2020 → PCAR3 (ON) a partir de 02/03/2020 | 2020-03-31 a 2020-12-31 |

O E08 da revisão v11 tinha classificado as três como "sucessão de código, não é saída" e deixado o tratamento para a continuidade de instrumento (itens E08-018465-2011-06-30, E08-014176-2017-09-30 e E08-014826-2019-12-31). O E20 faz esse tratamento.

**Regra nova de liquidez** (o programa vai implementá-la):
- a partir da data da sucessão, a liquidez da ON é medida com os pregões da PN antes da data e com os da ON depois;
- antes da data, a ON continua com os próprios pregões.

Por isso cada caso precisa de data da sucessão e proporção documentadas. A regra do `montar_volumes.py` ("antigo até o primeiro pregão do novo") não serve: ela cortaria a PN no primeiro negócio esparso da ON. Esses primeiros negócios foram em 03/03/2010 (UGPA3), 06/01/2010 (ELPL3) e 08/03/2010 (PCAR3), o que eliminaria a PN.

## O que foi feito

1. **Documentos.**
   - [extrair_ipe.py](extrair_ipe.py) baixa os índices IPE da CVM de 2011, 2017, 2019 e 2020 e recorta as três companhias, de 240 dias antes a 60 dias depois da troca ([ipe_casos_e20.csv](ipe_casos_e20.csv)).
   - [baixar_lote.py](baixar_lote.py) baixa 26 documentos do RAD/ENET: fatos relevantes, atas de AGE e AGESP, avisos e comunicados.
   - Os três fatos relevantes principais (protocolos 299526, 587312 e 740566) foram baixados de novo pelos links do E08. Os bytes são idênticos: mesmo sha256, mesma URL e mesma data de disponibilidade. O campo `conferencia_e08` de [fontes.json](fontes.json) registra a comparação.
   - Tudo fica em `fontes/`, com URL, sha256, bytes, tipo conferido pelos bytes, data de consulta e data de disponibilidade (a `Data_Entrega` do IPE).
   - [extrair_textos.py](extrair_textos.py) confere os sha256 e grava `textos/` com `pdftotext -layout`.
   - [baixar.py](baixar.py) é cópia do E19.
2. **Cotações e decisões** ([analisar_decidir.py](analisar_decidir.py)).
   - Fonte: COTAHIST à vista v11, mercado 010, BDI v2, uma linha por código e pregão, como no E19.
   - Arquivos brutos `COTAHIST_A<ano>.ZIP` de 2011, 2017, 2018, 2019 e 2020, com sha256 conferido com o manifest. Cobrem todos os mercados, 40 pregões de cada lado da troca, e incluem as três janelas de retorno inteiras.
   - Saídas:
     - [juncoes.csv](juncoes.csv), [pregoes_juncoes.csv](pregoes_juncoes.csv), [negocios_on_antes.csv](negocios_on_antes.csv) (todos os negócios da ON antes da troca) e [cotahist_bruto_juncoes.csv](cotahist_bruto_juncoes.csv);
     - [liquidez_formacoes.csv](liquidez_formacoes.csv) e [candidatos.csv](candidatos.csv);
     - [sucessoes_v11_2.csv](sucessoes_v11_2.csv), [decisoes.csv](decisoes.csv), [correcoes.csv](correcoes.csv), [autoconferencia_correcoes.json](autoconferencia_correcoes.json) e `resultado.json`.

Ordem, da raiz do projeto (ambiente P314, `PYTHONUTF8=1`, `MKL_THREADING_LAYER=sequential`, `PYTHONDONTWRITEBYTECODE=1`):

```
python <pasta>/extrair_ipe.py
python <pasta>/baixar_lote.py
python <pasta>/extrair_textos.py
python <pasta>/analisar_decidir.py
```

## Decisões

Todas as três têm proporção 1 (uma ON por PN).

| Caso | Natureza | Data da sucessão | Documento principal (publicado em) | Decisão |
|---|---|---|---|---|
| E20-01 Ultrapar | Conversão compulsória da totalidade das PN em ON. AGE e AGESP de 28/06/2011 (AGESP: 65,20% das PN a favor). Adesão ao Novo Mercado | 17/08/2011 | FR 299526 (01/08/2011): "a partir de 17 de agosto de 2011, cada ação preferencial de sua emissão será convertida em uma ação ordinária" | **ligar** |
| E20-02 Eletropaulo | Conversão compulsória da totalidade das PN em ON. AGE de 12/09/2017 (item 6.3), ratificada na AGESP do mesmo dia (item 6.2). Migração ao Novo Mercado | 27/11/2017 | FR 587312 (22/11/2017): "a partir de 27 de novembro de 2017 as ações preferenciais deixarão de ser negociadas em virtude de sua conversão em ações ordinárias (na proporção de uma ação ordinária para cada preferencial)" | **ligar** |
| E20-03 GPA | Conversão compulsória da totalidade das PN em ON. AGE de 30/12/2019 (item 6.3), ratificada na AGESP do mesmo dia (item 6.1). Migração ao Novo Mercado | 02/03/2020 | FR 740566 (21/02/2020): "a partir do dia 2 de março de 2020 as ações preferenciais ... deixarão de ser negociadas, em virtude da conversão de cada ação preferencial em uma ação ordinária" | **ligar** |

**Junções na COTAHIST**

| Caso | Último pregão da PN | Primeiro da ON como sucessora | Pregões entre | PN depois | Salto ln (fech.) |
|---|---|---|---:|---|---:|
| Ultrapar | 16/08/2011, R$ 27,10 | 17/08/2011, R$ 27,70 | 0 | nenhum negócio | +0,022 |
| Eletropaulo | 24/11/2017, R$ 15,98 | 27/11/2017, R$ 16,10 | 0 | nenhum negócio | +0,007 |
| GPA | 28/02/2020, R$ 72,11 | 02/03/2020, R$ 73,73 | 0 | nenhum negócio | +0,022 |

- "PN depois" foi conferido em todos os mercados: à vista, fracionário e termo.
- Na Ultrapar, a ON começa cheia de dividendo: a data com do dividendo de R$ 0,47 é 17/08/2011.
- O marcador mecânico da troca é a especificação da ON. Ela muda de N1/N2 para "NM" (Novo Mercado) exatamente na data da sucessão nos três casos.
- Os três documentos principais foram publicados antes da troca.

**A ON antes da troca era ilíquida**

Valores da COTAHIST à vista, desde 2010:

| ON | Pregões com negócio antes da troca | Nos 250 pregões antes | Volume da ON nos 250 pregões | Volume da PN nos mesmos 250 | ON / PN |
|---|---:|---:|---:|---:|---:|
| UGPA3 | 3 (mediana 600 ações) | 1 (presença 0,004) | R$ 2.001 | R$ 5,83 bi | 0,00003% |
| ELPL3 | 265 (mediana 200 ações) | 108 (presença 0,432) | R$ 2,37 mi | R$ 5,29 bi | 0,045% |
| PCAR3 | 56 (mediana 100 ações) | 33 (presença 0,132) | R$ 0,63 mi | R$ 33,6 bi | 0,002% |

- Nos arquivos brutos, a ON antes da troca só aparece no à vista e no fracionário, em lotes pequenos. No termo ela só aparece depois da troca.
- Não é o caso JPSA4/JPSA3, de duas classes negociadas de fato ao mesmo tempo. A ON era uma linha esporádica e quase sem volume, e o mercado da ação era a PN.
- A presença da ELPL3 (0,43) é a mais alta das três, mas o volume é 0,045% do da PN.

## Candidatos da formação v11.1

Nenhum dos seis candidatos tem `predecessor_ticker`.

| Símbolo | Classe | valid_from | valid_to | Observação |
|---|---|---|---|---|
| UGPA4.B3 | PN | 2011-01-03 | 2011-08-16 | censurado à esquerda |
| UGPA3.SA | ON | 2011-08-05 | — | começa num negócio de 100 ações, oito pregões antes da troca |
| ELPL4.B3 | PN | 2011-01-03 | 2017-11-24 | censurado à esquerda |
| ELPL3.B3 | ON | 2011-01-18 | 2019-11-26 | — |
| PCAR4.B3 | PN | 2011-04-01 | 2020-02-28 | sucessor do PCAR5 (E19-07) |
| PCAR3.SA | ON | 2015-06-30 | — | — |

- Os `valid_to` das PN são o último pregão.
- O `valid_from` das ON é anterior à troca. Elas atravessam a data, como pede a versão de trabalho, ainda não consolidada, de `marketdata/services/formation_panel.py` (`successor_listed_before`).
- A coluna `novo_negociava_antes` de [sucessoes_v11_2.csv](sucessoes_v11_2.csv) corresponde ao que esse código lê como `successor_listed_before`.
- **UGPA3.SA tem `valid_from` 2011-08-05.** Por isso, na v11.1, as formações 2011-09-30 a 2012-06-30 ficaram `history_incomplete`, mesmo com presença de 0,957 e 0,969 em 2012-03-31 e 2012-06-30. A ligação precisa herdar o início da PN (2011-01-03, censurado à esquerda), além dos pregões. É o que faz `liquidity_alias_start` na mesma versão de trabalho.
- **GPA: cadeia de sucessões.** `sucessoes_liquidez_v11_1.csv` já tem PCAR5.B3 → PCAR4.B3 (E19-07, 2011-04-01), e o E20 acrescenta PCAR4.B3 → PCAR3.SA (2020-03-02).
  - A versão de trabalho de `liquidity_successions` recusa um símbolo que seja sucessor numa linha e antecessor noutra ("Sucessão repetida ou encadeada para o mesmo símbolo"). Juntar os dois arquivos sem tratar a cadeia dá `ValueError`.
  - Para a presença das formações recuperadas do GPA (2020-03-31 a 2020-12-31, janelas desde 2019-03-31), só os pregões do PCAR4 importam.
  - A cadeia afeta a trava e o início do histórico, não os números de presença.

## O que muda na liquidez

Presença pela regra E14, com o calendário da formação v11.1 ([liquidez_formacoes.csv](liquidez_formacoes.csv)).

| Caso | Formação antes da troca (inalterada) | Formações recuperadas pela regra nova (presença 1,000 em todas) |
|---|---|---|
| Ultrapar | 2011-06-30: PN (pn_fallback). A ON pelos próprios pregões tem 0,000 | 4: 2011-09-30, 2011-12-31, 2012-03-31, 2012-06-30 |
| Eletropaulo | 2017-09-30: PN. ON 0,335 | 3: 2017-12-31, 2018-03-31, 2018-06-30. Em 2018-09-30 a ON já passava sozinha (0,955) |
| GPA | 2019-12-31: PN. ON 0,077 | 4: 2020-03-31, 2020-06-30, 2020-09-30, 2020-12-31 |

**Não é preciso série de preço emendada** (diferente do E19):
- as janelas de retorno da ON ligada começam depois da data da sucessão;
- a última formação antes da troca continua com a PN;
- a única janela que atravessa a troca, em cada caso, recebe o retorno documental sobre o símbolo da PN.

## Janelas de retorno que atravessam a troca

Na v11.1 sem correções essas janelas ficaram sem retorno (`adjusted_close_missing_at_endpoint`), porque a série da PN acaba na troca.

**Fórmula** (convenção do E03b/E19, `correction_type = succession_documental`):

retorno = (fechamento bruto de saída do código novo × proporção + proventos em dinheiro por ação antiga com data ex em (entrada, saída], somados em caixa) ÷ fechamento bruto de entrada do código antigo − 1

- As pontas são as de `resultado_sem_correcoes/retornos_formacao.parquet` da formação v11.1.
- O volume B3 é positivo nas duas pontas.
- As pontas foram conferidas linha a linha nos arquivos brutos.
- `provider_symbol` é o da PN.

| Janela | Entrada | Saída | Proventos | Retorno |
|---|---|---|---|---:|
| Ultrapar UGPA4.B3 2011-06-30 | 01/07/2011, UGPA4 R$ 27,99 (706.400 ações) | 30/09/2011, UGPA3 R$ 29,50 × 1 (1.383.400 ações) | dividendo de R$ 0,47 por ação (data com 17/08/2011, ex 18/08/2011) | **+7,0740%** |
| Eletropaulo ELPL4.B3 2017-09-30 | 02/10/2017, ELPL4 R$ 12,76 (1.021.800) | 02/01/2018, ELPL3 R$ 16,73 × 1 (1.359.700) | nenhum | **+31,1129%** |
| GPA PCAR4.B3 2019-12-31 | 02/01/2020, PCAR4 R$ 89,80 (975.100) | 31/03/2020, PCAR3 R$ 66,34 × 1 (1.018.000) | nenhum | **−26,1247%** |

Os três valores coincidem com os da exploração prévia.

**Proventos e eventos, conferidos com os documentos**
- **Ultrapar.**
  - O aviso de 10/08/2011 (protocolo 301144) anuncia R$ 0,47 por ação, com data base 17/08/2011 e "ex-dividendos a partir de 18 de agosto de 2011".
  - O mesmo aviso lembra que as PN seriam convertidas em ON em 17/08: o titular da PN recebe o dividendo como ON.
  - Confere com o registro da B3 (ON, R$ 0,47, data com 17/08/2011; não há registro de PN) e com a marca ED do UGPA3 de 18 a 29/08/2011.
- **Eletropaulo.**
  - A B3 não registra provento do ELPL entre 08/2017 e 03/2018.
  - Não há marca ex na janela, em nenhum mercado.
  - O aviso de 13/12/2017 (protocolo 590272) só marca o pagamento dos dividendos de 2016, cuja data base é 20/04/2017, fora da janela.
- **GPA.**
  - O único provento próximo tem data com 30/04/2020, depois da saída.
  - Não há marca ex na janela.
  - O aviso de aumento de capital de 19/02/2020 (protocolo 739469) é exercício de opções de colaboradores (37.777 PN), sem preferência aos acionistas.
- **Nos três casos:**
  - nenhum evento em ações da B3 na janela;
  - nenhum outro código do radical (direito, recibo) nos arquivos brutos da janela, fora das opções.

**Conferência.** `apply_return_corrections(retornos, correcoes, strict=True)` sobre o arquivo de retornos da v11.1 (só leitura):
- aplica as 3 linhas, e as três janelas passam a `observed` com fonte `documental_code_succession`;
- nenhuma chave repete `correcoes_v11_1.parquet`;
- as colunas são as do `correcoes.csv` do E19.

## Observações

- **ELPL3.B3 2019-09-30.** A janela também fica sem ponta de saída na v11.1 sem correções. É a saída por OPA de 2019, já corrigida na v11.1 (`opa_cash_exit`, E08) e fora deste tema.
- **Eletropaulo 2011-06-30 e 2011-09-30.** Ficaram `history_incomplete` na v11.1, com ELPL3 como candidato (presença 0,21 e 0,20), sem `pn_fallback` para o ELPL4. Fora deste tema; a causa não foi investigada.

## Limitações

- **Datas de disponibilidade.** São a `Data_Entrega` do IPE. As atas das três AGE/AGESP foram entregues no dia da assembleia ou no seguinte, bem antes da troca.
- **Documentos.** Não foi procurado ofício da B3. As datas da troca vêm dos fatos relevantes da CVM e conferem com a COTAHIST.
- **Arquivos brutos.** Os mercados fora do à vista (fracionário, termo, opções) só foram vistos nos recortes de 40 pregões de cada lado da troca. Esses recortes contêm as janelas de retorno. A contagem de negócios da ON antes da troca desde 2010 é só do à vista (mercado 010).
- **Segmentos em `correcoes.csv`.** São das séries B3 da PN (entrada) e da ON (saída), só informativos.
