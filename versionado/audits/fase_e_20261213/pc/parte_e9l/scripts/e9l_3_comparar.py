"""E9l, passo 3: compara C e D célula a célula, numa visão, lendo as partições integradas de cada companhia (passo 4) dos 3 lotes.
Para cada célula que muda: os ids de 64 hex citados na linhagem de C ou de D que são linhas marcadas por MECHANICAL_ZERO_ (passo 1, por prefixo);
"fora" = célula que muda sem citar linha marcada por prefixo antigo (COMPARATIVE ou WINDOW). Em D, cada nó contradicted_zero_replaced_by_own_period
cujo zero trocado é de prefixo antigo: o candidato que ficou (equivalent_candidates), lido nas contas candidatas da rodada5 (basic, legacy,
current), é do próprio período (data de referência = fim da janela), outro documento, ou outro zero não marcado; para outro documento, o valor
do próprio período entregue até o corte efetivo da célula (o maior entre knowledge_date e deferred_cutoff) e a diferença.
Uso: python e9l_3_comparar.py <pasta e9l> <pit|restated> [i/n | juntar]
Com i/n, só a i-ésima de n partes das companhias (para ficar abaixo do teto na reapresentada): grava os CSVs da parte e sai; com "juntar",
lê os CSVs das partes e faz o resumo."""
import ast, json, re, sys
from collections import defaultdict
from pathlib import Path
import polars as pl
c = pl.col
base, visao = Path(sys.argv[1]), sys.argv[2]
parte = sys.argv[3] if len(sys.argv) > 3 else None
saida = base / "comparacao"; saida.mkdir(exist_ok=True)
K = ["company_id", "reference_date", "variable"]
HEX = re.compile(r"[0-9a-f]{64}")
ANTIGOS = ("MECHANICAL_ZERO_COMPARATIVE_", "MECHANICAL_ZERO_WINDOW_")
def partes(e):
    """As partições integradas de cada companhia: as da própria regeneração quando ela terminou (analytical_long gravado), senão as do passo 4."""
    out = {}
    for lote in sorted((base / "estados").glob(f"{e}_{visao}_l*")):
        proprias = lote / "regeneracao/integration_partitions"
        pasta = proprias if (lote / "regeneracao/analytical_long.parquet").exists() else base / "integracao" / lote.name / "integration_partitions"
        for f in pasta.glob("BR_CVM_*.parquet"):
            assert f.stem not in out; out[f.stem] = f
    return out
P = {e: partes(e) for e in ("C", "D")}
companhias = sorted((base / "companhias_e9l.txt").read_text("utf8").split(","))
assert sorted(P["C"]) == companhias == sorted(P["D"]), (len(P["C"]), len(P["D"]), len(companhias))
todas = companhias
if parte and parte != "juntar":
    i, n = map(int, parte.split("/"))
    companhias = [x for k, x in enumerate(companhias) if k % n == i]
marc = pl.read_csv(base / "linhas_marcadas_por_prefixo.csv")
prefixo_de = defaultdict(set)
for cid, p in marc.select("canonical_id", "prefixo").iter_rows():
    prefixo_de[cid].add(p)
V = Path("C:/motor_execucoes/vivo_rodada5/insumos"); suf = "" if visao == "pit" else "_reapresentado"
chave_conta = lambda r: (r["company_id"], r["statement_type"], r["account_code"], r["consolidated"], r["start_date"], r["end_date"])
marcadas = set(marc["canonical_id"].to_list())  # linhas com qualquer marca MECHANICAL_ZERO_ (os três prefixos da chave de D)
_TODAS = None
def contas_da(empresa):
    """As contas candidatas de uma companhia (basic, legacy, current) e, por conta e janela, as linhas do próprio período não marcadas."""
    global _TODAS
    if _TODAS is None:  # uma leitura só, em DataFrame (dicionários só da companhia da vez, para ficar abaixo do teto)
        _TODAS = pl.concat([pl.scan_parquet(V / f"{s}_candidate_accounts_v17{suf}.parquet").filter(c("company_id").is_in(companhias)).select(
            "canonical_id", "company_id", "document_key", "reference_date", "filing_version", "filing_date", "statement_type", "account_code", "consolidated",
        "start_date", "end_date", "analytic_value").collect() for s in ("basic", "legacy", "current")]).unique("canonical_id").partition_by("company_id", as_dict=True)
    contas = _TODAS.pop((empresa,), None)
    if contas is None:
        return {}, defaultdict(list)
    por_id = {r["canonical_id"]: r for r in contas.iter_rows(named=True)}
    proprios = defaultdict(list)
    for r in contas.filter((c("reference_date") == c("end_date")) & ~c("canonical_id").is_in(list(marcadas))).sort("filing_date", "filing_version").iter_rows(named=True):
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
lit = lambda x: ast.literal_eval(x) if isinstance(x, str) else x
mudancas, subs = [], []
for n_, empresa in enumerate([] if parte == "juntar" else companhias, 1):
    por_id, proprios = contas_da(empresa); print(n_, empresa, flush=True)
    cel, lfs = {}, {}
    for e in ("C", "D"):  # a linhagem (calculation_json) só é lida para as células que mudam e para os nós de substituição, abaixo do teto
        lf = lfs[e] = pl.scan_parquet(P[e][empresa])
        dif = c("deferred_cutoff").cast(pl.String) if "deferred_cutoff" in lf.collect_schema().names() else pl.lit(None, pl.String).alias("deferred_cutoff")
        cel[e] = lf.select(*K, "knowledge_date", dif, "value", "status", c("reasons").list.sort().list.join(",").alias("reasons")).collect()
    j = cel["C"].join(cel["D"], on=K, how="full", coalesce=True, suffix="_d")
    m = j.filter(~((c("value") == c("value_d")) | (c("value").is_null() & c("value_d").is_null())).fill_null(False)
                 | (c("status") != c("status_d")).fill_null(True) | ~((c("reasons") == c("reasons_d")) | (c("reasons").is_null() & c("reasons_d").is_null())).fill_null(False))
    lin = {}
    for e in ("C", "D"):
        f_ = lfs[e].join(m.lazy().select(K), on=K, how="semi").select(*K, "calculation_json").collect()
        for r_ in f_.iter_rows(named=True):
            lin.setdefault((r_["company_id"], r_["reference_date"], r_["variable"]), set()).update(
                p for i in set(HEX.findall(r_["calculation_json"] or "")) for p in prefixo_de.get(i, ()))
        del f_
    for r in m.iter_rows(named=True):
        cit = lin.get(tuple(r[k] for k in K), set())
        mudancas.append({**{k: r[k] for k in K}, **{k: r[k] for k in ("knowledge_date", "deferred_cutoff", "value", "status", "reasons", "knowledge_date_d", "deferred_cutoff_d", "value_d", "status_d", "reasons_d")},
                         "prefixos_citados": ",".join(sorted(cit)), "cita_antiga": any(p in ANTIGOS for p in cit)})
    dif = c("deferred_cutoff").cast(pl.String) if "deferred_cutoff" in lfs["D"].collect_schema().names() else pl.lit(None, pl.String).alias("deferred_cutoff")
    nos_d = lfs["D"].filter(c("calculation_json").str.contains("contradicted_zero_replaced_by_own_period")).select(*K, "knowledge_date", dif, "calculation_json").collect()
    for r in nos_d.iter_rows(named=True):
        corte = max(x for x in (r["knowledge_date"], r["deferred_cutoff"]) if x)
        for no in nos(json.loads(r["calculation_json"])):
            for t in lit(no["contradicted_zero_replaced_by_own_period"]):
                pz = prefixo_de.get(t["canonical_id"], set())
                z = por_id.get(t["canonical_id"])
                for g in lit(no.get("equivalent_candidates") or []):
                    w = por_id.get(g)
                    linha = {**{k: r[k] for k in K}, "corte": corte, "zero": t["canonical_id"], "prefixo_zero": ",".join(sorted(pz)), "doc_zero": t.get("document_key"), "ganhou": g}
                    if w is None or z is None:
                        subs.append({**linha, "classe": "nao_achado"}); continue
                    escopo = ""
                    if chave_conta(w)[1:4] != chave_conta(z)[1:4]:
                        # Mesma conta e janela no outro escopo (consolidado x individual): classificada como as demais, com sufixo _outro_escopo.
                        if chave_conta(w)[1:3] == chave_conta(z)[1:3] and chave_conta(w)[4:] == chave_conta(z)[4:]:
                            escopo = "_outro_escopo"
                        else:
                            subs.append({**linha, "classe": "outra_conta_no_no", "conta": f"{w['statement_type']} {w['account_code']} {'C' if w['consolidated'] else 'I'}",
                                         "janela": f"{w['start_date']}..{w['end_date']}", "doc_ganhou": w["document_key"]}); continue
                    ps = [p for p in proprios.get(chave_conta(z), []) if p["filing_date"] <= corte]
                    p = ps[-1] if ps else None
                    v = None if w["analytic_value"] is None else float(w["analytic_value"])
                    classe = ("proprio_periodo" if w["reference_date"] == w["end_date"] else ("outro_zero_nao_marcado" if v == 0 else "outro_documento")) + escopo
                    subs.append({**linha, "classe": classe, "conta": f"{w['statement_type']} {w['account_code']} {'C' if w['consolidated'] else 'I'}",
                                 "janela": f"{w['start_date']}..{w['end_date']}", "doc_ganhou": w["document_key"], "entrega_ganhou": w["filing_date"], "valor_ganhou": v,
                                 "doc_proprio": p["document_key"] if p else None, "valor_proprio": None if p is None or p["analytic_value"] is None else float(p["analytic_value"])})
    del cel, j, m, por_id, proprios, nos_d, lin
if parte and parte != "juntar":
    tag = parte.replace("/", "de")
    pl.DataFrame(mudancas, infer_schema_length=None).write_csv(saida / f"celulas_{visao}_C_para_D_parte{tag}.csv")
    pl.DataFrame(subs, infer_schema_length=None).write_csv(saida / f"substituicoes_{visao}_D_parte{tag}.csv")
    print("parte", parte, len(companhias), "companhias", len(mudancas), "células", len(subs), "pares"); sys.exit(0)
if parte == "juntar":
    ler = lambda nome: pl.concat([pl.read_csv(f, infer_schema_length=0) for f in sorted(saida.glob(f"{nome}_parte*.csv"))], how="diagonal_relaxed")
    mu = ler(f"celulas_{visao}_C_para_D").with_columns(c("cita_antiga") == "true")
    su = ler(f"substituicoes_{visao}_D").with_columns(c("valor_ganhou").cast(pl.Float64), c("valor_proprio").cast(pl.Float64))
    companhias = todas
else:
    mu = pl.DataFrame(mudancas, infer_schema_length=None)
    su = pl.DataFrame(subs, infer_schema_length=None)
mu = mu.with_columns(c("prefixos_citados").fill_null(""))
su = su.with_columns(c("prefixo_zero").fill_null(""))
mu.write_csv(saida / f"celulas_{visao}_C_para_D.csv")
su.write_csv(saida / f"substituicoes_{visao}_D.csv")
novas = su.filter(c("prefixo_zero").str.contains("COMPARATIVE|WINDOW"))
u = novas.filter(~c("classe").is_in(["nao_achado", "outra_conta_no_no"])).unique(["company_id", "reference_date", "variable", "zero", "ganhou"])
outro = u.filter(~c("classe").str.starts_with("proprio_periodo"))
dif = outro.filter(c("valor_proprio").is_not_null() & (c("valor_ganhou") != c("valor_proprio"))).with_columns((c("valor_ganhou") - c("valor_proprio")).abs().alias("dif"))
vn = lambda x: x.filter(c("value").is_not_null() & c("value_d").is_null()).height
res = {"visao": visao, "companhias": len(companhias),
       "C_para_D": {"mudam": mu.height, "citam_prefixo_antigo": mu.filter(c("cita_antiga")).height, "fora": mu.filter(~c("cita_antiga")).height,
                    "fora_por_prefixos_citados": dict(mu.filter(~c("cita_antiga")).group_by("prefixos_citados").len().iter_rows()),
                    "vira_na": vn(mu), "sai_de_na": mu.filter(c("value").is_null() & c("value_d").is_not_null()).height,
                    "valor_muda": mu.filter(c("value").is_not_null() & c("value_d").is_not_null() & (c("value") != c("value_d"))).height,
                    "por_companhia": dict(mu.group_by("company_id").len().sort("len", descending=True).iter_rows()),
                    "por_prefixo_citado": {p: mu.filter(c("prefixos_citados").str.contains(p)).height for p in (*ANTIGOS, "MECHANICAL_ZERO_CONTRADICTED_")},
                    "na_documented_window_not_reported_em_D": mu.filter(c("value_d").is_null() & c("reasons_d").str.contains("documented_window_not_reported")).height},
       "substituicoes_D_prefixo_antigo": {"pares": novas.height, "pares_por_classe": dict(novas.group_by("classe").len().iter_rows()),
                                          "celulas": u.select(K).unique().height, "celulas_por_classe": {k: u.filter(c("classe") == k).select(K).unique().height for k in sorted(u["classe"].unique().to_list())},
                                          "outro_valor_diferente_do_proprio": dif.select(K).unique().height,
                                          "maior_diferenca": dif.sort("dif").row(-1, named=True) if dif.height else None,
                                          "outro_sem_proprio_no_corte": outro.filter(c("doc_proprio").is_null()).select(K).unique().height,
                                          "por_prefixo": dict(u.group_by("prefixo_zero").len().iter_rows()),
                                          "por_companhia": dict(u.select("company_id", *K[1:]).unique().group_by("company_id").len().sort("len", descending=True).iter_rows()),
                                          "por_documento_que_ficou_outro": dict(outro.group_by("doc_ganhou").len().sort("len", descending=True).head(30).iter_rows())}}
(saida / f"comparacao_{visao}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")
print(json.dumps({k: ({a: b for a, b in v.items() if not a.startswith("por_") and a != "maior_diferenca"} if isinstance(v, dict) else v) for k, v in res.items()}, ensure_ascii=False, indent=1, default=str))
