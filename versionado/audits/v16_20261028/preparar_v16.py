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
PILOT_EXEC = Path("C:/motor_execucoes/v16_piloto_zerados")  # the first pilot (GATE + Rumo, without the fixes) stays in v16_piloto
CONFIGS = OUT / "configs"
ARCHIVES = [("dfp", 2013), ("dfp", 2014), ("dfp", 2015), ("itr", 2014), ("itr", 2015), ("itr", 2016)]
CONTROLS_V10, CONTROLS_V11 = V15 / "account_controls_reviewed_v10.parquet", OUT / "account_controls_reviewed_v11.parquet"
CATALOG_V7, SCOPE_V15, SCOPE_V16 = OUT / "documentary_control_rules_v7.json", V15 / "scope_policy_v15.json", OUT / "scope_policy_v16.json"
TIM, TIM_DIR = "BR_CVM_024929", OUT / "tim_itr_2026"
# Phase 1 fixes (v16, phase 5) that live in the accounting run: the keys stay off by default in the code and are turned on here.
FIX_STAGE = {"effective_scope": True}  # fix 1: DFC method invariance evaluated on the scope actually read
FIX_DEFERRED = {"replaced_windows_all_rows": True}  # fix 3: replaced windows also among same-reference rows of a higher version
# Fix 7 (29/10/2026, after the first full run): the v14 rule prior_year_balance_after_scope_transition (individual balance of the year
# before when the consolidated comparative is a zero placeholder) also reads a comparative that the zero-comparative rules of catalog v7
# marked as not reported; without it, those rules switched the v14 rule off (6 rows of the base lost the average assets).
FIX_V14 = {"prior_year_balance_zero_comparative_rules": ["MECHANICAL_ZERO_COMPARATIVE_", "REVIEWED_COMPARATIVE_"]}
# Fix 4 (TIM S.A. ITR 2026): first consolidated statements of the company (V8.Tech acquired on 30/01/2026); the 2025 consolidated
# comparatives are zero and the individual comparatives of the same documents are the 2025 originals (no subsidiary in 2025).
TIM_DOCS = {
    "156650": dict(reference="2026-03-31", filed="2026-05-05", windows=[("2025-01-01", "2025-03-31")],
                   basis="Primeiro consolidado da companhia (ITR 1T26); comparativo consolidado 1T25 zerado; individual do mesmo documento = original do ITR 1T25: receita 6.393.641 mil. Única controlada, V8.Tech Consulting S.A., adquirida em 30/01/2026; a I-Systems (49%) é coligada. Em 2025 não havia controlada.",
                   location="Formulário: p.18 DFs Consolidadas/DRE: 3.01 6.806.150 | 0 (1T26, 1T25); p.7 DFs Individuais/DRE: 6.766.305 | 6.393.641. Notas: p.44 nota 1 (49% na I-Systems, coligada; 100% na V8.Tech, controlada integral) e nota 1.2 (aquisição aprovada em 26/11/2025); p.48: 'A base de consolidação da Companhia em 31 de março de 2026 inclui a controlada integral V8 (100% de participação), adquirida em 30 de janeiro de 2026'; p.64: aquisição concluída em 30/01/2026",
                   alert="nova controlada (V8.Tech) desde 30/01/2026; receita consolidada 1T26 6.806.150 mil contra individual 6.766.305 mil"),
    "159696": dict(reference="2026-06-30", filed="2026-07-27", windows=[("2025-01-01", "2025-06-30"), ("2025-04-01", "2025-06-30")],
                   basis="Segundo consolidado da companhia (ITR 2T26); comparativos consolidados 2T25 e 6M25 zerados; individual do mesmo documento = original do ITR 2T25: receita 6.599.933 e 12.993.574 mil. Única controlada, V8.Tech Consulting S.A., adquirida em 30/01/2026. Em 2025 não havia controlada.",
                   location="Formulário: p.17 DFs Consolidadas/DRE: 3.01 6.965.463 | 13.771.614 | 0 | 0 (2T26, 6M26, 2T25, 6M25); p.7 DFs Individuais/DRE: 6.902.761 | 13.669.066 | 6.599.933 | 12.993.574",
                   alert="nova controlada (V8.Tech) desde 30/01/2026; receita consolidada 6M26 13.771.614 mil contra individual 13.669.066 mil")}
for _doc in TIM_DOCS.values():
    _doc.update(company=TIM, empresa="TIM S.A.", sources=TIM_DIR)
# Decision 1 of Phase 1 (approved 28/10/2026): the same mechanism for growth. The consolidated comparative of the year before is zero,
# the current year-to-date is equal in both scopes and the individual comparative of the same document is the equivalent (no
# subsidiary in the comparative period): TIM S.A. 1T21-3T21 and Unicasa 2T13.
GROWTH_DIR = OUT / "crescimento_escopo"
GROWTH_DOCS = {
    "103448": dict(company=TIM, empresa="TIM S.A.", reference="2021-03-31", filed="2021-05-05", windows=[("2020-01-01", "2020-03-31")],
                   basis="Primeiro consolidado da companhia (ITR 1T21); comparativo consolidado 1T20 zerado; individual do mesmo documento = equivalente: receita 4.215.308 mil, acumulado corrente igual nos dois escopos (4.339.763 mil). Única controlada, FiberCo Soluções de Infraestrutura Ltda., constituída em 16/12/2020. Em 2020 até dezembro não havia controlada.",
                   location="Notas: p.52: 'Os saldos consolidados comparativos para mar/2020 não foram apresentados, uma vez que a subsidiária FiberCo foi constituída apenas em dezembro de 2020. Não existindo assim saldos consolidados em março de 2020'; p.66: FiberCo constituída em 16 de dezembro de 2020",
                   alert="controlada FiberCo desde 16/12/2020; receita do 1T21 igual nos dois escopos"),
    "106682": dict(company=TIM, empresa="TIM S.A.", reference="2021-06-30", filed=None, windows=[("2020-01-01", "2020-06-30"), ("2020-04-01", "2020-06-30")],
                   basis="Comparativos consolidados 2T20 e 6M20 zerados (FiberCo constituída em 16/12/2020); individual do mesmo documento = equivalente: receita 6M20 8.202.414 mil, acumulado corrente igual nos dois escopos (8.746.763 mil).",
                   location="Notas: p.52: 'Os saldos consolidados comparativos para junho de 2020 não foram apresentados, uma vez que a subsidiária FiberCo foi constituída apenas em dezembro de 2020. Não existindo assim saldos consolidados em junho de 2020'",
                   alert="controlada FiberCo desde 16/12/2020; receita 6M21 igual nos dois escopos"),
    "109194": dict(company=TIM, empresa="TIM S.A.", reference="2021-09-30", filed=None, windows=[("2020-01-01", "2020-09-30"), ("2020-07-01", "2020-09-30")],
                   basis="Comparativos consolidados 3T20 e 9M20 zerados (FiberCo constituída em 16/12/2020); individual do mesmo documento = equivalente: receita 9M20 12.589.783 mil, acumulado corrente igual nos dois escopos (13.258.577 mil).",
                   location="Notas: p.50: 'Os saldos consolidados comparativos para setembro de 2020 não foram apresentados, uma vez que a subsidiária FiberCo foi constituída apenas em dezembro de 2020. Não existindo assim saldos consolidados em setembro de 2020'; a mesma justificativa na DMPL consolidada do formulário, p.23",
                   alert="controlada FiberCo desde 16/12/2020; receita 9M21 igual nos dois escopos"),
    "30248": dict(company="BR_CVM_022780", empresa="UNICASA INDÚSTRIA DE MÓVEIS S.A.", reference="2013-06-30", filed=None,
                  windows=[("2012-01-01", "2012-06-30"), ("2012-04-01", "2012-06-30")],
                  basis="Comparativos consolidados 2T12 e 6M12 zerados; individual do mesmo documento = equivalente: receita 6M12 132.320 mil; acumulado corrente 6M13 de 118.465 mil (consolidado) contra 118.472 mil (individual), dentro da tolerância da regra B3. Única controlada, Unicasa Comércio de Móveis Ltda., constituída em 08/10/2012. No 1º semestre de 2012 não havia controlada.",
                  location="Notas: p.36 nota 1: 'A controlada da Companhia, incluída nas demonstrações financeiras intermediárias consolidadas é a seguinte: Unicasa Comércio de Móveis Ltda.', 'constituída em 08 de outubro de 2012'",
                  alert="controlada Unicasa Comércio desde 08/10/2012; receita 6M13 consolidada 118.465 mil contra individual 118.472 mil")}
for _doc in GROWTH_DOCS.values():
    _doc.update(sources=GROWTH_DIR)
CURATED = TIM_DOCS | GROWTH_DOCS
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


def released_documents(docs):
    """The released rows of the curated documents ({document_id: company_id}), each found in exactly one accounting_released file."""
    frames, where = [], {}
    for path in sorted(ROOT.glob("data/research/round*/**/accounting_released/*.parquet")):
        f = pl.scan_parquet(path).filter(pl.col("document_id").cast(pl.String).is_in(sorted(docs))).collect()
        for d in f["document_id"].cast(pl.String).unique().to_list():
            where.setdefault(d, []).append(str(path.relative_to(ROOT)))
        if f.height:
            frames.append(f.with_columns(pl.col("document_id").cast(pl.String)))
    if sorted(where) != sorted(docs) or any(len(v) != 1 for v in where.values()):
        raise ValueError(f"documentos curados sem linha liberada ou em mais de um arquivo: {where}")
    out = pl.concat(frames, how="diagonal_relaxed")
    if any(out.filter(pl.col("document_id") == d)["company_id"].unique().to_list() != [c] for d, c in docs.items()):
        raise ValueError("documento curado de outra companhia")
    return out, where


def _scan():
    import importlib.util
    spec = importlib.util.spec_from_file_location("varrer_comparativos_zerados_v16", OUT / "varrer_comparativos_zerados_v16.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


RULE_FIELDS = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency",
               "scale", "equity_column", "exercise_order", "canonical_id")
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
MECHANICAL_B = "critério B da regra B3 (mecânico)"


def _rule(r, rule_id, reason, explanation, source_file, source_sha256, source_url, location, available, category):
    return {"rule_id": rule_id, "match": {k: r[k] for k in RULE_FIELDS}, "action": "mark_not_reported_window", "review_status": "approved",
            "reason": reason, "explanation": explanation, "source_file": source_file, "source_sha256": source_sha256, "source_url": source_url,
            "source_location": location, "evidence_available_date": available, "review_date": "2026-10-28", "category": category,
            "expected_normalized_value": "0"}


def _windows(blocks, rows):
    """restricted_windows of a scope entry: the zero flow windows (with a start date) and the statements with their consolidated counts."""
    out = []
    flows = blocks.filter(pl.col("start_date").is_not_null())
    for (start, end), g in sorted(flows.group_by("start_date", "end_date"), key=lambda x: x[0]):
        sts = sorted(g["statement_type"].to_list())
        counts = rows.filter(pl.col("consolidated") & (pl.col("start_date") == start) & (pl.col("end_date") == end) & pl.col("statement_type").is_in(sts))
        out.append({"exercise_order": "PENÚLTIMO", "start_date": start, "end_date": end,
                    "statements": ",".join(f"{s}:{n}" for s, n in sorted(counts.group_by("statement_type").len().iter_rows()))})
    return out


def curadoria():
    """Fix 4, decision 1 and the zero-comparative finding of phase 5 (v16): the consolidated comparative blocks that are entirely zero
    while the individual block is not are "not presented" (first consolidated statements); read as a real zero they inflated TTMs and
    left false zeros (TIM S.A. 2021: revenue TTM 30.5 bn against 17.9 bn). Two blocks:
    - curated (PDF read): the documents of CURATED, with the zero DRE checked, a mark_not_reported_window rule for every zero block and an
      operand_level_individual_equivalent entry with the documentary evidence;
    - mechanical: every other document of the scan (varrer_comparativos_zerados_v16.zero_blocks) not already treated in catalog v6 or in
      the scope policy v15: the same rules; and, when the current year-to-date revenue is equal in both scopes (criterion B of the B3 rule,
      the test of decision 1), also the equivalence entry, labeled as mechanical so that it can be rejected as a unit.
    Catalog v7 = v6 + these rules; scope policy v16 = v15 + these entries. Returns the documents whose controls are recalculated."""
    scan = _scan()
    table = pl.read_csv(OUT / "comparativos_zerados_v16.csv", infer_schema_length=0)
    catalog = json.loads(P15.CATALOG_V6.read_text("utf8"))
    scope = json.loads(SCOPE_V15.read_text("utf8"))
    # documents already covered by an equivalence entry of v15 stay as they were; inside every other document, the rows that already
    # have a v6 rule are skipped (two rules on one row would be a correction_rule_conflict)
    before = {e["document_key"].split("|")[-1] for e in scope["operand_level_individual_equivalent"]}
    ruled = {r["match"].get("canonical_id") for r in catalog["rules"]} - {None}
    docs = {r["document_id"]: r["company_id"] for r in table.iter_rows(named=True)}
    mechanical = {d: c for d, c in docs.items() if d not in CURATED}  # with a v15 entry: the rules only (the entry stays)
    equal = {r["document_id"] for r in table.iter_rows(named=True) if r["atual_igual_b3"] == "true"}
    targets = {d: info["company"] for d, info in CURATED.items()} | mechanical
    released_all, where = released_documents(targets)
    rows = scan.released_rows(set(targets))
    blocks = scan.zero_blocks(rows)
    rules, entries = [], []
    receipt = {"curados": {}, "mecanicos": {}, "documentos_com_equivalencia_v15": sorted(set(docs) & before)}
    for doc, company in targets.items():
        mine = rows.filter(pl.col("document_id") == doc)
        b = blocks.filter(pl.col("document_id") == doc)
        if not b.height:
            raise ValueError(f"{doc}: sem bloco consolidado zerado")
        zero_rows = mine.filter(pl.col("consolidated")).join(b.select("statement_type", "start_date", "end_date"),
                                                             on=["statement_type", "start_date", "end_date"], how="semi", nulls_equal=True
                                                             ).filter(~pl.col("canonical_id").is_in(sorted(ruled))).sort("statement_type", "start_date", "account_code")
        meta = released_all.filter(pl.col("document_id") == doc).row(0, named=True)
        key = "|".join([company, meta["document_type"], str(meta["reference_date"])[:10], str(meta["filing_version"]), doc])
        filed = str(meta["filing_date"])[:10]
        if doc in CURATED:
            info = CURATED[doc]
            src = {Path(e["arquivo"]).stem: e for e in json.loads((info["sources"] / "fontes.json").read_text("utf8"))}[doc]
            if P.compute_file_sha256(info["sources"] / src["arquivo"]) != src["sha256"]:
                raise ValueError(f"pacote {doc} com sha256 diferente do registrado")
            info = info | {"filed": info["filed"] or src["data_disponibilidade"]}
            for start, end in info["windows"]:
                if not b.filter((pl.col("statement_type") == "DRE") & (pl.col("start_date") == start) & (pl.col("end_date") == end)).height:
                    raise ValueError(f"{doc} {start}..{end}: a DRE consolidada comparativa não está toda zerada")
            source_file = str((info["sources"] / src["arquivo"]).relative_to(ROOT))
            for r in zero_rows.iter_rows(named=True):
                rules.append(_rule(r, f"REVIEWED_COMPARATIVE_{doc}_{r['canonical_id'][:18]}", "documented_comparative_scope_not_presented",
                                   f"Comparativo consolidado não apresentado. {info['basis']} Não transportar dados individuais para o consolidado por "
                                   "inferência; a equivalência fica na política de escopo.",
                                   source_file, src["sha256"], src["url"], info["location"], info["filed"], "documentary_scope_review"))
            windows = _windows(b, mine)
            entries.append({"document_key": key, "company_id": company, "empresa": info["empresa"], "restricted_windows": windows,
                            "equivalence": "equivalente", "basis": info["basis"], "comparability_alert": info["alert"],
                            "evidence_available_date": info["filed"],
                            "evidence": {"rules": f"{CATALOG_V7.relative_to(ROOT).as_posix()} (REVIEWED_COMPARATIVE_{doc}_*)", "source_url": src["url"],
                                         "source_sha256": src["sha256"], "source_location": info["location"], "local_package": source_file,
                                         "mechanical": f"{where[doc][0]} (blocos consolidados PENÚLTIMO todo zerados: "
                                                       f"{'; '.join(w['statements'] for w in windows)})"}})
            receipt["curados"][doc] = {"companhia": company, "regras": zero_rows.height, "janelas": windows}
        else:
            source_file = where[doc][0]
            sha = P.compute_file_sha256(ROOT / source_file)
            location = (f"dados abertos da CVM ({source_file}): blocos consolidados do penúltimo exercício todo zerados com o individual do "
                        "mesmo documento não zerado")
            for r in zero_rows.iter_rows(named=True):
                rules.append(_rule(r, f"MECHANICAL_ZERO_COMPARATIVE_{doc}_{r['canonical_id'][:18]}", "mechanical_zero_consolidated_comparative_not_presented",
                                   "Bloco consolidado comparativo todo zerado com o individual não zerado no mesmo documento: comparativo não "
                                   "apresentado (primeiro consolidado), não um zero econômico (v16, varredura dos comparativos zerados).",
                                   source_file, sha, RAD.format(doc), location, filed, "mechanical_scope_review"))
            item = {"companhia": company, "regras": zero_rows.height, "blocos": b.height, "equivalencia": False, "entrada_v15": doc in before}
            windows = _windows(b, mine)
            if doc in equal and windows and doc not in before:
                entries.append({"document_key": key, "company_id": company, "empresa": None, "restricted_windows": windows, "equivalence": "equivalente",
                                "basis": MECHANICAL_B + ": comparativo consolidado todo zerado e acumulado corrente da receita igual nos dois escopos "
                                         "(0,5% ou 4 unidades da escala); o individual do mesmo documento é o equivalente",
                                "comparability_alert": None, "evidence_available_date": filed,
                                "evidence": {"rules": f"{CATALOG_V7.relative_to(ROOT).as_posix()} (MECHANICAL_ZERO_COMPARATIVE_{doc}_*)",
                                             "source_url": RAD.format(doc), "source_sha256": sha, "source_location": location, "mechanical": MECHANICAL_B}})
                item |= {"equivalencia": True, "janelas": windows}
            receipt["mecanicos"][doc] = item
    if {r["rule_id"] for r in rules} & {r["rule_id"] for r in catalog["rules"]} or len({r["rule_id"] for r in rules}) != len(rules):
        raise ValueError("regra repetida no catálogo v7")
    v7 = catalog | {"version": catalog["version"] + "+v16-20261028", "rules": catalog["rules"] + rules,
                    "v16_base_catalog": str(P15.CATALOG_V6.relative_to(ROOT)), "v16_base_catalog_sha256": P.compute_file_sha256(P15.CATALOG_V6),
                    "v16_rules": len(rules)}
    CATALOG_V7.write_text(json.dumps(v7, ensure_ascii=False, indent=1), encoding="utf8")
    from marketdata.services.accounting_controls import AccountingControls
    AccountingControls(v7)
    if {e["document_key"] for e in entries} & {x["document_key"] for x in scope["operand_level_individual_equivalent"]}:
        raise ValueError("documento já está na política de escopo v15")
    scope_v16 = scope | {"version": scope["version"] + "+v16-20261028",
                         "operand_level_individual_equivalent": scope["operand_level_individual_equivalent"] + entries}
    SCOPE_V16.write_text(json.dumps(scope_v16, ensure_ascii=False, indent=2), encoding="utf8")
    from marketdata.analytics.scope_policy import ScopePolicy
    ScopePolicy.load(SCOPE_V16)
    receipt |= {"regras": len(rules), "regras_curadas": sum(1 for r in rules if r["rule_id"].startswith("REVIEWED")),
                "entradas_de_escopo": len(entries), "entradas_mecanicas": sum(1 for e in entries if e["evidence"].get("mechanical") == MECHANICAL_B),
                "catalogo_v7": P.compute_file_sha256(CATALOG_V7), "politica_de_escopo_v16": P.compute_file_sha256(SCOPE_V16)}
    return {(c, d) for d, c in targets.items()}, receipt


def controls_v11(basic_cfg, recalculated_docs=()):
    """Controls v10 + the company's controls (catalog v7) + every account of the documents in ``recalculated_docs`` recalculated with
    catalog v7 (fix 4, as v15 C2 did with catalog v6): only those documents' rows are replaced."""
    from marketdata.services.accounting_controls import AccountingControls, EQUATIONS
    old = pl.read_parquet(CONTROLS_V10)
    catalog = json.loads(CATALOG_V7.read_text("utf8"))
    policy_b = json.loads(Path(json.loads(RUN_PIT.read_text("utf8"))["comparability_policy"]).read_text("utf8"))
    policy = {"precision_evidence": basic_cfg.get("precision_evidence", {}), "comparison_allowance": policy_b["comparison_allowance"],
              "owners_total_without_nci": P12.OWNERS_RULE, "equity_supported_by_subaccounts": P15.EQUITY_RULE}
    codes = sorted({c for terms in EQUATIONS.values() for _, c, _ in terms} | {"1.01", "1.02", "1.01.01", "1.01.02", "2.03.09"})
    accounts = pl.col("account_code").is_in(codes) | pl.col("account_code").str.contains(r"^2\.03\.\d+$")
    frame = pl.concat([pl.read_parquet(q) for q in sorted((FOLDER / "accounting_released").glob("*.parquet"))])
    added = AccountingControls(catalog, policy).transform(frame.filter(accounts))["accounts"].select(old.columns)
    if added["canonical_id"].is_in(old["canonical_id"].implode()).any():
        raise ValueError("controle da companhia já existe nos v10")
    redone = old.head(0)
    if recalculated_docs:
        rd = pl.DataFrame(sorted(recalculated_docs), schema=["company_id", "document_id"], orient="row")
        part = released_documents({d: c for c, d in recalculated_docs})[0].join(rd, on=["company_id", "document_id"], how="semi")
        redone = AccountingControls(catalog, policy).transform(part)["accounts"].select(old.columns)
    kept = old.filter(~pl.col("canonical_id").is_in(redone["canonical_id"].implode()))
    controls = pl.concat([kept, redone, added]).sort("canonical_id")
    if controls["canonical_id"].is_duplicated().any():
        raise ValueError("controles v11: linhas repetidas")
    P.atomic_write_parquet(CONTROLS_V11, controls)
    changed = redone.join(old, on="canonical_id", how="left", suffix="_v10").filter(
        pl.col("treatment_timeline").ne_missing(pl.col("treatment_timeline_v10")))
    return {"linhas_v10": old.height, "linhas_novas": added.height, "documentos_recalculados": sorted(f"{c}|{d}" for c, d in recalculated_docs),
            "linhas_recalculadas": redone.height, "linhas_recalculadas_que_mudam": changed.height,
            "linhas_recalculadas_sem_controle_v10": int((~redone["canonical_id"].is_in(old["canonical_id"].implode())).sum()),
            "sha256": P.compute_file_sha256(CONTROLS_V11),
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
        if not isinstance(new.get("method_invariant_cash_flow_totals"), dict):
            raise ValueError(f"{path.name}: method_invariant_cash_flow_totals não é o dicionário com as exclusões")
        new["method_invariant_cash_flow_totals"] = new["method_invariant_cash_flow_totals"] | FIX_STAGE  # fix 1
        if new.get("prior_year_balance_after_scope_transition") == "individual_hypothesis":
            new |= FIX_V14  # fix 7
        changed = {k for k, v in flat(new).items() if flat(cfg).get(k) != v}
        allowed = {"account_controls", "documents"} | {f"method_invariant_cash_flow_totals.{k}" for k in FIX_STAGE}
        changed = {k for k in changed if not k.startswith(tuple(FIX_V14))}
        if not changed <= allowed or "account_controls" not in changed:
            raise ValueError(f"{path.name}: chaves alteradas além de controles, documentos e correção 1: {changed}")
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
    tim_docs, receipt["curadoria"] = curadoria()
    receipt["controles"] = controls_v11(basic_cfg, tim_docs)
    log(json.dumps(receipt["controles"], ensure_ascii=False))
    common = {str(CONTROLS_V10): str(CONTROLS_V11)}
    configs_pit = stage_configs(pit, common | {pit["documents"]: str(documents["pit"])}, "")
    configs_r = stage_configs(restated, common | {restated["documents"]: str(documents["reapresentado"])}, "_reapresentado")
    scope = {str(SCOPE_V15): str(SCOPE_V16)}  # fix 4
    replacements = {pit["selection"]: str(SELECTION), pit["documents"]: str(documents["pit"])} | configs_pit | scope | {
        s["accounts"]: str(accounts[s["name"]]) for s in pit["stages"]}
    replacements_r = {restated["selection"]: str(SELECTION), restated["documents"]: str(documents["reapresentado"])} | configs_r | scope | {
        s["accounts"]: str(accounts_r[s["name"]]) for s in restated["stages"]}
    CONFIGS.mkdir(exist_ok=True)
    for run, base, repl in (("pit", pit, replacements), ("icpc09", icpc, replacements), ("restated", restated, replacements_r)):
        cfg = rewrite(base, repl) | {"output": str(EXEC / run / "regeneracao")}
        if cfg.get("deferred_knowledge"):
            cfg["deferred_knowledge"] = cfg["deferred_knowledge"] | FIX_DEFERRED  # fix 3
        changed = {k for k, v in flat(cfg).items() if flat(base).get(k) != v}
        allowed = {"output", "selection", "documents", "scope_policy"} | {f"deferred_knowledge.{k}" for k in FIX_DEFERRED} | {
            k for k in changed if k.startswith("stages[") and k.endswith((".config", ".accounts"))}
        if not changed <= allowed or not {"selection", "documents", "scope_policy"} <= changed:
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


FIXED = {TIM: "correção 4", "BR_CVM_011258": "correção 1", "BR_CVM_022330": "correções 1 e 2", "BR_CVM_011207": "correção 1",
         "BR_CVM_025089": "correção 1", "BR_CVM_020575": "correção 3", "BR_CVM_022780": "decisão 1"}  # companies the Phase 1 engine fixes must change


def piloto():
    sel = pl.read_parquet(SELECTION)
    zero = set(pl.read_csv(OUT / "celulas_com_comparativo_zerado_v15_1.csv", infer_schema_length=0)["company_id"])  # inflated TTM cells of v15.1
    wanted = {COMPANY, *P.GATE, *FIXED, *zero}
    selection = sel.filter(pl.col("company_id").is_in(sorted(wanted))).sort("company_id")
    if selection.height != len(wanted):
        raise ValueError("companhia do piloto fora da seleção v16")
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
