"""v17, Fase 3: insumos da rodada contábil. Nada de marketdata/ é editado e nada das versões anteriores é reescrito.

Executar da raiz, no P314: python data/audits/v17_20261030/preparar_v17.py [passo ...]; sem passo, todos, na ordem:
    politica  scope_policy_v17.json: a v16.2 + curadoria/escopo/entradas_politica_v17.json (23 entradas novas e a correção da Méliuz 107957)
    catalogo  documentary_control_rules_v8.json: o v7 + 966 regras de zero + 818 de fator + ajustes de data, local e motivo das 3.488 regras do IGB
    politicaB policy_B_v17.json: use_analytical_scale nas duas tolerâncias e declared_scale_guard
    controles account_controls_reviewed_v12.parquet: os v11 com os documentos das regras novas recalculados pelo catálogo v8
    contas    conta 2.03.09 nas candidatas dos três estágios, PIT e reapresentado
    dicionario basic_dictionary_v17.json e painel/dicionario_suplemento_v17.csv
    contratos dependency_contract_{integracao,reintegracao}_v17.json: guardas dos trimestres aceitos e as receitas de equity_controlling
    configs   configurações de estágio (7) e das rodadas (8, em configs/), com saída em C:/motor_execucoes/v17_20261030
    scripts   rodar_v17.sh, rodar_piloto_v17.sh e copiar_para_o_projeto.py, derivados dos da v16.2 por substituição com contagem conferida
    conferir  QuarterlyResearch com a configuração básica v17 e cada carga validada (política, catálogo, contratos)
Recibo: preparar_v17.json (entradas antes e depois, chaves ligadas, sha256), reescrito a cada passo só na parte daquele passo.

Conta 2.03.09 e equity_controlling (a decisão e a evidência estão no LEIA_ME.md e em preparar_v17.json, "conta_2_03_09"):
- todo balanço consolidado traz a linha (40.095 linhas de 2.03 consolidado e 40.095 de 2.03.09, um rótulo só; companhia sem minoritários
  publica zero) e nenhum balanço individual a tem, porque o formulário individual não tem essa conta. As 2.855 observações em escopo
  individual herdado ficam com equity_noncontrolling NA: ausente não vira zero;
- nelas, equity_controlling é a própria linha 2.03 do individual: a demonstração individual não tem participação de não controladores;
- no consolidado sem linha (3 observações, listadas no recibo) ou com a linha restrita, equity_controlling fica NA.
O motor não subtrai contas e o contrato só reescreve linhas que já existem, então o dicionário cria as linhas e o contrato faz a conta:
- equity_noncontrolling: 2.03.09;
- equity_controlling: código 2.03 com o rótulo do individual ("Patrimônio Líquido"). Com escopo consolidado o rótulo não confere
  ("account_definition_not_verified": NA, sem nova tentativa em corte adiado); com escopo individual, inclusive a linha substituída por
  entrada de escopo, lê o patrimônio do individual;
- equity_noncontrolling_gate: código 2.03 com rótulo impossível: sempre NA no estágio. A receita alias gate <- equity_noncontrolling só o
  muda onde a linha 2.03.09 foi lida, e as receitas com only_if_dependency_changed rodam só nesses casos: 2.03 − 2.03.09.
Sem a linha, a receita não roda e fica o valor do estágio: o individual ou NA. Só o contrato de integração leva essas receitas: a
reintegração recebe as linhas prontas e não muda nenhuma.
"""
import importlib.util
import json
import sys
from decimal import Decimal
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
if not (ROOT / "marketdata").is_dir() or OUT != ROOT / "data/audits/v17_20261030":
    raise SystemExit("execute da raiz do projeto")
V15, V151, V16, V162 = (ROOT / "data/audits" / n for n in ("v15_20261024", "v15_1_20261026", "v16_20261028", "v16_2_20261030"))
CUR = OUT / "curadoria/escopo"
EXEC_V162, EXEC = "C:\\motor_execucoes\\v16_2_20261030", "C:\\motor_execucoes\\v17_20261030"
CONFIGS, CONFIGS_V162 = OUT / "configs", V162 / "configs"
RECEIPT = OUT / "preparar_v17.json"
TAG = "+v17-20261030"
SCOPE_V162, SCOPE_V17 = V162 / "scope_policy_v16_2.json", OUT / "scope_policy_v17.json"
CATALOG_V7, CATALOG_V8 = V16 / "documentary_control_rules_v7.json", OUT / "documentary_control_rules_v8.json"
CONTROLS_V11, CONTROLS_V12 = V16 / "account_controls_reviewed_v11.parquet", OUT / "account_controls_reviewed_v12.parquet"
POLICY_V15, POLICY_V17 = V15 / "policy_B_v15.json", OUT / "policy_B_v17.json"
DICT_V15, DICT_V17 = V15 / "basic_dictionary_v15.json", OUT / "basic_dictionary_v17.json"
CONTRACTS = {"integracao": (ROOT / "data/audits/desempenho_20261003/contratos/dependency_contract_integracao_ref.json",
                            OUT / "dependency_contract_integracao_v17.json"),
             "reintegracao": (ROOT / "data/audits/desempenho_20261003/contratos/dependency_contract_v10d_ref.json",
                              OUT / "dependency_contract_reintegracao_v17.json")}
ZERO_WINDOWS = {"version": "mechanical-zero-windows-v17-20261030"}
SCALE_GUARD = {"version": "declared-scale-guard-v17-20261030"}
OPERAND_NAMING = {"version": "accumulated-operand-naming-v17-20261030"}
BASIS_STATUS = {"version": "basis-status-evidence-v17-20261030"}
ZERO_PREFIX = "MECHANICAL_ZERO_WINDOW_"
BOTH_NEEDED = {"114649": "Armac", "73840": "Smiles Fidelidade", "27002": "CCX"}  # regra de zero sem entrada de escopo apaga valor
STAGES = ("basic", "legacy", "current")
NCI = "2.03.09"
NCI_LABEL = "Participação dos Acionistas Não Controladores"
INDIVIDUAL_LABEL = "Patrimônio Líquido"
GATE = "equity_noncontrolling_gate"
NEW_VARIABLES = ["equity_noncontrolling", "equity_noncontrolling_prior_year_at_current_cutoff", "equity_noncontrolling_average",
                 "equity_controlling", "equity_controlling_prior_year_at_current_cutoff", "equity_controlling_average",
                 GATE, f"{GATE}_prior_year_at_current_cutoff", f"{GATE}_average"]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def p16():
    if "preparar_v16" not in sys.modules:
        sys.modules["preparar_v16"] = _load("preparar_v16", V16 / "preparar_v16.py")
    return sys.modules["preparar_v16"]


def sha(path):
    from marketdata.utils.files import compute_file_sha256
    return compute_file_sha256(path)


def read(path):
    return json.loads(Path(path).read_text("utf8"))


def write(path, data, indent=2):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=indent), encoding="utf8")


def receipt_update(part, value):
    data = read(RECEIPT) if RECEIPT.exists() else {}
    data[part] = value
    write(RECEIPT, data)
    print(part, json.dumps(value, ensure_ascii=False, default=str)[:1500], flush=True)


def politica():
    from marketdata.analytics.scope_policy import ScopePolicy
    scope, cur = read(SCOPE_V162), read(CUR / "entradas_politica_v17.json")
    entries = [dict(e) for e in scope["operand_level_individual_equivalent"]]
    keys = {e["document_key"] for e in entries}
    new = cur["entradas_novas"]
    if len(new) != 23 or len({e["document_key"] for e in new}) != 23 or keys & {e["document_key"] for e in new}:
        raise ValueError("entradas novas: esperadas 23, sem repetição e nenhuma já na política")
    docs = {"pit": set(pl.read_parquet(V16 / "documents_v16.parquet", columns=["document_key"])["document_key"]),
            "reapresentado": set(pl.read_parquet(V16 / "documents_v16_reapresentado.parquet", columns=["document_key"])["document_key"])}
    novas, pacotes = {}, {}
    for e in new:
        key = e["document_key"]
        last = [w for w in e["restricted_windows"] if w["exercise_order"] == "ÚLTIMO"]
        if last and not e.get("evidence_category"):
            raise ValueError(f"{key}: janela ÚLTIMO sem evidence_category")
        package = (e.get("evidence") or {}).get("local_package")
        if package:
            found = ROOT / package
            if not found.exists() or sha(found) != e["evidence"]["source_sha256"]:
                raise ValueError(f"{key}: pacote {package} ausente ou com sha256 diferente")
            pacotes[key] = package
        novas[key] = {"categoria": e.get("evidence_category"), "janelas": e["restricted_windows"], "disponivel_em": e["evidence_available_date"],
                      "no_inventario_pit": key in docs["pit"], "no_inventario_reapresentado": key in docs["reapresentado"]}
        if key not in docs["pit"] | docs["reapresentado"]:
            raise ValueError(f"{key}: documento fora dos inventários da rodada")
    fixes = {}
    for fix in cur["correcoes"]:
        hit = [e for e in entries if e["document_key"] == fix["document_key"]]
        windows = [w for e in hit for w in e["restricted_windows"] if f"{w['start_date']}..{w['end_date']}" == fix["janela"]]
        if len(hit) != 1 or len(windows) != 1 or windows[0]["statements"] == fix["statements"]:
            raise ValueError(f"correção {fix['document_key']}: esperada uma entrada, uma janela e uma mudança")
        before = windows[0]["statements"]
        windows[0]["statements_v16_2"] = before
        windows[0]["statements"] = fix["statements"]
        hit[0]["corrected_in"] = "v17"
        hit[0]["correction_basis"] = "v17 (curadoria de escopo): a entrada listava DFC_MD, e o individual do documento está em DFC_MI"
        fixes[fix["document_key"]] = {"janela": fix["janela"], "antes": before, "depois": fix["statements"]}
    out = scope | {"version": scope["version"] + TAG, "operand_level_individual_equivalent": entries + new}
    write(SCOPE_V17, out)
    ScopePolicy.load(SCOPE_V17)
    receipt_update("politica_de_escopo", {
        "entradas_v16_2": len(entries), "entradas_v17": len(entries) + len(new), "novas": novas, "correcoes": fixes,
        "pacotes_conferidos_sha256": len(pacotes), "documented_consolidated_absence_inalterada": len(scope.get("documented_consolidated_absence", [])),
        "sha256_v16_2": sha(SCOPE_V162), "sha256_v17": sha(SCOPE_V17)})


def _selector(rule):
    from marketdata.services.accounting_controls import SELECTORS
    return tuple(rule["match"].get(k) for k in SELECTORS)


def catalogo():
    from marketdata.services.accounting_controls import AccountingControls
    v7, zero, factor, igb = read(CATALOG_V7), read(CUR / "regras_zero_v17.json")["rules"], read(CUR / "regras_fator_v17.json")["rules"], read(CUR / "ajustes_regras_igb.json")
    if (len(zero), len(factor)) != (966, 818):
        raise ValueError(f"regras: {len(zero)} de zero e {len(factor)} de fator")
    if any(not r["rule_id"].startswith(ZERO_PREFIX) for r in zero) or any(r["rule_id"].startswith(ZERO_PREFIX) for r in factor):
        raise ValueError("prefixo das regras de zero")
    added = zero + factor
    old_ids, old_keys = {r["rule_id"] for r in v7["rules"]}, {_selector(r) for r in v7["rules"]}
    old_canonical = {r["match"].get("canonical_id") for r in v7["rules"]} - {None}
    new_ids, new_keys, new_canonical = [r["rule_id"] for r in added], [_selector(r) for r in added], [r["match"]["canonical_id"] for r in added]
    for label, ids, old in (("rule_id", new_ids, old_ids), ("seletor", new_keys, old_keys), ("canonical_id", new_canonical, old_canonical)):
        if len(set(ids)) != len(ids) or set(ids) & old:
            raise ValueError(f"regra nova repetida ou em conflito com o catálogo v7 ({label}): duas regras na linha viram correction_rule_conflict")
    targets = {r["match"]["document_id"]: r["match"]["company_id"] for r in added}
    released = p16().released_documents(targets)[0]
    rows = {r["canonical_id"]: r for r in released.select(["canonical_id", "analytic_value", "quality_status"]).iter_rows(named=True)}
    bad = []
    for r in added:
        row = rows.get(r["match"]["canonical_id"])
        if row is None or row["quality_status"] != "available" or Decimal(str(r["expected_normalized_value"])) != row["analytic_value"]:
            bad.append(r["rule_id"])
    if bad:
        raise ValueError(f"{len(bad)} regras com valor esperado diferente do liberado (viram correction_precondition_conflict): {bad[:5]}")
    scope_docs = {e["document_key"].split("|")[-1] for e in read(SCOPE_V17)["operand_level_individual_equivalent"]}
    zero_docs = {r["match"]["document_id"] for r in zero}
    for doc, name in BOTH_NEEDED.items():
        if doc not in zero_docs or doc not in scope_docs:
            raise ValueError(f"{name} {doc}: regra e entrada precisam vir juntas (regra de zero {doc in zero_docs}, entrada {doc in scope_docs})")
    rules = [dict(r) for r in v7["rules"]]
    by_id = {r["rule_id"]: r for r in rules}
    changed = {}
    id_lists = dict(igb["rule_ids"]) if isinstance(igb["rule_ids"], list) else igb["rule_ids"]
    for item in igb["ajustes"]:
        doc = item["document_id"]
        for rule_id in id_lists[doc]:
            r = by_id[rule_id]
            if r["match"]["document_id"] != doc or r["evidence_available_date"] != item["de"]:
                raise ValueError(f"{rule_id}: documento ou data diferente do ajuste")
            r.update(evidence_available_date=item["para"], source_location=igb["source_location_nova"].replace("<doc>", doc), reason=igb["reason_novo"])
        changed[doc] = {"regras": len(id_lists[doc]), "de": item["de"], "para": item["para"]}
    if sum(v["regras"] for v in changed.values()) != 3488:
        raise ValueError("IGB: esperadas 3.488 regras")
    v8 = v7 | {"version": v7["version"] + TAG, "rules": rules + added, "v17_base_catalog": str(CATALOG_V7.relative_to(ROOT)),
               "v17_base_catalog_sha256": sha(CATALOG_V7), "v17_zero_rules": len(zero), "v17_factor_rules": len(factor), "v17_igb_adjusted": changed}
    write(CATALOG_V8, v8, indent=1)
    AccountingControls(v8, {"mechanical_zero_windows": ZERO_WINDOWS})
    receipt_update("catalogo_de_controles", {
        "regras_v7": len(v7["rules"]), "regras_v8": len(v8["rules"]), "regras_de_zero": len(zero), "regras_de_fator": len(factor), "ajustes_igb": changed,
        "chave_mechanical_zero_windows": ZERO_WINDOWS, "documentos_de_zero": len(zero_docs), "documentos_de_zero_sem_entrada": sorted(zero_docs - scope_docs),
        "sha256_v7": sha(CATALOG_V7), "sha256_v8": sha(CATALOG_V8)})


def politica_b():
    from marketdata.analytics.comparability_policy import ComparabilityPolicy
    policy = read(POLICY_V15)
    if set(policy) & {"declared_scale_guard"} or not policy.get("comparison_allowance") or not policy.get("route_relative_tolerance"):
        raise ValueError("política B: esperadas as duas tolerâncias e nenhuma guarda de escala")
    new = policy | {"version": policy["version"] + TAG, "comparison_allowance": policy["comparison_allowance"] | {"use_analytical_scale": True},
                    "route_relative_tolerance": policy["route_relative_tolerance"] | {"use_analytical_scale": True}, "declared_scale_guard": SCALE_GUARD}
    write(POLICY_V17, new)
    ComparabilityPolicy.load(POLICY_V17)
    receipt_update("politica_b", {"chaves_ligadas": {"comparison_allowance.use_analytical_scale": True, "route_relative_tolerance.use_analytical_scale": True,
                                                     "declared_scale_guard": SCALE_GUARD}, "sha256_v15": sha(POLICY_V15), "sha256_v17": sha(POLICY_V17)})


def controles():
    """Os controles v11 com os documentos das regras novas (zero, Springer, IGB) recalculados; todo o resto fica como está."""
    from marketdata.services.accounting_controls import AccountingControls
    P = p16()
    old = pl.read_parquet(CONTROLS_V11)
    catalog, policy_b = read(CATALOG_V8), read(POLICY_V17)
    basic_cfg = read(V16 / "basic_config_v16.json")
    policy = {"precision_evidence": basic_cfg.get("precision_evidence", {}), "comparison_allowance": policy_b["comparison_allowance"],
              "owners_total_without_nci": P.P12.OWNERS_RULE, "equity_supported_by_subaccounts": P.P15.EQUITY_RULE, "mechanical_zero_windows": ZERO_WINDOWS}
    new_rules = read(CUR / "regras_zero_v17.json")["rules"] + read(CUR / "regras_fator_v17.json")["rules"]
    igb = read(CUR / "ajustes_regras_igb.json")
    id_lists = dict(igb["rule_ids"]) if isinstance(igb["rule_ids"], list) else igb["rule_ids"]
    igb_ids = {i for ids in id_lists.values() for i in ids}
    igb_rules = [r for r in catalog["rules"] if r["rule_id"] in igb_ids]
    targets = {r["match"]["document_id"]: r["match"]["company_id"] for r in new_rules + igb_rules}
    part = P.released_documents(targets)[0]
    accounts = AccountingControls(catalog, policy).transform(part)["accounts"]
    redone = accounts.select(old.columns).cast(old.schema)
    if redone["canonical_id"].is_duplicated().any():
        raise ValueError("controles: linha recalculada repetida")
    kept = old.filter(~pl.col("canonical_id").is_in(redone["canonical_id"].implode()))
    controls = pl.concat([kept, redone]).sort("canonical_id")
    if controls["canonical_id"].is_duplicated().any():
        raise ValueError("controles v12: linhas repetidas")
    bad = accounts.filter(pl.col("treatment_timeline").str.contains("correction_precondition_conflict|correction_rule_conflict"))
    if bad.height:
        raise ValueError(f"controles v12: {bad.height} linhas com conflito de regra")
    p16().P.atomic_write_parquet(CONTROLS_V12, controls)
    join = redone.join(old, on="canonical_id", how="left", suffix="_v11")
    moved = join.filter(pl.col("treatment_timeline").ne_missing(pl.col("treatment_timeline_v11")))
    ruled = {r["match"]["canonical_id"] for r in new_rules} | {r["match"]["canonical_id"] for r in igb_rules}
    without_rule = moved.filter(~pl.col("canonical_id").is_in(sorted(ruled)))
    receipt_update("controles", {
        "linhas_v11": old.height, "linhas_v12": controls.height, "documentos_recalculados": len(targets), "linhas_recalculadas": redone.height,
        "linhas_recalculadas_sem_controle_v11": int(join["treatment_timeline_v11"].null_count()), "linhas_recalculadas_que_mudam": moved.height,
        "que_mudam_com_regra_nova_ou_ajustada": moved.height - without_rule.height, "que_mudam_sem_regra": without_rule.height,
        "que_mudam_sem_regra_com_controle_v11": without_rule.filter(pl.col("treatment_timeline_v11").is_not_null()).height,
        "chave_mechanical_zero_windows": ZERO_WINDOWS, "sha256_v11": sha(CONTROLS_V11), "sha256_v12": sha(CONTROLS_V12)})


def nci_rows():
    """Linhas 2.03.09 de accounting_released com o filtro de prepare() (sem coluna de DMPL); uma por canonical_id."""
    from marketdata.services.quarterly_research import document_key_expr
    paths = sorted(ROOT.glob("data/research/round*/**/accounting_released/*.parquet"))
    if len(paths) != 205:
        raise ValueError(f"accounting_released: {len(paths)} arquivos, esperados 205")
    frames = [pl.scan_parquet(p).filter((pl.col("account_code") == NCI) & pl.col("equity_column").fill_null("").eq("")).with_columns(
        pl.col("document_id").cast(pl.String), document_key_expr()).collect() for p in paths]
    rows = pl.concat(frames, how="diagonal_relaxed")
    if set(rows["statement_type"].unique()) != {"BPP"} or set(rows["account_name"].unique()) != {NCI_LABEL}:
        raise ValueError("2.03.09: demonstração ou rótulo inesperado")
    if rows.unique(["canonical_id", "analytic_value", "quality_status"]).height != rows["canonical_id"].n_unique():
        raise ValueError("2.03.09: canonical_id com valores diferentes entre arquivos")
    return rows.unique("canonical_id", keep="first", maintain_order=True)


DOCUMENT_COLUMNS = ["company_id", "cd_cvm", "cnpj", "document_type", "period_type", "reference_date", "filing_version", "document_key"]


def added_rows(old, nci):
    """As linhas 2.03.09 dos documentos deste arquivo de candidatas, com as colunas e tipos dele. O arquivo decide o universo: a PIT tem menos
    documentos que o reapresentado. Os metadados de documento vêm do próprio arquivo (a data de referência da Camil, por exemplo, foi
    revista na v12)."""
    meta = old.group_by("document_id").agg([pl.col(c).first() for c in DOCUMENT_COLUMNS] + [pl.col("document_key").n_unique().alias("_n")])
    if meta["_n"].max() != 1:
        raise ValueError("candidatas: document_id com mais de uma chave de documento")
    meta = meta.drop("_n")
    own = nci.join(meta.select("document_id"), on="document_id", how="semi")
    revised = own.join(meta.select("document_id", pl.col("document_key").alias("_key")), on="document_id").filter(pl.col("document_key") != pl.col("_key"))
    framed = own.drop(DOCUMENT_COLUMNS).join(meta, on="document_id").select(old.columns).cast(old.schema)
    return framed, revised["document_id"].unique().sort().to_list()


def contas():
    """2.03.09 nas candidatas v17. As linhas entram nos três estágios, como no molde (preparar_v16.anexos); só o dicionário básico as lê."""
    P = p16()
    nci = nci_rows()
    if set(nci["exercise_order"].unique()) != {"ÚLTIMO", "PENÚLTIMO"} or set(nci["consolidated"].unique()) != {True}:
        raise ValueError("2.03.09: esperadas só linhas consolidadas de ÚLTIMO e PENÚLTIMO")
    receipt = {"linhas_liberadas": nci.height, "companhias": nci["company_id"].n_unique(), "documentos": nci["document_id"].n_unique(),
               "consolidated": [True], "exercise_order": ["ÚLTIMO", "PENÚLTIMO"], "estagios": {}}
    for stage in STAGES:
        for label, suffix in (("pit", ""), ("reapresentado", "_reapresentado")):
            source = V16 / f"{stage}_candidate_accounts_v16{suffix}.parquet"
            old = pl.read_parquet(source)
            if old.filter(pl.col("account_code") == NCI).height:
                raise ValueError(f"{source.name}: já tem {NCI}")
            added, revised = added_rows(old, nci)
            if stage == "basic":  # cada bloco consolidado do patrimônio tem a sua linha, e vice-versa; só o documento de layout 2.07 da 021393 foge
                keys = ["document_id", "end_date", "exercise_order"]
                equity = old.filter((pl.col("account_code") == "2.03") & pl.col("consolidated") & (pl.col("account_name") == "Patrimônio Líquido Consolidado"))
                without_line = equity.join(added, on=keys, how="anti").height
                extra = added.join(equity, on=keys, how="anti")
                if without_line or extra.height:
                    raise ValueError(f"{source.name}: {without_line} blocos de 2.03 sem 2.03.09 e {extra.height} de 2.03.09 sem 2.03")
            new, before = P.append(source, added, f"{stage} ({label})")
            target = OUT / f"{stage}_candidate_accounts_v17{suffix}.parquet"
            P.P.atomic_write_parquet(target, new)
            receipt["estagios"][f"{stage}_{label}"] = {"anteriores": before, "anexadas": added.height, "linhas": new.height, "colunas": len(new.columns),
                                                       "documentos_com_metadados_do_arquivo": revised, "sha256_v16": sha(source), "sha256_v17": sha(target)}
            print(stage, label, before, added.height, flush=True)
            del old, new, added
    receipt["evidencia"] = conta_evidencia(nci)
    receipt_update("conta_2_03_09", receipt)


def conta_evidencia(nci):
    """A contagem que sustenta a regra de ausência, medida nos dados da v16.2."""
    panel = pl.scan_parquet(V162 / "pit/reintegrado/analytical_long.parquet").filter(pl.col("variable") == "equity_total").select(
        "company_id", "reference_date", "source_consolidated", "scope_reason", "status", "component_documents").collect().with_columns(
        pl.col("component_documents").list.first().str.split("|").list.last().alias("document_id"))
    last = nci.filter(pl.col("end_date") == pl.col("reference_date")).select("document_id", pl.col("analytic_value").alias("nci"))
    joined = panel.join(last, on="document_id", how="left").with_columns(
        pl.when(pl.col("nci").is_null()).then(pl.lit("sem_linha")).when(pl.col("nci") == 0).then(pl.lit("zero")).otherwise(pl.lit("valor")).alias("linha"))
    counts = joined.group_by("source_consolidated", "linha").len().sort("source_consolidated", "linha").to_dicts()
    missing = joined.filter(pl.col("source_consolidated") & (pl.col("linha") == "sem_linha")).select("company_id", "reference_date", "status").sort("company_id", "reference_date").to_dicts()
    paths = sorted(ROOT.glob("data/research/round*/**/accounting_released/*.parquet"))
    equity = pl.concat([pl.scan_parquet(p).filter((pl.col("account_code") == "2.03") & (pl.col("statement_type") == "BPP")).select("canonical_id", "consolidated", "account_name").collect()
                        for p in paths]).unique("canonical_id")
    return {"linhas_2_03_por_escopo": equity.group_by("consolidated", "account_name").len().sort("consolidated", "account_name").to_dicts(), "linhas_2_03_09_individual": 0,
            "observacoes_v16_2": counts, "consolidado_sem_linha": missing,
            "regra": {"equity_noncontrolling": "linha 2.03.09 lida; NA onde não há linha (nunca zero)",
                      "equity_controlling": "consolidado com linha: 2.03 - 2.03.09; escopo individual (herdado ou entrada de escopo): 2.03 do individual; consolidado sem linha ou restrita: NA"}}


def dicionario():
    d = read(DICT_V15)
    equity = next(a for a in d["accounts"] if a["variable"] == "equity_total")
    base = {k: v for k, v in equity.items() if k != "source_variants"}
    if {a["variable"] for a in d["accounts"]} & {"equity_noncontrolling", "equity_controlling", GATE} or base["description_normalization"] != "nfd_lower_accent_whitespace_v2":
        raise ValueError("dicionário: variável já existe ou normalização inesperada")
    nci = base | {"variable": "equity_noncontrolling", "code": NCI, "names": [NCI_LABEL], "scope": "consolidated non-controlling interests",
                  "rules": "inherit global policy; the individual statement has no such line, so a missing line stays NULL, never zero"}
    owners = base | {"variable": "equity_controlling", "names": [INDIVIDUAL_LABEL], "scope": "equity of the controlling shareholders",
                     "formula": "individual scope: reported 2.03 of the individual statement; consolidated scope: dependency contract, 2.03 - 2.03.09",
                     "rules": "the individual label fails on a consolidated line (account_definition_not_verified): the contract writes the difference when the 2.03.09 "
                              "line was read; without it the consolidated value stays NULL"}
    gate = base | {"variable": GATE, "names": [NCI_LABEL], "scope": "technical",
                   "formula": "NULL at the stage; dependency contract: alias of equity_noncontrolling",
                   "rules": "2.03 with a label it never has: NULL, not retried at a later cutoff. Changing to a value is what fires the recipes of equity_controlling"}
    new = d | {"version": d["version"] + TAG, "accounts": d["accounts"] + [nci, owners, gate]}
    write(DICT_V17, new)
    (OUT / "painel").mkdir(exist_ok=True)
    columns = pl.read_parquet(ROOT / "data/exports/v16_2_20261030/dicionario.parquet").columns
    note = ("Componentes ausentes, restritos ou incompatíveis mantêm o resultado nulo. Escopo consolidado ou individual herdado conforme "
            "source_consolidated/scope_inherited. Consulte result_available_from e result_known_at_observation_cutoff.")
    stock, mean = "Posição na data de referência; não é fluxo acumulado.", "Média das posições nos dois extremos separados por doze meses."
    rows = [
        ("equity_noncontrolling", "Participação dos não controladores (R$)", stock, "Conta 2.03.09 do balanço consolidado. O formulário individual não tem a conta: nula em escopo individual, nunca zero.", "Valor reportado de 2.03.09."),
        ("equity_noncontrolling_prior_year_at_current_cutoff", "Participação dos não controladores doze meses antes (R$)", "Posição doze meses antes, conhecida no corte.", "Conta 2.03.09 doze meses antes.", "Valor reportado de 2.03.09 doze meses antes."),
        ("equity_noncontrolling_average", "Participação dos não controladores — média dos extremos anuais (R$)", mean, "Média das posições, com os dois extremos positivos.", "(posição atual + posição de doze meses antes) / 2."),
        ("equity_controlling", "Patrimônio líquido dos controladores (R$)", stock, "Patrimônio líquido total menos a participação dos não controladores. Em escopo individual é a conta 2.03 do individual, que não tem não controladores.", "Consolidado: 2.03 − 2.03.09. Individual: 2.03. Consolidado sem a linha 2.03.09: nulo."),
        ("equity_controlling_prior_year_at_current_cutoff", "Patrimônio líquido dos controladores doze meses antes (R$)", "Posição doze meses antes, conhecida no corte.", "Mesma regra de equity_controlling, doze meses antes.", "Consolidado: 2.03 − 2.03.09 doze meses antes. Individual: 2.03."),
        ("equity_controlling_average", "Patrimônio líquido dos controladores — média dos extremos anuais (R$)", mean, "Média das posições, com os dois extremos positivos.", "(posição atual + posição de doze meses antes) / 2."),
        (GATE, "Coluna técnica: 2.03.09 lida", stock, "Cópia de equity_noncontrolling, usada só para decidir a receita de equity_controlling.", "equity_noncontrolling."),
        (f"{GATE}_prior_year_at_current_cutoff", "Coluna técnica: 2.03.09 lida, doze meses antes", "Posição doze meses antes, conhecida no corte.", "Cópia de equity_noncontrolling_prior_year_at_current_cutoff.", "equity_noncontrolling_prior_year_at_current_cutoff."),
        (f"{GATE}_average", "Coluna técnica sem valor", mean, "Sempre nula: subproduto do registro técnico no dicionário.", "Não se aplica."),
    ]
    rows = [dict(zip(columns, (v, label, period, "reais (R$)", definition, formula, note, ""))) for v, label, period, definition, formula in rows]
    if [r["variable"] for r in rows] != NEW_VARIABLES:
        raise ValueError("suplemento do dicionário diferente das variáveis novas")
    pl.DataFrame(rows, schema={c: pl.String for c in columns}).write_csv(OUT / "painel/dicionario_suplemento_v17.csv")
    receipt_update("dicionario", {
        "variaveis_novas": NEW_VARIABLES, "dictionary_supplement": "data/audits/v17_20261030/painel/dicionario_suplemento_v17.csv",
        "RESTATED_VARS": {"situacao": "lista fixa em marketdata/services/panel_release.py:42-47, código congelado",
                          "faltariam": ["equity_noncontrolling", "equity_controlling"],
                          "efeito": "o painel principal não traz equity_controlling_restated; os valores reapresentados ficam em painel_reapresentado, que leva todas as variáveis",
                          "exige_edicao_para_a_fase_3": False,
                          "motivo": "nenhuma configuração da base lê uma coluna *_restated de patrimônio; a B/M usa o valor PIT"},
        "sha256_v15": sha(DICT_V15), "sha256_v17": sha(DICT_V17)})


def contratos():
    from marketdata.services.accepted_quarters import validate_accepted_settings
    methods = read(CUR / "origin_methods.json")
    stage_exclude = read(V16 / "basic_config_v16.json")["method_invariant_cash_flow_totals"]["exclude"]
    canonical = lambda items: sorted((e["company_id"], e["consolidated"]) for e in items)
    if canonical(methods["exclude"]) != canonical(stage_exclude) or len(methods["origin_methods"]) != 3095:
        raise ValueError("origin_methods: exclusões diferentes das do estágio ou contagem diferente de 3.095")
    guard = {"version": "dfc-method-guard-" + methods["version"], "exclude": methods["exclude"], "origin_methods": methods["origin_methods"]}
    recipes = [
        {"variable": GATE, "components": ["equity_noncontrolling"], "operation": "alias", "formula": "alias(equity_noncontrolling)"},
        {"variable": f"{GATE}_prior_year_at_current_cutoff", "components": ["equity_noncontrolling_prior_year_at_current_cutoff"], "operation": "alias",
         "formula": "alias(equity_noncontrolling_prior_year_at_current_cutoff)"},
        {"variable": "equity_controlling", "components": ["equity_total", GATE], "operation": "weighted_sum", "weights": [1, -1], "only_if_dependency_changed": True,
         "formula": "equity_total-equity_noncontrolling"},
        {"variable": "equity_controlling_prior_year_at_current_cutoff", "components": ["equity_total_prior_year_at_current_cutoff", f"{GATE}_prior_year_at_current_cutoff"],
         "operation": "weighted_sum", "weights": [1, -1], "only_if_dependency_changed": True,
         "formula": "equity_total_prior_year_at_current_cutoff-equity_noncontrolling_prior_year_at_current_cutoff"},
        {"variable": "equity_controlling_average", "components": ["equity_controlling", "equity_controlling_prior_year_at_current_cutoff"], "operation": "mean",
         "positive_components": True, "only_if_dependency_changed": True, "formula": "(equity_controlling+equity_controlling_prior_year_at_current_cutoff)/2"}]
    identities = [{"variable": "equity_controlling", "components": ["equity_total", "equity_noncontrolling"], "weights": [1, -1], "require_components": False}]
    receipt = {}
    for label, (source, target) in CONTRACTS.items():
        contract = read(source)
        if {r["variable"] for r in contract["recipes"]} & set(NEW_VARIABLES):
            raise ValueError(f"{source.name}: receita já existe")
        accepted = contract["accepted_quarters"] | {"dfc_method_guard": guard, "basis_status_evidence": BASIS_STATUS}
        new = contract | {"version": contract["version"] + TAG, "accepted_quarters": accepted, "identities": contract["identities"] + identities,
                          "derived_from": str(source.relative_to(ROOT))}
        if label == "integracao":  # a reintegração recebe as linhas prontas
            new["recipes"] = contract["recipes"] + recipes
        validate_accepted_settings(accepted)
        write(target, new)
        receipt[label] = {"receitas": [len(contract["recipes"]), len(new["recipes"])], "identidades": [len(contract["identities"]), len(new["identities"])],
                          "dfc_method_guard_ids": len(guard["origin_methods"]), "dfc_method_guard_escopos": len(guard["exclude"]), "basis_status_evidence": BASIS_STATUS,
                          "sha256_antes": sha(source), "sha256_v17": sha(target)}
    receipt_update("contratos", receipt)


def _replace(value, table, used):
    """Troca exata ou de prefixo de caminho (com separador), como preparar_v16_2.configs, contando cada par."""
    if isinstance(value, dict):
        return {k: _replace(v, table, used) for k, v in value.items()}
    if isinstance(value, list):
        return [_replace(v, table, used) for v in value]
    if isinstance(value, str):
        for old, new in table.items():
            if value == old or value.startswith(old + "\\"):
                used[old] = used.get(old, 0) + 1
                return new + value[len(old):]
    return value


def stage_configs():
    flat = p16().P12._helpers()[0]
    done, paths = {}, []
    for stage in STAGES:
        paths += [(V16 / f"{stage}_config_v16.json", OUT / f"{stage}_config_v17.json"),
                  (V16 / f"{stage}_config_v16_reapresentado.json", OUT / f"{stage}_config_v17_reapresentado.json")]
    paths.append((V16 / "individual_config_icpc09_v16.json", OUT / "individual_config_icpc09_v17.json"))
    for source, target in paths:
        cfg = read(source)
        table = {str(CONTROLS_V11): str(CONTROLS_V12)}
        if source.name.startswith("basic"):
            if cfg["dictionary"] != str(DICT_V15):
                raise ValueError(f"{source.name}: dicionário inesperado")
            table[str(DICT_V15)] = str(DICT_V17)
        used = {}
        new = _replace(cfg, table, used)
        if used != {k: 1 for k in table}:
            raise ValueError(f"{source.name}: substituições {used}")
        if cfg.get("prior_year_balance_after_scope_transition") == "individual_hypothesis":
            rules = cfg["prior_year_balance_zero_comparative_rules"]
            if rules != ["MECHANICAL_ZERO_COMPARATIVE_", "REVIEWED_COMPARATIVE_"]:
                raise ValueError(f"{source.name}: prefixos inesperados")
            new["prior_year_balance_zero_comparative_rules"] = rules + [ZERO_PREFIX]
        changed = {k for k, v in flat(new).items() if flat(cfg).get(k) != v} | {k for k in flat(cfg) if k not in flat(new)}
        allowed = {"account_controls", "dictionary"} | {f"prior_year_balance_zero_comparative_rules[{i}]" for i in range(3)}
        if not changed <= allowed or "account_controls" not in changed:
            raise ValueError(f"{source.name}: chaves alteradas {changed}")
        write(target, new)
        done[source.name] = {"arquivo": target.name, "chaves": sorted(changed)}
    return done


def run_configs():
    """As 8 configurações das rodadas: as da v16.2, trocando caminhos com a contagem esperada de cada troca."""
    stage = {str(V16 / f"{s}_config_v16{x}.json"): str(OUT / f"{s}_config_v17{x}.json") for s in STAGES for x in ("", "_reapresentado")}
    stage[str(V16 / "individual_config_icpc09_v16.json")] = str(OUT / "individual_config_icpc09_v17.json")
    accounts = {str(V16 / f"{s}_candidate_accounts_v16{x}.parquet"): str(OUT / f"{s}_candidate_accounts_v17{x}.parquet") for s in STAGES for x in ("", "_reapresentado")}
    table = {str(SCOPE_V162): str(SCOPE_V17), str(POLICY_V15): str(POLICY_V17), EXEC_V162: EXEC, str(CONTRACTS["integracao"][0]): str(CONTRACTS["integracao"][1]),
             str(CONTRACTS["reintegracao"][0]): str(CONTRACTS["reintegracao"][1]), str(ROOT / "data/audits/v16_1_20261029/pit/lacunas_final/celulas.parquet"): str(V162 / "pit/lacunas_final/celulas.parquet")}
    table |= stage | accounts
    expected = {"run_pit_v16_2.json": {str(SCOPE_V162): 1, str(POLICY_V15): 1, EXEC_V162: 1, str(CONTRACTS["integracao"][0]): 1},
                "run_restated_v16_2.json": {str(SCOPE_V162): 1, str(POLICY_V15): 1, EXEC_V162: 1, str(CONTRACTS["integracao"][0]): 1},
                "run_icpc09_v16_2.json": {str(SCOPE_V162): 1, str(POLICY_V15): 1, EXEC_V162: 1},
                "reintegrar_pit_v16_2.json": {EXEC_V162: 2, str(CONTRACTS["reintegracao"][0]): 1},
                "reintegrar_restated_v16_2.json": {EXEC_V162: 2, str(CONTRACTS["reintegracao"][0]): 1},
                "lacunas_pit_v16_2.json": {EXEC_V162: 1}, "lacunas_restated_v16_2.json": {EXEC_V162: 1},
                "lacunas_pit_v16_2_final.json": {EXEC_V162: 1, str(ROOT / "data/audits/v16_1_20261029/pit/lacunas_final/celulas.parquet"): 1}}
    CONFIGS.mkdir(exist_ok=True)
    done = {}
    for name, counts in expected.items():
        source = CONFIGS_V162 / name
        cfg = read(source)
        used = {}
        new = _replace(cfg, table, used)
        stages = len(cfg.get("stages", []))
        wanted = dict(counts)
        if stages:
            ok = sum(v for k, v in used.items() if k in stage) == stages and sum(v for k, v in used.items() if k in accounts) == stages
            if not ok:
                raise ValueError(f"{name}: estágios ou candidatas sem troca: {used}")
        if {k: v for k, v in used.items() if k not in stage and k not in accounts} != wanted:
            raise ValueError(f"{name}: trocas {used} diferentes do esperado {wanted}")
        if name.startswith("lacunas"):
            new["accumulated_operand_naming"] = OPERAND_NAMING
        target = CONFIGS / name.replace("_v16_2", "_v17")
        write(target, new)
        done[name] = {"arquivo": target.name, "trocas": sum(used.values()), "chaves_novas": ["accumulated_operand_naming"] if name.startswith("lacunas") else []}
    texts = {p.name: p.read_text("utf8") for p in CONFIGS.glob("*_v17*.json") if "piloto" not in p.name}
    if len(texts) != 8:
        raise ValueError(f"{len(texts)} configurações, esperadas 8")
    forbidden = ("scope_policy_v16_2", "policy_B_v15", "motor_execucoes\\\\v16_2", "_candidate_accounts_v16", "dependency_contract_integracao_ref", "dependency_contract_v10d_ref",
                 "_config_v16", "v16_1_20261029")
    hits = {n: [f for f in forbidden if f in t] for n, t in texts.items() if any(f in t for f in forbidden)}
    if hits:
        raise ValueError(f"configuração ainda aponta para insumos anteriores: {hits}")
    return done


def configs():
    receipt_update("configuracoes", {
        "estagios": stage_configs(), "rodadas": run_configs(),
        "chaves": {"mechanical_zero_windows": "controles v12, política de AccountingControls (catálogo v8)", "prior_year_balance_zero_comparative_rules": f"+ {ZERO_PREFIX} em basic e basic_reapresentado",
                   "accepted_quarters.dfc_method_guard": "contratos de integração e de reintegração", "accepted_quarters.basis_status_evidence": "contratos de integração e de reintegração",
                   "use_analytical_scale": "policy_B_v17 (comparison_allowance e route_relative_tolerance)", "declared_scale_guard": "policy_B_v17",
                   "accumulated_operand_naming": "lacunas_pit, lacunas_restated e lacunas_pit_final",
                   "strict": "não se aplica a esta rodada: signal_previous_selection_strict e event_dates_strict são da formação (Fase 4) e strict_checks é do portão de pesquisa"}})


def derive(source, target, pairs):
    text = source.read_text("utf8")
    for old, new, count in pairs:
        if text.count(old) != count:
            raise ValueError(f"{source.name}: {old!r} aparece {text.count(old)} vezes, esperadas {count}")
        text = text.replace(old, new)
    target.write_text(text, encoding="utf8", newline="\n")
    return {"origem": source.name, "trocas": sum(c for _, _, c in pairs)}


def scripts():
    done = {
        "rodar_v17.sh": derive(V162 / "rodar_v16_2.sh", OUT / "rodar_v17.sh", [
            ("# Rodada contábil v16.2: PIT, reapresentado e ICPC 09 da v16 com a política de escopo v16.2 (7 entradas restritas à DRE estendidas aos fluxos e a entrada nova da Raia 1T16), em C:/motor_execucoes/v16_2_20261030",
             "# Rodada contábil v17: PIT, reapresentado e ICPC 09 com os insumos de preparar_v17.py (política de escopo, catálogo v8, controles v12, política B, contratos e conta 2.03.09), em C:/motor_execucoes/v17_20261030", 1),
            ("#   sh data/audits/v16_2_20261030/rodar_v16_2.sh > data/audits/v16_2_20261030/rodar_v16_2.log 2>&1", "#   sh data/audits/v17_20261030/rodar_v17.sh > data/audits/v17_20261030/rodar_v17.log 2>&1", 1),
            ('C="$ROOT/data/audits/v16_2_20261030/configs"', 'C="$ROOT/data/audits/v17_20261030/configs"', 1),
            ('OUT="C:/motor_execucoes/v16_2_20261030"', 'OUT="C:/motor_execucoes/v17_20261030"', 1),
            ('run_${run}_v16_2.json', 'run_${run}_v17.json', 1), ('reintegrar_${run}_v16_2.json', 'reintegrar_${run}_v17.json', 1),
            ('lacunas_${run}_v16_2.json', 'lacunas_${run}_v17.json', 1), ('lacunas_pit_v16_2_final.json', 'lacunas_pit_v17_final.json', 1)]),
        "rodar_piloto_v17.sh": derive(V162 / "rodar_piloto_v16_2.sh", OUT / "rodar_piloto_v17.sh", [
            ("# Piloto da v16.2: PIT das 4 companhias das entradas estendidas e da nova, regeneração e reintegração em C:/motor_execucoes/v16_2_piloto. Lance da raiz:",
             "# Piloto da v17: PIT das 16 companhias (piloto_v17.PILOTO), regeneração e reintegração em C:/motor_execucoes/v17_piloto. Lance da raiz:", 1),
            ("#   sh data/audits/v16_2_20261030/rodar_piloto_v16_2.sh > data/audits/v16_2_20261030/rodar_piloto_v16_2.log 2>&1", "#   sh data/audits/v17_20261030/rodar_piloto_v17.sh > data/audits/v17_20261030/rodar_piloto_v17.log 2>&1", 1),
            ("# Depois: python data/audits/v16_2_20261030/piloto_v16_2.py conferir (células contra o PIT reintegrado da v16.1).",
             "# Depois: python data/audits/v17_20261030/piloto_v17.py conferir (gate contra a curadoria e células contra o PIT reintegrado anterior).", 1),
            ('C="$ROOT/data/audits/v16_2_20261030/configs"', 'C="$ROOT/data/audits/v17_20261030/configs"', 1),
            ('OUT="${PILOTO:-C:/motor_execucoes/v16_2_piloto}"', 'OUT="${PILOTO:-C:/motor_execucoes/v17_piloto}"', 1),
            ('run_pit_piloto_v16_2.json', 'run_pit_piloto_v17.json', 1), ('reintegrar_pit_piloto_v16_2.json', 'reintegrar_pit_piloto_v17.json', 1)]),
        "copiar_para_o_projeto.py": derive(V162 / "copiar_para_o_projeto.py", OUT / "copiar_para_o_projeto.py", [
            ('"""Cópia da rodada contábil v16.2 para esta pasta, conferida por sha256.', '"""Cópia da rodada contábil v17 para esta pasta, conferida por sha256.', 1),
            ("Executar da raiz, depois de rodar_v16_2.sh: python data/audits/v16_2_20261030/copiar_para_o_projeto.py", "Executar da raiz, depois de rodar_v17.sh: python data/audits/v17_20261030/copiar_para_o_projeto.py", 1),
            ("PIT, reapresentado, ICPC 09 e registros do staging C:/motor_execucoes/v16_2_20261030, pelo script da v15", "PIT, reapresentado, ICPC 09 e registros do staging C:/motor_execucoes/v17_20261030, pelo script da v15", 1),
            ('SOURCE = Path("C:/motor_execucoes/v16_2_20261030")', 'SOURCE = Path("C:/motor_execucoes/v17_20261030")', 1)])}
    for name in done:
        if "v16_2" in (OUT / name).read_text("utf8") or "v16.2" in (OUT / name).read_text("utf8"):
            raise ValueError(f"{name}: sobrou referência à v16.2")
    receipt_update("scripts", done)


def conferir():
    """Carga barata antes do piloto: a QuarterlyResearch de cada configuração básica e as guardas dos contratos."""
    from marketdata.analytics.comparability_policy import ComparabilityPolicy
    from marketdata.services.quarterly_research import QuarterlyResearch
    from marketdata.services.accounting_controls import AccountingControls
    result = {}
    AccountingControls(read(CATALOG_V8), {"mechanical_zero_windows": ZERO_WINDOWS})
    for name, scope in (("basic_config_v17.json", SCOPE_V17), ("basic_config_v17_reapresentado.json", SCOPE_V17)):
        cfg = read(OUT / name) | {"scope_policy": str(scope), "comparability_policy": str(POLICY_V17), "output": str(Path("C:/motor_execucoes/v17_piloto/conferir") / Path(name).stem)}
        temp = Path("C:/motor_execucoes/v17_piloto/conferir")
        temp.mkdir(parents=True, exist_ok=True)
        (temp / name).write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf8")
        service = QuarterlyResearch(temp / name)
        if not {"equity_noncontrolling", "equity_controlling", GATE} <= {m["variable"] for m in service.maps}:
            raise ValueError(f"{name}: dicionário sem as variáveis novas")
        result[name] = {"alertas_de_versao": service.scope_version_alerts, "controles": len(service.control_index), "regras_de_saldo": cfg["prior_year_balance_zero_comparative_rules"]}
    result["politica_b"] = ComparabilityPolicy.load(POLICY_V17).digest
    receipt_update("carga", result)


STEPS = {"politica": politica, "catalogo": catalogo, "politicaB": politica_b, "controles": controles, "contas": contas, "dicionario": dicionario,
         "contratos": contratos, "configs": configs, "scripts": scripts, "conferir": conferir}

if __name__ == "__main__":
    for step in sys.argv[1:] or list(STEPS):
        print("==", step, flush=True)
        STEPS[step]()
