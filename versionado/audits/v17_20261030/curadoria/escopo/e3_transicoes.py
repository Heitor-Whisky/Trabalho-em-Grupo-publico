"""Caso 1: linha do tempo de documentos de cada companhia na transição individual->consolidado, com 3.01/6.01 por escopo no bloco corrente e comparativo."""
from comum import *
scope = json.loads(SCOPE.read_text("utf8"))
entries = {e["document_key"]: e for e in scope["operand_level_individual_equivalent"]}
absent = {e["document_key"] for e in scope["documented_consolidated_absence"]}
CASES = {"BR_CVM_025704": ("2020-12-31", "2023-03-31"), "BR_CVM_020184": ("2011-03-31", "2013-03-31"), "BR_CVM_014443": ("2022-09-30", "2024-06-30"),
         "BR_CVM_022691": ("2016-06-30", "2018-06-30"), "BR_CVM_005380": ("2017-06-30", "2019-03-31"), "BR_CVM_022012": ("2018-06-30", "2020-03-31"),
         "BR_CVM_025232": ("2019-12-31", "2021-12-31"), "BR_CVM_025089": ("2019-12-31", "2022-03-31"), "BR_CVM_023140": ("2012-12-31", "2015-03-31"),
         "BR_CVM_011258": ("2012-03-31", "2014-06-30"), "BR_CVM_024929": ("2020-12-31", "2023-03-31"), "BR_CVM_025950": ("2020-12-31", "2023-03-31"),
         "BR_CVM_011592": ("2012-09-30", "2014-03-31"), "BR_CVM_005258": ("2010-12-31", "2013-03-31"), "BR_CVM_025690": ("2020-09-30", "2023-03-31"), "BR_CVM_026069": ("2020-12-31", "2022-12-31"), "BR_CVM_024252": ("2016-09-30", "2018-12-31"), "BR_CVM_025640": ("2020-09-30", "2022-06-30"), "BR_CVM_012319": ("2019-09-30", "2021-06-30"), "BR_CVM_018368": ("2023-06-30", "2024-06-30")}
pl.Config.set_tbl_rows(200)
wanted = sys.argv[1:] or list(CASES)
for c in wanted:
    lo, hi = CASES[c]
    r = company_rows([c]).filter(pl.col("account_code").is_in(["3.01", "6.01", "1"]) & pl.col("statement_type").is_in(["DRE", "DFC_MI", "DFC_MD", "BPA"]))
    d = documents([c]).filter(pl.col("reference_date").is_between(pl.lit(lo), pl.lit(hi))).sort("reference_date", "filing_version")
    print("=====", c)
    for x in d.to_dicts():
        k = x["document_key"]
        mine = r.filter(pl.col("document_id") == x["document_id"])
        def v(code, order, cons):
            m = mine.filter((pl.col("account_code") == code) & (pl.col("exercise_order") == order) & (pl.col("consolidated") == cons))
            if m.height == 0:
                return "-"
            m = m.sort("start_date", nulls_last=True)
            return "/".join(f"{(a or 0)/1e6:.1f}" if a is not None else "null" for a in m["v"].to_list())
        tag = ("E" if k in entries else "") + ("A" if k in absent else "")
        print(x["document_type"], x["reference_date"], "v%d" % x["filing_version"], x["document_id"], x["filing_date"], "reg", "".join(sorted({"C" if s else "I" for s in x["regimes"]})), tag,
              "| rev C", v("3.01", "ÚLTIMO", True), "I", v("3.01", "ÚLTIMO", False), "cmp C", v("3.01", "PENÚLTIMO", True), "I", v("3.01", "PENÚLTIMO", False),
              "| cfo C", v("6.01", "ÚLTIMO", True), "I", v("6.01", "ÚLTIMO", False), "cmp C", v("6.01", "PENÚLTIMO", True), "I", v("6.01", "PENÚLTIMO", False),
              "| at C", v("1", "ÚLTIMO", True), "I", v("1", "ÚLTIMO", False))
