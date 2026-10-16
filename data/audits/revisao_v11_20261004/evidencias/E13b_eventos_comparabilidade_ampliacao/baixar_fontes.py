"""Baixa do RAD/ENET da CVM as fontes primárias dos eventos societários do E13b.

- Fatos relevantes, comunicados e avisos: localizados no índice IPE da CVM pelo protocolo; data_disponibilidade =
  Data_Entrega do IPE. Os índices IPE não são baixados de novo: são lidos (somente leitura) das cópias do E13
  (../E13_eventos_comparabilidade/fontes/) ou do E08 (../E08_saidas_opa/fontes/), e cada cópia usada fica registrada
  em fontes_locais.json com caminho e sha256.
- Quando o frmDownloadDocumento devolve a página de erro de ~4 KB, o PDF é obtido pela página pública de exibição do
  RAD (baixar.baixar_visualizador_ipe).
- ITR/DFP com notas explicativas: baixados pelo NumeroSequencialDocumento; data_disponibilidade = data de recebimento.

Rodar da raiz do projeto (um processo por vez; só rede e disco):
    python data/audits/revisao_v11_20261004/evidencias/E13b_eventos_comparabilidade_ampliacao/baixar_fontes.py
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import pandas as pd

PASTA = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(PASTA))
from baixar import REGISTRO, baixar, baixar_visualizador_ipe, eh_pagina_de_erro  # noqa: E402

RAIZ = PASTA.parents[4]
E13 = PASTA.parent / "E13_eventos_comparabilidade" / "fontes"
E08 = PASTA.parent / "E08_saidas_opa" / "fontes"
LOCAIS = PASTA / "fontes_locais.json"

# (rótulo, ano do IPE, Protocolo_Entrega ou numProtocolo, descrição curta)
IPE = [
    # ---- grupo 1: aquisições e combinações com conclusão no trimestre do salto (lacuna 2 da verificação do E13) ----
    ("PADT_2020_FR_aprovacao_AGE", "2020", "018414IPE270420200104394811-01", "Ideiasnet: AGE aprova a incorporação de ações da Padtec S.A."),
    ("PADT_2020_FR_conclusao_incorporacao", "2020", "018414IPE010620200104398311-37", "Ideiasnet conclui a incorporação de ações da Padtec S.A."),
    ("OIBR_2014_FR_conclusao_oferta", "2014", "423988", "Oi: lote suplementar e conclusão da oferta pública de ações (aumento de capital com os ativos da PT)"),
    ("OIBR_2014_CM_calendario_combinacao", "2014", "426680", "Oi: calendário da combinação de negócios com a PT"),
    ("UNIP_2013_FR_conclusao_carbocloro", "2013", "379401", "Unipar: conclusão da aquisição de participação na Carbocloro"),
    ("ANIM_2021_FR_fechamento_laureate", "2021", "023248IPE280520210104434411-33", "Ânima: fechamento da transação com o Grupo Laureate"),
    ("ENGI_2018_FR_conclusao_ceron", "2018", "015253IPE301020180104340311-33", "Energisa: conclusão da aquisição da Ceron"),
    ("ENGI_2018_FR_conclusao_eletroacre", "2018", "015253IPE061220180104344010-49", "Energisa: conclusão da aquisição da Eletroacre"),
    ("TECN_2013_FR_aquisicao_dumont", "2013", "371209", "Technos: aquisição do grupo Dumont Saab"),
    ("NATU_2017_FR_reorg_0907", "2017", "019550IPE070920170104298413-83", "Natura: fato relevante de 07/09/2017 (The Body Shop)"),
    ("NATU_2017_CM_conclusao_tbs", "2017", "019550IPE110920170104298905-12", "Natura: conclusão da aquisição da The Body Shop"),
    ("MYPK_2012_FR_conclusao_galaz", "2012", "318088", "Iochpe-Maxion: conclusão da aquisição de 100% do Grupo Galaz"),
    ("MYPK_2012_FR_conclusao_hayes", "2012", "318912", "Iochpe-Maxion: conclusão da aquisição da Hayes Lemmerz"),
    ("ARZZ_2020_FR_conclusao_reserva", "2020", "022349IPE041220200104416905-63", "Arezzo&Co: homologação e conclusão da incorporação do Grupo Reserva"),
    ("LCAM_2017_FR_conclusao_ricci", "2017", "022691IPE110520170104286608-62", "Locamerica: conclusão da combinação de negócios com a Ricci"),
    ("LCAM_2018_FR_conclusao_unidas", "2018", "022691IPE120320180104317105-69", "Locamerica: conclusão da combinação de negócios com a Unidas"),
    ("HAPV_2019_FR_incorporacao_sf", "2019", "024392IPE070820190104368505-50", "Hapvida: incorporação do Grupo São Francisco"),
    ("HAPV_2019_CM_conclusao_sf", "2019", "024392IPE011120190104377010-80", "Hapvida: conclusão da aquisição do Grupo São Francisco"),
    ("HAPV_2019_FR_follow_on", "2019", "024392IPE120720190104365814-15", "Hapvida: oferta pública de ações (follow-on) de julho de 2019"),
    ("CASH_2022_FR_incorporacao_acessopar", "2022", "025232IPE280420220104467905-29", "Méliuz: incorporação de ações da Acessopar (Bankly)"),
    ("CASH_2022_CM_incorporacao_acessopar", "2022", "025232IPE300520220104471113-78", "Méliuz: incorporação de ações da Acessopar (Bankly), comunicado"),
    ("RDOR_2022_FR_consumacao_sulamerica", "2022", "024821IPE201220220104491511-29", "Rede D'Or: consumação da combinação de negócios com a SulAmérica"),
    ("TOKY_2024_FR_conclusao_tokstok", "2024", "025461IPE081120240104560413-48", "Mobly (Grupo Toky): conclui a transação e assume o controle da Tok&Stok"),
    ("BRPR_2012_FR_incorporacao_one", "2012", "327136", "BR Properties: incorporação da One Properties pela companhia"),
    ("BRPR_2012_AV_incorporacao_one", "2012", "327259", "BR Properties: aviso sobre a incorporação da One Properties"),
    ("ABRE_2013_FR_conclusao_wiseup", "2013", "378878", "Abril Educação: conclusão da aquisição da Wise Up"),
    ("LLIS_2014_FR_incorporacao", "2014", "441110", "Restoque: incorporação de companhia (Dudalina)"),
    ("LLIS_2014_CM_consumacao_dudalina", "2014", "446973", "Restoque: consumação da incorporação de 100% das ações da Dudalina"),
    ("RRRP_2021_FR_conclusao_duna", "2021", "025291IPE031120210104450305-32", "3R Petroleum: conclusão da aquisição da Duna Energia"),
    ("UNIP_2016_FR_conclusao_indupa", "2016", "011592IPE271220160104273108-85", "Unipar: conclusão da aquisição de 70,59% da Solvay Indupa"),
    # ---- grupo 1: outros saltos com entrada de conclusão no IPE (refazendo a triagem) ----
    ("MOVI_2021_FR_conclusao_vox", "2021", "023825IPE190320210104427412-93", "Movida: conclusão da aquisição da Vox Frotas"),
    ("RADL_2019_FR_onofre", "2019", "005258IPE260220190204352211-61", "Raia Drogasil: aquisição de 100% das cotas da Drogaria Onofre"),
    ("LINX_2019_FR_hiper", "2019", "023035IPE020420190104355705-02", "Linx: aquisição da Hiper"),
    ("LINX_2019_FR_millennium", "2019", "023035IPE270620190104364310-80", "Linx: aquisição da Millennium Network"),
    ("SQIA_2021_FR_mercer", "2021", "022799IPE270720210104440405-14", "Sinqia: aquisição do negócio da Mercer Brasil"),
    ("LWSA_2020_FR_proposta_vindi", "2020", "024910IPE291020200104413306-62", "Locaweb: proposta vinculante para aquisição da Vindi"),
    ("LWSA_2020_FR_aceite_vindi", "2020", "024910IPE071220200104417205-22", "Locaweb: aceite de 100% dos acionistas da Vindi"),
    ("LWSA_2021_FR_vindi", "2021", "024910IPE120120210104420810-99", "Locaweb: aquisição da Vindi"),
    ("LWSA_2021_FR_follow_on", "2021", "024910IPE300120210104422612-07", "Locaweb: oferta pública de ações com esforços restritos (follow-on)"),
    ("ALPA_2021_FR_osklen", "2021", "010456IPE011120210104450110-80", "Alpargatas: venda da Osklen"),
    ("ALPA_2021_FR_rothys", "2021", "010456IPE201220210104455011-41", "Alpargatas: aquisição de 49,9% da Rothy's"),
    ("AZEV_2025_FR_cisao", "2025", "011975IPE300120250104568713-34", "Azevedo & Travassos: cisão e início das negociações da AZTE"),
    ("AZEV_2025_CM_conclusao_incorporacoes", "2025", "011975IPE200220250104570805-13", "Azevedo & Travassos: emissão de novas ações pela conclusão das incorporações"),
    ("PADT_2016_FR_venda_tectotal", "2016", "018414IPE231220160104272705-16", "Ideiasnet: contrato de venda das ações da Tectotal"),
    ("PADT_2016_FR_venda_officer", "2016", "018414IPE271220160104273110-96", "Ideiasnet: contrato de venda das ações da Officer"),
    ("SEQL_2024_CM_venda_logtech", "2024", "025160IPE051220240104563112-55", "Sequoia: venda da Logtech"),
    ("GSHP_2019_FR_conclusao_operacao", "2019", "021008IPE260420190104358110-27", "General Shopping: conclusão de operação"),
    # ---- grupo 2: reorganizações sob controle comum e desinvestimentos (lacuna 3) ----
    ("CSAN_2021_FR_aprovacao_reorg", "2021", "019836IPE220120210104421812-40", "Cosan: aprovação da reorganização societária em AGE"),
    ("CSAN_2021_FR_atualizacao_reorg", "2021", "019836IPE010320210104425612-86", "Cosan: atualização sobre o processo de reorganização societária"),
    ("TIET_2015_FR_cisao_parcial", "2015", "018970IPE261020150104230311-32", "Brasiliana/AES Tietê Energia: cisão parcial"),
    ("TIET_2015_FR_incorporacao_tiete", "2015", "018970IPE261020150104230311-45", "Brasiliana/AES Tietê Energia: incorporação da AES Tietê"),
    ("TIET_2015_CM_condicoes_suspensivas", "2015", "018970IPE281220150104236609-83", "AES Tietê Energia: cumprimento das condições suspensivas da reorganização"),
    ("VIVT_2011_FR_reorganizacao", "2011", "281013", "Telesp: reorganização societária (incorporação de ações da Vivo Participações)"),
    ("VIVT_2011_AV_recesso", "2011", "287246", "Telesp: direito de recesso (incorporação de ações da Vivo Participações)"),
    ("VIVT_2011_CM_encerramento_recesso", "2011", "293483", "Telesp: encerramento do direito de recesso e continuação da incorporação de ações da Vivo Participações"),
    ("IGTA_2013_FR_reorg_ctx", "2013", "369677", "Jereissati: reorganização com cisão parcial da CTX Participações"),
    ("IGTA_2013_FR_aprovacao_reorg_ctx", "2013", "373534", "Jereissati: aprovação da reorganização da CTX Participações"),
    ("OIBR_2022_FR_fechamento_upi_moveis", "2022", "011312IPE200420220104467108-53", "Oi: fechamento da alienação da UPI Ativos Móveis"),
    ("OIBR_2022_FR_fechamento_infraco", "2022", "011312IPE090620220104472114-11", "Oi: fechamento da alienação parcial da UPI InfraCo (V.tal)"),
    ("PCAR_2019_FR_alienacao_via", "2019", "014826IPE140620190104363011-00", "GPA: alienação da participação na Via Varejo"),
    ("PCAR_2023_FR_segregacao_exito", "2023", "014826IPE080820230104514611-64", "GPA: processo de segregação do Éxito"),
    ("PCAR_2023_FR_0409", "2023", "014826IPE040920230104517312-66", "GPA: fato relevante de 04/09/2023"),
    ("MMXM_2014_FR_conclusao_porto_sudeste", "2014", "411926", "MMX: conclusão do investimento de Trafigura e Mubadala na Porto Sudeste"),
    ("RNEW_2017_FR_terraform", "2017", "021636IPE030720170104291911-55", "Renova: fechamento da venda das ações da TerraForm Global"),
    ("RNEW_2017_FR_alto_sertao", "2017", "021636IPE030820170104295011-54", "Renova: fechamento da venda do Complexo Alto Sertão II"),
    ("IGBR_2021_FR_venda_rjs", "2021", "006815IPE090220210104423612-54", "IGB: implementação da venda da RJS ao BTG Pactual"),
    ("CCXC_2016_FR_fechamento_yildirim", "2016", "020184IPE190920160104263212-28", "CCX: fechamento definitivo da venda dos ativos para a Yildirim"),
    # ---- grupo 3: companhias novas da v11 (lacuna 4) ----
    ("MATD_2021_CM_fechamento_porto_dias", "2021", "025690IPE311020210104450103-50", "Mater Dei: fechamento da aquisição do Grupo Porto Dias"),
    ("MATD_2021_CM_fechamento_a3", "2021", "025690IPE011120210104450111-09", "Mater Dei: fechamento da aquisição da A3 Data"),
    ("ONCO_2021_FR_conclusao_cebrom", "2021", "026123IPE010920210104444011-64", "Oncoclínicas: conclusão da aquisição do Cebrom"),
    ("ONCO_2021_FR_conclusao_umc", "2021", "026123IPE011020210104447012-78", "Oncoclínicas: conclusão da aquisição do UMC"),
    ("ONCO_2021_FR_cancer_center", "2021", "026123IPE281220210104455812-89", "Oncoclínicas: conclusão da operação do Cancer Center com a Unimed-RJ"),
    ("IFCM_2021_FR_conclusao_tatix", "2021", "025747IPE100820210104441812-11", "Infracommerce: conclusão da aquisição da Tatix"),
    ("IFCM_2021_FR_conclusao_synapcom", "2021", "025747IPE291120210104452905-15", "Infracommerce: conclusão da aquisição da Synapcom"),
    ("FIQE_2021_CM_conclusao_tknet", "2021", "026050IPE020820210104441011-11", "Unifique: conclusão da aquisição do Grupo TKNET"),
    ("DESK_2021_FR_aquisicao_starnet", "2021", "026026IPE020820210204423511-19", "Desktop: aquisição da Starnet Telecomunicações"),
    ("DESK_2021_FR_fechamento_netbarretos", "2021", "026026IPE051120210104450512-16", "Desktop: fechamento da aquisição da Net Barretos"),
    ("DESK_2021_FR_fechamento_lpnet", "2021", "026026IPE021220210104453205-37", "Desktop: fechamento da aquisição da LP Net"),
    ("RAIZ_2021_FR_contribuicao_raizen_energia", "2021", "025917IPE010620210104434813-96", "Raízen: capitalização com contribuição de ações da Raízen Energia S.A."),
    ("RAIZ_2021_FR_conclusao_biosev", "2021", "025917IPE100820210104441814-08", "Raízen: conclusão da aquisição da Biosev"),
    ("ECOM_2021_FR_economatica", "2021", "026077IPE011020210104447005-58", "TC: aquisição da Economatica"),
    ("ECOM_2021_CM_conclusao_riweb", "2021", "026077IPE041020210104447311-23", "TC: conclusão da aquisição da RIWeb"),
    ("ARML_2021_FR_aquisicao", "2021", "026069IPE031120210104450311-57", "Armac: aquisição de companhia de capital fechado"),
    ("ARML_2021_FR_reorg", "2021", "026069IPE231220210104455311-06", "Armac: reorganização societária (incorporação)"),
    ("VIGR_2013_CM_conclusao_investimento", "2013", "385931", "Vigor: conclusão de operação de investimento (Itambé)"),
    ("PTPA_2011_FR_aquisicao", "2011", "310857", "Évora: aquisição de participação societária relevante"),
    ("TEMP_2014_FR_reorganizacao", "2014", "449568", "Tempo Participações: reorganização societária"),
    ("JALL_2022_FR_closing_santa_vitoria", "2022", "025496IPE031020220104483713-06", "Jalles Machado: closing da aquisição da Usina Santa Vitória"),
    ("AESB_2022_FR_conclusao_eolicos", "2022", "025640IPE301120220104489511-38", "AES Brasil: conclusão da aquisição de ativos eólicos"),
    ("DOTZ_2022_FR_incorporacao_noverde", "2022", "025836IPE010820220104477412-08", "Dotz: incorporação de ações da Noverde"),
    # ---- segunda rodada: outros eventos achados na leitura e faixa de 0,10 a 0,40 das companhias novas ----
    ("PCAR_2019_FR_liquidacao_opa_exito", "2019", "014826IPE271120190104379611-76", "GPA: liquidação da oferta pública de aquisição de ações do Éxito"),
    ("HAPV_2019_CM_conclusao_america", "2019", "024392IPE021220190104380112-55", "Hapvida: conclusão da aquisição do Grupo América"),
    ("MYPK_2012_CM_amstedmaxion", "2012", "317240", "Iochpe-Maxion: conclusão de negócios na controlada AmstedMaxion"),
    ("VVEO_2021_FR_conclusao_daviso", "2021", "025682IPE310520210104434712-18", "CM Hospitalar (Viveo): conclusão da aquisição da Daviso"),
    ("VVEO_2021_FR_conclusao_fw_tecno4_pointmed", "2021", "025682IPE011120210104450111-45", "CM Hospitalar (Viveo): conclusão das aquisições FW, Tecno4 e Pointmed"),
    ("VVEO_2021_FR_conclusao_apija_macromed", "2021", "025682IPE011220210104453112-14", "CM Hospitalar (Viveo): conclusão das aquisições da Apijã e da Macromed"),
    ("VVEO_2021_FR_conclusao_mafra", "2021", "025682IPE021220210104453211-30", "CM Hospitalar (Viveo): conclusão da aquisição da Cirúrgica Mafra"),
    ("VVEO_2021_FR_conclusao_laborsys", "2021", "025682IPE031220210104453311-28", "CM Hospitalar (Viveo): conclusão da aquisição da Laborsys"),
    ("VVEO_2022_FR_conclusao_famap", "2022", "025682IPE290720220104477111-38", "CM Hospitalar (Viveo): conclusão da aquisição da FAMAP"),
    ("VVEO_2022_FR_conclusao_life", "2022", "025682IPE310820220104480411-17", "CM Hospitalar (Viveo): conclusão da aquisição da Life"),
    ("VVEO_2022_FR_conclusao_proinfusion", "2022", "025682IPE300920220104483411-30", "CM Hospitalar (Viveo): conclusão da aquisição da Pro Infusion"),
    ("VVEO_2022_FR_conclusao_phd", "2022", "025682IPE311020220104486511-29", "CM Hospitalar (Viveo): conclusão da aquisição da PHD"),
    ("VVEO_2022_FR_conclusao_nutrifica", "2022", "025682IPE291120220104489411-79", "CM Hospitalar (Viveo): conclusão da aquisição da Nutrifica"),
    ("GGPS_2021_FR_conclusao_unicacorp", "2021", "025712IPE181020210104448712-17", "GPS: conclusão da aquisição da Ávila/Unicacorp pela Graber"),
    ("GGPS_2021_FR_conclusao_rudder", "2021", "025712IPE231120210104452305-31", "GPS: conclusão da aquisição da Rudder"),
    ("GGPS_2021_FR_conclusao_comau", "2021", "025712IPE151220210104454511-55", "GPS: conclusão da aquisição da Comau do Brasil"),
    ("GGPS_2024_FR_conclusao_grsa", "2024", "025712IPE030620240104544605-53", "GPS: conclusão da aquisição de 100% do Grupo GRSA"),
    ("KRSA_2021_CM_conclusao_gastroclinica", "2021", "025879IPE310820210104443911-71", "Kora Saúde: conclusão da aquisição da Gastroclínica"),
    ("KRSA_2022_CM_closing_ide", "2022", "025879IPE030420220104465414-04", "Kora Saúde: closing IDE"),
    ("DESK_2022_FR_fechamento_infolog", "2022", "026026IPE030120220104456412-37", "Desktop: fechamento da aquisição da Infolog"),
    ("DESK_2023_FR_conclusao_fasternet", "2023", "026026IPE030320230104498805-40", "Desktop: conclusão da aquisição da Fasternet"),
    ("FIQE_2022_FR_conclusao_sygo", "2022", "026050IPE150820220104478811-24", "Unifique: conclusão da aquisição da Sygo"),
    ("ONCO_2022_CM_eficacia_incorporacao", "2022", "026123IPE260720220104476900-53", "Oncoclínicas: eficácia da incorporação de ações (alocação do preço de emissão)"),
    ("ONCO_2025_FR_venda_marcos_moraes", "2025", "026123IPE250820250147290659-80", "Oncoclínicas: venda do Hospital Marcos Moraes"),
    ("ONCO_2025_FR_venda_umc", "2025", "026123IPE260820250175571602-07", "Oncoclínicas: venda do Hospital UMC"),
    ("ONCO_2025_FR_venda_vila_da_serra", "2025", "026123IPE131120250148302020-44", "Oncoclínicas: venda do Hospital Vila da Serra"),
    ("MATD_2024_FR_desinvestimento_csn", "2024", "025690IPE160920240104555113-69", "Mater Dei: fechamento do desinvestimento do Centro Saúde Norte"),
    ("ECOM_2024_FR_fechamento_dibran", "2024", "026077IPE041120240104560011-00", "TC: fechamento da operação Dibran DTVM"),
    ("ECOM_2025_FR_alienacao_economatica", "2025", "026077IPE220520250192494247-56", "TC: alienação da participação na Economatica"),
    ("ECOM_2026_FR_economatica_desdobramentos", "2026", "026077IPE190120260174972616-53", "TC: alienação da Economatica, desdobramentos"),
    ("SRNA_2022_FR_aquisicao", "2022", "026441IPE070320220104462711-41", "Omega (Serena): aquisição (fato relevante de 07/03/2022)"),
    ("SRNA_2024_CM_conclusao_permuta", "2024", "026441IPE280320240104537914-45", "Serena: conclusão de operação de permuta"),
    ("FICT_2021_FR_takion", "2021", "015423IPE250120210104422111-60", "Atom (Fictor): contrato de compra e venda de ações da subsidiária Takion Technology"),
    ("FICT_2021_FR_alienacao", "2021", "015423IPE300320210104428601-39", "Atom (Fictor): acordo de acionistas e alienação de participação"),
    ("FICT_2024_FR_cebrac", "2024", "015423IPE120120240104530311-38", "Atom (Fictor): trânsito em julgado da aprovação do CADE para a aquisição da Cebrac"),
    ("RAIZ_2025_CM_venda_continental", "2025", "025917IPE101120250183762564-03", "Raízen: venda da Usina Continental"),
    ("ARML_2025_CM_engelog", "2025", "026069IPE061120250122780942-56", "Armac: aquisição de participação societária na Engelog Fornecedora"),
    ("TEMP_2015_FR_qualicorp", "2015", "019917IPE080920150104225511-69", "Tempo Participações: recebimento do pagamento da transação com a Qualicorp"),
    ("LAND_2021_CM_combinacao_slc", "2021", "026000IPE280720210104440506-35", "Terra Santa Propriedades Agrícolas: informações sobre a combinação de negócios SLC e Terra Santa"),
]

# (rótulo, código CVM, referência, document_id, versão, data de recebimento)
ITR: list[tuple[str, str, str, str, str, str]] = [
    ("CSAN_019836_ITR_2021-03-31_v2", "019836", "2021-03-31", "104366", "2", "2021-05-14"),
    ("OIBR_011312_ITR_2022-06-30_v1", "011312", "2022-06-30", "119687", "1", "2022-08-11"),
    ("PCAR_014826_ITR_2023-09-30_v1", "014826", "2023-09-30", "131681", "1", "2023-10-30"),
    ("RAIZ_025917_ITR_2021-06-30_v1", "025917", "2021-06-30", "107733", "1", "2021-08-12"),
    ("MMXM_017914_ITR_2014-03-31_v1", "017914", "2014-03-31", "39474", "1", "2014-06-24"),
    ("RNEW_021636_ITR_2017-09-30_v2", "021636", "2017-09-30", "69786", "2", "2017-11-13"),
    ("IGTA_008672_ITR_2013-03-31_v1", "008672", "2013-03-31", "27450", "1", "2013-05-14"),
    ("FIQE_026050_ITR_2021-09-30_v1", "026050", "2021-09-30", "109782", "1", "2021-11-11"),
    ("DESK_026026_ITR_2021-09-30_v1", "026026", "2021-09-30", "110206", "1", "2021-11-16"),
    ("ONCO_026123_ITR_2021-09-30_v1", "026123", "2021-09-30", "110170", "1", "2021-11-16"),
    ("VIGR_022772_ITR_2013-06-30_v2", "022772", "2013-06-30", "31725", "2", "2013-10-07"),
    ("PTPA_013412_DFP_2011-12-31_v3", "013412", "2011-12-31", "22784", "3", "2012-11-14"),
]


def _caminho_ipe(ano: str) -> Path:
    for base in (E13, E08):
        local = base / f"ipe_cia_aberta_{ano}.zip"
        if local.exists():
            break
    else:
        raise SystemExit(f"índice IPE {ano} ausente no E13 e no E08")
    registro = json.loads(LOCAIS.read_text(encoding="utf-8")) if LOCAIS.exists() else []
    if not any(r["arquivo"] == local.name for r in registro):
        registro.append({
            "arquivo": local.name,
            "caminho_relativo_a_raiz": local.relative_to(RAIZ).as_posix(),
            "sha256": hashlib.sha256(local.read_bytes()).hexdigest(),
            "bytes": local.stat().st_size,
            "url_original": f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_{ano}.zip",
            "uso": "somente leitura; localizar protocolo, data de entrega e link dos documentos IPE",
            "fonte_do_registro": f"cópia da evidência {local.parent.parent.name}",
        })
        LOCAIS.write_text(json.dumps(registro, ensure_ascii=False, indent=2), encoding="utf-8")
    return local


def _ipe(ano: str) -> pd.DataFrame:
    z = zipfile.ZipFile(_caminho_ipe(ano))
    nome = [n for n in z.namelist() if n.endswith(".csv")][0]
    return pd.read_csv(io.BytesIO(z.read(nome)), sep=";", encoding="latin1", dtype=str, on_bad_lines="warn")


def localizar(cache: dict, ano: str, prot: str) -> pd.Series | None:
    for a in (ano, str(int(ano) + 1), str(int(ano) - 1)):
        if not (E13 / f"ipe_cia_aberta_{a}.zip").exists() and not (E08 / f"ipe_cia_aberta_{a}.zip").exists():
            continue
        d = cache.setdefault(a, _ipe(a))
        if prot.isdigit():
            r = d[d["Link_Download"].fillna("").str.contains(f"numProtocolo={prot}&")]
        else:
            r = d[d["Protocolo_Entrega"] == prot]
        if not r.empty:
            return r.iloc[0]
    return None


def main() -> None:
    cache: dict[str, pd.DataFrame] = {}
    for rotulo, ano, prot, desc in IPE:
        r = localizar(cache, ano, prot)
        if r is None:
            print("não encontrado no IPE:", rotulo, prot)
            continue
        descricao = (f"RAD/CVM {r['Nome_Companhia']} (CVM {r['Codigo_CVM']}): {r['Categoria']} | {r['Tipo']} | "
                     f"assunto: {r['Assunto']} | data de referência {r['Data_Referencia']} | entregue em {r['Data_Entrega']} | "
                     f"protocolo {prot} v{r['Versao']}. {desc}")
        destino = PASTA / "fontes" / f"{rotulo}.bin"
        try:
            if not destino.exists():
                baixar(r["Link_Download"], f"{rotulo}.bin", descricao, data_disp=r["Data_Entrega"])
            if eh_pagina_de_erro(destino):
                num = r["Link_Download"].split("numProtocolo=")[1].split("&")[0]
                baixar_visualizador_ipe(num, f"{rotulo}.bin", descricao, data_disp=r["Data_Entrega"])
        except Exception as exc:  # registra e segue; a falha vira limitação
            print("falha:", rotulo, repr(exc)[:200])
    for rotulo, cvm, ref, doc, ver, receb in ITR:
        url = ("https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?"
               f"CodigoInstituicao=1&NumeroSequencialDocumento={doc}")
        descricao = (f"RAD/CVM ITR/DFP {ref} versão {ver} da companhia CVM {cvm} (documento {doc}), recebido em {receb}; "
                     "pacote ENET com XML e PDF das informações trimestrais (notas explicativas). O PDF gerado pelo RAD "
                     "vem truncado em 8 MiB; o texto foi extraído dos anexos (release e notas) gravados em base64 no XML do pacote.")
        try:
            baixar(url, f"{rotulo}_{doc}.bin", descricao, data_disp=receb)
        except Exception as exc:
            print("falha:", rotulo, repr(exc)[:200])
    dados = json.loads(REGISTRO.read_text(encoding="utf-8")) if REGISTRO.exists() else []
    print(f"{len(dados)} fontes registradas")


if __name__ == "__main__":
    main()
