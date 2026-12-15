"""E9l, passo 5 (o passo 6 da E9k, em D): toda célula que fica NA com documented_window_not_reported no estado D, nas 65 companhias, conferida
uma a uma. Na linhagem, cada zero excluído (excluded_source_placeholders) diz a conta, a janela, o documento e as regras; procura nas contas
candidatas (basic, legacy e current da rodada5) a linha do próprio período (mesma companhia, demonstração, conta, escopo e janela, data de
referência = fim da janela) entregue até o corte efetivo (o maior entre knowledge_date e deferred_cutoff).
Causa: same_doc (a variável só usa o mesmo documento); regra_fora_da_chave (o zero excluído tem regra sem nenhum dos três prefixos da chave de D);
sem_proprio_mesmo_escopo_com_proprio_outro_escopo (zero da chave sem linha do próprio período no escopo dele, mas com linha do próprio período no outro escopo);
sem_proprio_periodo; tem_proprio_periodo (zero da chave com linha do próprio período e célula NA: defeito a explicar); sem_zero_na_linhagem.
Uso: python e9l_5_na.py <pasta e9l> <pit|restated>"""
import json, sys
from collections import defaultdict
from pathlib import Path
import polars as pl
c = pl.col
base, visao = Path(sys.argv[1]), sys.argv[2]
saida = base / "comparacao"
K = ["company_id", "reference_date", "variable"]
CHAVE = ("MECHANICAL_ZERO_CONTRADICTED_", "MECHANICAL_ZERO_COMPARATIVE_", "MECHANICAL_ZERO_WINDOW_")
def partes(e):
    """As partições integradas de cada companhia: as da própria regeneração quando ela terminou (analytical_long gravado), senão as do passo 4."""
    out = {}
    for lote in sorted((base / "estados").glob(f"{e}_{visao}_l*")):
        proprias = lote / "regeneracao/integration_partitions"
        pasta = proprias if (lote / "regeneracao/analytical_long.parquet").exists() else base / "integracao" / lote.name / "integration_partitions"
        for f in pasta.glob("BR_CVM_*.parquet"):
            assert f.stem not in out; out[f.stem] = f
    return out
P = partes("D")
companhias = sorted(P)
V = Path("C:/motor_execucoes/vivo_rodada5/insumos"); suf = "" if visao == "pit" else "_reapresentado"
ck = lambda r: (r["company_id"], r["statement_type"], r["account_code"], r["consolidated"], r["start_date"], r["end_date"])
marcadas = set(pl.read_csv(base / "linhas_marcadas_por_prefixo.csv")["canonical_id"].to_list())
_TODAS = None
def contas_da(empresa):
    """Contas candidatas de uma companhia; próprio período = linha com data de referência no fim da janela e sem marca MECHANICAL_ZERO_
    (a linha zero marcada no próprio documento, janela zerada da v17, não é prova do próprio período)."""
    global _TODAS
    if _TODAS is None:  # uma leitura só, em DataFrame (dicionários só da companhia da vez, para ficar abaixo do teto)
        _TODAS = pl.concat([pl.scan_parquet(V / f"{s}_candidate_accounts_v17{suf}.parquet").filter(c("company_id").is_in(companhias)).select(
            "canonical_id", "company_id", "document_key", "reference_date", "filing_version", "filing_date", "statement_type", "account_code", "consolidated", "start_date", "end_date", "analytic_value").collect()
            for s in ("basic", "legacy", "current")]).unique("canonical_id").partition_by("company_id", as_dict=True)
    contas = _TODAS.pop((empresa,), None)
    if contas is None:
        return {}, defaultdict(list)
    por_id = {r["canonical_id"]: r for r in contas.iter_rows(named=True)}
    proprios = defaultdict(list)
    for r in contas.filter((c("reference_date") == c("end_date")) & ~c("canonical_id").is_in(list(marcadas))).sort("filing_date", "filing_version").iter_rows(named=True):
        proprios[ck(r)].append(r)
    return por_id, proprios
def zeros(o, out):
    if isinstance(o, dict):
        out.extend(o.get("excluded_source_placeholders") or [])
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
for empresa in companhias:
    por_id, proprios = contas_da(empresa)
    lf = pl.scan_parquet(P[empresa])
    dif = c("deferred_cutoff").cast(pl.String) if "deferred_cutoff" in lf.collect_schema().names() else pl.lit(None, pl.String).alias("deferred_cutoff")
    f = lf.filter(c("value").is_null() & c("reasons").list.contains("documented_window_not_reported")).select(*K, "knowledge_date", dif, "integration_source", "calculation_json").collect()
    for r in f.iter_rows(named=True):
        corte = max(x for x in (r["knowledge_date"], r["deferred_cutoff"]) if x)
        det = []
        for z in {z["canonical_id"]: z for z in zeros(json.loads(r["calculation_json"]), [])}.values():
            regras = z.get("applied_rule_ids") or []
            na_chave = bool(regras) and all(str(i).startswith(CHAVE) for i in regras)
            m = por_id.get(z["canonical_id"])
            ps = [p for p in proprios.get(ck(m), []) if p["filing_date"] <= corte] if m else []
            # Mesmo conta e janela no outro escopo (consolidado x individual), do próprio período, sem marca, entregue até o corte.
            k2 = None if m is None else (m["company_id"], m["statement_type"], m["account_code"], not m["consolidated"], m["start_date"], m["end_date"])
            ps2 = [p for p in proprios.get(k2, []) if p["filing_date"] <= corte] if m else []
            det.append({"zero": z["canonical_id"][:12], "doc_zero": z.get("document_key"), "janela": f"{z.get('start_date')}..{z.get('end_date')}",
                        "prefixos": ",".join(sorted({str(i)[:len(p)] for i in regras for p in CHAVE if str(i).startswith(p)} | {"outra:" + str(i)[:30] for i in regras if not str(i).startswith(CHAVE)})),
                        "na_chave": na_chave, "conta": None if m is None else f"{m['statement_type']} {m['account_code']} {'C' if m['consolidated'] else 'I'}",
                        "doc_proprio": ps[-1]["document_key"] if ps else None, "valor_proprio": None if not ps or ps[-1]["analytic_value"] is None else str(ps[-1]["analytic_value"]),
                        "doc_proprio_outro_escopo": ps2[-1]["document_key"] if ps2 else None,
                        "valor_proprio_outro_escopo": None if not ps2 or ps2[-1]["analytic_value"] is None else str(ps2[-1]["analytic_value"])})
        if "same_doc" in r["variable"]:
            causa = "same_doc"
        elif not det:
            causa = "sem_zero_na_linhagem"
        elif any(d["na_chave"] and d["doc_proprio"] for d in det):
            causa = "tem_proprio_periodo"
        elif all(not d["na_chave"] for d in det):
            causa = "regra_fora_da_chave"
        elif any(d["na_chave"] and d["doc_proprio_outro_escopo"] for d in det):
            causa = "sem_proprio_mesmo_escopo_com_proprio_outro_escopo"
        else:
            causa = "sem_proprio_periodo"
        linhas.append({**{k: r[k] for k in K}, "origem": r["integration_source"], "corte": corte, "causa": causa, "zeros": json.dumps(det, ensure_ascii=False)})
    del f
out = pl.DataFrame(linhas, infer_schema_length=None)
out.write_csv(saida / f"na_em_D_{visao}_causas.csv")
res = {"celulas": out.height, "por_causa": dict(out.group_by("causa").len().iter_rows()),
       "por_causa_companhia": {f"{a}|{b}": n for a, b, n in out.group_by("causa", "company_id").len().sort("causa", "company_id").iter_rows()},
       "tem_proprio_periodo": out.filter(c("causa") == "tem_proprio_periodo").select(*K, "zeros").head(50).rows(),
       "outro_escopo_exemplos": out.filter(c("causa") == "sem_proprio_mesmo_escopo_com_proprio_outro_escopo").select(*K, "zeros").head(20).rows()}
(saida / f"na_em_D_{visao}_causas.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf8")
print(json.dumps({k: v for k, v in res.items() if k != "por_causa_companhia"}, ensure_ascii=False, indent=1)[:4000])
