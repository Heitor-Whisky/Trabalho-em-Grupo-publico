"""E13: eventos societários curados, quebra contábil e alertas de comparabilidade por linha.

Rodar da raiz do projeto (somente leitura dos insumos; grava só nesta pasta):
    python data/audits/revisao_v11_20261004/evidencias/E13_eventos_comparabilidade/montar_eventos.py
Para reaplicar sobre a formação v11 (fase 6):
    python .../montar_eventos.py --painel data/audits/formacao_v11_<data>/resultado/painel_formacao.parquet \
        --observacoes data/exports/mestrado_didatico_v11_<data>/observacoes_auditadas.parquet --sem-projecao

Regras (iguais às do LEIA_ME):
- data_evento_economico: data em que a operação produz efeitos (consumação, fechamento, aquisição de controle),
  pela fonte primária. data_referencia_b3 da planilha de referência é copiada sem alteração.
- quebra_comparabilidade_crescimento: o crescimento da receita da v9 compara o acumulado do ano com o mesmo
  período do ano anterior no mesmo documento. A linha é marcada quando o primeiro dia do período comparativo é
  anterior à data econômica e a data econômica é igual ou anterior à data de referência
  (inicio_comparativo < data_evento <= referencia). Exceções documentadas: reorganização com demonstrações da
  predecessora (comparativo já no novo perímetro) e cisão com comparativo reapresentado (verificado documento a
  documento contra o valor original).
- quebra_comparabilidade_nivel: ROA, giro e FCO/ativo usam fluxo TTM sobre ativo médio (atual e 12 meses antes);
  marcados os 4 documentos a partir do evento: referencia - 12 meses < data_evento <= referencia.
- Só eventos com quebra contábil material geram alerta: ativo da contraparte/ativo da adquirente antes do evento
  >= 10% quando ambos existem no painel; senão |Δln ativo| no trimestre do evento >= 0,10; entidade criada no
  evento (sem documento anterior ou ativo anterior ~0) conta como material. Eventos sem mudança de perímetro
  (contraparte já consolidada, troca de ticker, incorporação de ações de controlada) não geram alerta.
"""
from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parents[4]
PAINEL_V9 = RAIZ / "data/audits/formacao_v9_20261003/resultado/painel_formacao.parquet"
OBS_V9 = RAIZ / "data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet"
V10G = RAIZ / "data/exports/v10g_20261003/painel_fundamentos.parquet"
CONTAS_V11 = RAIZ / "data/audits/v11_20261004/basic_candidate_accounts_v11.parquet"
DOCS_V11 = RAIZ / "data/audits/v11_20261004/documents_v11.parquet"
PLANILHA = RAIZ / "Base_Referencia_B3_CVM_2011_2025_revisada.xlsx"
CASOS = RAIZ / "data/audits/revisao_periodos_v9_20261004/CASOS_PARA_REVISAO.csv"
TRIAGEM = RAIZ / "data/audits/revisao_periodos_v9_20261004/continuidade/triagem_eventos_societarios.csv"
COTAHIST = RAIZ / "data/research/cotahist_vista_v11_20261004/anos"
NOVAS_V11 = ["BR_CVM_025011", "BR_CVM_025640", "BR_CVM_026620"]

TIPOS_COM_QUEBRA = {"aquisicao", "aquisicao_reversa", "reorganizacao_sem_reapresentacao",
                    "incorporacao_da_controladora", "reorganizacao_com_predecessora", "cisao_com_reapresentacao"}

# --------------------------------------------------------------------------------------------
# Eventos curados. fontes: arquivos em fontes/ (sha256 em fontes.json); conhecimento: data de entrega
# (IPE/ITR) do primeiro documento primário que afirma o evento.
# --------------------------------------------------------------------------------------------
EV = [
    # Allos (CVM 22357)
    dict(evento="EVT025", cid="BR_CVM_022357", papel="incorporadora (adquirente legal; adquirente contábil Aliansce)",
         tipo="combinacao_negocios", trat="aquisicao_reversa", data="2019-08-05", conhec="2019-07-19", contra="BR_CVM_021300",
         base="eficácia da incorporação da Aliansce pela Sonae Sierra Brasil em 05/08/2019 (encerramento do dia); ALSO3 a partir de 06/08/2019",
         fontes=["ALOS_2019_CM_consumacao.bin", "ALOS_2019_FR_consumacao_incorporacao.bin", "ALOS_2019_FR_data_fechamento.bin"],
         pred=["ALSC3", "SSBR3"], suc=["ALSO3"], rot="Aliansce+Sonae Sierra (05/08/2019)",
         obs="Aquisição reversa: o comparativo do documento passa a ser o da Aliansce (receita comparativa 9M18 = 359 mi contra 269 mi originais da Sonae Sierra; ativo comparativo de 31/12/2018 = 4.744 mi da Aliansce)."),
    dict(evento="EVT025", cid="BR_CVM_021300", papel="incorporada (ALSC3 encerrada)", tipo="combinacao_negocios",
         trat="predecessora", data="2019-08-05", conhec="2019-07-19", contra="",
         base="último pregão de ALSC3 em 05/08/2019", fontes=["ALOS_2019_CM_consumacao.bin"], pred=["ALSC3"], suc=[],
         rot="Aliansce incorporada pela Sonae Sierra (05/08/2019)", obs="Demonstrações próprias sem quebra; deixa de negociar."),
    dict(evento="EVT026", cid="BR_CVM_022357", papel="adquirente (brMalls vira subsidiária integral)", tipo="combinacao_negocios",
         trat="aquisicao", data="2023-01-06", conhec="2023-01-06", contra="BR_CVM_019909",
         base="consumação da combinação com a brMalls em 06/01/2023 (fato relevante); a data_referencia_b3 de 25/10/2023 é só a troca ALSO3→ALOS3",
         fontes=["ALOS_2023_FR_consumacao_brmalls.bin", "ALOS_2023_CM_denominacao_ticker.bin", "ALOS_2023_CM_novo_ticker.bin",
                 "ALOS_022357_ITR_2023-03-31_v2_127224.bin"],
         pred=["BRML3"], suc=["ALSO3", "ALOS3"], rot="Allos: combinação com brMalls (06/01/2023)", obs=""),
    dict(evento="EVT026", cid="BR_CVM_019909", papel="adquirida (BRML3 encerrada; registro convertido para categoria B)",
         tipo="combinacao_negocios", trat="predecessora", data="2023-01-06", conhec="2023-01-06", contra="",
         base="negociação de BRML3 encerrada em 06/01/2023", fontes=["ALOS_2023_FR_consumacao_brmalls.bin"], pred=["BRML3"], suc=[],
         rot="brMalls incorporada pela Allos (06/01/2023)", obs="Continua entregando demonstrações (categoria B), sem ação negociada."),
    # Azzas, Brava
    dict(evento="EVT027", cid="BR_CVM_022349", papel="incorporadora", tipo="combinacao_negocios", trat="aquisicao",
         data="2024-07-31", conhec="2024-07-31", contra="BR_CVM_025011",
         base="consumação da incorporação do Grupo Soma pela Arezzo&Co em 31/07/2024", fontes=["AZZA_2024_FR_fechamento.bin"],
         pred=["ARZZ3", "SOMA3"], suc=["AZZA3"], rot="Azzas: incorporação do Grupo Soma (31/07/2024)", obs=""),
    dict(evento="EVT027", cid="BR_CVM_025011", papel="incorporada (SOMA3 encerrada); companhia nova na v11", tipo="combinacao_negocios",
         trat="predecessora", data="2024-07-31", conhec="2024-07-31", contra="", base="Grupo Soma incorporado em 31/07/2024",
         fontes=["AZZA_2024_FR_fechamento.bin"], pred=["SOMA3"], suc=[], rot="Grupo Soma incorporado pela Arezzo&Co (31/07/2024)", obs=""),
    dict(evento="EVT028", cid="BR_CVM_025291", papel="incorporadora (Maha Holding e ações da Enauta)", tipo="combinacao_negocios",
         trat="aquisicao", data="2024-07-31", conhec="2024-07-30", contra="BR_CVM_022365",
         base="operação consumada e eficaz em 31/07/2024; a data_referencia_b3 de 09/09/2024 é a troca RRRP3→BRAV3",
         fontes=["BRAV_2024_FR_consumacao.bin", "BRAV_2024_FR_data_fechamento.bin"], pred=["ENAT3"], suc=["RRRP3", "BRAV3"],
         rot="Brava: incorporação de ações da Enauta (31/07/2024)", obs=""),
    dict(evento="EVT028", cid="BR_CVM_022365", papel="adquirida (ENAT3 encerrada em 31/07/2024)", tipo="combinacao_negocios",
         trat="predecessora", data="2024-07-31", conhec="2024-07-30", contra="", base="último pregão de ENAT3 em 31/07/2024",
         fontes=["BRAV_2024_FR_consumacao.bin"], pred=["ENAT3"], suc=[], rot="Enauta incorporada pela 3R (31/07/2024)", obs=""),
    # Marfrig / BRF
    dict(evento="E13-MRFG-2022", cid="BR_CVM_020788", papel="adquirente do controle da BRF", tipo="aquisicao_de_controle",
         trat="aquisicao", data="2022-04-01", conhec="2022-08-11", contra="BR_CVM_016292",
         base="controle da BRF obtido em 01/04/2022, após a posse da chapa indicada ao conselho da BRF (ITR 2T22, notas 3.2, 5 e 13.2.4)",
         fontes=["MRFG_020788_ITR_2022-06-30_v1_119650.bin", "MRFG_2022_CM_conselho_brf.bin"], pred=[], suc=["MRFG3"],
         rot="Marfrig: controle da BRF (01/04/2022)",
         obs="Evento fora da planilha de referência (que só tem a incorporação de 2025, EVT030). Indicação da chapa comunicada em 27/03/2022; a data do controle consta do ITR 2T22, entregue em 11/08/2022."),
    dict(evento="EVT030", cid="BR_CVM_020788", papel="incorporadora das ações da BRF (já controlada desde 01/04/2022)",
         tipo="combinacao_negocios", trat="sem_mudanca_de_perimetro", data="2025-09-22", conhec="2025-09-22", contra="BR_CVM_016292",
         base="fechamento da incorporação de ações da BRF em 22/09/2025; MBRF3 a partir de 23/09/2025",
         fontes=["MBRF_2025_FR_consumacao.bin", "MBRF_2025_FR_reorg_0809.bin"], pred=["BRFS3"], suc=["MRFG3", "MBRF3"],
         rot="Marfrig: incorporação de ações da BRF (22/09/2025)",
         obs="BRF já consolidada desde 2T22: ativo 137.817→137.445 mi; ROA usa o lucro total, sem efeito de não controladores."),
    dict(evento="EVT030", cid="BR_CVM_016292", papel="ações incorporadas pela Marfrig (BRFS3 encerrada)", tipo="combinacao_negocios",
         trat="predecessora", data="2025-09-22", conhec="2025-09-22", contra="", base="último pregão de BRFS3 em 22/09/2025",
         fontes=["MBRF_2025_FR_consumacao.bin"], pred=["BRFS3"], suc=[], rot="BRF: ações incorporadas pela Marfrig (22/09/2025)",
         obs="Controle pela Marfrig desde 01/04/2022 não altera as demonstrações próprias da BRF."),
    # Localiza, Fleury, Hapvida, Suzano
    dict(evento="EVT031", cid="BR_CVM_019739", papel="incorporadora das ações da Unidas", tipo="incorporacao", trat="aquisicao",
         data="2022-07-01", conhec="2022-07-01", contra="BR_CVM_022691",
         base="combinação consumada e eficaz em 01/07/2022 (data de fechamento); novas ações RENT3 a partir de 04/07/2022",
         fontes=["RENT_2022_FR_consumacao.bin"], pred=["LCAM3"], suc=["RENT3"], rot="Localiza: incorporação de ações da Unidas (01/07/2022)", obs=""),
    dict(evento="EVT031", cid="BR_CVM_022691", papel="adquirida (LCAM3 encerrada em 01/07/2022)", tipo="incorporacao", trat="predecessora",
         data="2022-07-01", conhec="2022-07-01", contra="", base="último pregão de LCAM3 em 01/07/2022",
         fontes=["RENT_2022_FR_consumacao.bin"], pred=["LCAM3"], suc=[], rot="Unidas: ações incorporadas pela Localiza (01/07/2022)", obs=""),
    dict(evento="EVT032", cid="BR_CVM_021881", papel="incorporadora (Hermes Pardini vira subsidiária integral)", tipo="incorporacao",
         trat="aquisicao", data="2023-04-28", conhec="2023-04-28", contra="BR_CVM_024090",
         base="operação eficaz em 28/04/2023 (data da consumação)", fontes=["FLRY_2023_FR_consumacao.bin"], pred=["PARD3"], suc=["FLRY3"],
         rot="Fleury: combinação com Hermes Pardini (28/04/2023)", obs=""),
    dict(evento="EVT032", cid="BR_CVM_024090", papel="adquirida (PARD3 encerrada em 28/04/2023)", tipo="incorporacao", trat="predecessora",
         data="2023-04-28", conhec="2023-04-28", contra="", base="último pregão de PARD3 em 28/04/2023",
         fontes=["FLRY_2023_FR_consumacao.bin"], pred=["PARD3"], suc=[], rot="Hermes Pardini incorporado pelo Fleury (28/04/2023)", obs=""),
    dict(evento="EVT033", cid="BR_CVM_024392", papel="incorporadora (GNDI)", tipo="combinacao_negocios", trat="aquisicao",
         data="2022-02-11", conhec="2022-02-11", contra="BR_CVM_024384",
         base="combinação consumada e eficaz em 11/02/2022; novas HAPV3 a partir de 14/02/2022", fontes=["HAPV_2022_FR_consumacao.bin"],
         pred=["GNDI3"], suc=["HAPV3"], rot="Hapvida: combinação com NotreDame Intermédica (11/02/2022)", obs="GNDI fora do painel v10g; materialidade pelo Δln do ativo."),
    dict(evento="EVT034", cid="BR_CVM_013986", papel="incorporadora (Fibria)", tipo="incorporacao", trat="aquisicao",
         data="2019-01-14", conhec="2019-01-14", contra="BR_CVM_012793",
         base="consumação da operação e liquidação financeira em 14/01/2019; data-base dos acionistas da Fibria 03/01/2019",
         fontes=["SUZB_2019_FR_conclusao.bin"], pred=["FIBR3"], suc=["SUZB3"], rot="Suzano: combinação com a Fibria (14/01/2019)", obs=""),
    dict(evento="EVT034", cid="BR_CVM_012793", papel="adquirida (FIBR3 encerrada)", tipo="incorporacao", trat="predecessora",
         data="2019-01-14", conhec="2019-01-14", contra="", base="FIBR3 negociada até 03/01/2019 (data-base)",
         fontes=["SUZB_2019_FR_conclusao.bin"], pred=["FIBR3"], suc=[], rot="Fibria incorporada pela Suzano (14/01/2019)", obs=""),
    # Eneva
    dict(evento="EVT035", cid="BR_CVM_021237", papel="incorporadora (Focus)", tipo="incorporacao", trat="aquisicao",
         data="2022-03-11", conhec="2022-03-12", contra="BR_CVM_025488",
         base="fechamento da combinação com a Focus em 11/03/2022 (data de fechamento)", fontes=["ENEV_2022_FR_fechamento_focus.bin"],
         pred=["POWE3"], suc=["ENEV3"], rot="Eneva: combinação com Focus (11/03/2022)", obs="Focus fora do painel; materialidade pelo Δln do ativo (0,164)."),
    dict(evento="E13-ENEV-2022", cid="BR_CVM_021237", papel="adquirente de 100% da CELSEPAR e CEBARRA", tipo="aquisicao_de_controle",
         trat="aquisicao", data="2022-10-03", conhec="2022-10-03", contra="",
         base="aquisição concluída em 03/10/2022 (R$ 6,7 bi)", fontes=["ENEV_2022_FR_celse.bin"], pred=[], suc=["ENEV3"],
         rot="Eneva: aquisição da CELSE (03/10/2022)", obs="Evento fora da planilha de referência."),
    # Kroton, Raia Drogasil
    dict(evento="EVT036", cid="BR_CVM_017973", papel="incorporadora das ações da Anhanguera", tipo="combinacao_negocios", trat="aquisicao",
         data="2014-07-03", conhec="2014-07-03", contra="BR_CVM_018961",
         base="incorporação de ações aprovada e concluída nas AGEs de 03/07/2014; AEDU3 encerrada a partir de 04/07/2014",
         fontes=["COGN_2014_FR_incorporacao.bin"], pred=["AEDU3"], suc=["KROT3"], rot="Kroton: incorporação de ações da Anhanguera (03/07/2014)",
         obs="Anhanguera fora do painel; materialidade pelo Δln do ativo (1,250)."),
    dict(evento="EVT037", cid="BR_CVM_005258", papel="incorporadora das ações da Raia", tipo="fusao", trat="aquisicao",
         data="2011-11-10", conhec="2011-11-10", contra="BR_CVM_022306",
         base="incorporação de ações da Raia aprovada nas AGEs de 10/11/2011 (fato relevante e aviso de recesso de 10/11/2011); RADL3 em 19/12/2011",
         fontes=["RADL_2011_FR_acordo_acionistas.bin", "RADL_2011_AV_recesso.bin", "RADL_2011_FR_incorporacao_raia.bin"],
         pred=["RAIA3", "DROG3"], suc=["RADL3"], rot="Raia Drogasil: incorporação de ações da Raia (10/11/2011)",
         obs="Raia fora do painel; materialidade pelo Δln do ativo (1,142)."),
    # Americanas / Lojas Americanas
    dict(evento="EVT038", cid="BR_CVM_020990", papel="incorporadora do acervo cindido de Lojas Americanas (ex-B2W)",
         tipo="cisao_parcial_e_mudanca_ticker", trat="reorganizacao_sem_reapresentacao", data="2021-06-10", conhec="2021-06-10", contra="",
         base="AGEs de 10/06/2021 aprovaram a cisão parcial com acervo vertido à B2W; resultado do acervo incorporado a partir de 11/06/2021 (ITR 2T21, nota 1); a data_referencia_b3 de 19/07/2021 é a data-ex e a troca BTOW3→AMER3",
         fontes=["AMER_020990_ITR_2021-06-30_v1_107709.bin", "LAME_2021_AV_datas_cisao.bin", "AMER_2021_AV_retirada_data_ex.bin"],
         pred=["BTOW3"], suc=["AMER3"], rot="Americanas: acervo de Lojas Americanas incorporado pela B2W (10/06/2021)",
         obs="Comparativo do ITR 2T21 não reapresentado (receita 1S20 = 4.130 mi, igual à original da B2W); ativo 19.623→42.964 mi."),
    dict(evento="EVT038", cid="BR_CVM_008087", papel="cindida; continua controladora e consolidando a Americanas S.A.",
         tipo="cisao_parcial_e_mudanca_ticker", trat="sem_mudanca_de_perimetro", data="2021-06-10", conhec="2021-06-10", contra="",
         base="cisão parcial aprovada em 10/06/2021; LAME3/LAME4 ex-cisão a partir de 19/07/2021",
         fontes=["LAME_2021_AV_datas_cisao.bin", "AMER_020990_ITR_2021-06-30_v1_107709.bin"], pred=["LAME3", "LAME4"], suc=[],
         rot="Lojas Americanas: cisão parcial para a B2W (10/06/2021)",
         obs="Consolidado sem quebra (ativo 44.064→43.366 mi; receita 1S21 12.186 contra 8.730 mi, base contínua). A data-ex de 19/07/2021 afeta o retorno, não a contabilidade."),
    dict(evento="EVT044", cid="BR_CVM_020990", papel="incorporadora de Lojas Americanas (sua controladora)", tipo="incorporacao",
         trat="sem_mudanca_de_perimetro", data="2021-12-10", conhec="2021-12-10", contra="BR_CVM_008087",
         base="incorporação aprovada nas AGEs de 10/12/2021; LAME3/LAME4 deixam de negociar em 24/01/2022 (data_referencia_b3)",
         fontes=["AMER_2021_AGE_reorg_1012.bin", "AMER_2022_AV_encerramento_resgate.bin"], pred=["LAME3", "LAME4"], suc=["AMER3"],
         rot="Americanas: incorporação de Lojas Americanas (10/12/2021)",
         obs="Holding com participação na própria Americanas; ativo 43.332→44.519 mi (Δln 0,027), comparativo igual ao original."),
    dict(evento="EVT044", cid="BR_CVM_008087", papel="incorporada (LAME3/LAME4 encerradas em 21/01/2022)", tipo="incorporacao",
         trat="predecessora", data="2021-12-10", conhec="2021-12-10", contra="", base="último pregão de LAME3/LAME4 em 21/01/2022",
         fontes=["AMER_2022_AV_encerramento_resgate.bin"], pred=["LAME3", "LAME4"], suc=[], rot="Lojas Americanas incorporada pela Americanas (10/12/2021)", obs=""),
    # Iguatemi
    dict(evento="EVT039", cid="BR_CVM_008672", papel="incorporadora da Iguatemi Empresa de Shopping Centers (já consolidada)",
         tipo="reorganizacao", trat="sem_mudanca_de_perimetro", data="2021-11-18", conhec="2021-11-19", contra="BR_CVM_020494",
         base="homologação da operação em 18/11/2021; IGTI11/IGTI3 a partir de 22/11/2021",
         fontes=["IGTI_2021_FR_homologacao.bin", "IGTI_2021_CM_calculo_conversao.bin"], pred=["IGTA3", "JPSA3"], suc=["IGTI3", "IGTI11"],
         rot="Iguatemi: incorporação da IESC (18/11/2021)", obs="Controlada já consolidada: ativo 7.252→7.373 mi (Δln 0,017); comparativo igual ao original."),
    dict(evento="EVT039", cid="BR_CVM_020494", papel="incorporada (IGTA3 encerrada)", tipo="reorganizacao", trat="predecessora",
         data="2021-11-18", conhec="2021-11-19", contra="", base="IGTA3 negociada até 19/11/2021",
         fontes=["IGTI_2021_FR_homologacao.bin"], pred=["IGTA3"], suc=[], rot="IESC incorporada pela Iguatemi (18/11/2021)", obs=""),
    # PRIO / Dommo
    dict(evento="EVT040", cid="BR_CVM_022187", papel="adquirente da Dommo", tipo="incorporacao", trat="aquisicao",
         data="2022-09-01", conhec="2022-09-01", contra="BR_CVM_027740",
         base="fato relevante 'Aquisição Dommo' de 01/09/2022 (corpo em imagem; data pelo índice IPE); incorporação de ações em 09/01/2023 (data_referencia_b3)",
         fontes=["PRIO_2022_FR_aquisicao_dommo.bin", "PRIO_2023_FR_procedimentos_pagamento.bin", "PRIO_022187_ITR_2022-09-30_v1_121259.bin"],
         pred=["DMMO3"], suc=["PRIO3"], rot="PRIO: aquisição da Dommo (01/09/2022)",
         obs="Não material: ativo da Dommo (344 mi em 30/06/2022) ≈ 2% do ativo da PRIO (16.292 mi). O salto do 1T23 é Albacora Leste (compra de ativo, fora do escopo)."),
    dict(evento="EVT040", cid="BR_CVM_027740", papel="adquirida (DMMO3 encerrada em 06/01/2023)", tipo="incorporacao", trat="predecessora",
         data="2022-09-01", conhec="2022-09-01", contra="", base="último pregão de DMMO3 em 06/01/2023",
         fontes=["PRIO_2023_FR_procedimentos_pagamento.bin"], pred=["DMMO3"], suc=[], rot="Dommo adquirida pela PRIO (2022-2023)", obs=""),
    # TIM
    dict(evento="EVT015", cid="BR_CVM_024929", papel="incorporadora da controladora TIM Participações", tipo="reorganizacao",
         trat="sem_mudanca_de_perimetro", data="2020-09-28", conhec="2020-09-28", contra="BR_CVM_017639",
         base="AGEs de 31/08/2020; incorporação consumada em 28/09/2020 com a listagem no Novo Mercado; TIMS3 a partir de 13/10/2020",
         fontes=["TIMS_2020_FR_aprovacao_reorg.bin", "TIMS_2020_FR_conclusao_reorg.bin"], pred=["TIMP3"], suc=["TIMS3"],
         rot="TIM S.A.: incorporação da TIM Participações (28/09/2020)", obs="Ativo 39.334→39.790 mi; comparativo igual ao original."),
    dict(evento="EVT015", cid="BR_CVM_017639", papel="incorporada (TIMP3 encerrada)", tipo="reorganizacao", trat="predecessora",
         data="2020-09-28", conhec="2020-09-28", contra="", base="TIMP3 negociada até 09/10/2020", fontes=["TIMS_2020_FR_conclusao_reorg.bin"],
         pred=["TIMP3"], suc=[], rot="TIM Participações incorporada pela TIM S.A. (28/09/2020)", obs=""),
    # Ambev
    dict(evento="EVT019", cid="BR_CVM_023264", papel="holding que recebe o controle da Companhia de Bebidas", tipo="reorganizacao",
         trat="reorganizacao_com_predecessora", data="2013-06-18", conhec="2013-06-18", contra="",
         base="contribuição das ações da Companhia de Bebidas à Ambev S.A. comunicada em 18/06/2013 (dia exato não legível no texto; 2T13); incorporação de ações aprovada em 30/07/2013; ABEV3 em 11/11/2013",
         fontes=["ABEV_2013_CM_aquisicao.bin", "ABEV_2013_CM_incorporacao_acoes.bin", "ABEV_2013_AV_stock_swap.bin"],
         pred=["AMBV3", "AMBV4"], suc=["ABEV3"], rot="Ambev S.A.: recebe o controle da Companhia de Bebidas (2T13)",
         obs="Comparativo na base da predecessora (receita 1S12 = 14.061 mi, inexistente na holding): crescimento comparável; nível marcado pela regra cronológica."),
    # Natura
    dict(evento="EVT020", cid="BR_CVM_024783", papel="holding que incorpora as ações da Natura Cosméticos", tipo="reorganizacao",
         trat="reorganizacao_com_predecessora", data="2019-12-17", conhec="2019-12-16", contra="",
         base="consumação da incorporação de ações em 17/12/2019 (fato relevante de 16/12/2019); NTCO3 em 18/12/2019",
         fontes=["NTCO_2019_FR_consumacao_inc_acoes.bin"], pred=["NATU3"], suc=["NTCO3"], rot="Natura &Co: incorpora ações da Natura Cosméticos (17/12/2019)",
         obs="DFP 2019 da holding com comparativo da predecessora (receita 2018 = 13.397 mi = Natura Cosméticos): crescimento comparável; ativo anterior da holding = 0 (nível marcado)."),
    dict(evento="EVT020", cid="BR_CVM_019550", papel="ações incorporadas pela Natura &Co (NATU3 encerrada)", tipo="reorganizacao",
         trat="predecessora", data="2019-12-17", conhec="2019-12-16", contra="", base="último pregão de NATU3 em 17/12/2019",
         fontes=["NTCO_2019_FR_consumacao_inc_acoes.bin"], pred=["NATU3"], suc=[], rot="Natura Cosméticos vira subsidiária (17/12/2019)",
         obs="Demonstrações próprias sem quebra."),
    dict(evento="E13-NTCO-2020", cid="BR_CVM_024783", papel="adquirente da Avon Products", tipo="combinacao_negocios", trat="aquisicao",
         data="2020-01-03", conhec="2020-01-03", contra="", base="consumação da incorporação da Nectarine Merger Sub I (Avon) em 03/01/2020",
         fontes=["NTCO_2020_FR_consumacao_avon.bin"], pred=[], suc=["NTCO3"], rot="Natura &Co: aquisição da Avon (03/01/2020)",
         obs="Evento fora da planilha (a EVT020 só registra a criação da holding)."),
    dict(evento="EVT041", cid="BR_CVM_019550", papel="incorpora a controladora Natura &Co Holding", tipo="incorporacao",
         trat="incorporacao_da_controladora", data="2025-07-01", conhec="2025-06-23", contra="",
         base="data de consumação da incorporação 01/07/2025 (fato relevante de 23/06/2025); NATU3 volta em 02/07/2025",
         fontes=["NATU_2025_FR_fechamento_incorporacao.bin"], pred=["NTCO3"], suc=["NATU3"], rot="Natura Cosméticos: incorpora a Natura &Co (01/07/2025)",
         obs="Comparativo não reapresentado; ativo 20.092→29.047 mi."),
    dict(evento="EVT041", cid="BR_CVM_024783", papel="incorporada (NTCO3 encerrada em 01/07/2025)", tipo="incorporacao", trat="predecessora",
         data="2025-07-01", conhec="2025-06-23", contra="", base="data de corte 01/07/2025", fontes=["NATU_2025_FR_fechamento_incorporacao.bin"],
         pred=["NTCO3"], suc=[], rot="Natura &Co incorporada pela Natura Cosméticos (01/07/2025)", obs=""),
    # AES Tietê / AES Brasil / Auren / CESP
    dict(evento="EVT021", cid="BR_CVM_025640", papel="holding nova que recebe a AES Tietê; companhia nova na v11", tipo="reorganizacao",
         trat="reorganizacao_sem_reapresentacao", data="2021-03-26", conhec="2021-03-23",
         contra="", base="titulares de AES Tietê no encerramento de 26/03/2021 recebem AES Brasil; AESB3 a partir de 29/03/2021 (fato relevante de 23/03/2021)",
         fontes=["AESB_2021_FR_efetivacao_reestruturacao.bin"], pred=["TIET3", "TIET4", "TIET11"], suc=["AESB3"],
         rot="AES Brasil: recebe a AES Tietê (26/03/2021)",
         obs="Receita do 1T21 = 0 e comparativos de 2021 sem a AES Tietê antes do evento: crescimento de 2022 e nível de 2021 marcados."),
    dict(evento="EVT021", cid="BR_CVM_018970", papel="ações incorporadas pela AES Brasil (TIET encerradas)", tipo="reorganizacao",
         trat="predecessora", data="2021-03-26", conhec="2021-03-23", contra="", base="último pregão de TIET3/TIET4/TIET11 em 26/03/2021",
         fontes=["AESB_2021_FR_efetivacao_reestruturacao.bin"], pred=["TIET3", "TIET4", "TIET11"], suc=[], rot="AES Tietê vira subsidiária (26/03/2021)",
         obs="Demonstrações próprias sem quebra (ativo 10.034→9.614 mi)."),
    dict(evento="E13-AURE-2022", cid="BR_CVM_026620", papel="VTRM incorpora a Votorantim Geração de Energia e recebe aporte do CPP; companhia nova na v11",
         tipo="reorganizacao", trat="aquisicao", data="2022-02-03", conhec="2022-02-04", contra="",
         base="conclusão da Operação VTRM em 03/02/2022 (incorporação da VGE e aporte de R$ 1,5 bi), fato relevante da CESP de 04/02/2022",
         fontes=["CESP_2022_FR_conclusao_operacao_vtrm.bin"], pred=[], suc=["AURE3"], rot="Auren (VTRM): incorpora a VGE (03/02/2022)",
         obs="Evento fora da planilha; é ele que explica o salto do ativo da VTRM no 1T22 (CESP já era controlada)."),
    dict(evento="EVT022", cid="BR_CVM_026620", papel="incorporadora das ações da CESP (já controlada)", tipo="combinacao_negocios",
         trat="sem_mudanca_de_perimetro", data="2022-03-25", conhec="2022-03-24", contra="BR_CVM_002577",
         base="data de fechamento da incorporação de ações da CESP 25/03/2022; AURE3 a partir de 28/03/2022",
         fontes=["AURE_2022_FR_closing_reorg.bin"], pred=["CESP3", "CESP5", "CESP6"], suc=["AURE3"],
         rot="Auren: incorporação de ações da CESP (25/03/2022)", obs="CESP já consolidada pela VTRM (controladora direta)."),
    dict(evento="EVT022", cid="BR_CVM_002577", papel="ações incorporadas pela Auren (CESP encerradas)", tipo="combinacao_negocios",
         trat="predecessora", data="2022-03-25", conhec="2022-03-24", contra="", base="último pregão das ações CESP em 25/03/2022",
         fontes=["AURE_2022_FR_closing_reorg.bin"], pred=["CESP3", "CESP5", "CESP6"], suc=[], rot="CESP vira subsidiária da Auren (25/03/2022)",
         obs="Demonstrações próprias sem quebra (ativo 14.427→14.406 mi)."),
    dict(evento="EVT029", cid="BR_CVM_026620", papel="adquirente da AES Brasil", tipo="combinacao_negocios", trat="aquisicao",
         data="2024-10-31", conhec="2024-10-31", contra="BR_CVM_025640",
         base="fechamento da combinação em 31/10/2024; data_referencia_b3 01/11/2024",
         fontes=["AURE_2024_FR_closing_aes.bin", "AESB_2024_FR_conclusao_combinacao.bin"], pred=["AESB3"], suc=["AURE3"],
         rot="Auren: combinação com a AES Brasil (31/10/2024)", obs=""),
    dict(evento="EVT029", cid="BR_CVM_025640", papel="adquirida (AESB3 encerrada)", tipo="combinacao_negocios", trat="predecessora",
         data="2024-10-31", conhec="2024-10-31", contra="", base="último pregão de AESB3 em 31/10/2024",
         fontes=["AESB_2024_FR_conclusao_combinacao.bin"], pred=["AESB3"], suc=[], rot="AES Brasil incorporada pela Auren (31/10/2024)", obs=""),
    dict(evento="E13-SOMA-2021", cid="BR_CVM_025011", papel="adquirente da Cia. Hering; companhia nova na v11", tipo="combinacao_negocios",
         trat="aquisicao", data="2021-09-17", conhec="2021-09-17", contra="",
         base="fechamento do negócio Hering em 17/09/2021", fontes=["SOMA_2021_FR_fechamento_hering.bin"], pred=["HGTX3"], suc=["SOMA3"],
         rot="Grupo Soma: aquisição da Hering (17/09/2021)", obs="Evento fora da planilha."),
    # Rumo (ex-ALL, CVM 17450)
    dict(evento="EVT023", cid="BR_CVM_017450", papel="ALL: ações incorporadas pela Rumo Logística (CVM 23450)", tipo="combinacao_negocios",
         trat="sem_mudanca_de_perimetro", data="2015-04-01", conhec="2015-03-27", contra="",
         base="condições cumpridas; RUMO3 já com a incorporação a partir de 01/04/2015 e ALLL3 encerrada em 31/03/2015",
         fontes=["RAIL_2015_FR_conclusao_fusao.bin", "RAIL_2015_AV_conclusao.bin"], pred=["ALLL3"], suc=["RUMO3"],
         rot="ALL: ações incorporadas pela Rumo Logística (01/04/2015)",
         obs="Demonstrações da CVM 17450 sem quebra (ativo 15.432→15.142 mi). Atenção: de 01/04/2015 a 10/03/2017 o papel RUMO3 era da Rumo Logística (CVM 23450), não da CVM 17450."),
    dict(evento="E13-RAIL-2016", cid="BR_CVM_017450", papel="Rumo S.A. (ex-ALL) incorpora a controladora Rumo Logística", tipo="incorporacao",
         trat="incorporacao_da_controladora", data="2016-12-31", conhec="2016-12-30", contra="",
         base="incorporação com plena eficácia a partir de 31/12/2016 (aviso de 30/12/2016); RAIL3 a partir de 13/03/2017",
         fontes=["RAIL_2016_FR_reorganizacao.bin", "RAIL_2016_AV_aprovacao_reorg.bin"], pred=["RUMO3"], suc=["RAIL3"],
         rot="Rumo S.A.: incorpora a Rumo Logística (31/12/2016)",
         obs="Evento fora da planilha (a EVT042 só registra a troca RUMO3→RAIL3). Ativo 16.594→23.031 mi; comparativos não reapresentados."),
    # JSL / Simpar
    dict(evento="EVT024", cid="BR_CVM_022020", papel="cindida: transfere as controladas à Simpar e fica só com logística", tipo="reorganizacao",
         trat="cisao_com_reapresentacao", data="2020-08-05", conhec="2020-08-05", contra="",
         base="AGEs de 05/08/2020 aprovaram a incorporação de ações pela Simpar e a cisão parcial; JSL subsidiária integral nessa data",
         fontes=["JSLG_2020_FR_reorganizacao.bin", "JSLG_2020_CM_implementacao.bin"], pred=["JSLG3"], suc=["SIMH3", "JSLG11"],
         rot="JSL: cisão parcial para a Simpar (05/08/2020)",
         obs="Ativo 22.603→4.187 mi; comparativo de receita reapresentado para a logística (2.319 contra 7.054 mi originais em 9M19)."),
    dict(evento="EVT024", cid="BR_CVM_025003", papel="holding que recebe o grupo JSL (demonstrações na base da predecessora)", tipo="reorganizacao",
         trat="sem_mudanca_de_perimetro", data="2020-08-05", conhec="2020-08-05", contra="",
         base="AGEs de 05/08/2020; SIMH3 a partir de 18/09/2020", fontes=["JSLG_2020_FR_reorganizacao.bin", "JSLG_2020_CM_implementacao.bin"],
         pred=["JSLG3"], suc=["SIMH3"], rot="Simpar: recebe o grupo JSL (05/08/2020)",
         obs="Primeiros documentos já com o grupo inteiro (ativo 23.618→22.774 mi)."),
]

ROTULO_TRAT = {
    "aquisicao": "aquisição (comparativos não reapresentados)",
    "aquisicao_reversa": "aquisição reversa (comparativo da adquirente contábil)",
    "reorganizacao_sem_reapresentacao": "reorganização sem reapresentação dos comparativos",
    "incorporacao_da_controladora": "incorporação da controladora (sem reapresentação)",
    "reorganizacao_com_predecessora": "reorganização com demonstrações da predecessora",
    "cisao_com_reapresentacao": "cisão com comparativo reapresentado",
    "sem_mudanca_de_perimetro": "sem mudança de perímetro consolidado",
    "predecessora": "predecessora/adquirida (demonstrações próprias sem quebra)",
}


def ler_painel(caminho: Path, obs: Path | None) -> pd.DataFrame:
    p = (pl.scan_parquet(caminho)
         .select(["company_id", "name", "formation_date", "reference_date", "ticker", "entry_3m", "exit_3m"])
         .collect().to_pandas())
    p["formation_date"] = pd.to_datetime(p["formation_date"])
    p["reference_date"] = pd.to_datetime(p["reference_date"])
    if obs is not None and obs.exists():
        o = (pl.scan_parquet(obs)
             .select(["company_id", "formation_date", "revenue_growth_months", "revenue_growth_expected_months",
                      "included_main", "primary_exclusion", "entry_date", "exit_date", "return_known_date",
                      "same_statement_as_previous_date"])
             .collect().to_pandas())
        o["formation_date"] = pd.to_datetime(o["formation_date"])
        p = p.merge(o, on=["company_id", "formation_date"], how="left", validate="one_to_one")
    for c in ["entry_date", "exit_date", "return_known_date"]:
        if c in p:
            p[c] = pd.to_datetime(p[c], errors="coerce")
    if "entry_date" not in p:
        p["entry_date"] = pd.NaT
        p["exit_date"] = pd.NaT
    p["entry_date"] = p["entry_date"].fillna(pd.to_datetime(p["entry_3m"], errors="coerce"))
    p["exit_date"] = p["exit_date"].fillna(pd.to_datetime(p["exit_3m"], errors="coerce"))
    return p


def ler_contabil() -> pd.DataFrame:
    ids = sorted({e["cid"] for e in EV} | {e["contra"] for e in EV if e["contra"]})
    v = (pl.scan_parquet(V10G).filter(pl.col("company_id").is_in(ids))
         .select(["company_id", "reference_date", "assets", "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year"])
         .collect().to_pandas())
    v["origem_contabil"] = "painel v10g"
    # companhias novas da v11: contas candidatas consolidadas (ativo total 1; receita 3.01 acumulada no ano)
    c = (pl.scan_parquet(CONTAS_V11)
         .filter(pl.col("company_id").is_in(NOVAS_V11) & pl.col("account_code").is_in(["1", "3.01"]) & pl.col("consolidated"))
         .select(["company_id", "reference_date", "filing_version", "account_code", "exercise_order", "start_date", "end_date",
                  "analytic_value"]).collect().to_pandas())
    c["valor"] = c["analytic_value"].astype(float)
    c = c.sort_values("filing_version").groupby(["company_id", "reference_date", "account_code", "exercise_order",
                                                 "start_date", "end_date"], dropna=False).last().reset_index()
    linhas = []
    for (cid, ref), g in c.groupby(["company_id", "reference_date"]):
        a = g[(g.account_code == "1") & (g.end_date == ref)]["valor"]
        cur = g[(g.account_code == "3.01") & (g.exercise_order == "ÚLTIMO") & (g.start_date == ref[:4] + "-01-01")]["valor"]
        comp = g[(g.account_code == "3.01") & (g.exercise_order == "PENÚLTIMO") & (g.start_date.fillna("").str[5:] == "01-01")]["valor"]
        linhas.append(dict(company_id=cid, reference_date=ref, assets=a.iloc[0] if len(a) else np.nan,
                           revenue_ytd_same_doc=cur.iloc[0] if len(cur) else np.nan,
                           revenue_ytd_same_doc_prior_year=comp.iloc[0] if len(comp) else np.nan,
                           origem_contabil="contas candidatas v11 (basic_candidate_accounts_v11)"))
    v = pd.concat([v[~v.company_id.isin(NOVAS_V11)], pd.DataFrame(linhas)], ignore_index=True)
    v["reference_date"] = pd.to_datetime(v["reference_date"])
    return v.sort_values(["company_id", "reference_date"]).reset_index(drop=True)


def pregoes_cotahist(tickers: list[str]) -> pd.DataFrame:
    """Datas com negócio no lote padrão (BDI 02) da COTAHIST, por ticker."""
    fs = sorted(glob.glob(str(COTAHIST / "COTAHIST_VISTA_*.parquet")))
    lf = pl.concat([pl.scan_parquet(f).select(["date", "ticker", "bdi_code"]) for f in fs], how="vertical_relaxed")
    x = (lf.filter(pl.col("ticker").is_in(tickers) & (pl.col("bdi_code") == "02"))
         .select(["ticker", "date"]).unique().collect().to_pandas())
    x["date"] = pd.to_datetime(x["date"])
    return x.sort_values(["ticker", "date"]).reset_index(drop=True)


def fim_de_bloco(datas: pd.Series, d: pd.Timestamp) -> str:
    """Último pregão de um bloco contínuo (sem negócio nos 30 dias seguintes) entre d-30 e d+120."""
    s = datas.sort_values().reset_index(drop=True)
    prox = s.shift(-1)
    ok = s[(s >= d - pd.Timedelta(days=30)) & (s <= d + pd.Timedelta(days=120)) &
           (prox.isna() | ((prox - s).dt.days > 30))]
    return ok.min().date().isoformat() if len(ok) else "sem interrupção"


def inicio_de_bloco(datas: pd.Series, d: pd.Timestamp) -> str:
    """Primeiro pregão de um bloco novo (sem negócio nos 30 dias anteriores) entre d-120 e d+365."""
    s = datas.sort_values().reset_index(drop=True)
    ant = s.shift(1)
    ok = s[(s >= d - pd.Timedelta(days=120)) & (s <= d + pd.Timedelta(days=365)) &
           (ant.isna() | ((s - ant).dt.days > 30))]
    return ok.min().date().isoformat() if len(ok) else "mantido (negociação contínua)"


def caracterizar(e: dict, v: pd.DataFrame) -> dict:
    d = pd.Timestamp(e["data"])
    g = v[v.company_id == e["cid"]].set_index("reference_date").sort_index()
    pre = g[g.index < d]
    pos = g[g.index >= d]
    r = dict(referencia_pre=pd.NaT, ativo_pre_mi=np.nan, referencia_pos=pd.NaT, ativo_pos_mi=np.nan, dln_ativo_trimestre=np.nan,
             ativo_contraparte_pre_mi=np.nan, razao_contraparte=np.nan, comparativo_receita_pos_sobre_original=np.nan,
             origem_contabil=g["origem_contabil"].iloc[0] if len(g) else "")
    if len(pre):
        r["referencia_pre"], r["ativo_pre_mi"] = pre.index[-1], pre["assets"].iloc[-1] / 1e6
    if len(pos):
        r["referencia_pos"], r["ativo_pos_mi"] = pos.index[0], pos["assets"].iloc[0] / 1e6
        k = pos.index[0] - pd.DateOffset(years=1)
        if k in g.index and pd.notna(g.loc[k, "revenue_ytd_same_doc"]) and g.loc[k, "revenue_ytd_same_doc"]:
            r["comparativo_receita_pos_sobre_original"] = pos["revenue_ytd_same_doc_prior_year"].iloc[0] / g.loc[k, "revenue_ytd_same_doc"]
    if r["ativo_pre_mi"] > 0 and r["ativo_pos_mi"] > 0:
        r["dln_ativo_trimestre"] = float(np.log(r["ativo_pos_mi"] / r["ativo_pre_mi"]))
    if e["contra"]:
        h = v[(v.company_id == e["contra"]) & (v.reference_date < d)].sort_values("reference_date")
        if len(h) and pd.notna(h["assets"].iloc[-1]):
            r["ativo_contraparte_pre_mi"] = h["assets"].iloc[-1] / 1e6
            if r["ativo_pre_mi"] > 0:
                r["razao_contraparte"] = r["ativo_contraparte_pre_mi"] / r["ativo_pre_mi"]
    # materialidade
    if e["trat"] not in TIPOS_COM_QUEBRA:
        r["quebra_contabil_material"] = False
        r["criterio_materialidade"] = "sem quebra: " + ROTULO_TRAT[e["trat"]]
    elif pd.notna(r["razao_contraparte"]):
        r["quebra_contabil_material"] = bool(r["razao_contraparte"] >= 0.10)
        r["criterio_materialidade"] = f"ativo da contraparte / ativo antes do evento = {r['razao_contraparte']:.3f} (corte 0,10)"
    elif pd.isna(r["ativo_pre_mi"]) or (r["ativo_pre_mi"] < 0.05 * max(r["ativo_pos_mi"], 1e-9)):
        r["quebra_contabil_material"] = True
        r["criterio_materialidade"] = "entidade criada ou transformada no evento (sem documento anterior ou ativo anterior < 5% do posterior)"
    else:
        r["quebra_contabil_material"] = bool(abs(r["dln_ativo_trimestre"]) >= 0.10)
        r["criterio_materialidade"] = f"|Δln ativo| no trimestre = {abs(r['dln_ativo_trimestre']):.3f} (corte 0,10)"
    return r


def meses_crescimento(row) -> float:
    for c in ("revenue_growth_months", "revenue_growth_expected_months"):
        if c in row and pd.notna(row[c]) and row[c] > 0:
            return float(row[c])
    return float(row["reference_date"].month)


def bandeiras(ref: pd.Timestamp, meses: float, d: pd.Timestamp, e: dict, v: pd.DataFrame) -> tuple[bool, bool, str]:
    ini_atual = (ref + pd.Timedelta(days=1)) - pd.DateOffset(months=int(round(meses)))
    ini_comp = ini_atual - pd.DateOffset(years=1)
    cresc = bool(ini_comp < d <= ref)
    nivel = bool(ref - pd.DateOffset(years=1) < d <= ref)
    nota = ""
    if cresc and e["trat"] == "reorganizacao_com_predecessora":
        cresc, nota = False, "crescimento comparável: comparativo da predecessora"
    elif cresc and e["trat"] == "cisao_com_reapresentacao":
        g = v[v.company_id == e["cid"]].set_index("reference_date")
        k = ref - pd.DateOffset(years=1)
        comp = g.loc[ref, "revenue_ytd_same_doc_prior_year"] if ref in g.index else np.nan
        orig = g.loc[k, "revenue_ytd_same_doc"] if k in g.index else np.nan
        if k >= d:
            cresc, nota = False, "crescimento comparável: o documento de 12 meses antes já é posterior à cisão (mesma base)"
        elif pd.notna(comp) and pd.notna(orig) and orig and abs(comp / orig - 1) > 0.02:
            cresc, nota = False, f"crescimento comparável: comparativo reapresentado ({comp/1e6:,.0f} contra {orig/1e6:,.0f} mi originais)"
        else:
            nota = "comparativo igual ao original anterior à cisão"
    return cresc, nivel, nota


def projetar_v11(docs: Path, pregoes: pd.DataFrame) -> pd.DataFrame:
    d = pl.scan_parquet(docs).filter(pl.col("company_id").is_in(NOVAS_V11)).select(
        ["company_id", "reference_date", "filing_version", "filing_date"]).collect().to_pandas()
    d["reference_date"] = pd.to_datetime(d["reference_date"])
    d["filing_date"] = pd.to_datetime(d["filing_date"])
    d = d.groupby(["company_id", "reference_date"], as_index=False)["filing_date"].min()
    ticker = {"BR_CVM_025011": "SOMA3", "BR_CVM_025640": "AESB3", "BR_CVM_026620": "AURE3"}
    datas = pd.date_range("2011-06-30", "2026-06-30", freq="QE")
    linhas = []
    for cid, t in ticker.items():
        datas_t = pregoes.loc[pregoes.ticker == t, "date"]
        if datas_t.empty:
            continue
        ini, fim = datas_t.min(), datas_t.max()
        g = d[d.company_id == cid]
        for f in datas:
            if f < ini or f >= fim:
                continue
            k = g[g.filing_date <= f]
            if k.empty:
                continue
            ref = k.reference_date.max()
            if (f - ref).days > 200:
                continue
            linhas.append(dict(company_id=cid, name="", formation_date=f, reference_date=ref, ticker=t,
                               revenue_growth_months=np.nan, revenue_growth_expected_months=np.nan,
                               included_main=np.nan, origem="v11_projecao"))
    return pd.DataFrame(linhas)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--painel", default=str(PAINEL_V9))
    ap.add_argument("--observacoes", default=str(OBS_V9))
    ap.add_argument("--sem-projecao", action="store_true")
    a = ap.parse_args()

    planilha = pd.read_excel(PLANILHA, sheet_name="Eventos").fillna("")
    planilha = planilha.set_index("event_id")
    fontes = {Path(x["arquivo"]).name: x for x in json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))}
    v = ler_contabil()
    todos_tickers = sorted({t for e in EV for t in e["pred"] + e["suc"]})
    pregoes = pregoes_cotahist(todos_tickers)

    painel = ler_painel(Path(a.painel), Path(a.observacoes) if a.observacoes else None)
    nomes_v11 = pd.read_parquet(RAIZ / "data/research/round15/universo_v11.parquet", columns=["company_id", "name"])
    nomes_v11 = dict(zip(nomes_v11.company_id, nomes_v11.name))
    painel["origem"] = "painel_formacao_v9" if Path(a.painel) == PAINEL_V9 else "painel_formacao"
    if not a.sem_projecao:
        proj = projetar_v11(DOCS_V11, pregoes)
        proj = proj[~proj.set_index(["company_id", "formation_date"]).index.isin(
            painel.set_index(["company_id", "formation_date"]).index)]
        painel = pd.concat([painel, proj], ignore_index=True)
    assert not painel.duplicated(["company_id", "formation_date"]).any()

    # ---------------- eventos ----------------
    linhas_ev, longas, relacoes = [], [], []
    for e in EV:
        d = pd.Timestamp(e["data"])
        r = caracterizar(e, v)
        ref_pl = planilha.loc[e["evento"]] if e["evento"] in planilha.index else None
        p = painel[painel.company_id == e["cid"]]
        afet = []
        for _, row in p.iterrows():
            ref = row["reference_date"]
            if r["quebra_contabil_material"]:
                cresc, nivel, nota = bandeiras(ref, meses_crescimento(row), d, e, v)
            else:
                cresc, nivel, nota = False, False, ""
            if cresc or nivel:
                afet.append(row["formation_date"])
                longas.append(dict(company_id=e["cid"], formation_date=row["formation_date"], reference_date=ref,
                                   evento_id=e["evento"], evento_societario=e["rot"], data_evento_economico=d,
                                   data_conhecimento_evento=pd.Timestamp(e["conhec"]),
                                   quebra_comparabilidade_crescimento=cresc, quebra_comparabilidade_nivel=nivel,
                                   nota_crescimento=(f"{e['evento']}: {nota}" if nota else ""), ticker=row.get("ticker"), included_main_v9=row.get("included_main"),
                                   origem=row.get("origem")))
            # relação da formação com o evento (retorno e sinal anterior), para todos os papéis
            ent, sai = row.get("entry_date"), row.get("exit_date")
            if pd.notna(ent) and pd.notna(sai) and ent <= d <= sai:
                relacoes.append(dict(company_id=e["cid"], formation_date=row["formation_date"], reference_date=ref,
                                     evento_id=e["evento"], papel=e["papel"], data_evento_economico=d,
                                     tipo_relacao="janela_de_retorno_contem_o_evento", entrada=ent, saida=sai,
                                     data_retorno_conhecido=row.get("return_known_date", sai) if pd.notna(row.get("return_known_date")) else sai,
                                     included_main_v9=row.get("included_main"), origem=row.get("origem")))
            if ref < d <= row["formation_date"]:
                relacoes.append(dict(company_id=e["cid"], formation_date=row["formation_date"], reference_date=ref,
                                     evento_id=e["evento"], papel=e["papel"], data_evento_economico=d,
                                     tipo_relacao="sinal_anterior_ao_evento_em_formacao_posterior", entrada=ent, saida=sai,
                                     data_retorno_conhecido=row.get("return_known_date") if pd.notna(row.get("return_known_date")) else sai,
                                     evento_conhecido_na_formacao=pd.Timestamp(e["conhec"]) <= row["formation_date"],
                                     included_main_v9=row.get("included_main"), origem=row.get("origem")))
        afet_v9 = p[p.formation_date.isin(afet) & (p.origem != "v11_projecao")]
        d_b3 = pd.Timestamp(ref_pl["data_referencia_b3"]) if ref_pl is not None else d
        d_fim = max(d, d_b3 - pd.Timedelta(days=1))
        ultimo_pred = "; ".join(f"{t} {fim_de_bloco(pregoes.loc[pregoes.ticker == t, 'date'], d_fim)}"
                                for t in e["pred"] if (pregoes.ticker == t).any())
        primeiro_suc = "; ".join(f"{t} {inicio_de_bloco(pregoes.loc[pregoes.ticker == t, 'date'], d)}"
                                 for t in e["suc"] if (pregoes.ticker == t).any())
        linhas_ev.append(dict(
            evento_id=e["evento"], evento_ref_planilha=e["evento"] if ref_pl is not None else "",
            company_id=e["cid"], empresa=(p["name"].dropna().iloc[0] if (p["name"].dropna() != "").any()
                                          else nomes_v11.get(e["cid"], "")),
            papel=e["papel"], tipo=e["tipo"], tratamento_contabil=e["trat"], data_evento_economico=d.date().isoformat(),
            base_da_data=e["base"],
            data_referencia_b3=(pd.Timestamp(ref_pl["data_referencia_b3"]).date().isoformat() if ref_pl is not None else ""),
            ultimo_pregao_predecessor_planilha=(pd.Timestamp(ref_pl["ultimo_pregao_predecessor"]).date().isoformat() if ref_pl is not None else ""),
            primeiro_pregao_sucessor_planilha=(pd.Timestamp(ref_pl["primeiro_pregao_sucessor"]).date().isoformat() if ref_pl is not None else ""),
            quebra_contabil_planilha=(bool(ref_pl["quebra_contabil"]) if ref_pl is not None else None),
            ultimo_pregao_cotahist=ultimo_pred, primeiro_pregao_cotahist=primeiro_suc,
            data_conhecimento_evento=e["conhec"],
            referencia_pre=r["referencia_pre"].date().isoformat() if pd.notna(r["referencia_pre"]) else "",
            ativo_pre_mi=round(r["ativo_pre_mi"], 1) if pd.notna(r["ativo_pre_mi"]) else None,
            referencia_pos=r["referencia_pos"].date().isoformat() if pd.notna(r["referencia_pos"]) else "",
            ativo_pos_mi=round(r["ativo_pos_mi"], 1) if pd.notna(r["ativo_pos_mi"]) else None,
            dln_ativo_trimestre=round(r["dln_ativo_trimestre"], 4) if pd.notna(r["dln_ativo_trimestre"]) else None,
            contraparte_company_id=e["contra"],
            ativo_contraparte_pre_mi=round(r["ativo_contraparte_pre_mi"], 1) if pd.notna(r["ativo_contraparte_pre_mi"]) else None,
            razao_contraparte=round(r["razao_contraparte"], 4) if pd.notna(r["razao_contraparte"]) else None,
            comparativo_receita_pos_sobre_original=(round(r["comparativo_receita_pos_sobre_original"], 4)
                                                    if pd.notna(r["comparativo_receita_pos_sobre_original"]) else None),
            quebra_contabil_material=r["quebra_contabil_material"], criterio_materialidade=r["criterio_materialidade"],
            origem_contabil=r["origem_contabil"],
            primeira_formacao_afetada=(min(afet).date().isoformat() if afet else ""),
            ultima_formacao_afetada=(max(afet).date().isoformat() if afet else ""),
            n_formacoes_afetadas_v9=int(len(afet_v9)),
            n_formacoes_afetadas_v9_incluidas=int(afet_v9["included_main"].fillna(False).astype(bool).sum()) if len(afet_v9) else 0,
            n_formacoes_afetadas_v11_projecao=int(len(afet) - len(afet_v9)),
            fontes="; ".join(f"fontes/{f}" for f in e["fontes"]),
            fontes_sha256="; ".join(fontes[f]["sha256"][:16] for f in e["fontes"] if f in fontes),
            data_disponibilidade_fontes="; ".join(str(fontes[f].get("data_disponibilidade")) for f in e["fontes"] if f in fontes),
            observacao=e["obs"]))
        faltam = [f for f in e["fontes"] if f not in fontes]
        if faltam:
            raise SystemExit(f"fonte não registrada: {faltam}")

    eventos = pd.DataFrame(linhas_ev)
    longa = pd.DataFrame(longas)
    rel = pd.DataFrame(relacoes)

    # ---------------- alertas: uma linha por company_id x formation_date ----------------
    def junta(s):
        return "; ".join(dict.fromkeys(str(x) for x in s if str(x)))
    alert = (longa.sort_values(["company_id", "formation_date", "data_evento_economico"])
             .groupby(["company_id", "formation_date"], as_index=False)
             .agg(quebra_comparabilidade_crescimento=("quebra_comparabilidade_crescimento", "any"),
                  quebra_comparabilidade_nivel=("quebra_comparabilidade_nivel", "any"),
                  evento_societario=("evento_societario", junta),
                  data_evento_economico=("data_evento_economico", "max"),
                  datas_eventos_economicos=("data_evento_economico", lambda s: junta(x.date().isoformat() for x in s)),
                  reference_date=("reference_date", "first"),
                  evento_ids=("evento_id", junta),
                  data_conhecimento_evento=("data_conhecimento_evento", "max"),
                  nota_crescimento=("nota_crescimento", junta),
                  ticker=("ticker", "first"),
                  included_main_v9=("included_main_v9", "first"),
                  origem=("origem", "first")))
    alert["evento_conhecido_na_formacao"] = alert["data_conhecimento_evento"] <= alert["formation_date"]
    for df in (alert, longa, rel):
        for c in df.columns:
            if pd.api.types.is_datetime64_any_dtype(df[c]):
                df[c] = df[c].dt.strftime("%Y-%m-%d")
    cols = ["company_id", "formation_date", "quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel",
            "evento_societario", "data_evento_economico", "reference_date", "evento_ids", "datas_eventos_economicos",
            "data_conhecimento_evento",
            "evento_conhecido_na_formacao", "nota_crescimento", "ticker", "included_main_v9", "origem"]
    alert = alert[cols]

    eventos.to_csv(PASTA / "eventos_comparabilidade.csv", index=False, encoding="utf-8")
    alert.to_csv(PASTA / "alertas_comparabilidade.csv", index=False, encoding="utf-8")
    longa.to_csv(PASTA / "alertas_por_evento.csv", index=False, encoding="utf-8")
    rel.to_csv(PASTA / "relacao_formacao_evento.csv", index=False, encoding="utf-8")

    # ---------------- triagem recomputada (linhas de partida) ----------------
    tri = pd.read_csv(TRIAGEM, dtype=str, encoding="utf-8-sig")
    mapa = {}
    for e in EV:
        mapa.setdefault((e["evento"], e["cid"]), e)
    rec = []
    for _, t in tri.iterrows():
        e = mapa.get((t["event_id"], t["company_id"]))
        if e is None and t["event_id"] == "EVT030":
            e = mapa[("EVT030", t["company_id"])]
        f, ref = pd.Timestamp(t["formation_date"]), pd.Timestamp(t["reference_date"])
        ent, sai = pd.Timestamp(t["entry_date"]), pd.Timestamp(t["exit_date"])
        d = pd.Timestamp(e["data"])
        a_ = alert[(alert.company_id == t["company_id"]) & (alert.formation_date == f.date().isoformat())]
        rec.append(dict(company_id=t["company_id"], name=t["name"], formation_date=t["formation_date"], reference_date=t["reference_date"],
                        event_id=t["event_id"], data_referencia_b3=t["data_referencia_b3"][:10],
                        cruza_janela_b3=t["cruza_janela_retorno"] == "True",
                        sinal_pre_evento_b3=t["fundamento_pre_evento_em_formacao_pos_evento"] == "True",
                        data_evento_economico=e["data"], tratamento_contabil=e["trat"],
                        cruza_janela_economica=bool(ent <= d <= sai), sinal_pre_evento_economico=bool(ref < d <= f),
                        quebra_comparabilidade_crescimento=bool(a_["quebra_comparabilidade_crescimento"].any()) if len(a_) else False,
                        quebra_comparabilidade_nivel=bool(a_["quebra_comparabilidade_nivel"].any()) if len(a_) else False,
                        alerta_por=(a_["evento_societario"].iloc[0] if len(a_) else "")))
    rec = pd.DataFrame(rec)
    rec.to_csv(PASTA / "triagem_recomputada.csv", index=False, encoding="utf-8")

    # ---------------- triagem mecânica de saltos do ativo não cobertos ----------------
    vv = (pl.scan_parquet(V10G).select(["company_id", "reference_date", "assets"]).collect().to_pandas())
    vv["reference_date"] = pd.to_datetime(vv["reference_date"])
    vv = vv.sort_values(["company_id", "reference_date"])
    vv["ativo_anterior"] = vv.groupby("company_id")["assets"].shift()
    vv["ref_anterior"] = vv.groupby("company_id")["reference_date"].shift()
    vv = vv[(vv.assets > 0) & (vv.ativo_anterior > 0) & ((vv.reference_date - vv.ref_anterior).dt.days <= 100)]
    vv["dln"] = np.log(vv.assets / vv.ativo_anterior)
    s = vv[vv.dln.abs() >= 0.40].copy()
    cobertos = {(e["cid"], pd.Timestamp(e["data"])) for e in EV}
    s["coberto_por_evento_curado"] = [any(c == cid and r0 < dd <= r1 for (c, dd) in cobertos)
                                      for cid, r0, r1 in zip(s.company_id, s.ref_anterior, s.reference_date)]
    inc = painel[painel.included_main.fillna(False).astype(bool)].groupby("company_id").size()
    s["linhas_incluidas_v9_da_companhia"] = s.company_id.map(inc).fillna(0).astype(int)
    s = s[["company_id", "ref_anterior", "reference_date", "ativo_anterior", "assets", "dln", "coberto_por_evento_curado",
           "linhas_incluidas_v9_da_companhia"]]
    s["ativo_anterior"] = (s["ativo_anterior"] / 1e6).round(1)
    s["assets"] = (s["assets"] / 1e6).round(1)
    s["dln"] = s["dln"].round(4)
    s.rename(columns={"assets": "ativo_mi", "ativo_anterior": "ativo_anterior_mi"}).to_csv(
        PASTA / "triagem_saltos_ativo.csv", index=False, encoding="utf-8", date_format="%Y-%m-%d")

    resumo = dict(
        eventos_empresa=len(eventos), eventos_materiais=int(eventos.quebra_contabil_material.sum()),
        alertas=len(alert), alertas_v9=int((alert.origem != "v11_projecao").sum()),
        alertas_v9_incluidas=int(alert[alert.origem != "v11_projecao"].included_main_v9.fillna(False).astype(bool).sum()),
        alertas_v11_projecao=int((alert.origem == "v11_projecao").sum()),
        crescimento=int(alert.quebra_comparabilidade_crescimento.sum()), nivel=int(alert.quebra_comparabilidade_nivel.sum()),
        relacoes=rel.tipo_relacao.value_counts().to_dict() if len(rel) else {},
        saltos_ativo_nao_cobertos=int((~s.coberto_por_evento_curado).sum()),
        saltos_ativo_nao_cobertos_com_linhas_incluidas=int(((~s.coberto_por_evento_curado) & (s.linhas_incluidas_v9_da_companhia > 0)).sum()),
    )
    (PASTA / "resumo_montagem.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(resumo, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
