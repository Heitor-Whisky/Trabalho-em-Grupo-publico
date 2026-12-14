"""E9l, passo 8a: as 10 maiores trocas de D por prefixo antigo (o valor que entra no lugar do zero, em módulo; uma por documento, conta e janela),
com o documento que ficou e o do próprio período (no mesmo escopo, ou no outro escopo quando só ele existe), para conferir no dado aberto.
Uso: python e9l_8a_escolher.py <pasta e9l>"""
import json, sys
from pathlib import Path
import polars as pl
c = pl.col
base = Path(sys.argv[1]); comp = base / "comparacao"
s = pl.concat([pl.read_csv(comp / f"substituicoes_{v}_D.csv", infer_schema_length=0).with_columns(pl.lit(v).alias("visao")) for v in ("pit", "restated")], how="diagonal_relaxed")
s = s.filter(c("prefixo_zero").str.contains("COMPARATIVE|WINDOW") & c("classe").is_in(["proprio_periodo", "proprio_periodo_outro_escopo", "outro_documento"])).with_columns(c("valor_ganhou").cast(pl.Float64))
o = pl.read_csv(comp / "outros_documentos_D.csv", infer_schema_length=0).select("doc_ganhou", "conta", "janela", "doc_proprio_outro_escopo", "escopo_proprio", "valor_proprio_outro_escopo").unique(["doc_ganhou", "conta", "janela"])
s = s.unique(["doc_ganhou", "conta", "janela"]).join(o, on=["doc_ganhou", "conta", "janela"], how="left")
top = s.sort(c("valor_ganhou").abs(), descending=True).head(10)
def parte(dk):
    co, tipo, ref, ver, did = dk.split("|")
    return {"cd_cvm": str(int(co.split("_")[-1])), "tipo": tipo, "dt_refer": ref, "versao": int(ver), "id_doc": did}
checks = []
for r in top.iter_rows(named=True):
    st, acc, esc = r["conta"].split(" ")
    ini, fim = r["janela"].split("..")
    item = {"company_id": r["company_id"], "classe": r["classe"], "visao": r["visao"], "exemplo_celula": f"{r['reference_date']} {r['variable']}", "demonstracao": st, "conta": acc,
            "janela_inicio": None if ini == "None" else ini, "janela_fim": fim, "valor_no_motor": r["valor_ganhou"],
            "ganhou": {**parte(r["doc_ganhou"]), "escopo": esc}}
    if r["classe"].startswith("proprio_periodo"):
        item["proprio"] = None
    elif r["doc_proprio_outro_escopo"]:
        item["proprio"] = {**parte(r["doc_proprio_outro_escopo"]), "escopo": r["escopo_proprio"], "valor_no_motor": float(r["valor_proprio_outro_escopo"])}
    checks.append(item)
(comp / "dez_maiores.json").write_text(json.dumps(checks, ensure_ascii=False, indent=1), "utf8")
print(json.dumps(checks, ensure_ascii=False)[:3000])
