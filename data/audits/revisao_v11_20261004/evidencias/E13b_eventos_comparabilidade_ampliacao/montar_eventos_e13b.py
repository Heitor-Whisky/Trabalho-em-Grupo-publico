"""E13b: ampliação da curadoria de eventos societários do E13 (lacunas da verificação do E13).

Rodar da raiz do projeto (somente leitura dos insumos; grava só nesta pasta; um processo, < 1,5 GB):
    python data/audits/revisao_v11_20261004/evidencias/E13b_eventos_comparabilidade_ampliacao/montar_eventos_e13b.py

As regras são as do E13: as funções de caracterização (caracterizar), de meses do crescimento (meses_crescimento),
de bandeiras (bandeiras), de leitura do painel (ler_painel) e da contabilidade (ler_contabil) e de pregões
(pregoes_cotahist, fim_de_bloco, inicio_de_bloco) são importadas de E13_eventos_comparabilidade/montar_eventos.py
via importlib, sem cópia. ler_contabil lê os ids de m13.EV e m13.NOVAS_V11: os dois são trocados pelos do E13b
antes da chamada. A projeção das companhias novas usa projetar_v11_tickers, cópia linha a linha de m13.projetar_v11
com o mapa de tickers como parâmetro (o mapa do E13 é local à função); o script confere que ela reproduz
m13.projetar_v11 nas 3 companhias do E13 antes de usá-la nas 33.

Painel: formação v11a (data/audits/formacao_v11_20261004/resultado_v11a/painel_formacao.parquet, 335 companhias do
painel v10g) com included_main e revenue_growth_months das observações da base v9 (ler_painel do E13). Companhias
novas: projeção sobre documents_v11 e a COTAHIST; revenue_growth_months vem da duração do acumulado da conta 3.01
do próprio documento (o exercício de abril a março da Raízen e da Jalles não é o ano civil).

Exceção usada para desinvestimentos com receita em operações continuadas nos dois períodos (Oi 2022, GPA 2019 e
2023): é a exceção documentada do E13 de "comparativo já no novo perímetro". Ela é passada às funções como
tratamento reorganizacao_com_predecessora (crescimento comparável, nível pela regra cronológica) e a nota do
crescimento é reescrita para dizer o motivo real (operações continuadas, IFRS 5/CPC 31).
"""
from __future__ import annotations

import importlib.util
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parents[4]
E13 = PASTA.parent / "E13_eventos_comparabilidade"
E08 = PASTA.parent / "E08_saidas_opa"

sys.dont_write_bytecode = True   # não grava __pycache__ na pasta do E13
_spec = importlib.util.spec_from_file_location("montar_eventos_e13", E13 / "montar_eventos.py")
m13 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m13)

PAINEL_V11A = RAIZ / "data/audits/formacao_v11_20261004/resultado_v11a/painel_formacao.parquet"
UNIVERSO = RAIZ / "data/research/round15/universo_v11.parquet"
CANDIDATOS_NOVAS = RAIZ / "data/audits/formacao_v11_20261004/candidatos/candidatos_novas_base.csv"
FICTOR = "BR_CVM_015423"
JANELAS = {FICTOR: ("2020-06-30", "2024-12-10")}           # Atom/Fictor só no regime Atom
TICKERS_EXTRA = {FICTOR: ["ATOM3"]}                         # ATOM3 na COTAHIST de 2015-10-14 a 2024-12-18
NOVAS_E13 = list(m13.NOVAS_V11)

G1 = "1_aquisicao_no_trimestre_do_salto"
G2 = "2_reorganizacao_ou_desinvestimento"
G3 = "3_companhia_nova_v11"
NOTA_CONTINUADAS = "crescimento comparável: receita em operações continuadas nos dois períodos (IFRS 5/CPC 31; comparativo no novo perímetro)"

# --------------------------------------------------------------------------------------------
# Eventos curados (mesma estrutura do E13). fontes: arquivos em fontes/ (sha256 em fontes.json);
# conhec: data de entrega (IPE/ITR) do primeiro documento primário baixado que afirma o evento.
# --------------------------------------------------------------------------------------------
EV = [
    # ===================== grupo 1: aquisições e combinações no trimestre do salto =====================
    dict(grupo=G1, evento="E13b-PADT-2020", cid="BR_CVM_018414", papel="incorporadora das ações da Padtec S.A. (vira subsidiária integral)",
         tipo="incorporacao_de_acoes", trat="aquisicao", data="2020-06-01", conhec="2020-06-01", contra="",
         base="incorporação de ações da Padtec S.A. aprovada na AGE de 27/04/2020 e 'implementada na data de hoje' (fato relevante de 01/06/2020)",
         fontes=["PADT_2020_FR_conclusao_incorporacao.bin", "PADT_2020_FR_aprovacao_AGE.bin"], pred=[], suc=["IDNT3", "PDTC3"],
         rot="Padtec Holding (Ideiasnet): incorporação de ações da Padtec S.A. (01/06/2020)",
         obs="Caso mais forte da verificação do E13: ativo 63 -> 342 mi; receita do 1S20 passa a incluir a Padtec S.A."),
    dict(grupo=G1, evento="E13b-OIBR-2014", cid="BR_CVM_011312", papel="recebe os ativos da PT Portugal no aumento de capital (combinação com a Portugal Telecom)",
         tipo="combinacao_negocios", trat="aquisicao", data="2014-05-05", conhec="2014-05-05", contra="",
         base="oferta pública encerrada em 05/05/2014 com R$ 5,71 bi em ativos aportados pela Portugal Telecom (fato relevante de 05/05/2014; comunicado de 16/05/2014)",
         fontes=["OIBR_2014_FR_conclusao_oferta.bin", "OIBR_2014_CM_calendario_combinacao.bin"], pred=[], suc=[],
         rot="Oi: aporte da PT Portugal na oferta de ações (05/05/2014)",
         obs="A venda posterior da PT Portugal (2015) não foi curada."),
    dict(grupo=G1, evento="E13b-UNIP-2013", cid="BR_CVM_011592", papel="adquirente dos 50% restantes da Carbocloro (passa a 100%)",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2013-05-03", conhec="2013-05-03", contra="",
         base="aquisição concluída 'nesta data' (fato relevante de 03/05/2013), após a aprovação do CADE",
         fontes=["UNIP_2013_FR_conclusao_carbocloro.bin"], pred=[], suc=[], rot="Unipar: aquisição dos 50% restantes da Carbocloro (03/05/2013)", obs=""),
    dict(grupo=G1, evento="E13b-UNIP-2016", cid="BR_CVM_011592", papel="adquirente de 70,59% da Solvay Indupa",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2016-12-27", conhec="2016-12-27", contra="",
         base="aquisição concluída 'nesta data' (fato relevante de 27/12/2016); enterprise value de US$ 202 mi",
         fontes=["UNIP_2016_FR_conclusao_indupa.bin"], pred=[], suc=[], rot="Unipar: aquisição da Solvay Indupa (27/12/2016)", obs=""),
    dict(grupo=G1, evento="E13b-ANIM-2021", cid="BR_CVM_023248", papel="adquirente dos ativos brasileiros da Laureate",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2021-05-28", conhec="2021-05-28", contra="",
         base="fechamento 'nesta data' (fato relevante de 28/05/2021); resultados consolidados a partir de junho",
         fontes=["ANIM_2021_FR_fechamento_laureate.bin"], pred=[], suc=[], rot="Ânima: aquisição dos ativos da Laureate no Brasil (28/05/2021)", obs=""),
    dict(grupo=G1, evento="E13b-ENGI-2018a", cid="BR_CVM_015253", papel="adquirente do controle da Ceron",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2018-10-30", conhec="2018-10-30", contra="",
         base="condições do edital cumpridas 'nesta data' e transferência do controle da Ceron (fato relevante de 30/10/2018)",
         fontes=["ENGI_2018_FR_conclusao_ceron.bin"], pred=[], suc=[], rot="Energisa: aquisição da Ceron (30/10/2018)", obs=""),
    dict(grupo=G1, evento="E13b-ENGI-2018b", cid="BR_CVM_015253", papel="adquirente do controle da Eletroacre",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2018-12-06", conhec="2018-12-06", contra="",
         base="condições do edital cumpridas 'nesta data' e transferência do controle da Eletroacre (fato relevante de 06/12/2018)",
         fontes=["ENGI_2018_FR_conclusao_eletroacre.bin"], pred=[], suc=[], rot="Energisa: aquisição da Eletroacre (06/12/2018)", obs=""),
    dict(grupo=G1, evento="E13b-TECN-2013", cid="BR_CVM_022519", papel="adquirente (por controlada) de 100% do capital votante da Dumont Saab",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2013-03-25", conhec="2013-03-25", contra="",
         base="a controlada 'adquiriu' a Dumont Saab por R$ 182,1 mi (fato relevante de 25/03/2013; ratificação posterior em assembleia)",
         fontes=["TECN_2013_FR_aquisicao_dumont.bin"], pred=[], suc=[], rot="Technos: aquisição da Dumont Saab (25/03/2013)",
         obs="Preço de R$ 182,1 mi = 36% do ativo de 31/12/2012."),
    dict(grupo=G1, evento="E13b-NATU-2017", cid="BR_CVM_019550", papel="adquirente (por subsidiária) de 100% da The Body Shop",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2017-09-07", conhec="2017-09-07", contra="",
         base="fechamento implementado 'nesta data, em Londres' (fato relevante de 07/09/2017); apresentação de fechamento de 11/09/2017",
         fontes=["NATU_2017_FR_reorg_0907.bin", "NATU_2017_CM_conclusao_tbs.bin"], pred=[], suc=[], rot="Natura: aquisição da The Body Shop (07/09/2017)", obs=""),
    dict(grupo=G1, evento="E13b-MYPK-2012a", cid="BR_CVM_011932", papel="adquirente (por subsidiárias mexicanas) de 100% do Grupo Galaz",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2012-01-23", conhec="2012-01-23", contra="",
         base="aquisição concluída 'nesta data' (fato relevante de 23/01/2012)", fontes=["MYPK_2012_FR_conclusao_galaz.bin"], pred=[], suc=[],
         rot="Iochpe-Maxion: aquisição do Grupo Galaz (23/01/2012)", obs=""),
    dict(grupo=G1, evento="E13b-MYPK-2012b", cid="BR_CVM_011932", papel="adquirente (por subsidiária norte-americana) de 100% da Hayes Lemmerz",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2012-02-01", conhec="2012-02-01", contra="",
         base="aquisição concluída 'nesta data' (fato relevante de 01/02/2012)", fontes=["MYPK_2012_FR_conclusao_hayes.bin"], pred=[], suc=[],
         rot="Iochpe-Maxion: aquisição da Hayes Lemmerz (01/02/2012)", obs=""),
    dict(grupo=G1, evento="E13b-ARZZ-2020", cid="BR_CVM_022349", papel="incorporadora das ações da VQV (Grupo Reserva)",
         tipo="incorporacao_de_acoes", trat="aquisicao", data="2020-12-04", conhec="2020-12-04", contra="",
         base="homologação e consumação da incorporação de ações da VQV, que se torna subsidiária integral (fato relevante de 04/12/2020)",
         fontes=["ARZZ_2020_FR_conclusao_reserva.bin"], pred=[], suc=[], rot="Arezzo&Co: incorporação do Grupo Reserva (04/12/2020)", obs=""),
    dict(grupo=G1, evento="E13b-LCAM-2017", cid="BR_CVM_022691", papel="incorporadora das ações da Ricci",
         tipo="combinacao_negocios", trat="aquisicao", data="2017-05-11", conhec="2017-05-11", contra="",
         base="combinação concluída 'nesta data' com a AGE que aprovou a incorporação das ações da Ricci (fato relevante de 11/05/2017)",
         fontes=["LCAM_2017_FR_conclusao_ricci.bin"], pred=[], suc=[], rot="Locamerica: combinação com a Ricci (11/05/2017)", obs=""),
    dict(grupo=G1, evento="E13b-LCAM-2018", cid="BR_CVM_022691", papel="adquirente da Unidas (combinação de negócios)",
         tipo="combinacao_negocios", trat="aquisicao", data="2018-03-12", conhec="2018-03-12", contra="",
         base="combinação concluída 'nesta data' (fato relevante conjunto de 12/03/2018)",
         fontes=["LCAM_2018_FR_conclusao_unidas.bin"], pred=[], suc=[], rot="Locamerica: combinação com a Unidas (12/03/2018)",
         obs="Unidas S.A. fora do painel v10g; materialidade pelo Δln do ativo."),
    dict(grupo=G1, evento="E13b-HAPV-2019a", cid="BR_CVM_024392", papel="adquirente (por subsidiária) do Grupo São Francisco",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2019-11-01", conhec="2019-11-01", contra="",
         base="aquisição concluída 'nesta data' (comunicado de 01/11/2019); o fato relevante de 08/08/2019 só tratava da incorporação",
         fontes=["HAPV_2019_CM_conclusao_sf.bin", "HAPV_2019_FR_incorporacao_sf.bin", "HAPV_2019_FR_follow_on.bin"], pred=[], suc=[],
         rot="Hapvida: aquisição do Grupo São Francisco (01/11/2019)",
         obs="Correção da verificação do E13: o salto do 3T19 coincide com o follow-on de julho/2019 (fato relevante de 12/07/2019); a aquisição é do 4T19."),
    dict(grupo=G1, evento="E13b-HAPV-2019b", cid="BR_CVM_024392", papel="adquirente (por subsidiárias) do Grupo América",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2019-12-02", conhec="2019-12-02", contra="",
         base="aquisição concluída em 02/12/2019 (comunicado de 02/12/2019)", fontes=["HAPV_2019_CM_conclusao_america.bin"], pred=[], suc=[],
         rot="Hapvida: aquisição do Grupo América (02/12/2019)", obs=""),
    dict(grupo=G1, evento="E13b-CASH-2022", cid="BR_CVM_025232", papel="incorporadora das ações da Acessopar (Bankly)",
         tipo="incorporacao_de_acoes", trat="aquisicao", data="2022-05-30", conhec="2022-05-30", contra="",
         base="incorporação de ações aprovada nas assembleias de 30/05/2022; Acessopar e Bankly passam a fazer parte do grupo (comunicado de 30/05/2022)",
         fontes=["CASH_2022_CM_incorporacao_acessopar.bin", "CASH_2022_FR_incorporacao_acessopar.bin"], pred=[], suc=[],
         rot="Méliuz: incorporação de ações da Acessopar/Bankly (30/05/2022)", obs=""),
    dict(grupo=G1, evento="E13b-RDOR-2022", cid="BR_CVM_024821", papel="incorporadora da SulAmérica",
         tipo="incorporacao", trat="aquisicao", data="2022-12-20", conhec="2022-12-20", contra="",
         base="conselhos autorizaram 'nesta data' a imediata consumação da incorporação (fato relevante conjunto de 20/12/2022)",
         fontes=["RDOR_2022_FR_consumacao_sulamerica.bin"], pred=["SULA11"], suc=["RDOR3"], rot="Rede D'Or: incorporação da SulAmérica (20/12/2022)",
         obs="SulAmérica fora do painel v10g; materialidade pelo Δln do ativo."),
    dict(grupo=G1, evento="E13b-TOKY-2024", cid="BR_CVM_025461", papel="recebe 61,11% da Tok&Stok em aumento de capital e assume o controle",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2024-11-08", conhec="2024-11-08", contra="",
         base="fechamento consumado 'nesta data'; 'a partir da data de hoje' a Mobly assume o controle (fato relevante de 08/11/2024)",
         fontes=["TOKY_2024_FR_conclusao_tokstok.bin"], pred=[], suc=[], rot="Grupo Toky (Mobly): controle da Tok&Stok (08/11/2024)", obs=""),
    dict(grupo=G1, evento="E13b-BRPR-2012", cid="BR_CVM_019925", papel="incorporadora da One Properties",
         tipo="incorporacao", trat="aquisicao", data="2012-03-29", conhec="2012-03-29", contra="",
         base="AGEs de 29/03/2012 aprovaram a incorporação (fato relevante e aviso de 29/03/2012)",
         fontes=["BRPR_2012_FR_incorporacao_one.bin", "BRPR_2012_AV_incorporacao_one.bin"], pred=[], suc=[],
         rot="BR Properties: incorporação da One Properties (29/03/2012)", obs=""),
    dict(grupo=G1, evento="E13b-ABRE-2013", cid="BR_CVM_022551", papel="adquirente de 100% da Wise Up",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2013-04-30", conhec="2013-04-30", contra="",
         base="fechamento da operação 'nesta data' (fato relevante de 30/04/2013)", fontes=["ABRE_2013_FR_conclusao_wiseup.bin"], pred=[], suc=[],
         rot="Abril Educação: aquisição da Wise Up (30/04/2013)", obs=""),
    dict(grupo=G1, evento="E13b-LLIS-2014", cid="BR_CVM_021440", papel="incorporadora de 100% das ações da Dudalina",
         tipo="incorporacao_de_acoes", trat="aquisicao", data="2014-11-21", conhec="2014-11-21", contra="",
         base="incorporação de ações consumada na AGE concluída 'nesta data' (comunicado de 21/11/2014)",
         fontes=["LLIS_2014_CM_consumacao_dudalina.bin", "LLIS_2014_FR_incorporacao.bin"], pred=[], suc=[],
         rot="Restoque: incorporação de ações da Dudalina (21/11/2014)", obs=""),
    dict(grupo=G1, evento="E13b-RRRP-2021", cid="BR_CVM_025291", papel="adquirente da totalidade das ações da Duna Energia",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2021-11-01", conhec="2021-11-03", contra="",
         base="condições suspensivas implementadas em 01/11/2021; Duna vira subsidiária integral (fato relevante de 03/11/2021)",
         fontes=["RRRP_2021_FR_conclusao_duna.bin"], pred=[], suc=[], rot="3R Petroleum: aquisição da Duna Energia (01/11/2021)", obs=""),
    dict(grupo=G1, evento="E13b-LWSA-2021", cid="BR_CVM_024910", papel="adquirente de 100% da Vindi",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2021-01-12", conhec="2021-01-12", contra="",
         base="aquisição definitiva concluída 'na presente data' (fato relevante de 12/01/2021); Vindi avaliada em R$ 180 mi (fato relevante de 29/10/2020)",
         fontes=["LWSA_2021_FR_vindi.bin", "LWSA_2020_FR_proposta_vindi.bin", "LWSA_2020_FR_aceite_vindi.bin", "LWSA_2021_FR_follow_on.bin"], pred=[], suc=[],
         rot="Locaweb: aquisição da Vindi (12/01/2021)",
         obs="O Δln do 1T21 inclui o follow-on de jan./fev. de 2021; a materialidade se sustenta pelo preço (R$ 180 mi = 12% do ativo de 1.452 mi)."),
    dict(grupo=G1, evento="E13b-PCAR-2019b", cid="BR_CVM_014826", papel="adquirente de 96,57% do Éxito (OPA liquidada)",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2019-11-27", conhec="2019-11-27", contra="",
         base="liquidação da OPA do Éxito 'nesta data' (fato relevante de 27/11/2019)", fontes=["PCAR_2019_FR_liquidacao_opa_exito.bin"], pred=[], suc=[],
         rot="GPA: aquisição do controle do Éxito (27/11/2019)",
         obs="Achado na leitura do GPA, fora da triagem (Δln de 0,325 no 4T19 < 0,40). Comparativo do 1T20 igual ao original (12.709 mi)."),
    # ===================== grupo 2: reorganizações sob controle comum e desinvestimentos =====================
    dict(grupo=G2, evento="E13b-CSAN-2021", cid="BR_CVM_019836", papel="incorporadora da Cosan Logística e da Cosan Limited (controle comum)",
         tipo="reorganizacao", trat="reorganizacao_sem_reapresentacao", data="2021-03-01", conhec="2021-03-01", contra="BR_CVM_023485",
         base="AGEs de 22/01/2021; eficácia do aumento de capital em 01/03/2021; 'resultados do segmento de Logística consolidados a partir de 1º de março de 2021' (ITR 1T21, nota 4)",
         fontes=["CSAN_2021_FR_atualizacao_reorg.bin", "CSAN_2021_FR_aprovacao_reorg.bin", "CSAN_019836_ITR_2021-03-31_v2_104366.bin"],
         pred=["RLOG3"], suc=["CSAN3"], rot="Cosan: incorporação da Cosan Logística e da Cosan Limited (01/03/2021)",
         obs="Reorganização sob controle comum sem reapresentação: receita comparativa do 1T21 = 3.506 mi = original do 1T20."),
    dict(grupo=G2, evento="E13b-CSAN-2021", cid="BR_CVM_023485", papel="incorporada (RLOG3 encerrada)", tipo="reorganizacao", trat="predecessora",
         data="2021-03-01", conhec="2021-03-01", contra="", base="Cosan Logística incorporada pela Cosan", fontes=["CSAN_2021_FR_atualizacao_reorg.bin"],
         pred=["RLOG3"], suc=[], rot="Cosan Logística incorporada pela Cosan (01/03/2021)", obs="Demonstrações próprias sem quebra."),
    dict(grupo=G2, evento="E13b-VIVT-2011", cid="BR_CVM_017671", papel="Telesp: incorporadora das ações da Vivo Participações (controle comum)",
         tipo="reorganizacao", trat="reorganizacao_sem_reapresentacao", data="2011-04-27", conhec="2011-04-27", contra="",
         base="incorporação de ações aprovada nas AGEs de 27/04/2011; recesso encerrado em 30/05/2011 sem reconsideração; TLPP3/TLPP4 a partir de 08/06/2011",
         fontes=["VIVT_2011_AV_recesso.bin", "VIVT_2011_CM_encerramento_recesso.bin", "VIVT_2011_FR_reorganizacao.bin"],
         pred=["VIVO3", "VIVO4"], suc=["TLPP3", "TLPP4"], rot="Telefônica Brasil (Telesp): incorporação de ações da Vivo Participações (27/04/2011)",
         obs="Comparativo do 1S11 (7.789 mi) na base só da Telesp (o 1T10 comparativo do ITR 1T11 é 3.894 mi): sem reapresentação. Vivo Participações fora do painel v10g."),
    dict(grupo=G2, evento="E13b-TIET-2015", cid="BR_CVM_018970", papel="Companhia Brasiliana (AES Tietê Energia): cindida e incorporadora da AES Tietê S.A.",
         tipo="cisao_parcial_e_incorporacao", trat="cisao_com_reapresentacao", data="2015-12-31", conhec="2015-12-28", contra="",
         base="condições suspensivas implementadas; 'todas as operações tornar-se-ão efetivas no dia 31 de dezembro de 2015' (comunicado de 28/12/2015)",
         fontes=["TIET_2015_CM_condicoes_suspensivas.bin", "TIET_2015_FR_cisao_parcial.bin", "TIET_2015_FR_incorporacao_tiete.bin"],
         pred=["GETI3", "GETI4"], suc=["TIET11", "TIET3", "TIET4"], rot="AES Tietê Energia: cisão da Brasiliana e incorporação da AES Tietê (31/12/2015)",
         obs="DFP 2015 com comparativo reapresentado (receita 2014 de 3.205 contra 11.765 mi originais): verificado documento a documento pela regra do E13."),
    dict(grupo=G2, evento="E13b-OIBR-2022a", cid="BR_CVM_011312", papel="alienante da UPI Ativos Móveis (operação descontinuada)",
         tipo="desinvestimento", trat="reorganizacao_com_predecessora", data="2022-04-20", conhec="2022-04-20", contra="",
         base="fechamento da alienação da UPI Ativos Móveis (fato relevante de 20/04/2022; ITR 2T22, nota de ativos mantidos para venda)",
         fontes=["OIBR_2022_FR_fechamento_upi_moveis.bin", "OIBR_011312_ITR_2022-06-30_v1_119687.bin"], pred=[], suc=[],
         rot="Oi: alienação da UPI Ativos Móveis (20/04/2022)", nota_cresc=NOTA_CONTINUADAS,
         obs="UPI Ativos Móveis e UPI InfraCo classificadas como mantidas para venda e operação descontinuada: receita nos dois períodos em operações continuadas; ativo 78.697 -> 50.815 mi."),
    dict(grupo=G2, evento="E13b-OIBR-2022b", cid="BR_CVM_011312", papel="alienante do controle da UPI InfraCo (V.tal; fica com 42%)",
         tipo="desinvestimento", trat="reorganizacao_com_predecessora", data="2022-06-09", conhec="2022-06-09", contra="",
         base="fechamento da alienação parcial da UPI InfraCo (fato relevante de 09/06/2022)",
         fontes=["OIBR_2022_FR_fechamento_infraco.bin", "OIBR_011312_ITR_2022-06-30_v1_119687.bin"], pred=[], suc=[],
         rot="Oi: alienação do controle da UPI InfraCo (09/06/2022)", nota_cresc=NOTA_CONTINUADAS, obs=""),
    dict(grupo=G2, evento="E13b-PCAR-2019a", cid="BR_CVM_014826", papel="alienante da totalidade da participação na Via Varejo (operação descontinuada)",
         tipo="desinvestimento", trat="reorganizacao_com_predecessora", data="2019-06-14", conhec="2019-06-14", contra="",
         base="alienação 'nesta data' em leilão na B3, liquidação em 18/06/2019 (fato relevante de 14/06/2019)",
         fontes=["PCAR_2019_FR_alienacao_via.bin"], pred=[], suc=[], rot="GPA: venda da Via Varejo (14/06/2019)", nota_cresc=NOTA_CONTINUADAS,
         obs="Receita já sem a Via Varejo antes da venda (comparativo do 1S19 = 23.118 mi = original do 1S18); ativo 57.672 -> 32.866 mi."),
    dict(grupo=G2, evento="E13b-PCAR-2023", cid="BR_CVM_014826", papel="perde o controle do Éxito (segregação por redução de capital)",
         tipo="desinvestimento", trat="reorganizacao_com_predecessora", data="2023-08-08", conhec="2023-08-08", contra="",
         base="'A Companhia deixou de exercer o controle sobre o Éxito nesta data' (08/08/2023), consolidando até 31/07/2023 (ITR 3T23, nota 1.2); fato relevante de 08/08/2023",
         fontes=["PCAR_2023_FR_segregacao_exito.bin", "PCAR_014826_ITR_2023-09-30_v1_131681.bin"], pred=[], suc=[],
         rot="GPA: segregação do Éxito (08/08/2023)", nota_cresc=NOTA_CONTINUADAS,
         obs="Éxito em operações descontinuadas desde a DFP 2022 (receita de 2022 = 17.321 mi nos dois documentos); ativo 44.398 -> 22.685 mi."),
    dict(grupo=G2, evento="E13b-MMXM-2014", cid="BR_CVM_017914", papel="perde o controle da Porto Sudeste (fica com 35%, coligada)",
         tipo="desinvestimento", trat="reorganizacao_sem_reapresentacao", data="2014-02-27", conhec="2014-02-27", contra="",
         base="investimento de Trafigura e Mubadala concluído 'na presente data' (fato relevante de 27/02/2014); Porto Sudeste passa a coligada (ITR 1T14, nota 1)",
         fontes=["MMXM_2014_FR_conclusao_porto_sudeste.bin", "MMXM_017914_ITR_2014-03-31_v1_39474.bin"], pred=[], suc=[],
         rot="MMX: perda de controle da Porto Sudeste (27/02/2014)",
         obs="Comparativo do 1T14 igual ao original (237,0 mi): sem reapresentação. A marca de crescimento segue a regra do E13; o efeito na receita pode ser pequeno se o terminal da Porto Sudeste ainda não operava (não verificado)."),
    dict(grupo=G2, evento="E13b-RNEW-2017", cid="BR_CVM_021636", papel="alienante das ações da Nova Energia (Complexo Alto Sertão II)",
         tipo="desinvestimento", trat="reorganizacao_sem_reapresentacao", data="2017-08-03", conhec="2017-08-03", contra="",
         base="venda à AES Tietê concluída 'na presente data' (fato relevante de 03/08/2017; ITR 3T17)",
         fontes=["RNEW_2017_FR_alto_sertao.bin", "RNEW_021636_ITR_2017-09-30_v2_69786.bin"], pred=[], suc=[],
         rot="Renova: venda do Complexo Alto Sertão II (03/08/2017)",
         obs="Comparativo do 9M17 igual ao original (352,4 mi): sem reapresentação. A venda das ações da TerraForm Global (03/07/2017) é ativo financeiro, sem mudança de perímetro."),
    dict(grupo=G2, evento="E13b-IGBR-2021", cid="BR_CVM_006815", papel="alienante da RJS S.A. (subsidiária integral)",
         tipo="desinvestimento", trat="reorganizacao_sem_reapresentacao", data="2021-02-09", conhec="2021-02-09", contra="",
         base="venda da RJS ao BTG Pactual implementada 'nesta data' (fato relevante de 09/02/2021)", fontes=["IGBR_2021_FR_venda_rjs.bin"], pred=[], suc=[],
         rot="IGB: venda da RJS (09/02/2021)", obs="Comparativo do 1T21 igual ao original (1,7 mi): sem reapresentação."),
    dict(grupo=G2, evento="E13b-AZEV-2025a", cid="BR_CVM_011975", papel="cindida: ativos de energia e E&P vertidos à AZTE",
         tipo="cisao_parcial", trat="cisao_com_reapresentacao", data="2025-02-13", conhec="2025-01-30", contra="",
         base="eficácia da cisão parcial em 13/02/2025 (fato relevante conjunto de 30/01/2025)", fontes=["AZEV_2025_FR_cisao.bin"], pred=[], suc=["AZTE3"],
         rot="Azevedo & Travassos: cisão parcial para a AZTE (13/02/2025)", obs="Reapresentação do comparativo verificada documento a documento pela regra do E13."),
    dict(grupo=G2, evento="E13b-AZEV-2025b", cid="BR_CVM_011975", papel="incorporadora das ações da MKS e da Congem",
         tipo="incorporacao_de_acoes", trat="aquisicao", data="2025-02-20", conhec="2025-02-20", contra="",
         base="incorporação de ações finalizada, com aumento de capital de R$ 751 mi (comunicado de 20/02/2025)", fontes=["AZEV_2025_CM_conclusao_incorporacoes.bin", "AZEV_2025_FR_cisao.bin"],
         pred=[], suc=[], rot="Azevedo & Travassos: incorporação de ações da MKS e da Congem (20/02/2025)", obs="Aumento de capital de R$ 751 mi = 109% do ativo de 31/12/2024."),
    # ===================== grupo 3: companhias novas da v11 =====================
    dict(grupo=G3, evento="E13b-MATD-2021", cid="BR_CVM_025690", papel="adquirente de 70% da holding do Grupo Porto Dias",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2021-10-31", conhec="2021-11-01", contra="",
         base="operação concluída 'na data de hoje' (comunicado datado de 31/10/2021, entregue em 01/11/2021); A3Data (50,1%) em 01/11/2021",
         fontes=["MATD_2021_CM_fechamento_porto_dias.bin", "MATD_2021_CM_fechamento_a3.bin"], pred=[], suc=[],
         rot="Mater Dei: aquisição do Grupo Porto Dias (31/10/2021)", obs=""),
    dict(grupo=G3, evento="E13b-ONCO-2021a", cid="BR_CVM_026123", papel="adquirente (por controlada) de 84% do UMC",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2021-10-01", conhec="2021-10-01", contra="",
         base="aquisição concluída 'na presente data' (fato relevante de 01/10/2021)", fontes=["ONCO_2021_FR_conclusao_umc.bin"], pred=[], suc=[],
         rot="Oncoclínicas: aquisição do UMC (01/10/2021)", obs=""),
    dict(grupo=G3, evento="E13b-ONCO-2021b", cid="BR_CVM_026123", papel="conclusão da operação do Cancer Center com a Unimed-Rio",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2021-12-28", conhec="2021-12-28", contra="",
         base="operação concluída 'na presente data' (fato relevante de 28/12/2021)", fontes=["ONCO_2021_FR_cancer_center.bin"], pred=[], suc=[],
         rot="Oncoclínicas: Cancer Center com a Unimed-Rio (28/12/2021)", obs=""),
    dict(grupo=G3, evento="E13b-ONCO-2022", cid="BR_CVM_026123", papel="incorporadora das ações da Unity Participações",
         tipo="incorporacao_de_acoes", trat="aquisicao", data="2022-07-26", conhec="2022-07-27", contra="",
         base="condições suspensivas satisfeitas e data de eficácia da incorporação de ações = 26/07/2022 (comunicado de 26/07/2022, entregue em 27/07/2022)",
         fontes=["ONCO_2022_CM_eficacia_incorporacao.bin"], pred=[], suc=[], rot="Oncoclínicas: incorporação de ações da Unity (26/07/2022)", obs=""),
    dict(grupo=G3, evento="E13b-IFCM-2021a", cid="BR_CVM_025747", papel="adquirente (por subsidiária) da totalidade da Tatix",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2021-08-10", conhec="2021-08-10", contra="",
         base="aquisição concluída 'na data de hoje' por R$ 124 mi (fato relevante de 10/08/2021)", fontes=["IFCM_2021_FR_conclusao_tatix.bin"], pred=[], suc=[],
         rot="Infracommerce: aquisição da Tatix (10/08/2021)", obs="Preço de R$ 124 mi = 9% do ativo de 30/06/2021; material pela regra do E13 (Δln)."),
    dict(grupo=G3, evento="E13b-IFCM-2021b", cid="BR_CVM_025747", papel="incorporadora das ações da Synapcom",
         tipo="incorporacao_de_acoes", trat="aquisicao", data="2021-11-26", conhec="2021-11-29", contra="",
         base="aquisição e incorporação de ações concluídas em 26/11/2021 (fato relevante de 29/11/2021)", fontes=["IFCM_2021_FR_conclusao_synapcom.bin"], pred=[], suc=[],
         rot="Infracommerce: incorporação da Synapcom (26/11/2021)", obs=""),
    dict(grupo=G3, evento="E13b-DESK-2021a", cid="BR_CVM_026026", papel="adquirente (pela Starnet) da Net Barretos",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2021-11-05", conhec="2021-11-05", contra="",
         base="fechamento 'nesta data' (fato relevante de 05/11/2021)", fontes=["DESK_2021_FR_fechamento_netbarretos.bin"], pred=[], suc=[],
         rot="Desktop: aquisição da Net Barretos (05/11/2021)", obs=""),
    dict(grupo=G3, evento="E13b-DESK-2021b", cid="BR_CVM_026026", papel="adquirente da LP Net e coligadas",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2021-12-02", conhec="2021-12-02", contra="",
         base="fechamento 'nesta data' (fato relevante de 02/12/2021)", fontes=["DESK_2021_FR_fechamento_lpnet.bin"], pred=[], suc=[],
         rot="Desktop: aquisição da LP Net (02/12/2021)", obs=""),
    dict(grupo=G3, evento="E13b-DESK-2022", cid="BR_CVM_026026", papel="adquirente (por controlada) da Infolog",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2022-01-03", conhec="2022-01-03", contra="",
         base="fechamento 'nesta data' (fato relevante de 03/01/2022)", fontes=["DESK_2022_FR_fechamento_infolog.bin"], pred=[], suc=[],
         rot="Desktop: aquisição da Infolog (03/01/2022)", obs=""),
    dict(grupo=G3, evento="E13b-DESK-2023", cid="BR_CVM_026026", papel="adquirente de 70% da Fasternet",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2023-03-03", conhec="2023-03-03", contra="",
         base="fechamento 'nesta data' (fato relevante de 03/03/2023)", fontes=["DESK_2023_FR_conclusao_fasternet.bin"], pred=[], suc=[],
         rot="Desktop: aquisição da Fasternet (03/03/2023)", obs=""),
    dict(grupo=G3, evento="E13b-FIQE-2022", cid="BR_CVM_026050", papel="adquirente de 100% da Sygo Internet e da Netloan",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2022-08-15", conhec="2022-08-15", contra="",
         base="aquisição concluída 'nesta data' (fato relevante de 15/08/2022)", fontes=["FIQE_2022_FR_conclusao_sygo.bin"], pred=[], suc=[],
         rot="Unifique: aquisição da Sygo (15/08/2022)", obs=""),
    dict(grupo=G3, evento="E13b-RAIZ-2021a", cid="BR_CVM_025917", papel="Raízen Combustíveis recebe 100% da Raízen Energia em aumento de capital (controle comum)",
         tipo="reorganizacao", trat="reorganizacao_sem_reapresentacao", data="2021-06-01", conhec="2021-06-01", contra="",
         base="contribuição das ações da RESA 'nesta data', pelo valor patrimonial contábil (fato relevante de 01/06/2021; ITR 2T21, nota 1)",
         fontes=["RAIZ_2021_FR_contribuicao_raizen_energia.bin", "RAIZ_025917_ITR_2021-06-30_v1_107733.bin"], pred=[], suc=["RAIZ4"],
         rot="Raízen: contribuição da Raízen Energia (01/06/2021)",
         obs="Exercício de abril a março: o crescimento usa a duração do acumulado de cada documento. Comparativos do ITR 2T21 só da Raízen Combustíveis (sem reapresentação)."),
    dict(grupo=G3, evento="E13b-RAIZ-2021b", cid="BR_CVM_025917", papel="adquirente da totalidade das ações da Biosev",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2021-08-10", conhec="2021-08-10", contra="BR_CVM_022845",
         base="aquisição concluída 'nesta data' (fato relevante de 10/08/2021)", fontes=["RAIZ_2021_FR_conclusao_biosev.bin"], pred=["BSEV3"], suc=["RAIZ4"],
         rot="Raízen: aquisição da Biosev (10/08/2021)", obs=""),
    dict(grupo=G3, evento="E13b-RAIZ-2021b", cid="BR_CVM_022845", papel="adquirida (BSEV3 encerrada)", tipo="aquisicao_de_controle", trat="predecessora",
         data="2021-08-10", conhec="2021-08-10", contra="", base="Biosev adquirida pela Raízen", fontes=["RAIZ_2021_FR_conclusao_biosev.bin"],
         pred=["BSEV3"], suc=[], rot="Biosev adquirida pela Raízen (10/08/2021)", obs="Demonstrações próprias sem quebra."),
    dict(grupo=G3, evento="E13b-ECOM-2021", cid="BR_CVM_026077", papel="adquirente da RIWeb",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2021-10-01", conhec="2021-10-04", contra="",
         base="aquisição da RIWeb finalizada em 01/10/2021 (comunicado de 04/10/2021); a Economatica foi só contratada em 01/10/2021",
         fontes=["ECOM_2021_CM_conclusao_riweb.bin", "ECOM_2021_FR_economatica.bin"], pred=[], suc=[], rot="TC: aquisição da RIWeb (01/10/2021)",
         obs="O salto do 3T21 é o IPO de julho de 2021."),
    dict(grupo=G3, evento="E13b-ARML-2021", cid="BR_CVM_026069", papel="adquirente de 100% da Bauko",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2021-11-03", conhec="2021-11-03", contra="",
         base="assinatura e fechamento 'nesta mesma data' (fato relevante de 03/11/2021); preço de R$ 213,2 mi",
         fontes=["ARML_2021_FR_aquisicao.bin"], pred=[], suc=[], rot="Armac: aquisição da Bauko (03/11/2021)",
         obs="Preço de R$ 213,2 mi = 11% do ativo de 30/09/2021."),
    dict(grupo=G3, evento="E13b-VIGR-2013", cid="BR_CVM_022772", papel="adquirente de 50% e do controle da Itambé",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2013-06-28", conhec="2013-06-28", contra="",
         base="fechamento 'nesta data' (comunicado de 28/06/2013); controle a partir de 28/06/2013 e balanço de 30/06/2013 consolidado (ITR 2T13, nota 5)",
         fontes=["VIGR_2013_CM_conclusao_investimento.bin", "VIGR_022772_ITR_2013-06-30_v2_31725.bin"], pred=[], suc=[],
         rot="Vigor: aquisição do controle da Itambé (28/06/2013)", obs="Resultado da Itambé consolidado a partir de 01/07/2013."),
    dict(grupo=G3, evento="E13b-PTPA-2011", cid="BR_CVM_013412", papel="Petropar (Évora): adquirente do negócio de não tecidos higiênicos da Fiberweb",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2011-12-30", conhec="2012-11-14", contra="",
         base="'em 30 de dezembro de 2011 foi finalizada a aquisição' dos 50% restantes da FitesaFiberweb e de seis unidades (DFP 2011, versão 3); contratos assinados em 10/11/2011",
         fontes=["PTPA_013412_DFP_2011-12-31_v3_22784.bin", "PTPA_2011_FR_aquisicao.bin"], pred=[], suc=[],
         rot="Évora (Petropar): aquisição dos não tecidos da Fiberweb (30/12/2011)",
         obs="data_conhecimento = recebimento da DFP 2011 versão 3 (única sobrevivente); o fato relevante de 10/11/2011 só previa o fechamento."),
    dict(grupo=G3, evento="E13b-JALL-2022", cid="BR_CVM_025496", papel="adquirente da totalidade das quotas da Santa Vitória",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2022-10-03", conhec="2022-10-03", contra="",
         base="consumação da transação 'nesta data' (fato relevante de 03/10/2022)", fontes=["JALL_2022_FR_closing_santa_vitoria.bin"], pred=[], suc=[],
         rot="Jalles Machado: aquisição da Santa Vitória (03/10/2022)", obs="Exercício de abril a março."),
    dict(grupo=G3, evento="E13b-AESB-2022", cid="BR_CVM_025640", papel="adquirente das holdings e SPEs dos complexos eólicos Ventos do Araripe, Caetés e Cassino",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2022-11-30", conhec="2022-11-30", contra="",
         base="aquisição concluída 'na presente data' (fato relevante de 30/11/2022)", fontes=["AESB_2022_FR_conclusao_eolicos.bin"], pred=[], suc=[],
         rot="AES Brasil: aquisição de complexos eólicos (30/11/2022)", obs=""),
    dict(grupo=G3, evento="E13b-DOTZ-2022", cid="BR_CVM_025836", papel="incorporadora das ações da Noverde",
         tipo="incorporacao_de_acoes", trat="aquisicao", data="2022-08-01", conhec="2022-08-01", contra="",
         base="AGE e fechamento 'nesta data' (fato relevante de 01/08/2022)", fontes=["DOTZ_2022_FR_incorporacao_noverde.bin"], pred=[], suc=[],
         rot="Dotz: incorporação de ações da Noverde (01/08/2022)", obs=""),
    dict(grupo=G3, evento="E13b-VVEO-2021a", cid="BR_CVM_025682", papel="adquirente da totalidade das quotas da Daviso",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2021-05-31", conhec="2021-05-31", contra="",
         base="compra concluída 'nessa data' (fato relevante de 31/05/2021)", fontes=["VVEO_2021_FR_conclusao_daviso.bin"], pred=[], suc=[],
         rot="CM Hospitalar (Viveo): aquisição da Daviso (31/05/2021)", obs=""),
    dict(grupo=G3, evento="E13b-VVEO-2021b", cid="BR_CVM_025682", papel="adquirente de FW, Tecno4, Pointmed, Apijã, Macromed, Cirúrgica Mafra e Laborsys",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2021-11-01", conhec="2021-11-01", contra="",
         base="fechamentos em 01/11 (FW, Tecno4, Pointmed), 01/12 (Apijã, Macromed), 02/12 (Mafra) e 03/12/2021 (Laborsys); data do primeiro",
         fontes=["VVEO_2021_FR_conclusao_fw_tecno4_pointmed.bin", "VVEO_2021_FR_conclusao_apija_macromed.bin", "VVEO_2021_FR_conclusao_mafra.bin",
                 "VVEO_2021_FR_conclusao_laborsys.bin"], pred=[], suc=[], rot="CM Hospitalar (Viveo): aquisições do 4T21 (01/11 a 03/12/2021)",
         obs="Sete aquisições no mesmo trimestre, tratadas como um evento."),
    dict(grupo=G3, evento="E13b-VVEO-2022a", cid="BR_CVM_025682", papel="adquirente de FAMAP, Life e Pro Infusion",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2022-07-29", conhec="2022-07-29", contra="",
         base="fechamentos em 29/07 (FAMAP), 31/08 (Life) e 30/09/2022 (Pro Infusion); data do primeiro",
         fontes=["VVEO_2022_FR_conclusao_famap.bin", "VVEO_2022_FR_conclusao_life.bin", "VVEO_2022_FR_conclusao_proinfusion.bin"], pred=[], suc=[],
         rot="CM Hospitalar (Viveo): aquisições do 3T22 (29/07 a 30/09/2022)", obs=""),
    dict(grupo=G3, evento="E13b-VVEO-2022b", cid="BR_CVM_025682", papel="adquirente de PHD (Hospshop) e Nutrifica",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2022-10-31", conhec="2022-10-31", contra="",
         base="fechamentos em 31/10 (PHD) e 29/11/2022 (Nutrifica, R$ 16,9 mi); data do primeiro",
         fontes=["VVEO_2022_FR_conclusao_phd.bin", "VVEO_2022_FR_conclusao_nutrifica.bin"], pred=[], suc=[],
         rot="CM Hospitalar (Viveo): aquisições do 4T22 (31/10 e 29/11/2022)", obs=""),
    dict(grupo=G3, evento="E13b-GGPS-2021", cid="BR_CVM_025712", papel="adquirente (por controladas) de Ávila/Unicacorp, Rudder e Comau do Brasil",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2021-10-18", conhec="2021-10-18", contra="",
         base="aquisições concluídas em 18/10 (Unicacorp), 22/11 (Rudder) e 15/12/2021 (Comau); data da primeira",
         fontes=["GGPS_2021_FR_conclusao_unicacorp.bin", "GGPS_2021_FR_conclusao_rudder.bin", "GGPS_2021_FR_conclusao_comau.bin"], pred=[], suc=[],
         rot="GPS: aquisições do 4T21 (18/10 a 15/12/2021)", obs=""),
    dict(grupo=G3, evento="E13b-GGPS-2024", cid="BR_CVM_025712", papel="adquirente (por controlada) de 100% do Grupo GRSA",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2024-05-31", conhec="2024-06-03", contra="",
         base="aquisição concluída em 31/05/2024 (fato relevante de 03/06/2024)", fontes=["GGPS_2024_FR_conclusao_grsa.bin"], pred=[], suc=[],
         rot="GPS: aquisição do Grupo GRSA (31/05/2024)", obs=""),
    dict(grupo=G3, evento="E13b-KRSA-2022", cid="BR_CVM_025879", papel="adquirente (por controlada indireta) de 100% do IDE",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2022-04-01", conhec="2022-04-03", contra="",
         base="aquisição concluída em 01/04/2022 (comunicado de 03/04/2022)", fontes=["KRSA_2022_CM_closing_ide.bin"], pred=[], suc=[],
         rot="Kora Saúde: aquisição do IDE (01/04/2022)", obs=""),
    dict(grupo=G3, evento="E13b-MATD-2024", cid="BR_CVM_025690", papel="alienante da totalidade da participação no Centro Saúde Norte",
         tipo="desinvestimento", trat="cisao_com_reapresentacao", data="2024-09-16", conhec="2024-09-16", contra="",
         base="alienação concluída 'nesta data' (fato relevante de 16/09/2024)", fontes=["MATD_2024_FR_desinvestimento_csn.bin"], pred=[], suc=[],
         rot="Mater Dei: venda do Centro Saúde Norte (16/09/2024)",
         obs="Reapresentação do comparativo verificada documento a documento pela regra do E13 (o desinvestimento foi anunciado em 30/05/2024, depois dos documentos de 2023)."),
    dict(grupo=G3, evento="E13b-SRNA-2024", cid="BR_CVM_026441", papel="permuta: passa a 100% do Complexo Ventos da Bahia e cede a participação no Complexo Pirapora",
         tipo="permuta_de_participacoes", trat="aquisicao", data="2024-03-28", conhec="2024-03-28", contra="",
         base="permuta concluída 'na presente data' (comunicado de 28/03/2024)", fontes=["SRNA_2024_CM_conclusao_permuta.bin"], pred=[], suc=[],
         rot="Serena: permuta com a EDFR (28/03/2024)", obs=""),
    dict(grupo=G3, evento="E13b-FICT-2024", cid=FICTOR, papel="adquirente (pela Atom Traders) do Cebrac",
         tipo="aquisicao_de_controle", trat="aquisicao", data="2024-01-12", conhec="2024-01-12", contra="",
         base="'a implementação da Operação ocorre após trânsito em julgado da decisão do CADE, realizada nesta data de hoje' (fato relevante de 12/01/2024)",
         fontes=["FICT_2024_FR_cebrac.bin"], pred=[], suc=[], rot="Atom (Fictor): aquisição do Cebrac (12/01/2024)", obs="Regime Atom (2020-06-30 a 2024-12-10)."),
]

# --------------------------------------------------------------------------------------------
# Eventos examinados sem alerta (decisão nao_alertar ou limitacao), com o motivo.
# --------------------------------------------------------------------------------------------
def _n(id_, grupo, cid, trimestre, evento, decisao, motivo, fontes=()):
    return dict(id=id_, grupo=grupo, company_id=cid, trimestre_do_salto=trimestre, evento=evento, decisao=decisao, motivo=motivo,
                fontes="; ".join(f"fontes/{f}" for f in fontes))


NAO = [
    # --- grupo 1 ---
    _n("N-MOVI-2021", G1, "BR_CVM_023825", "2021-03-31", "Movida: aquisição da Vox Frotas (19/03/2021)", "nao_alertar",
       "não material pela fonte primária: enterprise value de R$ 89 mi ≈ 1% do ativo de 8.503 mi; o Δln de 0,428 do 1T21 não é do evento", ["MOVI_2021_FR_conclusao_vox.bin"]),
    _n("N-RADL-2019", G1, "BR_CVM_005258", "2019-03-31", "Raia Drogasil: contrato de compra da Drogaria Onofre (27/02/2019)", "nao_alertar",
       "o fato relevante de 27/02/2019 é de assinatura (fechamento previsto em até 120 dias, após o CADE); sem conclusão no trimestre. O salto do 1T19 coincide com a adoção do CPC 06 (R2) em 01/01/2019 (não verificado na fonte)",
       ["RADL_2019_FR_onofre.bin"]),
    _n("N-LINX-2019", G1, "BR_CVM_023035", "2019-06-30", "Linx: aquisições da Hiper (02/04/2019) e da Millennium (27/06/2019)", "nao_alertar",
       "não material pela fonte: R$ 17,7 mi + até R$ 32,3 mi (Hiper) e R$ 65,0 mi + até R$ 44,6 mi (Millennium), no máximo 3% e 6% do ativo de 1.749 mi; o salto do 2T19 coincide com a oferta de ações (ADS) de junho de 2019",
       ["LINX_2019_FR_hiper.bin", "LINX_2019_FR_millennium.bin"]),
    _n("N-SQIA-2021", G1, "BR_CVM_022799", "2021-09-30", "Sinqia: contrato de compra do negócio da Mercer Brasil (27/07/2021)", "nao_alertar",
       "assinatura sujeita a aprovação; preço de até R$ 35 mi ≈ 5% do ativo de 716 mi: não material", ["SQIA_2021_FR_mercer.bin"]),
    _n("N-ALPA-2021", G1, "BR_CVM_010456", "2021-12-31", "Alpargatas: 49,9% da Rothy's (20/12/2021) e proposta de venda da Osklen (01/11/2021)", "nao_alertar",
       "sem mudança de perímetro consolidado no trimestre: Rothy's com 49,9% (sem controle) e a venda da Osklen ainda dependia de contratos definitivos",
       ["ALPA_2021_FR_rothys.bin", "ALPA_2021_FR_osklen.bin"]),
    _n("N-PADT-2016", G1, "BR_CVM_018414", "2016-12-31", "Ideiasnet: contratos de venda da Tectotal (23/12/2016) e da Officer (27/12/2016)", "limitacao",
       "contratos assinados, com conclusão sujeita ao CADE; a data de perda de controle não está na fonte baixada", ["PADT_2016_FR_venda_tectotal.bin", "PADT_2016_FR_venda_officer.bin"]),
    _n("N-SEQL-2024", G1, "BR_CVM_025160", "2024-12-31", "Sequoia: venda da logtech (05/12/2024)", "nao_alertar",
       "não material: valor líquido de R$ 31,5 mi e receita anual de 14,3 mi (2023) contra ativo de 1.905 mi", ["SEQL_2024_CM_venda_logtech.bin"]),
    _n("N-GSHP-2019", G1, "BR_CVM_021008", "2019-06-30", "General Shopping: extinção dos usufrutos do Parking Partners (18/04/2019)", "nao_alertar",
       "operação imobiliária (extinção de usufrutos), não é aquisição nem perda de controle de sociedade", ["GSHP_2019_FR_conclusao_operacao.bin"]),
    _n("N-MYPK-2012", G1, "BR_CVM_011932", "2012-03-31", "Iochpe-Maxion: comunicado de negócios da AmstedMaxion (10/01/2012)", "nao_alertar",
       "comunicado comercial (vendas de vagões), sem mudança de perímetro", ["MYPK_2012_CM_amstedmaxion.bin"]),
    # --- grupo 2 ---
    _n("N-IGTA-2013", G2, "BR_CVM_008672", "2013-03-31", "Jereissati: fim da consolidação proporcional (CPC 19 R2) e reorganização da CTX", "nao_alertar",
       "o salto do 1T13 é mudança de norma: o CPC 19 (R2) eliminou a consolidação proporcional, com reapresentação do 31/12/2012 e do 1T12 (ITR 1T13); a reorganização da CTX foi aprovada em 02/04/2013, depois do trimestre. Fora do escopo de evento societário (como o CPC 06 R2)",
       ["IGTA_008672_ITR_2013-03-31_v1_27450.bin", "IGTA_2013_FR_reorg_ctx.bin", "IGTA_2013_FR_aprovacao_reorg_ctx.bin"]),
    _n("N-CCXC-2016", G2, "BR_CVM_020184", "2016-09-30", "CCX: venda dos ativos de mineração à Yildirim (19/09/2016)", "nao_alertar",
       "venda de ativos (Asset Purchase Agreement da CCX Colômbia), não de participação societária: fora do escopo de evento societário por definição do E13", ["CCXC_2016_FR_fechamento_yildirim.bin"]),
    _n("N-RRRP-2023", G2, "BR_CVM_025291", "2023-06-30", "3R: conclusão da aquisição do Polo Potiguar (07/06/2023)", "nao_alertar",
       "compra de ativos (concessões), fora do escopo de evento societário por definição do E13 (decisão do pesquisador)"),
    _n("N-PRIO-2019", G2, "BR_CVM_022187", "2019-03-31", "PRIO: aquisição de participação no Campo de Frade (25/03/2019)", "nao_alertar",
       "compra de ativo (campo de petróleo), fora do escopo de evento societário por definição do E13 (decisão do pesquisador)"),
    _n("N-BRAP-2021", G2, "BR_CVM_018724", "2021-12-31", "Bradespar: redução de capital com entrega de ações da Vale", "nao_alertar",
       "sem mudança de perímetro consolidado (Vale é coligada por equivalência); redução de capital não é evento societário pelo critério do E13"),
    # --- grupo 3 ---
    _n("N-FIQE-2021", G3, "BR_CVM_026050", "2021-09-30", "Unifique: aquisição do Grupo TKNET (01/08/2021)", "nao_alertar",
       "não material pela fonte: contraprestação de R$ 21,7 mi (ITR 3T21, nota de combinação de negócios) = 3% do ativo de 656 mi; o Δln de 0,89 do 3T21 é do IPO de julho de 2021",
       ["FIQE_2021_CM_conclusao_tknet.bin", "FIQE_026050_ITR_2021-09-30_v1_109782.bin"]),
    _n("N-DESK-2021", G3, "BR_CVM_026026", "2021-09-30", "Desktop: aquisição da Starnet (02/08/2021)", "nao_alertar",
       "não material pela fonte: preço base de R$ 51,5 mi e ativo da Starnet de 19,0 mi (ITR 3T21) contra ativo de 798 mi; o Δln de 0,59 do 3T21 é do IPO de julho de 2021",
       ["DESK_2021_FR_aquisicao_starnet.bin", "DESK_026026_ITR_2021-09-30_v1_110206.bin"]),
    _n("N-ONCO-2021", G3, "BR_CVM_026123", "2021-09-30", "Oncoclínicas: aquisição do Cebrom (01/09/2021)", "nao_alertar",
       "não material pela fonte: Cebrom e CTR adquiridas por R$ 185,7 mi (ITR 3T21) = 6% do ativo de 3.114 mi; o Δln de 0,47 do 3T21 é do IPO de agosto de 2021",
       ["ONCO_2021_FR_conclusao_cebrom.bin", "ONCO_026123_ITR_2021-09-30_v1_110170.bin"]),
    _n("N-KRSA-2021", G3, "BR_CVM_025879", "2021-09-30", "Kora Saúde: aquisição da Gastroclínica (31/08/2021)", "limitacao",
       "materialidade ambígua: o Δln do 3T21 inclui o IPO de agosto de 2021 e a fonte não dá o tamanho da adquirida", ["KRSA_2021_CM_conclusao_gastroclinica.bin"]),
    _n("N-ECOM-2024", G3, "BR_CVM_026077", "2024-12-31", "TC: fechamento da aquisição da Dibran DTVM (04/11/2024)", "nao_alertar",
       "o Δln do 4T24 é negativo (-0,17) e não pode ser explicado pela compra de uma DTVM pequena: materialidade não atribuível ao evento", ["ECOM_2024_FR_fechamento_dibran.bin"]),
    _n("N-ECOM-2025", G3, "BR_CVM_026077", "2025-06-30", "TC: alienação de 49,9% da Economatica (22/05/2025)", "nao_alertar",
       "a primeira etapa vende 49,9% e mantém o controle (50,1%): sem mudança de perímetro; a segunda etapa e o comunicado de 19/01/2026 (liquidação da compradora) não concluem a perda de controle",
       ["ECOM_2025_FR_alienacao_economatica.bin", "ECOM_2026_FR_economatica_desdobramentos.bin"]),
    _n("N-ONCO-2025", G3, "BR_CVM_026123", "2025-09-30; 2025-12-31", "Oncoclínicas: vendas do Hospital Marcos Moraes, do UMC e do Vila da Serra (ago. a nov./2025)", "limitacao",
       "MOU, contrato e proposta vinculante assinados; fechamentos sujeitos a condições, sem data de conclusão nas fontes baixadas",
       ["ONCO_2025_FR_venda_marcos_moraes.bin", "ONCO_2025_FR_venda_umc.bin", "ONCO_2025_FR_venda_vila_da_serra.bin"]),
    _n("N-RAIZ-2025", G3, "BR_CVM_025917", "2025-12-31", "Raízen: venda da usina Continental (10/11/2025)", "nao_alertar",
       "venda de ativos (usina) com contrato assinado; fora do escopo de evento societário e sem conclusão na fonte", ["RAIZ_2025_CM_venda_continental.bin"]),
    _n("N-ARML-2025", G3, "BR_CVM_026069", "2025-12-31", "Armac: contrato de compra de 60% da Engelog Fornecedora (06/11/2025)", "limitacao",
       "contrato assinado; fechamento não informado na fonte baixada", ["ARML_2025_CM_engelog.bin"]),
    _n("N-ARML-2021", G3, "BR_CVM_026069", "2021-12-31", "Armac: incorporação da subsidiária integral RCB (23/12/2021)", "nao_alertar",
       "incorporação de subsidiária integral: sem mudança de perímetro", ["ARML_2021_FR_reorg.bin"]),
    _n("N-TEMP-2014", G3, "BR_CVM_019917", "2014-12-31", "Tempo Participações: incorporação da Tempo Saúde (AGE de 26/12/2014)", "limitacao",
       "a incorporação de subsidiária integral não muda o perímetro; a queda do ativo (616 -> 347 mi) não tem conclusão de operação no índice IPE (há restituição de capital em 16/12/2014), sem fonte que a explique",
       ["TEMP_2014_FR_reorganizacao.bin"]),
    _n("N-TEMP-2015", G3, "BR_CVM_019917", "2015-09-30", "Tempo Participações: AGE de cancelamento de registro e pagamento da transação com a Qualicorp (08/09/2015)", "nao_alertar",
       "sem conclusão de aquisição ou venda de controlada no trimestre na fonte baixada", ["TEMP_2015_FR_qualicorp.bin"]),
    _n("N-FICT-2021", G3, FICTOR, "2021-03-31", "Atom (Fictor): venda da Takion (25/01/2021) e troca de acionista (31/03/2021)", "nao_alertar",
       "Takion vendida por R$ 100 mil (≈ 0,3% do ativo de 32 mi): não material; a compra de 34,78% das ações pela Exame é troca de acionista, sem mudança de perímetro",
       ["FICT_2021_FR_takion.bin", "FICT_2021_FR_alienacao.bin"]),
    _n("N-SRNA-2022", G3, "BR_CVM_026441", "2022-03-31", "Omega (Serena): fato relevante 'Aquisição' de 07/03/2022", "limitacao",
       "o corpo do fato relevante está em imagem (sem texto extraível); sem data de conclusão verificável", ["SRNA_2022_FR_aquisicao.bin"]),
    _n("N-LAND-2021", G3, "BR_CVM_026000", "2021-09-30", "Terra Santa Propriedades Agrícolas: combinação SLC/Terra Santa (data de corte 30/07/2021)", "limitacao",
       "a companhia é a entidade remanescente da operação (fazendas arrendadas à SLC); o Δln de 0,11 não tem mudança de perímetro identificada na fonte", ["LAND_2021_CM_combinacao_slc.bin"]),
    _n("N-PETRO-2021", G3, "BR_CVM_025780", "2021-12-31", "PetroRecôncavo: closing dos polos Miranga e Remanso (dez./2021)", "nao_alertar",
       "compra de ativos (polos de concessão), fora do escopo de evento societário por definição do E13"),
    _n("N-SMLS-2021", G3, "BR_CVM_024252", "2021-06-30", "Smiles: incorporada pela GOL (2021)", "nao_alertar",
       "a Smiles é a incorporada (papel de predecessora): demonstrações próprias sem quebra"),
    _n("N-BOAS-2023", G3, "BR_CVM_025135", "2023-06-30", "Boa Vista: combinação com a Equifax (aprovada em 29/06/2023)", "nao_alertar",
       "a Boa Vista é a adquirida (papel de predecessora); Δln de -0,11 sem mudança de perímetro própria"),
    _n("N-WSON-2021", G3, "BR_CVM_026247", "2021-03-31", "Wilson Sons: ativo de 5,2 mi entre 5.069 e 5.090 mi", "nao_alertar", "artefato de escala que se reverte no trimestre seguinte"),
]

# Saltos coincidentes com IPO ou follow-on, sem conclusão de operação no índice IPE (uma linha cada)
IPO = [
    ("BR_CVM_025518", "2021-03-31", "Westwing"), ("BR_CVM_025500", "2021-03-31", "Bemobi"), ("BR_CVM_025569", "2021-03-31", "Eletromidia"),
    ("BR_CVM_025534", "2021-03-31", "Oceanpact"), ("BR_CVM_025550", "2021-03-31", "Orizon"), ("BR_CVM_024902", "2020-03-31", "Mitre"),
    ("BR_CVM_024236", "2020-03-31", "Priner"), ("BR_CVM_024910", "2020-03-31", "Locaweb"), ("BR_CVM_025461", "2021-03-31", "Grupo Toky (Mobly)"),
    ("BR_CVM_024392", "2019-09-30", "Hapvida (follow-on de julho de 2019)"), ("BR_CVM_026093", "2021-09-30", "Clear Sale"), ("BR_CVM_025836", "2021-06-30", "Dotz"),
    ("BR_CVM_025747", "2021-06-30", "Infracommerce"), ("BR_CVM_025879", "2021-06-30", "Kora Saúde"), ("BR_CVM_025895", "2021-09-30", "Livetech"),
    ("BR_CVM_025780", "2021-06-30", "PetroRecôncavo"), ("BR_CVM_025011", "2020-09-30", "Grupo Soma"), ("BR_CVM_026077", "2021-06-30", "TC (pré-IPO)"),
    ("BR_CVM_026077", "2021-09-30", "TC"), ("BR_CVM_025712", "2021-06-30", "GPS"), ("BR_CVM_022799", "2019-09-30", "Sinqia (oferta restrita de set./2019)"),
    ("BR_CVM_011975", "2021-09-30", "Azevedo & Travassos (aumento de capital privado de ago./2021)"),
]
for cid, tri, nome in IPO:
    NAO.append(_n(f"N-IPO-{cid[-6:]}-{tri[:7]}", G3 if nome in ("Clear Sale", "Dotz", "Infracommerce", "Kora Saúde", "Livetech", "PetroRecôncavo", "Grupo Soma",
                                                                 "TC (pré-IPO)", "TC", "GPS") else G1,
                  cid, tri, f"{nome}: salto do ativo no trimestre de oferta de ações", "nao_alertar",
                  "IPO, follow-on ou aumento de capital, sem evento societário concluído no índice IPE no trimestre"))

ROT_NOTA = "crescimento comparável: comparativo da predecessora"


def projetar_v11_tickers(docs: Path, pregoes: pd.DataFrame, mapa: dict[str, list[str]], janelas: dict | None = None) -> pd.DataFrame:
    """Cópia de m13.projetar_v11 com o mapa company_id -> tickers como parâmetro (união dos pregões) e janela opcional."""
    d = pl.scan_parquet(docs).filter(pl.col("company_id").is_in(list(mapa))).select(
        ["company_id", "reference_date", "filing_version", "filing_date"]).collect().to_pandas()
    d["reference_date"] = pd.to_datetime(d["reference_date"])
    d["filing_date"] = pd.to_datetime(d["filing_date"])
    d = d.groupby(["company_id", "reference_date"], as_index=False)["filing_date"].min()
    datas = pd.date_range("2011-06-30", "2026-06-30", freq="QE")
    linhas = []
    for cid, ts in mapa.items():
        datas_t = pregoes.loc[pregoes.ticker.isin(ts), "date"]
        if datas_t.empty:
            continue
        ini, fim = datas_t.min(), datas_t.max()
        if janelas and cid in janelas:
            ini, fim = max(ini, pd.Timestamp(janelas[cid][0])), min(fim, pd.Timestamp(janelas[cid][1]))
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
            linhas.append(dict(company_id=cid, name="", formation_date=f, reference_date=ref, ticker="/".join(ts),
                               revenue_growth_months=np.nan, revenue_growth_expected_months=np.nan,
                               included_main=np.nan, origem="v11_projecao"))
    return pd.DataFrame(linhas)


def meses_acumulado(novas: list[str]) -> pd.DataFrame:
    """Duração (meses) do acumulado da receita 3.01 consolidada (último exercício) em cada documento das companhias novas."""
    c = (pl.scan_parquet(m13.CONTAS_V11)
         .filter(pl.col("company_id").is_in(novas) & (pl.col("account_code") == "3.01") & pl.col("consolidated")
                 & (pl.col("exercise_order") == "ÚLTIMO") & (pl.col("end_date") == pl.col("reference_date")))
         .select(["company_id", "reference_date", "start_date", "end_date"]).unique().collect().to_pandas())
    c["meses"] = ((pd.to_datetime(c.end_date) - pd.to_datetime(c.start_date)).dt.days / 30.44).round()
    c = c.groupby(["company_id", "reference_date"], as_index=False)["meses"].max()
    c["reference_date"] = pd.to_datetime(c["reference_date"])
    return c


def carregar_ipe(codigos: set[int]) -> pd.DataFrame:
    """Índice IPE (cópias do E13 e do E08, somente leitura), só fatos relevantes, comunicados e avisos das companhias pedidas."""
    partes = []
    for ano in range(2010, 2027):
        f = E13 / "fontes" / f"ipe_cia_aberta_{ano}.zip"
        if not f.exists():
            f = E08 / "fontes" / f"ipe_cia_aberta_{ano}.zip"
        if not f.exists():
            continue
        z = zipfile.ZipFile(f)
        nome = [n for n in z.namelist() if n.endswith(".csv")][0]
        d = pd.read_csv(io.BytesIO(z.read(nome)), sep=";", encoding="latin1", dtype=str, on_bad_lines="skip",
                        usecols=["Codigo_CVM", "Categoria", "Tipo", "Assunto", "Data_Entrega", "Protocolo_Entrega", "Link_Download"])
        d = d[d.Categoria.isin(["Fato Relevante", "Comunicado ao Mercado", "Aviso aos Acionistas"])]
        d = d[pd.to_numeric(d.Codigo_CVM, errors="coerce").isin(codigos)]
        partes.append(d)
    ipe = pd.concat(partes, ignore_index=True)
    ipe["cod"] = ipe.Codigo_CVM.astype(int)
    ipe["entrega"] = pd.to_datetime(ipe.Data_Entrega, errors="coerce")
    t = (ipe.Tipo.fillna("") + " " + ipe.Assunto.fillna("")).str.lower()
    chaves = ("conclus", "consuma", "fechamento", "closing", "incorpora", "aquisi", "combina", "fus", "cis", "reorganiza", "aliena", "venda", "permuta")
    ipe = ipe[t.apply(lambda s: any(k in s for k in chaves)) & ~t.str.contains(r"art\. 12|recompra", regex=True)]
    ipe["num"] = ipe.Link_Download.fillna("").str.extract(r"numProtocolo=(\d+)")[0].fillna("")
    return ipe


def main() -> None:
    fontes = {Path(x["arquivo"]).name: x for x in json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))}
    for lista in ([f for e in EV for f in e["fontes"]], [f for n in NAO for f in n["fontes"].replace("fontes/", "").split("; ") if f]):
        faltam = sorted({f for f in lista if f not in fontes})
        if faltam:
            raise SystemExit(f"fonte não registrada: {faltam}")
    for e in EV:   # data de conhecimento = disponibilidade de uma das fontes do evento
        disp = {str(fontes[f].get("data_disponibilidade"))[:10] for f in e["fontes"]}
        if e["conhec"] not in disp:
            raise SystemExit(f"{e['evento']} {e['cid']}: data_conhecimento {e['conhec']} fora das disponibilidades {sorted(disp)}")

    u = pd.read_parquet(UNIVERSO, columns=["company_id", "name", "new_v11"])
    novas = sorted(u[u.new_v11].company_id.tolist()) + [FICTOR]
    nomes_v11 = dict(zip(u.company_id, u.name))

    # ---------------- pregões e projeção das companhias novas ----------------
    cand = pd.read_csv(CANDIDATOS_NOVAS, dtype=str)
    mapa = {cid: sorted(set(g.ticker) | set(g.predecessor_ticker.dropna())) for cid, g in cand.groupby("company_id") if cid in novas}
    mapa.update(TICKERS_EXTRA)
    todos_tickers = sorted({t for e in EV for t in e["pred"] + e["suc"]} | {t for ts in mapa.values() for t in ts})
    pregoes = m13.pregoes_cotahist(todos_tickers)
    # conferência: a cópia reproduz a projeção do E13 nas 3 companhias do E13
    ref_e13 = m13.projetar_v11(m13.DOCS_V11, pregoes)
    copia = projetar_v11_tickers(m13.DOCS_V11, pregoes, {"BR_CVM_025011": ["SOMA3"], "BR_CVM_025640": ["AESB3"], "BR_CVM_026620": ["AURE3"]})
    pd.testing.assert_frame_equal(ref_e13.reset_index(drop=True), copia.reset_index(drop=True))

    m13.EV = EV
    m13.NOVAS_V11 = novas
    v = m13.ler_contabil()

    painel = m13.ler_painel(PAINEL_V11A, m13.OBS_V9)
    painel["origem"] = "painel_formacao_v11a"
    proj = projetar_v11_tickers(m13.DOCS_V11, pregoes, mapa, JANELAS)
    proj = proj[~proj.set_index(["company_id", "formation_date"]).index.isin(painel.set_index(["company_id", "formation_date"]).index)]
    mes = meses_acumulado(novas)
    proj = proj.drop(columns=["revenue_growth_months"]).merge(
        mes.rename(columns={"meses": "revenue_growth_months"}), on=["company_id", "reference_date"], how="left")
    painel = pd.concat([painel, proj], ignore_index=True)
    assert not painel.duplicated(["company_id", "formation_date"]).any()

    # pares já alertados no E13 e pelo verificador do E13
    a13 = pd.read_csv(E13 / "alertas_comparabilidade.csv", dtype=str)
    a13["fonte_alerta"] = "E13/alertas_comparabilidade.csv"
    ver = json.loads((E13 / "verificacao.json").read_text(encoding="utf-8"))
    a7 = pd.DataFrame([x for x in ver["alertas_corrigidos"] if x.get("acao") == "acrescentar"]).astype(str)
    a7["fonte_alerta"] = "E13/verificacao.json (alertas_corrigidos)"
    exist = pd.concat([a13, a7], ignore_index=True)[["company_id", "formation_date", "evento_ids", "evento_societario", "data_evento_economico",
                                                     "quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel", "fonte_alerta"]]
    pares_exist = set(zip(exist.company_id, exist.formation_date))

    # ---------------- eventos ----------------
    linhas_ev, longas = [], []
    for e in EV:
        d = pd.Timestamp(e["data"])
        r = m13.caracterizar(e, v)
        p = painel[painel.company_id == e["cid"]]
        afet = []
        for _, row in p.iterrows():
            ref = row["reference_date"]
            if r["quebra_contabil_material"]:
                cresc, nivel, nota = m13.bandeiras(ref, m13.meses_crescimento(row), d, e, v)
                if e.get("nota_cresc") and nota == ROT_NOTA:
                    nota = e["nota_cresc"]
            else:
                cresc, nivel, nota = False, False, ""
            if cresc or nivel:
                afet.append(row["formation_date"])
                longas.append(dict(company_id=e["cid"], formation_date=row["formation_date"], reference_date=ref,
                                   evento_id=e["evento"], evento_societario=e["rot"], data_evento_economico=d,
                                   data_conhecimento_evento=pd.Timestamp(e["conhec"]),
                                   quebra_comparabilidade_crescimento=cresc, quebra_comparabilidade_nivel=nivel,
                                   nota_crescimento=(f"{e['evento']}: {nota}" if nota else ""), ticker=row.get("ticker"),
                                   included_main_v9=row.get("included_main"), origem=row.get("origem"), grupo=e["grupo"]))
        afet_v9 = p[p.formation_date.isin(afet) & (p.origem != "v11_projecao")]
        ultimo_pred = "; ".join(f"{t} {m13.fim_de_bloco(pregoes.loc[pregoes.ticker == t, 'date'], d)}"
                                for t in e["pred"] if (pregoes.ticker == t).any())
        primeiro_suc = "; ".join(f"{t} {m13.inicio_de_bloco(pregoes.loc[pregoes.ticker == t, 'date'], d)}"
                                 for t in e["suc"] if (pregoes.ticker == t).any())
        linhas_ev.append(dict(
            evento_id=e["evento"], evento_ref_planilha="", company_id=e["cid"],
            empresa=(p["name"].dropna().iloc[0] if (p["name"].dropna() != "").any() else nomes_v11.get(e["cid"], "")),
            papel=e["papel"], tipo=e["tipo"], tratamento_contabil=e["trat"], data_evento_economico=d.date().isoformat(),
            base_da_data=e["base"], data_referencia_b3="", ultimo_pregao_predecessor_planilha="", primeiro_pregao_sucessor_planilha="",
            quebra_contabil_planilha=None, ultimo_pregao_cotahist=ultimo_pred, primeiro_pregao_cotahist=primeiro_suc,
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
            fontes_sha256="; ".join(fontes[f]["sha256"][:16] for f in e["fontes"]),
            data_disponibilidade_fontes="; ".join(str(fontes[f].get("data_disponibilidade")) for f in e["fontes"]),
            observacao=e["obs"], _grupo=e["grupo"]))
    eventos = pd.DataFrame(linhas_ev)
    longa = pd.DataFrame(longas)
    for c in ["formation_date", "reference_date", "data_evento_economico", "data_conhecimento_evento"]:
        longa[c] = pd.to_datetime(longa[c])
    longa["chave"] = list(zip(longa.company_id, longa.formation_date.dt.strftime("%Y-%m-%d")))
    longa["sobrepoe_alerta_existente"] = longa.chave.isin(pares_exist)

    # ---------------- alertas novos: uma linha por company_id x formation_date (agregação do E13) ----------------
    def junta(s):
        return "; ".join(dict.fromkeys(str(x) for x in s if str(x)))
    nova = longa[~longa.sobrepoe_alerta_existente]
    alert = (nova.sort_values(["company_id", "formation_date", "data_evento_economico"])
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
    cols = ["company_id", "formation_date", "quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel",
            "evento_societario", "data_evento_economico", "reference_date", "evento_ids", "datas_eventos_economicos",
            "data_conhecimento_evento", "evento_conhecido_na_formacao", "nota_crescimento", "ticker", "included_main_v9", "origem"]
    alert = alert[cols]

    # ---------------- sobreposições com alertas existentes ----------------
    sob = longa[longa.sobrepoe_alerta_existente].copy()
    sob["formation_date_s"] = sob.formation_date.dt.strftime("%Y-%m-%d")
    sob = sob.merge(exist.rename(columns={"formation_date": "formation_date_s", "evento_ids": "evento_ids_existente",
                                          "evento_societario": "evento_societario_existente",
                                          "data_evento_economico": "data_evento_economico_existente",
                                          "quebra_comparabilidade_crescimento": "crescimento_existente",
                                          "quebra_comparabilidade_nivel": "nivel_existente"}),
                    on=["company_id", "formation_date_s"], how="left")
    sob["data_evento_mais_recente"] = [max(a.date().isoformat(), str(b)) for a, b in zip(sob.data_evento_economico, sob.data_evento_economico_existente)]
    sob = sob[["company_id", "formation_date_s", "evento_id", "evento_societario", "data_evento_economico",
               "quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel", "fonte_alerta", "evento_ids_existente",
               "evento_societario_existente", "data_evento_economico_existente", "crescimento_existente", "nivel_existente",
               "data_evento_mais_recente", "included_main_v9"]].rename(columns={"formation_date_s": "formation_date"})

    # ---------------- pendências: saltos da triagem sem curadoria ----------------
    tri = pd.read_csv(E13 / "triagem_saltos_ativo.csv", parse_dates=["ref_anterior", "reference_date"])
    tri = tri[~tri.coberto_por_evento_curado].copy()
    tri["painel"] = "v10g (triagem do E13, |Δln| >= 0,40)"
    vn = v[v.company_id.isin(novas)].sort_values(["company_id", "reference_date"]).copy()
    vn["ativo_anterior"] = vn.groupby("company_id")["assets"].shift()
    vn["ref_anterior"] = vn.groupby("company_id")["reference_date"].shift()
    vn = vn[(vn.assets > 0) & (vn.ativo_anterior > 0) & ((vn.reference_date - vn.ref_anterior).dt.days <= 100)]
    vn["dln"] = np.log(vn.assets.astype(float) / vn.ativo_anterior.astype(float))
    vn = vn[vn.dln.abs() >= 0.10]
    if FICTOR in JANELAS:   # Fictor só no regime Atom
        vn = vn[(vn.company_id != FICTOR) | ((vn.reference_date >= pd.Timestamp(JANELAS[FICTOR][0])) & (vn.ref_anterior <= pd.Timestamp(JANELAS[FICTOR][1])))]
    tn = pd.DataFrame(dict(company_id=vn.company_id, ref_anterior=vn.ref_anterior, reference_date=vn.reference_date,
                           ativo_anterior_mi=(vn.ativo_anterior.astype(float) / 1e6).round(1), ativo_mi=(vn.assets.astype(float) / 1e6).round(1),
                           dln=vn.dln.round(4), painel="companhias novas v11 (contas candidatas, conta 1 consolidada)"))
    ipe = carregar_ipe({int(c[-6:]) for c in set(tri.company_id) | set(tn.company_id)})
    def entradas(cid, r0, r1):
        x = ipe[(ipe.cod == int(cid[-6:])) & (ipe.entrega > r0) & (ipe.entrega <= r1 + pd.Timedelta(days=20))].sort_values("entrega")
        return " || ".join(f"{a[:2]} {b} {str(c)[:110]} [{p if isinstance(p, str) else n}]"
                           for a, b, c, p, n in zip(x.Categoria, x.Data_Entrega, x.Assunto.fillna(x.Tipo), x.Protocolo_Entrega, x.num))
    tn["ipe"] = [entradas(c, a, b) for c, a, b in zip(tn.company_id, tn.ref_anterior, tn.reference_date)]
    tn = tn[(tn.dln.abs() >= 0.40) | (tn.ipe != "")]
    tri["ipe"] = [entradas(c, a, b) for c, a, b in zip(tri.company_id, tri.ref_anterior, tri.reference_date)]
    sal = pd.concat([tri.drop(columns=["coberto_por_evento_curado", "linhas_incluidas_v9_da_companhia"]), tn], ignore_index=True)
    cob_ev = {(e["cid"], pd.Timestamp(e["data"])) for e in EV}
    cob_ver = {(x["company_id"], pd.Timestamp(x["data_evento_economico"])) for x in ver["alertas_corrigidos"] if x.get("acao") == "acrescentar"}
    cob_nao = {(n["company_id"], t.strip()) for n in NAO for t in n["trimestre_do_salto"].split(";")}
    alc, inc_l, situ = [], [], []
    for _, s in sal.iterrows():
        g = painel[painel.company_id == s.company_id]
        n_alc, incl = 0, []
        for _, row in g.iterrows():
            cr, nv, _ = m13.bandeiras(row.reference_date, m13.meses_crescimento(row), s.reference_date, {"trat": "aquisicao"}, None)
            if cr or nv:
                n_alc += 1
                if row.get("included_main") is True or row.get("included_main") == 1:
                    incl.append(row.formation_date.date().isoformat())
        alc.append(n_alc)
        inc_l.append("; ".join(incl))
        if any(c == s.company_id and s.ref_anterior < dd <= s.reference_date for c, dd in cob_ev):
            situ.append("curado no E13b (eventos_comparabilidade.csv)")
        elif any(c == s.company_id and s.ref_anterior < dd <= s.reference_date for c, dd in cob_ver):
            situ.append("coberto pela correção do verificador do E13 (alertas_corrigidos)")
        elif (s.company_id, s.reference_date.date().isoformat()) in cob_nao:
            situ.append("examinado sem alerta (nao_alertar.csv)")
        else:
            situ.append("pendente")
    # reversão no trimestre seguinte (artefato de escala ou de zero)
    va = (pl.scan_parquet(m13.V10G).filter(pl.col("company_id").is_in(sorted(set(tri.company_id))))
          .select(["company_id", "reference_date", "assets"]).collect().to_pandas())
    va["reference_date"] = pd.to_datetime(va["reference_date"])
    va = pd.concat([va, v[v.company_id.isin(novas)][["company_id", "reference_date", "assets"]]], ignore_index=True)
    va["assets"] = va["assets"].astype(float)
    va = va.dropna().sort_values(["company_id", "reference_date"]).drop_duplicates(["company_id", "reference_date"])
    prox = []
    for _, s_ in sal.iterrows():
        g = va[(va.company_id == s_.company_id) & (va.reference_date > s_.reference_date)]
        a1 = va[(va.company_id == s_.company_id) & (va.reference_date == s_.reference_date)]["assets"]
        if len(g) and len(a1) and a1.iloc[0] > 0 and g.assets.iloc[0] > 0 and (g.reference_date.iloc[0] - s_.reference_date).days <= 100:
            prox.append(float(np.log(g.assets.iloc[0] / a1.iloc[0])))
        else:
            prox.append(np.nan)
    sal["dln_trimestre_seguinte"] = np.round(prox, 4)
    sal["reverte_no_trimestre_seguinte"] = [bool(pd.notna(b) and np.sign(b) != np.sign(a) and abs(a + b) < 0.5 * abs(a))
                                            for a, b in zip(sal.dln, sal.dln_trimestre_seguinte)]
    sal["linhas_no_alcance"] = alc
    sal["formacoes_incluidas_v9_no_alcance"] = inc_l
    sal["n_incluidas_v9_no_alcance"] = [len(x.split("; ")) if x else 0 for x in inc_l]
    sal["situacao_e13b"] = situ
    nome = {**dict(zip(painel.company_id, painel.name)), **nomes_v11}
    sal.insert(1, "empresa", sal.company_id.map(nome))
    sal = sal.sort_values(["situacao_e13b", "n_incluidas_v9_no_alcance"], ascending=[True, False])

    # ---------------- gravação ----------------
    for df in (alert, longa):
        for c in df.columns:
            if pd.api.types.is_datetime64_any_dtype(df[c]):
                df[c] = df[c].dt.strftime("%Y-%m-%d")
    cols_ev = [c for c in pd.read_csv(E13 / "eventos_comparabilidade.csv", nrows=0).columns]
    cols_al = [c for c in pd.read_csv(E13 / "alertas_comparabilidade.csv", nrows=0).columns]
    assert list(alert.columns) == cols_al and set(cols_ev) <= set(eventos.columns)
    eventos[cols_ev].to_csv(PASTA / "eventos_comparabilidade.csv", index=False, encoding="utf-8")
    alert.to_csv(PASTA / "alertas_comparabilidade.csv", index=False, encoding="utf-8")
    longa.drop(columns=["chave"]).to_csv(PASTA / "alertas_por_evento.csv", index=False, encoding="utf-8")
    sob.to_csv(PASTA / "sobreposicoes.csv", index=False, encoding="utf-8")
    nao = pd.DataFrame(NAO)
    nao.insert(3, "empresa", nao.company_id.map(nome))
    nao.to_csv(PASTA / "nao_alertar.csv", index=False, encoding="utf-8")
    sal.to_csv(PASTA / "triagem_saltos_e13b.csv", index=False, encoding="utf-8", date_format="%Y-%m-%d")

    # ---------------- resultado.json ----------------
    itens = []
    for e, ev in zip(EV, linhas_ev):
        la = longa[(longa.evento_id == e["evento"]) & (longa.company_id == e["cid"])]
        novos = la[~la.sobrepoe_alerta_existente]
        if e["trat"] == "predecessora":
            decisao = "nao_alertar"
        else:
            decisao = "alertar" if len(novos) else ("nao_alertar" if not ev["quebra_contabil_material"] else "alertar (só linhas já alertadas)")
        achado = (f"{ev['tratamento_contabil']}; data econômica {ev['data_evento_economico']} ({e['base']}); "
                  f"{ev['criterio_materialidade']}; ativo {ev['ativo_pre_mi']} -> {ev['ativo_pos_mi']} mi; "
                  f"{len(la)} linhas atingidas ({len(novos)} novas, {int(la.sobrepoe_alerta_existente.sum())} já alertadas), "
                  f"{int(novos.included_main_v9.fillna(False).astype(bool).sum())} novas na base v9.")
        if e["obs"]:
            achado += " " + e["obs"]
        itens.append(dict(id=f"{e['evento']}|{e['cid']}", grupo=e["grupo"], empresa=ev["empresa"], company_id=e["cid"], evento=e["rot"],
                          decisao=decisao, achado=achado,
                          evidencias=[f"fontes/{f} (sha256 {fontes[f]['sha256'][:16]}, disponível em {fontes[f].get('data_disponibilidade')})" for f in e["fontes"]]))
    for n in NAO:
        itens.append(dict(id=n["id"], grupo=n["grupo"], empresa=nome.get(n["company_id"], ""), company_id=n["company_id"], evento=n["evento"],
                          decisao=n["decisao"], achado=n["motivo"], evidencias=[x for x in n["fontes"].split("; ") if x]))
    pend = sal[sal.situacao_e13b == "pendente"]
    resumo = dict(
        eventos_empresa=len(eventos), eventos_materiais=int(eventos.quebra_contabil_material.sum()),
        eventos_por_grupo={g: int((eventos._grupo == g).sum()) for g in (G1, G2, G3)},
        eventos_materiais_por_grupo={g: int(((eventos._grupo == g) & eventos.quebra_contabil_material).sum()) for g in (G1, G2, G3)},
        pares_evento_linha=len(longa), pares_sobre_alertas_existentes=int(longa.sobrepoe_alerta_existente.sum()),
        linhas_sobrepostas=int(sob[["company_id", "formation_date"]].drop_duplicates().shape[0]),
        alertas_novos=len(alert), alertas_novos_v11a=int((alert.origem != "v11_projecao").sum()),
        alertas_novos_v11a_incluidos_v9=int(alert[alert.origem != "v11_projecao"].included_main_v9.fillna(False).astype(bool).sum()),
        alertas_novos_projecao_v11=int((alert.origem == "v11_projecao").sum()),
        alertas_novos_por_grupo={g: int(nova[nova.grupo == g][["company_id", "formation_date"]].drop_duplicates().shape[0]) for g in (G1, G2, G3)},
        alertas_novos_incluidos_v9_por_grupo={g: int(nova[(nova.grupo == g) & nova.included_main_v9.fillna(False).astype(bool)]
                                                     [["company_id", "formation_date"]].drop_duplicates().shape[0]) for g in (G1, G2, G3)},
        crescimento=int(alert.quebra_comparabilidade_crescimento.sum()), nivel=int(alert.quebra_comparabilidade_nivel.sum()),
        evento_desconhecido_na_formacao=int((~alert.evento_conhecido_na_formacao).sum()),
        nao_alertar=int((nao.decisao == "nao_alertar").sum()), limitacoes=int((nao.decisao == "limitacao").sum()),
        saltos_pendentes=len(pend), saltos_pendentes_com_incluidas_v9=int((pend.n_incluidas_v9_no_alcance > 0).sum()),
        saltos_pendentes_sem_reversao_com_incluidas_v9=int(((pend.n_incluidas_v9_no_alcance > 0) & ~pend.reverte_no_trimestre_seguinte).sum()),
        incluidas_v9_distintas_em_pendencias=len({(c, x) for c, s in zip(pend.company_id, pend.formacoes_incluidas_v9_no_alcance)
                                                  for x in s.split("; ") if x}),
        incluidas_v9_distintas_em_pendencias_sem_reversao=len({(c, x) for c, s, r in zip(pend.company_id, pend.formacoes_incluidas_v9_no_alcance,
                                                                                          pend.reverte_no_trimestre_seguinte)
                                                               if not r for x in s.split("; ") if x}),
        companhias_novas_sem_projecao=sorted(set(novas) - set(proj.company_id)),
        projecao_v11_linhas=len(proj), projecao_companhias=int(proj.company_id.nunique()),
    )
    (PASTA / "resultado.json").write_text(json.dumps(dict(tema="E13b", resumo=resumo, itens=itens), ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(resumo, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
