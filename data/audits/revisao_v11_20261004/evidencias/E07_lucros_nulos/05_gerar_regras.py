# -*- coding: utf-8 -*-
"""E07 - regras documentais propostas (somente leitura fora desta pasta).

Rodar da raiz do projeto (depois de 04_baixar_documentos.py):
    python data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos/05_gerar_regras.py

Grava nesta pasta:
    regras_propostas.json            - regras de controle no formato de
                                       data/audits/heranca_escopo_final_B_20260926/documentary_control_rules_v2.json
                                       (mesmos campos; marketdata.services.accounting_controls). Cada regra traz
                                       'substitui_rule_id' (lista) quando a linha já tem regra na v2: o construtor do
                                       catálogo v3 precisa retirar essas regras, senão a linha fica com
                                       correction_rule_conflict (duas regras aprovadas para a mesma linha).
    regras_metadados_propostas.json  - regras de período no formato de data/audits/v10b_20260930/documentary_metadata_v2.json
                                       (marketdata.services.documentary_metadata; só start_date/end_date mudam).
    regras_alvos.csv                 - uma linha por regra: linha-alvo, valor bruto, valor proposto e fonte.

Nada é preenchido por inferência: cada valor corrigido foi lido no PDF anexado ao próprio documento (mesmo protocolo e
versão), e a data de disponibilidade é a data de recebimento desse documento na CVM. Os seletores (match) e o valor
esperado (expected_normalized_value = raw_analytic_value) vêm das contas candidatas da v10g, sem redigitação.
"""
import hashlib
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = ROOT / "data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos"
REL = OUT.relative_to(ROOT)
CAND = [ROOT / f"data/audits/v10g_20261003/{s}_candidate_accounts_v10g.parquet" for s in ("current", "legacy", "basic")]
CONTROLS = ROOT / "data/audits/v10g_20261003/account_controls_reviewed_v5.parquet"
RULES_V2 = ROOT / "data/audits/heranca_escopo_final_B_20260926/documentary_control_rules_v2.json"
META_V2 = ROOT / "data/audits/v10b_20260930/documentary_metadata_v2.json"
DOCS = ROOT / "data/audits/v10g_20261003/documents_v10g.parquet"
URL = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
REVIEW = "2026-10-04"
AVAIL = ("anexo do mesmo protocolo e versão do documento (pacote ENET), disponível na data de recebimento CVM "
         "(documents_v10g.filing_date); curadoria retrospectiva, sem número reapresentado posterior")

# Regras de valor. Cada item: documento, conta, escopo, janela, ação e evidência (PDF do próprio pacote, página física).
VALUE_RULES = [
    # Bombril ITR 1T22: IR/CS consolidado do trimestre ausente (0) no formulário estruturado; PDF mostra (792).
    dict(doc="115217", cid="BR_CVM_012190", code="3.08", cons=True, start="2022-01-01", end="2022-03-31",
         action="correct", corrected_value="-792000", category="source_value_inconsistency",
         pdf="fontes/115217_anexo1.pdf", page="p.7 (DRE consolidada, 31/03/2022: IR/CS sobre o lucro (792), corrente (106), "
         "diferido (686); resultado antes dos tributos (23.903); prejuízo (24.695)); p.35 (nota 18: despesa de IR/CS "
         "consolidada (792))"),
    # Viver ITR 3T21 v3: resultado antes dos tributos consolidado = 0 no formulário; notas e release mostram os valores.
    dict(doc="110127", cid="BR_CVM_020702", code="3.07", cons=True, start="2021-01-01", end="2021-09-30",
         action="correct", corrected_value="-14824000", category="source_value_inconsistency",
         pdf="fontes/110127_anexo1.pdf", page="p.43 (nota 20(b), consolidado, 30/09/2021: prejuízo antes do IR e da CS "
         "(14.824); IR/CS (314)); corroborado por fontes/110127_anexo0.pdf p.22 (release 3T21, coluna 9M21: (14.824))"),
    dict(doc="110127", cid="BR_CVM_020702", code="3.07", cons=True, start="2021-07-01", end="2021-09-30",
         action="correct", corrected_value="-17690000", category="source_value_inconsistency",
         pdf="fontes/110127_anexo0.pdf", page="p.22 (release 3T21, Demonstração do Resultado, coluna 3T21: lucro (prejuízo) "
         "antes do IR e CS (17.690); IR/CS (64); prejuízo do período (17.754))"),
    # Cemig ITR 3T21: 3.11 de 9M21 recebeu a parcela dos não controladores (1.147); 3.11.01 ficou 0.
    dict(doc="109865", cid="BR_CVM_002453", code="3.11", cons=True, start="2021-01-01", end="2021-09-30",
         action="correct", corrected_value="2790467000", category="source_value_inconsistency",
         pdf="fontes/109865_anexo1.pdf", page="p.4 (DRE consolidada, Jan a Set/2021: LUCRO LÍQUIDO DO PERÍODO 2.790.467; "
         "controladores 2.789.320; não controladores 1.147)"),
    dict(doc="109865", cid="BR_CVM_002453", code="3.11.01", cons=True, start="2021-01-01", end="2021-09-30",
         action="correct", corrected_value="2789320000", category="source_value_inconsistency",
         pdf="fontes/109865_anexo1.pdf", page="p.4 (DRE consolidada, Jan a Set/2021: participação dos acionistas "
         "controladores 2.789.320)"),
    # CSN Mineração ITR 3T21: 3.09 (operações continuadas) = 0 no formulário; 3.10 = 0; notas dão o lucro do período.
    dict(doc="109390", cid="BR_CVM_025585", code="3.09", cons=True, start="2021-01-01", end="2021-09-30",
         action="correct", corrected_value="5667364000", category="source_value_inconsistency",
         pdf="fontes/109390_anexo1.pdf", page="p.27 (nota 22.h: lucro líquido do período, nove meses 30/09/2021, 5.667.364); "
         "p.23 (nota 19, consolidado: lucro antes do IRPJ/CSLL 8.485.227; IRPJ/CSLL (2.817.863); sem operações descontinuadas)"),
    dict(doc="109390", cid="BR_CVM_025585", code="3.09", cons=True, start="2021-07-01", end="2021-09-30",
         action="correct", corrected_value="804065000", category="source_value_inconsistency",
         pdf="fontes/109390_anexo1.pdf", page="p.27 (nota 22.h: lucro líquido do período, três meses 30/09/2021, 804.065); "
         "p.23 (nota 19, consolidado: lucro antes do IRPJ/CSLL 1.165.668; IRPJ/CSLL (361.603))"),
    # Tecnosolo ITR 2T11 e 3T11: formulário apresenta só colunas acumuladas; o zero da janela de 3 meses é marcador.
    dict(doc="12833", cid="BR_CVM_011207", code="3.11", cons=False, start="2011-07-01", end="2011-09-30",
         action="mark_not_reported_window", category="documented_missing_structured_window",
         pdf="fontes/12833/12833_011207_04102026100323.pdf", page="p.5 (formulário ITR 30/09/2011 renderizado pela CVM, "
         "DFs Individuais / DRE: só 'Acumulado do Atual Exercício 01/01/2011 à 30/09/2011' = 511 e 'Acumulado do Exercício "
         "Anterior'; não há coluna do trimestre)"),
    dict(doc="11054", cid="BR_CVM_011207", code="3.11", cons=False, start="2011-04-01", end="2011-06-30",
         action="mark_not_reported_window", category="documented_missing_structured_window",
         pdf="fontes/11054/11054_011207_04102026100333.pdf", page="p.5 (formulário ITR 30/06/2011 renderizado pela CVM, "
         "DFs Individuais / DRE: só 'Acumulado do Atual Exercício 01/01/2011 à 30/06/2011' = 450 e 'Acumulado do Exercício "
         "Anterior'; não há coluna do trimestre)"),
]
# Odontoprev ITR 2T21: formulário declara 'Reais Unidade', notas e release declaram milhares; fator 1000 nas linhas da ponte.
ODONTO_SRC = {
    ("2020-01-01", "2020-06-30"): ("fontes/106749_anexo2.pdf", "p.35 (nota 24, consolidado, período findo em 30/06/2020: base "
                                   "279.562; despesa de IRPJ e CSLL total (88.918); cabeçalho 'Valores expressos em milhares de "
                                   "reais'); fontes/106749_anexo3.pdf p.15 e p.20 (release: 6M20 base 279.562, IR/CS 88.918, "
                                   "remuneração de capitais próprios 190.644, R$ mil)"),
    ("2021-01-01", "2021-06-30"): ("fontes/106749_anexo2.pdf", "p.35 (nota 24, consolidado, período findo em 30/06/2021: base "
                                   "287.913; despesa de IRPJ e CSLL total (91.231); milhares de reais); fontes/106749_anexo3.pdf "
                                   "p.15 e p.20 (release: 6M21 base 287.913, IR/CS 91.231, remuneração de capitais próprios "
                                   "196.682, R$ mil)"),
    ("2021-04-01", "2021-06-30"): ("fontes/106749_anexo3.pdf", "p.15 (release, 2T21: base de cálculo IRPJ/CSLL 129.098; total "
                                   "da despesa contabilizada 41.542, R$ mil); p.17 (fluxo de caixa 2T21: lucro líquido do "
                                   "período 87.556); p.20 (DVA 2T21: remuneração de capitais próprios 87.556)"),
}
for (s, e), (pdf, page) in ODONTO_SRC.items():
    for code in ("3.07", "3.08", "3.09", "3.11"):
        VALUE_RULES.append(dict(doc="106749", cid="BR_CVM_020125", code=code, cons=True, start=s, end=e, action="correct",
                                factor="1000", corrected_scale="MIL", category="documentary_correction", pdf=pdf, page=page))

# Regras de período (metadados). Para os DFPs com DT_INI_EXERC digitado depois do início do exercício, as regras da v10b
# (dfp-annual-start-*) já existem com a mesma mudança, mas com disponibilidade tardia (E2/E1 em documento posterior);
# aqui a evidência é o anexo do próprio DFP, disponível no recebimento. Camil: DT_FIM_EXERC 2024-02-28 x exercício
# encerrado em 29/02/2024 (ano bissexto).
META_DOCS = {
    "72149": ("fontes/72149_anexo1.pdf", "notas explicativas do DFP 2017: p.58, nota 22 (receita operacional líquida, colunas 2017: "
              "controladora 439.264, consolidado 608.823 = 3.01 das janelas 2017-12-01..2017-12-31) e p.62, nota de prejuízo por ação "
              "('exercícios findos em 31 de dezembro de 2017 e 2016'; prejuízo de 2017 (849.856) = 3.11 individual da janela)"),
    "72680": ("fontes/72680_anexo0.pdf", "notas explicativas do DFP 2017: p.52, nota 23 (resultado por ação, 'exercícios findos em 31 de "
              "dezembro de 2017 e 2016': resultado do exercício 31/12/2017 (79.515) = 3.11 individual da janela) e p.56, nota 25 "
              "(receita operacional líquida consolidada 31/12/2017 5.946.349 = 3.01 consolidado da janela)"),
    "72315": ("fontes/72315_anexo2.pdf", "notas explicativas do DFP 2017: p.32, nota 20 (prejuízo do exercício 2017, controladora, "
              "(93.191) = 3.11 individual da janela) e p.43, nota de segmentos (2017, total: receita líquida 289.715 e prejuízo "
              "(93.669) = 3.01 e 3.11 consolidados da janela 2017-12-01..2017-12-31)"),
    "94285": ("fontes/94285_anexo1.pdf", "p.5: 'Demonstrações dos resultados individuais e consolidados - Exercícios findos em 31 "
              "de dezembro de 2019 e 2018' (prejuízo do exercício 2019: controladora (35.784), consolidado (35.783) = 3.11 das "
              "janelas 2019-12-01..2019-12-31)"),
    "85459": ("fontes/85459_anexo1.pdf", "p.20: notas 'para os exercícios findos em 31 de dezembro de 2018', nota de resultado por "
              "ação: 'Em 31 de dezembro de 2018 - lucro atribuído aos acionistas 16.629' = 3.11 das janelas 2018-01-31..2018-12-31"),
    "136924": ("fontes/136924_anexo0.pdf", "anexo0 (relatório da administração) p.1: 'exercícios findos em 29 de fevereiro de "
               "2024 (\"2023\") e 28 de fevereiro de 2023'; p.13: 'demonstrações financeiras do exercício findo em 29 de fevereiro de "
               "2024 foram auditadas'; anexo1 (notas) pp.1-6: 'Em 29 de fevereiro de 2024 e em 28 de fevereiro de 2023' (fim do exercício "
               "29/02/2024, não 28/02/2024)"),
}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def candidates(filters):
    frames = [pl.scan_parquet(p).filter(filters).collect() for p in CAND]
    return pl.concat(frames, how="vertical_relaxed").unique("canonical_id", keep="first")


def main():
    docs = pl.read_parquet(DOCS, columns=["document_id", "company_id", "document_key", "filing_date", "filing_version"])
    filed = {r["document_id"]: r for r in docs.iter_rows(named=True)}
    v2 = json.loads(RULES_V2.read_text(encoding="utf8"))["rules"]
    selectors = ["company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated",
                 "start_date", "end_date", "currency", "scale", "equity_column", "exercise_order"]
    v2_by_key = {}
    for r in v2:
        v2_by_key.setdefault(tuple(r["match"].get(k) for k in selectors), []).append(r["rule_id"])
    controls = pl.scan_parquet(CONTROLS)
    rules, rows = [], []
    for spec in VALUE_RULES:
        c = candidates((pl.col("company_id") == spec["cid"]) & pl.col("document_key").str.ends_with("|" + spec["doc"])
                       & (pl.col("statement_type") == "DRE") & (pl.col("account_code") == spec["code"])
                       & (pl.col("consolidated") == spec["cons"]) & (pl.col("start_date") == spec["start"])
                       & (pl.col("end_date") == spec["end"]))
        assert c.height == 1, (spec, c.height)
        row = c.row(0, named=True)
        ctl = controls.filter(pl.col("canonical_id") == row["canonical_id"]).collect()
        raw = ctl["raw_analytic_value"][0] if ctl.height else row["analytic_value"]
        raw_status = ctl["raw_quality_status"][0] if ctl.height else row["quality_status"]
        assert raw_status == "available", (spec, raw_status)
        match = {"company_id": row["company_id"], "document_id": spec["doc"], "filing_version": int(row["filing_version"]),
                 "statement_type": "DRE", "account_code": spec["code"], "consolidated": spec["cons"],
                 "start_date": spec["start"], "end_date": spec["end"], "currency": row["currency"], "scale": row["scale"],
                 "equity_column": row.get("equity_column"), "exercise_order": row["exercise_order"],
                 "canonical_id": row["canonical_id"]}
        replaced = v2_by_key.get(tuple(match.get(k) for k in selectors), [])
        pdf = OUT / spec["pdf"]
        meta = filed[spec["doc"]]
        rule = {"rule_id": f"E07-{spec['doc']}-{row['canonical_id'][:20]}", "match": match, "review_status": "approved",
                "reason": {"source_value_inconsistency": "Valor e coluna conferidos no anexo do mesmo protocolo/versão; valor do "
                           "formulário estruturado inconsistente com a demonstração publicada e com a ponte da DRE.",
                           "documentary_correction": "Unidade monetária do formulário (Reais Unidade) contradiz a declaração "
                           "'milhares de reais' das notas e do release do mesmo protocolo; valores da linha conferidos um a um "
                           "no anexo; números preservados, normalização corrigida (fator 1000).",
                           "documented_missing_structured_window": "structured_window_not_reported_placeholder"}[spec["category"]],
                "source_url": URL.format(spec["doc"]), "source_path": str((REL / spec["pdf"])).replace("/", "\\"),
                "source_sha256": sha(pdf), "source_location": f"{Path(spec['pdf']).name}; {spec['page']}",
                "review_date": REVIEW, "evidence_available_date": meta["filing_date"], "availability_basis": AVAIL,
                "category": spec["category"], "expected_normalized_value": str(raw), "action": spec["action"]}
        if spec["action"] == "correct":
            if "corrected_value" in spec:
                rule["corrected_value"] = spec["corrected_value"]
            else:
                rule["factor"] = spec["factor"]
                rule["corrected_scale"] = spec["corrected_scale"]
        if spec["category"] == "documented_missing_structured_window":
            rule["explanation"] = ("O formulário do ITR, como protocolado, apresenta a DRE individual só com colunas acumuladas "
                                   "(do exercício e do exercício anterior). O zero serializado na janela de três meses é marcador "
                                   "de coluna não apresentada, não lucro trimestral zero; o trimestre fica derivado da diferença "
                                   "de acumulados pelo motor, sem preenchimento.")
        if replaced:
            rule["substitui_rule_id"] = replaced
        rules.append(rule)
        treated = (spec.get("corrected_value") or (f"{float(raw) * float(spec['factor']):.0f}" if spec.get("factor") else None))
        rows.append({"tipo": "controle", "rule_id": rule["rule_id"], "company_id": spec["cid"], "document_id": spec["doc"],
                     "document_key": row["document_key"], "filing_date": meta["filing_date"], "statement_type": "DRE",
                     "account_code": spec["code"], "consolidated": spec["cons"], "start_date": spec["start"], "end_date": spec["end"],
                     "exercise_order": row["exercise_order"], "scale": row["scale"], "canonical_id": row["canonical_id"],
                     "valor_bruto": str(raw), "acao": spec["action"], "valor_proposto": treated,
                     "mudanca_periodo": None, "substitui_rule_id": "|".join(replaced), "category": spec["category"],
                     "fonte": rule["source_location"], "fonte_sha256": rule["source_sha256"]})
    (OUT / "regras_propostas.json").write_text(json.dumps(
        {"schema_version": 1, "version": "e07-lucros-nulos-20261004", "base_catalog": str(RULES_V2.relative_to(ROOT)),
         "nota": "Regras a acrescentar ao catálogo v2 na v3. Retirar antes as regras listadas em 'substitui_rule_id' "
                 "(do contrário a linha fica com correction_rule_conflict).",
         "rules": rules}, ensure_ascii=False, indent=1), encoding="utf8")

    # Regras de período.
    v10b = json.loads(META_V2.read_text(encoding="utf8"))["rules"]
    meta_rules = []
    for doc, (pdf_rel, locator) in META_DOCS.items():
        meta = filed[doc]
        pdf = OUT / pdf_rel
        source = {"uri": URL.format(doc), "local_file": str(REL / pdf_rel).replace("/", "\\"), "sha256": sha(pdf),
                  "locator": locator,
                  "availability_basis": "Anexo incluído no pacote oficial do mesmo protocolo e versão; data de recebimento CVM "
                                        "(documents_v10g.filing_date)"}
        base = [r for r in v10b if r["match"]["document_key"].endswith("|" + doc)]
        if base:  # mesma mudança das regras dfp-annual-start da v10b; só a evidência e a disponibilidade mudam
            targets = [(r["match"], r["changes"], r["rule_id"], r["evidence_available_date"]) for r in base]
        else:  # Camil: janelas anuais 2023-03-01..2024-02-28 de fluxos do DFP 136924
            c = candidates((pl.col("company_id") == meta["company_id"]) & pl.col("document_key").str.ends_with("|" + doc)
                           & pl.col("statement_type").is_in(["DRE", "DRA", "DFC_MI", "DFC_MD", "DVA"])
                           & (pl.col("start_date") == "2023-03-01") & (pl.col("end_date") == "2024-02-28"))
            targets = [({k: r[k] for k in ["canonical_id", "company_id", "document_key", "filing_version", "statement_type",
                                           "account_code", "consolidated", "currency", "scale", "exercise_order",
                                           "start_date", "end_date"]}, {"end_date": "2024-02-29"}, None, None)
                       for r in c.sort(["consolidated", "statement_type", "account_code"]).iter_rows(named=True)]
        for match, changes, old_id, old_date in targets:
            rid = f"e07-period-{doc}-{match['canonical_id'][:20]}"
            meta_rules.append({"rule_id": rid, "match": match, "changes": changes, "status": "approved",
                               "reason": ("Período da janela confirmado no anexo do próprio documento (mesmo protocolo e versão). "
                                          + ("Mesma mudança da regra " + old_id + " da v10b, cuja evidência (E1/E2 em documento "
                                             "posterior) só ficava disponível em " + old_date + "; aqui a evidência existe no "
                                             "recebimento do DFP. " if old_id else
                                             "DT_FIM_EXERC do formulário (2024-02-28) diverge do encerramento declarado "
                                             "(29/02/2024, ano bissexto). ")
                                          + "Valor, conta e escopo inalterados."),
                               "source": source, "evidence_available_date": meta["filing_date"], "reviewed_at": REVIEW,
                               **({"regra_v10b_equivalente": old_id} if old_id else {})})
            rows.append({"tipo": "periodo", "rule_id": rid, "company_id": match["company_id"], "document_id": doc,
                         "document_key": match["document_key"], "filing_date": meta["filing_date"],
                         "statement_type": match["statement_type"], "account_code": match["account_code"],
                         "consolidated": match["consolidated"], "start_date": match["start_date"], "end_date": match["end_date"],
                         "exercise_order": match["exercise_order"], "scale": match["scale"], "canonical_id": match["canonical_id"],
                         "valor_bruto": None, "acao": "metadata_period", "valor_proposto": None,
                         "mudanca_periodo": json.dumps(changes), "substitui_rule_id": old_id or "",
                         "category": "documentary_metadata", "fonte": source["local_file"] + "; " + locator[:120],
                         "fonte_sha256": source["sha256"]})
    (OUT / "regras_metadados_propostas.json").write_text(json.dumps(
        {"schema_version": 1, "version": "e07-periodos-20261004", "base_catalog": str(META_V2.relative_to(ROOT)),
         "nota": "Regras a acrescentar ao catálogo de metadados v2 (v10b). As regras dfp-annual-start-* equivalentes podem "
                 "permanecer: o destino (start_date/end_date) é o mesmo, então não há conflito; só a disponibilidade antecipa.",
         "rules": meta_rules}, ensure_ascii=False, indent=1), encoding="utf8")
    pl.DataFrame(rows, infer_schema_length=None).write_csv(OUT / "regras_alvos.csv")
    print("regras de controle", len(rules), "| substituem", sum(len(r.get("substitui_rule_id", [])) for r in rules),
          "| regras de período", len(meta_rules))


if __name__ == "__main__":
    main()
