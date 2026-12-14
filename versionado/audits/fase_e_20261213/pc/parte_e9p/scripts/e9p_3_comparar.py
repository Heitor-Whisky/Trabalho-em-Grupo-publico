"""E9p, passo 3 (a partir do e9l_3_comparar.py da E9l): compara dois estados (A→B ou A→Bp) célula a célula, numa visão, lendo as partições integradas
de cada companhia (as da regeneração, quando ela terminou, senão as do passo 4).
Para cada célula que muda: os ids de 64 hex citados na linhagem dos dois estados que são linhas marcadas MECHANICAL_COMPARATIVE_COPY_ (passo 1c), e o
tipo de bloco delas; "fora" = célula que muda sem citar linha marcada. No estado de chegada, cada nó contradicted_zero_replaced_by_own_period cujo
trocado é uma linha da cópia: o candidato que ficou (equivalent_candidates), lido nas contas candidatas da rodada5 (basic, legacy, current), é do
próprio período (data de referência = fim da janela) ou de outro documento, e se o valor é o da linha do próprio período entregue até o corte efetivo.
Uso: python e9p_3_comparar.py <pasta e9p> <pit|restated> <de> <para> [i/n | juntar]"""
import ast, json, re, sys
from collections import defaultdict
from pathlib import Path
import polars as pl
c = pl.col
base, visao, X, Y = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
parte = sys.argv[5] if len(sys.argv) > 5 else None
saida = base / "comparacao"; saida.mkdir(exist_ok=True)
tag_par = f"{X}_para_{Y}"
K = ["company_id", "reference_date", "variable"]
HEX = re.compile(r"[0-9a-f]{64}")
def partes(e):
    out = {}
    for lote in sorted((base / "estados").glob(f"{e}_{visao}_l*")):
        proprias = lote / "regeneracao/integration_partitions"
        pasta = proprias if (lote / "regeneracao/analytical_long.parquet").exists() else base / "integracao" / lote.name / "integration_partitions"
        for f in pasta.glob("BR_CVM_*.parquet"):
            assert f.stem not in out; out[f.stem] = f
    return out
P = {e: partes(e) for e in (X, Y)}
companhias = sorted((base / "companhias_e9p.txt").read_text("utf8").split(","))
assert sorted(P[X]) == companhias == sorted(P[Y]), (len(P[X]), len(P[Y]), len(companhias))
todas = companhias
if parte and parte != "juntar":
    i, n = map(int, parte.split("/"))
    companhias = [x for k, x in enumerate(companhias) if k % n == i]
marc = pl.read_csv(base / "linhas_marcadas_copia.csv", infer_schema_length=0)
tipo_de = dict(marc.select("canonical_id", "tipo_bloco").iter_rows())
ids_da = {}
for _cid, _co in marc.select("canonical_id", "company_id").iter_rows():
    ids_da.setdefault(_co, []).append(_cid)
bloco_de = {r["canonical_id"]: f"{r['company_id'][-6:]} {r['document_id']} v{r['filing_version']} {r['end_date']}" for r in marc.iter_rows(named=True)}
V = Path("C:/motor_execucoes/vivo_rodada5/insumos"); suf = "" if visao == "pit" else "_reapresentado"
chave_conta = lambda r: (r["company_id"], r["statement_type"], r["account_code"], r["consolidated"], r["start_date"], r["end_date"])
_TODAS = None
def contas_da(empresa):
    global _TODAS
    if _TODAS is None:
        _TODAS = pl.concat([pl.scan_parquet(V / f"{s}_candidate_accounts_v17{suf}.parquet").filter(c("company_id").is_in(companhias)).select(
            "canonical_id", "company_id", "document_key", "reference_date", "filing_version", "filing_date", "statement_type", "account_code", "consolidated",
            "start_date", "end_date", "analytic_value").collect() for s in ("basic", "legacy", "current")]).unique("canonical_id").partition_by("company_id", as_dict=True)
    contas = _TODAS.pop((empresa,), None)
    if contas is None:
        return {}, defaultdict(list)
    por_id = {r["canonical_id"]: r for r in contas.iter_rows(named=True)}
    proprios = defaultdict(list)
    for r in contas.filter((c("reference_date") == c("end_date")) & ~c("canonical_id").is_in(list(tipo_de))).sort("filing_date", "filing_version").iter_rows(named=True):
        proprios[chave_conta(r)].append(r)
    return por_id, proprios
def nos(o):
    if isinstance(o, dict):
        if "contradicted_zero_replaced_by_own_period" in o:
            yield o
        for v in o.values():
            yield from nos(v)
    elif isinstance(o, list):
        for v in o:
            yield from nos(v)
    elif isinstance(o, str) and "contradicted_zero_replaced_by_own_period" in o and o[:1] in "{[":
        try:
            yield from nos(json.loads(o))
        except ValueError:
            yield from nos(ast.literal_eval(o))
def trocados(cj):
    """Os ids das linhas que a linhagem lista como trocadas pelo próprio período: citadas, mas não usadas."""
    out = set()
    if cj and "contradicted_zero_replaced_by_own_period" in cj:
        for no in nos(json.loads(cj)):
            out.update(t["canonical_id"] for t in lit(no["contradicted_zero_replaced_by_own_period"]))
    return out
lit = lambda x: ast.literal_eval(x) if isinstance(x, str) else x
mudancas, subs, restam = [], [], []
for n_, empresa in enumerate([] if parte == "juntar" else companhias, 1):
    por_id, proprios = contas_da(empresa); print(n_, empresa, flush=True)
    cel, lfs = {}, {}
    for e in (X, Y):
        lf = lfs[e] = pl.scan_parquet(P[e][empresa])
        dif = c("deferred_cutoff").cast(pl.String) if "deferred_cutoff" in lf.collect_schema().names() else pl.lit(None, pl.String).alias("deferred_cutoff")
        cel[e] = lf.select(*K, "knowledge_date", dif, "value", "status", c("reasons").list.sort().list.join(",").alias("reasons")).collect()
    j = cel[X].join(cel[Y], on=K, how="full", coalesce=True, suffix="_d")
    m = j.filter(~((c("value") == c("value_d")) | (c("value").is_null() & c("value_d").is_null())).fill_null(False)
                 | (c("status") != c("status_d")).fill_null(True) | ~((c("reasons") == c("reasons_d")) | (c("reasons").is_null() & c("reasons_d").is_null())).fill_null(False))
    lin, troc_y, usa_y = {}, {}, {}
    for e in (X, Y):
        f_ = lfs[e].join(m.lazy().select(K), on=K, how="semi").select(*K, "calculation_json").collect()
        for r_ in f_.iter_rows(named=True):
            k_ = (r_["company_id"], r_["reference_date"], r_["variable"])
            ids_ = {i for i in set(HEX.findall(r_["calculation_json"] or "")) if i in tipo_de}
            lin.setdefault(k_, set()).update(ids_)
            if e == Y:
                tro = trocados(r_["calculation_json"]) & ids_
                troc_y[k_] = len(tro); usa_y[k_] = len(ids_ - tro)
        del f_
    for r in m.iter_rows(named=True):
        cit = lin.get(tuple(r[k] for k in K), set())
        mudancas.append({**{k: r[k] for k in K}, **{k: r[k] for k in ("knowledge_date", "deferred_cutoff", "value", "status", "reasons", "knowledge_date_d", "deferred_cutoff_d", "value_d", "status_d", "reasons_d")},
                         "linhas_copia_citadas": len(cit), "tipos_citados": ",".join(sorted({tipo_de[i] for i in cit})),
                         "blocos_citados": ";".join(sorted({bloco_de[i] for i in cit})), "cita_copia": bool(cit),
                         "copia_trocada_no_destino": troc_y.get(tuple(r[k] for k in K), 0), "copia_usada_no_destino": usa_y.get(tuple(r[k] for k in K), 0)})
    # no estado de chegada, células com valor cuja linhagem ainda usa uma linha da cópia, fora da lista das trocadas (esperado 0 em B e B′)
    ainda = lfs[Y].filter(c("value").is_not_null() & c("calculation_json").str.contains_any(list(ids_da.get(empresa, [])) or ["\x00"])).select(*K, "value", "calculation_json").collect()
    for r in ainda.iter_rows(named=True):
        cit = {i for i in set(HEX.findall(r["calculation_json"] or "")) if i in tipo_de} - trocados(r["calculation_json"])
        if cit:
            restam.append({**{k: r[k] for k in K}, "value": r["value"], "linhas_copia_citadas": len(cit), "blocos_citados": ";".join(sorted({bloco_de[i] for i in cit}))})
    dif = c("deferred_cutoff").cast(pl.String) if "deferred_cutoff" in lfs[Y].collect_schema().names() else pl.lit(None, pl.String).alias("deferred_cutoff")
    nos_d = lfs[Y].filter(c("calculation_json").str.contains("contradicted_zero_replaced_by_own_period")).select(*K, "knowledge_date", dif, "calculation_json").collect()
    for r in nos_d.iter_rows(named=True):
        corte = max(x for x in (r["knowledge_date"], r["deferred_cutoff"]) if x)
        for no in nos(json.loads(r["calculation_json"])):
            for t in lit(no["contradicted_zero_replaced_by_own_period"]):
                if t["canonical_id"] not in tipo_de:
                    continue
                z = por_id.get(t["canonical_id"])
                for g in lit(no.get("equivalent_candidates") or []):
                    w = por_id.get(g)
                    linha = {**{k: r[k] for k in K}, "corte": corte, "trocada": t["canonical_id"], "tipo_bloco": tipo_de[t["canonical_id"]], "bloco": bloco_de[t["canonical_id"]],
                             "doc_trocada": t.get("document_key"), "ganhou": g}
                    if w is None or z is None:
                        subs.append({**linha, "classe": "nao_achado"}); continue
                    escopo = "" if chave_conta(w)[1:4] == chave_conta(z)[1:4] else ("_outro_escopo" if chave_conta(w)[1:3] == chave_conta(z)[1:3] and chave_conta(w)[4:] == chave_conta(z)[4:] else "_outra_conta")
                    ps = [p for p in proprios.get(chave_conta(z), []) if p["filing_date"] <= corte]
                    p = ps[-1] if ps else None
                    v = None if w["analytic_value"] is None else float(w["analytic_value"])
                    vz = None if z["analytic_value"] is None else float(z["analytic_value"])
                    classe = ("proprio_periodo" if w["reference_date"] == w["end_date"] else "outro_documento") + escopo
                    subs.append({**linha, "classe": classe, "conta": f"{w['statement_type']} {w['account_code']} {'C' if w['consolidated'] else 'I'}",
                                 "janela": f"{w['start_date']}..{w['end_date']}", "valor_trocada": vz, "doc_ganhou": w["document_key"], "entrega_ganhou": w["filing_date"], "valor_ganhou": v,
                                 "doc_proprio": p["document_key"] if p else None, "valor_proprio": None if p is None or p["analytic_value"] is None else float(p["analytic_value"])})
    del cel, j, m, por_id, proprios, nos_d, lin
if parte and parte != "juntar":
    tag = parte.replace("/", "de")
    pl.DataFrame(mudancas, infer_schema_length=None).write_csv(saida / f"celulas_{visao}_{tag_par}_parte{tag}.csv")
    pl.DataFrame(subs, infer_schema_length=None).write_csv(saida / f"substituicoes_{visao}_{Y}_parte{tag}.csv")
    pl.DataFrame(restam, infer_schema_length=None).write_csv(saida / f"restam_{visao}_{Y}_parte{tag}.csv")
    print("parte", parte, len(companhias), "companhias", len(mudancas), "células", len(subs), "pares"); sys.exit(0)
if parte == "juntar":
    ler = lambda nome: pl.concat([pl.read_csv(f, infer_schema_length=0) for f in sorted(saida.glob(f"{nome}_parte*.csv"))], how="diagonal_relaxed")
    mu = ler(f"celulas_{visao}_{tag_par}").with_columns(c("cita_copia") == "true", c("value").cast(pl.Float64), c("value_d").cast(pl.Float64))
    su = ler(f"substituicoes_{visao}_{Y}")
    re_ = ler(f"restam_{visao}_{Y}")
    if su.height:
        su = su.with_columns(*(c(x).cast(pl.Float64) for x in ("valor_ganhou", "valor_proprio", "valor_trocada") if x in su.columns))
    companhias = todas
else:
    mu = pl.DataFrame(mudancas, infer_schema_length=None)
    su = pl.DataFrame(subs, infer_schema_length=None)
    re_ = pl.DataFrame(restam, infer_schema_length=None)
re_.write_csv(saida / f"restam_{visao}_{Y}.csv")
mu = mu.with_columns(c("tipos_citados").fill_null(""), c("blocos_citados").fill_null(""))
mu.write_csv(saida / f"celulas_{visao}_{tag_par}.csv")
su.write_csv(saida / f"substituicoes_{visao}_{Y}.csv")
vn = c("value").is_not_null() & c("value_d").is_null()
sn = c("value").is_null() & c("value_d").is_not_null()
vm = c("value").is_not_null() & c("value_d").is_not_null() & (c("value") != c("value_d"))
res = {"visao": visao, "de": X, "para": Y, "companhias": len(companhias),
       "mudam": mu.height, "citam_copia": mu.filter(c("cita_copia")).height, "fora": mu.filter(~c("cita_copia")).height,
       "fora_por_variavel": dict(mu.filter(~c("cita_copia")).group_by("variable").len().sort("len", descending=True).iter_rows()),
       "viram_na": mu.filter(vn).height, "saem_de_na": mu.filter(sn).height, "valor_muda": mu.filter(vm).height,
       "celulas_com_valor_que_ainda_usam_copia_no_destino": re_.height,
       "so_motivo_ou_status": mu.filter(~vn & ~sn & ~vm).height,
       "por_companhia": {k: {"mudam": g.height, "viram_na": g.filter(vn).height, "valor_muda": g.filter(vm).height, "saem_de_na": g.filter(sn).height}
                         for (k,), g in sorted(mu.partition_by("company_id", as_dict=True).items())},
       "por_tipo_citado": {t: {"mudam": g.height, "viram_na": g.filter(vn).height, "valor_muda": g.filter(vm).height, "saem_de_na": g.filter(sn).height}
                           for (t,), g in sorted(mu.partition_by("tipos_citados", as_dict=True).items())}}
if su.height:
    u = su.filter(c("classe") != "nao_achado")
    res["substituicoes_copia_no_destino"] = {
        "pares": su.height, "nao_achados": su.filter(c("classe") == "nao_achado").height,
        "celulas": u.select(K).unique().height,
        "celulas_por_classe": {k: u.filter(c("classe") == k).select(K).unique().height for k in sorted(u["classe"].unique().to_list())},
        "celulas_por_tipo": {k: u.filter(c("tipo_bloco") == k).select(K).unique().height for k in sorted(u["tipo_bloco"].unique().to_list())},
        "proprio_periodo_igual_ao_do_documento": u.filter(c("classe").str.starts_with("proprio_periodo") & (c("valor_ganhou") == c("valor_proprio"))).height,
        "proprio_periodo_diferente_do_documento": u.filter(c("classe").str.starts_with("proprio_periodo") & (c("valor_ganhou") != c("valor_proprio"))).height,
        "proprio_periodo_igual_a_trocada": u.filter(c("classe").str.starts_with("proprio_periodo") & (c("valor_ganhou") == c("valor_trocada"))).height}
else:
    res["substituicoes_copia_no_destino"] = {"pares": 0}
(saida / f"comparacao_{visao}_{tag_par}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")
print(json.dumps({k: v for k, v in res.items() if k not in ("por_companhia",)}, ensure_ascii=False, indent=1, default=str))
