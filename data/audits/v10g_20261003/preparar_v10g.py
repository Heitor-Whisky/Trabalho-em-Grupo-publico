"""v10g: insumos contábeis das 58 companhias recuperadas na round14, anexados aos da v10f (nada é editado).

Executar da raiz: python data/audits/v10g_20261003/preparar_v10g.py

Mesmo método da v10b (DFP 2010) e da v10f (ITR 2026), agora para todos os anos das 58:
1. Três pastas de insumos no formato do round5 (a projeção `prepare()` lê <pasta>/accounting_released/*.parquet):
   - data/research/round14/contabil_2011_2025: round5/canonical filtrado às 58, mesma regra de
     research_preparation.py:146 (só filtro de companhia; 36 colunas, como o round5);
   - data/research/round14/contabil_dfp_2010 e contabil_itr_2026: o parser, a identidade histórica e o
     AccountingTreatment de preparar_2010.py e preparar_2026.py (37 colunas, como round12 e round13), filtrados às 58
     depois do tratamento. As três ficam separadas porque o `prepare()` concatena os arquivos sem relaxar o esquema.
   Conferências: a fatia das 277 de cada fonte é idêntica ao que a v10f usou (round5/accounting_released, round12, round13).
2. Projeção de contas por etapa com as configurações v10f (`prepare()` de cada motor), em C:/motor_execucoes (fora do
   OneDrive). Conferências do código de projeção: com as mesmas configurações, as fontes de 2010 e 2026 das 277
   reproduzem as linhas que a v10f congelou, e 2011-2025 é conferido numa amostra de companhias das 277.
3. Anexos: contas *_candidate_accounts_v10g.parquet (as linhas da v10f primeiro, intactas), documents_v10g.parquet e
   account_controls_reviewed_v5.parquet (controles automáticos, mesma regra dos anexos de 2010 e 2026).
4. Configurações das etapas (*_config_v10g.json) e das rodadas das 335 companhias, a partir das configurações da validação
   PIT completa (trilha por referência, 4 processos na integração), em data/audits/desempenho_20261003/configs/ com as
   variantes "v10g" (as 335) e "v10g_piloto" (11 companhias), gravando em C:/motor_execucoes. O corte da variante
   reapresentada fica em 2026-08-24, o da v10f, para que as 277 não mudem.
Recibo: preparacao_v10g.json.
"""
import json
import shutil
import sys
from pathlib import Path

import polars as pl

from marketdata.services.accounting_controls import AccountingControls, EQUATIONS
from marketdata.services.accounting_treatment import AccountingTreatment
from marketdata.services.derived_regeneration import ENGINES
from marketdata.services.historical_identity import apply as apply_identity, bindings
from marketdata.services.reference_service import ReferenceService
from marketdata.sources.cvm.parser_statements import FinancialStatementsParser
from marketdata.utils.files import atomic_write_parquet, compute_file_sha256

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
EXEC = Path("C:/motor_execucoes/v10g_20261003")
PILOT_EXEC = Path("C:/motor_execucoes/v10g_piloto")
POLICY = json.loads((ROOT / "data/research/round5/research_policy_v1.json").read_text(encoding="utf8"))
ROUND5, ROUND12, ROUND13, ROUND14 = (ROOT / f"data/research/round{n}" for n in (5, 12, 13, 14))
V10F = ROOT / "data/audits/v10f_20261002"
PERF = ROOT / "data/audits/desempenho_20261003"
SEL335 = ROUND14 / "selecao_335.parquet"
SEL277 = ROOT / "data/exports/mestrado_20260916_200025/painel_validado_v4/empresas_277.parquet"
RUN = json.loads((V10F / "run_pit_completo2.json").read_text(encoding="utf8"))
ICPC_STAGE_CONFIG = V10F / "individual_config_icpc09_v10f.json"
RECOVERED = "recovered_round14_boundary_review"
STILL_EXCLUDED = ["BR_CVM_021725", "BR_CVM_015423"]
ARCHIVES = {  # name -> zip, sha256, document type, year, released file of the 277 used by the v10f
    "dfp_2010": (ROOT / "data/raw/cvm/dfp/dfp_cia_aberta_2010.zip", "c6a9c95c2510e8a71bb583084492e9c52c3f423a3be56f1c5d2dd4f6960677ff",
                 "DFP", 2010, ROUND12 / "accounting_released/dfp_2010.parquet"),
    "itr_2026": (ROOT / "data/raw/cvm/itr/itr_cia_aberta_2026.zip", "8d055a5ab316a47dba67d306ab4742b643810b14beb783192c3ed5edb329c23b",
                 "ITR", 2026, ROUND13 / "accounting_released/itr_2026.parquet"),
}
DIRS = {"2011_2025": ROUND14 / "contabil_2011_2025", "dfp_2010": ROUND14 / "contabil_dfp_2010", "itr_2026": ROUND14 / "contabil_itr_2026"}
GATE_COMPANIES = ["BR_CVM_000094", "BR_CVM_009512", "BR_CVM_021393"]  # 2011-2025 projection check on the 277
PILOT = ["BR_CVM_000094", "BR_CVM_009512", "BR_CVM_021393",  # of the 277
         "BR_CVM_027740", "BR_CVM_004782", "BR_CVM_019100", "BR_CVM_021636", "BR_CVM_024961", "BR_CVM_014605",
         "BR_CVM_009393", "BR_CVM_005762"]  # of the 58: two CVM codes, individual only, late 2026 filers, 12 partitions, BDI 58


def log(*args):
    print(*args, flush=True)


def companies():
    sel = pl.read_parquet(SEL335)
    ids58 = sorted(sel.filter(pl.col("reasons").list.contains(RECOVERED))["company_id"].to_list())
    ids277 = sorted(pl.read_parquet(SEL277)["company_id"].to_list())
    assert len(ids58) == 58 and len(ids277) == 277 and not set(ids58) & set(ids277)
    assert set(ids58) | set(ids277) == set(sel["company_id"].to_list()) and not set(STILL_EXCLUDED) & set(ids58)
    assert set(PILOT[:3]) <= set(ids277) and set(PILOT[3:]) <= set(ids58)
    return sel, ids58, ids277


def parse_archive(name):
    """All bound companies of one CVM archive, as preparar_2010.py / preparar_2026.py (filter only after the treatment)."""
    zip_path, sha, doc_type, year, _ = ARCHIVES[name]
    assert compute_file_sha256(zip_path) == sha, f"{zip_path.name} alterado"
    svc = ReferenceService()
    try:
        ref = svc.load(ROOT / POLICY["reference"], historical_path=ROOT / POLICY["historical_identifiers"])
    finally:
        svc.md.close()
    ids = sorted({x["codigo_cvm"] for x in bindings(ref)})
    df = FinancialStatementsParser().parse(zip_path, company_cvm_codes=ids, start_reference_date=f"{year}-01-01", end_reference_date=f"{year}-12-31")
    expected = {x["resolved_cvm_code"]: x["cnpj_digits"] for x in ref["Empresas"] if x["selected"] and x.get("resolved_cvm_code")}
    if any(expected.get(c) and n != expected[c] for c, n in df.select("cd_cvm", "cnpj").unique().iter_rows()):
        raise ValueError("Identidade CVM/CNPJ divergente")
    df = apply_identity(df, ref).with_columns(pl.lit(doc_type).alias("document_type"), pl.lit(year).alias("source_archive_year"),
                                            pl.lit("all").alias("export_version_mode"))
    return AccountingTreatment().transform(df)["canonical"]


def write_round(folder, files, included, note):
    """A round directory as prepare() reads it: accounting_released/*.parquet plus the two hashed contract files.
    On a rerun, existing files are kept only if their content equals what would be written (so prepare() caches stay valid).
    AccountingTreatment returns rows in a different order on every parse (same rows), so the comparison is by canonical_id
    and the file written first stays frozen."""
    (folder / "accounting_released").mkdir(parents=True, exist_ok=True)
    present = {p.name for p in (folder / "accounting_released").glob("*.parquet")}
    if present - set(files):
        raise ValueError(f"{folder}: arquivos inesperados {sorted(present - set(files))}")
    for target, frame in [*((folder / "accounting_released" / n, f) for n, f in files.items()), (folder / "included_companies.parquet", included)]:
        if target.exists():
            existing = pl.read_parquet(target)
            key = "canonical_id" if "canonical_id" in frame.columns else "company_id"
            if not existing.sort(key).equals(frame.sort(key)):
                raise ValueError(f"{target} existe com conteúdo diferente")
            continue
        atomic_write_parquet(target, frame)
    shutil.copyfile(ROUND5 / "delivery_manifest.json", folder / "delivery_manifest.json")
    (folder / "LEIA_ME.md").write_text(note + "\nGerado por data/audits/v10g_20261003/preparar_v10g.py. Não substitui o round5.\n", encoding="utf8")


def sources(ids58, ids277):
    """Step 1: the three round directories of the 58, with the equality gates on the 277's slices."""
    receipt = {}
    files = {}
    for path in sorted((ROUND5 / "canonical").glob("*.parquet")):
        canonical = pl.read_parquet(path)
        released = pl.read_parquet(ROUND5 / "accounting_released" / path.name)
        if not canonical.filter(pl.col("company_id").is_in(ids277)).equals(released):
            raise ValueError(f"round5 {path.name}: a fatia das 277 difere de accounting_released")
        files[path.name] = canonical.filter(pl.col("company_id").is_in(ids58))
        log("round5", path.name, files[path.name].height)
    receipt["2011_2025"] = {n: f.height for n, f in files.items()}
    yield "2011_2025", files
    for name in ARCHIVES:
        canonical = parse_archive(name)
        frozen = pl.read_parquet(ARCHIVES[name][4])
        if not canonical.filter(pl.col("company_id").is_in(ids277)).sort("canonical_id").equals(frozen.sort("canonical_id")):
            raise ValueError(f"{name}: a fatia das 277 difere da usada pela v10f")
        part = canonical.filter(pl.col("company_id").is_in(ids58))
        log(name, part.height, "linhas,", part["company_id"].n_unique(), "companhias")
        yield name, {f"{name}.parquet": part}


def project(folder, stage, tag):
    """prepare() of one stage over one round directory, with the v10f stage configuration."""
    cfg = json.loads(Path(stage["config"]).read_text(encoding="utf8"))
    cfg.pop("preserve_from", None)
    target = EXEC / "projecao" / tag / stage["name"]  # on a rerun, prepare() reuses its cache only if the signature matches
    cfg.update(input=str(folder), output=str(target))
    tmp = EXEC / "projecao" / tag / f"{stage['name']}_config.json"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf8")
    return ENGINES[stage["engine"]](tmp).prepare()


def gate_projection(ids277, old_accounts):
    """The projection code reproduces what the v10f froze: 2010 and 2026 in full, 2011-2025 on GATE_COMPANIES."""
    result = {}
    gate_dir = EXEC / "conferencia_2011_2025"
    (gate_dir / "accounting_released").mkdir(parents=True, exist_ok=True)
    for path in sorted((ROUND5 / "accounting_released").glob("*.parquet")):
        frame, target = pl.read_parquet(path).filter(pl.col("company_id").is_in(GATE_COMPANIES)), gate_dir / "accounting_released" / path.name
        if not (target.exists() and pl.read_parquet(target).equals(frame)):
            atomic_write_parquet(target, frame)
    for name in ["included_companies.parquet", "delivery_manifest.json"]:
        if not (gate_dir / name).exists():
            shutil.copyfile(ROUND5 / name, gate_dir / name)
    for tag, folder in [("conferencia_2011_2025", gate_dir), ("conferencia_dfp_2010", ROUND12), ("conferencia_itr_2026", ROUND13)]:
        for stage in RUN["stages"]:
            cache, _ = project(folder, stage, tag)
            old = old_accounts[stage["name"]]
            frozen = old.filter(pl.col("canonical_id").is_in(cache["canonical_id"].implode()))
            same = cache.select(old.columns).sort("canonical_id").equals(frozen.sort("canonical_id"))
            result[f"{tag}/{stage['name']}"] = dict(projetadas=cache.height, congeladas=frozen.height, identicas=same)
            log("conferência", tag, stage["name"], cache.height, frozen.height, same)
    return result


def rewrite(cfg, replacements):
    """Replace input paths (exact string values) in a config, recursively (as preparar_2026.py)."""
    if isinstance(cfg, dict):
        return {k: rewrite(v, replacements) for k, v in cfg.items()}
    if isinstance(cfg, list):
        return [rewrite(v, replacements) for v in cfg]
    return replacements.get(cfg, cfg) if isinstance(cfg, str) else cfg


def flat(cfg, prefix=""):
    if isinstance(cfg, dict):
        return {k2: v2 for k, v in cfg.items() for k2, v2 in flat(v, f"{prefix}.{k}" if prefix else k).items()}
    if isinstance(cfg, list):
        return {k2: v2 for i, v in enumerate(cfg) for k2, v2 in flat(v, f"{prefix}[{i}]").items()}
    return {prefix: cfg}


def controls_and_configs(receipt, released, accounts, docs_path, sel, out=OUT, perf=PERF):
    """Steps 3 (controls) and 4 (configurations); out/perf can point elsewhere to test this tail on the frozen inputs."""
    basic_cfg = json.loads(Path(RUN["stages"][0]["config"]).read_text(encoding="utf8"))
    controls_old = pl.read_parquet(basic_cfg["account_controls"])
    catalog = json.loads((ROOT / "data/audits/heranca_escopo_final_B_20260926/documentary_control_rules_v2.json").read_text(encoding="utf8"))
    policy = {"precision_evidence": basic_cfg.get("precision_evidence", {}),
              "comparison_allowance": json.loads(Path(RUN["comparability_policy"]).read_text(encoding="utf8"))["comparison_allowance"]}
    codes = sorted({c for terms in EQUATIONS.values() for _, c, _ in terms} | {"1.01", "1.02", "1.01.01", "1.01.02"})
    treated = pl.concat([AccountingControls(catalog, policy).transform(released[n].filter(pl.col("account_code").is_in(codes)))["accounts"]
                         for n in ["2011_2025", "dfp_2010", "itr_2026"]], how="diagonal_relaxed")  # 36 and 37 source columns
    added = treated.select(controls_old.columns)
    controls = pl.concat([controls_old, added]).sort("canonical_id")
    if controls["canonical_id"].is_duplicated().any():
        raise ValueError("controle repetido")
    if not controls.filter(pl.col("canonical_id").is_in(controls_old["canonical_id"].implode())).equals(controls_old.sort("canonical_id")):
        raise ValueError("controles da v10f alterados")
    controls_path = out / "account_controls_reviewed_v5.parquet"
    atomic_write_parquet(controls_path, controls)
    changed = treated.filter((pl.col("quality_status") != pl.col("raw_quality_status"))
                             | (pl.col("analytic_value") != pl.col("raw_analytic_value")).fill_null(False))
    receipt.update(controles_anexados=added.height, controles_alterados=changed.height,
                   controles_alterados_por_situacao=changed.group_by("quality_status").len().sort("quality_status").to_dicts(),
                   controles_por_situacao=treated.group_by("quality_status").len().sort("quality_status").to_dicts())

    # 4. Stage and run configurations.
    replacements = {basic_cfg["account_controls"]: str(controls_path), RUN["documents"]: str(docs_path), **accounts}
    stage_configs = {}
    for path in [Path(s["config"]) for s in RUN["stages"]] + [ICPC_STAGE_CONFIG]:
        cfg = json.loads(path.read_text(encoding="utf8"))
        new = rewrite(cfg, replacements)
        changed_keys = {k for k, v in flat(new).items() if flat(cfg).get(k) != v}
        if not changed_keys <= {"account_controls", "documents"}:
            raise ValueError(f"{path.name}: chaves alteradas além de controles e documentos: {changed_keys}")
        target = out / path.name.replace("_v10f", "_v10g")
        target.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf8")
        stage_configs[str(path)] = str(target)
    replacements |= stage_configs
    pilot_path = out / "piloto_empresas.parquet"
    sel.filter(pl.col("company_id").is_in(PILOT)).sort("company_id").write_parquet(pilot_path)
    old_selection = json.loads((perf / "configs/run_pit_pit_completa.json").read_text(encoding="utf8"))["selection"]
    locais = json.loads((perf / "locais.json").read_text("utf8"))
    for variant, folder, selection in [("v10g", EXEC, SEL335), ("v10g_piloto", PILOT_EXEC, pilot_path)]:
        for run in ["pit", "restated", "icpc09"]:
            base = json.loads((perf / f"configs/run_{run}_pit_completa.json").read_text(encoding="utf8"))
            cfg = rewrite(base, replacements | {old_selection: str(selection)}) | {"output": str(folder / run / "regeneracao")}
            changed_keys = {k for k, v in flat(cfg).items() if flat(base).get(k) != v}
            allowed = {"output", "selection", "documents"} | {k for k in changed_keys if k.startswith("stages[") and k.endswith((".config", ".accounts"))}
            if not changed_keys <= allowed:
                raise ValueError(f"run_{run}_{variant}: chaves inesperadas {changed_keys - allowed}")
            if run == "restated" and cfg["snapshot_cutoff"] != "2026-08-24":
                raise ValueError("corte da variante reapresentada mudou")
            (perf / f"configs/run_{run}_{variant}.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
            if run != "icpc09":
                reint = json.loads((perf / f"configs/reintegrar_{run}_pit_completa.json").read_text(encoding="utf8"))
                reint.update(source_partitions=str(folder / run / "regeneracao/integration_partitions"), output=str(folder / run / "reintegrado"))
                (perf / f"configs/reintegrar_{run}_{variant}.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")
                (perf / f"configs/lacunas_{run}_{variant}.json").write_text(json.dumps(
                    {"partitions": str(folder / run / "reintegrado/partitions"), "documents": str(docs_path)}, ensure_ascii=False, indent=2), encoding="utf8")
        locais[variant] = str(folder)
    (perf / "locais.json").write_text(json.dumps(locais, ensure_ascii=False, indent=2), "utf8")

    return controls_path, pilot_path, replacements

def main():
    sel, ids58, ids277 = companies()
    inputs_v10f = [V10F / f"{s}_candidate_accounts_v10f.parquet" for s in ("basic", "legacy", "current")] + [
        V10F / "documents_v10f.parquet", V10F / "account_controls_reviewed_v4.parquet", ICPC_STAGE_CONFIG,
        *(V10F / f"{s}_config_v10f.json" for s in ("basic", "legacy", "current")),
        *(V10F / f"run_{r}_completo2.json" for r in ("pit", "restated", "icpc09"))]
    hashes_before = {p.name: compute_file_sha256(p) for p in inputs_v10f}
    receipt = {"recuperadas": len(ids58), "empresas": sel.height, "fontes": {}, "etapas": {}}
    included_schema = pl.read_parquet(ROUND5 / "included_companies.parquet")
    included = sel.filter(pl.col("company_id").is_in(ids58)).select(included_schema.columns).cast(included_schema.schema)
    old_accounts = {s["name"]: pl.read_parquet(s["accounts"]) for s in RUN["stages"]}

    # 1. Round directories of the 58.
    notes = {"2011_2025": "Demonstrações de 2011 a 2025 das 58 companhias recuperadas na round14: round5/canonical filtrado às 58 (mesma regra "
                          "de research_preparation.py:146).",
             "dfp_2010": "DFP 2010 das 58 companhias recuperadas (parser, identidade histórica e AccountingTreatment do round5; mesmo "
                         "procedimento de data/audits/v10b_20260930/preparar_2010.py).",
             "itr_2026": "ITR 2026 das 58 companhias recuperadas (mesmo procedimento de data/audits/v10f_20261002/preparar_2026.py)."}
    released = {}
    for name, files in sources(ids58, ids277):
        write_round(DIRS[name], files, included, notes[name])
        released[name] = pl.concat([pl.read_parquet(DIRS[name] / "accounting_released" / n) for n in files])  # the frozen files
        frame = released[name]
        receipt["fontes"][name] = dict(arquivos=len(files), linhas=frame.height, companhias=frame["company_id"].n_unique(),
                                       documentos=frame["document_id"].n_unique(), sha256={n: compute_file_sha256(DIRS[name] / "accounting_released" / n) for n in files})
    # Identity: every (CVM code, CNPJ, company) of 2010 and 2026 already appears for the same company in 2011-2025.
    pairs = released["2011_2025"].select("cd_cvm", "cnpj", "company_id").unique()
    for name in ARCHIVES:
        extra = released[name].select("cd_cvm", "cnpj", "company_id").unique().join(pairs, on=["cd_cvm", "cnpj", "company_id"], how="anti")
        if extra.height:
            raise ValueError(f"{name}: identidade nova para as 58: {extra.to_dicts()}")
    if len(set(released["2011_2025"]["company_id"].unique().to_list())) != 58:
        raise ValueError("alguma das 58 sem demonstrações de 2011 a 2025")

    # 2. Projection code check, then projection of the 58.
    receipt["conferencia_projecao"] = gate_projection(ids277, old_accounts)
    if not all(v["identicas"] for v in receipt["conferencia_projecao"].values()):
        raise ValueError("a projeção de hoje não reproduz a da v10f: " + json.dumps(receipt["conferencia_projecao"]))
    caches, documents_new = {s["name"]: [] for s in RUN["stages"]}, []
    for name in ["2011_2025", "dfp_2010", "itr_2026"]:  # the 277's layout: 2011-2025, then 2010, then 2026
        for stage in RUN["stages"]:
            cache, docs = project(DIRS[name], stage, name)
            if not set(cache["company_id"].unique().to_list()) <= set(ids58):
                raise ValueError(f"projeção {name}/{stage['name']} com companhia fora das 58")
            caches[stage["name"]].append(cache)
            if stage["engine"] == "basic":
                documents_new.append(docs)
            log("projeção", name, stage["name"], cache.height)

    # 3. Appended accounts, documents and controls.
    accounts = {}
    for stage in RUN["stages"]:
        old = old_accounts[stage["name"]]
        merged = pl.concat([old] + [c.select(old.columns) for c in caches[stage["name"]]], how="vertical_relaxed")
        if merged.schema != old.schema or not merged.head(old.height).equals(old):
            raise ValueError(f"{stage['name']}: as linhas da v10f mudaram ao anexar")
        if merged["canonical_id"].is_duplicated().any():
            raise ValueError(f"{stage['name']}: canonical_id repetido")
        target = OUT / f"{stage['name']}_candidate_accounts_v10g.parquet"
        atomic_write_parquet(target, merged)
        accounts[stage["accounts"]] = str(target)
        added = merged.height - old.height
        receipt["etapas"][stage["name"]] = dict(linhas_v10f=old.height, anexadas=added,
                                                companhias=merged["company_id"].n_unique(), sha256=compute_file_sha256(target),
                                                por_fonte={n: c.height for n, c in zip(["2011_2025", "dfp_2010", "itr_2026"], caches[stage["name"]])})
        log(stage["name"], "+", added)
    documents = pl.read_parquet(V10F / "documents_v10f.parquet")
    docs58 = (pl.concat([d.select(documents.columns).cast(documents.schema) for d in documents_new])
              .sort("company_id", "reference_date", "filing_version", maintain_order=True))
    merged_docs = pl.concat([documents, docs58])
    if merged_docs["document_key"].is_duplicated().any() or not merged_docs.head(documents.height).equals(documents):
        raise ValueError("documentos: chave repetida ou linhas da v10f alteradas")
    if set(docs58["company_id"].unique().to_list()) != set(ids58):
        raise ValueError("alguma das 58 sem documento")
    docs_path = OUT / "documents_v10g.parquet"
    atomic_write_parquet(docs_path, merged_docs)
    receipt.update(documentos_anexados=docs58.height, documentos_max_filing_date=str(merged_docs["filing_date"].max()))
    controls_path, pilot_path, replacements = controls_and_configs(receipt, released, accounts, docs_path, sel)

    hashes_after = {p.name: compute_file_sha256(p) for p in inputs_v10f}
    if hashes_after != hashes_before:
        raise ValueError("insumos da v10f alterados")
    receipt.update(insumos_v10f_sha256=hashes_before, configuracoes={Path(k).name: Path(v).name for k, v in replacements.items()},
                   piloto=PILOT, corte_reapresentado="2026-08-24",
                   novos_sha256={p.name: compute_file_sha256(p) for p in [docs_path, controls_path, pilot_path]},
                   referencia_xlsx_sha256=compute_file_sha256(ROOT / POLICY["reference"]))
    (OUT / "preparacao_v10g.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    log(json.dumps({k: v for k, v in receipt.items() if k not in ("insumos_v10f_sha256", "configuracoes", "novos_sha256")},
                   ensure_ascii=False, default=str, indent=1))


if __name__ == "__main__":
    sys.exit(main())
