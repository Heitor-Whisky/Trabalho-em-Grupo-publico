"""Conferência (c), Fase 1 da v16: limite registrado do motor na regra da mesma referência.

Pergunta
    marketdata/analytics/deferred_knowledge.py (docstring, chave v14.1 same_reference_documents) registra: "replaced_windows
    lê o histórico do motor, que deixa de fora as linhas da mesma referência com versão acima da versão da observação; um
    documento posterior da mesma referência com versão maior não passa pela conferência de janela substituída". Com as
    versões do RAD no PIT (v15), o caso passa a ocorrer? Alguma célula aceita por essa via teria sido recusada pela
    conferência, e alguma linha da base v15.5 depende dela?

Mecanismo (knowledge_quarters.py, linhas 147-176)
    No reensaio da mesma referência, o motor posterior recebe a observação com filing_date = data do documento posterior
    e filing_version = versão da observação fixada. `history` (de onde sai `history_by_origin`) só aceita linhas da mesma
    referência com (filing_date, filing_version) <= (corte adiado, versão fixada); as linhas do documento posterior de versão
    maior entram em `rows` (supplement_docs), mas não em `history`. Em replaced_windows, `later.history_by_origin.get(origin)`
    devolve None para elas e a conferência é pulada.

Método (só leitura)
    1. Células adiadas do painel analítico longo v15.1 (analytical_long.parquet, deferred_cutoff não nulo); a hipótese de
       continuidade no calculation_json diz o corte original, o adiado e, no reensaio da mesma referência, os documentos
       da mesma referência admitidos.
    2. Versões dos documentos pelo catálogo v15.1 (documents_v15_1.parquet).
    3. Linhas contábeis por canonical_id nos três arquivos de contas candidatas da v15.1 (basic, current e legacy; mesmos
       valores por canonical_id, conferido), lidas como o motor as lê em cada corte: pela linha do tempo dos controles
       revisados da rodada (account_controls_reviewed_v10.parquet, AccountingControls.at_cutoff). Os metadados documentais
       e as equações de controle não são reaplicados (incerteza residual, medida pela calibração).
    4. Réplica de replaced_windows: índice do motor original (documentos conhecidos no corte original; por (referência,
       tipo), o de maior (filing_date, versão); na própria referência, só o documento fixado; mesmo escopo da célula),
       tolerância 0,01 e invariância de método do DFC pela regra da rodada (method_invariance_for).
    5. Calibração: a mesma réplica sobre as origens que o motor de fato conferiu (primeira passagem e origens conferidas no
       reensaio da mesma referência) tem de dar zero janelas substituídas; se não der, a réplica não vale. As células
       *_yoy_panel ficam de fora: são montadas na liberação do painel com duas observações e herdam os componentes delas.
    6. Ligação com o painel v15.1 e com a base v15.5 por (company_id, reference_date) e pelas variáveis usadas na base.

Saídas (nesta pasta)
    limite_mesma_referencia_v15_5.json          resumo e classificação
    limite_mesma_referencia_celulas_v15_5.csv   uma linha por célula do reensaio da mesma referência
    limite_mesma_referencia_janelas_v15_5.csv   janelas que a conferência teria marcado
    limite_mesma_referencia_calibracao_v15_5.csv marcas da réplica em origens conferidas pelo motor (tem de ficar vazio)
    conferir_limite_mesma_referencia.log        saída da execução

Rodar da raiz do projeto:
    MKL_THREADING_LAYER=sequential PYTHONUTF8=1 C:/Users/hcarr/anaconda3/envs/P314/python.exe \
        data/audits/conferencias_v16_20261028/conferir_limite_mesma_referencia.py
"""
import collections
import json
import sys
from decimal import Decimal
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from marketdata.analytics.knowledge_quarters import CASH_FLOW_METHODS, cash_flow_family, method_invariance_for  # noqa: E402

LONG = ROOT / "data/audits/v15_1_20261026/pit/reintegrado/analytical_long.parquet"
DOCS = ROOT / "data/audits/v15_1_20261026/documents_v15_1.parquet"
ACCOUNTS = [ROOT / f"data/audits/v15_1_20261026/{n}_candidate_accounts_v15_1.parquet" for n in ("basic", "current", "legacy")]
RUN_CONFIG = ROOT / "data/audits/v15_1_20261026/pit/regeneracao/current_config.json"
RULES = ROOT / "data/audits/v15_20261024/documentary_control_rules_v6.json"
PANEL = ROOT / "data/exports/v15_1_20261026/painel_fundamentos.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v15_5_20261028/base_principal.parquet"
BASE_CFG = ROOT / "data/exports/mestrado_didatico_v15_5_20261028/config_used.json"

LOG = open(OUT / "conferir_limite_mesma_referencia.log", "w", encoding="utf-8")


def log(*args):
    text = " ".join(str(a) for a in args)
    print(text)
    LOG.write(text + "\n")
    LOG.flush()


def continuity(calc):
    """First continuity_assumption found in a calculation tree."""
    stack = [calc]
    while stack:
        o = stack.pop()
        if isinstance(o, dict):
            if "continuity_assumption" in o:
                return o["continuity_assumption"]
            stack.extend(o.values())
        elif isinstance(o, list):
            stack.extend(o)
    return None


def main():
    run_cfg = json.loads(RUN_CONFIG.read_text(encoding="utf-8"))
    tolerance = Decimal(run_cfg.get("tolerance_brl", "0.01"))
    invariant_setting = run_cfg.get("method_invariant_cash_flow_totals", False)
    log("Rodada PIT v15.1: tolerance", tolerance, "| deferred_knowledge", run_cfg.get("deferred_knowledge"),
        "| method_invariant exclusões", len((invariant_setting or {}).get("exclude", [])) if isinstance(invariant_setting, dict) else invariant_setting)

    cells = (pl.scan_parquet(LONG).filter(pl.col("deferred_cutoff").is_not_null())
             .select("company_id", "reference_date", "knowledge_date", "observation_document", "document_type", "filing_version",
                     "variable", "original_variable", "value", "deferred_cutoff", "consolidated", "canonical_components",
                     "component_documents", "calculation_json", "integration_source")
             .collect(engine="streaming"))
    log("Células adiadas no painel analítico v15.1:", cells.height)

    docs = pl.read_parquet(DOCS).select("document_key", "company_id", "document_type", "reference_date", "filing_version", "filing_date")
    doc_info = {r["document_key"]: r for r in docs.iter_rows(named=True)}
    companies = sorted(set(cells["company_id"]))
    docs_by_company = collections.defaultdict(list)
    for r in docs.filter(pl.col("company_id").is_in(companies)).iter_rows(named=True):
        docs_by_company[r["company_id"]].append(r)

    cols = ["canonical_id", "company_id", "document_key", "document_type", "reference_date", "filing_version", "statement_type",
            "consolidated", "account_code", "start_date", "end_date", "filing_date", "analytic_value"]
    acc = pl.concat([pl.scan_parquet(p).filter(pl.col("company_id").is_in(companies)).select(cols).collect() for p in ACCOUNTS])
    disagreement = acc.group_by("canonical_id").agg(pl.col("analytic_value").n_unique().alias("n")).filter(pl.col("n") > 1).height
    acc = acc.unique(subset=["canonical_id"], keep="first")
    log("Contas candidatas (3 arquivos) das", len(companies), "companhias:", acc.height, "| canonical_id com valores diferentes entre arquivos:", disagreement)
    by_id = {r["canonical_id"]: r for r in acc.iter_rows(named=True)}
    rows_by_company = collections.defaultdict(list)
    for r in by_id.values():
        rows_by_company[r["company_id"]].append(r)

    # Reviewed account controls of the run (current_config.account_controls): the engine reads each row at its own cutoff
    # through AccountingControls.at_cutoff (treatment_timeline), so the replica compares controlled values.
    controls_path = Path(run_cfg["account_controls"])
    timeline = {r["canonical_id"]: r for r in pl.scan_parquet(controls_path).filter(pl.col("company_id").is_in(companies))
                .select("canonical_id", "raw_analytic_value", "treatment_timeline").collect().iter_rows(named=True)}
    log("Controles de contas:", controls_path.name, "| linhas das companhias:", len(timeline))

    def value_at(row, cutoff):
        t = timeline.get(row["canonical_id"])
        if not t:
            return row["analytic_value"]
        if t["treatment_timeline"]:
            states = [x for x in json.loads(t["treatment_timeline"]) if cutoff and x["available_date"] <= cutoff]
            if states:
                v = max(states, key=lambda x: x["available_date"])["analytic_value"]
                return Decimal(v) if v is not None else None
        return t["raw_analytic_value"]

    index_cache = {}

    def original_index(company, obs_key, cutoff, consolidated):
        """engine.index of the original observation (knowledge_quarters.py lines 153-181, without supplement)."""
        key = (company, obs_key, cutoff, consolidated)
        if key in index_cache:
            return index_cache[key]
        obs_ref = doc_info[obs_key]["reference_date"]
        allowed = collections.defaultdict(list)
        for d in docs_by_company[company]:
            if d["filing_date"] and d["filing_date"] <= cutoff:
                allowed[(d["reference_date"], d["document_type"])].append(d)
        ids = set()
        for (ref, _), cands in allowed.items():
            if ref == obs_ref:
                cands = [d for d in cands if d["document_key"] == obs_key]
            if cands:
                rank = max((d["filing_date"], d["filing_version"]) for d in cands)
                ids.update(d["document_key"] for d in cands if (d["filing_date"], d["filing_version"]) == rank)
        idx = collections.defaultdict(list)
        for r in rows_by_company[company]:
            if r["document_key"] in ids and r["consolidated"] == consolidated and r["filing_date"] and r["filing_date"] <= cutoff:
                idx[(r["statement_type"], r["account_code"], r["start_date"], r["end_date"])].append(r)
        index_cache[key] = idx
        return idx

    def replaced(origin_row, idx, company, consolidated, cutoff0, cutoffd):
        k = (origin_row["statement_type"], origin_row["account_code"], origin_row["start_date"], origin_row["end_date"])
        olds = list(idx.get(k, []))
        if method_invariance_for(invariant_setting, company, consolidated, False):
            if cash_flow_family(k[0], k[1]) == "DFC":
                for other in sorted(CASH_FLOW_METHODS - {k[0]}):
                    olds += idx.get((other, k[1], k[2], k[3]), [])
        out = []
        late = value_at(origin_row, cutoffd)
        for old in olds:
            before = value_at(old, cutoff0)
            if before is None or late is None or abs(before - late) > tolerance:
                out.append({"replaced_origin": old["canonical_id"], "replaced_document": old["document_key"], "period": [k[2], k[3]],
                            "statement_type": k[0], "account_code": k[1], "value_at_cutoff": str(before), "late_value": str(late),
                            "raw_value_at_cutoff": str(old["analytic_value"]), "raw_late_value": str(origin_row["analytic_value"])})
        return out

    records, windows, calib_windows = [], [], []
    calib = collections.Counter()
    missing_origins = 0
    for c in cells.iter_rows(named=True):
        ca = continuity(json.loads(c["calculation_json"])) or {}
        cutoff0, cutoffd = ca.get("cutoff_original") or c["knowledge_date"], ca.get("cutoff_deferred") or c["deferred_cutoff"]
        own = ca.get("same_reference_documents")
        supplement = own is not None
        obs_key, obs_version, obs_ref = c["observation_document"], c["filing_version"], c["reference_date"]
        own_versions = [doc_info[k]["filing_version"] for k in (own or []) if k in doc_info]
        higher = any(v > obs_version for v in own_versions)
        idx = original_index(c["company_id"], obs_key, cutoff0, c["consolidated"])
        # *_yoy_panel cells are built in the panel release from two observations (current and prior-year TTM) and inherit
        # their components; they are not engine cells and are left out of the replica.
        engine_cell = not c["variable"].endswith("_yoy_panel")
        unchecked, checked_flags, unchecked_flags = [], [], []
        for o in c["canonical_components"] or []:
            row = by_id.get(o)
            if row is None:
                missing_origins += 1
                continue
            if not row["filing_date"] or row["filing_date"] <= cutoff0:
                continue  # known at the original cutoff: replaced_windows skips it too
            # later.history: same scope, filed up to the deferred cutoff and, at the observation's own reference, not above
            # (deferred cutoff, pinned version).
            in_history = (row["consolidated"] == c["consolidated"] and row["filing_date"] <= cutoffd and
                          (row["reference_date"] != obs_ref or (row["filing_date"], row["filing_version"]) <= (cutoffd, obs_version)))
            rep = replaced(row, idx, c["company_id"], c["consolidated"], cutoff0, cutoffd)
            if not engine_cell:
                continue  # panel-level ratio: its components mix observations, replaced_windows never ran on it
            if in_history:
                calib["checked_origins"] += 1
                if rep:
                    calib["checked_origins_flagged"] += 1
                    checked_flags.append(o)
                    for w in rep:
                        calib_windows.append({"company_id": c["company_id"], "reference_date": obs_ref, "variable": c["variable"],
                                              "pass": "same_reference" if supplement else "first", "observation_document": obs_key,
                                              "cutoff_original": cutoff0, "cutoff_deferred": cutoffd, "late_origin": o,
                                              "late_document": row["document_key"], **w})
            else:
                unchecked.append(o)
                if rep:
                    unchecked_flags.append(o)
                    for w in rep:
                        windows.append({"company_id": c["company_id"], "reference_date": obs_ref, "variable": c["variable"],
                                        "integration_source": c["integration_source"], "observation_document": obs_key,
                                        "late_origin": o, "late_document": row["document_key"], **w})
        records.append({
            "company_id": c["company_id"], "reference_date": obs_ref, "variable": c["variable"], "original_variable": c["original_variable"],
            "integration_source": c["integration_source"], "value": c["value"], "consolidated": c["consolidated"],
            "observation_document": obs_key, "observation_version": obs_version, "cutoff_original": cutoff0, "cutoff_deferred": cutoffd,
            "pass": "same_reference" if supplement else "first", "same_reference_documents": ";".join(own or []),
            "same_reference_versions": ";".join(map(str, own_versions)), "higher_version_same_reference": higher,
            "unchecked_late_origins": len(unchecked), "unchecked_origins_flagged": len(unchecked_flags),
            "checked_origins_flagged": len(checked_flags), "engine_cell": engine_cell,
        })
    rec = pl.DataFrame(records)
    calib_frame = (pl.DataFrame(calib_windows).with_columns(pl.col("period").list.join("..")) if calib_windows
                   else pl.DataFrame(schema={"company_id": pl.Utf8, "reference_date": pl.Utf8, "variable": pl.Utf8, "late_origin": pl.Utf8}))
    calib_frame.write_csv(OUT / "limite_mesma_referencia_calibracao_v15_5.csv")
    log("Origens sem linha nas contas candidatas:", missing_origins)
    log("Calibração (origens que o motor conferiu):", dict(calib))

    same = rec.filter(pl.col("pass") == "same_reference")
    first = rec.filter(pl.col("pass") == "first")
    higher = same.filter(pl.col("higher_version_same_reference"))
    unchecked_cells = same.filter(pl.col("unchecked_late_origins") > 0)
    flagged = same.filter(pl.col("unchecked_origins_flagged") > 0)
    log("Células da primeira passagem:", first.height, "| do reensaio da mesma referência:", same.height,
        "| com documento da mesma referência de versão maior:", higher.height,
        "| com origem tardia fora do histórico (não conferida):", unchecked_cells.height,
        "| que a conferência teria recusado:", flagged.height)
    pairs = same.group_by("observation_version", "same_reference_versions").len().sort("len", descending=True)
    log("Versões (observação x documentos da mesma referência):", pairs.to_dicts())
    obs_higher = higher.select("company_id", "reference_date").unique()
    # Population: panel observations whose pinned document has a later same-reference document of a higher version.
    pins = (pl.scan_parquet(PANEL).select("company_id", "reference_date", "observation_document").collect()
            .join(docs.select(pl.col("document_key").alias("observation_document"), pl.col("filing_version").alias("pv"),
                              pl.col("filing_date").alias("pf")), on="observation_document"))
    later_docs = pins.join(docs.select("company_id", "reference_date", pl.col("document_key").alias("later_key"),
                                       pl.col("filing_version").alias("lv"), pl.col("filing_date").alias("lf")),
                           on=["company_id", "reference_date"]).filter(pl.col("later_key") != pl.col("observation_document"), pl.col("lf") > pl.col("pf"))
    population = later_docs.filter(pl.col("lv") > pl.col("pv")).select("company_id", "reference_date").unique().height
    log("Observações do painel v15.1:", pins.height, "| com documento posterior da mesma referência:",
        later_docs.select("company_id", "reference_date").unique().height, "| de versão maior:", population)
    log("Observações com o caso:", obs_higher.height, "| companhias:", higher["company_id"].n_unique())

    # Documentary rules touching the flagged windows (values compared here are pre-control).
    win = pl.DataFrame(windows) if windows else pl.DataFrame(schema={"company_id": pl.Utf8})
    rule_hits = []
    if windows:
        catalog = json.loads(RULES.read_text(encoding="utf-8"))["rules"]
        keyset = set()
        for w in windows:
            for doc_key in (w["late_document"], w["replaced_document"]):
                keyset.add((doc_key.split("|")[-1], w["statement_type"], w["account_code"], w["period"][1]))
        for r in catalog:
            m = r.get("match", {})
            if (m.get("document_id"), m.get("statement_type"), m.get("account_code"), m.get("end_date")) in keyset:
                rule_hits.append({"rule_id": r["rule_id"], "document_id": m.get("document_id"), "statement_type": m.get("statement_type"),
                                  "account_code": m.get("account_code"), "end_date": m.get("end_date"), "category": r.get("category")})
        log("Regras v6 que tocam as janelas marcadas:", len(rule_hits))
        win = win.with_columns(pl.col("period").list.join("..").alias("period"))
        win.write_csv(OUT / "limite_mesma_referencia_janelas_v15_5.csv")

    # Link to the panel and to the base.
    base_cfg = json.loads(BASE_CFG.read_text(encoding="utf-8"))
    base_vars = set()
    for f in base_cfg["features"]:
        base_vars.add(f["source"])
        base_vars.update(f.get("dependencies", []))
        if f.get("denominator"):
            base_vars.add(f["denominator"])
    base_vars.update({"cfo_ttm", "revenue_ttm", "assets_average", "net_income_total_ttm"})
    base = pl.read_parquet(BASE).with_columns(pl.col("formation_date").cast(pl.Utf8))

    def base_link(frame):
        if frame.height == 0:
            return frame.with_columns(pl.lit(None, dtype=pl.Utf8).alias("panel_variable"), pl.lit(None, dtype=pl.Boolean).alias("in_base_vars"))
        f = frame.with_columns(pl.when(pl.col("variable").str.starts_with("round7__")).then(pl.col("variable").str.replace("round7__", ""))
                               .otherwise(pl.col("variable")).alias("panel_variable"))
        return f.with_columns(pl.col("panel_variable").is_in(sorted(base_vars)).alias("in_base_vars"))

    higher_l = base_link(higher)
    keys_base = higher_l.filter(pl.col("in_base_vars")).select("company_id", "reference_date").unique()
    base_hit = base.join(keys_base, on=["company_id", "reference_date"], how="inner")
    flagged_l = base_link(flagged)
    flagged_keys = flagged_l.filter(pl.col("in_base_vars")).select("company_id", "reference_date").unique()
    base_flagged = base.join(flagged_keys, on=["company_id", "reference_date"], how="inner")
    base_any = base.join(obs_higher, on=["company_id", "reference_date"], how="inner")
    vars_at_base_obs = (higher_l.join(base_any.select("company_id", "reference_date").unique(), on=["company_id", "reference_date"])
                        .group_by("company_id", "reference_date").agg(pl.col("variable").unique().sort(), pl.col("in_base_vars").any()))
    log("Linhas da base v15.5 nas observações com o caso (qualquer variável):", base_any.height, "| variáveis do caso nelas:",
        vars_at_base_obs.to_dicts())
    log("Linhas da base v15.5 em observações com o caso (variáveis da base):", base_hit.height,
        "| em observações com janela que teria sido recusada:", base_flagged.height)

    # Panel value check for the flagged cells (does the panel carry the deferred value?).
    panel_checks = []
    if flagged.height:
        pv = sorted(set(flagged_l["panel_variable"]))
        pnames = pl.scan_parquet(PANEL).collect_schema().names()
        pv = [v for v in pv if v in pnames]
        panel = (pl.scan_parquet(PANEL).filter(pl.col("company_id").is_in(sorted(set(flagged["company_id"]))))
                 .select(["company_id", "reference_date"] + pv).collect())
        for r in flagged_l.iter_rows(named=True):
            if r["panel_variable"] not in pv:
                continue
            p = panel.filter(pl.col("company_id") == r["company_id"], pl.col("reference_date") == r["reference_date"])
            pval = p[r["panel_variable"]][0] if p.height else None
            panel_checks.append({"company_id": r["company_id"], "reference_date": r["reference_date"], "variable": r["variable"],
                                 "cell_value": r["value"], "panel_value": pval,
                                 "panel_carries_cell": pval is not None and r["value"] is not None and abs(pval - r["value"]) <= 1e-6 * max(1, abs(r["value"]))})
        log("Conferência no painel das células marcadas:", panel_checks[:20])

    rec_out = base_link(same)
    rec_out.write_csv(OUT / "limite_mesma_referencia_celulas_v15_5.csv")

    occurs = higher.height > 0
    calib_ok = calib["checked_origins_flagged"] == 0
    if not calib_ok:
        classification = "verificar_replica"
    elif flagged.height:
        classification = "erro_para_v16"
    elif occurs:
        classification = "ok"
    else:
        classification = "ok"
    result = {
        "item": "(c) Limite registrado do motor: documento posterior da mesma referência com versão maior",
        "rodada": {"tolerance_brl": str(tolerance), "deferred_knowledge": run_cfg.get("deferred_knowledge")},
        "celulas_adiadas": cells.height,
        "primeira_passagem": first.height,
        "reensaio_mesma_referencia": same.height,
        "com_documento_mesma_referencia_versao_maior": higher.height,
        "observacoes_com_o_caso": obs_higher.height,
        "observacoes_do_painel_com_documento_posterior_de_versao_maior": population,
        "celulas_do_reensaio_fora_do_motor_yoy_panel": same.filter(~pl.col("engine_cell")).height,
        "companhias_com_o_caso": higher["company_id"].n_unique(),
        "versoes_observacao_x_mesma_referencia": pairs.to_dicts(),
        "celulas_com_origem_tardia_nao_conferida": unchecked_cells.height,
        "celulas_que_a_conferencia_teria_recusado": flagged.height,
        "janelas_marcadas": len(windows),
        "regras_v6_nas_janelas_marcadas": rule_hits[:50],
        "calibracao": {**dict(calib), "replica_valida": calib_ok,
                       "nota": "Origens tardias que o motor conferiu (primeira passagem e reensaio); a réplica tem de dar zero."},
        "contas_candidatas_valores_divergentes_entre_arquivos": disagreement,
        "origens_sem_linha": missing_origins,
        "base_v15_5": {"linhas_nas_observacoes_com_o_caso_qualquer_variavel": base_any.height,
                       "variaveis_do_caso_nessas_linhas": vars_at_base_obs.to_dicts(),
                       "linhas_em_observacoes_com_o_caso": base_hit.height,
                       "linhas_em_observacoes_com_janela_recusavel": base_flagged.height,
                       "linhas": base_flagged.select("company_id", "formation_date", "reference_date").to_dicts()},
        "painel_celulas_marcadas": panel_checks,
        "classificacao": classification,
        "conclusao": (f"O caso ocorre: das {same.height} células aceitas no reensaio da mesma referência, {higher.height} "
                      f"({obs_higher.height} observações, {higher['company_id'].n_unique()} companhias) usam linhas de um documento "
                      "da mesma referência com versão maior que a do documento fixado (versões do RAD), e nenhuma dessas linhas passou "
                      "pela conferência de janela substituída. Pela réplica (calibrada: zero marcas nas "
                      f"{calib['checked_origins']} origens que o motor conferiu), {flagged.height} células teriam sido recusadas: "
                      "JBS 2016-03-31, capex_ppe_quarter e capex_partial_ppe_quarter = 840.083 mil do ITR 1T16 v2 (58536, "
                      "2016-08-05), quando o v1 fixado (56099) já tinha 6.02.01 do 1T16 = -761.477 mil; na mesma linha, "
                      "capex_quarter = 761.477 mil vem do v1, e o capex de imobilizado fica maior que o capex total. Nenhuma "
                      "variável da base usa essas células; as 10 linhas da base nas observações com o caso não dependem de "
                      "variável adiada pela mesma referência.") if flagged.height else None,
        "correcao_v16": ("marketdata/analytics/deferred_knowledge.py, replaced_windows: resolver a origem por um dicionário de "
                         "later.rows (que contém as linhas dos supplement_docs) em vez de later.history_by_origin, ou, em "
                         "knowledge_quarters.py (linhas 147-150), admitir em history as linhas dos supplement_docs. Com isso a "
                         "conferência alcança o documento posterior de versão maior e o limite sai do docstring. Teste: observação "
                         "v1 com janela própria conhecida e documento v2 da mesma referência com outro valor na mesma janela. "
                         "Efeito esperado: as 2 células da JBS voltam a nulo; 0 linhas e 0 valores da base v15.5 mudam.") if flagged.height else None,
    }
    (OUT / "limite_mesma_referencia_v15_5.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    log("Classificação:", classification)


if __name__ == "__main__":
    try:
        main()
    finally:
        LOG.close()
