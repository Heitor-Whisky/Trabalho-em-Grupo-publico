"""Painel contábil v13: insumos e configurações das rodadas, a partir dos da v12 (nada da v12 é editado).

Executar da raiz, um passo por vez:
    python data/audits/v13_20261018/preparar_v13.py anexos   # regras, controles, política e configurações da v13
    python data/audits/v13_20261018/preparar_v13.py piloto   # configurações do piloto (A0, A e B) nas companhias afetadas

Origem: a investigação das pendências contábeis da v12.3 (data/audits/contabilidade_v13_20261018 e os diagnósticos de 18/10, cada
valor reconstruído conferido por simulação do motor). Os valores da auditoria são candidatos: cada correção abaixo tem evidência
documental com data de disponibilidade, e o piloto confere o resultado antes da rodada completa.

Passo "anexos" (correções necessárias):
- metadados v5 (documentary_metadata_v5.json) = v4 + regras de data:
  - Camil, DFP 147180 (2025-02-28): as linhas comparativas (PENÚLTIMO) com DT_FIM_EXERC 2024-02-28 passam a 2024-02-29, o encerramento
    declarado no anexo do DFP 136924 (o mesmo exercício; as 52 regras da v12 já corrigiram as linhas correntes desse DFP). Sem a regra,
    o crescimento de 06/2025 não acha o ano anterior (same_document_window_not_published);
  - Jalles Machado, DFP 106100 (2021-03-31) e DFP 117098 (2022-03-31): as janelas de fluxo que começam no dia do encerramento anterior
    (2019-03-31 e 2020-03-31) passam ao dia seguinte (04-01), como no DFP 98983 e em todos os DFPs seguintes (exercício de abril a março);
- regras de controle v5 (documentary_control_rules_v5.json) = v4 + correções de valor:
  - BrasilAgro, ITR 115809 v2 (2022-03-31), consolidado, janela 2021-07-01 a 2022-03-31: o IR/CS (3.08) veio com o sinal trocado
    (+126.403 mil); corrigidos 3.08 = -126.403 mil e 3.09 = 3.11 = 488.989 mil, como a própria companhia republicou no comparativo do
    ITR 126049 (2023-03-31, recebido em 2023-05-09: data da evidência; o individual do mesmo ITR já dava 488.989 mil); as linhas de
    atribuição da mesma janela (3.11.01 = 0 e 3.11.02 = todo o lucro, marcador trocado) ficam restritas por regra, como estavam;
  - PetroRecôncavo, ITRs 109704 (2021-09-30) e 119487 (2022-06-30): 3.09 informado como zero (marcador) com 3.11 = 3.07 + 3.08 e
    3.10 = 0 no mesmo documento; corrigido 3.09 = 3.07 + 3.08 (evidência do próprio documento, data de recebimento);
- controles v9 (account_controls_reviewed_v8 com linhas substituídas): os documentos dessas regras e os documentos com linhas
  restringidas pela equação do balanço (ativo = passivo circulante + não circulante + PL) recalculados pelo código vigente com o
  catálogo v5 (o v8 congelou o resultado de um código anterior, que não aceitava ativo total = passivo total com subtotais divergentes;
  Fleury 121315, Vittia 121790, Profarma, Engie e outros). Cada linha substituída é classificada pela causa; "outra" faz o passo falhar;
- política de comparabilidade B v13 (policy_B_v13.json): a B v12 com operand_revision_action = waive_if_operands_postdate_revision
  (decisão do pesquisador em 18/10/2026): um operando de período reapresentado deixa de bloquear o TTM quando todos os operandos usados
  são posteriores à reapresentação (Engie e Santos Brasil 12/2023 e outras células do painel);
- configurações das etapas com method_invariant_cash_flow_totals (totais do DFC 6.01, 6.02, 6.03 e 6.05 comparáveis entre os métodos
  direto e indireto: Allpark e Auren publicam o DFP por um método e os ITRs pelo outro), salvo nos escopos de companhia em que alguma
  janela foi publicada pelos dois métodos com totais diferentes em mais de 0,5% (dfc_metodos_divergentes.csv; o piloto mostrou que,
  sem essa exclusão, a Oi passava a somar trimestres do método direto com o anual do indireto), e as configurações das rodadas PIT,
  reapresentada e ICPC 09 com saída em C:/motor_execucoes/v13_20261018.
Recibo: anexos_v13.json; tabela das linhas de controle substituídas: controles_v9_substituidos.csv.
"""
import importlib.util
import json
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
V12 = ROOT / "data/audits/v12_20261016"
_spec = importlib.util.spec_from_file_location("preparar_v12", V12 / "preparar_v12.py")
P12 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P12)
P = P12.P  # preparar_v11
CONFIGS = OUT / "configs"
EXEC = Path("C:/motor_execucoes/v13_20261018")
PILOT_EXEC = Path("C:/motor_execucoes/v13_piloto")
METADATA_V4 = V12 / "e07/documentary_metadata_v4.json"
CATALOG_V4 = V12 / "escala/documentary_control_rules_v4.json"
CONTROLS_V8 = V12 / "account_controls_reviewed_v8.parquet"
METADATA_V5 = OUT / "documentary_metadata_v5.json"
CATALOG_V5 = OUT / "documentary_control_rules_v5.json"
CONTROLS_V9 = OUT / "account_controls_reviewed_v9.parquet"
POLICY_V13 = OUT / "policy_B_v13.json"
ACCOUNTS = {s: V12 / f"{s}_candidate_accounts_v12.parquet" for s in ("basic", "legacy", "current")}
RAW_DIRS = [ROOT / "data/research/round3/raw", ROOT / "data/raw/cvm/itr", ROOT / "data/raw/cvm/dfp", ROOT / "data/research/round12/raw",
            ROOT / "data/research/round13/raw"]
REVIEWED = "2026-10-18"
CAMIL, JALLES, BRASILAGRO, PETRO = "BR_CVM_024228", "BR_CVM_025496", "BR_CVM_020036", "BR_CVM_025780"
POLICY_KEYS = {"operand_revision_action": "waive_if_operands_postdate_revision",
               "operand_revision_authorization": "Decisão do pesquisador em 2026-10-18 (revisão v13): um operando de período reapresentado não bloqueia o TTM quando todos os operandos usados são posteriores à reapresentação; afeta a política inteira."}
DFC_TOTALS = ["6.01", "6.02", "6.03", "6.05"]
DFC_TOLERANCE = 0.005  # the relative route tolerance of policy B (0,5% of the larger value)


def dfc_exclusions():
    """Company scopes where some window of a cash-flow total is published under both methods (DFC_MI and DFC_MD, in different
    documents) with totals differing by more than 0.5% of the larger: the methods are not shown to be equivalent there, so the
    invariance does not apply (method_invariance_for). Evidence table: dfc_metodos_divergentes.csv."""
    cols = ["canonical_id", "company_id", "document_key", "filing_date", "statement_type", "account_code", "consolidated", "start_date", "end_date", "analytic_value"]
    q = pl.concat([pl.scan_parquet(p).filter(pl.col("statement_type").is_in(["DFC_MI", "DFC_MD"]) & pl.col("account_code").is_in(DFC_TOTALS)
                                            & pl.col("equity_column").is_null()).select(cols).collect() for p in ACCOUNTS.values()]).unique("canonical_id")
    k = ["company_id", "consolidated", "account_code", "start_date", "end_date"]
    j = q.filter(pl.col("statement_type") == "DFC_MI").join(q.filter(pl.col("statement_type") == "DFC_MD"), on=k, suffix="_md")
    j = j.with_columns((pl.col("analytic_value") - pl.col("analytic_value_md")).abs().cast(pl.Float64).alias("diferenca"),
                       pl.max_horizontal(pl.col("analytic_value").abs(), pl.col("analytic_value_md").abs()).cast(pl.Float64).alias("maior"))
    j = j.with_columns((pl.col("diferenca") > DFC_TOLERANCE * pl.col("maior")).alias("diverge")).sort(k)
    j.select(k + ["document_key", "filing_date", "analytic_value", "document_key_md", "filing_date_md", "analytic_value_md", "diferenca", "diverge"]
             ).write_csv(OUT / "dfc_metodos_divergentes.csv")
    bad = j.filter(pl.col("diverge")).select("company_id", "consolidated").unique().sort("company_id", "consolidated")
    return {"exclude": bad.to_dicts(),
            "rule": "Totais do DFC comparáveis entre os métodos direto e indireto, salvo nos escopos de companhia com alguma janela publicada pelos dois métodos com totais diferentes em mais de 0,5% do maior (dfc_metodos_divergentes.csv)",
            "pairs": j.height, "divergent_pairs": int(j["diverge"].sum())}


log = P.log


def candidate_rows(company_id, document_ids):
    """Rows of the documents in the three candidate-account files of the v12 (one row per canonical_id)."""
    frames = [pl.scan_parquet(p).filter((pl.col("company_id") == company_id) & pl.col("document_id").cast(pl.String).is_in(document_ids)).collect()
              for p in ACCOUNTS.values()]
    return pl.concat(frames, how="diagonal_relaxed").unique("canonical_id", keep="first").sort("canonical_id")


def raw_source(row):
    """The local CVM zip of a row (same name and sha256 as the row's source)."""
    for folder in RAW_DIRS:
        path = folder / row["source_file"]
        if path.exists() and P.compute_file_sha256(path) == row["source_sha256"]:
            return path
    raise ValueError(f"arquivo de origem não encontrado: {row['source_file']} {row['source_sha256']}")


def zip_uri(name):
    kind = name.split("_")[0].upper()
    return f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/{kind}/DADOS/{name}"


def metadata_match(r):
    return {k: r[k] for k in ("canonical_id", "company_id", "document_key", "filing_version", "statement_type", "account_code", "consolidated",
                              "currency", "scale", "exercise_order", "start_date", "end_date")}


def metadata_rules():
    v4 = json.loads(METADATA_V4.read_text("utf8"))
    known = {r["match"]["canonical_id"] for r in v4["rules"]}
    rules = []
    # Camil: comparative window of the DFP 147180, end 2024-02-28 -> 2024-02-29 (the 136924 annex, same fiscal year)
    annex = next(r["source"] for r in v4["rules"] if r["rule_id"].startswith("e07-period-136924-"))
    camil = candidate_rows(CAMIL, ["147180"]).filter((pl.col("exercise_order") == "PENÚLTIMO") & (pl.col("end_date") == "2024-02-28"))
    if camil.height == 0 or camil["filing_date"].unique().to_list() != ["2025-05-08"]:
        raise ValueError("Camil 147180: linhas comparativas ausentes ou data de recebimento inesperada")
    for r in camil.iter_rows(named=True):
        rules.append({
            "rule_id": f"v13-period-147180-{r['canonical_id'][:20]}", "match": metadata_match(r), "changes": {"end_date": "2024-02-29"},
            "status": "approved",
            "reason": "Janela comparativa do DFP 147180 (exercício encerrado em 29/02/2024): DT_FIM_EXERC do formulário (2024-02-28) diverge do encerramento declarado no anexo do DFP 136924 do mesmo exercício (ano bissexto), já corrigido nas linhas correntes desse DFP. Valor, conta e escopo inalterados.",
            "source": annex | {"locator": annex["locator"] + "; aplicado às linhas comparativas (PENÚLTIMO) do DFP 147180, recebido em 2025-05-08, que repetem o exercício encerrado em 29/02/2024"},
            "evidence_available_date": "2024-05-09", "reviewed_at": REVIEWED})
    # Jalles: flow windows starting on the previous fiscal end (2019-03-31, 2020-03-31) -> next day
    jalles = candidate_rows(JALLES, ["106100", "117098"]).filter(pl.col("start_date").is_in(["2019-03-31", "2020-03-31"]))
    prior = candidate_rows(JALLES, ["98983"]).filter(pl.col("start_date").is_not_null()).select("start_date", "end_date", "exercise_order").unique().sort("end_date")
    if prior.rows() != [("2018-04-01", "2019-03-31", "PENÚLTIMO"), ("2019-04-01", "2020-03-31", "ÚLTIMO")] or jalles.height != 99:
        raise ValueError(f"Jalles: janelas inesperadas ({prior.rows()}, {jalles.height} linhas)")
    for r in jalles.iter_rows(named=True):
        new_start = (date.fromisoformat(r["start_date"]) + timedelta(days=1)).isoformat()
        src = raw_source(r)
        rules.append({
            "rule_id": f"v13-start-{r['document_id']}-{r['canonical_id'][:20]}", "match": metadata_match(r), "changes": {"start_date": new_start},
            "status": "approved",
            "reason": f"DT_INI_EXERC da janela de fluxo ({r['start_date']}) é o dia do encerramento do exercício anterior; o exercício da Jalles vai de 1º de abril a 31 de março (DFP 98983: 2019-04-01 a 2020-03-31; DFPs de 2022 em diante: início em 04-01). Corrigido para {new_start}, doze meses. Valor, conta e escopo inalterados.",
            "source": {"uri": zip_uri(r["source_file"]), "local_file": str(src.relative_to(ROOT)), "sha256": r["source_sha256"],
                       "locator": json.dumps({"evidence": "E1_exercicio_de_doze_meses_iniciado_no_dia_seguinte_ao_encerramento_anterior",
                                              "csv": r["source_csv"], "row": r["source_row"], "document": r["document_key"],
                                              "prior_dfp": "BR_CVM_025496|DFP|2020-03-31|1|98983 (recebido 2021-01-14): ÚLTIMO 2019-04-01..2020-03-31, PENÚLTIMO 2018-04-01..2019-03-31"},
                                             ensure_ascii=False),
                       "availability_basis": "Recebimento CVM do próprio documento (o DFP anterior com a mesma convenção foi recebido antes)"},
            "evidence_available_date": r["filing_date"], "reviewed_at": REVIEWED})
    if {r["match"]["canonical_id"] for r in rules} & known:
        raise ValueError("regra nova sobre linha que já tem regra de metadados")
    catalog = v4 | {"version": v4["version"] + "+v13-20261018", "rules": v4["rules"] + rules, "v13_base_catalog": str(METADATA_V4.relative_to(ROOT)),
                    "v13_base_catalog_sha256": P.compute_file_sha256(METADATA_V4), "v13_rules": len(rules)}
    METADATA_V5.write_text(json.dumps(catalog, ensure_ascii=False, indent=1), encoding="utf8")
    from marketdata.services.documentary_metadata import DocumentaryMetadata
    DocumentaryMetadata(METADATA_V5)
    return {"camil_147180": camil.height, "jalles": dict(jalles.group_by("document_id").len().sort("document_id").iter_rows()), "regras": len(rules)}


def control_match(r):
    return {"company_id": r["company_id"], "document_id": str(r["document_id"]), "filing_version": r["filing_version"], "statement_type": r["statement_type"],
            "account_code": r["account_code"], "consolidated": r["consolidated"], "start_date": r["start_date"], "end_date": r["end_date"],
            "currency": r["currency"], "scale": r["scale"], "equity_column": r["equity_column"], "exercise_order": r["exercise_order"]}


def control_rule(r, value, rid, reason, location, evidence_date, source_row, category):
    src = raw_source(source_row)
    return {"rule_id": rid, "match": control_match(r), "review_status": "approved", "reason": reason, "source_url": zip_uri(source_row["source_file"]),
            "source_path": str(src.relative_to(ROOT)), "source_sha256": source_row["source_sha256"], "source_location": location,
            "review_date": REVIEWED, "evidence_available_date": evidence_date, "availability_basis": "Recebimento CVM do documento com a evidência",
            "category": category, "expected_normalized_value": str(r["analytic_value"]), "action": "correct", "corrected_value": str(value)}


def dre_windows(company_id, document_id, consolidated=None):
    g = candidate_rows(company_id, [document_id]).filter((pl.col("statement_type") == "DRE") & pl.col("equity_column").is_null())
    if consolidated is not None:
        g = g.filter(pl.col("consolidated") == consolidated)
    out = {}
    for r in g.iter_rows(named=True):
        out.setdefault((r["consolidated"], r["exercise_order"], r["start_date"], r["end_date"]), {})[r["account_code"]] = r
    return out


def control_rules():
    v4 = json.loads(CATALOG_V4.read_text("utf8"))
    rules = []
    # BrasilAgro: sign of the income tax in the consolidated 9M window of the ITR 115809, republished in the ITR 126049
    W = (True, "PENÚLTIMO", "2021-07-01", "2022-03-31")
    bad = dre_windows(BRASILAGRO, "115809")[(True, "ÚLTIMO", "2021-07-01", "2022-03-31")]
    good = dre_windows(BRASILAGRO, "126049")[W]
    ind = dre_windows(BRASILAGRO, "115809")[(False, "ÚLTIMO", "2021-07-01", "2022-03-31")]
    expected = {"3.08": Decimal("-126403000"), "3.09": Decimal("488989000"), "3.11": Decimal("488989000")}
    if (bad["3.08"]["analytic_value"] != 126403000 or bad["3.07"]["analytic_value"] + expected["3.08"] != expected["3.09"]
            or any(good[c]["analytic_value"] != v for c, v in expected.items()) or ind["3.11"]["analytic_value"] != expected["3.11"]
            or good["3.07"]["analytic_value"] != bad["3.07"]["analytic_value"]):
        raise ValueError("BrasilAgro: valores diferentes dos esperados")
    for code, value in expected.items():
        rules.append(control_rule(
            bad[code], value, f"V13-BRASILAGRO-115809-{code}",
            "Sinal do IR/CS trocado no consolidado do ITR 115809 (janela 2021-07-01 a 2022-03-31): 3.08 = +126.403 mil levava 3.09 e 3.11 a 741.795 mil. A companhia republicou a janela no comparativo do ITR 126049 (2023-03-31) com 3.08 = -126.403 mil e 3.09 = 3.11 = 488.989 mil (= 3.07 615.392 - 126.403); o lucro individual do próprio ITR 115809 é 488.989 mil. Valor corrigido pelo comparativo republicado.",
            f"itr_cia_aberta_DRE_con_2023.csv, ITR BR_CVM_020036|ITR|2023-03-31|1|126049, coluna PENÚLTIMO 2021-07-01..2022-03-31, conta {code} = {good[code]['analytic_value']:.0f} (linha {good[code]['source_row']})",
            "2023-05-09", good[code], "source_value_inconsistency"))
    # BrasilAgro, same window: the attribution lines are a placeholder swap (owners 3.11.01 = 0 and non-controlling 3.11.02 = the whole
    # profit, with no material non-controlling interest; the parent's own profit in the same ITR is 488,989 thousand). With 3.11
    # corrected they would pass the attribution equation; they stay restricted, as in the v8 controls.
    att = [r for r in P12.released([BRASILAGRO]) for r in r.filter((pl.col("document_id").cast(pl.String) == "115809") & pl.col("consolidated")
           & pl.col("account_code").is_in(["3.11.01", "3.11.02"]) & (pl.col("start_date") == "2021-07-01") & (pl.col("end_date") == "2022-03-31")
           & pl.col("equity_column").is_null()).iter_rows(named=True)]
    att = {r["account_code"]: r for r in att}
    if sorted(att) != ["3.11.01", "3.11.02"] or att["3.11.01"]["analytic_value"] != 0 or att["3.11.02"]["analytic_value"] != expected["3.11"]:
        raise ValueError("BrasilAgro: linhas de atribuição diferentes das esperadas")
    for code, r in sorted(att.items()):
        rule = control_rule(
            r, 0, f"V13-BRASILAGRO-115809-{code}-restrita",
            "Atribuição do lucro do consolidado do ITR 115809 com marcador trocado: controladores (3.11.01) = 0 e não controladores (3.11.02) = todo o lucro, sem participação de não controladores relevante (o lucro individual do mesmo ITR é 488.989 mil). Com o 3.11 corrigido, as duas linhas passariam na equação de atribuição; ficam restritas, como nos controles v8.",
            f"{r['source_csv']}, {bad['3.11']['document_key']}, janela 2021-07-01..2022-03-31: 3.11.01 = 0, 3.11.02 = {att['3.11.02']['analytic_value']:.0f}; individual 3.11 = {ind['3.11']['analytic_value']:.0f}",
            "2023-05-09", r, "source_value_inconsistency")
        rule.pop("corrected_value")
        rules.append(rule | {"action": "restrict"})
    # PetroRecôncavo: 3.09 reported as zero while 3.11 = 3.07 + 3.08 and 3.10 = 0 in the same document
    petro = {}
    for doc in ("109704", "119487"):
        for key, w in dre_windows(PETRO, doc).items():
            if not {"3.07", "3.08", "3.09", "3.10", "3.11"} <= w.keys():
                continue
            v = {c: w[c]["analytic_value"] for c in ("3.07", "3.08", "3.09", "3.10", "3.11")}
            if v["3.09"] == 0 and v["3.10"] == 0 and v["3.11"] != 0 and v["3.07"] + v["3.08"] == v["3.11"]:
                r = w["3.09"]
                petro.setdefault(doc, []).append(key)
                rules.append(control_rule(
                    r, v["3.07"] + v["3.08"], f"V13-PETRO-{doc}-{'con' if key[0] else 'ind'}-{key[2]}-{key[3]}",
                    "Resultado das operações continuadas (3.09) informado como zero (marcador) no mesmo documento em que o lucro do período (3.11) é igual ao resultado antes dos tributos (3.07) mais o IR/CS (3.08), sem operações descontinuadas (3.10 = 0). Corrigido 3.09 = 3.07 + 3.08 pela identidade do próprio documento.",
                    f"{r['source_csv']}, {r['document_key']}, janela {key[2]}..{key[3]} ({key[1]}): 3.07 = {v['3.07']:.0f}, 3.08 = {v['3.08']:.0f}, 3.10 = 0, 3.11 = {v['3.11']:.0f}, 3.09 = 0 (linha {r['source_row']})",
                    r["filing_date"], r, "source_placeholder_zero"))
    if sorted(petro) != ["109704", "119487"]:
        raise ValueError(f"PetroRecôncavo: janelas inesperadas {petro}")
    ids = {r["rule_id"] for r in v4["rules"]}
    keys = {json.dumps(r["match"], sort_keys=True) for r in v4["rules"]}
    if any(r["rule_id"] in ids or json.dumps(r["match"], sort_keys=True) in keys for r in rules):
        raise ValueError("regra de controle nova repete identidade ou seletor do v4")
    catalog = v4 | {"version": v4["version"] + "+v13-20261018", "rules": v4["rules"] + rules, "v13_base_catalog": str(CATALOG_V4.relative_to(ROOT)),
                    "v13_base_catalog_sha256": P.compute_file_sha256(CATALOG_V4), "v13_rules": len(rules)}
    CATALOG_V5.write_text(json.dumps(catalog, ensure_ascii=False, indent=1), encoding="utf8")
    from marketdata.services.accounting_controls import AccountingControls
    AccountingControls(catalog)
    return catalog, rules, {"brasilagro": 3, "brasilagro_restritas": 2, "petro_janelas": {d: len(k) for d, k in petro.items()}, "regras": len(rules)}


def controls_v9(catalog, new_rules, basic_cfg, run):
    """v8 with the rows of the target documents recalculated by the current code and catalog v5 (only rows whose state changes)."""
    from marketdata.services.accounting_controls import AccountingControls, EQUATIONS
    old = pl.read_parquet(CONTROLS_V8)
    balance = old.filter(pl.col("treatment_timeline").str.contains("balance_assets_liabilities_equity"))
    rule_docs = {(r["match"]["company_id"], r["match"]["document_id"]) for r in new_rules}
    companies = sorted(set(balance["company_id"]) | {c for c, _ in rule_docs})
    frames = P12.released(companies)
    balance_ids = balance["canonical_id"].implode()
    docs = set(rule_docs)
    for f in frames:
        docs |= {(c, str(d)) for c, d in f.filter(pl.col("canonical_id").is_in(balance_ids)).select("company_id", "document_id").unique().iter_rows()}
    if balance.filter(~pl.col("company_id").is_in(companies)).height:
        raise ValueError("linha de balanço fora das companhias")
    codes = sorted({c for terms in EQUATIONS.values() for _, c, _ in terms} | {"1.01", "1.02", "1.01.01", "1.01.02", "2.03.09"})
    scale = {(k.split("|")[0], k.split("|")[-1]) for k in P12.SCALE_DOCS}
    policy = {"precision_evidence": basic_cfg.get("precision_evidence", {}),
              "comparison_allowance": json.loads(Path(run["comparability_policy"]).read_text(encoding="utf8"))["comparison_allowance"],
              "owners_total_without_nci": P12.OWNERS_RULE}
    doc_frame = pl.DataFrame(sorted(docs), schema=["company_id", "document_id"], orient="row")
    parts, groups = [], []
    group = ["company_id", "document_id", "filing_version", "consolidated", "start_date", "end_date", "exercise_order"]
    for f in frames:
        part = f.with_columns(pl.col("document_id").cast(pl.String).alias("_doc")).join(doc_frame.rename({"document_id": "_doc"}), on=["company_id", "_doc"], how="semi")
        if not part.height:
            continue
        in_scale = pl.struct(["company_id", "_doc"]).map_elements(lambda s: (s["company_id"], s["_doc"]) in scale, return_dtype=pl.Boolean)
        part = part.filter(pl.col("account_code").is_in(codes) | in_scale).drop("_doc")
        groups.append(part.select(["canonical_id"] + group))
        parts.append(AccountingControls(catalog, policy).transform(part)["accounts"])
    new = pl.concat(parts, how="diagonal_relaxed").select(old.columns).unique("canonical_id", keep="first")
    j = new.join(old, on="canonical_id", how="left", suffix="_v8")
    # v8 keeps no row for an account without treatment (the engine then reads the raw value): a recalculated row absent from v8
    # enters only when its treatment is not the raw value at every cutoff
    def trivial(t, raw, status):
        return all(s.get("quality_status") == status and not s.get("control_restrictions") and not s.get("applied_rule_ids") and not s.get("control_warnings")
                   and (Decimal(s["analytic_value"]) == raw if raw is not None and s.get("analytic_value") is not None else s.get("analytic_value") is None and raw is None)
                   for s in json.loads(t))
    absent = j.filter(pl.col("company_id_v8").is_null())
    keep_absent = [not trivial(t, raw, st) for t, raw, st in zip(absent["treatment_timeline"], absent["raw_analytic_value"], absent["raw_quality_status"])]
    added = absent.filter(pl.Series(keep_absent, dtype=pl.Boolean))
    present = j.filter(pl.col("company_id_v8").is_not_null())
    changed = pl.concat([present.filter(pl.Series([not P12.same_states(t, t8) for t, t8 in zip(present["treatment_timeline"], present["treatment_timeline_v8"])])
                                        | pl.col("raw_analytic_value").ne_missing(pl.col("raw_analytic_value_v8"))),
                         added.with_columns(pl.col("treatment_timeline_v8").fill_null("[]"))])
    rule_ids = {r["rule_id"] for r in new_rules}
    meta = pl.concat(groups).unique("canonical_id").with_columns(pl.concat_str([pl.col(c).cast(pl.String).fill_null("") for c in group], separator="|").alias("_g"))
    of = dict(zip(meta["canonical_id"], meta["_g"]))

    def kind(t, t8):
        if any(rid in t for rid in rule_ids):
            return "regra_v13"
        if "balance_assets_liabilities_equity" in t8 and "balance_assets_liabilities_equity" not in t:
            return "balanco_codigo_vigente"
        return "outra"
    kinds = [kind(t, t8) for t, t8 in zip(changed["treatment_timeline"], changed["treatment_timeline_v8"])]
    caused = {}
    for c, k in zip(changed["canonical_id"], kinds):
        if k != "outra":
            caused.setdefault(of.get(c), set()).add(k)
    kinds = [("consequencia:" + "+".join(sorted(caused[of[c]])) if k == "outra" and of.get(c) in caused else k) for c, k in zip(changed["canonical_id"], kinds)]

    # a row whose states differ from v8 only in a control warning (same value, status and restrictions at every cutoff), outside the
    # groups above, keeps the v8 row: the warning comes from a code revision unrelated to this version
    def warning_only(t, t8):
        strip = lambda x: json.dumps([{k: v for k, v in s.items() if k != "control_warnings"} for s in json.loads(x)], sort_keys=True)
        return P12.same_states(strip(t), strip(t8))
    kinds = [("mantido_v8_so_aviso" if k == "outra" and warning_only(t, t8) else k)
             for k, t, t8 in zip(kinds, changed["treatment_timeline"], changed["treatment_timeline_v8"])]
    last = lambda t: (json.loads(t) or [{"quality_status": "sem_controle_v8"}])[-1]
    table = changed.select("canonical_id", "company_id").with_columns(
        pl.Series("causa", kinds),
        pl.Series("antes", [f"{last(t)['quality_status']}/{'|'.join(last(t).get('control_restrictions') or [])}" for t in changed["treatment_timeline_v8"]]),
        pl.Series("depois", [f"{last(t)['quality_status']}/{'|'.join(last(t).get('control_restrictions') or [])}/{'|'.join(last(t).get('control_warnings') or [])}" for t in changed["treatment_timeline"]]),
        pl.Series("valor_antes", [last(t).get("analytic_value") for t in changed["treatment_timeline_v8"]], dtype=pl.String),
        pl.Series("valor_depois", [last(t).get("analytic_value") for t in changed["treatment_timeline"]], dtype=pl.String),
        pl.Series("grupo", [of.get(c) for c in changed["canonical_id"]]))
    table.sort("company_id", "grupo", "canonical_id").write_csv(OUT / "controles_v9_substituidos.csv")
    if "outra" in kinds:
        raise ValueError(f"controles v9: {kinds.count('outra')} linhas alteradas sem causa (controles_v9_substituidos.csv)")
    replaced = changed.filter(pl.Series([k != "mantido_v8_so_aviso" for k in kinds], dtype=pl.Boolean)).select(old.columns)
    controls = pl.concat([old.filter(~pl.col("canonical_id").is_in(replaced["canonical_id"].implode())), replaced]).sort("canonical_id")
    if controls.height != old.height + added.height or controls["canonical_id"].is_duplicated().any():
        raise ValueError("controles v9: linhas a mais, a menos ou repetidas")
    P.atomic_write_parquet(CONTROLS_V9, controls)
    applied = {rid for t in replaced["treatment_timeline"] for rid in rule_ids if rid in t}
    if applied != rule_ids:
        raise ValueError(f"regras v13 sem aplicação: {sorted(rule_ids - applied)}")
    return {"documentos_recalculados": len(docs), "companhias": len(companies), "linhas_recalculadas": new.height, "linhas_substituidas": replaced.height - added.height, "linhas_novas_com_tratamento": added.height,
            "por_causa": dict(sorted({k: kinds.count(k) for k in set(kinds)}.items())),
            "por_companhia": dict(table.group_by("company_id").len().sort("company_id").iter_rows()), "sha256": P.compute_file_sha256(CONTROLS_V9)}


def anexos():
    flat, rewrite = P12._helpers()
    run_pit = json.loads((V12 / "configs/run_pit_v12.json").read_text(encoding="utf8"))
    receipt = {"metadados": metadata_rules()}
    catalog, new_rules, receipt["regras_de_controle"] = control_rules()
    basic_cfg = json.loads(Path(run_pit["stages"][0]["config"]).read_text(encoding="utf8"))
    if Path(basic_cfg["account_controls"]).resolve() != CONTROLS_V8.resolve():
        raise ValueError("a etapa básica da v12 não lê os controles v8")
    receipt["controles"] = controls_v9(catalog, new_rules, basic_cfg, run_pit)
    log(json.dumps(receipt, ensure_ascii=False))
    policy = json.loads(Path(run_pit["comparability_policy"]).read_text(encoding="utf8"))
    policy_v13 = policy | POLICY_KEYS | {"version": policy["version"] + "+v13-20261018"}
    POLICY_V13.write_text(json.dumps(policy_v13, ensure_ascii=False, indent=2), encoding="utf8")
    from marketdata.analytics.comparability_policy import ComparabilityPolicy
    ComparabilityPolicy(policy_v13)
    stage_keys = {"method_invariant_cash_flow_totals": dfc_exclusions()}
    receipt["dfc_excluidos"] = stage_keys["method_invariant_cash_flow_totals"]["exclude"]
    replacements = {str(CONTROLS_V8): str(CONTROLS_V9), str(METADATA_V4): str(METADATA_V5)}
    stage_configs = {}
    for path in [Path(s["config"]) for s in run_pit["stages"]] + [V12 / "individual_config_icpc09_v12.json"]:
        cfg = json.loads(path.read_text(encoding="utf8"))
        new = rewrite(cfg, replacements) | stage_keys
        changed = {k for k, v in flat(new).items() if flat(cfg).get(k) != v}
        if {k.split(".")[0] for k in changed} != {"account_controls", "documentary_metadata_catalog", "method_invariant_cash_flow_totals"}:
            raise ValueError(f"{path.name}: chaves alteradas diferentes das previstas: {changed}")
        target = OUT / path.name.replace("_v12.json", "_v13.json")
        target.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf8")
        stage_configs[str(path)] = str(target)
    replacements |= stage_configs | {run_pit["comparability_policy"]: str(POLICY_V13)}
    CONFIGS.mkdir(exist_ok=True)
    for run in ["pit", "restated", "icpc09"]:
        base = json.loads((V12 / f"configs/run_{run}_v12.json").read_text(encoding="utf8"))
        cfg = rewrite(base, replacements) | {"output": str(EXEC / run / "regeneracao")}
        changed = {k for k, v in flat(cfg).items() if flat(base).get(k) != v}
        allowed = {"output", "comparability_policy"} | {k for k in changed if k.startswith("stages[") and k.endswith(".config")}
        if not changed <= allowed or "comparability_policy" not in changed:
            raise ValueError(f"run_{run}_v13: chaves inesperadas {changed - allowed}")
        (CONFIGS / f"run_{run}_v13.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
        if run != "icpc09":
            reint = json.loads((V12 / f"configs/reintegrar_{run}_v12.json").read_text(encoding="utf8"))
            reint.update(source_partitions=str(EXEC / run / "regeneracao/integration_partitions"), output=str(EXEC / run / "reintegrado"))
            (CONFIGS / f"reintegrar_{run}_v13.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")
            gaps = json.loads((V12 / f"configs/lacunas_{run}_v12.json").read_text(encoding="utf8"))
            gaps.update(partitions=str(EXEC / run / "reintegrado/partitions"))
            (CONFIGS / f"lacunas_{run}_v13.json").write_text(json.dumps(gaps, ensure_ascii=False, indent=2), encoding="utf8")
    receipt.update(configuracoes={Path(k).name: Path(v).name for k, v in replacements.items()},
                   insumos={str(p.relative_to(ROOT)): P.compute_file_sha256(p) for p in (METADATA_V5, CATALOG_V5, CONTROLS_V9, POLICY_V13)},
                   chaves_das_etapas=stage_keys, politica=POLICY_KEYS)
    (OUT / "anexos_v13.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    log(json.dumps({k: v for k, v in receipt.items() if k not in ("configuracoes",)}, ensure_ascii=False, default=str))


# Piloto: as companhias de cada correção, as do DFC por método direto (diagnóstico do FCO), as de linhas de balanço recalculadas e o GATE.
FCO = ["BR_CVM_002062", "BR_CVM_004057", "BR_CVM_004693", "BR_CVM_004863", "BR_CVM_011312", "BR_CVM_013366", "BR_CVM_013773", "BR_CVM_014451",
       "BR_CVM_015253", "BR_CVM_018678", "BR_CVM_021342", "BR_CVM_021393", "BR_CVM_022330", "BR_CVM_022349", "BR_CVM_023310", "BR_CVM_024805",
       "BR_CVM_024953", "BR_CVM_025232", "BR_CVM_025640", "BR_CVM_025704", "BR_CVM_025747", "BR_CVM_026620", "BR_CVM_027570", "BR_CVM_027626",
       "BR_CVM_027650", "BR_CVM_027707", "BR_CVM_027740"]
WAIVER = ["BR_CVM_017329", "BR_CVM_017892"]  # Engie, Santos Brasil
OTHERS = [CAMIL, JALLES, BRASILAGRO, PETRO, "BR_CVM_022799"]  # + Sinqia (sem mudança esperada)


def piloto():
    """A0: código de antes (cópia do HEAD em C:/motor_execucoes/v13_codigo_base) e insumos da v12; A: código novo com os insumos da
    v12 (deve ser idêntico a A0); B: insumos e chaves da v13."""
    controls = pl.read_parquet(CONTROLS_V9)
    changed = pl.read_csv(OUT / "controles_v9_substituidos.csv", infer_schema_length=0)["company_id"].unique().to_list()
    pilot = sorted(set(P.GATE) | set(FCO) | set(WAIVER) | set(OTHERS) | set(changed))
    sel = pl.read_parquet(json.loads((V12 / "configs/run_pit_v12.json").read_text("utf8"))["selection"])
    selection = sel.filter(pl.col("company_id").is_in(pilot)).sort("company_id")
    if selection.height != len(pilot):
        raise ValueError(f"companhia do piloto fora da seleção: {sorted(set(pilot) - set(selection['company_id']))}")
    PILOT_EXEC.mkdir(parents=True, exist_ok=True)
    pilot_path = OUT / "piloto_empresas.parquet"
    selection.write_parquet(pilot_path)
    for run in ["pit", "restated"]:
        old = json.loads((V12 / f"configs/run_{run}_v12.json").read_text(encoding="utf8"))
        new = json.loads((CONFIGS / f"run_{run}_v13.json").read_text(encoding="utf8"))
        for label, cfg in (("A0", old), ("A", old), ("B", new)):
            out = dict(cfg, selection=str(pilot_path), output=str(PILOT_EXEC / f"{run}_{label}" / "regeneracao"))
            (CONFIGS / f"run_{run}_piloto_{label}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    del controls
    log(json.dumps({"piloto": pilot, "companhias": len(pilot)}, ensure_ascii=False))


if __name__ == "__main__":
    {"anexos": anexos, "piloto": piloto}[sys.argv[1]]()
