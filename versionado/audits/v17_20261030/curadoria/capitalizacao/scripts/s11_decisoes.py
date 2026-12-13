"""Builds decisoes.csv: one row per corrected formation, one row per case kept. Only writes in its own folder. Nothing here infers a quantity from
mktcap_serie_v2, which appears only as a final diagnostic. Traps (SystemExit): availability after the formation date; base row missing; Altona value
different from documental/11. Usage, from the repo root: python s11_decisoes.py <scratch with composicao.parquet>"""
import csv
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import polars as pl

SP = sys.argv[1]
D = Path("data/audits/v17_20261030/curadoria/capitalizacao")
CAP = "data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"
BASE = "data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet"
REG = {Path(r["arquivo"]).stem: r for r in json.loads((D / "fontes/fontes.json").read_text("utf8"))}
ZIPSHA = {}
E = "BR_CVM_"


def sha(seq):
    return REG[str(seq)]["sha256"]


def zsha(name):
    if name not in ZIPSHA:
        p = next(x for x in [Path("data/research/round3/raw") / name, Path("data/raw/cvm/itr") / name, Path("data/raw/cvm/dfp") / name] if x.exists())
        ZIPSHA[name] = hashlib.sha256(p.read_bytes()).hexdigest()
    return ZIPSHA[name]


c = pl.read_parquet(CAP).filter(pl.col("finalidade") == "mensal")
b = pl.read_parquet(BASE, columns=["company_id", "ticker", "cnpj_digits", "formation_date", "market_value", "bm", "complete_mercado"]).with_columns(
    pl.col("formation_date").cast(pl.Date).alias("fd")).with_columns(pl.col("fd").dt.strftime("%Y-%m").alias("ano_mes"))
j = b.join(c, on=["company_id", "ano_mes"], how="left", suffix="_c")
nums = ["QT_ACAO_ORDIN_CAP_INTEGR", "QT_ACAO_PREF_CAP_INTEGR", "QT_ACAO_ORDIN_TESOURO", "QT_ACAO_PREF_TESOURO"]
comp = pl.read_parquet(SP + "/composicao.parquet").with_columns(pl.col("CNPJ_CIA").str.replace_all(r"\D", "").alias("cn"),
                                                                 pl.col("DT_RECEB").str.to_date(strict=False).alias("receb"),
                                                                 *[pl.col(x).cast(pl.Float64) for x in nums])
COLS = ["company_id", "ticker", "formacao_de", "formacao_ate", "linhas_base", "me_atual", "me_proposto", "decisao", "regra", "evidencia", "sha256",
        "disponibilidade", "confianca"]
out, ext = [], []


def row(r, me_new, regra, ev, s, disp, conf):
    if date.fromisoformat(str(disp)) > r["d"]:
        raise SystemExit(f"disponibilidade {disp} depois de d {r['d']}: {r['ticker']} {r['ano_mes']}")
    fd = str(r["fd"])
    out.append(dict(company_id=r["company_id"], ticker=r["ticker"], formacao_de=fd, formacao_ate=fd, linhas_base=1, me_atual=r["market_value"], me_proposto=me_new,
                    decisao="corrigir", regra=regra, evidencia=ev, sha256=s, disponibilidade=str(disp), confianca=conf))
    ext.append(dict(ticker=r["ticker"], ano_mes=r["ano_mes"], me=r["market_value"], novo=me_new, ser=r["mktcap_serie_v2"], bm=r["bm"], merc=bool(r["complete_mercado"])))


def keep(cid, t, de, ate, n, dec, regra, ev, s="", disp="", conf="alta"):
    out.append(dict(company_id=cid, ticker=t, formacao_de=de, formacao_ate=ate, linhas_base=n, me_atual="", me_proposto="", decisao=dec, regra=regra, evidencia=ev,
                    sha256=s, disponibilidade=disp, confianca=conf))


def cnpj(t):
    return str(j.filter(pl.col("ticker") == t)["cnpj_digits"][0]).zfill(14)


# 1. Schulz: every formation, quantity matched against a document
SCHULZ = [("25917", date(2013, 4, 4), 27266565, 36550360, "FRE 25917 v4, CapitalSocial.xml: ON 27.266.565, PN 36.550.360 (classe 21)"),
          ("51871", date(2015, 11, 13), 27266565, 36550360, "ITR 2015-09-30 (51871), composição: 27.266.565 ON e 36.550.360 PN, tesouraria 244.400 PN"),
          ("55660", date(2016, 5, 6), 27266565, 36550360, "FRE 55660 v5, CapitalSocial.xml: ON 27.266.565, PN 36.550.360 (classe 21)"),
          ("73638", date(2018, 5, 2), 27266565, 36550360, "FRE 73638 v3, CapitalSocial.xml: ON 27.266.565, PN 36.550.360 (classe 21)"),
          ("79120", date(2018, 11, 13), 27266565, 36550360, "ITR 2018-09-30 (79120), composição: 27.266.565 ON e 36.550.360 PN, tesouraria 5.400 ON e 275.194 PN"),
          ("ipe_age_20181204", date(2018, 12, 4), 38173191, 51170504, "Ata da AGE de 04/12/2018 (IPE 654359), entregue no mesmo dia: bonificação de 10.906.626 ON sobre 27.266.565, ex a partir de 05/12/2018, soma 38.173.191 ON; a PN vai a 51.170.504"),
          ("81565", date(2019, 3, 27), 38173191, 51170504, "DFP 2018 v2 (81565), composição: 38.173.191 ON e 51.170.504 PN, tesouraria 7.560 ON e 385.271 PN"),
          ("82129", date(2019, 4, 10), 38173191, 51170504, "FRE 82129 v3, CapitalSocial.xml: capital de 04/12/2018 com ON 38.173.191 e PN 51.170.504"),
          ("91218", date(2020, 2, 27), 38173191, 51170504, "DFP 2019 (91218), composição: 38.173.191 ON e 51.170.504 PN, tesouraria 7.560 ON e 249.671 PN"),
          ("94489", date(2020, 6, 30), 38173191, 51170504, "FRE 94489 v1, CapitalSocial.xml: capital de 04/12/2018 com ON 38.173.191 e PN 51.170.504"),
          ("113893", date(2022, 4, 22), 152692764, 204682016, "FRE 113893 v5, CapitalSocial.xml: capital de 13/04/2022 com ON 152.692.764 e PN 204.682.016 (classe 21, Preferencial Classe U)")]
sh = j.filter(pl.col("ticker") == "SHUL4").sort("fd")
cc = comp.filter(pl.col("cn") == cnpj("SHUL4")).sort("receb")
for r in sh.iter_rows(named=True):
    if r["market_value"] is None:
        keep(r["company_id"], "SHUL4", str(r["fd"]), str(r["fd"]), 1, "na", "transitorio_sem_evidencia_mantido",
             "ME já NA pela v12.3 (preço isolado de SHUL3, D15). Somar a PN não resolve o preço da ON; a decisão é de método (D15).")
        continue
    d, on, pn = r["d"], r["emitidas_ON"], r["emitidas_PN"]
    src = None
    k = cc.filter(pl.col("receb") <= d).tail(1)
    if k.height and k["QT_ACAO_ORDIN_CAP_INTEGR"][0] == on and k["QT_ACAO_PREF_CAP_INTEGR"][0] == pn:
        x = k.row(0, named=True)
        src = (f"{x['tipo']} {x['DT_REFER']} v{x['VERSAO']} ({x['ID_DOC']}), composição no CSV aberto da CVM ({x['zip']}): {int(on)} ON e {int(pn)} PN", zsha(x["zip"]), x["receb"])
    if src is None:
        for s, a, o, p, t in reversed(SCHULZ):
            if a <= d and o == on and p == pn:
                src = (t, sha(s), a)
                break
    if src is None:
        raise SystemExit(f"Schulz {r['ano_mes']}: quantidade sem documento conferido ({on}, {pn})")
    fora, p = r["classe_pn_fora_do_conjunto"], r["p_PN"]
    if p is None:
        raise SystemExit("Schulz sem p_PN")
    row(r, r["market_value"] + fora * p, "classe_pn_fora_da_soma",
        f"Soma a PN omitida: {fora:.0f} PN em circulação × p_PN {p}. {src[0]}. O FF3 só tem colunas PN e PNA a PND; o FRE registra a PN como código 21, "
        "'Preferencial Classe U', que cai em classe_pn_fora_do_conjunto.", src[1], src[2], "alta")

# 2. Altona: last document delivered before each formation
ALT = {date(2018, 12, 31): ("78571", "ITR 2018-09-30 v2"), date(2019, 3, 31): ("81737", "DFP 2018"), date(2019, 6, 30): ("83226", "ITR 2019-03-31"),
       date(2019, 9, 30): ("86242", "ITR 2019-06-30"), date(2019, 12, 31): ("89427", "ITR 2019-09-30"), date(2020, 3, 31): ("91985", "DFP 2019")}
for r in j.filter((pl.col("ticker") == "EALT4") & (pl.col("fd") >= date(2018, 12, 31)) & (pl.col("fd") <= date(2020, 3, 31))).sort("fd").iter_rows(named=True):
    seq, nm = ALT[r["fd"]]
    po, pp = r["p_ON"] or r["preco_mais_liquida"], r["p_PN"] or r["preco_mais_liquida"]
    new = 9750000 * po + 12750000 * pp
    if abs(new / (r["market_value"] / 11) - 1) > 1e-6:
        raise SystemExit(f"Altona {r['ano_mes']}: {new} diferente de ME/11")
    row(r, new, "quantidade_reconstruida_errada",
        f"{nm} (RAD {seq}), composição em milhares: 9.750 ON e 12.750 PN, tesouraria 0. A bonificação de 900% da B3 (último dia com 02/05/2018) leva os 975.000/1.275.000 "
        "do FRE 72422 a 9.750.000/12.750.000. O q_ON de 107.250.000 não está em documento: é reconstrução do FF3, ×110 sobre o FRE (n_eventos=1 e n_fluxos=1).",
        sha(seq), REG[seq]["data_disponibilidade"], "alta")


# 3. single formations
def one(t, fd, new, regra, ev, s, disp, conf):
    r = j.filter((pl.col("ticker") == t) & (pl.col("fd") == fd)).row(0, named=True)
    row(r, new(r), regra, ev, s, disp, conf)


one("GMAT3", date(2023, 9, 30), lambda r: 2209346079 * r["p_ON"], "campo_do_formulario_errado",
    "ITR 2023-06-30 (129896), nota 20a: capital 'representado por 2.209.346.079 ações'. O campo Composição do Capital traz 463.952.163, o total da oferta de 2020 no quadro "
    "da mesma nota (345.931.999 da companhia + 118.020.164 dos vendedores), 21,00% do capital, a fatia dos minoritários. ITR 2023-03-31 (126162) e 2023-09-30 v2 (132827) "
    "trazem 2.209.346.079. Tesouraria 0 no formulário. O FF3 leu o campo corretamente: não é erro do leitor.", sha("129896"), "2023-08-09", "alta")
one("PRIO3", date(2023, 3, 31), lambda r: (882646385 - 39152365) * r["p_ON"], "campo_do_formulario_errado",
    "DFP 2022 (123803), nota de capital, página 40 do PDF de notas: tesouraria de 39.152.365 ações. O campo Composição traz 391.523.650, o mesmo número 10 vezes maior. "
    "Capital integralizado 882.646.385 no formulário. Quantidade 843.494.020. Ficam fora o aumento de janeiro de 2023 (4.582.762 ações, conhecido pelo ITR 1T23 de 03/05/2023) "
    "e o fluxo de 20,2 milhões do FF3, sem documento. Efeito do aumento: 0,5%.", sha("123803"), "2023-03-01", "alta")
one("DOTZ3", date(2023, 3, 31), lambda r: 132440558 * r["p_ON"], "campo_do_formulario_errado",
    "DFP 2022 (124655), nota de capital: 'em 31 de dezembro de 2022, o capital social estava composto por 132.440.558 ações ordinárias'. O campo Composição traz 401.355.670, "
    "sem respaldo na nota. ITR 2023-03-31 v3 (126919) traz 132.440.558. Tesouraria 0.", sha("124655"), "2023-03-27", "alta")
one("RDNI3", date(2016, 12, 31), lambda r: (43769808 - 1371000) * r["p_ON"], "campo_do_formulario_errado",
    "ITR 2016-09-30 (60651): a Composição traz 512.438 e 16.020 em milhares. 512.438 é o capital em R$ mil, não ações: o FRE 56029 (entregue em 11/05/2016) dá capital de "
    "R$ 512.438.000 com 43.769.808 ON. Quantidade do FRE 56029: 43.769.808 menos 1.371.000 em tesouraria, 42.398.808.", sha("56029"), "2016-05-11", "alta")
one("JFEN3", date(2018, 3, 31), lambda r: (1052038158 - 1740000) * r["p_ON"], "quantidade_reconstruida_errada",
    "DFP 2017 (72850, entregue em 28/03/2018 às 18:33), nota 28, eventos subsequentes: 'em 28 de março de 2018 foi homologado o processo de aumento de capital [...] divididos em "
    "1.052.038.158 ações'. Tesouraria de 1.740.000 na composição do mesmo DFP. O grupamento de 10 para 1 só vem depois (preço 0,65 em 29/03 e 4,99 em abril); o FRE 74174 confirma "
    "105.203.815 depois dele. O FF3 parte do FRE de 2015 com um fluxo, 315.928.258 emitidas, o nível de 2016. A série implica 241 milhões e também está errada.",
    sha("72850"), "2018-03-28", "alta")
x = comp.filter((pl.col("cn") == cnpj("NEXP3")) & (pl.col("DT_REFER") == "2022-03-31")).row(0, named=True)
one("NEXP3", date(2022, 6, 30), lambda r: (78531000 - 590000) * r["p_ON"], "documento_mais_novo_ignorado",
    f"ITR 2022-03-31 ({x['ID_DOC']}, entregue em 12/05/2022, CSV aberto {x['zip']}): 78.531 mil ON e 590 mil em tesouraria. É posterior ao FRE 113739 de 13/04/2022 (132.778.474 ON, "
    "data 25/03/2022), e a data de referência é depois da data do FRE. O ITR 2022-06-30 (119548, entregue depois da formação) confirma 78.531.824 e 590.428. A diferença do FRE "
    "não está explicada em nenhum documento conferido.", zsha(x["zip"]), "2022-05-12", "media")

# 4. Tecnosolo: quantity of the ITR/DFP, not the FRE of 2011 divided by 15
TC = [("56541", "ITR 2016-03-31", date(2016, 5, 13)), ("59104", "ITR 2016-06-30", date(2016, 8, 12)), ("64252", "DFP 2016", date(2017, 4, 12)), ("79326", "ITR 2018-09-30", date(2018, 11, 14))]
tc = j.filter((pl.col("company_id") == E + "011207") & (pl.col("fd") >= date(2016, 6, 30)) & (pl.col("fd") <= date(2018, 12, 31))).sort("fd")
for r in tc.iter_rows(named=True):
    seq, nm, a = [t for t in TC if t[2] <= r["d"]][-1]
    new = 2353000 * (r["p_ON"] or r["preco_mais_liquida"]) + 4267000 * (r["p_PN"] or r["preco_mais_liquida"])
    row(r, new, "quantidade_reconstruida_errada",
        f"{nm} (RAD {seq}), composição em milhares: 2.353 ON e 4.267 PN, igual nos 4 documentos conferidos de 2016 a 2018. O FF3 divide por 15 o FRE de 2011, 2.133.333 ON. "
        "A série está errada: guarda a quantidade anterior ao grupamento (razão de 0,064).", sha(seq), a, "alta")

# 5. Positivo: FRE repeating an old quantity
ps = j.filter((pl.col("ticker") == "POSI3") & (pl.col("fd") >= date(2020, 3, 31)) & (pl.col("emitidas_ON") < 1e8)).sort("fd")
cc = comp.filter(pl.col("cn") == cnpj("POSI3")).sort("receb")
for r in ps.iter_rows(named=True):
    k = cc.filter(pl.col("receb") <= r["d"]).tail(1)
    if k.height == 0:
        keep(r["company_id"], "POSI3", str(r["fd"]), str(r["fd"]), 1, "manter", "nao_provado_na_data", "Sem composição no CSV aberto antes da data.", conf="media")
        continue
    x = k.row(0, named=True)
    on, te = x["QT_ACAO_ORDIN_CAP_INTEGR"] * 1000, x["QT_ACAO_ORDIN_TESOURO"] * 1000
    if on < 1.4e8:
        raise SystemExit("POSI3: composição inesperada")
    row(r, (on - te) * r["p_ON"], "fre_defasado",
        f"{x['tipo']} {x['DT_REFER']} ({x['ID_DOC']}, CSV aberto {x['zip']}): {on / 1000:.0f} mil ON e {te / 1000:.0f} mil em tesouraria. O FRE {r['doc_ON']} repete 87.800.000; todos os "
        "ITR e DFP de 2020 em diante trazem cerca de 141,8 milhões. Fora da lista pedida: achada pelo sinal de excursão.", zsha(x["zip"]), x["receb"], "alta")

# 6. kept
keep(E + "004170", "VALE3", "2012-03-31", "2026-06-30", 38, "manter", "classe_especial_imaterial",
     "classe_pn_fora_do_conjunto = ações especiais (12, golden shares; valores fracionários vêm do rateio do FF3). Efeito máximo de 2,9e-9 do ME.")
keep(E + "002437", "AXIA3", "2026-06-30", "2026-06-30", 1, "manter", "classe_especial_imaterial", "Menos de 1 ação na coluna (resíduo de rateio). Efeito de 3,4e-10 do ME.")
keep(E + "004863", "(Corrêa Ribeiro)", "2012-05", "2021-04", 0, "manter", "classe_pn_fora_da_soma_sem_linha_na_base",
     "Omissão provada: o FRE 18231 v1 registra a PN como código 5, 'Preferencial Classe E', 15.338 ações; no FRE 14230 v2 a mesma PN vinha sem classe e o FF3 a somava. Em 2021-04, "
     "ME 640.830 contra 1.898.054 com a PN. Sem linha na base. Se a Fase 4 corrigir o insumo, a regra é a da Schulz.", sha("18231"), "2012-05-25")
keep(E + "015458", "(Embpar)", "2018-05", "2019-04", 0, "manter", "classe_pn_fora_da_soma_sem_linha_na_base", "36.457 PN (0,6% do ME), FRE 73828 com código de classe 28. Sem linha na base.",
     sha("73828"), "2018-05-07", "media")
keep(E + "020966", "SGPS3", "2016-06-30", "2019-12-31", 15, "manter", "serie_errada",
     "ME certo. ITR 2016-09-30 (60655) e DFP 2017 (72557): 50.000 mil ON. A série segue em 200 milhões, anterior ao grupamento de 4 para 1 (razão de 0,25 até 2019).", sha("60655"), "2016-11-10")
keep(E + "020478", "PDGR3", "2019-03-31", "2024-09-30", 6, "manter", "serie_errada_ou_defasagem_documental",
     "2023-06 a 2023-12: ME certo, série sem grupamento (ITR de 2023: 3.221 mil). 2019-03: série sem grupamento, e o ME também defasado (q 4,92 milhões contra 8.066.955 do FRE 83834, entregue depois da data). 2021-06 e 2024-09: ME 7 e 22 vezes abaixo porque o aumento só aparece em ITR "
     "entregue depois da data (107848 em 13/08/2021; 142820 em 08/11/2024). Sem documento anterior à data: fica como está. Fora de complete_mercado.", sha("83834"), "2019-05-16", "media")
keep(E + "023574", "MEAL3", "2015-09-30", "2026-06-30", 44, "manter", "serie_errada",
     "Conclusão da revisão de 30/10: 1,6e8 ações a R$ 4,97 dão o ME do FF3; a série é que está fora. Não reconferido aqui em documento.", conf="media")
for t, cid, n, de, ate in [("GOLL54", E + "019569", 37, "2016-06", "2025-09"), ("AZUL3", E + "024112", 31, "2018-03", "2026-06"), ("TFCO4", E + "025208", 21, "2021-06", "2026-06")]:
    keep(cid, t, de, ate, n, "manter", "direito_economico_decidido", "Valor por direito econômico de classe, decidido na v12.3 e na v15. Não reexaminado.")
decided = {E + x for x in ["014664", "023574", "019569", "024112", "025208", "020966", "011207", "020478", "005380", "025186", "020451", "025836", "021180"]}
keep(E + "021180", "NEXP3", "2018-09", "2023-03", 8, "manter", "nao_examinado", "As outras 8 linhas da triagem de NEXP3, além de 2022-06. Sem conferência documental: fica como está.", conf="baixa")
tr = pl.read_csv(D / "triagem_por_companhia.csv")
for r in tr.iter_rows(named=True):
    if r["company_id"] not in decided:
        keep(r["company_id"], r["tickers"], r["de"], r["ate"], r["linhas"], "manter", "nao_examinado",
             f"Triagem: razão mediana {r['razao_mediana']:.3f}; salto no início do trecho: documento {r['q_doc_saltou']}, série {r['serie_saltou']}, ambos {r['ambos']}, nenhum "
             f"{r['gradual_ou_preco']}, início da amostra {r['sem_mes_anterior']}. Sem conferência documental: fica como está.", conf="baixa")
with open(D / "decisoes.csv", "w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, COLS)
    w.writeheader()
    w.writerows(out)
e = pl.DataFrame(ext).with_columns((pl.col("novo") / pl.col("me")).alias("f"), (pl.col("novo") / pl.col("ser")).alias("r_serie"))
print(pl.DataFrame(out).group_by("decisao").agg(pl.len(), pl.col("linhas_base").sum()))
print(e.group_by("ticker").agg(pl.len().alias("n"), pl.col("merc").sum(), pl.col("f").min().alias("fmin"), pl.col("f").max().alias("fmax"), pl.col("r_serie").min().alias("smin"),
                               pl.col("r_serie").max().alias("smax")).sort("n", descending=True))
print("linhas", e.height, "mercado", e["merc"].sum())
print(e.filter(pl.col("ticker").is_in(["POSI3", "NEXP3", "DOTZ3", "GMAT3", "PRIO3", "RDNI3", "JFEN3"])).select("ticker", "ano_mes", "me", "novo", "ser", "bm").to_pandas().to_string())
