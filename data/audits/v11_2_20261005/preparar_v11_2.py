"""Painel contábil v11.2: a Smiles S.A. original (CVM 023140, tema E21) anexada aos insumos da v11; nada da v11 é editado.

Executar da raiz, um passo por vez (staging em C:\\motor_execucoes, como na v11):
    python data/audits/v11_2_20261005/preparar_v11_2.py fontes      # extrai as ZIPs da CVM (2011-2025) da 023140, com a conferência do método
    python data/audits/v11_2_20261005/montar_universo_v11_2.py      # seleção, universo e referência v11.2 (round16)
    python data/audits/v11_2_20261005/preparar_v11_2.py projecao    # projeção por etapa, depois de conferir o código nas 3 companhias do GATE
    python data/audits/v11_2_20261005/preparar_v11_2.py anexos      # contas, documentos, controles e configurações v11.2 (linhas da v11 primeiro e intactas)
    python data/audits/v11_2_20261005/preparar_v11_2.py piloto      # configurações do piloto (Smiles + GATE) para uma rodada curta antes da completa
O método é o da v11 (data/audits/v11_20261004/preparar_v11.py, importado sem mudança de regra): mesmo parser, identidade histórica,
AccountingTreatment, projeção das etapas basic, legacy e current com as configurações da v10f, catálogo documental v3 e política de escopo
v11. Só muda o que a Smiles exige:
- a Smiles S.A. não está na aba de referência (a aba põe o SMLE3 na Smiles Fidelidade, CVM 024252; são emissores distintos, ver
  data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa). A referência é complementada em memória com o registro da 023140
  (CNPJ 15.912.764/0001-20, setor do cadastro da CVM); a planilha não é editada, para os reference_id e os manifestos antigos não mudarem;
- só há documentos de 2012 a 2017: não há DFP 2010 nem ITR 2026 da companhia (registro de 25/04/2013 a 01/07/2017);
- insumos: contas, documentos e controles da v11 mais as linhas da Smiles (as da v11 vêm primeiro, conferidas); seleção v11.2 (369).
Trava de saída: as 368 companhias da v11 idênticas (conferida na rodada, na reintegração e na entrega).
"""
import importlib.util
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("preparar_v11", ROOT / "data/audits/v11_20261004/preparar_v11.py")
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)
SMILES = "BR_CVM_023140"
TEMPLATE = "BR_CVM_024252"  # a Smiles Fidelidade only supplies the record layout of the reference; nothing of it is copied as data
ROUND16 = ROOT / "data/research/round16"
FOLDER = ROUND16 / "contabil_2011_2025"
V11 = ROOT / "data/audits/v11_20261004"
PERF = ROOT / "data/audits/desempenho_20261003"
EXEC = Path("C:/motor_execucoes/v11_2_20261005")
PILOT_EXEC = Path("C:/motor_execucoes/v11_2_piloto")
IDENTITY = json.loads((ROOT / "data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa/identidade.json").read_text("utf8")) \
    if (ROOT / "data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa/identidade.json").exists() else {}
RECORD = dict(cnpj="15.912.764/0001-20", cnpj_digits="15912764000120", codigo_cvm="023140", nome_empresarial="SMILES S.A.",
              setor_atividade_cvm="Comércio (Atacado e Varejo)", external_company_id="CVM023140", internal_company_id=SMILES, resolved_cvm_code="023140")
P.EXEC, P.OUT = EXEC, OUT
log = P.log


def reference():
    """The round5 reference with the GATE companies and the Smiles S.A. selected (the latter supplemented in memory)."""
    ref = P.reference(set(P.GATE))
    template = next(c for c in ref["Empresas"] if c.get("internal_company_id") == TEMPLATE)
    if any(c.get("internal_company_id") == SMILES or c.get("codigo_cvm") == RECORD["codigo_cvm"] for c in ref["Empresas"]):
        raise ValueError("a 023140 já está na referência: o complemento v11.2 não se aplica")
    record = dict(template, **RECORD, **{k: IDENTITY[k] for k in ("nome_empresarial", "setor_atividade_cvm") if k in IDENTITY},
                  nome_anterior_cvm=None, tickers_observados="SMLE3", quantidade_tickers=1, situacao_registro_cvm="Cancelada",
                  reference_row_id="v11_2_e21_" + RECORD["codigo_cvm"], reconciliation_rule="supplement_v11_2_e21", reconciliation_status="confirmed",
                  reconciliation_note="Complemento em memória da revisão v11.2 (tema E21); a planilha de referência não é editada", selected=True)
    ref["Empresas"].append(record)
    return ref


def fontes():
    ref = reference()
    receipt = {"companhia": SMILES, "conferencia": {}, "arquivos": {}, "linhas": {}}
    for kind, year in [(k, y) for y in range(2011, 2026) for k in ("dfp", "itr")]:
        name = f"{kind}_{year}.parquet"
        path = P.archive(kind, year)
        receipt["arquivos"][str(path.relative_to(ROOT))] = P.compute_file_sha256(path)
        canonical = P.treat(path, kind, year, ref, P.POLICY["start"], P.POLICY["end"])
        if canonical is None:
            raise ValueError(f"{name}: nenhuma linha (nem das companhias da conferência)")
        old = pl.read_parquet(P.ROUND5 / "canonical" / name).filter(pl.col("company_id").is_in(P.GATE))
        new = canonical.filter(pl.col("company_id").is_in(P.GATE)).select(old.columns)
        same = new.sort("canonical_id").equals(old.sort("canonical_id"))
        receipt["conferencia"][name] = dict(linhas=old.height, identicas=same)
        if not same:
            raise ValueError(f"{name}: o método de hoje não reproduz o congelado para as companhias da conferência")
        part = canonical.filter(pl.col("company_id") == SMILES)
        receipt["linhas"][name] = part.height
        target = FOLDER / "accounting_released" / name
        if part.height:
            if target.exists() and not pl.read_parquet(target).sort("canonical_id").equals(part.sort("canonical_id")):
                raise ValueError(f"{target} existe com conteúdo diferente")
            if not target.exists():
                P.atomic_write_parquet(target, part)
        log(name, "conferência", old.height, same, "| Smiles:", part.height)
        del canonical
    (OUT / "fontes_v11_2.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf8")


def projecao():
    """Projection of the Smiles by stage after checking the projection code on the GATE (as the v11 step)."""
    ref_dir = ROUND16 / "projecao_ref"
    ref_dir.mkdir(parents=True, exist_ok=True)
    sel = pl.read_parquet(ROUND16 / "selecao_v11_2.parquet").filter(pl.col("company_id") == SMILES)
    if sel.height != 1:
        raise ValueError("rode montar_universo_v11_2.py antes: a seleção v11.2 não tem a Smiles")
    sel.write_parquet(ref_dir / "selecao_v11.parquet")  # name expected by preparar_v11.projecao (it filters the companies present in the folder)
    P.ROUND15, P.ALL_DIRS, P.DIRS = ref_dir, {"2011_2025": FOLDER}, {"2011_2025": FOLDER}
    P.projecao()
    (OUT / "projecao_v11_2.json").write_text((OUT / "projecao_v11.json").read_text("utf8"), encoding="utf8")
    (OUT / "projecao_v11.json").unlink()


def _helpers():
    sys.path.insert(0, str(ROOT / "data/audits/v10g_20261003"))
    from preparar_v10g import flat, rewrite
    return flat, rewrite


def anexos():
    """Appended accounts, documents and controls (v11.2) and the stage and run configurations; the v11 rows stay first and intact."""
    flat, rewrite = _helpers()
    run_pit = json.loads((PERF / "configs/run_pit_v11.json").read_text(encoding="utf8"))
    receipt = {"companhia": SMILES, "etapas": {}}
    accounts = {}
    for stage in P.RUN["stages"]:
        old = pl.read_parquet(V11 / f"{stage['name']}_candidate_accounts_v11.parquet")
        new = P.project(FOLDER, stage, "2011_2025")[0].select(old.columns)
        merged = pl.concat([old, new], how="vertical_relaxed")
        if merged.schema != old.schema or not merged.head(old.height).equals(old) or merged["canonical_id"].is_duplicated().any() or set(new["company_id"]) != {SMILES}:
            raise ValueError(f"{stage['name']}: linhas da v11 alteradas, canonical_id repetido ou companhia fora da Smiles")
        target = OUT / f"{stage['name']}_candidate_accounts_v11_2.parquet"
        P.atomic_write_parquet(target, merged)
        accounts[stage["name"]] = target
        receipt["etapas"][stage["name"]] = dict(linhas_v11=old.height, anexadas=new.height, sha256=P.compute_file_sha256(target))
        log(stage["name"], "+", new.height)
    documents = pl.read_parquet(V11 / "documents_v11.parquet")
    basic = next(s for s in P.RUN["stages"] if s["engine"] == "basic")
    docs_new = P.project(FOLDER, basic, "2011_2025")[1].select(documents.columns).cast(documents.schema).sort("company_id", "reference_date", "filing_version", maintain_order=True)
    merged_docs = pl.concat([documents, docs_new])
    if merged_docs["document_key"].is_duplicated().any() or not merged_docs.head(documents.height).equals(documents) or set(docs_new["company_id"]) != {SMILES}:
        raise ValueError("documentos: chave repetida, linhas da v11 alteradas ou documento de outra companhia")
    docs_path = OUT / "documents_v11_2.parquet"
    P.atomic_write_parquet(docs_path, merged_docs)
    receipt.update(documentos_anexados=docs_new.height, documentos_sha256=P.compute_file_sha256(docs_path))
    basic_cfg = json.loads(Path(json.loads((PERF / "configs/run_pit_v11.json").read_text(encoding="utf8"))["stages"][0]["config"]).read_text(encoding="utf8"))
    controls_old = pl.read_parquet(V11 / "account_controls_reviewed_v6.parquet")
    frame = pl.concat([pl.read_parquet(p) for p in sorted((FOLDER / "accounting_released").glob("*.parquet"))])
    added = P.controls_for([frame], P.CATALOG_V3, basic_cfg, P.RUN).select(controls_old.columns)
    controls = pl.concat([controls_old, added]).sort("canonical_id")
    if controls["canonical_id"].is_duplicated().any() or not controls_old.sort("canonical_id").equals(controls.filter(~pl.col("canonical_id").is_in(added["canonical_id"].implode()))):
        raise ValueError("controle repetido ou controle da v11 alterado")
    controls_path = OUT / "account_controls_reviewed_v7.parquet"
    P.atomic_write_parquet(controls_path, controls)
    receipt.update(controles_anexados=added.height, controles_sha256=P.compute_file_sha256(controls_path))
    # Stage configurations: the v11 ones with only the controls and the documents replaced.
    replacements = {basic_cfg["account_controls"]: str(controls_path), run_pit["documents"]: str(docs_path)}
    stage_configs = {}
    for stage in run_pit["stages"]:
        path = Path(stage["config"])
        cfg = json.loads(path.read_text(encoding="utf8"))
        new = rewrite(cfg, replacements)
        changed = {k for k, v in flat(new).items() if flat(cfg).get(k) != v}
        if not changed <= {"account_controls", "documents"}:
            raise ValueError(f"{path.name}: chaves alteradas além de controles e documentos: {changed}")
        target = OUT / path.name.replace("_v11.json", "_v11_2.json")
        target.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf8")
        stage_configs[str(path)] = str(target)
    individual = V11 / "individual_config_icpc09_v11.json"
    cfg = json.loads(individual.read_text(encoding="utf8"))
    new = rewrite(cfg, replacements)
    target = OUT / "individual_config_icpc09_v11_2.json"
    target.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf8")
    stage_configs[str(individual)] = str(target)
    selection = ROUND16 / "selecao_v11_2.parquet"
    replacements |= stage_configs | {s["accounts"]: str(accounts[s["name"]]) for s in run_pit["stages"]} | {run_pit["selection"]: str(selection)}
    locais = json.loads((PERF / "locais.json").read_text("utf8"))
    for run in ["pit", "restated", "icpc09"]:
        base = json.loads((PERF / f"configs/run_{run}_v11.json").read_text(encoding="utf8"))
        cfg = rewrite(base, replacements) | {"output": str(EXEC / run / "regeneracao")}
        changed = {k for k, v in flat(cfg).items() if flat(base).get(k) != v}
        allowed = {"output", "selection", "documents"} | {k for k in changed if k.startswith("stages[") and k.endswith((".config", ".accounts"))}
        if not changed <= allowed:
            raise ValueError(f"run_{run}_v11_2: chaves inesperadas {changed - allowed}")
        (PERF / f"configs/run_{run}_v11_2.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
        if run != "icpc09":
            reint = json.loads((PERF / f"configs/reintegrar_{run}_v11.json").read_text(encoding="utf8"))
            reint.update(source_partitions=str(EXEC / run / "regeneracao/integration_partitions"), output=str(EXEC / run / "reintegrado"))
            (PERF / f"configs/reintegrar_{run}_v11_2.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")
            (PERF / f"configs/lacunas_{run}_v11_2.json").write_text(json.dumps(
                {"partitions": str(EXEC / run / "reintegrado/partitions"), "documents": str(docs_path)}, ensure_ascii=False, indent=2), encoding="utf8")
    locais["v11_2"] = str(EXEC)
    (PERF / "locais.json").write_text(json.dumps(locais, ensure_ascii=False, indent=2), "utf8")
    receipt.update(configuracoes={Path(k).name: Path(v).name for k, v in replacements.items()}, selecao=str(selection.relative_to(ROOT)),
                   selecao_sha256=P.compute_file_sha256(selection))
    (OUT / "anexos_v11_2.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    log(json.dumps({k: v for k, v in receipt.items() if k not in ("configuracoes", "etapas")}, ensure_ascii=False, default=str))


PILOT = sorted(P.GATE + [SMILES, "BR_CVM_024252"])  # GATE (conferência de identidade com a v11) + a Smiles e a Smiles Fidelidade (emissores distintos)


def piloto():
    selection = pl.read_parquet(ROUND16 / "selecao_v11_2.parquet").filter(pl.col("company_id").is_in(PILOT)).sort("company_id")
    if selection.height != len(PILOT):
        raise ValueError("companhia do piloto fora da seleção v11.2")
    pilot_path = OUT / "piloto_empresas.parquet"
    selection.write_parquet(pilot_path)
    for run in ["pit", "restated", "icpc09"]:
        cfg = json.loads((PERF / f"configs/run_{run}_v11_2.json").read_text(encoding="utf8"))
        cfg.update(selection=str(pilot_path), output=str(PILOT_EXEC / run / "regeneracao"))
        (PERF / f"configs/run_{run}_v11_2_piloto.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
        if run != "icpc09":
            reint = json.loads((PERF / f"configs/reintegrar_{run}_v11_2.json").read_text(encoding="utf8"))
            reint.update(source_partitions=str(PILOT_EXEC / run / "regeneracao/integration_partitions"), output=str(PILOT_EXEC / run / "reintegrado"))
            (PERF / f"configs/reintegrar_{run}_v11_2_piloto.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")
            lac = json.loads((PERF / f"configs/lacunas_{run}_v11_2.json").read_text(encoding="utf8"))
            lac.update(partitions=str(PILOT_EXEC / run / "reintegrado/partitions"))
            (PERF / f"configs/lacunas_{run}_v11_2_piloto.json").write_text(json.dumps(lac, ensure_ascii=False, indent=2), encoding="utf8")
    locais = json.loads((PERF / "locais.json").read_text("utf8"))
    locais["v11_2_piloto"] = str(PILOT_EXEC)
    (PERF / "locais.json").write_text(json.dumps(locais, ensure_ascii=False, indent=2), "utf8")
    log(json.dumps({"piloto": PILOT}, ensure_ascii=False))


if __name__ == "__main__":
    {"fontes": fontes, "projecao": projecao, "anexos": anexos, "piloto": piloto}[sys.argv[1]]()
