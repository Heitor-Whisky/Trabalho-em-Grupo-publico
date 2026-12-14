"""E9j, passo 3: compara as células da regeneração nos estados A, B, C e Cp, numa visão (pit ou restated), e classifica cada célula que muda.
Células = analytical_long.parquet (saída integrada da regeneração, antes de lacunas e reintegração), chave company_id, reference_date, variable.
Atribuição pela linhagem (calculation_json): uma célula que muda tem de citar uma linha dos 106 blocos da E9i (parte_e9i/e9h_linhas.csv) ou o
substituto do zero marcado; o resto é contado como "fora". No estado C, cada nó com contradicted_zero_replaced_by_own_period dá o documento que ficou
(equivalent_candidates) e o valor que daria o documento do próprio período conhecido no corte.
Uso: python e9j_3_comparar.py <pasta dos estados> <pit|restated> <saida>"""
import ast, json, re, sys
from pathlib import Path
import polars as pl
c = pl.col
base, visao, saida = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
saida.mkdir(parents=True, exist_ok=True)
K = ["company_id", "reference_date", "variable"]
ESTADOS = [e for e in ("A", "B", "C", "Cp") if (base / f"{e}_{visao}/regeneracao/analytical_long.parquet").exists()]
longo = {e: base / f"{e}_{visao}/regeneracao/analytical_long.parquet" for e in ESTADOS}
E9I = Path(__file__).resolve().parents[2] / "parte_e9i/e9h_linhas.csv"
linhas = pl.read_csv(E9I, infer_schema_length=0)
blocos = set(linhas["canonical_id"].to_list())
data_regra = dict(zip(linhas["canonical_id"], linhas["data_regra"]))
HEX = re.compile(r"[0-9a-f]{64}")


def cel(e):
    return pl.scan_parquet(longo[e]).select(*K, "knowledge_date", "value", "status", c("reasons").cast(pl.String).alias("reasons")).collect()


cels = {e: cel(e) for e in ESTADOS}
res = {"visao": visao, "estados": ESTADOS, "celulas": {e: cels[e].height for e in ESTADOS}}


def mudam(a, b):
    j = cels[a].join(cels[b], on=K, how="full", coalesce=True, suffix="_b")
    return j.filter(~((c("value") == c("value_b")) | (c("value").is_null() & c("value_b").is_null())).fill_null(False)
                    | (c("status") != c("status_b")).fill_null(True) | ~((c("reasons") == c("reasons_b")) | (c("reasons").is_null() & c("reasons_b").is_null())).fill_null(False))


def linhagem(e, chaves):
    return pl.scan_parquet(longo[e]).join(chaves.lazy().select(K), on=K, how="semi").select(*K, "calculation_json").collect()


def ids(texto):
    return set(HEX.findall(texto or ""))


pares = [p for p in (("A", "B"), ("B", "C"), ("A", "C"), ("Cp", "C")) if p[0] in ESTADOS and p[1] in ESTADOS]
tabelas = {}
for a, b in pares:
    m = mudam(a, b)
    la, lb = linhagem(a, m), linhagem(b, m)
    lin = la.join(lb, on=K, how="full", coalesce=True, suffix="_b")
    lin = lin.with_columns(pl.Series("cita_bloco", [bool((ids(x) | ids(y)) & blocos) for x, y in zip(lin["calculation_json"], lin["calculation_json_b"])]),
                           pl.Series("data_regra_min", [min((data_regra[i] for i in (ids(x) | ids(y)) & blocos), default=None) for x, y in zip(lin["calculation_json"], lin["calculation_json_b"])]))
    m = m.join(lin.select(*K, "cita_bloco", "data_regra_min"), on=K, how="left")
    nome = f"{a}_para_{b}"
    tabelas[nome] = m
    m.write_csv(saida / f"celulas_{visao}_{nome}.csv")
    res[nome] = {"mudam": m.height, "citam_bloco": m.filter(c("cita_bloco")).height, "fora": m.filter(~c("cita_bloco").fill_null(False)).height,
                 "por_variavel": dict(m.group_by("variable").len().sort("len", descending=True).iter_rows()),
                 "por_companhia": dict(m.group_by("company_id").len().sort("len", descending=True).iter_rows()),
                 "vira_na": m.filter(c("value").is_not_null() & c("value_b").is_null()).height, "sai_de_na": m.filter(c("value").is_null() & c("value_b").is_not_null()).height,
                 "valor_muda": m.filter(c("value").is_not_null() & c("value_b").is_not_null() & (c("value") != c("value_b"))).height}
    if visao == "pit":  # sem antecipação: nenhuma célula conhecida antes da data da regra muda
        res[nome]["antes_da_data_da_regra"] = m.filter(c("data_regra_min").is_not_null() & (c("knowledge_date_b").fill_null(c("knowledge_date")) < c("data_regra_min"))).height

# estado C: o documento que ficou em cada substituição
if "C" in ESTADOS:
    V = Path("C:/motor_execucoes/vivo_rodada5/insumos")
    suf = "" if visao == "pit" else "_reapresentado"
    comp = sorted(linhas["company_id"].unique().to_list())
    contas = pl.concat([pl.scan_parquet(V / f"{s}_candidate_accounts_v17{suf}.parquet").filter(c("company_id").is_in(comp)).select(
        "canonical_id", "company_id", "document_key", "document_type", "reference_date", "filing_version", "filing_date", "statement_type", "account_code",
        "consolidated", "start_date", "end_date", "currency", "analytic_value").collect() for s in ("basic", "legacy", "current")]).unique("canonical_id")
    por_id = {r["canonical_id"]: r for r in contas.iter_rows(named=True)}
    marcadas = pl.read_csv(E9I, infer_schema_length=0).select("canonical_id", "statement_type", "account_code", "consolidated", "start_date", "end_date")
    mc = {r["canonical_id"]: r for r in marcadas.iter_rows(named=True)}
    lc = pl.scan_parquet(longo["C"]).filter(c("calculation_json").str.contains("contradicted_zero_replaced_by_own_period")).select(*K, "knowledge_date", "value", "calculation_json").collect()

    def nos(o):
        if isinstance(o, dict):
            if "contradicted_zero_replaced_by_own_period" in o:
                yield o
            for v in o.values():
                yield from nos(v)
        elif isinstance(o, list):
            for v in o:
                yield from nos(v)

    saidas = []
    for r in lc.iter_rows(named=True):
        for no in nos(json.loads(r["calculation_json"])):
            trocados = no["contradicted_zero_replaced_by_own_period"]
            trocados = ast.literal_eval(trocados) if isinstance(trocados, str) else trocados
            ganhou = no.get("equivalent_candidates") or []
            ganhou = ast.literal_eval(ganhou) if isinstance(ganhou, str) else ganhou
            for t in trocados:
                m = mc.get(t["canonical_id"]) or {}
                for g in ganhou:
                    w = por_id.get(g)
                    if w is None:
                        saidas.append({**{k: r[k] for k in K}, "knowledge_date": r["knowledge_date"], "zero_trocado": t["canonical_id"], "doc_zero": t["document_key"], "ganhou": g, "achado": False})
                        continue
                    if (w["statement_type"], w["account_code"], str(w["consolidated"]).lower()) != (m.get("statement_type"), m.get("account_code"), str(m.get("consolidated")).lower()):
                        continue
                    corte = r["knowledge_date"]
                    proprio = contas.filter((c("company_id") == w["company_id"]) & (c("statement_type") == w["statement_type"]) & (c("account_code") == w["account_code"])
                                            & (c("consolidated") == w["consolidated"]) & (c("end_date") == w["end_date"])
                                            & ((c("start_date") == w["start_date"]) | (c("start_date").is_null() & pl.lit(w["start_date"] is None)))
                                            & (c("reference_date") == w["end_date"]) & (c("filing_date") <= corte)).sort("filing_date", "filing_version")
                    p = proprio.row(-1, named=True) if proprio.height else None
                    saidas.append({**{k: r[k] for k in K}, "knowledge_date": corte, "zero_trocado": t["canonical_id"], "doc_zero": t["document_key"], "ganhou": g, "achado": True,
                                   "doc_ganhou": w["document_key"], "ref_ganhou": w["reference_date"], "entrega_ganhou": w["filing_date"], "conta": f"{w['statement_type']} {w['account_code']}",
                                   "janela_fim": w["end_date"], "valor_ganhou": float(w["analytic_value"]) if w["analytic_value"] is not None else None,
                                   "e_o_proprio_periodo": w["reference_date"] == w["end_date"],
                                   "doc_proprio": p["document_key"] if p else None, "valor_proprio": float(p["analytic_value"]) if p and p["analytic_value"] is not None else None})
    sub = pl.DataFrame(saidas, infer_schema_length=None)
    sub.write_csv(saida / f"substituicoes_{visao}_C.csv")
    s = sub.filter(c("achado")).unique(["company_id", "reference_date", "variable", "zero_trocado", "ganhou"])
    outro = s.filter(~c("e_o_proprio_periodo"))
    dif = outro.filter(c("valor_proprio").is_not_null() & (c("valor_ganhou") != c("valor_proprio"))).with_columns((c("valor_ganhou") - c("valor_proprio")).abs().alias("dif"))
    trocas_unicas = s.unique(["zero_trocado", "ganhou"])
    res["substituicoes_C"] = {"nos": sub.height, "sem_conta_achada": sub.filter(~c("achado")).height,
                              "celulas_com_substituicao": lc.height,
                              "celulas_com_outro_documento": outro.select(K).unique().height, "celulas_com_proprio_periodo": s.filter(c("e_o_proprio_periodo")).select(K).unique().height,
                              "celulas_outro_documento_valor_diferente_do_proprio": dif.select(K).unique().height,
                              "maior_diferenca": dif.sort("dif").row(-1, named=True) if dif.height else None,
                              "celulas_outro_documento_sem_proprio_no_corte": outro.filter(c("doc_proprio").is_null()).select(K).unique().height,
                              "celulas_zero_de_outro_documento": outro.filter(c("valor_ganhou") == 0).select(K).unique().height,
                              "celulas_zero_do_proprio_periodo_N1": s.filter(c("e_o_proprio_periodo") & (c("valor_ganhou") == 0)).select(K).unique().height,
                              "trocas_distintas": trocas_unicas.height, "trocas_distintas_outro_documento": trocas_unicas.filter(~c("e_o_proprio_periodo")).height,
                              "por_documento_que_ficou": dict(outro.group_by("doc_ganhou").len().sort("len", descending=True).head(30).iter_rows())}
    # NA que fica em C: célula que cita bloco e continua documented_window_not_reported
    if "A_para_C" in tabelas:
        t = tabelas["A_para_C"]
        res["A_para_C"]["na_documented_window_not_reported_em_C"] = t.filter(c("value_b").is_null() & c("reasons_b").str.contains("documented_window_not_reported")).height
for nome in ("A_para_B", "A_para_C", "B_para_C"):
    if nome in tabelas:
        t = tabelas[nome]
        res[nome]["casos"] = {
            "020540_2011_12": t.filter((c("company_id") == "BR_CVM_020540") & c("reference_date").str.starts_with("2011")).select(*K, "value", "value_b", "status_b").rows(),
            "003190": t.filter(c("company_id") == "BR_CVM_003190").group_by("reference_date").len().sort("reference_date").rows()}
(saida / f"comparacao_{visao}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")
print(json.dumps({k: (v if k not in tabelas else {x: y for x, y in v.items() if x not in ("por_companhia", "casos")}) for k, v in res.items()}, ensure_ascii=False, indent=1, default=str)[:6000])
