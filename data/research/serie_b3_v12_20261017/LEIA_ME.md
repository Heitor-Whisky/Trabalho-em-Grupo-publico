# Séries de retorno total da B3 das companhias novas da v12 (17/10/2026)

Há uma série diária por ticker candidato (símbolo `<ticker>.B3`), montada com a COTAHIST e os proventos da B3. Fase 3 do [plano v12](../../audits/v12_20261016/PLANO_FASES_2_A_6.md).

## Método

O script [construir.py](construir.py) é uma cópia adaptada do da [v11](../serie_b3_v11_20261004/LEIA_ME.md), com:
- as mesmas regras de `marketdata/services/b3_total_return.py`;
- os mesmos limiares: salto |ln| > 0,4, junção 0,3 e identidade de 5 registros e 90%;
- a política de preços v1 (BDI 02, 05, 06, 07 e 08).

## Entradas

- **Cotações:** COTAHIST à vista local. São 87 tickers: os candidatos e o antecessor BRIT3, com 37.718 pregões de 2010 a 01/10/2026.
  - Os BDI que aparecem são 02, 05 (IMBI) e 08 (DUQE4 e FTRX, recuperação judicial).
  - Quase todos os papéis saíram de bolsa até 2016.
- **Eventos:** os de [eventos_b3_v12_20261017](../eventos_b3_v12_20261017/LEIA_ME.md); para AMBV, GETI e IMCH, os da coleta das 277.
- **Candidatos:** linhagem BRIT3 > BRST3 e os tickers do D1 que ainda não tinham série (AMBV3, GETI4 e IMCH3), nas janelas por ISIN.
  - AMBV4.B3 e GETI3.B3 já existiam nas séries das 277 e na formação v11.2. São reaproveitados sem mudança: o passo final dos candidatos confere que são iguais.

## Resultado ([manifest.json](manifest.json))

- **Séries:** 86 símbolos e 37.718 pregões. Nenhum símbolo coincide com séries anteriores.
- **Junção de linhagem:** BRIT3 > BRST3 em 05/12/2024, com ln 0,000.
- **Identidade do emissor:** 237 de 237 registros iguais; pela data com, 174 de 174.
- **Quebras de segmento** ([quebras.csv](quebras.csv)): 53, em 25 símbolos.

  | Motivo | Quantas |
  |---|---:|
  | Subscrição ou cisão | 32 |
  | Evento em ações sem registro | 13 |
  | Provento sem registro | 8 |

  Os 8 proventos sem registro são pregões com marca D ou J sem evento correspondente: TMAR3, TMAR5, UOLL4 e BRST3 ([proventos_sem_registro.csv](proventos_sem_registro.csv)).
- **Saltos sem evento:** 124 ([saltos_nao_explicados.csv](saltos_nao_explicados.csv)), contra 11 na v11.
  - 83 são de papéis cotados abaixo de R$ 1.
  - RJCP3 sozinho tem 55, com mediana de R$ 0,02. Seguem CCTY3 (7), FTRX3 (6), CAFE3 (5) e TNCP3 (5).
  - Ficam registrados, como nas 277 e na v11. Não viram quebra porque não há evento que os explique.
  - **Medido na formação de trava** (`resultado_trava/candidatos_liquidez.parquet`): com presença de 95%, 35 símbolos das novas passam no filtro de liquidez em pelo menos uma data. Dos símbolos com saltos, só três passam: RJCP3 em 7 datas, RHDS3 em 5 e FTRX4 em 2. CCTY3, CAFE3, TNCP3 e FTRX3 nunca passam.
  - Só o RJCP3 tem salto dentro de uma janela que passa no filtro: 52 saltos em 4 janelas, de 30/09/2012 a 30/09/2013.
    - São oscilações de um tique entre R$ 0,01 e R$ 0,03 (ln ±0,41 e ±0,69), preços reais no tique mínimo, não erro de dado.
    - O retorno dessas janelas é dominado pela discretização do preço. A base winsoriza o retorno.
    - Se o RJCP3 tiver linha na base v12, essas janelas entram na leitura da fase 5.
- **Yahoo × B3** ([validacao_yahoo_trimestral.csv](validacao_yahoo_trimestral.csv)): 37 janelas trimestrais de 6 papéis, todas com diferença até 0,1 pp; a correlação é de 1,0000.

## Uso na formação

Das 86 séries, 80 entram em `series_b3_formacao_v12.parquet` como fonte de preço, depois das da v11.2 ([candidatos](../../audits/formacao_v12_20261017/LEIA_ME.md)). Com AMBV4.B3 e GETI3.B3, já presentes, são 82 símbolos B3 nas linhas novas.

## Limitação

As quebras interrompem as janelas que as atravessam. Não há imputação.
