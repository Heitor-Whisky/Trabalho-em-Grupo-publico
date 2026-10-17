"""Curadoria dos 56 saltos de ativo pendentes do E13b que alcançam linhas da base, sobre os dados da v12.

Executar da raiz (depois de reproduzir_saltos.py, extrair_contas_locais.py, indice_ipe.py e baixar_fontes.py):
    python data/audits/didatico_v12_20261017/comparabilidade/curadoria_saltos/montar_curadoria.py
Regras (as do E13/E13b, sem mudança):
- quebra_comparabilidade: evento societário documentado que muda o perímetro consolidado (aquisição, alienação ou perda de controle
  de controlada, cisão, incorporação da controladora), material pelo critério do E13 (contraparte >= 10% do ativo antes do evento ou,
  sem contraparte no painel, |Δln ativo| >= 0,10 no trimestre). Vira linha de alerta como no E13, com m13.bandeiras sobre a formação v12.
- crescimento_real_sem_quebra: variação sem mudança de perímetro (impairment, perdas e baixas em recuperação judicial, aumento de
  capital, capital de giro, mudança de norma ou de política contábil, venda de ativo). Não gera alerta (precedente do E13: Jereissati).
- sem_evidencia: causa não identificada nos documentos.
Saídas nesta pasta: curadoria_saltos.csv, alertas_curadoria_v12.csv (esquema de alertas_comparabilidade_v12.csv) e resultado.json.
"""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
E13 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E13_eventos_comparabilidade"
PAINEL_V12 = ROOT / "data/exports/v12_20261017/painel_fundamentos.parquet"
FORMACAO_V12 = ROOT / "data/audits/formacao_v12_20261017/resultado/painel_formacao.parquet"
OBS = ROOT / "data/exports/mestrado_didatico_v11_4_20261016/observacoes_auditadas.parquet"
ALERTAS_V12 = O.parent / "alertas_comparabilidade_v12.csv"
ALIAS = {23493: 27740}  # Dommo Energia (CVM 23493) = PRIO Forte (BR_CVM_027740), mesmo CNPJ
Q, S, N = "quebra_comparabilidade", "crescimento_real_sem_quebra", "sem_evidencia"
EV, VE, AC, MB, OU = "evento_societario", "variacao_economica", "aumento_capital", "mudanca_base_contabil", "outro"
DEM, NOT, IPE = "demonstrações (dados abertos)", "notas explicativas (pacote ENET)", "documento IPE"

# salto: (decisão, classe da causa, tipo, nível de evidência, fontes baixadas, nota)
D = {
    "S01": (S, VE, "baixa de ativos mantidos para venda; diluição da Porto Sudeste (não consolidada)", f"{IPE}; {DEM}", ["MMX_2015_FR_diluicao_porto_sudeste"],
            "Outros ativos circulantes (mantidos para venda) -123,6 mi; DMPL com transações de capital de -152,1 mi. FR de 18/11/2015: participação indireta na Porto Sudeste cai de 31% para 5%; a Porto Sudeste saiu do perímetro em 27/02/2014 (E13b). Sem mudança de perímetro no trimestre."),
    "S02": (S, VE, "perdas e redução de créditos no individual", f"{IPE}; {DEM}", ["OGPAR_2016_FR_pgn_eneva"],
            "Só o individual desde o 1T15. RLP -12,1 mi (impostos a recuperar) e prejuízo de 10,7 mi. O FR de 28/03/2016 trata da PGN detida pela OGX, já fora do perímetro."),
    "S03": (S, VE, "impairment de intangível e baixa de IR diferido", DEM, [],
            "DFC: impairment de intangível de 663,5 mi; IR/CS de -650,1 mi; prejuízo de 1.399,3 mi no trimestre. Sem aquisição ou alienação de controlada."),
    "S04": (S, VE, "capital de giro sazonal e captação de dívida", DEM, [],
            "Exercício de março a fevereiro: 1T20 = mar-mai/2020. Estoques +928,1, caixa +1.162,0, empréstimos +1.438 mi, fornecedores +658,9. DFC sem aquisição de controlada."),
    "S05": (S, OU, "baixa simultânea de ativo e passivo (permuta dos títulos MMXM11)", f"{NOT}; {DEM}", ["MMX_ITR_2015-03-31_v1_47486"],
            "RLP -1.719,3 e outras obrigações -1.720,4 mi, sem efeito no resultado. Notas do ITR 1T15: permuta dos títulos MMXM11 por cotas do FIP Porto Sudeste Royalties (09/01/2015); a MMX deixa de ter a responsabilidade primária pela remuneração."),
    "S06": (S, VE, "baixa do investimento na OGX (não consolidada)", DEM, [],
            "Investimentos -63,5 mi (OGX, fora do perímetro desde 3T14, salto S14) e equivalência de -19,6 mi. Do 1T15 em diante só há o individual (sem controladas a consolidar)."),
    "S07": (S, AC, "aumento de capital e empréstimo; incorporação lateral entre controladas", f"{IPE}; {DEM}", ["NEXPE_2022_FR_aumento_capital", "NEXPE_2022_CM_incorporacoes"],
            "Aumento de capital de 54,8 mi (FR de 27/01/2022) e empréstimo de 49,5 mi. O CM de 04/01/2022 é incorporação entre controladas já consolidadas (sem mudança de perímetro)."),
    "S08": (S, OU, "baixa simultânea de ativo e passivo (títulos MMXM11, segunda etapa)", f"{NOT}; {DEM}", ["MMX_ITR_2015-06-30_v1_50199"],
            "RLP -1.097,2 e outras obrigações -1.096,2 mi, mesmo mecanismo do S05 (notas do ITR 2T15)."),
    "S09": (S, VE, "reconhecimento de ativo regulatório (compatível com a RBSE)", DEM, [],
            "Lucro de 4.536,3 mi no trimestre, RLP +6.748,5 e tributos diferidos +2.819,4 mi; sem aquisição. A atribuição à RBSE (Portaria MME 120/2016) não foi conferida em documento baixado."),
    "S10": (S, VE, "perdas de equivalência (OGX)", DEM, [], "Equivalência de -71,8 mi no trimestre; RLP -43,7 mi. Só o individual."),
    "S11": (S, MB, "adoção do CPC 06 (R2)/IFRS 16 sem reapresentação", f"{NOT}; {DEM}", ["DMMO_ITR_2019-03-31_v1_83726"],
            "Direito de uso de 978,9 mi no RLP e arrendamentos a pagar de 992,7 mi (276,2 + 716,5) no ITR 1T19; notas: adoção em 01/01/2019. Documentos no código da Dommo (CVM 23493)."),
    "S12": (S, VE, "perdas em ativos mantidos para venda", DEM, [],
            "Outras despesas operacionais de -1.770,1 mi no trimestre; outros ativos circulantes (mantidos para venda) -1.740,6 mi. A perda de controle da Porto Sudeste (27/02/2014) já tem alerta do E13b."),
    "S13": (S, AC, "aumento de capital", DEM, [], "Aumento de capital de 217,0 mi (DMPL e DFC); caixa e aplicações +176 mi."),
    "S15": (S, VE, "impairment de ativos mantidos para venda", DEM, [],
            "Perda por não recuperabilidade de 284,4 mi. A venda de ativos à Yildirim é compra/venda de ativos, fora do escopo por decisão do pesquisador (E13)."),
    "S16": (S, VE, "impairment de intangível; compra de minoritário em controlada já consolidada", f"{IPE}; {DEM}", ["LPS_2015_FR_aquisicao_participacao_controlada"],
            "Intangível -331,4 e outras despesas de -333,8 mi. O FR de 01/10/2015 é a compra de 49% de minoritário (R$ 5,4 mi) de controlada já consolidada: sem mudança de perímetro."),
    "S17": (S, AC, "aumento de capital", DEM, [], "Aumento de capital de 154,2 mi (DFC); caixa e aplicações +135,6 mi."),
    "S18": (N, OU, "aumento de investimentos sem causa documentada", DEM, [],
            "Investimentos +897,1 mi, lucro de 455,8 mi no trimestre e tributos diferidos de 305 mi; DFC sem aquisição e nenhuma entrada no IPE além de reuniões (APR). Sem sinal de mudança de perímetro, mas a causa não foi documentada."),
    "S19": (S, VE, "impairment e baixa de poço seco", DEM, [], "Provisão de impairment de 1.685,5 e baixa de poço seco de 591,2 mi."),
    "S20": (S, VE, "impairment e baixa de poço seco", DEM, [], "Provisão de impairment de 486,9 e baixa de poço seco de 541,8 mi."),
    "S21": (S, AC, "aumento de capital (follow-on)", DEM, [], "Aumento de capital de 4.300 mi (DMPL); aplicações +4.209,4 mi. Investimento em controlada de 407 mi na DFC (3% do ativo)."),
    "S22": (S, VE, "impairment em recuperação judicial", DEM, [], "Perda por não recuperabilidade de 815,0 mi; intangível -838,3 mi."),
    "S23": (S, VE, "perdas (estoques e crédito)", DEM, [], "Prejuízo de 934,1 mi; provisão para perdas em estoque de 505,4 e perdas de crédito de 213,2 mi."),
    "S24": (S, VE, "perdas em recuperação judicial", DEM, [], "Prejuízo de 2.040,5 mi no trimestre; contas a receber -1.624,0 mi."),
    "S25": (S, VE, "impairment", DEM, [], "Perda por não recuperabilidade de 14.249,1 mi. As UPIs InfraCo e Ativos Móveis (2T22) já têm alerta do E13b."),
    "S28": (S, VE, "impairment e baixa de poços", DEM, [],
            "Perdas por não recuperabilidade de 8.908,2 e baixa de poços de 1.840,5 mi. O investimento da E.ON e da Cambuhy na OGX Maranhão/PGN só se conclui em 19/02/2014 (FR, protocolo 411071), fora do trimestre."),
    "S29": (S, VE, "perdas de equivalência após a perda de controle da OGX", DEM, [], "Investimentos -75,1 mi; trimestre seguinte ao S14."),
    "S30": (S, VE, "reversão de provisões no encerramento da recuperação judicial", DEM, [], "Provisões -413,8 mi e lucro de 422,4 mi; RLP +45,2 mi. FR de 02/08/2017: encerramento da RJ."),
    "S31": (S, AC, "aumento de capital", DEM, [], "Aumento de capital por subscrição de 679,1 mi; aplicações +577,1 mi."),
    "S32": (S, AC, "aumento de capital (oferta)", DEM, [], "Aumento de capital de 616,9 mi; aplicações +606,8 mi. A Facitec só é adquirida depois do trimestre (FR de 05/04/2013)."),
    "S33": (S, MB, "adoção do CPC 06 (R2)/IFRS 16 sem reapresentação", f"{NOT}; {DEM}", ["OSXB_ITR_2019-03-31_v1_83231"],
            "Intangível +1.440,3 (contrato de concessão) e passivo 'direito de uso do Porto do Açu' de 1.408,3 mi; notas do ITR 1T19: abordagem simplificada, sem reapresentar o comparativo."),
    "S34": (S, MB, "remensuração do arrendamento do Porto do Açu", f"{NOT}; {DEM}", ["OSXB_DFP_2019-12-31_v1_92133"],
            "Intangível -957,0 e passivo do direito de uso do Porto do Açu de 1.408,3 para 397,7 mi; prejuízo de 568,6 mi no exercício."),
    "S35": (S, VE, "impairment e baixas em recuperação judicial", DEM, [], "Impairment de 57 mi no 4T (872,1 no ano), imobilizado -56,1, estoques -41,7 mi; prejuízo de 165 mi no trimestre."),
    "S36": (S, VE, "impairment e conversão de dívida", DEM, [], "Perda por não recuperabilidade de 649,2 mi no trimestre; perda na conversão da dívida em patrimônio de 1.590,9 mi."),
    "S37": (S, VE, "impairment e provisão para perda em investimentos", DEM, [],
            "Impairment de 403,5 e provisão para perda em investimentos de 223,3 mi. Incorporação de ações da OGPar (DMPL): a entidade que reporta continua a Dommo, que só absorve os acionistas e o ativo da OGPar (57 mi, 5%); ao contrário da IMC (S56), não há troca da entidade que reporta."),
    "S38": (S, VE, "baixa/impairment de imobilizado", DEM, [], "Imobilizado -843,6 mi; linhas de impairment e outras despesas de 1.785,3 e -1.658,1 mi no ano."),
    "S39": (S, VE, "baixa de dívida e venda de ativo em recuperação judicial", DEM, [],
            "Tributos a recuperar -54,5 mi; baixa de dívida de capital de giro de 83,1 mi; alienação da UPI loja Shopping Ibirapuera (ativo)."),
    "S41": (S, VE, "perdas em ativos mantidos para venda", DEM, [], "Outras despesas de -501,8 mi; outros ativos circulantes (mantidos para venda) -512,5 mi."),
    "S42": (S, VE, "impairment", DEM, [], "Ajuste de recuperação de ativos de 77,2 mi; intangível -74,7 mi."),
    "S44": (S, MB, "baixa integral do IR diferido com reapresentação", f"{NOT}; {DEM}", ["IGBR_DFP_2014-12-31_v2_52126"],
            "RLP -536,7 mi; notas da DFP 2014 v2: baixa integral do ativo fiscal diferido, apurada retrospectivamente (saldos de 31/12/2013 e 01/01/2013 reapresentados). O ITR 3T14 do painel está na base antiga."),
    "S45": (S, OU, "venda de ativo (participação de 37,8% no Inhaúma FII)", f"{IPE}; {DEM}", ["INEPAR_2025_FR_inhauma_fii", "INEPAR_2025_FR_upi_iom_iog", "INEPAR_2025_FR_prazo_upi"],
            "Intangível -379,8 mi ('baixas de intangíveis' na DFC). FR de 22/04/2025: a controlada CBD vendeu 37,8% do Inhaúma FII por R$ 359,7 mi em 17/04/2025. A venda da UPI IPM IOG não se concluiu (FR de 09/06/2025). Venda de ativo, fora do escopo de evento (E13)."),
    "S46": (S, VE, "perdas", DEM, [], "Prejuízo de 33 mi no 4T14; estoques -13,6 mi."),
    "S47": (S, MB, "valor justo de propriedades para investimento com reapresentação (CPC 23)", f"{NOT}; {DEM}", ["GSHP_DFP_2014-12-31_v1_45609"],
            "Investimentos +1.349,9 mi; o comparativo de 31/12/2013 passa de 2.236,2 para 3.687,5 mi na DFP 2014 (reapresentado, CPC 23)."),
    "S48": (S, VE, "perdas no investimento", DEM, [], "Investimentos -970,4 mi; prejuízo de 1.591,3 mi no exercício. FRs de decisões judiciais (nov-dez/2024)."),
    "S49": (S, AC, "aumento de capital (follow-on)", f"{IPE}; {DEM}", ["MELIUZ_2021_FR_alter"],
            "Integralização de capital de 427,5 mi (follow-on de jul/2021). Alter: R$ 25,9 mi (6% do ativo), abaixo de 10%. A Picodi já estava no 2T21 (intangível de 173,9 mi)."),
    "S50": (S, MB, "consolidação proporcional trocada pela holding, comparativo reapresentado", f"{NOT}; {DEM}", ["BRAP_ITR_2011-06-30_v1_10951"],
            "Imobilizado -7.663,3 e intangível -1.501,4; investimentos +5.818,4 mi. O comparativo de 31/12/2010 passa de 14.281,3 para 8.518,7 mi no ITR 2T11 (notas: 'Consolidado Holding' e 'Consolidado Proporcional')."),
    "S51": (S, VE, "efeitos do plano de recuperação judicial", DEM, [], "Estoques -334,6 mi, passivo circulante -2.742 mi, aumento de capital de 439,2 mi e lucro de 1.119,4 mi no ano."),
    "S52": (S, VE, "perdas e ajustes (fraude contábil)", DEM, [], "Prejuízo de 12.911,5 mi; intangível -8.156 mi. Nenhuma linha da base v11.4 no alcance."),
    "S55": (S, AC, "aumento de capital (IPO)", DEM, [], "Aporte de capital de 343,1 mi (IPO); Direção Pro: intangível +36,4 mi (9,7% do ativo) e pagamento de 16,2 mi, abaixo de 10%."),
}
# saltos com quebra: evento, tratamento, data econômica, conhecimento, contraparte no painel, rótulo, tipo, fontes, nota
QB = {
    "S14": dict(evento="CUR01", trat="desinvestimento", data="2014-09-30", conhec="2014-10-16", contra="BR_CVM_027740",
                rot="OGPar: perda de controle da OGX Petróleo e Gás na capitalização de créditos (30/09/2014)",
                tipo="perda de controle de controlada (desconsolidação)",
                fontes=["OGPAR_2014_FR_capitalizacao_creditos", "OGPAR_2014_FR_resultados_3T14", "OGPAR_2014_CM_leilao_PGN"],
                nota="FR de 14/11/2014: as condições da capitalização dos créditos se cumpriram até 30/09/2014; FR de 16/10/2014: os credores passam a 71,43% da OGX. ITR 3T14: desconsolidação do imobilizado (4.840) e dos financiamentos (10.563 mi) por perda de controle. Contraparte = OGX P&G (BR_CVM_027740, documentos no CVM 23493); o ativo de 30/06/2014 dela no painel (12.555 mi) é anômalo, entre 4.292 e 4.979."),
    "S26": dict(evento="CUR02", trat="aquisicao", data="2021-12-14", conhec="2021-12-14", contra="",
                rot="Azevedo & Travassos: aquisição da UPI Heftos (14/12/2021)", tipo="aquisição de controlada",
                fontes=["AZEV_2021_FR_reorganizacao", "AZEV_2021_FR_heftos_proposta", "AZEV_2021_CM_heftos_homologacao"],
                nota="FR de 14/12/2021: aquisição concluída nesta data, A&T única acionista da Heftos; preço de R$ 100 mi (59% do ativo de 30/09/2021). ITR: intangível +199,5 e imobilizado +60,3 mi."),
    "S27": dict(evento="CUR03", trat="desinvestimento", data="2023-09-18", conhec="2023-09-18", contra="",
                rot="Embpar: redução de capital com entrega das ações da Cotrasa Participações (18/09/2023)", tipo="distribuição de controlada aos acionistas (desinvestimento)",
                fontes=["EMBPAR_2023_FR_20230918", "EMBPAR_ITR_2023-09-30_v1_132696"],
                nota="RCA de 18/09/2023 aprova a redução de capital de R$ 11,3 mi com entrega das ações da Cotrasa Participações (holding da Cotrasa Veículos). O ITR 3T23 já registra a redução de capital (DMPL) e o resultado de operação descontinuada; a AGE é de 18/10/2023, com eficácia 60 dias depois. A data econômica segue o registro contábil do ITR."),
    "S40": dict(evento="CUR04", trat="desinvestimento", data="2025-09-23", conhec="2025-09-23", contra="",
                rot="Azevedo & Travassos: alienação da MKS Soluções Integradas (23/09/2025)", tipo="alienação de controlada",
                fontes=["AZEV_ITR_2025-09-30_v1_153356", "AZEV_2025_FR_mou_jive", "AZEV_2025_FR_mudanca_controle"],
                nota="Notas do ITR 3T25: perdas de 633 mi ligadas à MKS 'que culminou na alienação desse investimento em 23/09/2025'; baixa de intangível da MKS de 190,5 e perda na alienação de 139,2 mi. FR de 23/09/2025 (MoU Jive): alienação da MKS ao Fundo Camaçari. As duas linhas da base já têm alerta do E13b (MKS e Congem, 20/02/2025)."),
    "S43": dict(evento="CUR05", trat="aquisicao", data="2021-06-01", conhec="2021-06-01", contra="",
                rot="Ambipar: aquisições do 2T21 (Centro Oeste 01/06, Disal 28/06, EMS 29/06/2021 e outras)", tipo="aquisições de controladas",
                fontes=["AMBP_2021_FR_centro_oeste", "AMBP_2021_FR_disal", "AMBP_2021_FR_ems"],
                nota="Vários fechamentos no trimestre tratados como um evento, com a data do primeiro (convenção do E13b). DFC: caixa pago em aquisições de 900 mi; intangível +691,6 e imobilizado +411,5 mi. Disal: receita de R$ 503 mi em 12 meses."),
    "S53": dict(evento="CUR06", trat="desinvestimento", data="2024-10-02", conhec="2024-10-02", contra="",
                rot="Nexpe: cisão parcial da Credimorar para a NewCo CDMR e venda da UPI (AGE de 02/10/2024)", tipo="cisão parcial e alienação de controlada",
                fontes=["NEXPE_2024_CM_cisao_parcial", "NEXPE_2025_CM_homologacao_upis"],
                nota="AGE de 02/10/2024: cisão parcial com a Credimorar e dívidas transferidas à NewCo CDMR, e alienação da NewCo ao Promontoria. No 4T24 os ativos saem do balanço e ficam 137 mi de passivos de operação descontinuada; a homologação da venda é de 19/02/2025 e o efeito no PL aparece no 1T25. Data econômica pela cisão, que move o perímetro no 4T24."),
    "S54": dict(evento="CUR07", trat="aquisicao", data="2012-02-10", conhec="2012-02-10", contra="",
                rot="Brasil Pharma: aquisições da Sant'ana (10/02/2012) e da Big Benn (29/03/2012)", tipo="aquisições de controladas",
                fontes=["BPHA_2012_FR_reorganizacao_fev", "BPHA_2012_FR_reorganizacao_mar29", "BPHA_2012_FR_big_ben", "BPHA_2012_FR_reorganizacao_mar14"],
                nota="FR de 10/02/2012: 70% da Sant'ana pagos nesta data (R$ 347 mi); FR de 29/03/2012: aquisição da rede Big Benn finalizada. Intangível +1.005,2 mi no 1T12."),
    "S56": dict(evento="CUR08", trat="incorporacao_da_controladora", data="2014-12-01", conhec="2014-11-13", contra="BR_CVM_022438",
                rot="IMC: incorporação da IMC Holdings (CVM 22438) pela controlada IMC Alimentação (01/12/2014)", tipo="incorporação da controladora",
                fontes=["IMCH_2014_FR_incorporacao", "IMCH_2014_AGE_incorporacao"],
                nota="FR de 13/11/2014 e AGE de 01/12/2014: incorporação da IMC Holdings pela controlada (cadastro CVM: registro 22438 cancelado em 01/12/2014 por elisão). DMPL da DFP 2014: aumento de capital por incorporação de 769,3 mi; comparativo de 2013 não reapresentado (394,4 mi). Contraparte no painel: BR_CVM_022438 (1.865,8 mi em 30/09/2014)."),
}
ROT = {"desinvestimento": "reorganizacao_sem_reapresentacao"}


def m13():
    spec = importlib.util.spec_from_file_location("m13", E13 / "montar_eventos.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def evid_fontes(nomes, fontes):
    out = []
    for n in nomes:
        f = next(x for x in fontes if Path(x["arquivo"]).stem == n)
        prot = f["descricao"].split("protocolo ")[1].split(" |")[0] if "protocolo " in f["descricao"] else f["url"].rsplit("=", 1)[-1]
        out.append(f"{f['arquivo']} (protocolo/documento {prot}; sha256 {f['sha256']})")
    return out


def main():
    m = m13()
    s = pd.read_csv(O / "saltos_v12.csv")
    L = pd.read_csv(O / "linhas_alcance_v12.csv")
    fontes = json.loads((O / "fontes.json").read_text(encoding="utf-8"))
    zips = {z["arquivo"]: z for z in json.loads((O / "zips_locais.json").read_text(encoding="utf-8"))}
    docs = pd.read_parquet(O / "documentos_locais.parquet")
    assert set(D) | set(QB) == set(s.salto_id) and not set(D) & set(QB)

    # contas do painel v12 no formato do E13 (ativo e receita acumulada no mesmo documento)
    ids = sorted(set(s.company_id) | {e["contra"] for e in QB.values() if e["contra"]})
    v = (pl.scan_parquet(PAINEL_V12).filter(pl.col("company_id").is_in(ids))
         .select(["company_id", "reference_date", "assets", "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year"]).collect().to_pandas())
    v["reference_date"] = pd.to_datetime(v.reference_date)
    v["origem_contabil"] = "painel v12"
    v = v.sort_values(["company_id", "reference_date"]).reset_index(drop=True)
    f = (pl.scan_parquet(FORMACAO_V12).filter(pl.col("company_id").is_in(ids)).select(["company_id", "formation_date", "reference_date"])
         .collect().to_pandas())
    f["formation_date"] = pd.to_datetime(f.formation_date)
    f["reference_date"] = pd.to_datetime(f.reference_date)
    o = pl.scan_parquet(OBS).filter(pl.col("company_id").is_in(ids)).select(["company_id", "formation_date", "revenue_growth_months"]).collect().to_pandas()
    o["formation_date"] = pd.to_datetime(o.formation_date)
    f = f.merge(o, on=["company_id", "formation_date"], how="left")
    base = set(zip(L[L.na_base_v11_4].company_id, L[L.na_base_v11_4].formation_date))
    al = pd.read_csv(ALERTAS_V12, dtype=str)
    al_k = set(zip(al.company_id, al.formation_date))

    # alertas dos saltos com quebra
    linhas, carac = [], {}
    for sid, e in QB.items():
        cid = s.loc[s.salto_id == sid, "company_id"].iloc[0]
        ev = dict(cid=cid, data=e["data"], contra=e["contra"], trat=ROT.get(e["trat"], e["trat"]))
        r = m.caracterizar(ev, v)
        comp = r["comparativo_receita_pos_sobre_original"]
        if e["trat"] == "desinvestimento" and pd.notna(comp) and abs(comp - 1) > 0.02:
            ev["trat"] = "reorganizacao_com_predecessora"  # IFRS 5: comparativo da receita reapresentado sem o negócio vendido (precedente Oi/GPA do E13b)
        assert r["quebra_contabil_material"], (sid, r)
        carac[sid] = dict(trat_aplicado=ev["trat"], criterio_materialidade=r["criterio_materialidade"],
                          comparativo_receita_pos_sobre_original=None if pd.isna(comp) else round(float(comp), 4))
        d, k = pd.Timestamp(e["data"]), pd.Timestamp(e["conhec"])
        for row in f[f.company_id == cid].itertuples():
            cr, nv, nota = m.bandeiras(row.reference_date, m.meses_crescimento(pd.Series(row._asdict())), d, ev, v)
            if nota and e["trat"] == "desinvestimento":
                nota = "crescimento comparável: receita comparativa reapresentada sem o negócio desconsolidado (operação descontinuada, CPC 31)"
            if cr or nv:
                fd = row.formation_date.date().isoformat()
                linhas.append(dict(company_id=cid, formation_date=fd, quebra_comparabilidade_crescimento=cr, quebra_comparabilidade_nivel=nv,
                                   evento_conhecido_na_formacao=k <= row.formation_date, data_evento_economico=e["data"], evento_societario=e["rot"],
                                   evento_ids=e["evento"], datas_eventos_economicos=e["data"], data_conhecimento_evento=e["conhec"],
                                   nota_crescimento=f"{e['evento']}: {nota}" if nota else "", origem="curadoria_v12",
                                   _salto=sid, _base=(cid, fd) in base, _v12=(cid, fd) in al_k))
    A = pd.DataFrame(linhas)
    cols = list(pd.read_csv(ALERTAS_V12, nrows=0).columns)
    assert not A.duplicated(["company_id", "formation_date"]).any()
    keys = set(zip(f.company_id, f.formation_date.dt.date.astype(str)))
    assert all(k in keys for k in zip(A.company_id, A.formation_date))
    out = pl.from_pandas(A[cols]).with_columns([pl.col(c).cast(pl.String).str.to_lowercase() for c in
                                               ["quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel", "evento_conhecido_na_formacao"]])
    out.sort(["company_id", "formation_date"]).write_csv(O / "alertas_curadoria_v12.csv")
    assert list(pl.read_csv(O / "alertas_curadoria_v12.csv", n_rows=0).columns) == cols

    # tabela da curadoria
    rows = []
    for r in s.itertuples():
        cod = int(r.company_id[-6:])
        dd = docs[(docs.cod_painel == cod) & (docs.DT_REFER == r.reference_date)].sort_values("VERSAO", key=lambda x: x.astype(int)).iloc[-1]
        z = zips[dd.zip]
        local = f"{z['caminho']} (sha256 {z['sha256']}; CD_CVM {int(dd.CD_CVM)}, DT_REFER {dd.DT_REFER}, VERSAO {dd.VERSAO}, ID_DOC {dd.ID_DOC})"
        g = L[L.salto_id == r.salto_id]
        if r.salto_id in QB:
            e = QB[r.salto_id]
            dec, classe, tipo, nivel, fn, nota = Q, EV, e["tipo"], IPE + ("; " + NOT if any("_ITR_" in x for x in e["fontes"]) else "") + "; " + DEM, e["fontes"], e["nota"]
            a = A[A._salto == r.salto_id]
            afet, afet_base = "; ".join(a.formation_date), "; ".join(a[a._base].formation_date)
            ev_id, trat, data_ev = e["evento"], carac[r.salto_id]["trat_aplicado"], e["data"]
            nota = f"{nota} Materialidade: {carac[r.salto_id]['criterio_materialidade']}."
        else:
            dec, classe, tipo, nivel, fn, nota = D[r.salto_id]
            afet, afet_base = "; ".join(g.formation_date), "; ".join(g[g.na_base_v11_4].formation_date)
            ev_id, trat, data_ev = "", "", ""
        rows.append(dict(salto_id=r.salto_id, company_id=r.company_id, empresa=r.empresa, ref_anterior=r.ref_anterior, reference_date=r.reference_date,
                         assets_prior_mi=r.ativo_anterior_mi_v12, assets_mi=r.ativo_mi_v12, ratio=r.razao_v12, dln=r.dln_v12,
                         decisao=dec, classe_causa=classe, tipo_evento=tipo, nivel_evidencia=nivel,
                         evento_id=ev_id, tratamento=trat, data_evento_economico=data_ev,
                         formacoes_afetadas_v12=afet, n_formacoes_afetadas_v12=len(afet.split("; ")) if afet else 0,
                         formacoes_base_v11_4=afet_base, n_linhas_base_v11_4=len(afet_base.split("; ")) if afet_base else 0,
                         n_linhas_base_v11_4_no_alcance_do_salto=int(g.na_base_v11_4.sum()), n_incluidas_v9_e13b=r.n_incluidas_v9,
                         evidencia_documentos=" | ".join(evid_fontes(fn, fontes) + [local]), nota=nota))
    C = pd.DataFrame(rows)
    C.to_csv(O / "curadoria_saltos.csv", index=False, encoding="utf-8")

    # resultado
    Lb = L[L.na_base_v11_4]
    dec_salto = dict(zip(C.salto_id, C.decisao))
    Lb = Lb.assign(decisao=Lb.salto_id.map(dec_salto))
    base_por_dec = {k: int(Lb[Lb.decisao == k][["company_id", "formation_date"]].drop_duplicates().shape[0]) for k in (Q, S, N)}
    sobre = A[A._v12]
    ordem = {Q: 0, N: 1, S: 2}  # uma linha alcançada por mais de um salto fica com a decisão mais forte
    pr = Lb.assign(_o=Lb.decisao.map(ordem)).sort_values("_o").drop_duplicates(["company_id", "formation_date"])
    prec = {k: int((pr.decisao == k).sum()) for k in (Q, N, S)}
    prec["linhas_base_v11_4_com_alerta_v12_existente"] = int(pr.alerta_v12_existente.sum())
    res = dict(
        origem=dict(fonte="E13b triagem_saltos_e13b.csv: situacao pendente, painel v10g |Δln| >= 0,40", pendentes_v10g=245,
                    sem_reversao_com_incluidas_v9=56, incluidas_v9_distintas=181,
                    reproduzido_em="reproduzir_saltos.py (asserts 245/56/181)"),
        dados_v12=dict(painel=str(PAINEL_V12.relative_to(ROOT)).replace("\\", "/"), formacao=str(FORMACAO_V12.relative_to(ROOT)).replace("\\", "/"),
                       base="data/exports/mestrado_didatico_v11_4_20261016/base_principal.parquet (v11.4; a base v12 ainda não existe)",
                       ativos_v12_iguais_aos_v10g=bool((C.assets_prior_mi.round(1).values == s.ativo_anterior_mi_v10g.round(1).values).all()
                                                       and (C.assets_mi.round(1).values == s.ativo_mi_v10g.round(1).values).all()),
                       linhas_alcance_formacao_v12=int(len(L)), linhas_base_v11_4_distintas=int(Lb[["company_id", "formation_date"]].drop_duplicates().shape[0])),
        saltos_por_decisao={k: int(n) for k, n in C.decisao.value_counts().items()},
        saltos_por_classe_causa={f"{a} / {b}": int(n) for (a, b), n in C.groupby(["decisao", "classe_causa"]).size().items()},
        linhas_base_v11_4_por_decisao_do_salto=base_por_dec,
        linhas_base_v11_4_distintas_por_decisao_com_precedencia=prec,
        alertas=dict(arquivo="alertas_curadoria_v12.csv", linhas=int(len(A)), crescimento=int(A.quebra_comparabilidade_crescimento.sum()),
                     nivel=int(A.quebra_comparabilidade_nivel.sum()), linhas_na_base_v11_4=int(A._base.sum()),
                     evento_conhecido_na_formacao_falso=int((~A.evento_conhecido_na_formacao).sum()),
                     por_evento={k: int(x) for k, x in A.groupby("evento_ids").size().items()},
                     sobrepostas_a_alertas_comparabilidade_v12=[f"{a} {b}" for a, b in zip(sobre.company_id, sobre.formation_date)],
                     esquema_igual_a_alertas_comparabilidade_v12=True, chaves_no_painel_formacao_v12=True),
        tratamento_por_evento=carac,
        mudanca_base_contabil_linhas_base=[f"{a} {b}" for a, b in Lb[Lb.salto_id.isin(C[C.classe_causa == MB].salto_id)][["company_id", "formation_date"]]
                                           .drop_duplicates().itertuples(index=False)],
        fontes_baixadas=len(fontes),
        meses_de_crescimento="revenue_growth_months de data/exports/mestrado_didatico_v11_4_20261016/observacoes_auditadas.parquet; fora da v11.4, o mês da referência (m13.meses_crescimento)",
        nota_contagens="Para os saltos com quebra, formacoes_base_v11_4 é o alcance do alerta com a data econômica real (21 linhas na base); n_linhas_base_v11_4_no_alcance_do_salto usa a data de referência do salto (22). A diferença é OGPar 2015-12-31: referência e ativo de 12 meses antes já são posteriores à desconsolidação.",
    )
    (O / "resultado.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("saltos_por_decisao", "linhas_base_v11_4_por_decisao_do_salto", "alertas", "tratamento_por_evento")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
