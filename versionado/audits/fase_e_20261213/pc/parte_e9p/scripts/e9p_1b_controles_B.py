"""E9p, passo 1b: os controles dos estados B e B′, isto é, os controles do estado A (passo 1a, regras curadas do master 4762f8f) refeitos com as regras
curadas do PR 109 (3422548), como o preparo faz (marketdata.live.vintage.refreshed_controls, código do 3422548): old = controles A, registro = regras do
4762f8f, regras = as do 3422548. As regras que mudam são só as 4.937 MECHANICAL_COMPARATIVE_COPY_, nos 22 documentos da E9o.

As linhas liberadas desses 22 documentos vêm dos accounting_released das rodadas (passo 0), não dos zips: 7 são versões anteriores de um documento, que
os zips dos dados abertos não trazem com linhas (só a última versão de cada documento tem linhas), e os ITR de 2011 a 2019 nem estão na safra de
07/12/2026 (ITR 2020 a 2026). A prova do próprio refreshed_controls vale para cada documento: as linhas, com as regras do registro, devolvem os
controles A coluna a coluna, e só então o documento é refeito com as regras novas.
Rodar com o código do 3422548 (PYTHONPATH no worktree dele) e MARKETDATA_ROOT na pasta do projeto (dados e catálogo da v17, que é só local).
Uso: python e9p_1b_controles_B.py <worktree 3422548> <controles A> <linhas_liberadas.json> <saida>"""
import json, subprocess, sys
from pathlib import Path
import polars as pl
import marketdata
code, controlsA, liberadas, out = Path(sys.argv[1]), Path(sys.argv[2]), json.loads(Path(sys.argv[3]).read_text("utf8")), Path(sys.argv[4])
assert Path(marketdata.__file__).resolve().parents[1] == code.resolve(), marketdata.__file__
assert subprocess.run(["git", "-C", str(code), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.startswith("3422548")
from marketdata.live import ingest, vintage
from marketdata.utils.paths import project_root, localizar_texto
c = pl.col
PREFIX = "MECHANICAL_COMPARATIVE_COPY_"
V = Path("C:/motor_execucoes/vivo_rodada5")
proj = project_root()
rules = vintage.curated_rules(code)                 # as do 3422548
ledger = vintage.applied_ledger(controlsA)          # as do 4762f8f, gravadas no passo 1a
assert ledger is not None
# o catálogo da v17 (só local) e as regras copiadas para a primeira versão da RAD, como o preparo; as regras curadas vêm todas de ``rules``
catalog = json.loads((proj / vintage.CATALOG).read_text("utf8"))
catalog = catalog | {"rules": catalog["rules"] + vintage.first_version_rules(V / "insumos/account_controls_reviewed_v12.parquet")}
assert not {r["rule_id"] for r in catalog["rules"]} & {r["rule_id"] for r in rules}
novas = [r for r in rules if r["rule_id"].startswith(PREFIX)]
assert len(novas) == 4937, len(novas)
dig = {r["rule_id"]: vintage.rule_digest(r) for r in ledger}
mudadas = [r for r in rules if dig.get(r["rule_id"]) != vintage.rule_digest(r)]
assert {r["rule_id"] for r in mudadas} == {r["rule_id"] for r in novas}, "há regra mudada além das da cópia"
assert set(dig) <= {r["rule_id"] for r in rules}, "regra do registro sumiu"
pit = json.loads((V / "configs/run_pit.json").read_text("utf8"))
runs = {"pit": pit, "restated": json.loads((V / "configs/run_restated.json").read_text("utf8"))}
basic_config = json.loads(Path(localizar_texto(next(s["config"] for s in pit["stages"] if s["engine"] == "basic"), proj)).read_text("utf8"))
allowance = json.loads(Path(localizar_texto(pit["comparability_policy"], proj)).read_text("utf8"))["comparison_allowance"]
assert vintage.ledger_policy(controlsA) == ingest.control_policy(), "política dos controles mudou"
known = vintage.known_documents([localizar_texto(runs[v]["documents"], proj) for v in runs])
stale = sorted(vintage.stale_documents(rules, ledger, known))
docs = sorted({vintage.rule_document(r) for r in novas})
fora = sorted(set(docs) - set(stale))
print("documentos a refazer", len(stale), "documentos da cópia", len(docs), "fora da rodada5", fora, flush=True)
assert set(stale) <= set(docs)
rows, origem = {}, {}
for d, v in stale:
    achados = liberadas["achados"][f"{d} v{v}"]
    assert len(achados) == 1, achados
    f = proj / achados[0]["arquivo"]
    part = pl.read_parquet(f).filter((c("document_id").cast(pl.String) == d) & (c("filing_version").cast(pl.Int64) == v)).with_columns(c("document_id").cast(pl.String))
    rows[(d, v)] = part
    origem[f"{d} v{v}"] = {"arquivo": achados[0]["arquivo"], "linhas": part.height}
old = pl.read_parquet(controlsA)
new, receipt = vintage.refreshed_controls(old, rows, catalog, rules, ledger, basic_config, allowance, None)
out.mkdir(parents=True, exist_ok=True)
new.write_parquet(out / controlsA.name)
vintage.write_ledger(out, rules)
alcance = {r["match"]["canonical_id"] for r in novas}
mudou = old.join(new, on="canonical_id", how="full", coalesce=True, suffix="_n").filter(
    ~((c("treatment_timeline") == c("treatment_timeline_n")) & (c("raw_quality_status") == c("raw_quality_status_n")) & (c("raw_analytic_value") == c("raw_analytic_value_n"))).fill_null(False))
marcadas = new.filter(c("treatment_timeline").str.contains(PREFIX))
res = {"codigo": "3422548", "controles_A": str(controlsA), "regras_novas": len(novas), "documentos_da_copia": len(docs), "documentos_refeitos": len(stale),
       "documentos_fora_da_rodada5": [f"{d} v{v}" for d, v in fora],
       "controles": {"antes": old.height, "depois": new.height}, "linhas_que_mudam": mudou.height,
       "linhas_que_mudam_fora_do_alcance": mudou.filter(~c("canonical_id").is_in(list(alcance))).height,
       "linhas_marcadas_pela_regra_nova": marcadas.height, "alcance_das_regras": len(alcance),
       "alcance_sem_marca": sorted(alcance - set(marcadas["canonical_id"]))[:20],
       "estados_do_recibo": {k: v["estado"] for k, v in receipt.items()}, "origem": origem}
(out / "controles_e9p_B.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")
print(json.dumps({k: v for k, v in res.items() if k not in ("origem",)}, ensure_ascii=False, indent=1, default=str))
if res["linhas_que_mudam_fora_do_alcance"]:
    mudou.filter(~c("canonical_id").is_in(list(alcance))).write_csv(out / "controles_mudam_fora_do_alcance.csv")
