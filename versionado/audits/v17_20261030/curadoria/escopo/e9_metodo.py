"""Entradas da política v16.2: janela listada com método de DFC em que o individual não tem linha (a substituição é recusada: individual_window_absent)."""
from comum import *
s = json.loads(SCOPE.read_text("utf8"))
out = []
ents = s["operand_level_individual_equivalent"]
companies = sorted({e["company_id"] for e in ents})
for i in range(0, len(companies), 15):
    frame = company_rows(companies[i:i + 15]).filter(pl.col("statement_type").is_in(["DFC_MI", "DFC_MD"]))
    for e in [x for x in ents if x["company_id"] in companies[i:i + 15]]:
        doc = e["document_key"].split("|")[-1]
        for w in e["restricted_windows"]:
            sts = {p.split(":")[0] for p in w["statements"].split(",")} & {"DFC_MI", "DFC_MD"}
            mine = frame.filter((pl.col("document_id") == doc) & (pl.col("end_date") == w["end_date"]) & (pl.col("start_date") == w["start_date"]) & (pl.col("exercise_order") == w["exercise_order"]))
            ind = set(mine.filter(~pl.col("consolidated"))["statement_type"].to_list())
            con = set(mine.filter(pl.col("consolidated"))["statement_type"].to_list())
            if ind and sts and not (sts & ind):
                out.append({"document_key": e["document_key"], "janela": w["start_date"] + ".." + w["end_date"], "lista": ",".join(sorted(sts)), "individual": ",".join(sorted(ind)), "consolidado": ",".join(sorted(con))})
print(pl.DataFrame(out).to_pandas().to_string() if out else "nenhuma")
