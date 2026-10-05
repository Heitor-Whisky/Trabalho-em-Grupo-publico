"""Monta verificacao.json do E17a a partir do recálculo independente (bloco.csv) e das conferências documentais da sessão."""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
SP = Path(sys.argv[1])
TEMA = ROOT / "data/audits/revisao_v11_1_20261004/evidencias/E17a_quebras_eventos_acoes"

b = pl.read_csv(SP / "bloco.csv")
dec = pl.read_csv(TEMA / "decisoes.csv", infer_schema_length=0)
cor = pl.read_csv(TEMA / "correcoes.csv", infer_schema_length=0)
cor_ret = {(r["company_id"], r["formation_date"]): float(r["return"]) for r in cor.iter_rows(named=True)}


def pp(x):
    return f"{x:+.3f}".replace(".", ",") + " pp"


def pc(x):
    return f"{100 * x:+.4f}".replace(".", ",") + "%"


# Valores do documento plugados no recálculo (proventos que a B3 registra em parcelas repetidas)
doc_plug = {
    ("BR_CVM_002453", "2020-06-30"): ("(10,70 × 1,04113103206 + 0,2497483385 + 0,07904259285 × 1,04113103206) / 11,87 − 1",
                                      (10.70 * 1.04113103206 + 0.2497483385 + 0.07904259285 * 1.04113103206) / 11.87 - 1,
                                      "JCP de 22/09/2020 (ex 28/09) = R$ 0,07904259285 por ação pelo aviso 861099 (ratificação na AGOE de 30/04/2021); "
                                      "a B3 bruta traz duas linhas de R$ 0,03952129643 e a série do coletor conta uma só; o Yahoo aplica R$ 0,079042"),
    ("BR_CVM_002453", "2021-03-31"): ("(14,58 × 1,11496899948 + 0,61169613494) / 15,56 − 1",
                                      (14.58 * 1.11496899948 + 0.61169613494) / 15.56 - 1,
                                      "aviso 861099: dividendo de 2020 de R$ 0,61169613494 por ação, data com 30/04/2021, ex 03/05/2021, em duas parcelas "
                                      "iguais; bonificação de 11,496899948% no mesmo ex, bonificadas sem direito ao dividendo; a B3 bruta traz duas linhas "
                                      "de R$ 0,305848067; o Yahoo aplica R$ 0,611693"),
    ("BR_CVM_021130", "2025-09-30"): ("(6,15 × 1,30007897757 + 0,55673851 + 0,4282343726 × 1,30007897757) / 7,37 − 1",
                                      (6.15 * 1.30007897757 + 0.55673851 + 0.4282343726 * 1.30007897757) / 7.37 - 1,
                                      "aviso 1444821: R$ 0,55673851 (ex 19/11/2025, parcela única); fato relevante 1456796: bonificação de 0,30007897757 "
                                      "(ex 15/12/2025, registrada pela B3); aviso 1459723: R$ 0,4282343726 por ação já bonificada, data-base 26/12/2025, "
                                      "ex 29/12/2025, em 3 parcelas; a B3 bruta traz 3 linhas (0,1427447909, 0,1427447909 e 0,1427447908; soma 0,4282343726), e a série do coletor junta as duas iguais; o Yahoo aplica R$ 0,428234"),
}

# Concordantes da amostra documental (texto próprio por PyMuPDF; sha256 dos 208 arquivos conferido com fontes.json)
amostra = {
    ("BR_CVM_007510", "2020-09-30"): "803445/804689: bonificação de 1 nova para cada 6 (16,666667462%), data com 28/10/2020, ex 29/10/2020. JCP de R$ 1,00 (B3, data com 14/12/2020, depois do ex) = Yahoo (R$ 1,000002), por ação já bonificada. A diferença vem só da convenção de caixa.",
    ("BR_CVM_021490", "2023-03-31"): "1086802: bonificação de 4 por 100, ex 18/04/2023; 'as ações ... a serem emitidas não farão jus aos dividendos declarados na AGOE de 17 de abril de 2023' -> R$ 0,48 por ação antiga (B3); o Yahoo aplica R$ 0,4992 = 0,48 × 1,04. Mesmo por ação nova a diferença ficaria em cerca de −0,68 pp.",
    ("BR_CVM_016632", "2020-06-30"): "GPCP3 792505: desdobramento de 1 para 5, a partir de 11/09/2020. Dividendo de R$ 0,30672 (data com 28/07/2020) igual na B3 e no Yahoo (0,306709).",
    ("BR_CVM_017973", "2014-06-30"): "KROT3 439281 (ata da AGE de 11/09/2014): desdobramento de 1:4 para os titulares no fechamento do dia, ex em 12/09/2014. Dividendos de 03/07/2014 (data com): B3 R$ 1,11721143727 + 0,34074948836, esta repetida em duas linhas; Yahoo R$ 1,7996. Diferença de −0,651 pp com a parcela única e de −0,097 pp com a repetida: concordante nas duas leituras.",
    ("BR_CVM_019739", "2013-03-31"): "370576/381626: bonificação de 1 nova para cada 20 (5%), posição de 30/04/2013, ex 02/05/2013. A diferença vem de barras do Yahoo (k da entrada/saída = 1,0566 contra 1,05; 0,63% em log), não do provento (B3 = Yahoo).",
    ("BR_CVM_002453", "2020-06-30"): "780554: bonificação de 4,113103206%, data com 31/07/2020, ex 03/08/2020; dividendo de 2019 de R$ 0,24974833850 no mesmo ex.",
    ("BR_CVM_002453", "2021-03-31"): "861099 (ver acima).",
    ("BR_CVM_021130", "2025-09-30"): "1444821, 1456796 e 1459723 (ver acima).",
    ("BR_CVM_021440", "2017-03-31"): "LLIS3 561618 (ata da AGOE de 28/04/2017): grupamento de '7 para 1', contra a proposta da diretoria (8:1); 562133: ajuste até 03/06/2017.",
    ("BR_CVM_022187", "2014-06-30"): "HRTP3 430563: grupamento aprovado à razão de 10 ações para 1, contra a proposta de 30 para 1.",
    ("BR_CVM_011312", "2022-12-31"): "1037448: grupamento de 10:1, ajuste até 06/01/2023 (ex 09/01/2023).",
    ("BR_CVM_012572", "2017-09-30"): "583436 (ata): 'proporção de 2,5 (dois inteiros e cinco décimos) ações existentes para 1', contra a ordem do dia de 2 para 1.",
    ("BR_CVM_020478", "2024-12-31"): "1341617: ajuste em múltiplos de 125 até 27/02/2025; ações grupadas a partir de 28/02/2025 (razão 0,008).",
    ("BR_CVM_005258", "2023-03-31"): "1089019: bonificação de 1 nova para cada 25 (4%), posição de 19/05/2023, ex 22/05/2023.",
    ("BR_CVM_014664", "2021-03-31"): "854240 (ata da AGOE de 15/04/2021): bonificação de 1 nova para cada ação (100%), ex 16/04/2021; 854463: dividendo complementar de R$ 0,038403561 por PN, sobre a posição já bonificada, ex 22/04/2021.",
    ("BR_CVM_022470", "2017-06-30"): "577854: desdobramento de 1 para 8, a partir de 05/09/2017.",
    ("BR_CVM_020060", "2015-03-31"): "471953: grupamento de 500:1, negociação grupada a partir de 18/06/2015 (razão 0,002).",
    ("BR_CVM_020770", "2016-03-31"): "513999: bonificação de 5,0575541722 novas por 100, data-base 29/04/2016, ex 02/05/2016 (o coletor usa 1,05057554172).",
}

corr_motivo = {
    ("BR_CVM_002453", "2022-03-31"): (
        "Confirmado. Documentos (texto próprio por PyMuPDF, sha256 conforme fontes.json):"
        " (1) aviso 973994: bonificação de 29,999999976% com ex em 02/05/2022 (508.008.620 ações novas); 'não terão direito aos dividendos' de 2021;"
        " dividendo de 2021 de R$ 0,59741792736 por ação, data com 29/04/2022, ex 02/05/2022, em duas parcelas iguais;"
        " (2) aviso 991033: 1ª parcela de R$ 0,29870896368, 'considera o total das ações antes da bonificação';"
        " (3) aviso 991062: JCP de R$ 0,160416299, com 24/06/2022, ex 27/06/2022 (após a bonificação: × 1,3)."
        " A B3 bruta traz cada provento em duas linhas de metade (0,298708964 e 0,080208150)."
        " Yahoo: fator de ações 1,30 confere; provento implícito em 02/05 = R$ 1,5533 por ação antiga (≈ 2 × 0,5974 × 1,3) e JCP R$ 0,160413."
        " Recálculo: pontas COTAHIST 20,71 (01/04/2022, 422.700 ações) e 15,16 (30/06/2022, 1.105.300 ações);"
        " (15,16 × 1,29999999976 + 0,59741792736 + 0,160416299 × 1,29999999976) / 20,71 − 1 = −0,9466% (Yahoo +4,6406%)."
        " Linha de correcoes.csv reproduzida (exit_adjusted 20,5139591124). Sem correção da v11 nesta janela (as da CMIG3 na v11 são 2012-09, 2013-03, 2013-09, 2014-03 e 2017-09)."
        " Evidência disponível em 15/06/2022 ≤ saída."),
    ("BR_CVM_004669", "2019-03-31"): (
        "Confirmado. Documentos GUAR3: fato relevante 685074 (desdobramento 1:8, posição de 30/04/2019, ex 02/05/2019);"
        " ata 685017: dividendo de R$ 20.663.760,00 = 'R$ 0,3312 por ação' na Data-Base de 30/04/2019, ex no mesmo 02/05;"
        " capital de 499.200.000 ações após o desdobramento, ou seja, 62,4 milhões antes (20.663.760 / 62,4 mi ≈ 0,3312)."
        " B3 bruta: R$ 0,3312 (duplicada apenas entre os códigos GUAR/RIAA, não em parcelas) e JCP de R$ 0,0326 em 28/06/2019."
        " Yahoo: fator de ações 8,000001; provento implícito em 02/05 = R$ 2,6496 = 8 × 0,3312; JCP R$ 0,0326."
        " Recálculo: pontas COTAHIST GUAR3 146,20 (01/04/2019, 32.300 ações) e 15,90 (01/07/2019, 763.800 ações);"
        " (15,90 × 8 + 0,3312 + 0,0326 × 8) / 146,20 − 1 = −12,5910% (Yahoo −11,1887%)."
        " Resíduo não documentado: o JCP de R$ 0,0326 (pós-desdobramento) não está em documento aberto, mas B3 e Yahoo concordam, e ele pesa ≤ 0,18 pp."
        " Sem correção da v11 nesta janela."),
    ("BR_CVM_017329", "2018-09-30"): (
        "Confirmado. Documentos: aviso 648580: dividendos intermediários de R$ 652.742.192,00 = R$ 1,0000000000 por ação, ex 13/11/2018;"
        " aviso 655049: bonificação de 1 para 4 (163.185.548 ações novas; 163.185.548 / 652.742.192 = 0,25), data-base 11/12/2018, ex 12/12/2018;"
        " JCP ajustado para R$ 0,4865626949 por ação já bonificada; aviso 657441: ex do JCP alterado para 27/12/2018."
        " B3 bruta: 1,00 e 0,4865626949."
        " Yahoo: provento implícito em 13/11 = R$ 1,9845 (contra R$ 1,00); fator 1,25 em 12/12 confere; JCP R$ 0,4828."
        " Recálculo: pontas COTAHIST 35,32 (01/10/2018, 358.200 ações) e 34,14 (02/01/2019, 1.297.200 ações);"
        " (34,14 × 1,25 + 1,00 + 0,4865626949 × 1,25) / 35,32 − 1 = +25,3771% (Yahoo +28,7900%)."
        " Sem correção da v11 nesta janela (a da EGIE3 na v11 é 2012-03). Evidência disponível em 18/12/2018 ≤ saída."),
    ("BR_CVM_018660", "2015-03-31"): (
        "Confirmado. Documentos: aviso 467227 e ata 467041 (AGO/E de 29/04/2015): bonificação à razão de 3,194510783%"
        " (30.739.955 ações novas; 0,03194510783 por ação), posição de 29/04/2015, ex 30/04/2015."
        " A AGO não declarou dividendo novo (o de 2014 foi pago em 04/09/2014), e a B3 não registra provento nem evento na janela."
        " Yahoo: o k da abertura (COTAHIST / Yahoo) fica em 1,02508 antes e depois do ex, ou seja, a bonificação não foi aplicada."
        " Só a barra de 30/04 vem escalada pela bonificação e é revertida em 04/05; isso não afeta a janela."
        " Decomposição em log: bonificação omitida ln(1,031945) = 3,15%; pontas ln(1,030429/1,021141) = 0,91%."
        " Nas pontas, o fechamento do Yahoo convertido é 20,84 contra 20,76 oficial (01/04) e 19,15 contra 19,25 (30/06)."
        " Isso é compatível com barras do Yahoo que incluem negócios fora do pregão regular: em 2015, nos 131 pregões com fechamento diferente, o volume do Yahoo é maior em 130 (menor em 1),"
        " e em 20 dias distintos a máxima ou a mínima ficam fora da faixa da B3; dos 115 pregões com fechamento igual, 101 têm também volume igual."
        " Pela convenção documental (fechamentos oficiais da COTAHIST, volume positivo: 1.464.400 e 1.457.700 ações), o valor é"
        " 19,25 × 1,03194510783 / 20,76 − 1 = −4,3114% (Yahoo −8,1094%). A alternativa de só restaurar a bonificação no Yahoo daria cerca de −5,17%,"
        " mas, aberta a via documental, as pontas são por definição os fechamentos oficiais, e a decisão fica mantida."
        " Sem correção da v11 nesta janela (as da CPFE3 na v11 são 2024-03 e 2025-03)."),
}

itens = []
for r in dec.iter_rows(named=True):
    key = (r["company_id"], r["formation_date"])
    row = b.filter((pl.col("company_id") == key[0]) & (pl.col("formation_date") == key[1])).row(0, named=True)
    base = {"id": f"{key[0]}|{key[1]}", "id_tema": r["id"], "ticker": r["ticker"], "decisao_coletor": r["decisao"]}
    if r["decisao"] == "remetida_E17c":
        itens.append(base | {"veredito": "confirmado", "decisao_final": "remetida_E17c", "valor_final": None, "rotulo_final": None,
                             "motivo": "Remessa conferida: a tarefa reserva IFCM3 2025-09-30 ao tema E17c (subscrições). Sem cálculo nem linha de correção aqui; o retorno do Yahoo (−70,75%) fica para o E17c."})
        continue
    ry = row["ret_yahoo"]
    rec = dict(retorno_yahoo=ry, retorno_documental_verificador=row["ret_doc"], diferenca_pp_verificador=row["dif_pp"],
               diferenca_pp_parcelas_repetidas=row["dif_rep_pp"], diferenca_pp_coletor=float(r["diferenca_pp"]),
               pontas=dict(ticker_cotahist=row["tk_entry"], entrada=row["entry"], P_entrada=row["P0"], qtd_entrada=row["q0"],
                           saida=row["exit"], P_saida=row["P1"], qtd_saida=row["q1"]),
               acoes_acumuladas=row["acoes_acum"], proventos_b3=row["proventos_b3"])
    if key in doc_plug:
        formula, val, nota = doc_plug[key]
        rec["retorno_documental_verificador"] = val
        rec["diferenca_pp_verificador"] = 100 * (val - ry)
        rec["formula_com_documento"] = formula
    if r["decisao"] == "documental":
        v = cor_ret[key]
        assert abs(v - row["ret_doc_rep" if key[0] == "BR_CVM_002453" else "ret_doc"]) < 1e-12, key
        itens.append(base | {"veredito": "confirmado", "decisao_final": "documental", "valor_final": {"return": v},
                             "rotulo_final": "corrigido_documental", "motivo": corr_motivo[key], "recalculo": rec,
                             "amostra_documental": True})
        continue
    d = rec["diferenca_pp_verificador"]
    assert abs(d) <= 1.0, (key, d)
    m = (f"Recálculo independente em bloco: pontas brutas da COTAHIST ({row['tk_entry']} {row['entry']} {row['P0']} e {row['exit']} {row['P1']},"
         f" volume positivo nas duas pontas), proporção do coletor e eventos e proventos das coletas brutas da B3."
         f" Retorno documental {pc(rec['retorno_documental_verificador'])}, Yahoo {pc(ry)}, diferença {pp(d)}"
         f" (coletor {pp(float(r['diferenca_pp']))}). ≤ 1 pp: concordante.")
    if key in doc_plug:
        m += f" Com o valor do documento: {doc_plug[key][2]}. Pela linha única da B3 a diferença seria {pp(row['dif_pp'])}."
    elif abs(row["dif_rep_pp"] - row["dif_pp"]) > 1e-6:
        m += f" Contando as linhas repetidas da B3 como parcelas: {pp(row['dif_rep_pp'])}, também ≤ 1 pp."
    if key in amostra:
        m += " Amostra documental: " + amostra[key]
    itens.append(base | {"veredito": "confirmado", "decisao_final": "manter", "valor_final": None, "rotulo_final": "concordante",
                         "motivo": m, "recalculo": rec, "amostra_documental": key in amostra})

assert len(itens) == 74 and len({i["id"] for i in itens}) == 74
out = {"tema": "E17a", "verificador": "independente", "data": "2026-10-04", "itens": itens}
(TEMA / "verificacao.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
from collections import Counter
print(Counter((i["veredito"], i["decisao_final"]) for i in itens))
print("amostra documental de concordantes:", sum(1 for i in itens if i.get("amostra_documental") and i["decisao_final"] == "manter"))
dd = [abs(i["recalculo"]["diferenca_pp_verificador"]) for i in itens if i["decisao_final"] == "manter"]
print("faixas:", sum(x <= 0.1 for x in dd), sum(0.1 < x <= 0.5 for x in dd), sum(0.5 < x <= 1 for x in dd), max(dd))
