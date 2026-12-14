"""E9l, passo 8c: as trocas por outro documento cujo valor difere do próprio período no outro escopo (outros_documentos_D.csv, igual = false),
uma por documento, conta e janela, no formato do passo 8a, para conferir no dado aberto com e9l_8b_dado_aberto.py.
Uso: python e9l_8c_diferentes.py <pasta e9l>"""
import json, sys
from pathlib import Path
import polars as pl
c = pl.col
comp = Path(sys.argv[1]) / "comparacao"
o = pl.read_csv(comp / "outros_documentos_D.csv", infer_schema_length=0).filter(c("igual") == "false").unique(["doc_ganhou", "conta", "janela"]).sort("company_id", "conta")
def parte(dk):
    co, tipo, ref, ver, did = dk.split("|")
    return {"cd_cvm": str(int(co.split("_")[-1])), "tipo": tipo, "dt_refer": ref, "versao": int(ver), "id_doc": did}
out = []
for r in o.iter_rows(named=True):
    st, acc, esc = r["conta"].split(" ")
    ini, fim = r["janela"].split("..")
    out.append({"company_id": r["company_id"], "classe": "outro_documento", "visao": r["visao"], "exemplo_celula": f"{r['reference_date']} {r['variable']}", "demonstracao": st, "conta": acc,
                "janela_inicio": None if ini == "None" else ini, "janela_fim": fim, "valor_no_motor": float(r["valor_ganhou"]), "ganhou": {**parte(r["doc_ganhou"]), "escopo": esc},
                "proprio": {**parte(r["doc_proprio_outro_escopo"]), "escopo": r["escopo_proprio"], "valor_no_motor": float(r["valor_proprio_outro_escopo"])}})
(comp / "diferentes.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf8")
print(len(out))
