# E19: sucessões de código dentro da mesma companhia

Revisão v11.1, 04/10/2026. O resultado completo está em [resultado.json](resultado.json). Nada fora desta pasta foi alterado.

## Escopo

Sete trocas de código da mesma companhia, sem pregão (ou quase) entre o código antigo e o novo, que os candidatos da formação v11 não ligam. Sem a ligação, a liquidez do código novo só conta a partir da troca, e a companhia perde até quatro formações. O precedente é o E09 (GOL e Azul). A regra das linhagens recusa:

- ligar emissores diferentes (SMLE3 → SMLS3);
- ligar classes que negociaram juntas (JPSA4/JPSA3).

## O que foi feito

1. **Documentos.**
   - Índices IPE da CVM de 2010, 2011, 2012, 2015, 2016, 2017 e 2019 ([extrair_ipe.py](extrair_ipe.py) → [ipe_casos_e19.csv](ipe_casos_e19.csv)).
   - 38 documentos do RAD/ENET ([baixar_lote.py](baixar_lote.py)): fatos relevantes, avisos, comunicados e atas.
   - Tudo está em `fontes/`, registrado em [fontes.json](fontes.json): URL, sha256, bytes, tipo conferido pelos bytes, data de consulta e data de disponibilidade. A data de disponibilidade é a `Data_Entrega` do IPE.
   - [extrair_textos.py](extrair_textos.py) confere os sha256 e grava `textos/`, com `pdftotext -layout` para PDF e `antiword` para os .doc de 2010 e 2011.
   - O ENET às vezes devolve uma página HTML vazia. [baixar.py](baixar.py) tenta de novo e nomeia o arquivo pelo tipo real (.doc para Word 97).
2. **Cotações** ([analisar.py](analisar.py)).
   - Fonte: COTAHIST à vista v11, mercado 010, BDI v2, uma linha por código e pregão, como em `montar_volumes.py` da formação v11. Saídas: [juncoes.csv](juncoes.csv) e [pregoes_juncoes.csv](pregoes_juncoes.csv).
   - Arquivos brutos `COTAHIST_A<ano>.ZIP`, sha256 conferido com o manifest, todos os mercados (010, 020 fracionário, 030 termo, opções), 40 pregões de cada lado ([cotahist_bruto_juncoes.csv](cotahist_bruto_juncoes.csv)).
   - Liquidez pela regra E14 ([liquidez_formacoes.csv](liquidez_formacoes.csv)).
   - Histórico do Yahoo dos símbolos novos ([yahoo_pre_troca.csv](yahoo_pre_troca.csv)).
   - Varredura dos 645 candidatos ([varredura.csv](varredura.csv)).
3. **Decisões e retornos** ([decidir.py](decidir.py)).
   - [sucessoes_v11_1.csv](sucessoes_v11_1.csv): os 6 casos "ligar", nas colunas pedidas.
   - [decisoes.csv](decisoes.csv): os 7 casos, com documento, citação, junção e efeito na liquidez.
   - [correcoes.csv](correcoes.csv) e [autoconferencia_correcoes.json](autoconferencia_correcoes.json).
   - `resultado.json`.

Ordem, da raiz do projeto (ambiente P314, `PYTHONUTF8=1`):

```
python <pasta>/extrair_ipe.py
python <pasta>/baixar_lote.py
python <pasta>/extrair_textos.py
python <pasta>/analisar.py
python <pasta>/decidir.py
```

## Decisões

| Caso | Troca | Natureza | Proporção | Data da sucessão | Documento (publicado em) | Decisão |
|---|---|---|---:|---|---|---|
| E19-01 Celesc | CLSC6 (PNB) → CLSC4 (PN) | Unificação das classes PNA e PNB numa só PN (AGE de 18/01/2012) | 1 | 20/01/2012 | ata da AGE (28/02/2012); proposta com a unificação em 02/01/2012 | **ligar** |
| E19-02 Suzano | SUZB5 (PNA) → SUZB3 (ON) | Conversão compulsória de todas as PN em ON, Novo Mercado | 1 | 10/11/2017 | FR de 06/11/2017 | **ligar** |
| E19-03 Santos Brasil | STBP11 (unit) → STBP3 (ON) | Conversão das PN em ON e cancelamento das units, Novo Mercado | 5 ON por unit | 22/08/2016 | FR de 16/08/2016 | **ligar** |
| E19-04 AES Tietê | GETI3 (ON) → TIET11 (unit) | Incorporação da AES Tietê S.A. (CVM 18350) pela AES Tietê Energia (CVM 18970), 1 unit (1 ON + 4 PN) por ação ON ou PN | 1 | 04/01/2016 | comunicado de 28/12/2015 | **não ligar** |
| E19-05 Cambuci | CAMB4 (PN) → CAMB3 (ON) | Conversão compulsória de todas as PN em ON | 1 | 23/12/2019 | comunicado de 17/12/2019 (v2 entregue em 18/12) | **ligar** |
| E19-06 Metal Leve | LEVE4 (PN) → LEVE3 (ON) | Conversão compulsória das PN em ON, Novo Mercado (efetiva em 10/01/2011) | 1 | 12/01/2011 (primeiro negócio) | aviso de 05/01/2011 | **ligar** |
| E19-07 GPA | PCAR5 (PNA) → PCAR4 (PN) | Renomeação da classe PNA para PN (AGO/E de 31/03/2011) | 1 | 01/04/2011 | ata da AGO/E (31/03/2011) | **ligar** |

**Junções na COTAHIST.**

- Pregões entre os dois códigos: nenhum nos sete casos, exceto Metal Leve. Na Metal Leve, 10 e 11/01/2011 não têm negócio do LEVE3 em nenhum mercado.
- Código novo antes da troca: não negociou. A verificação cobre a COTAHIST à vista (mercado 010) desde 2010 e os arquivos brutos, em todos os mercados, nos 40 pregões de cada lado da troca. Portanto `novo_negociava_antes` é falso em todos.
- Código antigo depois da troca: não negociou, com a mesma cobertura.
- Salto da junção ajustado pela proporção, ln do fechamento:

  | Caso | ln |
  |---|---:|
  | Celesc | −0,003 |
  | Suzano | −0,027 |
  | Santos Brasil (5 × 2,76 contra 14,40) | −0,043 |
  | AES Tietê | −0,017 |
  | Cambuci | +0,039 |
  | Metal Leve | +0,022 |
  | GPA | +0,028 |

- Na Metal Leve, o direito de subscrição a R$ 49,81 estava fora do dinheiro (LEVE4 a R$ 44,49), e nenhum código de direito negociou. No GPA, o ex-subscrição foi de 0,53%.

**Por que não ligar a AES Tietê.**

1. É incorporação de outra companhia, com troca de ações. Pela regra do SMLE3, emissores diferentes não se ligam, e o E08 já classificou GETI3 2015-09-30 assim.
2. A unit é uma cesta de 1 ON e 4 PN da incorporadora; não é a mesma ação.
3. O GETI4 recebeu a mesma unit 1 por 1. Dois códigos que negociavam juntos convergem para o TIET11.

## O que muda na liquidez

Presença pela regra E14 com a cadeia ligada: código antigo até a véspera da sucessão, código novo a partir dela.

| Caso | Formações v11 sem instrumento depois da troca | Presença ligada | Efeito |
|---|---|---|---|
| Celesc | 2012-03-31 a 2012-12-31 (CLSC4 sem histórico; CLSC3 com 3–6%) | 0,980 a 0,996 | recupera 4 (CLSC4, pn_fallback) |
| Suzano | 2017-12-31 a 2018-09-30 | 1,000 | recupera 4 |
| Santos Brasil | 2016-09-30 a 2017-06-30 | 1,000 | recupera 4 |
| AES Tietê | 2016-03-31 a 2016-12-31 | — | nada muda (não ligar) |
| Cambuci | 2019-12-31 a 2020-09-30 | 0,802; 0,884; 0,992; 1,000 | recupera 2 (2020-06-30 e 2020-09-30); a PN já era pouco líquida |
| Metal Leve | 2011-06-30 a 2012-03-31 | 0,844; 0,861; 0,898; 0,944 | não recupera (a PN já era ilíquida) |
| GPA | 2011-06-30 a 2012-03-31 | 1,000 | recupera 4 |

**Condição para a recuperação: série de preço emendada.** O candidato ligado (`apply_lineages`) herda o símbolo do código novo e vale desde o início do antigo. O histórico desses símbolos antes da troca não serve:

| Símbolo | Antes da troca |
|---|---|
| SUZB3.SA | cotação parada em R$ 20,01, sem volume (1.950 barras, 2 fechamentos distintos) |
| LEVE3.SA | cotação parada em R$ 16,67, sem volume |
| CLSC4.SA | começa em 20/01/2012 |
| CAMB3.SA | não tem barras no ano anterior à troca |
| STBP3.B3, PCAR4.B3 | começam na troca |

Com esses símbolos, as formações anteriores à troca perderiam o instrumento (cobertura < 100%) ou teriam retorno zero. Como no E09, o caminho é uma série B3 `<novo>.B3` que:

- tenha os pregões do código antigo até a véspera da sucessão, idênticos à série do antigo;
- tenha os do novo depois;
- aplique na junção o fator da proporção (5 na Santos Brasil).

O `montar_volumes.py` já liga pela coluna `predecessor_ticker`. Nos sete casos o código novo não negociou antes, então a regra dele ("antigo até o primeiro pregão do novo") coincide com `data_sucessao`.

## Janelas de retorno que atravessam a sucessão

Na formação v11 essas janelas ficaram sem retorno (`adjusted_close_missing_at_endpoint`), porque a série do código antigo acaba na troca.

**Fórmula** (convenção do E03b):

retorno = (fechamento bruto de saída do código novo × proporção + proventos em dinheiro da B3 por ação antiga, com data ex em (entrada, saída] e somados em caixa) ÷ fechamento bruto de entrada do código antigo − 1

- As pontas são as da formação v11 (`resultado_sem_correcoes/retornos_formacao.parquet`), com volume B3 positivo nas duas.
- Não há evento em ações da B3 nessas janelas.
- `correction_type = succession_documental`, tipo da v11.1 com fonte de preço `documental_code_succession`.
- `provider_symbol` é o do código antigo.

| Janela | Entrada | Saída | Proventos | Retorno |
|---|---|---|---|---:|
| Celesc CLSC6.B3 2011-12-31 | 02/01/2012, CLSC6 R$ 33,95 | 02/04/2012, CLSC4 R$ 41,71 × 1 | nenhum na janela (os JCP de R$ 0,666 + R$ 1,554 têm ex em 02/01/2012, a própria entrada) | **+22,8571%** |
| Suzano SUZB5.B3 2017-09-30 | 02/10/2017, SUZB5 R$ 18,68 | 02/01/2018, SUZB3 R$ 18,79 × 1 | JCP de R$ 0,183 por ON (data com 29/11/2017, ex 30/11/2017) | **+1,5685%** |
| Santos Brasil STBP11.B3 2016-06-30 | 01/07/2016, STBP11 R$ 12,47 | 30/09/2016, STBP3 R$ 2,80 × 5 | nenhum | **+12,2694%** |

**Conferência.** `apply_return_corrections(retornos, correcoes, strict=True)` sobre o arquivo da v11 (só leitura) aplica as 3 linhas, e as três janelas passam a `observed`. Nenhuma chave repete `correcoes_v11.parquet`.

**Janelas sem correção:**

- GETI3 2015-09-30 fica sem retorno, porque a troca não foi ligada.
- Cambuci 2019-09-30 não tem instrumento: o CAMB4 tinha presença de 73% e a janela de liquidez é anterior à troca.
- Metal Leve e GPA trocaram antes da primeira formação (2011-06-30).

## Varredura

- **(a) Critério do enunciado**, nas janelas da aba:
  - o antigo termina e o novo começa até 3 pregões depois;
  - o novo não tem antecessor;
  - o antigo não é antecessor de ninguém.

  Acha exatamente os sete casos.
- **(b) Critério pela COTAHIST**, que acha trocas em que o código novo já existia e negociava pouco:
  - o antigo para de negociar;
  - um código da mesma companhia negocia até 3 pregões depois;
  - esse código tinha presença abaixo de 50% nos 250 pregões anteriores.

  Fora dos sete, dá 23 pares:
  - Em 20, o código que continua já negociava ou continuou ilíquido. São classes que negociaram juntas, ou o fim de uma classe sem sucessão. Um deles é CLSC6 → CLSC3, sombra do E19-01.
  - Três são relevantes, com o antigo líquido, o novo líquido depois e formações perdidas na v11. São conversões de PN em ON em que a ON antiga negociava pouco:

    | Par | Data | Formações v11 sem instrumento |
    |---|---|---|
    | UGPA4 → UGPA3 | 16 → 17/08/2011 | 2011-09-30 a 2012-06-30 |
    | ELPL4 → ELPL3 | 24 → 27/11/2017 | 2017-12-31 a 2018-06-30 |
    | PCAR4 → PCAR3 | 28/02 → 02/03/2020 | 2020-03-31 a 2020-12-31; o E08 tem o FR, protocolo 740566 |

    Não foram documentados aqui. Neles, a liquidez antes da troca tem de vir do código antigo. A regra "antigo até o primeiro pregão do novo" cortaria o antigo no primeiro negócio esparso do novo, por isso precisa de `data_sucessao` explícita.

## Observações fora do escopo (para decisão)

- **AES Tietê, linhagem GETI4 → TIET4.** Foi aceita em bloco na v6 ("mesma classe, 5 dias"), mas contradiz o documento: cada GETI4 virou 1 unit TIET11 (1 ON + 4 PN), não 1 TIET4. A junção tem ln −1,53. Na formação de 2015-12-31, essa linhagem faz o TIET4 passar na liquidez com os negócios do GETI4.
- **AES Tietê, emissor do GETI3 e do GETI4.** Os dois são da AES Tietê S.A. (CVM 18350), não da Brasiliana/AES Tietê Energia (CVM 18970). A base v11 usa o GETI3 em 10 linhas, de 2013-03-31 a 2015-06-30, e o TIET4 em 2015-12-31. Pela regra do SMLE3, esses papéis não seriam candidatos da 18970.

## Limitações

- **Celesc.** A data da troca (20/01/2012) e o código CLSC4 vêm da COTAHIST; os documentos da CVM não citam o código. A ata da AGE foi entregue à CVM depois da troca (28/02/2012). A unificação estava na proposta publicada em 02/01/2012, e a aprovação, no comunicado de 19/01/2012.
- **Datas de disponibilidade.** São as do IPE (`Data_Entrega`). O aviso do GPA tem data impressa de 01/04/2011, mas foi entregue em 31/03/2011.
- **Documentos.** Não foi encontrado ofício da B3 para estas trocas; os documentos são todos do RAD/CVM.
- **COTAHIST à vista.** Começa em 2010; as janelas de liquidez mais antigas começam em 2010-06-30, então isso não afeta a liquidez. Os outros mercados (fracionário, termo) só foram vistos nos 40 pregões de cada lado da troca.
- **Segmentos em `correcoes.csv`.** São das séries B3 do código antigo (entrada) e do novo (saída), só informativos.
