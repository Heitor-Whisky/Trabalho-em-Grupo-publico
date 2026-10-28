"""Painel contábil v16: a Rumo Logística (BR_CVM_023450) anexada aos insumos da v15.1 (PIT e ICPC 09) e da v15 (reapresentado), e as
configurações das rodadas (plano v16, fase 4; nada das versões anteriores é editado).

Executar da raiz, um passo por vez, no P314:
    python data/audits/v16_20261028/preparar_v16.py fontes    # ZIPs da CVM da Rumo Logística, com a conferência do método no GATE
    python data/audits/v16_20261028/preparar_v16.py projecao  # projeção por etapa, com a conferência do código de projeção no GATE
    python data/audits/v16_20261028/preparar_v16.py anexos    # contas candidatas, documentos, controles e configurações das rodadas
    python data/audits/v16_20261028/preparar_v16.py piloto    # rodada PIT do GATE e da Rumo Logística, para conferir antes da completa

Passo "fontes": o caminho do round5 (preparar_v11.treat: parser, identidade histórica, AccountingTreatment) nas seis ZIPs anuais em que a
companhia tem documento (DFP 2013-2015 e ITR 2014-2016, todos na versão 1), com a referência da v12 mais o complemento da v16
(data/research/round19/companies_reference_v16.parquet). Em cada ZIP o mesmo código tem de reproduzir o round5/canonical congelado das
três companhias do GATE. Saídas: data/research/round19/contabil_2011_2025/accounting_released/*.parquet, included_companies.parquet e
delivery_manifest.json (os dois últimos como nas pastas da v11). Recibo: fontes_v16.json.

Passo "projecao": antes, o código de projeção (preparar_v11.project) com as configurações das etapas da v15.1 tem de reproduzir, no GATE,
as contas candidatas congeladas da v15.1 (as linhas com os mesmos canonical_id). Depois, a projeção da pasta do round19 por etapa.
As configurações das etapas da v15 (reapresentado) só diferem das da v15.1 nos caminhos de documentos e contas (conferido): a mesma
projeção serve às duas. Recibo: projecao_v16.json.

Passo "anexos" (no molde de preparar_v15.anexos):
- contas candidatas: as da v15.1 mais as projetadas (PIT e ICPC 09) e as da v15 mais as projetadas (reapresentado); nenhuma linha
  anterior muda (conferido);
- documentos: os da v15.1 mais os da companhia (e os da v15 mais os da companhia, para o reapresentado);
- controles v11: os v10 mais os da companhia, pelo catálogo v6 e a política de controle da v15 (precisão, tolerância de comparação da
  política B v15, controladores e B4);
- configurações das etapas (v15.1 para PIT e ICPC 09; v15 para o reapresentado) com os controles e os documentos novos, e das rodadas
  com a seleção v16 (data/research/round19/selecao_v16.parquet) e saída em C:/motor_execucoes/v16_20261028. As chaves das correções da
  Fase 1 entram na Fase 5. Recibo: anexos_v16.json.

Passo "piloto": as configurações do PIT com a seleção do GATE e da Rumo Logística (piloto_empresas_v16.parquet) e saída em
C:/motor_execucoes/v16_piloto; conferir_piloto_v16.py compara depois as células do GATE com o painel reintegrado da v15.1.
"""
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("preparar_v15", ROOT / "data/audits/v15_20261024/preparar_v15.py")
P15 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P15)
P12, P = P15.P12, P15.P
log = P.log
COMPANY = "BR_CVM_023450"
ROUND19 = ROOT / "data/research/round19"
FOLDER = ROUND19 / "contabil_2011_2025"
SELECTION = ROUND19 / "selecao_v16.parquet"
REFERENCE = ROUND19 / "companies_reference_v16.parquet"
V15, V151 = ROOT / "data/audits/v15_20261024", ROOT / "data/audits/v15_1_20261026"
EXEC = Path("C:/motor_execucoes/v16_20261028")
PILOT_EXEC = Path("C:/motor_execucoes/v16_piloto")
CONFIGS = OUT / "configs"
ARCHIVES = [("dfp", 2013), ("dfp", 2014), ("dfp", 2015), ("itr", 2014), ("itr", 2015), ("itr", 2016)]
CONTROLS_V10, CONTROLS_V11 = V15 / "account_controls_reviewed_v10.parquet", OUT / "account_controls_reviewed_v11.parquet"
RUN_PIT, RUN_ICPC, RUN_RESTATED = V151 / "configs/run_pit_v15_1.json", V151 / "configs/run_icpc09_v15_1.json", V15 / "configs/run_restated_v15.json"


def reference_v16(targets):
    """The round5 reference with ``targets`` selected, and the supplement rows (v12 D1 and v16) of the targets appended in memory."""
    supplements = pl.read_parquet(REFERENCE).filter(pl.col("source_sheet").is_in(["supplement_v12", "supplement_v16"]))
    extra = set(supplements["internal_company_id"])
    ref = P.reference(set(targets) - extra)
    keys = set(ref["Empresas"][0])
    for row in supplements.filter(pl.col("internal_company_id").is_in(sorted(targets))).iter_rows(named=True):
        if any(c.get("internal_company_id") == row["internal_company_id"] or c.get("codigo_cvm") == row["codigo_cvm"] for c in ref["Empresas"]):
            raise ValueError(f"{row['internal_company_id']} já está na referência")
        ref["Empresas"].append({k: v for k, v in row.items() if k in keys} | {"selected": True})
    return ref


def fontes():
    ref = reference_v16({COMPANY} | set(P.GATE))
    receipt = {"companhia": COMPANY, "conferencia": {}, "arquivos": {}, "linhas": {}}
    target_dir = FOLDER / "accounting_released"
    target_dir.mkdir(parents=True, exist_ok=True)
    for kind, year in ARCHIVES:
        name = f"{kind}_{year}.parquet"
        path = P.archive(kind, year)
        receipt["arquivos"][str(path.relative_to(ROOT))] = P.compute_file_sha256(path)
        canonical = P.treat(path, kind, year, ref, P.POLICY["start"], P.POLICY["end"])
        old = pl.read_parquet(P.ROUND5 / "canonical" / name).filter(pl.col("company_id").is_in(P.GATE))
        same = canonical.filter(pl.col("company_id").is_in(P.GATE)).select(old.columns).sort("canonical_id").equals(old.sort("canonical_id"))
        receipt["conferencia"][name] = dict(linhas=old.height, identicas=same)
        if not same:
            raise ValueError(f"{name}: o método de hoje não reproduz o congelado para as companhias da conferência")
        part = canonical.filter(pl.col("company_id") == COMPANY)
        docs = part.select("document_id", "reference_date", "filing_version").unique().sort("reference_date")
        receipt["linhas"][name] = dict(linhas=part.height, documentos=docs.to_dicts())
        if not part.height:
            raise ValueError(f"{name}: a companhia não tem linha (o índice da ZIP tem documento dela)")
        target = target_dir / name
        if target.exists() and not pl.read_parquet(target).sort("canonical_id").equals(part.sort("canonical_id")):
            raise ValueError(f"{target} existe com conteúdo diferente")
        if not target.exists():
            P.atomic_write_parquet(target, part)
        log(name, "conferência", old.height, same, "| companhia:", part.height, docs.height)
    shutil.copyfile(P.ROUND5 / "delivery_manifest.json", FOLDER / "delivery_manifest.json")
    included = pl.read_parquet(P.ROUND5 / "included_companies.parquet")
    sel = pl.read_parquet(SELECTION).filter(pl.col("company_id") == COMPANY)
    sel.select(included.columns).cast(included.schema).write_parquet(FOLDER / "included_companies.parquet")
    receipt["documentos"] = sum(len(v["documentos"]) for v in receipt["linhas"].values())
    (OUT / "fontes_v16.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    log(json.dumps({"documentos": receipt["documentos"], "linhas": sum(v["linhas"] for v in receipt["linhas"].values())}, ensure_ascii=False))


def stage_paths_differ_only_in_inputs():
    """The v15 (restated) and v15.1 stage configurations differ only in the documents path (prepare() does not read it)."""
    flat, _ = P12._helpers()
    pit, restated = json.loads(RUN_PIT.read_text("utf8")), json.loads(RUN_RESTATED.read_text("utf8"))
    out = {}
    for a, b in zip(pit["stages"], restated["stages"]):
        x, y = flat(json.loads(Path(a["config"]).read_text("utf8"))), flat(json.loads(Path(b["config"]).read_text("utf8")))
        out[a["name"]] = sorted(k for k in set(x) | set(y) if x.get(k) != y.get(k))
    return out


def projecao():
    P.EXEC = EXEC  # staging of the projection
    run = json.loads(RUN_PIT.read_text("utf8"))
    receipt = {"diferencas_v15_v15_1_nas_etapas": stage_paths_differ_only_in_inputs(), "conferencia": {}, "projecao": {}}
    if any(set(v) - {"documents"} for v in receipt["diferencas_v15_v15_1_nas_etapas"].values()):
        raise ValueError(f"configurações das etapas da v15 e da v15.1 diferem além dos documentos: {receipt['diferencas_v15_v15_1_nas_etapas']}")
    gate_dir = EXEC / "conferencia_gate"
    (gate_dir / "accounting_released").mkdir(parents=True, exist_ok=True)
    for path in sorted((P.ROUND5 / "accounting_released").glob("*.parquet")):
        frame, target = pl.read_parquet(path).filter(pl.col("company_id").is_in(P.GATE)), gate_dir / "accounting_released" / path.name
        if not (target.exists() and pl.read_parquet(target).equals(frame)):
            P.atomic_write_parquet(target, frame)
    for name in ["included_companies.parquet", "delivery_manifest.json"]:
        shutil.copyfile(P.ROUND5 / name, gate_dir / name)
    for stage in run["stages"]:
        cache, _ = P.project(gate_dir, stage, "conferencia_gate")
        old = pl.read_parquet(stage["accounts"])
        frozen = old.filter(pl.col("canonical_id").is_in(cache["canonical_id"].implode()))
        same = cache.select(old.columns).sort("canonical_id").equals(frozen.sort("canonical_id"))
        receipt["conferencia"][stage["name"]] = dict(projetadas=cache.height, congeladas=frozen.height, identicas=same)
        log("conferência", stage["name"], cache.height, frozen.height, same)
        if not same:
            raise ValueError(f"{stage['name']}: a projeção de hoje não reproduz as contas candidatas da v15.1 no GATE")
    for stage in run["stages"]:
        cache, docs = P.project(FOLDER, stage, "rumo_logistica")
        if set(cache["company_id"].unique().to_list()) != {COMPANY}:
            raise ValueError(f"projeção {stage['name']}: companhias inesperadas")
        receipt["projecao"][stage["name"]] = dict(linhas=cache.height, documentos=docs.height if docs is not None else None)
        log("projeção", stage["name"], cache.height)
    (OUT / "projecao_v16.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf8")


def projected(stage):
    """The projection of the company for one stage (from the staging of the projecao step)."""
    P.EXEC = EXEC
    return P.project(FOLDER, stage, "rumo_logistica")


def append(old_path, added, label):
    old = pl.read_parquet(old_path)
    new = pl.concat([old, added.select(old.columns)], how="vertical_relaxed")
    if new.schema != old.schema or new["canonical_id"].is_duplicated().any() or not new.head(old.height).equals(old):
        raise ValueError(f"{label}: linhas anteriores alteradas ou canonical_id repetido")
    return new, old.height


def controls_v11(basic_cfg):
    from marketdata.services.accounting_controls import AccountingControls, EQUATIONS
    old = pl.read_parquet(CONTROLS_V10)
    catalog = json.loads(P15.CATALOG_V6.read_text("utf8"))
    policy_b = json.loads(Path(json.loads(RUN_PIT.read_text("utf8"))["comparability_policy"]).read_text("utf8"))
    policy = {"precision_evidence": basic_cfg.get("precision_evidence", {}), "comparison_allowance": policy_b["comparison_allowance"],
              "owners_total_without_nci": P12.OWNERS_RULE, "equity_supported_by_subaccounts": P15.EQUITY_RULE}
    codes = sorted({c for terms in EQUATIONS.values() for _, c, _ in terms} | {"1.01", "1.02", "1.01.01", "1.01.02", "2.03.09"})
    accounts = pl.col("account_code").is_in(codes) | pl.col("account_code").str.contains(r"^2\.03\.\d+$")
    frame = pl.concat([pl.read_parquet(q) for q in sorted((FOLDER / "accounting_released").glob("*.parquet"))])
    added = AccountingControls(catalog, policy).transform(frame.filter(accounts))["accounts"].select(old.columns)
    if added["canonical_id"].is_in(old["canonical_id"].implode()).any():
        raise ValueError("controle da companhia já existe nos v10")
    controls = pl.concat([old, added]).sort("canonical_id")
    P.atomic_write_parquet(CONTROLS_V11, controls)
    return {"linhas_v10": old.height, "linhas_novas": added.height, "sha256": P.compute_file_sha256(CONTROLS_V11),
            "politica": {k: (v if isinstance(v, dict) and "version" in v else "...") for k, v in policy.items()}}


def stage_configs(run, replacements, suffix):
    flat, rewrite = P12._helpers()
    out = {}
    paths = [Path(s["config"]) for s in run["stages"]]
    if suffix == "":
        paths.append(V151 / "individual_config_icpc09_v15_1.json")
    for path in paths:
        cfg = json.loads(path.read_text("utf8"))
        new = rewrite(cfg, replacements)
        changed = {k for k, v in flat(new).items() if flat(cfg).get(k) != v}
        if not changed <= {"account_controls", "documents"} or "account_controls" not in changed:
            raise ValueError(f"{path.name}: chaves alteradas além de controles e documentos: {changed}")
        target = OUT / (path.stem.replace("_v15_1", "").replace("_v15", "") + f"_v16{suffix}.json")
        target.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf8")
        out[str(path)] = str(target)
    return out


def anexos():
    flat, rewrite = P12._helpers()
    pit, icpc, restated = (json.loads(p.read_text("utf8")) for p in (RUN_PIT, RUN_ICPC, RUN_RESTATED))
    receipt = {"etapas": {}}
    accounts, accounts_r, new_docs = {}, {}, None
    for stage, stage_r in zip(pit["stages"], restated["stages"]):
        cache, docs = projected(stage)
        if stage["engine"] == "basic":
            new_docs = docs
        for runs, source, target, label in ((accounts, stage["accounts"], OUT / f"{stage['name']}_candidate_accounts_v16.parquet", "pit"),
                                            (accounts_r, stage_r["accounts"], OUT / f"{stage['name']}_candidate_accounts_v16_reapresentado.parquet", "reapresentado")):
            new, before = append(source, cache, f"{stage['name']} ({label})")
            P.atomic_write_parquet(target, new)
            runs[stage["name"]] = target
            receipt["etapas"][f"{stage['name']}_{label}"] = dict(linhas=new.height, anteriores=before, anexadas=new.height - before,
                                                                 sha256=P.compute_file_sha256(target))
        log(stage["name"], cache.height)
    documents = {}
    for label, source, target in (("pit", pit["documents"], OUT / "documents_v16.parquet"),
                                  ("reapresentado", restated["documents"], OUT / "documents_v16_reapresentado.parquet")):
        old = pl.read_parquet(source)
        new = pl.concat([old, new_docs.select(old.columns).cast(old.schema)])
        if new["document_key"].is_duplicated().any() or set(new_docs["company_id"]) != {COMPANY}:
            raise ValueError("documentos: chave repetida ou companhia inesperada")
        P.atomic_write_parquet(target, new)
        documents[label] = target
        receipt[f"documentos_{label}"] = dict(anteriores=old.height, anexados=new_docs.height, sha256=P.compute_file_sha256(target))
    basic_cfg = json.loads(Path(pit["stages"][0]["config"]).read_text("utf8"))
    receipt["controles"] = controls_v11(basic_cfg)
    log(json.dumps(receipt["controles"], ensure_ascii=False))
    common = {str(CONTROLS_V10): str(CONTROLS_V11)}
    configs_pit = stage_configs(pit, common | {pit["documents"]: str(documents["pit"])}, "")
    configs_r = stage_configs(restated, common | {restated["documents"]: str(documents["reapresentado"])}, "_reapresentado")
    replacements = {pit["selection"]: str(SELECTION), pit["documents"]: str(documents["pit"])} | configs_pit | {
        s["accounts"]: str(accounts[s["name"]]) for s in pit["stages"]}
    replacements_r = {restated["selection"]: str(SELECTION), restated["documents"]: str(documents["reapresentado"])} | configs_r | {
        s["accounts"]: str(accounts_r[s["name"]]) for s in restated["stages"]}
    CONFIGS.mkdir(exist_ok=True)
    for run, base, repl in (("pit", pit, replacements), ("icpc09", icpc, replacements), ("restated", restated, replacements_r)):
        cfg = rewrite(base, repl) | {"output": str(EXEC / run / "regeneracao")}
        changed = {k for k, v in flat(cfg).items() if flat(base).get(k) != v}
        allowed = {"output", "selection", "documents"} | {k for k in changed if k.startswith("stages[") and k.endswith((".config", ".accounts"))}
        if not changed <= allowed or not {"selection", "documents"} <= changed:
            raise ValueError(f"run_{run}_v16: chaves inesperadas {changed - allowed}")
        (CONFIGS / f"run_{run}_v16.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    for run, folder in (("pit", V151), ("restated", V15)):
        tag = "v15_1" if folder == V151 else "v15"
        reint = json.loads((folder / f"configs/reintegrar_{run}_{tag}.json").read_text("utf8"))
        reint.update(source_partitions=str(EXEC / run / "regeneracao/integration_partitions"), output=str(EXEC / run / "reintegrado"))
        (CONFIGS / f"reintegrar_{run}_v16.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")
        gaps = json.loads((folder / f"configs/lacunas_{run}_{tag}.json").read_text("utf8"))
        gaps.update(partitions=str(EXEC / run / "reintegrado/partitions"), documents=str(documents["pit" if run == "pit" else "reapresentado"]))
        (CONFIGS / f"lacunas_{run}_v16.json").write_text(json.dumps(gaps, ensure_ascii=False, indent=2), encoding="utf8")
        if run == "pit":  # final audit against the v15.1 cells (the release-panel's gap gate)
            final = gaps | {"baseline": str(V151 / "pit/lacunas_final/celulas.parquet")}
            (CONFIGS / "lacunas_pit_v16_final.json").write_text(json.dumps(final, ensure_ascii=False, indent=2), encoding="utf8")
    receipt["configuracoes"] = {Path(k).name: Path(v).name for k, v in {**replacements, **replacements_r}.items()}
    receipt["selecao"] = {str(SELECTION.relative_to(ROOT)): P.compute_file_sha256(SELECTION)}
    (OUT / "anexos_v16.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    log(json.dumps({k: v for k, v in receipt.items() if k != "configuracoes"}, ensure_ascii=False, default=str)[:2500])


def piloto():
    sel = pl.read_parquet(SELECTION)
    selection = sel.filter(pl.col("company_id").is_in(sorted({COMPANY, *P.GATE}))).sort("company_id")
    target = OUT / "piloto_empresas_v16.parquet"
    selection.write_parquet(target)
    cfg = json.loads((CONFIGS / "run_pit_v16.json").read_text("utf8"))
    pilot = cfg | {"selection": str(target), "output": str(PILOT_EXEC / "pit" / "regeneracao")}
    (CONFIGS / "run_pit_piloto_v16.json").write_text(json.dumps(pilot, ensure_ascii=False, indent=2), encoding="utf8")
    reint = json.loads((CONFIGS / "reintegrar_pit_v16.json").read_text("utf8"))
    reint.update(source_partitions=str(PILOT_EXEC / "pit/regeneracao/integration_partitions"), output=str(PILOT_EXEC / "pit/reintegrado"))
    (CONFIGS / "reintegrar_pit_piloto_v16.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")
    log(json.dumps({"piloto": selection["company_id"].to_list()}, ensure_ascii=False))


if __name__ == "__main__":
    {"fontes": fontes, "projecao": projecao, "anexos": anexos, "piloto": piloto}[sys.argv[1]]()
