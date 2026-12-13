"""Painel contábil v11: insumos das companhias novas (round15), anexados aos da v10g (nada é editado).

Executar da raiz, um passo por vez: python data/audits/v11_20261004/preparar_v11.py fontes
Passo "fontes" (este arquivo; os passos de projeção e configuração vêm depois, no padrão de preparar_v10g.py):
- as 32 companhias que a aba de referência excluiu por histórico (12 por omissão dos DFP de 2011 e 2020, 20 pela safra
  2025; data/audits/revisao_exclusoes_v9_20261004/universo_inicial/exclusoes_historico_injustificadas.csv) não estão no
  round5/canonical. Elas são extraídas aqui das mesmas ZIPs anuais da CVM, pelo mesmo caminho do round5
  (research_run.process + research_preparation: parser, identidade histórica, AccountingTreatment por arquivo anual,
  referência entre 2011-01-01 e 2025-12-31), mais a DFP 2010 e o ITR 2026 como na v10g;
- a referência é carregada como no round5 e só a seleção muda, em memória: as 32 e as companhias da conferência;
- conferência do método: para 3 companhias das 277, cada arquivo anual reproduz o que foi congelado (round5/canonical
  nas 36 colunas dele; round12 e round13 em 2010 e 2026). O parser de hoje acrescenta value_original_text (37 colunas),
  como nos insumos de 2010 e 2026 da v10g;
- saídas: data/research/round15/contabil_{2011_2025,dfp_2010,itr_2026}/accounting_released/*.parquet e o recibo
  data/audits/v11_20261004/fontes_v11.json.
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.services.accounting_treatment import AccountingTreatment
from marketdata.services.historical_identity import apply as apply_identity, bindings
from marketdata.services.reference_service import ReferenceService
from marketdata.sources.cvm.parser_statements import FinancialStatementsParser
from marketdata.utils.files import atomic_write_parquet, compute_file_sha256

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
POLICY = json.loads((ROOT / "data/research/round5/research_policy_v1.json").read_text(encoding="utf8"))
ROUND5, ROUND12, ROUND13, ROUND15 = (ROOT / f"data/research/round{n}" for n in (5, 12, 13, 15))
RAW = [ROOT / "data/research/round3/raw", ROOT / "data/raw/cvm/dfp", ROOT / "data/raw/cvm/itr"]
NEW = ROOT / "data/audits/revisao_exclusoes_v9_20261004/universo_inicial/exclusoes_historico_injustificadas.csv"
GATE = ["BR_CVM_000094", "BR_CVM_009512", "BR_CVM_021393"]  # the same three of the 277 as the v10g check
DIRS = {"2011_2025": ROUND15 / "contabil_2011_2025", "dfp_2010": ROUND15 / "contabil_dfp_2010", "itr_2026": ROUND15 / "contabil_itr_2026"}
FICTOR = "BR_CVM_015423"  # E12: Atom/Fictor, recovered for 2020-06-30..2024-12-10 (company_periods in the didactic base)
FICTOR_DIRS = {f"fictor_{g}": ROUND15 / f"contabil_fictor_{g}" for g in DIRS}
ALL_DIRS = DIRS | {k: v for k, v in FICTOR_DIRS.items() if (v / "accounting_released").exists()}  # Fictor has no ITR 2026
E06 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E06_escopo_tenda_rni_schulz"
# E06 (b) and (c), verified: the documents inventory is corrected only in these three documents.
TENDA_DROP = "BR_CVM_021148|DFP|2023-03-31|1|125703"  # the Tenda 1Q23 ITR filed again as a DFP (same values; the ITR 125713 stays)
ECONOMIC_STARTS = {"BR_CVM_020451|DFP|2018-12-31|1|81209": ["2017-01-01", "2018-01-01"],  # RNI: comparative year starts in January
                   "BR_CVM_014664|DFP|2019-12-31|1|91218": ["2018-01-01", "2019-01-01"]}  # Schulz


def log(*args):
    print(*args, flush=True)


def new_companies():
    rows = pl.read_csv(NEW, infer_schema_length=0)
    ids = sorted("BR_CVM_" + rows["codigo_cvm"].str.zfill(6))
    assert len(ids) == 32
    return ids


def reference(targets):
    """The round5 reference with only ``targets`` selected (companies and their explicit historical identifiers)."""
    svc = ReferenceService()
    try:
        ref = svc.load(ROOT / POLICY["reference"], historical_path=ROOT / POLICY["historical_identifiers"])
    finally:
        svc.md.close()
    found = {c["internal_company_id"] for c in ref["Empresas"] if c.get("internal_company_id") in targets and c.get("resolved_cvm_code")}
    if found != set(targets):
        raise ValueError(f"companhias sem identidade resolvida na referência: {sorted(set(targets) - found)}")
    for c in ref["Empresas"]:
        c["selected"] = c.get("internal_company_id") in targets
    for r in ref.get("Identificadores_CVM", []):
        r["selected"] = r.get("internal_company_id") in targets
    return ref


def archive(kind, year):
    name = f"{kind}_cia_aberta_{year}.zip"
    path = next((f / name for f in RAW if (f / name).exists()), None)
    if path is None:
        raise FileNotFoundError(name)
    return path


def treat(path, kind, year, ref, start, end):
    """research_run.process + research_preparation for one annual archive: parser, identity, treatment."""
    ids = sorted({x["codigo_cvm"] for x in bindings(ref)})
    df = FinancialStatementsParser().parse(path, company_cvm_codes=ids, start_reference_date=start, end_reference_date=end)
    if df.is_empty():
        return None
    expected = {x["resolved_cvm_code"]: x["cnpj_digits"] for x in ref["Empresas"] if x["selected"] and x.get("resolved_cvm_code")}
    if any(expected.get(c) and n != expected[c] for c, n in df.select("cd_cvm", "cnpj").unique().iter_rows()):
        raise ValueError("Identidade CVM/CNPJ divergente")
    df = apply_identity(df, ref).with_columns(pl.lit(kind.upper()).alias("document_type"), pl.lit(year).alias("source_archive_year"),
                                            pl.lit("all").alias("export_version_mode"))
    df = df.filter(pl.col("reference_date").is_between(pl.lit(start), pl.lit(end)))
    return AccountingTreatment().transform(df)["canonical"]


def fontes():
    ids32 = new_companies()
    ref = reference(set(ids32) | set(GATE))
    receipt = {"companhias": ids32, "conferencia": {}, "arquivos": {}, "linhas": {}}
    tasks = [("dfp", y, "2011_2025") for y in range(2011, 2026)] + [("itr", y, "2011_2025") for y in range(2011, 2026)] + [
        ("dfp", 2010, "dfp_2010"), ("itr", 2026, "itr_2026")]
    for kind, year, group in tasks:
        name = f"{kind}_{year}.parquet"
        target = DIRS[group] / "accounting_released" / name
        path = archive(kind, year)
        receipt["arquivos"][str(path.relative_to(ROOT))] = compute_file_sha256(path)
        start, end = (f"{year}-01-01", f"{year}-12-31") if group != "2011_2025" else (POLICY["start"], POLICY["end"])
        canonical = treat(path, kind, year, ref, start, end)
        if canonical is None:
            raise ValueError(f"{name}: nenhuma linha")
        frozen = {"2011_2025": ROUND5 / "canonical" / name, "dfp_2010": ROUND12 / "accounting_released/dfp_2010.parquet",
                  "itr_2026": ROUND13 / "accounting_released/itr_2026.parquet"}[group]
        old = pl.read_parquet(frozen).filter(pl.col("company_id").is_in(GATE))
        new = canonical.filter(pl.col("company_id").is_in(GATE)).select(old.columns)
        same = new.sort("canonical_id").equals(old.sort("canonical_id"))
        receipt["conferencia"][name] = dict(linhas=old.height, identicas=same)
        if not same:
            raise ValueError(f"{name}: o método de hoje não reproduz o congelado para as companhias da conferência")
        part = canonical.filter(pl.col("company_id").is_in(ids32))
        receipt["linhas"][name] = dict(linhas=part.height, companhias=part["company_id"].n_unique())
        if part.height:
            if target.exists() and not pl.read_parquet(target).sort("canonical_id").equals(part.sort("canonical_id")):
                raise ValueError(f"{target} existe com conteúdo diferente")
            if not target.exists():
                atomic_write_parquet(target, part)
        log(name, "conferência", old.height, same, "| novas:", part.height, part["company_id"].n_unique())
        del canonical
    (OUT / "fontes_v11.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf8")
    log(json.dumps({"companhias_com_linhas": len({c for f in DIRS.values() for p in (f / "accounting_released").glob("*.parquet")
                                                  for c in pl.read_parquet(p, columns=["company_id"])["company_id"].unique().to_list()})}))


def fictor():
    """E12: the 2011-2025 rows of Atom/Fictor are its round5/canonical rows (round5 released = canonical filtered by the released
    companies, checked here on the GATE companies; the company was only not released); DFP 2010 and ITR 2026 come from the same
    archives and with the same checks as the 32. Outputs: data/research/round15/contabil_fictor_*/accounting_released."""
    receipt = {"companhia": FICTOR, "conferencia": {}, "linhas": {}}

    def write(target, part):
        if target.exists() and not pl.read_parquet(target).sort("canonical_id").equals(part.sort("canonical_id")):
            raise ValueError(f"{target} existe com conteúdo diferente")
        if not target.exists():
            atomic_write_parquet(target, part)

    for path in sorted((ROUND5 / "canonical").glob("*.parquet")):
        released = pl.read_parquet(ROUND5 / "accounting_released" / path.name)
        canonical = pl.read_parquet(path).select(released.columns)
        same = (canonical.filter(pl.col("company_id").is_in(GATE)).sort("canonical_id")
                .equals(released.filter(pl.col("company_id").is_in(GATE)).sort("canonical_id")))
        receipt["conferencia"][path.name] = dict(identicas=same)
        if not same:
            raise ValueError(f"{path.name}: a liberação do round5 não é um filtro do canonical")
        part = canonical.filter(pl.col("company_id") == FICTOR)
        receipt["linhas"][path.name] = part.height
        if part.height:
            write(FICTOR_DIRS["fictor_2011_2025"] / "accounting_released" / path.name, part)
        log(path.name, part.height)
    ref = reference({FICTOR} | set(GATE))
    for kind, year, group, frozen in [("dfp", 2010, "fictor_dfp_2010", ROUND12 / "accounting_released/dfp_2010.parquet"),
                                      ("itr", 2026, "fictor_itr_2026", ROUND13 / "accounting_released/itr_2026.parquet")]:
        name, path = f"{kind}_{year}.parquet", archive(kind, year)
        canonical = treat(path, kind, year, ref, f"{year}-01-01", f"{year}-12-31")
        old = pl.read_parquet(frozen).filter(pl.col("company_id").is_in(GATE))
        same = canonical.filter(pl.col("company_id").is_in(GATE)).select(old.columns).sort("canonical_id").equals(old.sort("canonical_id"))
        receipt["conferencia"][name] = dict(linhas=old.height, identicas=same, arquivo=str(path.relative_to(ROOT)), sha256=compute_file_sha256(path))
        if not same:
            raise ValueError(f"{name}: o método de hoje não reproduz o congelado para as companhias da conferência")
        part = canonical.filter(pl.col("company_id") == FICTOR)
        receipt["linhas"][name] = part.height
        if part.height:
            write(FICTOR_DIRS[group] / "accounting_released" / name, part)
        log(name, part.height)
    (OUT / "fictor_v11.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf8")


V10F = ROOT / "data/audits/v10f_20261002"
V10G = ROOT / "data/audits/v10g_20261003"
EXEC = Path("C:/motor_execucoes/v11_20261004")
RUN = json.loads((V10F / "run_pit_completo2.json").read_text(encoding="utf8"))  # stage configs used by the v10g projection


def project(folder, stage, tag):
    """prepare() of one stage over one round directory, with the v10f stage configuration (as preparar_v10g.py)."""
    from marketdata.services.derived_regeneration import ENGINES
    cfg = json.loads(Path(stage["config"]).read_text(encoding="utf8"))
    cfg.pop("preserve_from", None)
    target = EXEC / "projecao" / tag / stage["name"]
    cfg.update(input=str(folder), output=str(target))
    tmp = EXEC / "projecao" / tag / f"{stage['name']}_config.json"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf8")
    return ENGINES[stage["engine"]](tmp).prepare()


def projecao():
    """Projection of the new companies by stage, after checking the projection code on GATE (2011-2025) against the v10g."""
    import shutil
    ids = sorted({c for f in ALL_DIRS.values() for p in (f / "accounting_released").glob("*.parquet")
                  for c in pl.read_parquet(p, columns=["company_id"])["company_id"].unique().to_list()})
    receipt = {"companhias": ids, "conferencia": {}, "projecao": {}}
    old_accounts = {s["name"]: pl.read_parquet(V10G / f"{s['name']}_candidate_accounts_v10g.parquet") for s in RUN["stages"]}
    gate_dir = EXEC / "conferencia_2011_2025"
    (gate_dir / "accounting_released").mkdir(parents=True, exist_ok=True)
    for path in sorted((ROUND5 / "accounting_released").glob("*.parquet")):
        frame, target = pl.read_parquet(path).filter(pl.col("company_id").is_in(GATE)), gate_dir / "accounting_released" / path.name
        if not (target.exists() and pl.read_parquet(target).equals(frame)):
            atomic_write_parquet(target, frame)
    for name in ["included_companies.parquet", "delivery_manifest.json"]:
        if not (gate_dir / name).exists():
            shutil.copyfile(ROUND5 / name, gate_dir / name)
    for stage in RUN["stages"]:
        cache, _ = project(gate_dir, stage, "conferencia_2011_2025")
        old = old_accounts[stage["name"]]
        frozen = old.filter(pl.col("canonical_id").is_in(cache["canonical_id"].implode()))
        same = cache.select(old.columns).sort("canonical_id").equals(frozen.sort("canonical_id"))
        receipt["conferencia"][stage["name"]] = dict(projetadas=cache.height, congeladas=frozen.height, identicas=same)
        log("conferência", stage["name"], cache.height, frozen.height, same)
        if not same:
            raise ValueError("a projeção de hoje não reproduz a da v10g")
    included_schema = pl.read_parquet(ROUND5 / "included_companies.parquet")
    for name, folder in ALL_DIRS.items():
        for f in ["delivery_manifest.json"]:
            if not (folder / f).exists():
                shutil.copyfile(ROUND5 / f, folder / f)
        if not (folder / "included_companies.parquet").exists():
            present = sorted(pl.concat([pl.read_parquet(p, columns=["company_id"]) for p in (folder / "accounting_released").glob("*.parquet")])
                             ["company_id"].unique().to_list())
            sel = pl.read_parquet(ROUND15 / "selecao_v11.parquet").filter(pl.col("company_id").is_in(present))
            if sel.height != len(present):
                raise ValueError(f"{name}: companhia sem linha na seleção v11")
            sel.select(included_schema.columns).cast(included_schema.schema).sort("company_id").write_parquet(folder / "included_companies.parquet")
        for stage in RUN["stages"]:
            cache, docs = project(folder, stage, name)
            if not set(cache["company_id"].unique().to_list()) <= set(ids):
                raise ValueError(f"projeção {name}/{stage['name']} com companhia fora das novas")
            receipt["projecao"][f"{name}/{stage['name']}"] = dict(linhas=cache.height, companhias=cache["company_id"].n_unique(),
                                                                   documentos=docs.height if docs is not None else None)
            log("projeção", name, stage["name"], cache.height)
    (OUT / "projecao_v11.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf8")


PERF = ROOT / "data/audits/desempenho_20261003"
CATALOG_V2 = ROOT / "data/audits/heranca_escopo_final_B_20260926/documentary_control_rules_v2.json"
CATALOG_V3 = OUT / "documentary_control_rules_v3.json"


def released_rows(company_ids):
    """Every released accounting row of ``company_ids`` used by the panel (round5 2011-2025 for the 277, round12/13 for
    2010/2026, round14 for the 58, round15 for the new companies)."""
    groups = [sorted((ROUND5 / "accounting_released").glob("*.parquet")), [ROUND12 / "accounting_released/dfp_2010.parquet"],
              [ROUND13 / "accounting_released/itr_2026.parquet"]]
    groups += [sorted((ROOT / "data/research/round14" / f"contabil_{g}" / "accounting_released").glob("*.parquet")) for g in DIRS]
    groups += [sorted((ALL_DIRS[g] / "accounting_released").glob("*.parquet")) for g in ALL_DIRS]
    # One frame per source group, as preparar_v10g.controls_and_configs (2011-2025 concatenated).
    return [pl.concat([pl.read_parquet(p).filter(pl.col("company_id").is_in(company_ids)) for p in g]) for g in groups if g]


def controls_for(frames, catalog_path, basic_cfg, run):
    from marketdata.services.accounting_controls import AccountingControls, EQUATIONS
    catalog = json.loads(Path(catalog_path).read_text(encoding="utf8"))
    policy = {"precision_evidence": basic_cfg.get("precision_evidence", {}),
              "comparison_allowance": json.loads(Path(run["comparability_policy"]).read_text(encoding="utf8"))["comparison_allowance"]}
    codes = sorted({c for terms in EQUATIONS.values() for _, c, _ in terms} | {"1.01", "1.02", "1.01.01", "1.01.02"})
    parts = [AccountingControls(catalog, policy).transform(f.filter(pl.col("account_code").is_in(codes)))["accounts"] for f in frames if f.height]
    return pl.concat(parts, how="diagonal_relaxed")


def correct_documents(documents):
    """E06 (b, c): the v10g inventory without the Tenda DFP 125703 and with the economic_starts of the RNI and Schulz DFPs; every
    other row intact. The record goes to documentos_corrigidos_v11.csv."""
    keys = [TENDA_DROP, *ECONOMIC_STARTS]
    found = documents.filter(pl.col("document_key").is_in(keys))
    if found.height != len(keys):
        raise ValueError("documento corrigido pelo E06 ausente do inventário")
    v = {i["id"]: i for i in json.loads((E06 / "verificacao.json").read_text("utf8"))["itens"]}
    ids = {TENDA_DROP: "E06-b-tenda-125703", **{k: "E06-c-" + k.rsplit("|", 1)[1] for k in ECONOMIC_STARTS}}
    if any(v[i]["decisao_final"] != "corrigir" or v[i]["veredito"] not in ("confirmado", "corrigido") for i in ids.values()):
        raise ValueError("E06: correção de inventário sem veredito para corrigir")
    starts = pl.DataFrame({"document_key": list(ECONOMIC_STARTS), "_starts": list(ECONOMIC_STARTS.values())},
                          schema={"document_key": pl.String, "_starts": documents.schema["economic_starts"]})
    out = (documents.filter(pl.col("document_key") != TENDA_DROP).join(starts, on="document_key", how="left", maintain_order="left")
           .with_columns(pl.coalesce("_starts", "economic_starts").alias("economic_starts")).drop("_starts").select(documents.columns))
    changed = out.join(documents, on="document_key", suffix="_v10g").filter(pl.any_horizontal(
        [pl.col(c).ne_missing(pl.col(c + "_v10g")) for c in documents.columns if c != "document_key"]))
    if sorted(changed["document_key"].to_list()) != sorted(ECONOMIC_STARTS) or out.height != documents.height - 1:
        raise ValueError(f"correção de inventário mudou outros documentos: {changed['document_key'].to_list()}")
    old = dict(zip(found["document_key"], found["economic_starts"].to_list()))
    record = [dict(document_key=TENDA_DROP, acao="retirado", antes="DFP com referência 2023-03-31 (ITR do 1T23 reenviado como DFP)", depois="",
                   evidencia=v[ids[TENDA_DROP]]["valor_final"][:600], evidence_available_date="2023-05-03")]
    record += [dict(document_key=k, acao="economic_starts", antes=",".join(old[k]), depois=",".join(s), evidencia=v[ids[k]]["valor_final"][:600],
                    evidence_available_date=documents.filter(pl.col("document_key") == k)["filing_date"][0]) for k, s in ECONOMIC_STARTS.items()]
    pl.DataFrame(record).write_csv(OUT / "documentos_corrigidos_v11.csv")
    return out


def anexos():
    """Appended accounts, documents and controls (v11) and the stage configurations; the v10g rows stay first and intact.

    Controls: the new companies' rows with the catalog in use (v3 when it exists: v2 plus the rules of the v11 review,
    data/audits/v11_20261004/regras_v11/*.json), and, for companies whose rules changed, their rows recomputed with v3
    after checking that v2 reproduces the frozen v10g rows."""
    proj = json.loads((OUT / "projecao_v11.json").read_text(encoding="utf8"))
    ids = proj["companhias"]
    receipt = {"companhias_novas": len(ids), "etapas": {}}
    accounts = {}
    for stage in RUN["stages"]:
        old = pl.read_parquet(V10G / f"{stage['name']}_candidate_accounts_v10g.parquet")
        new = [project(ALL_DIRS[g], stage, g)[0].select(old.columns) for g in ALL_DIRS]
        kept = old.filter(pl.col("document_key") != TENDA_DROP)  # E06 (b): the only v10g rows removed
        merged = pl.concat([kept] + new, how="vertical_relaxed")
        if merged.schema != old.schema or not merged.head(kept.height).equals(kept) or merged["canonical_id"].is_duplicated().any():
            raise ValueError(f"{stage['name']}: linhas da v10g alteradas ou canonical_id repetido")
        target = OUT / f"{stage['name']}_candidate_accounts_v11.parquet"
        atomic_write_parquet(target, merged)
        accounts[stage["name"]] = target
        receipt["etapas"][stage["name"]] = dict(linhas_v10g=old.height, retiradas_e06=old.height - kept.height, anexadas=merged.height - kept.height,
                                                sha256=compute_file_sha256(target))
        log(stage["name"], "-", old.height - kept.height, "+", merged.height - kept.height)
    documents = pl.read_parquet(V10G / "documents_v10g.parquet")
    basic = next(s for s in RUN["stages"] if s["engine"] == "basic")
    docs_new = pl.concat([project(ALL_DIRS[g], basic, g)[1].select(documents.columns).cast(documents.schema) for g in ALL_DIRS]) \
        .sort("company_id", "reference_date", "filing_version", maintain_order=True)
    corrected = correct_documents(documents)
    merged_docs = pl.concat([corrected, docs_new])
    if merged_docs["document_key"].is_duplicated().any() or not merged_docs.head(corrected.height).equals(corrected) or set(docs_new["company_id"]) != set(ids):
        raise ValueError("documentos: chave repetida, linhas da v10g alteradas ou companhia nova sem documento")
    docs_path = OUT / "documents_v11.parquet"
    atomic_write_parquet(docs_path, merged_docs)
    receipt.update(documentos_anexados=docs_new.height, documentos_retirados_e06=documents.height - corrected.height,
                   documentos_corrigidos_e06=len(ECONOMIC_STARTS))
    basic_cfg = json.loads(Path(basic["config"]).read_text(encoding="utf8"))
    controls_old = pl.read_parquet(V10G / "account_controls_reviewed_v5.parquet")
    catalog = CATALOG_V3 if CATALOG_V3.exists() else CATALOG_V2
    added = controls_for([pl.concat([pl.read_parquet(p) for p in sorted((g / "accounting_released").glob("*.parquet"))]) for g in ALL_DIRS.values()],
                         catalog, basic_cfg, RUN)
    added = added.select(controls_old.columns)
    changed_companies = sorted(json.loads(CATALOG_V3.read_text(encoding="utf8")).get("v11_changed_companies", [])) if CATALOG_V3.exists() else []
    # The frozen controls of the 277 come from an earlier curated process (a subset of rows), so a full recomputation is
    # not comparable with them. Only the rule effect is applied: the same method with v2 and with v3, and the rows whose
    # result changes (the delta) replace or join the frozen rows; every other frozen row stays as it is.
    replaced = pl.DataFrame(schema=controls_old.schema)
    compared = [c for c in controls_old.columns if c != "canonical_id"]
    if changed_companies:
        rows = released_rows(changed_companies)
        full2 = controls_for(rows, CATALOG_V2, basic_cfg, RUN)
        full3 = controls_for(rows, CATALOG_V3, basic_cfg, RUN)
        v2 = full2.select(controls_old.columns)
        v3 = full3.select(controls_old.columns)
        j = v3.join(v2, on="canonical_id", how="full", suffix="_v2", coalesce=True)
        delta = j.filter(pl.col("company_id").is_null() | pl.col("company_id_v2").is_null()
                         | pl.any_horizontal([pl.col(c).ne_missing(pl.col(c + "_v2")) for c in compared]))["canonical_id"]
        replaced = v3.filter(pl.col("canonical_id").is_in(delta.implode()))
        new_ids = {r["rule_id"] for r in json.loads(CATALOG_V3.read_text(encoding="utf8"))["rules"]} - {
            r["rule_id"] for r in json.loads(CATALOG_V2.read_text(encoding="utf8"))["rules"]}
        hit = {i for v in full3.filter(pl.col("canonical_id").is_in(delta.implode()))["applied_rule_ids"].to_list() if v is not None
               for i in (v if isinstance(v, list) else json.loads(v) if isinstance(v, str) and v.startswith("[") else [v])}
        receipt.update(regras_novas=len(new_ids), regras_novas_com_efeito=len(new_ids & hit), regras_novas_sem_efeito=sorted(new_ids - hit),
                       linhas_delta=replaced.height, linhas_delta_ja_congeladas=int(replaced["canonical_id"].is_in(controls_old["canonical_id"].implode()).sum()))
    keep = controls_old.filter(~pl.col("canonical_id").is_in(replaced["canonical_id"].implode()))
    controls = pl.concat([keep, replaced, added]).sort("canonical_id")
    if controls["canonical_id"].is_duplicated().any():
        raise ValueError("controle repetido")
    controls_path = OUT / "account_controls_reviewed_v6.parquet"
    atomic_write_parquet(controls_path, controls)
    diff = replaced.join(controls_old, on="canonical_id", how="left", suffix="_v5").filter(
        pl.any_horizontal([pl.col(c).ne_missing(pl.col(c + "_v5")) for c in compared]))
    diff.write_parquet(OUT / "controles_alterados_v11.parquet")
    receipt.update(catalogo=str(catalog.relative_to(ROOT)), controles_novas=added.height, companhias_com_regras_novas=changed_companies,
                   controles_alterados=diff.height, controles_sha256=compute_file_sha256(controls_path))
    # Stage and run configurations (as preparar_v10g.controls_and_configs), selection = round15 (367 companies).
    replacements = {basic_cfg["account_controls"]: str(controls_path), RUN["documents"]: str(docs_path),
                    **{s["accounts"]: str(accounts[s["name"]]) for s in RUN["stages"]}}
    metadata_v3 = OUT / "documentary_metadata_v3.json"
    if metadata_v3.exists() and basic_cfg.get("documentary_metadata_catalog"):
        replacements[basic_cfg["documentary_metadata_catalog"]] = str(metadata_v3)
        receipt.update(metadados=str(metadata_v3.relative_to(ROOT)), metadados_sha256=compute_file_sha256(metadata_v3))
    sys.path.insert(0, str(V10G))
    from preparar_v10g import flat, rewrite  # noqa: E402
    stage_configs = {}
    for path in [Path(s["config"]) for s in RUN["stages"]] + [V10F / "individual_config_icpc09_v10f.json"]:
        cfg = json.loads(path.read_text(encoding="utf8"))
        new = rewrite(cfg, replacements)
        changed_keys = {k for k, v in flat(new).items() if flat(cfg).get(k) != v}
        if not changed_keys <= {"account_controls", "documents", "documentary_metadata_catalog"}:
            raise ValueError(f"{path.name}: chaves alteradas além de controles e documentos: {changed_keys}")
        target = OUT / path.name.replace("_v10f", "_v11")
        target.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf8")
        stage_configs[str(path)] = str(target)
    replacements |= stage_configs
    scope_v11 = OUT / "scope_policy_v11.json"  # montar_catalogos.py: v1 plus the E06 (a) documented consolidated absences
    scope_v1 = json.loads((PERF / "configs/run_pit_pit_completa.json").read_text(encoding="utf8"))["scope_policy"]
    replacements[scope_v1] = str(scope_v11)
    receipt.update(escopo=str(scope_v11.relative_to(ROOT)), escopo_sha256=compute_file_sha256(scope_v11))
    selection = ROUND15 / "selecao_v11.parquet"
    old_selection = json.loads((PERF / "configs/run_pit_pit_completa.json").read_text(encoding="utf8"))["selection"]
    locais = json.loads((PERF / "locais.json").read_text("utf8"))
    for run in ["pit", "restated", "icpc09"]:
        base = json.loads((PERF / f"configs/run_{run}_pit_completa.json").read_text(encoding="utf8"))
        cfg = rewrite(base, replacements | {old_selection: str(selection)}) | {"output": str(EXEC / run / "regeneracao")}
        changed_keys = {k for k, v in flat(cfg).items() if flat(base).get(k) != v}
        allowed = {"output", "selection", "documents", "scope_policy"} | {k for k in changed_keys if k.startswith("stages[") and k.endswith((".config", ".accounts"))}
        if not changed_keys <= allowed:
            raise ValueError(f"run_{run}_v11: chaves inesperadas {changed_keys - allowed}")
        if run == "restated" and cfg["snapshot_cutoff"] != "2026-08-24":
            raise ValueError("corte da variante reapresentada mudou")
        (PERF / f"configs/run_{run}_v11.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
        if run != "icpc09":
            reint = json.loads((PERF / f"configs/reintegrar_{run}_pit_completa.json").read_text(encoding="utf8"))
            reint.update(source_partitions=str(EXEC / run / "regeneracao/integration_partitions"), output=str(EXEC / run / "reintegrado"))
            (PERF / f"configs/reintegrar_{run}_v11.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")
            (PERF / f"configs/lacunas_{run}_v11.json").write_text(json.dumps(
                {"partitions": str(EXEC / run / "reintegrado/partitions"), "documents": str(docs_path)}, ensure_ascii=False, indent=2), encoding="utf8")
    locais["v11"] = str(EXEC)
    (PERF / "locais.json").write_text(json.dumps(locais, ensure_ascii=False, indent=2), "utf8")
    receipt.update(configuracoes={Path(k).name: Path(v).name for k, v in replacements.items()}, selecao=str(selection.relative_to(ROOT)),
                   selecao_sha256=compute_file_sha256(selection), corte_reapresentado="2026-08-24")
    (OUT / "anexos_v11.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    log(json.dumps({k: v for k, v in receipt.items() if k not in ("configuracoes", "etapas")}, ensure_ascii=False, default=str))


PILOT = sorted(GATE + ["BR_CVM_024929", "BR_CVM_018368", "BR_CVM_021148", "BR_CVM_020451", "BR_CVM_014664", "BR_CVM_018414", FICTOR,
                      "BR_CVM_001970"])  # TIM, GEPA, Tenda, RNI, Schulz, Padtec, Fictor and one of the 32
PILOT_EXEC = Path("C:/motor_execucoes/v11_piloto")


def piloto():
    """Run configurations of the pilot variant v11_piloto (the v11 configurations with the 11 companies of PILOT), as the
    v10g pilot: the GATE companies must reproduce the v10g run apart from the scope policy fields."""
    selection = pl.read_parquet(ROUND15 / "selecao_v11.parquet").filter(pl.col("company_id").is_in(PILOT)).sort("company_id")
    if selection.height != len(PILOT):
        raise ValueError("companhia do piloto fora da seleção v11")
    pilot_path = OUT / "piloto_empresas.parquet"
    selection.write_parquet(pilot_path)
    full = json.loads((PERF / "configs/run_pit_v11.json").read_text(encoding="utf8"))["selection"]
    for run in ["pit", "restated", "icpc09"]:
        cfg = json.loads((PERF / f"configs/run_{run}_v11.json").read_text(encoding="utf8"))
        if cfg["selection"] != full:
            raise ValueError(f"run_{run}_v11: seleção diferente da v11")
        cfg.update(selection=str(pilot_path), output=str(PILOT_EXEC / run / "regeneracao"))
        (PERF / f"configs/run_{run}_v11_piloto.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
        if run != "icpc09":
            reint = json.loads((PERF / f"configs/reintegrar_{run}_v11.json").read_text(encoding="utf8"))
            reint.update(source_partitions=str(PILOT_EXEC / run / "regeneracao/integration_partitions"), output=str(PILOT_EXEC / run / "reintegrado"))
            (PERF / f"configs/reintegrar_{run}_v11_piloto.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")
            lac = json.loads((PERF / f"configs/lacunas_{run}_v11.json").read_text(encoding="utf8"))
            lac.update(partitions=str(PILOT_EXEC / run / "reintegrado/partitions"))
            (PERF / f"configs/lacunas_{run}_v11_piloto.json").write_text(json.dumps(lac, ensure_ascii=False, indent=2), encoding="utf8")
    locais = json.loads((PERF / "locais.json").read_text("utf8"))
    locais["v11_piloto"] = str(PILOT_EXEC)
    (PERF / "locais.json").write_text(json.dumps(locais, ensure_ascii=False, indent=2), "utf8")
    log(json.dumps({"piloto": PILOT, "selecao": str(pilot_path.relative_to(ROOT))}, ensure_ascii=False))


if __name__ == "__main__":
    {"fontes": fontes, "fictor": fictor, "projecao": projecao, "anexos": anexos, "piloto": piloto}[sys.argv[1]]()
