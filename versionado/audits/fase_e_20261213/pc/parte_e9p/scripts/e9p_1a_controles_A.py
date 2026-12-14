"""E9p, passo 1a (cópia do e9j_1_controles.py da E9j, com o código do master 4762f8f, cujo regras_curadas.json é igual ao do 70cc903): os controles do estado A.
E9j, passo 1: os controles da rodada5 refeitos com as regras curadas do PR 107 (70cc903), como o preparo faz (marketdata.live.vintage.refreshed_controls):
para cada documento que uma regra curada nova alcança, as linhas liberadas vêm do zip dos dados abertos da CVM que tem aquela versão (passo 0); os controles
antigos têm de sair iguais com as regras do registro da rodada5 (prova do próprio refreshed_controls), e só então o documento é refeito com as regras novas.
Rodar com o código do 70cc903 (cwd no worktree dele) e MARKETDATA_ROOT na pasta do projeto (dados).
Uso: python e9j_1_controles.py <worktree 70cc903> <zips_documentos.json> <saida>"""
import json, sys
from pathlib import Path
import polars as pl
import marketdata
assert Path(marketdata.__file__).resolve().parents[1] == Path('C:/motor_execucoes/wt_e9p_antes').resolve(), marketdata.__file__  # PYTHONPATH no worktree do 70cc903
from marketdata.live import ingest, vintage
from marketdata.utils.paths import project_root, localizar_texto
c = pl.col
code, zips, out = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text("utf8")), Path(sys.argv[3])
V = Path("C:/motor_execucoes/vivo_rodada5")
controls = V / "insumos/account_controls_reviewed_v12.parquet"
proj = project_root()
rules = vintage.curated_rules(code)                       # as regras do 70cc903
ledger = vintage.applied_ledger(controls)                 # as da rodada5
catalog = vintage.release_catalog(proj)
catalog = catalog | {"rules": catalog["rules"] + vintage.first_version_rules(controls)}
novas = [r for r in rules if r["rule_id"].startswith("MECHANICAL_ZERO_CONTRADICTED_")]
assert len(novas) == 2184, len(novas)
ids_led = {r["rule_id"] for r in ledger}
assert ids_led <= {r["rule_id"] for r in rules}, "regra do registro da rodada5 sumiu"
mudadas = [r for r in rules if r["rule_id"] not in ids_led or vintage.rule_digest(r) != vintage.rule_digest(next(x for x in ledger if x["rule_id"] == r["rule_id"]))]
assert {r["rule_id"] for r in mudadas} == {r["rule_id"] for r in novas}, "há regra mudada além das novas"
pit = json.loads((V / "configs/run_pit.json").read_text("utf8"))
runs = {"pit": pit, "restated": json.loads((V / "configs/run_restated.json").read_text("utf8"))}
basic_config = json.loads(Path(localizar_texto(next(s["config"] for s in pit["stages"] if s["engine"] == "basic"), proj)).read_text("utf8"))
allowance = json.loads(Path(localizar_texto(pit["comparability_policy"], proj)).read_text("utf8"))["comparison_allowance"]
policy = vintage.ledger_policy(controls)
assert policy == ingest.control_policy(), "política dos controles mudou"
known = vintage.known_documents([runs[v]["documents"] for v in runs])
stale = sorted(vintage.stale_documents(rules, ledger, known))
fora = sorted({vintage.rule_document(r) for r in novas} - set(stale))
print("documentos a refazer", len(stale), "regras novas em documento fora da rodada", fora, flush=True)
# só as companhias dos documentos a refazer: o parser lê do zip só os códigos CVM delas (o teto de 4 GB não comporta o ano inteiro da seleção);
# as linhas de um documento não dependem das outras companhias
targets = {r["match"]["company_id"] for r in rules if vintage.rule_document(r) in set(stale)}
assert targets <= set(pl.read_parquet(proj / ingest.SELECTION)["company_id"].to_list())
reference = ingest.load_reference(proj, targets)
por_zip = {}
for k in stale:
    z = zips["achados"][f"{k[0]} v{k[1]}"][-1]
    por_zip.setdefault(z["zip"], []).append(k)
rows, origem = {}, {}
cache = out / "linhas_zip"
if cache.exists():
    for f in sorted(cache.glob("*.parquet")):
        d, v = f.stem.split("_v"); rows[(d, int(v))] = pl.read_parquet(f)
    origem = json.loads((cache / "origem.json").read_text("utf8"))
    por_zip = {}
for z, keys in sorted(por_zip.items()):
    stem = Path(z).stem  # itr_cia_aberta_2011
    kind, year = stem.split("_")[0], int(stem[-4:])
    frame = ingest.treat(Path(z), kind, year, reference, f"{year}-01-01", f"{year}-12-31")
    for k in keys:
        part = frame.filter((c("document_id").cast(pl.String) == k[0]) & (c("filing_version").cast(pl.Int64) == k[1])).with_columns(c("document_id").cast(pl.String))
        rows[k] = part
        origem[f"{k[0]} v{k[1]}"] = {"zip": z, "linhas": part.height}
    del frame
    print(stem, len(keys), flush=True)
if not cache.exists():
    cache.mkdir(parents=True)
    for (d, v), f in rows.items():
        f.write_parquet(cache / f"{d}_v{v}.parquet")
    (cache / "origem.json").write_text(json.dumps(origem, ensure_ascii=False, indent=1), "utf8")
old = pl.read_parquet(controls)
# 110237 v1 (BR_CVM_000701, ITR 3T21): o zip não devolve um aviso que a rodada5 tem numa linha que as regras novas não alcançam (DRE 3.11 do 3T20,
# control_warnings "income_attribution_unresolved_total_supported_by_same_document_dre"; diagnóstico em e9j_1b). Esse documento é refeito à parte:
# prova-se que a única diferença entre o zip com as regras da rodada5 e os controles da rodada5 é essa linha, que as regras novas não a mudam, e só as
# linhas que as regras novas alcançam (ou que passam a ser tocadas) entram com o valor refeito; as outras ficam como na rodada5.
ESPECIAL = ("110237", 1)
new, receipt = vintage.refreshed_controls(old, {k: v for k, v in rows.items() if k != ESPECIAL}, catalog, rules, ledger, basic_config, allowance, None)
v17 = [r for r in catalog["rules"] if r["rule_id"] not in {x["rule_id"] for x in rules}]
curF = ingest.accounting_controls(rows[ESPECIAL], catalog | {"rules": v17 + rules}, basic_config, allowance)
befF = ingest.accounting_controls(rows[ESPECIAL], catalog | {"rules": v17 + ledger}, basic_config, allowance)
cur, bef = (f.select(old.columns).cast(old.schema) for f in (curF, befF))
ex = old.filter(c("canonical_id").is_in(cur["canonical_id"].to_list()))
iguais = lambda a, b: a.join(b, on="canonical_id", suffix="_b").filter((c("treatment_timeline") != c("treatment_timeline_b")) | (c("raw_analytic_value") != c("raw_analytic_value_b")) | (c("raw_quality_status") != c("raw_quality_status_b")))["canonical_id"].to_list()
dif_prova = iguais(ex, bef)
alc = [r["match"]["canonical_id"] for r in rules if vintage.rule_document(r) == ESPECIAL and r["rule_id"].startswith("MECHANICAL_ZERO_CONTRADICTED_")]
assert dif_prova == ["ee5d531f4c1f7e4a4e217db10a4a36081d769370749df340de8a2126794ddef6"] and not set(dif_prova) & set(alc), dif_prova
assert not iguais(cur.filter(c("canonical_id").is_in(dif_prova)), bef), "as regras novas mudam a linha do aviso"
assert not befF.filter(vintage.touched() & ~c("canonical_id").is_in(ex["canonical_id"].to_list())).height
mudam = set(iguais(cur, bef)) | set(curF.filter(vintage.touched() & ~c("canonical_id").is_in(ex["canonical_id"].to_list()))["canonical_id"].to_list())
assert mudam == set(alc), (len(mudam), len(alc))
new = pl.concat([new.filter(~c("canonical_id").is_in(list(mudam))), cur.filter(c("canonical_id").is_in(list(mudam)))]).sort("canonical_id")
assert not new["canonical_id"].is_duplicated().any()
receipt["110237 v1"] = {"estado": "refeito_a_parte", "linhas_que_mudam": len(mudam), "diferenca_da_prova": dif_prova,
                        "motivo": "aviso income_attribution_unresolved_total_supported_by_same_document_dre na rodada5 e não no zip, em linha fora do alcance das regras novas"}
out.mkdir(parents=True, exist_ok=True)
new.write_parquet(out / controls.name)
vintage.write_ledger(out, rules)
# conferências
fora_dos_docs = old.join(new, on="canonical_id", how="full", coalesce=True, suffix="_n")
ids_docs = set(new.filter(c("canonical_id").is_in([]))["canonical_id"])  # placeholder
alcance = {r["match"]["canonical_id"] for r in novas}
mudou = old.join(new, on="canonical_id", how="full", coalesce=True, suffix="_n").filter(
    ~((c("treatment_timeline") == c("treatment_timeline_n")) & (c("raw_quality_status") == c("raw_quality_status_n")) & (c("raw_analytic_value") == c("raw_analytic_value_n"))).fill_null(False))
marcadas = new.filter(c("treatment_timeline").str.contains("MECHANICAL_ZERO_CONTRADICTED_"))
linhas = pl.read_csv(Path(__file__).resolve().parents[2] / "parte_e9i/e9h_linhas.csv", infer_schema_length=0)
res = {"codigo": "4762f8f", "regras_novas": len(novas), "documentos_refeitos": len(stale), "regras_em_documento_fora_da_rodada": [f"{d} v{v}" for d, v in fora],
       "controles": {"antes": old.height, "depois": new.height}, "linhas_que_mudam": mudou.height,
       "linhas_que_mudam_fora_do_alcance": mudou.filter(~c("canonical_id").is_in(list(alcance))).height,
       "linhas_marcadas_pela_regra_nova": marcadas.height, "alcance_das_regras": len(alcance),
       "alcance_sem_marca": sorted(alcance - set(marcadas["canonical_id"]))[:20],
       "e9h_linhas": linhas.height, "e9h_linhas_no_alcance": linhas.filter(c("canonical_id").is_in(list(alcance))).height,
       "origem": origem, "recibo": receipt}
(out / "controles_e9p_A.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")
print(json.dumps({k: v for k, v in res.items() if k not in ("origem", "recibo")}, ensure_ascii=False, indent=1, default=str))
mudou.filter(~c("canonical_id").is_in(list(alcance))).write_csv(out / "controles_mudam_fora_do_alcance.csv") if mudou.filter(~c("canonical_id").is_in(list(alcance))).height else None
