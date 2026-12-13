"""Painel contábil v12: insumos e configurações das rodadas, a partir dos da v11.2 (nada da v11.2 é editado).

Executar da raiz, um passo por vez:
    python data/audits/v12_20261016/preparar_v12.py fontes    # ZIPs da CVM das 59 companhias novas (round17), com a conferência do GATE
    python data/audits/v12_20261016/preparar_v12.py projecao  # projeção por etapa das novas, depois de conferir o código no GATE
    python data/audits/v12_20261016/preparar_v12.py anexos    # correções da v12 nas companhias da v11.2 e configurações
    python data/audits/v12_20261016/preparar_v12.py piloto    # configurações do piloto da fase 1 (A, A0, B e B com outra semente)

Passo "anexos" (as companhias novas do universo v12 entram na fase 2, anexadas depois destas linhas):
- contas candidatas e inventário de documentos: os da v11.2, com a data de referência do DFP 136924 da Camil trocada para
  2024-02-29 (e07/correcao_referencia_camil.json); nenhuma outra linha muda (conferido);
- controles v8: os v7 congelados, com o efeito das regras novas aplicado como na v11 (preparar_v11.anexos): os controles das
  companhias afetadas calculados com o catálogo v3 e a política de antes, e com o catálogo v4 (escala e Cemig) mais a regra dos
  controladores (owners_total_without_nci); as linhas cujo resultado muda substituem ou se juntam às congeladas. Companhias
  afetadas: as que têm janela da DRE com 3.11.01 e 3.11.02 zerados contra 3.11 diferente de zero, as dos documentos de escala e
  a Cemig. Nos documentos de escala entram todas as contas (não só as das equações), para não ficar escala mista;
- metadados v4 (e07/documentary_metadata_v4.json), política de escopo v12 (escopo/scope_policy_v12.json) e política de
  comparabilidade B v12 (policy_B_v12.json: a B da v10a com deterministic_basis, basis_evidence_scope consulted,
  fiscal_quarter_end_years e route_relative_tolerance);
- configurações das rodadas PIT, reapresentada e ICPC 09 em configs/, com a integração a partir das partições por companhia
  (integration.company_partitions_input) e saída em C:/motor_execucoes/v12_20261016.
Recibo: anexos_v12.json.

Passos "fontes" e "projecao" (fase 2): o método da v11 (preparar_v11.fontes e .projecao, importados sem mudança de regra) para as
companhias novas da seleção v12 (data/research/round17, montar_universo_v12.py): as 56 da aba excluídas só pelos 5 anos e as 3
antecessoras da decisão D1 (Ambev antiga, AES Tietê SA e IMC Holdings), que não estão na aba e entram na referência em memória a partir
de round17/companies_reference_v12.parquet, como a Smiles na v11.2. Saídas em round17/contabil_{2011_2025,dfp_2010,itr_2026}.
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
V11_2 = ROOT / "data/audits/v11_2_20261005"
PERF = ROOT / "data/audits/desempenho_20261003"
CONFIGS = OUT / "configs"
EXEC = Path("C:/motor_execucoes/v12_20261016")
PILOT_EXEC = Path("C:/motor_execucoes/v12_piloto")
CATALOG_V3 = ROOT / "data/audits/v11_20261004/documentary_control_rules_v3.json"
CATALOG_V4 = OUT / "escala/documentary_control_rules_v4.json"
METADATA_V4 = OUT / "e07/documentary_metadata_v4.json"
SCOPE_V12 = OUT / "escopo/scope_policy_v12.json"
CAMIL = json.loads((OUT / "e07/correcao_referencia_camil.json").read_text("utf8"))
SCALE_DOCS = json.loads((OUT / "escala/montagem.json").read_text("utf8"))["documentos_para_controles"]
OWNERS_RULE = {"version": "owners-total-without-nci-v12-20261016"}
POLICY_KEYS = {"deterministic_basis": True, "basis_evidence_scope": "consulted", "fiscal_quarter_end_years": True,
               "route_relative_tolerance": {"version": "immaterial-route-difference-v12-20261016", "fraction": "0.005",
                                            "authorization": "Plano v12 aprovado em 2026-10-16 (item 1.5, E07); limite de 0,5% do maior valor comparado escolhido pelo pesquisador em 2026-10-17; cada aceitação é hipótese marcada."}}
CEMIG = "BR_CVM_002453"
log = P.log
P.EXEC, P.OUT = EXEC, OUT  # staging e recibos da projeção da v11 vão para a v12
ROUND17 = ROOT / "data/research/round17"
DIRS17 = {"2011_2025": ROUND17 / "contabil_2011_2025", "dfp_2010": ROUND17 / "contabil_dfp_2010", "itr_2026": ROUND17 / "contabil_itr_2026"}


def new_companies():
    sel = pl.read_parquet(ROUND17 / "selecao_v12.parquet")
    old = set(pl.read_parquet(ROOT / "data/research/round16/selecao_v11_2.parquet")["company_id"])
    ids = sorted(set(sel["company_id"]) - old)
    if len(ids) != 59:
        raise ValueError(f"esperadas 59 companhias novas, há {len(ids)}")
    return ids


def reference_v12(ids):
    """The round5 reference with the new companies and the GATE selected; the D1 predecessors supplemented in memory."""
    supplements = pl.read_parquet(ROUND17 / "companies_reference_v12.parquet").filter(pl.col("source_sheet") == "supplement_v12")
    extra = set(supplements["internal_company_id"])
    ref = P.reference((set(ids) - extra) | set(P.GATE))
    keys = set(ref["Empresas"][0])
    for row in supplements.iter_rows(named=True):
        if any(c.get("internal_company_id") == row["internal_company_id"] or c.get("codigo_cvm") == row["codigo_cvm"] for c in ref["Empresas"]):
            raise ValueError(f"{row['internal_company_id']} já está na referência: o complemento v12 não se aplica")
        ref["Empresas"].append({k: v for k, v in row.items() if k in keys} | {"selected": True})
    return ref


def fontes():
    ids = new_companies()
    ref = reference_v12(ids)
    receipt = {"companhias": ids, "conferencia": {}, "arquivos": {}, "linhas": {}}
    tasks = [(k, y, "2011_2025") for y in range(2011, 2026) for k in ("dfp", "itr")] + [("dfp", 2010, "dfp_2010"), ("itr", 2026, "itr_2026")]
    for kind, year, group in tasks:
        name = f"{kind}_{year}.parquet"
        target = DIRS17[group] / "accounting_released" / name
        path = P.archive(kind, year)
        receipt["arquivos"][str(path.relative_to(ROOT))] = P.compute_file_sha256(path)
        start, end = (f"{year}-01-01", f"{year}-12-31") if group != "2011_2025" else (P.POLICY["start"], P.POLICY["end"])
        canonical = P.treat(path, kind, year, ref, start, end)
        if canonical is None:
            raise ValueError(f"{name}: nenhuma linha")
        frozen = {"2011_2025": P.ROUND5 / "canonical" / name, "dfp_2010": P.ROUND12 / "accounting_released/dfp_2010.parquet",
                  "itr_2026": P.ROUND13 / "accounting_released/itr_2026.parquet"}[group]
        old = pl.read_parquet(frozen).filter(pl.col("company_id").is_in(P.GATE))
        new = canonical.filter(pl.col("company_id").is_in(P.GATE)).select(old.columns)
        same = new.sort("canonical_id").equals(old.sort("canonical_id"))
        receipt["conferencia"][name] = dict(linhas=old.height, identicas=same)
        if not same:
            raise ValueError(f"{name}: o método de hoje não reproduz o congelado para as companhias da conferência")
        part = canonical.filter(pl.col("company_id").is_in(ids))
        receipt["linhas"][name] = dict(linhas=part.height, companhias=part["company_id"].n_unique())
        if part.height:
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists() and not pl.read_parquet(target).sort("canonical_id").equals(part.sort("canonical_id")):
                raise ValueError(f"{target} existe com conteúdo diferente")
            if not target.exists():
                P.atomic_write_parquet(target, part)
        log(name, "conferência", old.height, same, "| novas:", part.height, part["company_id"].n_unique())
        del canonical
    present = sorted({c for f in DIRS17.values() for q in (f / "accounting_released").glob("*.parquet")
                      for c in pl.read_parquet(q, columns=["company_id"])["company_id"].unique().to_list()})
    receipt["companhias_com_linhas"] = len(present)
    receipt["companhias_sem_linhas"] = sorted(set(ids) - set(present))
    (OUT / "fontes_v12.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf8")
    log(json.dumps({"companhias_com_linhas": len(present), "sem_linhas": receipt["companhias_sem_linhas"]}, ensure_ascii=False))


def projecao():
    """Projection of the new companies by stage after checking the projection code on the GATE (preparar_v11.projecao)."""
    ref_dir = ROUND17 / "projecao_ref"
    ref_dir.mkdir(parents=True, exist_ok=True)
    pl.read_parquet(ROUND17 / "selecao_v12.parquet").filter(pl.col("company_id").is_in(new_companies())).write_parquet(
        ref_dir / "selecao_v11.parquet")  # nome esperado por preparar_v11.projecao, que filtra as companhias presentes nas pastas
    dirs = {k: v for k, v in DIRS17.items() if (v / "accounting_released").exists()}
    P.ROUND15, P.ALL_DIRS, P.DIRS = ref_dir, dirs, dirs
    P.projecao()
    (OUT / "projecao_v12.json").write_text((OUT / "projecao_v11.json").read_text("utf8"), encoding="utf8")
    (OUT / "projecao_v11.json").unlink()


def _helpers():
    sys.path.insert(0, str(ROOT / "data/audits/v10g_20261003"))
    from preparar_v10g import flat, rewrite
    return flat, rewrite


def camil(frame):
    """The Camil DFP 136924 with reference date 2024-02-29; every other row is returned unchanged (checked)."""
    hit = pl.col("document_key") == CAMIL["document_key"]
    if frame.filter(hit & (pl.col("reference_date") != CAMIL["from"])).height or not frame.filter(hit).height:
        raise ValueError("Camil: documento ausente ou data de referência diferente da esperada")
    out = frame.with_columns(pl.when(hit).then(pl.lit(CAMIL["to"])).otherwise(pl.col("reference_date")).alias("reference_date"))
    changed = out.select(pl.any_horizontal([pl.col(c).ne_missing(frame[c]) for c in frame.columns]).alias("x"))["x"]
    if changed.sum() != frame.filter(hit).height:
        raise ValueError("Camil: a troca mudou outras linhas")
    return out


def released(company_ids):
    """Released rows of the companies (preparar_v11.released_rows, plus the round16 Smiles folder)."""
    frames = P.released_rows(company_ids)
    smiles = ROOT / "data/research/round16/contabil_2011_2025/accounting_released"
    extra = [pl.read_parquet(p).filter(pl.col("company_id").is_in(company_ids)) for p in sorted(smiles.glob("*.parquet"))]
    if extra and sum(f.height for f in extra):
        frames.append(pl.concat(extra))
    return [f for f in frames if f.height]


def release_paths():
    """The released files read by preparar_v11.released_rows, plus the round16 Smiles folder."""
    groups = [sorted((P.ROUND5 / "accounting_released").glob("*.parquet")), [P.ROUND12 / "accounting_released/dfp_2010.parquet"],
              [P.ROUND13 / "accounting_released/itr_2026.parquet"]]
    groups += [sorted((ROOT / "data/research/round14" / f"contabil_{g}" / "accounting_released").glob("*.parquet")) for g in P.DIRS]
    groups += [sorted((P.ALL_DIRS[g] / "accounting_released").glob("*.parquet")) for g in P.ALL_DIRS]
    groups += [sorted((ROOT / "data/research/round16/contabil_2011_2025/accounting_released").glob("*.parquet"))]
    return [p for g in groups for p in g if p.exists()]


def affected_companies(selection):
    """Companies where the v12 control changes can act: zero attribution against a non-zero total, scale documents, Cemig."""
    keys = ["company_id", "document_id", "filing_version", "consolidated", "currency", "start_date", "end_date", "exercise_order"]
    zero = set()
    for path in release_paths():
        dre = pl.scan_parquet(path).filter(pl.col("company_id").is_in(selection) & (pl.col("statement_type") == "DRE")
                                           & pl.col("account_code").is_in(["3.11", "3.11.01", "3.11.02"]) & pl.col("equity_column").is_null()
                                           ).select(keys + ["account_code", "analytic_value"]).collect()
        if not dre.height:
            continue
        w = dre.pivot(on="account_code", index=keys, values="analytic_value", aggregate_function="first")
        if {"3.11", "3.11.01", "3.11.02"} <= set(w.columns):
            zero |= set(w.filter((pl.col("3.11.01") == 0) & (pl.col("3.11.02") == 0) & (pl.col("3.11") != 0))["company_id"])
    return sorted(zero | {k.split("|")[0] for k in SCALE_DOCS} | {CEMIG})


def same_states(new, old):
    """True when two treatment timelines give the same state at every cutoff (only redundant evaluation dates differ)."""
    if old is None:
        return False
    a, b = json.loads(new), json.loads(old)
    for when in sorted({x["available_date"] for x in a + b}):
        pick = lambda t: max((x for x in t if x["available_date"] <= when), key=lambda x: x["available_date"], default=None)
        # frozen v5-era states have no control_warnings field: absent means none
        state = lambda x: {"control_warnings": [], **{k: v for k, v in x.items() if k != "available_date"}}
        sa, sb = pick(a), pick(b)
        if (sa is None) != (sb is None) or (sa and state(sa) != state(sb)):
            return False
    return True


def controls_v8(controls_old, basic_cfg, run):
    from marketdata.services.accounting_controls import AccountingControls, EQUATIONS
    selection = pl.read_parquet(run["selection"])["company_id"].to_list()
    companies = [c for c in affected_companies(selection) if c in set(selection)]
    frames = released(companies)
    codes = sorted({c for terms in EQUATIONS.values() for _, c, _ in terms} | {"1.01", "1.02", "1.01.01", "1.01.02", "2.03.09"})
    scale = pl.DataFrame({"company_id": [k.split("|")[0] for k in SCALE_DOCS], "document_id": [k.split("|")[-1] for k in SCALE_DOCS],
                          "filing_version": [int(k.split("|")[3]) for k in SCALE_DOCS]})
    policy = {"precision_evidence": basic_cfg.get("precision_evidence", {}),
              "comparison_allowance": json.loads(Path(run["comparability_policy"]).read_text(encoding="utf8"))["comparison_allowance"]}
    v3 = json.loads(CATALOG_V3.read_text("utf8"))
    v4 = json.loads(CATALOG_V4.read_text("utf8"))
    before, after, meta = [], [], []
    group = ["company_id", "document_id", "filing_version", "consolidated", "start_date", "end_date", "exercise_order"]
    for f in frames:
        if not f.height:
            continue
        whole = f.join(scale.with_columns(pl.lit(True).alias("_scale")), on=["company_id", "document_id", "filing_version"], how="left")
        part = whole.filter(pl.col("account_code").is_in(codes) | pl.col("_scale").fill_null(False)).drop("_scale")
        meta.append(part.select(["canonical_id"] + group))
        before.append(AccountingControls(v3, policy).transform(part)["accounts"])
        after.append(AccountingControls(v4, policy | {"owners_total_without_nci": OWNERS_RULE}).transform(part)["accounts"])
    cols = controls_old.columns
    b = pl.concat(before, how="diagonal_relaxed").select(cols)
    a = pl.concat(after, how="diagonal_relaxed").select(cols)
    j = a.join(b, on="canonical_id", how="left", suffix="_v3")
    delta = j.filter(pl.col("company_id_v3").is_null() | pl.any_horizontal([pl.col(c).ne_missing(pl.col(c + "_v3")) for c in cols if c != "canonical_id"]))
    replaced = a.filter(pl.col("canonical_id").is_in(delta["canonical_id"].implode()))
    frozen = controls_old.filter(pl.col("canonical_id").is_in(replaced["canonical_id"].implode()))
    # frozen rows that the v3 recalculation would not reproduce (state at some cutoff, not only the timeline format)
    fv = frozen.join(b, on="canonical_id", suffix="_v3")
    frozen_vs_v3 = sum(not same_states(t3, t7) for t3, t7 in zip(fv["treatment_timeline_v3"], fv["treatment_timeline"]))
    keep = controls_old.filter(~pl.col("canonical_id").is_in(replaced["canonical_id"].implode()))
    controls = pl.concat([keep, replaced]).sort("canonical_id")
    if controls["canonical_id"].is_duplicated().any():
        raise ValueError("controle repetido")
    timeline = replaced["treatment_timeline"]
    frozen_timeline = dict(zip(frozen["canonical_id"], frozen["treatment_timeline"]))
    def kind(cid, t):
        if "V12-SCALE-" in t:
            return "escala"
        if "owners_equal_total_no_nci_proven" in t:
            return "controladores"
        if "V12-E07-109865" in t:
            return "cemig"
        if same_states(t, frozen_timeline.get(cid)):
            return "calendario"  # mesma situação em todo corte: só uma data de avaliação a mais (evidência de outra linha do grupo)
        return "outra"
    kinds = [kind(c, t) for c, t in zip(replaced["canonical_id"], timeline)]
    # An equation group (document, scope and window) containing a corrected row: its other rows change as a consequence
    # (a control that now passes releases them, or a control that now fails restricts them).
    groups = pl.concat(meta).unique("canonical_id").with_columns(pl.concat_str([pl.col(c).cast(pl.String).fill_null("") for c in group], separator="|").alias("_g"))
    of = dict(zip(groups["canonical_id"], groups["_g"]))
    caused = {}
    for c, k in zip(replaced["canonical_id"], kinds):
        if k in ("escala", "controladores", "cemig"):
            caused.setdefault(of.get(c), set()).add(k)
    kinds = [("consequencia:" + "+".join(sorted(caused[of.get(c)])) if k == "outra" and of.get(c) in caused else k)
             for c, k in zip(replaced["canonical_id"], kinds)]
    if "outra" in kinds:
        odd = replaced.filter(pl.Series([k == "outra" for k in kinds])).join(b, on="canonical_id", how="left", suffix="_v3").join(
            controls_old, on="canonical_id", how="left", suffix="_v7")
        odd.write_parquet(OUT / "controles_v8_sem_causa.parquet")
        raise ValueError(f"controles v8: {kinds.count('outra')} linhas alteradas sem causa (controles_v8_sem_causa.parquet)")
    receipt = {"companhias_recalculadas": len(companies), "linhas_recalculadas": a.height, "linhas_alteradas": replaced.height,
               "linhas_alteradas_ja_congeladas": frozen.height, "congeladas_que_ja_diferiam_do_v3_recalculado": frozen_vs_v3,
               "linhas_novas": replaced.height - frozen.height,
               "por_causa": dict(sorted({k: kinds.count(k) for k in set(kinds)}.items()))}
    return controls, receipt


def new_company_controls(columns, basic_cfg, run, dirs):
    """Controls of the new companies: catalog v4 and the controllers rule over their released rows (equation codes and 2.03.09)."""
    from marketdata.services.accounting_controls import AccountingControls, EQUATIONS
    codes = sorted({c for terms in EQUATIONS.values() for _, c, _ in terms} | {"1.01", "1.02", "1.01.01", "1.01.02", "2.03.09"})
    policy = {"precision_evidence": basic_cfg.get("precision_evidence", {}),
              "comparison_allowance": json.loads(Path(run["comparability_policy"]).read_text(encoding="utf8"))["comparison_allowance"],
              "owners_total_without_nci": OWNERS_RULE}
    catalog = json.loads(CATALOG_V4.read_text("utf8"))
    parts = []
    for folder in dirs.values():
        frame = pl.concat([pl.read_parquet(q) for q in sorted((folder / "accounting_released").glob("*.parquet"))])
        parts.append(AccountingControls(catalog, policy).transform(frame.filter(pl.col("account_code").is_in(codes)))["accounts"])
    return pl.concat(parts, how="diagonal_relaxed").select(columns)


def anexos():
    flat, rewrite = _helpers()
    run_pit = json.loads((PERF / "configs/run_pit_v11_2.json").read_text(encoding="utf8"))
    receipt = {"etapas": {}}
    accounts = {}
    ids = new_companies()
    dirs = {k: v for k, v in DIRS17.items() if (v / "accounting_released").exists()}
    for stage in run_pit["stages"]:
        old = pl.read_parquet(V11_2 / f"{stage['name']}_candidate_accounts_v11_2.parquet")
        corrected = camil(old)
        # companhias novas da v12 (fase 2): projetadas pelo mesmo código e anexadas depois das linhas da v11.2, que ficam intactas
        added = [P.project(folder, stage, g)[0].select(old.columns) for g, folder in dirs.items()]
        new = pl.concat([corrected] + added, how="vertical_relaxed")
        if (new.schema != old.schema or not new.head(corrected.height).equals(corrected) or new["canonical_id"].is_duplicated().any()
                or not set(pl.concat(added)["company_id"]) <= set(ids)):
            raise ValueError(f"{stage['name']}: linhas da v11.2 alteradas, canonical_id repetido ou companhia fora das novas")
        target = OUT / f"{stage['name']}_candidate_accounts_v12.parquet"
        P.atomic_write_parquet(target, new)
        accounts[stage["name"]] = target
        receipt["etapas"][stage["name"]] = dict(linhas=new.height, linhas_v11_2=old.height, anexadas=new.height - old.height,
                                                camil=old.filter(pl.col("document_key") == CAMIL["document_key"]).height,
                                                sha256=P.compute_file_sha256(target))
        log(stage["name"], old.height, "+", new.height - old.height)
    documents_old = camil(pl.read_parquet(V11_2 / "documents_v11_2.parquet"))
    basic = next(st for st in run_pit["stages"] if st["engine"] == "basic")
    docs_new = pl.concat([P.project(folder, basic, g)[1].select(documents_old.columns).cast(documents_old.schema) for g, folder in dirs.items()]
                         ).sort("company_id", "reference_date", "filing_version", maintain_order=True)
    documents = pl.concat([documents_old, docs_new])
    if documents["document_key"].is_duplicated().any() or set(docs_new["company_id"]) != set(ids):
        raise ValueError("documentos: chave repetida ou companhia nova sem documento")
    receipt.update(documentos_anexados=docs_new.height)
    docs_path = OUT / "documents_v12.parquet"
    P.atomic_write_parquet(docs_path, documents)
    receipt.update(documentos=documents.height, documentos_sha256=P.compute_file_sha256(docs_path))
    basic_cfg = json.loads(Path(run_pit["stages"][0]["config"]).read_text(encoding="utf8"))
    controls_old = pl.read_parquet(basic_cfg["account_controls"])
    controls, control_receipt = controls_v8(controls_old, basic_cfg, run_pit)
    added_controls = new_company_controls(controls_old.columns, basic_cfg, run_pit, dirs)
    if added_controls["canonical_id"].is_in(controls["canonical_id"].implode()).any():
        raise ValueError("controle de companhia nova já existe")
    controls = pl.concat([controls, added_controls]).sort("canonical_id")
    control_receipt["companhias_novas"] = dict(linhas=added_controls.height, companhias=added_controls["company_id"].n_unique(),
                                               controladores=int(added_controls["treatment_timeline"].str.contains("owners_equal_total_no_nci_proven").sum()))
    controls_path = OUT / "account_controls_reviewed_v8.parquet"
    P.atomic_write_parquet(controls_path, controls)
    receipt.update(controles=control_receipt | {"sha256": P.compute_file_sha256(controls_path)})
    log(json.dumps(control_receipt, ensure_ascii=False))
    policy = json.loads(Path(run_pit["comparability_policy"]).read_text(encoding="utf8"))
    policy_v12 = policy | POLICY_KEYS | {"version": policy["version"] + "+v12-20261016"}
    policy_path = OUT / "policy_B_v12.json"
    policy_path.write_text(json.dumps(policy_v12, ensure_ascii=False, indent=2), encoding="utf8")
    from marketdata.analytics.comparability_policy import ComparabilityPolicy
    from marketdata.analytics.scope_policy import ScopePolicy
    ComparabilityPolicy(policy_v12), ScopePolicy.load(SCOPE_V12)
    replacements = {basic_cfg["account_controls"]: str(controls_path), run_pit["documents"]: str(docs_path)}
    if basic_cfg.get("documentary_metadata_catalog"):
        replacements[basic_cfg["documentary_metadata_catalog"]] = str(METADATA_V4)
    stage_configs = {}
    individual = V11_2 / "individual_config_icpc09_v11_2.json"
    for path in [Path(s["config"]) for s in run_pit["stages"]] + [individual]:
        cfg = json.loads(path.read_text(encoding="utf8"))
        new = rewrite(cfg, replacements)
        changed = {k for k, v in flat(new).items() if flat(cfg).get(k) != v}
        if not changed <= {"account_controls", "documents", "documentary_metadata_catalog"}:
            raise ValueError(f"{path.name}: chaves alteradas além de controles, documentos e metadados: {changed}")
        target = OUT / path.name.replace("_v11_2.json", "_v12.json")
        target.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf8")
        stage_configs[str(path)] = str(target)
    replacements |= stage_configs | {s["accounts"]: str(accounts[s["name"]]) for s in run_pit["stages"]} | {
        run_pit["scope_policy"]: str(SCOPE_V12), run_pit["comparability_policy"]: str(policy_path),
        run_pit["selection"]: str(ROUND17 / "selecao_v12.parquet")}
    CONFIGS.mkdir(exist_ok=True)
    for run in ["pit", "restated", "icpc09"]:
        base = json.loads((PERF / f"configs/run_{run}_v11_2.json").read_text(encoding="utf8"))
        # 2 processos na regeneração e na integração: com 3 o vigia de memória de 4 GB por processo dispara nesta máquina
        cfg = rewrite(base, replacements) | {"output": str(EXEC / run / "regeneracao"), "workers": 2}
        cfg["integration"] = cfg["integration"] | {"company_partitions_input": True, "workers": 2}
        changed = {k for k, v in flat(cfg).items() if flat(base).get(k) != v}
        allowed = {"output", "documents", "selection", "scope_policy", "comparability_policy", "workers", "integration.company_partitions_input",
                   "integration.workers"} | {
            k for k in changed if k.startswith("stages[") and k.endswith((".config", ".accounts"))}
        if not changed <= allowed:
            raise ValueError(f"run_{run}_v12: chaves inesperadas {changed - allowed}")
        (CONFIGS / f"run_{run}_v12.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
        if run != "icpc09":
            reint = json.loads((PERF / f"configs/reintegrar_{run}_v11_2.json").read_text(encoding="utf8"))
            reint.update(source_partitions=str(EXEC / run / "regeneracao/integration_partitions"), output=str(EXEC / run / "reintegrado"))
            (CONFIGS / f"reintegrar_{run}_v12.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")
            (CONFIGS / f"lacunas_{run}_v12.json").write_text(json.dumps(
                {"partitions": str(EXEC / run / "reintegrado/partitions"), "documents": str(docs_path)}, ensure_ascii=False, indent=2), encoding="utf8")
    receipt.update(configuracoes={Path(k).name: Path(v).name for k, v in replacements.items()},
                   insumos={str(p.relative_to(ROOT)): P.compute_file_sha256(p) for p in (CATALOG_V4, METADATA_V4, SCOPE_V12, policy_path)},
                   selecao=str(ROUND17 / "selecao_v12.parquet"), companhias_novas=len(ids))
    (OUT / "anexos_v12.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    log(json.dumps({k: v for k, v in receipt.items() if k not in ("configuracoes", "etapas")}, ensure_ascii=False, default=str))


# Piloto da fase 1: o da v11.2 (GATE e as duas Smiles) e as companhias de cada item da v12.
PILOT = sorted({*P.GATE, "BR_CVM_023140", "BR_CVM_024252",
                "BR_CVM_005258", "BR_CVM_014443", "BR_CVM_020044", "BR_CVM_022691", "BR_CVM_024929", "BR_CVM_025089", "BR_CVM_025704",  # 1.4 escopo
                "BR_CVM_022012",  # 1.4 Mills (individual por consistência da série)
                CEMIG, "BR_CVM_024228", "BR_CVM_019836", "BR_CVM_020516", "BR_CVM_014133", "BR_CVM_019925", "BR_CVM_020990",  # 1.5 E07
                "BR_CVM_004693", "BR_CVM_004146",  # 1.6 controladores
                "BR_CVM_003549", "BR_CVM_023426", "BR_CVM_007811", "BR_CVM_020125"})  # 1.7 escala


def piloto():
    """A0: código de antes (cópia do HEAD) e insumos da v11.2; A: código novo, mesmos insumos e chaves desligadas (deve ser
    idêntico a A0); B: insumos e chaves da v12; B2: B com outra semente (PYTHONHASHSEED), deve ser idêntico a B."""
    sel = pl.read_parquet(json.loads((PERF / "configs/run_pit_v11_2.json").read_text("utf8"))["selection"])
    selection = sel.filter(pl.col("company_id").is_in(PILOT)).sort("company_id")
    if selection.height != len(PILOT):
        raise ValueError(f"companhia do piloto fora da seleção: {sorted(set(PILOT) - set(selection['company_id']))}")
    PILOT_EXEC.mkdir(parents=True, exist_ok=True)
    pilot_path = OUT / "piloto_empresas.parquet"
    selection.write_parquet(pilot_path)
    for run in ["pit", "restated"]:
        old = json.loads((PERF / f"configs/run_{run}_v11_2.json").read_text(encoding="utf8"))
        new = json.loads((CONFIGS / f"run_{run}_v12.json").read_text(encoding="utf8"))
        for label, cfg in (("A0", old), ("A", old), ("B", new), ("B2", new)):
            out = dict(cfg, selection=str(pilot_path), workers=2, output=str(PILOT_EXEC / f"{run}_{label}" / "regeneracao"))
            out["integration"] = dict(out["integration"], workers=2)
            (CONFIGS / f"run_{run}_piloto_{label}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    log(json.dumps({"piloto": PILOT, "companhias": len(PILOT)}, ensure_ascii=False))


if __name__ == "__main__":
    {"fontes": fontes, "projecao": projecao, "anexos": anexos, "piloto": piloto}[sys.argv[1]]()
