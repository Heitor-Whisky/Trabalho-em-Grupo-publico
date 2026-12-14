"""E9k, passo 6: cada célula que fica NA documented_window_not_reported em C (na_em_C_<visao>.csv do passo 5), conferida uma a uma.
Na linhagem de C, cada zero excluído (excluded_source_placeholders) diz a conta, a janela, o documento e as regras. Para cada um, procura nas
contas candidatas (basic, legacy e current da rodada5) a linha do próprio período: mesma companhia, demonstração, conta, escopo e janela, com
data de referência igual ao fim da janela e entregue até o corte efetivo da célula (o maior entre knowledge_date e deferred_cutoff).
Causa da célula: same_doc (a variável só usa o mesmo documento); regra_de_janela (o zero excluído é de outra regra, não do zero desmentido:
MECHANICAL_ZERO_WINDOW etc.); sem_proprio_periodo (nenhum zero excluído tem linha do próprio período no corte); tem_proprio_periodo (há linha
do próprio período e a célula ficou NA: defeito a explicar); sem_zero_na_linhagem (o NA vem de célula derivada, sem zero excluído próprio).
Uso: python e9k_6_na.py <estados E9k> <integracao E9k> <comparacao E9k> <visao>"""
import json, sys
from pathlib import Path
import polars as pl
c = pl.col
est, integ, comp, visao = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
K = ["company_id", "reference_date", "variable"]
na = pl.read_csv(comp / f"na_em_C_{visao}.csv", infer_schema_length=0)
r = est / f"C_{visao}/regeneracao/analytical_long.parquet"
def lin(empresa):
    f = r if r.exists() else integ / f"C_{visao}/integration_partitions/{empresa}.parquet"
    q = pl.scan_parquet(f)
    return q.filter(c("company_id") == empresa) if r.exists() else q
V = Path("C:/motor_execucoes/vivo_rodada5/insumos"); suf = "" if visao == "pit" else "_reapresentado"
comp_ids = na["company_id"].unique().to_list()
contas = pl.concat([pl.scan_parquet(V / f"{s}_candidate_accounts_v17{suf}.parquet").filter(c("company_id").is_in(comp_ids)).select(
    "canonical_id", "company_id", "document_key", "reference_date", "filing_date", "statement_type", "account_code", "consolidated", "start_date", "end_date", "analytic_value").collect()
    for s in ("basic", "legacy", "current")]).unique("canonical_id")
por_id = {x["canonical_id"]: x for x in contas.iter_rows(named=True)}
def zeros(o, out):
    if isinstance(o, dict):
        for p in o.get("excluded_source_placeholders") or []:
            out.append(p)
        for v in o.values():
            zeros(v, out)
    elif isinstance(o, list):
        for v in o:
            zeros(v, out)
    elif isinstance(o, str) and "excluded_source_placeholders" in o and o[:1] in "{[":
        try:
            zeros(json.loads(o), out)
        except ValueError:
            pass
    return out
linhas = []
for empresa in sorted(comp_ids):
    chaves = na.filter(c("company_id") == empresa).select(*K, "deferred_cutoff_b", "knowledge_date_b", "grupo", "integration_source")
    f = lin(empresa).join(chaves.lazy(), on=K, how="semi").select(*K, "calculation_json").collect()
    jj = {(x["company_id"], x["reference_date"], x["variable"]): x["calculation_json"] for x in f.iter_rows(named=True)}
    for ch in chaves.iter_rows(named=True):
        corte = max(d for d in (ch["knowledge_date_b"], ch["deferred_cutoff_b"]) if d)
        zs = zeros(json.loads(jj[(ch["company_id"], ch["reference_date"], ch["variable"])]), [])
        uniq = {z["canonical_id"]: z for z in zs}
        det = []
        for z in uniq.values():
            regras = z.get("applied_rule_ids") or []
            contra = bool(regras) and all(str(i).startswith("MECHANICAL_ZERO_CONTRADICTED_") for i in regras)
            m = por_id.get(z["canonical_id"])
            proprio = None
            if m is not None:
                cand = contas.filter((c("company_id") == m["company_id"]) & (c("statement_type") == m["statement_type"]) & (c("account_code") == m["account_code"])
                                     & (c("consolidated") == m["consolidated"]) & (c("start_date").eq_missing(m["start_date"])) & (c("end_date") == m["end_date"])
                                     & (c("reference_date") == m["end_date"]) & (c("filing_date") <= corte)).sort("filing_date")
                proprio = cand.row(-1, named=True) if cand.height else None
            det.append({"zero": z["canonical_id"][:12], "doc_zero": z.get("document_key"), "janela": f"{z.get('start_date')}..{z.get('end_date')}", "regras": ",".join(r_[:40] for r_ in regras),
                        "zero_desmentido": contra, "conta": None if m is None else f"{m['statement_type']} {m['account_code']} {'C' if m['consolidated'] else 'I'}",
                        "doc_proprio": None if proprio is None else proprio["document_key"], "valor_proprio": None if proprio is None else str(proprio["analytic_value"])})
        if ch["grupo"] == "same_doc":
            causa = "same_doc"
        elif not det:
            causa = "sem_zero_na_linhagem"
        elif any(d["zero_desmentido"] and d["doc_proprio"] for d in det):
            causa = "tem_proprio_periodo"
        elif all(not d["zero_desmentido"] for d in det):
            causa = "regra_de_janela"
        else:
            causa = "sem_proprio_periodo"
        linhas.append({**{k: ch[k] for k in K}, "origem": ch["integration_source"], "grupo": ch["grupo"], "corte": corte, "causa": causa, "zeros": json.dumps(det, ensure_ascii=False)})
    del f, jj
out = pl.DataFrame(linhas)
out.write_csv(comp / f"na_em_C_{visao}_causas.csv")
res = {"celulas": out.height, "por_causa": dict(out.group_by("causa").len().iter_rows()),
       "por_origem_grupo_causa": {f"{a}|{b}|{d}": n for a, b, d, n in out.group_by("origem", "grupo", "causa").len().sort("origem", "grupo", "causa").iter_rows()}}
(comp / f"na_em_C_{visao}_causas.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf8")
print(json.dumps(res, ensure_ascii=False, indent=1))
