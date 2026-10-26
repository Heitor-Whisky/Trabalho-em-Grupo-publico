"""Painel contábil v15.1 (resposta à auditoria independente da v15, data/audits/auditoria_independente_v15_20261026): os insumos da v15
menos as versões do RAD que não podem ser a informação de uma formação. Nada da v15 é editado.

Executar da raiz: python data/audits/v15_1_20261026/preparar_v15_1.py
Parte dos produtos de data/audits/v15_20261024/preparar_v15.py anexos (contas candidatas, documentos, controles, catálogos, políticas e
configurações) e tira, das contas candidatas e do inventário de documentos, as versões do RAD (as que a v15 acrescentou aos documentos
da v12, fora a DFP 2026) que (marketdata/sources/cvm/version_selection.py):
- foram substituídas por uma versão posterior do mesmo documento entregue até a primeira data de formação depois da sua entrega
  (calendário da formação v15): nenhuma formação a teve como a última versão, e a posterior entra na mesma formação (Iochpe-Maxion ITR
  1T23 v1 e Coelce ITR 3T21 v1, os dois casos da auditoria);
- trazem um trimestre que não fecha com o próprio acumulado menos o acumulado anterior conhecido na entrega, numa linha (lucro 3.11 ou
  receita 3.01 da DRE) que a versão seguinte corrige e fecha, com o mesmo acumulado: erro evidenciado no próprio documento (o precedente
  das 283 versões com valores 1000 vezes fora, aprovado em 25/10/2026).
As demais versões substituídas depois da primeira formação ficam: foram a informação das formações em que eram a última versão (revisão
legítima, convenção do valor como primeiro divulgado; o reapresentado está no painel reapresentado).
Saídas nesta pasta: {basic,legacy,current}_candidate_accounts_v15_1.parquet, documents_v15_1.parquet, as configurações das etapas
(*_config_v15_1.json) e das rodadas (configs/: PIT e ICPC 09; o reapresentado da v15 é reaproveitado, as versões do RAD não entram nele),
versoes_fora_v15_1.csv (uma linha por versão tirada, com a regra, a versão que fica e as datas) e preparar_v15_1.json (recibo).
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from marketdata.sources.cvm.version_selection import formation_calendar, self_evident_quarter_errors, superseded_before_first_formation  # noqa: E402
from marketdata.utils.files import compute_file_sha256  # noqa: E402

V15 = ROOT / "data/audits/v15_20261024"
V12 = ROOT / "data/audits/v12_20261016"
DFP26 = ROOT / "data/research/round18/contabil_dfp_2026/accounting_released"
FORMATION = ROOT / "data/audits/formacao_v15_20261024/formacao_v15.json"
EXEC = Path("C:/motor_execucoes/v15_1_20261026")
CONFIGS = OUT / "configs"
STAGES = ("basic", "legacy", "current")


def rad_keys(docs):
    """The RAD versions: the v15 documents that are neither v12 documents nor DFP 2026 documents."""
    old = set(pl.read_parquet(V12 / "documents_v12.parquet", columns=["document_key"])["document_key"])
    dfp26 = set(pl.concat([pl.read_parquet(f, columns=["company_id", "document_type", "reference_date", "filing_version", "document_id"])
                           for f in sorted(DFP26.glob("*.parquet"))]).select(
        pl.concat_str([pl.col("company_id"), pl.col("document_type"), pl.col("reference_date").cast(pl.String).str.slice(0, 10),
                       pl.col("filing_version").cast(pl.String), pl.col("document_id").cast(pl.String)], separator="|"))
        .to_series().to_list())
    return set(docs["document_key"]) - old - dfp26


def income_lines():
    """Quarter and year-to-date lines (DRE 3.11 and 3.01, exercise ÚLTIMO) of every document, from the v15 candidate accounts."""
    frames = [pl.scan_parquet(V15 / f"{s}_candidate_accounts_v15.parquet").filter(
        (pl.col("statement_type") == "DRE") & pl.col("account_code").is_in(["3.11", "3.01"]) & (pl.col("exercise_order") == "ÚLTIMO")).select(
        "document_key", "consolidated", "account_code", pl.col("start_date").cast(pl.String), pl.col("end_date").cast(pl.String),
        pl.col("analytic_value").cast(pl.Float64).alias("value"), pl.when(pl.col("scale") == "MIL").then(1000.0).otherwise(1.0).alias("unit"))
        for s in STAGES]
    return pl.concat(frames).unique(["document_key", "consolidated", "account_code", "start_date", "end_date"]).collect()


def excluded_versions(docs):
    form = json.loads(FORMATION.read_text("utf8"))
    calendar = formation_calendar(form["formation_start"], form["formation_end"])
    rad = rad_keys(docs)
    versions = docs.select("document_key", "company_id", "document_type", pl.col("reference_date").cast(pl.String).str.slice(0, 10),
                           "filing_version", pl.col("filing_date").cast(pl.String))
    timing = superseded_before_first_formation(versions, calendar).filter(pl.col("document_key").is_in(sorted(rad)))
    left = versions.filter(~pl.col("document_key").is_in(timing["document_key"].to_list()))
    later = left.join(left.select("company_id", "document_type", "reference_date", pl.col("filing_version").alias("_v")),
                      on=["company_id", "document_type", "reference_date"]).filter(pl.col("_v") > pl.col("filing_version"))
    candidates = sorted(set(later["document_key"]) & rad)
    errors = self_evident_quarter_errors(left, income_lines(), candidates)
    rows = [dict(document_key=r["document_key"], regra="substituida_antes_da_primeira_formacao", versao_que_fica=r["successor"],
                 entrega=r["filing_date"], entrega_da_que_fica=r["successor_filing_date"], primeira_formacao=r["first_formation"], evidencia=None)
            for r in timing.iter_rows(named=True)]
    for key, g in errors.group_by("document_key", maintain_order=True):
        rows.append(dict(document_key=key[0], regra="erro_evidenciado_no_proprio_documento", versao_que_fica=g["successor"][0],
                         entrega=versions.filter(pl.col("document_key") == key[0])["filing_date"][0][:10],
                         entrega_da_que_fica=versions.filter(pl.col("document_key") == g["successor"][0])["filing_date"][0][:10],
                         primeira_formacao=None, evidencia="; ".join(
                             f"{'consolidado' if r['consolidated'] else 'individual'} {r['account_code']}: trimestre {r['quarter']:.0f}, acumulado "
                             f"{r['year_to_date']:.0f} menos o anterior {r['previous_year_to_date']:.0f} ({r['previous_document']}) = "
                             f"{r['year_to_date'] - r['previous_year_to_date']:.0f}; versão seguinte {r['successor_quarter']:.0f}" for r in g.iter_rows(named=True))))
    return pl.DataFrame(rows, infer_schema_length=None).sort("document_key"), calendar, len(candidates)


def retarget(cfg, replace):
    """The config with each listed path replaced (whole values only)."""
    if isinstance(cfg, dict):
        return {k: retarget(v, replace) for k, v in cfg.items()}
    if isinstance(cfg, list):
        return [retarget(v, replace) for v in cfg]
    return replace.get(cfg, cfg) if isinstance(cfg, str) else cfg


def main():
    docs = pl.read_parquet(V15 / "documents_v15.parquet")
    out, calendar, tested = excluded_versions(docs)
    gone = set(out["document_key"])
    out.write_csv(OUT / "versoes_fora_v15_1.csv")
    receipt = {"versoes_fora": dict(out.group_by("regra").len().iter_rows()), "versoes_testadas_como_erro": tested,
               "formacoes_do_calendario": [calendar[0], calendar[-1], len(calendar)]}
    replace = {}
    documents = docs.filter(~pl.col("document_key").is_in(sorted(gone)))
    target = OUT / "documents_v15_1.parquet"
    documents.write_parquet(target)
    replace[str(V15 / "documents_v15.parquet")] = str(target)
    receipt["documentos"] = dict(v15=docs.height, v15_1=documents.height, sha256=compute_file_sha256(target))
    receipt["contas"] = {}
    for s in STAGES:
        source = V15 / f"{s}_candidate_accounts_v15.parquet"
        a = pl.read_parquet(source)
        b = a.filter(~pl.col("document_key").is_in(sorted(gone)))
        target = OUT / f"{s}_candidate_accounts_v15_1.parquet"
        b.write_parquet(target)
        replace[str(source)] = str(target)
        receipt["contas"][s] = dict(v15=a.height, v15_1=b.height, sha256=compute_file_sha256(target))
    for name in ("basic_config_v15.json", "legacy_config_v15.json", "current_config_v15.json", "individual_config_icpc09_v15.json"):
        cfg = retarget(json.loads((V15 / name).read_text("utf8")), replace)
        target = OUT / name.replace("_v15.json", "_v15_1.json")
        target.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
        replace[str(V15 / name)] = str(target)
    CONFIGS.mkdir(exist_ok=True)
    for run in ("pit", "icpc09"):
        cfg = retarget(json.loads((V15 / f"configs/run_{run}_v15.json").read_text("utf8")), replace) | {"output": str(EXEC / run / "regeneracao")}
        (CONFIGS / f"run_{run}_v15_1.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    reint = json.loads((V15 / "configs/reintegrar_pit_v15.json").read_text("utf8"))
    reint.update(source_partitions=str(EXEC / "pit/regeneracao/integration_partitions"), output=str(EXEC / "pit/reintegrado"))
    (CONFIGS / "reintegrar_pit_v15_1.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")
    gaps = json.loads((V15 / "configs/lacunas_pit_v15.json").read_text("utf8"))
    gaps.update(partitions=str(EXEC / "pit/reintegrado/partitions"), documents=str(OUT / "documents_v15_1.parquet"))
    (CONFIGS / "lacunas_pit_v15_1.json").write_text(json.dumps(gaps, ensure_ascii=False, indent=2), encoding="utf8")
    # final audit against the v15 cells (the release-panel's gap gate)
    final = gaps | {"baseline": str(V15 / "pit/lacunas_final/celulas.parquet")}
    (CONFIGS / "lacunas_pit_v15_1_final.json").write_text(json.dumps(final, ensure_ascii=False, indent=2), encoding="utf8")
    # every v15 path still in the run configs must be an input v15.1 does not change (controls, catalogs, policies, dictionary)
    left = sorted({v for f in CONFIGS.glob("*.json") for v in json.dumps(json.loads(f.read_text("utf8"))).split('"') if "v15_20261024" in v and v.endswith((".parquet", ".json"))})
    allowed = ("account_controls_reviewed_v10", "documentary_metadata_v6", "documentary_control_rules_v6", "policy_B_v15", "scope_policy_v15",
               "basic_dictionary_v15", "lacunas_final")
    bad = [v for v in left if not any(a in v for a in allowed)]
    if bad:
        raise SystemExit(f"caminhos da v15 que deviam ser da v15.1: {bad}")
    receipt["insumos_da_v15_mantidos"] = [Path(v).name for v in left]
    (OUT / "preparar_v15_1.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in receipt.items() if k != "insumos_da_v15_mantidos"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
