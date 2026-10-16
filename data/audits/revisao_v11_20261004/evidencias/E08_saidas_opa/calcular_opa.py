"""E08 - passo 5: classifica a forma de saída de todas as janelas perdidas por saída de bolsa (janelas_saida.csv) e
calcula o retorno proposto das saídas por OPA em dinheiro.

Regra (dois ramos, decididos pela data de entrada contra a data do leilão):
  R1  entrada < leilão: o titular habilita-se e vende no leilão. Valor de saída = preço efetivamente pago na liquidação
      do leilão (já com SELIC e ajustes do edital, como divulgado no fato relevante do resultado) + proventos em
      dinheiro com data ex em (entrada, leilão]. Liquidação tem de cair até a saída da janela.
  R2  entrada >= leilão (o titular não pode mais vender no leilão): só há valor de saída definido se houve resgate
      compulsório com preço e data de pagamento divulgados e pagamento até a saída da janela. Valor de saída = preço
      do resgate + proventos com data ex em (entrada, pagamento]. Sem resgate na janela (só aquisições supervenientes,
      que dependem da iniciativa do titular), a janela é suspensa.
  Parcelas contingentes ou retidas não pagas até a saída da janela (earn-out, escrow) não são imputadas: a janela é
  suspensa e o valor só em dinheiro fica registrado como limite inferior em opa_detalhe.csv.
  Entrada = fechamento bruto da COTAHIST (close_per_unit) no primeiro pregão após a formação; retorno conhecido na
  data de saída da janela (primeiro pregão em ou após a formação seguinte); dinheiro mantido sem remuneração.
Somente leitura fora desta pasta. Rodar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa/calcular_opa.py
"""
import datetime as dt
import hashlib
import json
from pathlib import Path
import polars as pl

ROOT = Path('.')
OUT = ROOT / 'data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa'
COT = ROOT / 'data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{}.parquet'
EVD = [ROOT / 'data/research/eventos_b3_20261002/eventos_dinheiro.parquet',
       ROOT / 'data/research/eventos_b3_recuperadas_20261003/eventos_dinheiro.parquet']
RET = ROOT / 'data/audits/formacao_v9_20261003/resultado/retornos_formacao.parquet'
D = dt.date.fromisoformat

# ---------------------------------------------------------------------------------------------------------------
# OPAs: valores transcritos das fontes primárias (fontes/, texto em fontes/txt/). preco_pago = preço por ação pago na
# liquidação do leilão; resgate_* = resgate compulsório (ramo R2). Unidades: R$ por ação (GOLL54: R$ 11,45 por lote
# de 1.000 ações no leilão = 0,01145 por ação, mesma base do close_per_unit da COTAHIST).
OPA = [
    dict(company_id='BR_CVM_006815', formation_date='2023-03-31', ticker='IGBR3', tipo='OPA para cancelamento de registro',
         edital='fontes/IGBR3_2023-04-03_edital_1081972.pdf', edital_data='2023-04-03', leilao='2023-05-04',
         preco_pago=121.95, liquidacao='2023-05-08', resultado='fontes/IGBR3_2023-05-04_fr_1097136.pdf',
         contingente='Earn Out Contingente (item 4.5/4.5.1 do edital): parcela adicional devida só se a companhia obtiver '
                     'benefício da ação judicial da marca iPhone (ARE 1.266.095/RJ); não paga até a saída da janela. '
                     'Preço fixo R$ 121,83 corrigido pela SELIC até a liquidação = R$ 121,95 (comunicado de 03/05/2023).'),
    dict(company_id='BR_CVM_009539', formation_date='2026-03-31', ticker='PTNT4',
         tipo='OPA para conversão de registro (A para B)', edital='fontes/PTNT4_2026-03-31_edital_1498635.pdf',
         edital_data='2026-03-31', leilao='2026-04-24', preco_pago=8.84, liquidacao='2026-04-28',
         resultado='fontes/PTNT4_2026-04-27_fr_1508870.pdf',
         nota='Preço com SELIC de 01/04 até a liquidação (FR 22/04 e 27/04/2026); depois, resgate das remanescentes.'),
    dict(company_id='BR_CVM_014176', formation_date='2019-09-30', ticker='ELPL3',
         tipo='OPA para conversão de registro (A para B) e saída do Novo Mercado',
         edital='fontes/ELPL3_2019-10-21_edital_716745.pdf', edital_data='2019-10-21', leilao='2019-11-21',
         preco_pago=49.39, liquidacao='2019-11-25', resultado='fontes/ELPL3_2019-11-22_fr_722610.pdf',
         nota='Resgate das remanescentes a R$ 49,46 pago em 05/12/2019 (FR 26/11/2019).'),
    dict(company_id='BR_CVM_015539', formation_date='2026-03-31', ticker='NEOE3',
         tipo='OPA para conversão de registro (A para B) e saída do Novo Mercado',
         edital='fontes/NEOE3_2026-03-12_edital_1489334.pdf', edital_data='2026-03-12', leilao='2026-04-09',
         preco_pago=33.77, liquidacao='2026-04-24', resultado='fontes/NEOE3_2026-04-09_fr_1503173.pdf',
         nota='Liquidação no 10º dia útil (edital). Resgate das remanescentes a R$ 34,02 pago em 15/05/2026.'),
    dict(company_id='BR_CVM_019763', formation_date='2023-06-30', ticker='ENBR3',
         tipo='OPA para conversão de registro (A para B) e saída do Novo Mercado',
         edital='fontes/ENBR3_2023-05-31_edital_1108375.pdf', edital_data='2023-05-31', leilao='2023-07-11',
         preco_pago=23.73, liquidacao='2023-07-14', resultado='fontes/ENBR3_2023-07-11_fr_1121972.pdf',
         nota='Resgate das remanescentes a R$ 24,23 pago em 13/09/2023 (FR 05/09/2023).'),
    dict(company_id='BR_CVM_019771', formation_date='2016-03-31', ticker='ARTR3',
         tipo='OPA para conversão de registro (A para B) e saída do Novo Mercado',
         edital='fontes/ARTR3_2016-04-15_edital_511083.pdf', edital_data='2016-04-15', leilao='2016-05-17',
         preco_pago=10.06, liquidacao='2016-05-20', resultado='fontes/ARTR3_2016-05-17_fr_517808.pdf',
         nota='Preço de R$ 10,15 reduzido pelo dividendo de R$ 0,0965910463 declarado na AGO de 29/04/2016 (FR '
              '03/05/2016); o titular recebe o dividendo (data ex 02/05/2016) e o preço ajustado.'),
    dict(company_id='BR_CVM_019925', formation_date='2023-09-30', ticker='BRPR3',
         tipo='OPA para cancelamento de registro', edital='fontes/BRPR3_2023-09-15_edital_1143746.pdf',
         edital_data='2023-09-15', leilao='2023-10-16', preco_pago=115.16, liquidacao='2023-10-18',
         resultado='fontes/BRPR3_2023-10-16_fr_1151998.pdf',
         nota='Preço da OPA voluntária (R$ 64,00) ajustado pela restituição de capital de R$ 63,05, pelo grupamento '
              '25:1 e pela SELIC (item 3.8 do edital). Fechamento de entrada R$ 410,01 (float de ~17 mil ações; '
              'mercado descolado do preço já conhecido da OPA). Resgate das remanescentes a R$ 115,70 em 31/10/2023.'),
    dict(company_id='BR_CVM_020451', formation_date='2025-09-30', ticker='RDNI3',
         tipo='OPA para conversão de registro (A para B) e saída do Novo Mercado',
         edital='fontes/RDNI3_2025-11-04_edital_1439135.pdf', edital_data='2025-11-04', leilao='2025-12-04',
         preco_pago=2.13, liquidacao='2025-12-09', resultado='fontes/RDNI3_2025-12-04_fr_1453160.pdf',
         nota='Conversão de registro deferida em 16/12/2025 (último pregão).'),
    dict(company_id='BR_CVM_022136', formation_date='2016-06-30', ticker='TERI3',
         tipo='OPA unificada para cancelamento de registro e saída do Novo Mercado',
         edital='fontes/TERI3_2016-07-25_edital_524949.pdf', edital_data='2016-07-25', leilao='2016-08-25',
         preco_pago=65.00, liquidacao='2016-08-30', resultado='fontes/TERI3_2016-08-25_comunicado_529099.pdf'),
    dict(company_id='BR_CVM_022454', formation_date='2026-06-30', ticker='SHOW3',
         tipo='OPA unificada para cancelamento de registro e saída do Novo Mercado',
         edital='fontes/SHOW3_2026-06-29_edital_1539207.pdf', edital_data='2026-06-29', leilao='2026-07-20',
         preco_pago=6.02, liquidacao='2026-07-22', resultado='fontes/SHOW3_2026-07-20_fr_1546389.pdf',
         nota='R$ 5,59 do laudo atualizado pela SELIC até a liquidação = R$ 6,02.'),
    dict(company_id='BR_CVM_022551', formation_date='2019-03-31', ticker='SEDU3',
         tipo='OPA unificada por alienação de controle e cancelamento de registro',
         edital='fontes/SEDU3_2019-04-03_edital_676940.pdf', edital_data='2019-04-03', leilao='2019-05-07',
         preco_pago=22.13, liquidacao='2019-05-10', resultado='fontes/SEDU3_2019-05-07_fr_688171.pdf',
         contingente='Preço da oferta R$ 24,55 = R$ 22,13 à vista (pago em 10/05/2019) + R$ 2,42 de Parcela da Oferta '
                     'Retida, depositada em escrow e liberada "quando e se" a Parcela Retida do contrato de compra for '
                     'liberada (a partir do 3º aniversário do fechamento; itens 2.3.1 e 3.4 do edital); não paga até '
                     'a saída da janela.'),
    dict(company_id='BR_CVM_025569', formation_date='2025-03-31', ticker='ELMD3',
         tipo='OPA unificada para cancelamento de registro', edital='fontes/ELMD3_2025-03-27_edital_1352787.pdf',
         edital_data='2025-03-27', leilao='2025-04-28', preco_pago=30.71, liquidacao='2025-04-30',
         resultado='fontes/ELMD3_2025-04-28_fr_1366642.pdf',
         nota='R$ 28,59 (Parcela do Fechamento) + R$ 2,12 (Parcela Contingente, verificada no leilão e paga na '
              'liquidação, itens 2.6 e 6.8 do edital). Dividendo da AGO de 28/04/2025 tem data com 30/04 (depois '
              'do leilão): não cabe a quem vendeu no leilão.'),
    dict(company_id='BR_CVM_019569', formation_date='2025-12-31', ticker='GOLL54',
         tipo='OPA para saída do Nível 2', edital='fontes/GOLL54_2026-02-09_edital_1475300.pdf',
         edital_data='2026-01-29', leilao='2026-02-19', preco_pago=11.45 / 1000, liquidacao='2026-02-23',
         resultado='fontes/GOLL54_2026-02-19_fr_1479691.pdf',
         nota='R$ 11,45 por lote de 1.000 ações (edital de 29/01/2026, aditado em 09/02/2026). Instrumento GOLL54 '
              'ausente da v9 (ver E09): retorno vale se o E09 incluir GOLL54 como instrumento da GOL na janela.'),
    # ramo R2: entrada depois do leilão; saída pelo resgate compulsório
    dict(company_id='BR_CVM_017892', formation_date='2025-09-30', ticker='STBP3',
         tipo='OPA para conversão de registro (A para B) e saída do Novo Mercado; resgate compulsório',
         edital='fontes/STBP3_2025-08-12_edital_1411824.pdf', edital_data='2025-08-12', leilao='2025-09-11',
         preco_pago=14.38, liquidacao='2025-09-16', resultado='fontes/STBP3_2025-09-11_fr_1422962.pdf',
         resgate_preco=14.89, resgate_pagamento='2025-12-12',
         resgate_fonte='fontes/STBP3_2025-12-08_aviso_1454120.pdf;fontes/STBP3_2025-11-27_fr_1450586.pdf',
         nota='Ações fora de negociação de 03/10 a 12/12/2025 (sem marcas ex visíveis na COTAHIST); o resgate de '
              'R$ 14,89 = R$ 14,38 corrigido pela SELIC desde 16/09/2025, sem dedução de proventos, o que indica que '
              'não houve distribuição no intervalo.'),
    dict(company_id='BR_CVM_021482', formation_date='2018-03-31', ticker='PRML3',
         tipo='OPA unificada para cancelamento de registro e saída do Novo Mercado; resgate compulsório',
         edital='fontes/PRML3_2018-02-07_edital_595511.pdf', edital_data='2018-02-07', leilao='2018-03-09',
         preco_pago=11.50, liquidacao='2018-03-14', resultado='fontes/PRML3_2018-03-12_fr_600582.pdf',
         resgate_preco=11.63, resgate_pagamento='2018-05-15', resgate_fonte='fontes/PRML3_2018-05-07_fr_620398.pdf'),
    dict(company_id='BR_CVM_021946', formation_date='2019-03-31', ticker='MPLU3',
         tipo='OPA unificada para cancelamento de registro e saída do Novo Mercado; resgate compulsório',
         edital='fontes/MPLU3_2019-03-20_edital_672172.pdf', edital_data='2019-03-01', leilao='2019-04-01',
         preco_pago=26.84, liquidacao='2019-04-04', resultado='fontes/MPLU3_2019-04-01_fr_676594.pdf',
         resgate_preco=26.96, resgate_pagamento='2019-04-30',
         resgate_fonte='fontes/MPLU3_2019-04-26_comunicado_682754.pdf;fontes/MPLU3_2019-04-22_fr_680924.pdf',
         nota='Leilão no próprio pregão de entrada (01/04/2019, 15h; habilitação encerrada no dia útil anterior).'),
    dict(company_id='BR_CVM_020842', formation_date='2018-12-31', ticker='MAGG3',
         tipo='OPA unificada por alienação de controle e cancelamento (dinheiro + ações RHI Magnesita, alternativa '
              'em dinheiro)', edital='fontes/MAGG3_2018-11-09_edital_650905.pdf', edital_data='2018-11-09',
         leilao='2018-12-11', preco_pago=None, liquidacao='2018-12-26', resultado='fontes/MAGG3_2018-12-11_fr_656294.pdf',
         sem_resgate='Sem resgate compulsório; restaram aquisições supervenientes em 3 datas-limite (10/01, 10/02 e '
                     '10/03/2019) pela oferta principal (R$ 19,85 + 0,1998 ação RHI Magnesita) ou pela alternativa '
                     'em dinheiro (R$ 35,56); cancelamento de registro em 23/01/2019.'),
    dict(company_id='BR_CVM_024317', formation_date='2025-09-30', ticker='ZAMP3',
         tipo='OPA para conversão de registro (A para B)', edital='fontes/ZAMP3_2025-08-07_edital_1409252.pdf',
         edital_data='2025-08-07', leilao='2025-09-08', preco_pago=3.50, liquidacao='2025-09-22',
         resultado='fontes/ZAMP3_2025-09-08_fr_1421421.pdf',
         sem_resgate='Sem resgate compulsório até 01/10/2026 (IPE); aquisições supervenientes de 23/09 a 23/12/2025 '
                     'a R$ 3,50 corrigido pelo IPCA, por pedido do titular; conversão de registro em 02/12/2025.'),
    dict(company_id='BR_CVM_025399', formation_date='2026-06-30', ticker='NGRD3',
         tipo='OPA unificada para aquisição de controle e cancelamento de registro',
         edital='fontes/NGRD3_2026-05-07_edital_1518330.pdf', edital_data='2026-05-07', leilao='2026-05-27',
         preco_pago=33.82, liquidacao='2026-05-29', resultado='fontes/NGRD3_2026-05-27_fr_1527648.pdf',
         sem_resgate='Aquisições supervenientes encerradas em 29/06/2026 (antes da entrada); cancelamento de registro '
                     'em 14/07/2026; resgate compulsório anunciado "oportunamente" e sem aprovação no IPE até '
                     '30/09/2026.'),
]

# ---------------------------------------------------------------------------------------------------------------
# Saídas que não são OPA em dinheiro: (company_id, formation_date, forma, subtipo, documento-chave, observação)
INC, MISTA, SUC, FAL = ('incorporacao_fusao_troca_acoes', 'incorporacao_fusao_mista_ou_com_opcao',
                        'outra_sucessao_de_codigo', 'outra_falencia_liquidacao')
OUTRAS = [
    ('BR_CVM_002461', '2011-12-31', SUC, 'reforma estatutária; PNB (CLSC6) sucedida por PN (CLSC4) a partir de 20/01/2012',
     'fontes/CLSC6_2011-12-12_fr_313992.pdf', 'COTAHIST: CLSC4 (BRCLSCACNPR3) negocia a partir de 20/01/2012'),
    ('BR_CVM_002577', '2021-12-31', INC, 'incorporação de ações pela VTRM (Auren, AURE3)', 'fontes/CESP3_2022-03-24_fr_957551.pdf', ''),
    ('BR_CVM_006815', '2023-03-31', None, None, None, None),  # OPA
    ('BR_CVM_008087', '2021-12-31', INC, 'incorporação de Lojas Americanas pela Americanas S.A. (AMER3)', 'fontes/LAME3_2021-11-03_fr_912270.pdf', ''),
    ('BR_CVM_008672', '2017-12-31', SUC, 'conversão das PN em ON (0,9 ON por PN); negociação segue em JPSA3', 'fontes/JPSA4_2018-01-18_fr_594071.pdf', ''),
    ('BR_CVM_010472', '2023-09-30', FAL, 'pedido de autofalência (Saraiva)', 'fontes/SLED4_2023-10-04_fr_1148836.pdf', ''),
    ('BR_CVM_011207', '2022-09-30', FAL, 'convolação da recuperação judicial em falência', 'fontes/TCNO3_2022-10-26_comunicado_1024826.pdf', ''),
    ('BR_CVM_012793', '2018-12-31', MISTA, 'incorporação pela Suzano: dinheiro + 0,4613 SUZB3 por ação', 'fontes/FIBR3_2019-01-14_fr_660681.pdf', ''),
    ('BR_CVM_013986', '2017-09-30', SUC, 'conversão PNA em ON e listagem no Novo Mercado (SUZB3)', 'fontes/SUZB5_2017-11-06_fr_584649.pdf', 'COTAHIST: SUZB3 a partir de 10/11/2017'),
    ('BR_CVM_014176', '2017-09-30', SUC, 'conversão das PN em ON (ELPL3) e migração ao Novo Mercado', 'fontes/ELPL4_2017-11-22_fr_587312.pdf', ''),
    ('BR_CVM_014761', '2021-06-30', MISTA, 'incorporação pelo Grupo Soma: ações SOMA3 + parcela em dinheiro', 'fontes/HGTX3_2021-09-17_fr_901947.pdf', ''),
    ('BR_CVM_014826', '2019-12-31', SUC, 'conversão das PN em ON (PCAR3) e migração ao Novo Mercado', 'fontes/PCAR4_2020-02-21_fr_740566.pdf', ''),
    ('BR_CVM_016292', '2025-06-30', INC, 'incorporação de ações da BRF pela Marfrig (MBRF)', 'fontes/BRFS3_2025-09-22_fr_1425398.pdf', ''),
    ('BR_CVM_017639', '2020-09-30', INC, 'incorporação da TIM Participações pela TIM S.A. (TIMS3)', 'fontes/TIMP3_2020-09-28_fr_796144.pdf', ''),
    ('BR_CVM_017892', '2016-06-30', SUC, 'migração ao Novo Mercado: units STBP11 convertidas em ON (STBP3)', 'fontes/STBP11_2016-08-16_fr_528372.pdf', 'COTAHIST: STBP3 a partir de 22/08/2016'),
    ('BR_CVM_017914', '2021-03-31', FAL, 'suspensão de negociação pela B3 (massa falida da MMX)', 'fontes/MMXM3_2021-05-20_fr_870019.pdf', ''),
    ('BR_CVM_017973', '2012-09-30', SUC, 'migração ao Novo Mercado: units KROT11 convertidas em ON (KROT3)', 'fontes/KROT11_2012-12-05_fr_359393.pdf', ''),
    ('BR_CVM_018465', '2011-06-30', SUC, 'conversão das PN em ON (UGPA3)', 'fontes/UGPA4_2011-08-01_fr_299526.pdf', ''),
    ('BR_CVM_018970', '2015-09-30', INC, 'reorganização AES Tietê: incorporação pela Brasiliana/AES Tietê Energia, novas units TIET11', 'fontes/GETI3_2015-10-26_fr_488747.pdf', 'COTAHIST: TIET11/TIET3/TIET4 a partir de 04/01/2016, sob o mesmo company_id da v9: candidata a continuidade de instrumento (E09/E13)'),
    ('BR_CVM_018970', '2020-12-31', INC, 'incorporação de ações da AES Tietê pela AES Brasil (AESB3)', 'fontes/TIET3_2021-03-23_fr_845229.pdf', ''),
    ('BR_CVM_019100', '2016-03-31', SUC, 'conversão das PN, extinção das units e grupamento (CTAX3)', 'fontes/CTAX11_2016-04-20_fr_511652.pdf', ''),
    ('BR_CVM_019100', '2019-12-31', SUC, 'mudança de código LIQO3 para ATMP3 (ATMA Participações), negociação contínua', 'fontes/LIQO3_2020-03-17_comunicado_746095.pdf', 'COTAHIST: ATMP3 (BRATMPACNOR8) de 24/03/2020; fechamento 5,40 em 31/03/2020'),
    ('BR_CVM_019569', '2025-03-31', SUC, 'conversão no Chapter 11: GOLL4 sucedida por GOLL54 em 12/06/2025 (E09)', 'fontes/GOLL4_2025-06-06_fr_1387791.pdf', ''),
    ('BR_CVM_019909', '2022-12-31', MISTA, 'incorporação pela Aliansce Sonae (ALSO3) com parcela em dinheiro', 'fontes/BRML3_2023-01-06_fr_1047608.pdf', ''),
    ('BR_CVM_020168', '2018-12-31', INC, 'incorporação de ações da OGPar pela Dommo Energia (DMMO3)', 'fontes/OGXP3_2018-11-26_fr_653184.pdf', ''),
    ('BR_CVM_020184', '2019-12-31', FAL, 'dissolução e liquidação; cancelamento de ofício da listagem pela B3', 'fontes/CCXC3_2020-01-03_fr_728581.pdf', ''),
    ('BR_CVM_020354', '2021-06-30', INC, 'combinação com a SLC Agrícola (SLCE3)', 'fontes/TESA3_2021-08-02_fr_888213.pdf', ''),
    ('BR_CVM_020494', '2021-09-30', INC, 'reorganização Iguatemi: incorporação, ações/units IGTI11 da Iguatemi S.A.', 'fontes/IGTA3_2021-11-19_fr_918777.pdf', ''),
    ('BR_CVM_020575', '2025-03-31', INC, 'incorporação de ações e resgate com entrega de BDR da JBS N.V. (JBSS32)', 'fontes/JBSS3_2025-06-06_fr_1387922.pdf', ''),
    ('BR_CVM_021300', '2019-06-30', INC, 'incorporação da Aliansce pela Sonae Sierra Brasil (Aliansce Sonae, ALSO3)', 'fontes/ALSC3_2019-07-30_fr_702698.pdf', ''),
    ('BR_CVM_022365', '2024-06-30', INC, 'incorporação de ações da Enauta pela 3R/Brava', 'fontes/ENAT3_2024-08-01_fr_1265227.pdf', ''),
    ('BR_CVM_022500', '2019-03-31', FAL, 'falência (Brasil Pharma)', 'fontes/BPHA3_2019-06-11_fr_695504.pdf', ''),
    ('BR_CVM_022551', '2014-06-30', SUC, 'conversão das units ABRE11 em ON (ABRE3)', 'fontes/ABRE11_2014-09-08_fr_438529.pdf', 'COTAHIST: ABRE3 a partir de 26/09/2014'),
    ('BR_CVM_022691', '2022-06-30', INC, 'incorporação pela Localiza (0,43884446 RENT3 por ação)', 'fontes/LCAM3_2022-07-01_fr_994846.pdf', ''),
    ('BR_CVM_022799', '2023-09-30', MISTA, 'incorporação de ações pela Evertec Brasil com resgate: dinheiro + BDR Evertec', 'fontes/SQIA3_2023-11-08_aviso_1159536.pdf', ''),
    ('BR_CVM_022845', '2021-03-31', INC, 'incorporação de ações pela Hédera (1 ON de companhia fechada por ação)', 'fontes/BSEV3_2021-05-11_fr_865962.pdf', ''),
    ('BR_CVM_023035', '2021-03-31', MISTA, 'incorporação de ações pela STNE com resgate: dinheiro + ações/BDR StoneCo', 'fontes/LINX3_2021-06-17_aviso_877123.pdf', ''),
    ('BR_CVM_023426', '2021-09-30', INC, 'incorporação de ações pela Omega Energia (2,2631 MEGA3 por ação)', 'fontes/OMGE3_2021-12-19_aviso_927267.pdf', ''),
    ('BR_CVM_023485', '2020-12-31', INC, 'incorporação pela Cosan (reorganização)', 'fontes/RLOG3_2021-03-01_fr_837389.pdf', ''),
    ('BR_CVM_024090', '2023-03-31', MISTA, 'incorporação pelo Fleury: 1,2135 FLRY3 + parcela em dinheiro', 'fontes/PARD3_2023-04-13_fr_1086043.pdf', ''),
    ('BR_CVM_024112', '2025-09-30', SUC, 'conversão no Chapter 11: AZUL4 sucedida por AZUL54/AZUL53 (E09)', 'fontes/AZUL4_2025-12-19_doc_1459960.pdf', ''),
    ('BR_CVM_024171', '2025-03-31', MISTA, 'incorporação pelo Carrefour S.A. com opção (BDR CAFR31/ações CSA ou classes resgatáveis)', 'fontes/CRFB3_2025-05-30_fr_1385327.pdf', ''),
    ('BR_CVM_024783', '2025-06-30', INC, 'incorporação da Natura &Co Holding pela Natura Cosméticos (1 NATU3 por ação)', 'fontes/NTCO3_2025-06-23_fr_1392506.pdf', ''),
    ('BR_CVM_025089', '2025-12-31', MISTA, 'combinação com Cobasi (União Pet): ações + parcela em dinheiro', 'fontes/PETZ3_2026-01-02_fr_1463334.pdf', ''),
    ('BR_CVM_027740', '2022-12-31', MISTA, 'incorporação de ações pela Petro Rio OpCo com opção: 0,0375 PRIO3 + R$ 0,4625 ou R$ 1,85 + CDI', 'fontes/DMMO3_2022-12-16_fr_1042343.pdf', 'Dommo arquiva sob o código CVM 23493'),
]


# primeiro documento público sobre a OPA localizado (data do documento; a fonte cita ou é o documento; o anúncio
# original pode ser anterior). Serve só para marcar
# que a OPA já era pública na data de formação (questão de universo, não de retorno).
ANUNCIO = {
    'IGBR3': ('2023-01-16', 'IPE: FR "Suspensão da OPA" de 16/01/2023 (OPA anterior)'),
    'PTNT4': ('2026-01-16', 'fontes/PTNT4_2026-01-16_fr_1467818.pdf'),
    'ELPL3': ('2019-06-26', 'fontes/ELPL3_2019-06-26_fr_697614.pdf'),
    'NEOE3': ('2025-11-24', 'fontes/NEOE3_2025-11-24_fr_1448579.pdf'),
    'ENBR3': ('2023-03-02', 'fontes/ENBR3_2023-03-02_fr_1067392.pdf'),
    'ARTR3': ('2016-03-07', 'fontes/ARTR3_2016-03-07_fr_503390.pdf (revisão do laudo; OPA anunciada antes)'),
    'BRPR3': ('2023-07-13', 'fontes/BRPR3_2023-07-13_fr_1122580.pdf'),
    'RDNI3': ('2025-08-13', 'fontes/RDNI3_2025-08-13_fr_1413009.pdf'),
    'TERI3': ('2015-12-04', 'fontes/TERI3_2016-07-25_edital_524949.pdf (cita o FR de 04/12/2015)'),
    'SHOW3': ('2026-03-31', 'fontes/SHOW3_2026-03-31_fr_1499432.pdf'),
    'SEDU3': ('2018-11-08', 'fontes/SEDU3_2018-11-08_fr_650021.pdf'),
    'ELMD3': ('2025-01-17', 'fontes/ELMD3_2025-01-17_fr_1326034.pdf'),
    'GOLL54': ('2025-10-13', 'fontes/GOLL54_2026-02-19_fr_1479691.pdf (cita FRs desde 13/10/2025); registro em 29/01/2026'),
    'STBP3': ('2024-09-22', 'fontes/STBP3_2025-09-11_fr_1422962.pdf (cita FRs desde 22/09/2024)'),
    'PRML3': ('2018-02-07', 'fontes/PRML3_2018-02-07_fr_595512.pdf'),
    'MPLU3': ('2018-10-04', 'fontes/MPLU3_2019-04-01_fr_676594.pdf (cita FRs desde 04/10/2018)'),
    'MAGG3': ('2018-11-09', 'fontes/MAGG3_2018-11-09_fr_650842.pdf'),
    'ZAMP3': ('2025-08-07', 'fontes/ZAMP3_2025-08-07_fr_1409248.pdf'),
    'NGRD3': ('2026-03-12', 'fontes/NGRD3_2026-05-27_fr_1527648.pdf (cita FR de 12/03/2026)'),
}


def sha(p):
    return hashlib.sha256((OUT / p).read_bytes()).hexdigest()


def calendario(anos):
    fr = [pl.scan_parquet(str(COT).format(y)).select('date').unique().collect() for y in anos]
    return sorted(dt.date.fromisoformat(d) for d in pl.concat(fr).unique()['date'].to_list())


def cot(ticker, anos):
    fr = [pl.scan_parquet(str(COT).format(y)).filter(pl.col('ticker') == ticker)
          .select('date', 'close_raw', 'close_per_unit', 'quote_factor', 'quantity', 'trades_count', 'volume',
                  'dist_number').collect() for y in anos]
    return pl.concat(fr).with_columns(pl.col('date').str.to_date()).sort('date')


jan = pl.read_csv(OUT / 'janelas_saida.csv', infer_schema_length=0)
ret = pl.scan_parquet(RET).select('company_id', 'formation_date', 'provider_symbol', 'risk_free_return').collect()
ev = pl.concat([pl.read_parquet(p) for p in EVD]).unique().with_columns(
    pl.col('lastDatePriorEx').str.to_date('%d/%m/%Y', strict=False).alias('data_com'),
    pl.col('valueCash').str.replace_all('.', '', literal=True).str.replace(',', '.', literal=True)
    .cast(pl.Float64).alias('valor'))
CAL = calendario(range(2010, 2027))

det, prov_rows = [], []
for o in OPA:
    j = jan.filter((pl.col('company_id') == o['company_id']) & (pl.col('formation_date') == o['formation_date'])
                   & (pl.col('ticker') == o['ticker'])).row(0, named=True)
    entry, exitd = D(j['entry_date']), D(j['exit_date'])
    leilao, liq = D(o['leilao']), D(o['liquidacao'])
    ramo = 'R1' if entry < leilao else 'R2'
    s = cot(o['ticker'], range(entry.year, exitd.year + 1))
    e = s.filter(pl.col('date') == entry).row(0, named=True)
    entry_px = e['close_per_unit']
    assert abs(entry_px - float(j['entry_close_per_unit_cotahist'])) < 1e-9
    # data limite para proventos: leilão (R1) ou pagamento do resgate (R2)
    if ramo == 'R1':
        corte, preco_saida, settle = leilao, o['preco_pago'], liq
    elif o.get('resgate_preco'):
        corte, preco_saida, settle = D(o['resgate_pagamento']), o['resgate_preco'], D(o['resgate_pagamento'])
    else:
        corte, preco_saida, settle = None, None, None
    # proventos em dinheiro da B3 (mesmo emissor e espécie), data ex = pregão seguinte à data com
    especie = {'3': 'ON', '4': 'PN', '54': 'PN'}[o['ticker'][4:]]
    pv = ev.filter((pl.col('code') == o['ticker'][:4]) & (pl.col('typeStock') == especie)
                   & (pl.col('data_com') >= entry - dt.timedelta(days=10)) & (pl.col('data_com') <= exitd))
    soma = 0.0
    for r in pv.iter_rows(named=True):
        ex = next(d for d in CAL if d > r['data_com'])
        conta = corte is not None and entry < ex <= corte
        soma += r['valor'] if conta else 0.0
        prov_rows.append(dict(company_id=o['company_id'], formation_date=o['formation_date'], ticker=o['ticker'],
                              tipo=r['corporateAction'], valor=r['valor'], data_com=str(r['data_com']), data_ex=str(ex),
                              entrada=str(entry), data_limite=str(corte) if corte else None, conta=conta,
                              motivo=('data ex em (entrada, data limite]' if conta else
                                      'data ex fora de (entrada, data limite]: quem vendeu/foi resgatado não recebe')))
    # marcas ex da COTAHIST (dist_number) entre a entrada e a data limite: conferência mecânica
    s2 = s.with_columns(pl.col('dist_number').shift(1).alias('ant'))
    lim = corte or exitd
    marcas = s2.filter((pl.col('date') > entry) & (pl.col('date') <= lim) & (pl.col('dist_number') != pl.col('ant')))
    marcas_txt = ';'.join(f"{d}:{a}->{b}" for d, a, b in marcas.select('date', 'ant', 'dist_number').iter_rows())
    exit_val = preco_saida + soma if preco_saida is not None else None
    contingente = o.get('contingente')
    if preco_saida is None:
        decisao, motivo = 'suspender', o['sem_resgate']
    elif settle > exitd:
        decisao, motivo = 'suspender', 'pagamento depois da saída da janela'
    elif contingente:
        decisao, motivo = 'suspender', contingente
    else:
        decisao, motivo = 'incluir', ('venda no leilão' if ramo == 'R1' else 'resgate compulsório pago na janela')
    rv = ret.filter((pl.col('company_id') == o['company_id'])
                    & (pl.col('formation_date') == D(o['formation_date'])))
    psym = rv['provider_symbol'][0] if len(rv) and rv['provider_symbol'][0] else f"{o['ticker']}.B3"
    rf = rv['risk_free_return'][0] if len(rv) else None
    det.append(dict(
        company_id=o['company_id'], empresa=j['empresa'], formation_date=o['formation_date'], ticker=o['ticker'],
        provider_symbol=psym, provider_symbol_v9=bool(len(rv) and rv['provider_symbol'][0]), tipo_opa=o['tipo'],
        ramo=ramo, entry=str(entry), exit=str(exitd), ultimo_pregao=j['last_trade_cotahist'],
        entry_adjusted=entry_px, entry_close_raw=e['close_raw'], entry_quote_factor=e['quote_factor'],
        entry_volume=e['volume'], entry_trades=e['trades_count'], entry_quantity=e['quantity'],
        edital=o['edital'], edital_sha256=sha(o['edital']), edital_data=o['edital_data'],
        edital_ate_formacao=D(o['edital_data']) <= D(o['formation_date']),
        primeiro_doc_opa=ANUNCIO[o['ticker']][0], primeiro_doc_opa_fonte=ANUNCIO[o['ticker']][1],
        primeiro_doc_opa_ate_formacao=D(ANUNCIO[o['ticker']][0]) <= D(o['formation_date']),
        leilao=o['leilao'], preco_opa=o['preco_pago'], liquidacao_leilao=o['liquidacao'],
        liquidacao_na_janela=liq <= exitd, resultado_leilao=o['resultado'],
        resgate_preco=o.get('resgate_preco'), resgate_pagamento=o.get('resgate_pagamento'),
        resgate_fonte=o.get('resgate_fonte'), settlement_date=str(settle) if settle else None,
        preco_saida=preco_saida, proventos_janela=soma, marcas_ex_cotahist=marcas_txt,
        exit_adjusted=exit_val if decisao == 'incluir' else None,
        exit_dinheiro_limite_inferior=exit_val if decisao != 'incluir' else None,
        retorno_proposto=(exit_val / entry_px - 1) if decisao == 'incluir' else None,
        retorno_limite_inferior=(exit_val / entry_px - 1) if (decisao != 'incluir' and exit_val) else None,
        retorno_conhecido_em=str(exitd), risk_free_return_v9=rf,
        decisao=decisao, motivo=motivo, nota=o.get('nota') or o.get('sem_resgate') or ''))

det = pl.DataFrame(det, infer_schema_length=None).sort('company_id', 'formation_date')
det.write_csv(OUT / 'opa_detalhe.csv')
det.select('company_id', 'formation_date', 'provider_symbol', 'entry', 'exit', 'entry_adjusted', 'exit_adjusted',
           'entry_volume', 'settlement_date', 'preco_opa', 'edital', 'decisao').write_csv(OUT / 'opa.csv')
pl.DataFrame(prov_rows, infer_schema_length=None).write_csv(OUT / 'proventos_janela.csv')

# classificação de todas as janelas
opa_keys = {(o['company_id'], o['formation_date']): o for o in OPA}
outras = {(c, f): (forma, sub, doc, obs) for c, f, forma, sub, doc, obs in OUTRAS if forma}
cls = []
for j in jan.iter_rows(named=True):
    k = (j['company_id'], j['formation_date'])
    base = dict(company_id=j['company_id'], empresa=j['empresa'], formation_date=j['formation_date'],
                ticker=j['ticker'], entry_date=j['entry_date'], exit_date=j['exit_date'],
                ultimo_pregao=j['last_trade_cotahist'], em_losses_delisting=j['in_losses_delisting'] == 'true')
    if k in opa_keys and opa_keys[k]['ticker'] == j['ticker']:
        d = det.filter((pl.col('company_id') == k[0]) & (pl.col('formation_date') == k[1])).row(0, named=True)
        forma = 'opa_dinheiro' if j['ticker'] != 'MAGG3' else 'opa_mista_com_alternativa_em_dinheiro'
        cls.append(dict(base, forma_saida=forma, subtipo=d['tipo_opa'] + f" (ramo {d['ramo']})",
                        documento_chave=d['resultado_leilao'], decisao=d['decisao'], observacao=d['motivo']))
    elif k in outras:
        forma, sub, doc, obs = outras[k]
        cls.append(dict(base, forma_saida=forma, subtipo=sub, documento_chave=doc, decisao='manter',
                        observacao=('janela continua fora (regra de OPA não se aplica)'
                                    + ('; candidata a continuidade de instrumento, fora do escopo do E08' if forma == SUC else '')
                                    + (f'; {obs}' if obs else ''))))
    elif j['ticker'] == 'GOLL54':
        sem_entrada = j['entry_close_per_unit_cotahist'] in (None, '', 'None')
        cls.append(dict(base, forma_saida='fora_do_escopo',
                        subtipo=('sem entrada: GOLL54 sem negócios desde 27/03/2026 (incorporação pela Gol Linhas '
                                 'Aéreas S.A.)' if sem_entrada else
                                 'sem saída na janela: GOLL54 negociou até 27/03/2026, depois da saída da janela'),
                        documento_chave='fontes/GOLL54_2026-03-26_fr_1495999.pdf', decisao='manter',
                        observacao='janela fora do universo' if sem_entrada else
                        'retorno ordinário da janela depende do instrumento GOLL54 (E09)'))
    else:
        raise SystemExit(f'janela sem classificação: {k} {j["ticker"]}')
cls = pl.DataFrame(cls, infer_schema_length=None).sort('company_id', 'formation_date')
cls.write_csv(OUT / 'classificacao_saidas.csv')

pl.Config.set_tbl_rows(80); pl.Config.set_tbl_width_chars(250); pl.Config.set_tbl_cols(20)
print(det.select('ticker', 'formation_date', 'ramo', 'entry_adjusted', 'leilao', 'preco_saida', 'proventos_janela',
                 'settlement_date', 'exit', 'retorno_proposto', 'retorno_limite_inferior', 'decisao'))
print(cls.group_by('forma_saida', 'decisao').len().sort('forma_saida'))
print('janelas', len(cls), '| em losses_delisting', cls['em_losses_delisting'].sum())
