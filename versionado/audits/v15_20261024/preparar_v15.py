"""Painel contábil v15: insumos novos e configurações das rodadas (plano v15 de 24/10/2026; nada das versões anteriores é editado).

Executar da raiz, um passo por vez:
    python data/audits/v15_20261024/preparar_v15.py fontes   # DFP 2026 (A7) das companhias da seleção, com a conferência do método
    python data/audits/v15_20261024/preparar_v15.py anexos   # versões do RAD, regras, controles, políticas e configurações das rodadas

Passo "fontes" (A7): o arquivo dfp_cia_aberta_2026.zip dos dados abertos da CVM (baixado em 24/10/2026; até então só existia o ITR
2026) tratado pelo caminho do round5 (preparar_v11.treat: parser, identidade histórica, AccountingTreatment), com a referência da v12
(preparar_v12.reference_v12) e só as companhias da seleção v12. Antes, o mesmo código trata o ITR 2026 e tem de reproduzir o congelado
do round13 nas três companhias da conferência (GATE). Saída: data/research/round18/contabil_dfp_2026/accounting_released/dfp_2026.parquet.
Recibo: fontes_v15.json.

Passo "anexos" (depois da coleta e da montagem das versões do RAD, data/research/rad_versoes_20261024):
- versões anteriores do RAD (C1): as partições montadas (rad_{dfp,itr}_<ano>.parquet) das companhias da seleção vão para
  data/research/round18/contabil_rad_versoes, sem os documentos que o catálogo documental revisado já traz (mesma document_key), e só
  se a conferência da montagem (versão sobrevivente da amostra contra as partições publicadas) for 100% idêntica, inclusive as datas;
- regras v6 e metadados v6: as regras de controle v5 e de metadados v5 de um documento valem também para as versões anteriores do
  mesmo documento quando a linha da versão anterior é a mesma (demonstração, conta, escopo, janela, ordem) e tem o mesmo valor bruto
  da linha corrigida (o mesmo erro da fonte, por exemplo a escala); cada regra copiada aponta a de origem (cloned_from). Uma linha da
  versão anterior com outro valor não recebe a regra e passa pelos controles como qualquer linha. Antes, as regras de escala da v12 cuja
  prova está no próprio documento (c2/escala_evidencia_no_documento.json: Wilson Sons, ITR 1T21) passam à data de recebimento, e entram as
  correções de valor com prova no PDF do próprio documento (c2/regras_valor.json: PL da Vittia no ITR 3T22, da Viver no ITR 3T21, da CBA
  no ITR 3T22 e da CESP no ITR 2T22) e as regras de escala dos ITR de 2012 da Sergen (c2/regras_escala.json: escala declarada MIL
  contradita pelo próprio documento; uma regra por linha, geradas aqui e conferidas pelo número de linhas e pelo sha256 revisados);
- contas candidatas e documentos v15: os da v12 mais a projeção, por etapa, das duas pastas novas (DFP 2026 e versões do RAD), pelo
  mesmo código (preparar_v11.project); nenhuma linha da v12 muda (conferido);
- controles v10: os v9 mais os controles das linhas novas (catálogo v6, mesma política) e, nos documentos com linhas restritas pela
  equação do balanço, a regra B4 (equity_supported_by_subaccounts): só as linhas cujo tratamento passa a ter a marca da regra são
  substituídas;
- política B v15 = B v14 (a regra B5, route_disagreement_action, fica desligada: o piloto mostrou que a rota do documento corrente se
  afasta do reapresentado; ver piloto/b5_rota_documento_corrente.json); dicionário básico v15 = v10d + same_document_growth.
  zero_comparative_from_prior_document (B11); política de escopo v15 = v12 + as janelas de c2/escopo_v15.json (comparativos
  consolidados zerados da Sabesp e da CSU em que o individual do mesmo documento é o equivalente); configurações das etapas e das rodadas PIT, reapresentada e ICPC 09 (PIT e ICPC 09 com o
  conhecimento adiado da v14.1), reintegração e lacunas (com as antecessoras de maturidade da base), saída em C:/motor_execucoes/v15_20261024.
Recibo: anexos_v15.json.
"""
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
V12 = ROOT / "data/audits/v12_20261016"
_spec = importlib.util.spec_from_file_location("preparar_v12", V12 / "preparar_v12.py")
P12 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P12)
P = P12.P
log = P.log
ROUND18 = ROOT / "data/research/round18"
SELECTION = ROOT / "data/research/round17/selecao_v12.parquet"
V13, V14, V141 = (ROOT / f"data/audits/{d}" for d in ("v13_20261018", "v14_20261019", "v14_1_20261019"))
EXEC = Path("C:/motor_execucoes/v15_20261024")
CONFIGS = OUT / "configs"
RAD_BUILD = Path("C:/motor_execucoes/rad_versoes_20261024/contabil")
RAD_DIR, DFP26_DIR = ROUND18 / "contabil_rad_versoes", ROUND18 / "contabil_dfp_2026"
CATALOG_V5, CATALOG_V6 = V13 / "documentary_control_rules_v5.json", OUT / "documentary_control_rules_v6.json"
METADATA_V5, METADATA_V6 = V13 / "documentary_metadata_v5.json", OUT / "documentary_metadata_v6.json"
CONTROLS_V9, CONTROLS_V10 = V13 / "account_controls_reviewed_v9.parquet", OUT / "account_controls_reviewed_v10.parquet"
DOCS_V12, DOCS_V15 = V12 / "documents_v12.parquet", OUT / "documents_v15.parquet"
POLICY_V14, POLICY_V15 = V14 / "policy_B_v14.json", OUT / "policy_B_v15.json"
DICT_BASIC, DICT_V15 = ROOT / "data/audits/v10d_20261001/basic_dictionary_v10d.json", OUT / "basic_dictionary_v15.json"
SCOPE_V12, SCOPE_V15 = V12 / "escopo/scope_policy_v12.json", OUT / "scope_policy_v15.json"
BASE_CONFIG = ROOT / "data/exports/mestrado_didatico_v14_1_20261019/config_used.json"
AUTH = "Plano v15 aprovado pelo pesquisador em 24/10/2026 (regras B1-B11 adotadas como recomendado); cada aplicação é hipótese marcada."
EQUITY_RULE = {"version": "equity-supported-by-subaccounts-v15-20261024"}
ROUTE_RULE = {"version": "current-document-route-v15-20261024", "prefer": "current_document_route", "authorization": AUTH}
ZERO_RULE = {"version": "zero-comparative-prior-document-v15-20261024", "authorization": AUTH}
MATCH = ["company_id", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column",
         "exercise_order"]


def fontes():
    selection = pl.read_parquet(SELECTION)["company_id"].to_list()
    receipt = {"conferencia": {}, "arquivos": {}}
    # method check: today's code reproduces the frozen ITR 2026 of the GATE companies
    itr = P.archive("itr", 2026)
    ref = P12.reference_v12(list(P.GATE))
    canonical = P.treat(itr, "itr", 2026, ref, "2026-01-01", "2026-12-31")
    old = pl.read_parquet(P.ROUND13 / "accounting_released/itr_2026.parquet").filter(pl.col("company_id").is_in(P.GATE))
    same = canonical.filter(pl.col("company_id").is_in(P.GATE)).select(old.columns).sort("canonical_id").equals(old.sort("canonical_id"))
    receipt["conferencia"]["itr_2026"] = dict(linhas=old.height, identicas=same)
    log("conferência itr_2026", old.height, same)
    if not same:
        raise ValueError("o método de hoje não reproduz o ITR 2026 congelado nas companhias da conferência")
    path = P.archive("dfp", 2026)
    receipt["arquivos"][str(path.relative_to(ROOT))] = P.compute_file_sha256(path)
    import zipfile, io
    meta = pl.read_csv(io.BytesIO(zipfile.ZipFile(path).read("dfp_cia_aberta_2026.csv")), separator=";", encoding="latin1", infer_schema=False)
    present = sorted({"BR_CVM_" + c.zfill(6) for c in meta["CD_CVM"].to_list()} & set(selection))
    ref = P12.reference_v12(present)
    canonical = P.treat(path, "dfp", 2026, ref, "2026-01-01", "2026-12-31")
    part = canonical.filter(pl.col("company_id").is_in(present))
    target = ROUND18 / "contabil_dfp_2026" / "accounting_released" / "dfp_2026.parquet"
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and not pl.read_parquet(target).sort("canonical_id").equals(part.sort("canonical_id")):
        raise ValueError(f"{target} existe com conteúdo diferente")
    if not target.exists():
        P.atomic_write_parquet(target, part)
    folder = target.parent.parent
    shutil.copyfile(P.ROUND5 / "delivery_manifest.json", folder / "delivery_manifest.json")
    included = pl.read_parquet(P.ROUND5 / "included_companies.parquet")
    sel = pl.read_parquet(SELECTION).filter(pl.col("company_id").is_in(present))
    sel.select(included.columns).cast(included.schema).sort("company_id").write_parquet(folder / "included_companies.parquet")
    docs = part.select("company_id", "document_id", "reference_date", "filing_version", "filing_date").unique().sort("company_id")
    receipt["dfp_2026"] = dict(linhas=part.height, companhias=present, documentos=docs.to_dicts(), sha256=P.compute_file_sha256(target))
    (OUT / "fontes_v15.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    log(json.dumps({"linhas": part.height, "companhias": len(present)}, ensure_ascii=False))


def scale_off_versions(rad):
    """RAD versions whose figures are 1000 times off: against the next version of the same document (company, type, reference date)
    that stays, at least half of the common non-zero lines (statement, scope, account, window, order) are exactly 1000 or 0.001
    times apart. Applied until nothing changes, so in a chain v1 ~ v2 in units, v3 in thousands, v2 goes first and v1 is then
    compared with v3. In the full RAD collection the share is either below 6% or above 80%, with nothing in between; above, the
    refiling corrected the scale (in a few cases also restating some lines), and the version would enter the PIT with its values
    1000 times off until the refiling. Returns {document_id: (scale, next scale, common lines, lines 1000 times apart)}."""
    keys = ["company_id", "document_type", "reference_date"]
    lines = ["statement_type", "consolidated", "account_code", "start_date", "end_date", "exercise_order"]
    cols = keys + ["document_id", "filing_version", "scale"] + lines + ["analytic_value"]
    docs = rad.select(keys).unique()
    surviving = pl.concat([f.with_columns(pl.col("document_id").cast(pl.String)).join(docs, on=keys, how="semi").select(cols)
                           for f in released(sorted(set(rad["company_id"])))], how="vertical_relaxed")
    every = pl.concat([rad.with_columns(pl.col("document_id").cast(pl.String)).select(cols), surviving], how="vertical_relaxed").unique()
    every = every.filter(pl.col("analytic_value") != 0)
    versions = every.select(keys + ["filing_version", "document_id", "scale"]).unique(keys + ["filing_version"]).sort(keys + ["filing_version"])
    rad_ids = sorted(set(rad["document_id"].cast(pl.String).to_list()))
    b = every.select(keys + [pl.col("filing_version").alias("next_version")] + lines
                     + [pl.col("analytic_value").alias("next_value"), pl.col("scale").alias("next_scale")])
    ratio = pl.col("next_value").cast(pl.Float64) / pl.col("analytic_value").cast(pl.Float64)
    off = {}
    while True:
        staying = versions.filter(~pl.col("document_id").is_in(sorted(off)))
        mine = staying.with_columns(pl.col("filing_version").shift(-1).over(keys).alias("next_version")).filter(
            pl.col("document_id").is_in(rad_ids) & pl.col("next_version").is_not_null())
        a = every.join(mine.select("document_id", "next_version"), on="document_id")
        j = a.join(b, on=keys + ["next_version"] + lines, how="inner", nulls_equal=True)
        s = j.group_by("document_id").agg(pl.len().alias("n"), (((ratio - 1000).abs() < 1e-6) | ((ratio - 0.001).abs() < 1e-9)).sum().alias("off"),
                                          pl.col("scale").first(), pl.col("next_scale").first())
        new = {r["document_id"]: (r["scale"], r["next_scale"], r["n"], r["off"]) for r in s.filter(pl.col("off") * 2 >= pl.col("n")).iter_rows(named=True)}
        if not new:
            return off
        off.update(new)


def rad_folder(selection, documentary_keys):
    """The RAD build of the selection's companies, without the documents the reviewed documentary catalog already carries and
    without the versions whose figures are 1000 times off the next version's (scale_off_versions)."""
    target = RAD_DIR / "accounting_released"
    target.mkdir(parents=True, exist_ok=True)
    for old in target.glob("rad_*.parquet"):
        old.unlink()  # a partition of an earlier assembly not rebuilt now would stay behind
    build = json.loads((RAD_BUILD / "montagem.json").read_text("utf8"))
    check = build["conferencia"]
    if not check["documentos"] or check["identicos"] != check["documentos"] or check["datas_iguais"] != check["documentos"]:
        raise ValueError(f"conferência da montagem do RAD não é 100% idêntica: {check}")
    receipt, scale_only = {}, {}
    key = pl.concat_str([pl.col("company_id"), pl.col("document_type"), pl.col("reference_date"), pl.col("filing_version").cast(pl.String),
                         pl.col("document_id")], separator="|")
    for path in sorted((RAD_BUILD / "accounting_released").glob("rad_*.parquet")):
        f = pl.read_parquet(path).filter(pl.col("company_id").is_in(selection))
        covered = key.is_in(sorted(documentary_keys))
        dropped = f.filter(covered).select("document_id").n_unique()
        f = f.filter(~covered)
        only = scale_off_versions(f) if f.height else {}
        scale_only.update(only)
        f = f.filter(~pl.col("document_id").cast(pl.String).is_in(sorted(only)))
        if f.height:
            P.atomic_write_parquet(target / path.name, f)
        receipt[path.name] = dict(linhas=f.height, documentos=f.select("document_id").n_unique(), fora_por_catalogo_documental=dropped,
                                  fora_por_escala_trocada=len(only))
    present = sorted({c for q in target.glob("*.parquet") for c in pl.read_parquet(q, columns=["company_id"])["company_id"].unique().to_list()})
    shutil.copyfile(P.ROUND5 / "delivery_manifest.json", RAD_DIR / "delivery_manifest.json")
    included = pl.read_parquet(P.ROUND5 / "included_companies.parquet")
    (pl.read_parquet(SELECTION).filter(pl.col("company_id").is_in(present)).select(included.columns).cast(included.schema).sort("company_id")
     .write_parquet(RAD_DIR / "included_companies.parquet"))
    (RAD_DIR / "versoes_so_de_escala.json").unlink(missing_ok=True)  # name of the first version of the rule (exact scale swaps only)
    (RAD_DIR / "versoes_escala_trocada.json").write_text(json.dumps({
        "regra": " ".join(scale_off_versions.__doc__.split("Returns")[0].split()),
        "versoes": {k: {"escala": a, "escala_seguinte": b, "linhas_comuns": n, "linhas_x1000": k1000}
                    for k, (a, b, n, k1000) in sorted(scale_only.items())}},
        ensure_ascii=False, indent=1), encoding="utf8")
    return {"particoes": receipt, "companhias": len(present), "montagem": build, "versoes_escala_trocada": len(scale_only)}


def rad_rows():
    return pl.concat([pl.read_parquet(q) for q in sorted((RAD_DIR / "accounting_released").glob("*.parquet"))])


def prior_rows_for(surviving, rad, docs):
    """Rows of earlier RAD versions with the same line and the same raw value as ``surviving`` rows (company_id, document_id, MATCH
    fields, value_original_canonical, canonical_id); the surviving document_id and canonical_id come as ``_from`` and ``_from_canonical``."""
    ident = docs.select("company_id", pl.col("document_id").cast(pl.String), "document_type", "reference_date")
    s = surviving.join(ident, on=["company_id", "document_id"], how="inner").rename(
        {"document_id": "_from", "value_original_canonical": "_value", "canonical_id": "_from_canonical"})
    r = rad.select(MATCH + ["document_type", "reference_date", "document_id", "filing_version", "canonical_id", "value_original_canonical"])
    j = s.join(r, on=MATCH + ["document_type", "reference_date"], how="inner", nulls_equal=True)
    return j.filter(pl.col("value_original_canonical") == pl.col("_value"))


def _copy(rule, row, match):
    import copy
    c = copy.deepcopy(rule)
    c["rule_id"] = f"{rule['rule_id']}-RAD{row['document_id']}"
    c["match"] = match
    c["cloned_from"] = rule["rule_id"]
    c["reason"] = rule["reason"] + " | v15: mesma linha e mesmo valor bruto na versão anterior do mesmo documento (RAD); regra copiada."
    return c


def released(company_ids):
    """Released rows of the companies: preparar_v12.released (round5, round12-16) plus the round17 folders of the 59 companies the v12
    selection added (preparar_v12.DIRS17), which preparar_v12.released does not read."""
    frames = P12.released(company_ids)
    for folder in P12.DIRS17.values():
        part = [pl.read_parquet(q).filter(pl.col("company_id").is_in(company_ids)) for q in sorted((folder / "accounting_released").glob("*.parquet"))]
        frames += [f for f in part if f.height]
    return frames


def _released_lines(companies, keep):
    frames = released(sorted(companies))
    return pl.concat([keep(f.with_columns(pl.col("document_id").cast(pl.String))).select(MATCH + ["document_id", "canonical_id", "value_original_canonical"])
                      for f in frames], how="vertical_relaxed").unique("canonical_id")


def redate_scale_rules(rules):
    """C2 (c2/escala_evidencia_no_documento.json): v12 scale rules whose proof is in the document itself (its notes state thousands) take
    the document's receipt as evidence date and its PDF as source; the correction itself is unchanged. Edits ``rules`` in place."""
    import hashlib
    spec = json.loads((OUT / "c2/escala_evidencia_no_documento.json").read_text("utf8"))
    counts = {}
    for d in spec["documentos"]:
        if hashlib.sha256((ROOT / d["source_path"]).read_bytes()).hexdigest() != d["source_sha256"]:
            raise ValueError(f"evidência de escala com hash diferente: {d['source_path']}")
        hit = [r for r in rules if r["match"]["company_id"] == d["company_id"] and str(r["match"]["document_id"]) == d["document_id"]
               and r.get("category") == "documented_scale_correction_v12"]
        if not hit or any(r["evidence_available_date"] != d["data_anterior"] for r in hit):
            raise ValueError(f"regras de escala de {d['document_id']} ausentes ou com outra data")
        for r in hit:
            r.update(evidence_available_date=d["evidence_available_date"], source_url=d["source_url"], source_path=d["source_path"],
                     source_sha256=d["source_sha256"], source_location=d["source_location"], availability_basis=d["availability_basis"],
                     reason=r["reason"] + " | v15 (C2): prova no próprio documento; evidência na data de recebimento.")
        counts[d["document_id"]] = len(hit)
    return counts


def c2_value_rules():
    """C2 (c2/regras_valor.json): value corrections proved by the document itself (its own PDF), in the control-rule format."""
    import hashlib
    rules = json.loads((OUT / "c2/regras_valor.json").read_text("utf8"))["rules"]
    for r in rules:
        if hashlib.sha256((ROOT / r["source_path"]).read_bytes()).hexdigest() != r["source_sha256"]:
            raise ValueError(f"evidência da regra {r['rule_id']} com hash diferente")
    return rules


def c2_scale_rules():
    """C2 (c2/regras_escala.json): documents whose declared scale the document itself contradicts; one rule per released line of the
    document (factor and corrected scale of the document, the line's current normalized value as expected), checked against the
    recorded line count and rule sha256 of each document."""
    import hashlib
    spec = json.loads((OUT / "c2/regras_escala.json").read_text("utf8"))["documentos"]
    keys = ["company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency",
            "scale", "equity_column", "exercise_order", "canonical_id"]
    shared = ["action", "factor", "corrected_scale", "review_status", "reason", "source_url", "source_path", "source_sha256", "source_location",
              "review_date", "evidence_available_date", "availability_basis", "category"]
    rules = []
    for d in spec:
        if hashlib.sha256((ROOT / d["source_path"]).read_bytes()).hexdigest() != d["source_sha256"]:
            raise ValueError(f"evidência de escala com hash diferente: {d['source_path']}")
        lines = pl.concat([f.with_columns(pl.col("document_id").cast(pl.String)).filter(
            (pl.col("document_id") == d["document_id"]) & (pl.col("filing_version") == d["filing_version"]))
            for f in released([d["company_id"]])], how="vertical_relaxed").unique("canonical_id")
        doc_rules = [{"rule_id": f"V15-SCALE-{d['document_id']}-{row['canonical_id'][:20]}", "match": {k: row[k] for k in keys},
                      **{k: d[k] for k in shared}, "expected_normalized_value": None if row["analytic_value"] is None else format(row["analytic_value"], "f")}
                     for row in lines.iter_rows(named=True)]
        canon = sorted(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in doc_rules)
        if len(doc_rules) != d["linhas"] or hashlib.sha256("\n".join(canon).encode()).hexdigest() != d["regras_sha256"]:
            raise ValueError(f"regras de escala de {d['document_id']}: linhas ou conteúdo diferentes dos revisados")
        rules += doc_rules
    return rules


def c2_documents():
    """Documents whose controls are recalculated with catalog v6: re-dated scale rules, C2 scale rules and C2 value rules."""
    scale = json.loads((OUT / "c2/escala_evidencia_no_documento.json").read_text("utf8"))["documentos"]
    new_scale = json.loads((OUT / "c2/regras_escala.json").read_text("utf8"))["documentos"]
    return ({(d["company_id"], d["document_id"]) for d in scale + new_scale}
            | {(r["match"]["company_id"], r["match"]["document_id"]) for r in c2_value_rules()})


def scope_policy_v15():
    """Scope policy v15 = v12 + the C2 individual-equivalent windows of c2/escopo_v15.json (document keys not already in v12)."""
    import hashlib
    v12 = json.loads(SCOPE_V12.read_text("utf8"))
    extra = json.loads((OUT / "c2/escopo_v15.json").read_text("utf8"))["operand_level_individual_equivalent"]
    if {e["document_key"] for e in extra} & {e["document_key"] for e in v12["operand_level_individual_equivalent"]}:
        raise ValueError("política de escopo v15: documento já presente na v12")
    for e in extra:
        for k in ("local_pdf", "local_pdf_formulario"):
            want = e["evidence"].get(k + "_sha256") or e["evidence"]["source_sha256"]
            if e["evidence"].get(k) and hashlib.sha256((ROOT / e["evidence"][k]).read_bytes()).hexdigest() != want:
                raise ValueError(f"evidência de escopo com hash diferente: {e['evidence'][k]}")
    v15 = v12 | {"version": v12["version"] + "+v15-20261024", "operand_level_individual_equivalent": v12["operand_level_individual_equivalent"] + extra}
    from marketdata.analytics.scope_policy import ScopePolicy
    ScopePolicy(v15)
    SCOPE_V15.write_text(json.dumps(v15, ensure_ascii=False, indent=1), encoding="utf8")
    return {"entradas_v12": len(v12["operand_level_individual_equivalent"]), "entradas_novas": len(extra), "sha256": P.compute_file_sha256(SCOPE_V15)}


def clone_rules(rad, docs):
    """Control rules v6 and metadata v6 (see the module docstring); returns the receipt and the documents with a copied control rule."""
    catalog = json.loads(CATALOG_V5.read_text("utf8"))
    rules = catalog["rules"]
    redated = redate_scale_rules(rules)
    rules += c2_scale_rules() + c2_value_rules()
    targets = pl.DataFrame(sorted({(r["match"]["company_id"], str(r["match"]["document_id"])) for r in rules}), schema=["company_id", "document_id"], orient="row")
    prior = prior_rows_for(_released_lines(set(targets["company_id"]), lambda f: f.join(targets, on=["company_id", "document_id"], how="semi")), rad, docs)
    index = {}
    for row in prior.iter_rows(named=True):
        index.setdefault((row["_from"],) + tuple(row[k] for k in MATCH), []).append(row)
    cloned = []
    for r in rules:
        m = r["match"]
        for row in index.get((str(m["document_id"]),) + tuple(m.get(k) for k in MATCH), []):
            cloned.append(_copy(r, row, m | {"document_id": row["document_id"], "filing_version": int(row["filing_version"])}))
    v6 = catalog | {"version": catalog["version"] + "+v15-rad-20261024", "rules": rules + cloned, "v15_base_catalog": str(CATALOG_V5.relative_to(ROOT)),
                    "v15_base_catalog_sha256": P.compute_file_sha256(CATALOG_V5), "v15_cloned_rules": len(cloned)}
    CATALOG_V6.write_text(json.dumps(v6, ensure_ascii=False, indent=1), encoding="utf8")
    from marketdata.services.accounting_controls import AccountingControls
    AccountingControls(v6)
    meta = json.loads(METADATA_V5.read_text("utf8"))
    by_canonical = {r["match"]["canonical_id"]: r for r in meta["rules"]}
    mprior = prior_rows_for(_released_lines({r["match"]["company_id"] for r in meta["rules"]},
                                            lambda f: f.filter(pl.col("canonical_id").is_in(list(by_canonical)))), rad, docs)
    mcloned = []
    for row in mprior.iter_rows(named=True):
        r = by_canonical[row["_from_canonical"]]
        key = r["match"]["document_key"].split("|")
        mcloned.append(_copy(r, row, r["match"] | {"canonical_id": row["canonical_id"], "filing_version": int(row["filing_version"]),
                                                    "document_key": "|".join(key[:3] + [str(row["filing_version"]), row["document_id"]])}))
    m6 = meta | {"version": meta["version"] + "+v15-rad-20261024", "rules": meta["rules"] + mcloned, "v15_cloned_rules": len(mcloned)}
    METADATA_V6.write_text(json.dumps(m6, ensure_ascii=False, indent=1), encoding="utf8")
    from marketdata.services.documentary_metadata import DocumentaryMetadata
    DocumentaryMetadata(METADATA_V6)
    rule_docs = {(c["match"]["company_id"], c["match"]["document_id"]) for c in cloned}
    return {"regras_de_escala_redatadas": redated, "regras_de_controle_copiadas": len(cloned), "documentos_com_regra_copiada": len(rule_docs),
            "regras_de_metadados_copiadas": len(mcloned),
            "linhas_anteriores_iguais_controle": prior.height, "linhas_anteriores_iguais_metadados": mprior.height}, rule_docs


def controls_v10(policy, new_frames, rule_docs, redated_docs=()):
    """Controls v9 + the new rows' controls + the B4 rule over the documents with balance-equation restrictions (module docstring)."""
    from marketdata.services.accounting_controls import AccountingControls, EQUATIONS
    old = pl.read_parquet(CONTROLS_V9)
    catalog = json.loads(CATALOG_V6.read_text("utf8"))
    codes = sorted({c for terms in EQUATIONS.values() for _, c, _ in terms} | {"1.01", "1.02", "1.01.01", "1.01.02", "2.03.09"})
    # the equity subaccounts (2.03.xx) are the evidence of the B4 rule: without them the rule never sees the equity's own sum
    accounts = pl.col("account_code").is_in(codes) | pl.col("account_code").str.contains(r"^2\.03\.\d+$")
    docs = pl.DataFrame(sorted(rule_docs), schema=["company_id", "document_id"], orient="row") if rule_docs else None
    added = []
    for f in new_frames:
        part = f.filter(accounts)
        if docs is not None:  # documents with a copied rule: every account, as the scale documents of v12
            part = pl.concat([part, f.join(docs, on=["company_id", "document_id"], how="semi")]).unique("canonical_id")
        added.append(AccountingControls(catalog, policy).transform(part)["accounts"])
    added = pl.concat(added, how="diagonal_relaxed").select(old.columns)
    if added["canonical_id"].is_in(old["canonical_id"].implode()).any():
        raise ValueError("controle de linha nova já existe nos v9")
    balance = old.filter(pl.col("treatment_timeline").str.contains("balance_assets_liabilities_equity"))
    frames = released(sorted(set(balance["company_id"])))
    ids = balance["canonical_id"].implode()
    target = set()
    for f in frames:
        target |= {(c, str(d)) for c, d in f.filter(pl.col("canonical_id").is_in(ids)).select("company_id", "document_id").unique().iter_rows()}
    tf = pl.DataFrame(sorted(target), schema=["company_id", "document_id"], orient="row")
    recalculated = []
    for f in frames:
        part = (f.with_columns(pl.col("document_id").cast(pl.String)).join(tf, on=["company_id", "document_id"], how="semi")
                .filter(accounts))
        if part.height:
            recalculated.append(AccountingControls(catalog, policy).transform(part)["accounts"])
    new = pl.concat(recalculated, how="diagonal_relaxed").select(old.columns)
    replaced = new.filter(pl.col("treatment_timeline").str.contains("equity_supported_by_subaccounts"))
    b4 = replaced.select("canonical_id", "company_id")
    scaled = replaced.head(0)
    if redated_docs:  # C2: every account of a document with a re-dated scale rule or a C2 value rule, recalculated with catalog v6
        rd = pl.DataFrame(sorted(redated_docs), schema=["company_id", "document_id"], orient="row")
        parts = [f.with_columns(pl.col("document_id").cast(pl.String)).join(rd, on=["company_id", "document_id"], how="semi")
                 for f in released(sorted(set(rd["company_id"])))]
        parts = [AccountingControls(catalog, policy).transform(p)["accounts"] for p in parts if p.height]
        scaled = pl.concat(parts, how="diagonal_relaxed").select(old.columns)
        replaced = pl.concat([replaced.filter(~pl.col("canonical_id").is_in(scaled["canonical_id"].implode())), scaled])
    fresh = replaced.filter(~pl.col("canonical_id").is_in(old["canonical_id"].implode())).height
    controls = pl.concat([old.filter(~pl.col("canonical_id").is_in(replaced["canonical_id"].implode())), replaced, added]).sort("canonical_id")
    if controls["canonical_id"].is_duplicated().any() or controls.height != old.height + added.height + fresh:
        raise ValueError("controles v10: linhas repetidas, a mais ou a menos")
    P.atomic_write_parquet(CONTROLS_V10, controls)
    return {"linhas_v9": old.height, "linhas_novas": added.height, "documentos_balanco_recalculados": len(target),
            "linhas_b4": b4.height, "companhias_b4": sorted(set(b4["company_id"])), "linhas_documentos_c2": scaled.height,
            "linhas_substituidas": replaced.height, "sha256": P.compute_file_sha256(CONTROLS_V10)}


def anexos():
    flat, rewrite = P12._helpers()
    selection = pl.read_parquet(SELECTION)["company_id"].to_list()
    run_pit = json.loads((V141 / "configs/run_pit_v14_1.json").read_text("utf8"))
    basic_cfg = json.loads(Path(run_pit["stages"][0]["config"]).read_text("utf8"))
    documentary = json.loads(Path(basic_cfg["documentary_accounts"]).read_text("utf8"))
    receipt = {"rad": rad_folder(selection, {r["document_key"] for r in documentary["records"]})}
    log(json.dumps(receipt["rad"]["particoes"], ensure_ascii=False))
    docs_v12 = pl.read_parquet(DOCS_V12)
    rad = rad_rows()
    receipt["regras"], rule_docs = clone_rules(rad, docs_v12)
    log(json.dumps(receipt["regras"], ensure_ascii=False))
    # projection of the two new folders by stage (preparar_v11.project), appended after the v12 rows
    P.EXEC = EXEC
    accounts, receipt["projecao"], new_docs = {}, {}, []
    for stage in run_pit["stages"]:
        old = pl.read_parquet(stage["accounts"])
        added = []
        for tag, folder in (("dfp_2026", DFP26_DIR), ("rad_versoes", RAD_DIR)):
            cache, docs = P.project(folder, stage, tag)
            added.append(cache.select(old.columns))
            if stage["engine"] == "basic":
                new_docs.append(docs)
        new = pl.concat([old] + added, how="vertical_relaxed")
        if new.schema != old.schema or new["canonical_id"].is_duplicated().any() or not new.head(old.height).equals(old):
            raise ValueError(f"{stage['name']}: linhas da v12 alteradas ou canonical_id repetido")
        target = OUT / f"{stage['name']}_candidate_accounts_v15.parquet"
        P.atomic_write_parquet(target, new)
        accounts[stage["name"]] = target
        receipt["projecao"][stage["name"]] = dict(linhas=new.height, anexadas=new.height - old.height, sha256=P.compute_file_sha256(target))
        log(stage["name"], old.height, "+", new.height - old.height)
    added_docs = pl.concat([d.select(docs_v12.columns).cast(docs_v12.schema) for d in new_docs])
    documents = pl.concat([docs_v12, added_docs])
    if documents["document_key"].is_duplicated().any():
        raise ValueError("documentos: chave repetida")
    P.atomic_write_parquet(DOCS_V15, documents)
    receipt["documentos"] = dict(v12=docs_v12.height, anexados=added_docs.height, sha256=P.compute_file_sha256(DOCS_V15))
    policy = json.loads(POLICY_V14.read_text("utf8"))
    # B5 (route_disagreement_action) stays off: in the pilot of 24/10/2026 the current document's route replaced 520 values that v14.1
    # had filled with the accepted quarters, and the v14.1 value was the closer one to the restated run in 456 (identical in 408; the
    # current document's route in 30). That route mixes the prior DFP's annual figure (original basis) with the current document's
    # restated comparative; see data/audits/v15_20261024/piloto/b5_rota_documento_corrente.json.
    policy_v15 = policy | {"version": policy["version"] + "+v15-20261024"}
    POLICY_V15.write_text(json.dumps(policy_v15, ensure_ascii=False, indent=2), encoding="utf8")
    from marketdata.analytics.comparability_policy import ComparabilityPolicy
    ComparabilityPolicy(policy_v15)
    control_policy = {"precision_evidence": basic_cfg.get("precision_evidence", {}), "comparison_allowance": policy["comparison_allowance"],
                      "owners_total_without_nci": P12.OWNERS_RULE, "equity_supported_by_subaccounts": EQUITY_RULE}
    dfp26 = [pl.read_parquet(q) for q in sorted((DFP26_DIR / "accounting_released").glob("*.parquet"))]
    receipt["controles"] = controls_v10(control_policy, dfp26 + [rad], rule_docs, c2_documents())
    log(json.dumps(receipt["controles"], ensure_ascii=False))
    dictionary = json.loads(DICT_BASIC.read_text("utf8"))
    dictionary["same_document_growth"] = dictionary["same_document_growth"] | {"zero_comparative_from_prior_document": ZERO_RULE}
    dictionary["version"] = dictionary["version"] + "+v15-20261024"
    DICT_V15.write_text(json.dumps(dictionary, ensure_ascii=False, indent=2), encoding="utf8")
    receipt["escopo"] = scope_policy_v15()
    replacements = {str(CONTROLS_V9): str(CONTROLS_V10), str(METADATA_V5): str(METADATA_V6), str(DOCS_V12): str(DOCS_V15), str(DICT_BASIC): str(DICT_V15),
                    str(SCOPE_V12): str(SCOPE_V15)}
    stage_configs = {}
    for path in [Path(s["config"]) for s in run_pit["stages"]] + [V14 / "individual_config_icpc09_v14.json"]:
        cfg = json.loads(path.read_text("utf8"))
        new = rewrite(cfg, replacements)
        changed = {k for k, v in flat(new).items() if flat(cfg).get(k) != v}
        if not changed <= {"account_controls", "documentary_metadata_catalog", "documents", "dictionary"}:
            raise ValueError(f"{path.name}: chaves alteradas além das previstas: {changed}")
        target = OUT / path.name.replace("_v14.json", "_v15.json")
        target.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf8")
        stage_configs[str(path)] = str(target)
    replacements |= stage_configs | {s["accounts"]: str(accounts[s["name"]]) for s in run_pit["stages"]} | {run_pit["comparability_policy"]: str(POLICY_V15)}
    CONFIGS.mkdir(exist_ok=True)
    predecessors = json.loads(BASE_CONFIG.read_text("utf8"))["maturity_predecessors"]
    for run, source in (("pit", V141 / "configs/run_pit_v14_1.json"), ("restated", V14 / "configs/run_restated_v14.json"),
                        ("icpc09", V141 / "configs/run_icpc09_v14_1.json")):
        base = json.loads(source.read_text("utf8"))
        cfg = rewrite(base, replacements) | {"output": str(EXEC / run / "regeneracao")}
        changed = {k for k, v in flat(cfg).items() if flat(base).get(k) != v}
        allowed = {"output", "comparability_policy", "documents", "scope_policy"} | {k for k in changed if k.startswith("stages[") and k.endswith((".config", ".accounts"))}
        if not changed <= allowed or not {"comparability_policy", "scope_policy"} <= changed:
            raise ValueError(f"run_{run}_v15: chaves inesperadas {changed - allowed}")
        (CONFIGS / f"run_{run}_v15.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
        if run != "icpc09":  # the pilot (piloto_empresas.parquet) is the same run on the pilot's companies, in C:/motor_execucoes/v15_piloto
            pilot = cfg | {"selection": str(OUT / "piloto_empresas.parquet"), "output": f"C:/motor_execucoes/v15_piloto/{run}"}
            (CONFIGS / f"run_{run}_piloto_v15.json").write_text(json.dumps(pilot, ensure_ascii=False, indent=2), encoding="utf8")
            preint = json.loads((V14 / f"configs/reintegrar_{run}_v14.json").read_text("utf8"))
            preint.update(source_partitions=f"C:/motor_execucoes/v15_piloto/{run}/integration_partitions", output=f"C:/motor_execucoes/v15_piloto/{run}_reintegrado")
            (CONFIGS / f"reintegrar_{run}_piloto_v15.json").write_text(json.dumps(preint, ensure_ascii=False, indent=2), encoding="utf8")
            reint = json.loads((V14 / f"configs/reintegrar_{run}_v14.json").read_text("utf8"))
            reint.update(source_partitions=str(EXEC / run / "regeneracao/integration_partitions"), output=str(EXEC / run / "reintegrado"))
            (CONFIGS / f"reintegrar_{run}_v15.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")
            gaps = json.loads((V14 / f"configs/lacunas_{run}_v14.json").read_text("utf8"))
            gaps.update(partitions=str(EXEC / run / "reintegrado/partitions"), documents=str(DOCS_V15), predecessors=predecessors)
            (CONFIGS / f"lacunas_{run}_v15.json").write_text(json.dumps(gaps, ensure_ascii=False, indent=2), encoding="utf8")
            if run == "pit":  # final audit against the v14.1 cells (the release-panel's gap gate)
                final = gaps | {"baseline": str(V141 / "pit/lacunas_final/celulas.parquet")}
                (CONFIGS / "lacunas_pit_v15_final.json").write_text(json.dumps(final, ensure_ascii=False, indent=2), encoding="utf8")
    receipt.update(configuracoes={Path(k).name: Path(v).name for k, v in replacements.items()},
                   insumos={str(p.relative_to(ROOT)): P.compute_file_sha256(p) for p in (CATALOG_V6, METADATA_V6, CONTROLS_V10, POLICY_V15, DICT_V15, DOCS_V15, SCOPE_V15)},
                   regras_novas={"route_disagreement_action": "desligada (piloto/b5_rota_documento_corrente.json)", "zero_comparative_from_prior_document": ZERO_RULE,
                                 "equity_supported_by_subaccounts": EQUITY_RULE}, antecessoras_lacunas=predecessors)
    (OUT / "anexos_v15.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    log(json.dumps({k: v for k, v in receipt.items() if k not in ("configuracoes", "rad")}, ensure_ascii=False, default=str)[:3000])


if __name__ == "__main__":
    {"fontes": fontes, "anexos": anexos}[sys.argv[1]]()
