from pathlib import Path
p = Path('data/audits/revisao_v11_20261004/evidencias/E05_cvc_padtec/propor_regras.py')
s = p.read_text(encoding='utf8')


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:100]
    s = s.replace(old, new)


rep('''               (False, "DRE", "3.11", "PENÚLTIMO", "complementar")]''',
'''               (False, "DRE", "3.11", "PENÚLTIMO", "complementar"),
               # 3.11.01 consolidado: sem ele o controle income_attribution (3.11 = 3.11.01 + 3.11.02) diverge depois de corrigir 3.11,
               # porque o formulário traz 3.11.01 = 0 (marcador) em três das quatro colunas consolidadas.
               (True, "DRE", "3.11.01", "ÚLTIMO", "necessaria_para_controle"), (True, "DRE", "3.11.01", "PENÚLTIMO", "necessaria_para_controle")]''')
rep('''             ("BPA", "1", True, "PENÚLTIMO"): "total assets, consolidated comparative column"}''',
'''             ("BPA", "1", True, "PENÚLTIMO"): "total assets, consolidated comparative column",
             ("DRE", "3.11.01", True, "ÚLTIMO"): "net income (loss) attributable to controlling shareholders, consolidated",
             ("DRE", "3.11.01", True, "PENÚLTIMO"): "net income (loss) attributable to controlling shareholders, consolidated comparative column"}''')
rep('''    out.update({(False, "BPA", "ÚLTIMO"): v[0], (False, "BPA", "PENÚLTIMO"): v[1], (True, "BPA", "ÚLTIMO"): v[2], (True, "BPA", "PENÚLTIMO"): v[3]})''',
'''    out.update({(False, "BPA", "1", "ÚLTIMO"): v[0], (False, "BPA", "1", "PENÚLTIMO"): v[1], (True, "BPA", "1", "ÚLTIMO"): v[2], (True, "BPA", "1", "PENÚLTIMO"): v[3]})''')
rep('''    out.update({(False, "DRE", "ÚLTIMO"): v[0], (False, "DRE", "PENÚLTIMO"): v[1], (True, "DRE", "ÚLTIMO"): v[2], (True, "DRE", "PENÚLTIMO"): v[3]})
    return out''',
'''    out.update({(False, "DRE", "3.11", "ÚLTIMO"): v[0], (False, "DRE", "3.11", "PENÚLTIMO"): v[1], (True, "DRE", "3.11", "ÚLTIMO"): v[2], (True, "DRE", "3.11", "PENÚLTIMO"): v[3]})
    # 'Resultado atribuível aos: Acionistas controladores' (não há linha de não controladores no anexo).
    line = next(l for l in dre if l.startswith("Acionistas controladores"))
    v = numbers(line)[-4:]
    out.update({(True, "DRE", "3.11.01", "ÚLTIMO"): v[2], (True, "DRE", "3.11.01", "PENÚLTIMO"): v[3]})
    assert not any("não controladores" in l.lower() for l in dre), seq
    return out''')
rep('''prow = released([PDT], codes=["1", "3.11"], documents=PDT_DOCS)''', '''prow = released([PDT], codes=["1", "3.11", "3.11.01"], documents=PDT_DOCS)''')
rep('''            doc_thousand = pdf[(cons, stmt, order)]
            assert doc_thousand == int(xv), (seq, cons, stmt, order, doc_thousand, xv)
            documentary = str(doc_thousand * 1000)
            factor = Decimal(documentary) / r["analytic_value"]
            assert str(factor) == "1E+3", factor
            match = {k: r[k] for k in SELECTORS}
            old = by_key.get(tuple(match[k] for k in SELECTORS), [])
            assert len(old) == 1 and old[0]["action"] == "restrict" and old[0]["category"] == "documentary_scope_unresolved", (seq, code, order)
            page = PDT_PAGES[seq][stmt]
            label = PDT_LABEL[(stmt, code, cons, order)]
            if (stmt, order) == ("BPA", "PENÚLTIMO") and seq == "145753":
                label += " (column labelled 31/12/23 reapresentado; 516.506 equals the DFP 2023 v2 total)"
            rule_id = "SCALE-V11-" + r["canonical_id"]
            assert rule_id not in ids_v2
            rule = {"rule_id": rule_id, "match": match, "review_status": "approved", "reason": label, "source_url": URL.format(seq),
                    "source_path": rel(ne_paths[seq]), "source_sha256": ne_sha[seq], "source_location": f"PDF p.{page}; unit p.{page}",
                    "review_date": REVIEW_DATE, "evidence_available_date": r["filing_date"],
                    "availability_basis": "same original protocol/version attachment; retrospective curation only",
                    "category": "source_metadata_scale_error", "expected_normalized_value": str(r["analytic_value"]), "action": "correct",
                    "factor": str(factor), "documentary_value": documentary, "corrected_scale": "MIL"}
            assert r["filing_date"] == meta["filing_date"]
            rules.append(rule)
            supersede.append({"rule_id": old[0]["rule_id"], "replaced_by": rule_id, "category": old[0]["category"], "action": old[0]["action"],
                              "motivo": "Mesmos seletores; o valor exato desta linha foi corroborado no anexo do mesmo protocolo (milhares de reais), "
                                        "o que encerra a pendência 'exact corrected amount not independently corroborated'. Duas regras no mesmo "
                                        "seletor gerariam correction_rule_conflict."})''',
'''            doc_thousand = pdf[(cons, stmt, code, order)]
            documentary = str(doc_thousand * 1000)
            match = {k: r[k] for k in SELECTORS}
            old = by_key.get(tuple(match[k] for k in SELECTORS), [])
            page = PDT_PAGES[seq][stmt]
            label = PDT_LABEL[(stmt, code, cons, order)]
            if (stmt, order) == ("BPA", "PENÚLTIMO") and seq == "145753":
                label += " (column labelled 31/12/23 reapresentado; 516.506 equals the DFP 2023 v2 total)"
            if xv != 0:
                # Erro de escala: mesmo número, unidade declarada errada (formato SCALE- do v2, com fator).
                assert doc_thousand == int(xv), (seq, cons, stmt, order, doc_thousand, xv)
                factor = Decimal(documentary) / r["analytic_value"]
                assert str(factor) == "1E+3", factor
                assert len(old) == 1 and old[0]["action"] == "restrict" and old[0]["category"] == "documentary_scope_unresolved", (seq, code, order)
                rule_id = "SCALE-V11-" + r["canonical_id"]
                rule = {"rule_id": rule_id, "match": match, "review_status": "approved", "reason": label, "source_url": URL.format(seq),
                        "source_path": rel(ne_paths[seq]), "source_sha256": ne_sha[seq], "source_location": f"PDF p.{page}; unit p.{page}",
                        "review_date": REVIEW_DATE, "evidence_available_date": r["filing_date"],
                        "availability_basis": "same original protocol/version attachment; retrospective curation only",
                        "category": "source_metadata_scale_error", "expected_normalized_value": str(r["analytic_value"]), "action": "correct",
                        "factor": str(factor), "documentary_value": documentary, "corrected_scale": "MIL"}
                supersede.append({"rule_id": old[0]["rule_id"], "replaced_by": rule_id, "category": old[0]["category"], "action": old[0]["action"],
                                  "motivo": "Mesmos seletores; o valor exato desta linha foi corroborado no anexo do mesmo protocolo (milhares de reais), "
                                            "o que encerra a pendência 'exact corrected amount not independently corroborated'. Duas regras no mesmo "
                                            "seletor gerariam correction_rule_conflict."})
                replaced = old[0]["rule_id"]
            else:
                # Marcador zero no formulário (3.11.01) com valor impresso no anexo: valor inconsistente, formato DOC- com corrected_value
                # e corrected_scale (como DOC-107648). Não há regra do v2 nestes seletores (zeros não foram restringidos).
                assert code == "3.11.01" and not old and doc_thousand != 0, (seq, code, order)
                rule_id = "DOC-" + seq + "-" + r["canonical_id"][:14]
                rule = {"rule_id": rule_id, "match": match, "review_status": "approved",
                        "reason": "3.11.01 (atribuído a sócios da controladora) zerado no formulário estruturado, enquanto o anexo do MESMO protocolo/versão "
                                  "imprime 'Resultado atribuível aos: Acionistas controladores' igual ao lucro (prejuízo) consolidado, sem linha de não "
                                  "controladores (3.11.02 = 0 confere). Valores do anexo em milhares de reais. Corrige somente esta conta/janela/escopo.",
                        "source_url": URL.format(seq), "source_path": rel(ne_paths[seq]), "source_sha256": ne_sha[seq],
                        "source_location": f"PDF p.{page}; unit p.{page}; DRE consolidada, linha 'Acionistas controladores', coluna {r['end_date'][:4]}",
                        "review_date": REVIEW_DATE, "evidence_available_date": r["filing_date"],
                        "availability_basis": "attachment within same original document and version; retrospective curation, no later restated number",
                        "category": "source_value_inconsistency", "expected_normalized_value": str(r["analytic_value"]), "corrected_value": documentary,
                        "corrected_scale": "MIL"}
                replaced = None
            assert rule_id not in ids_v2
            assert r["filing_date"] == meta["filing_date"]
            rules.append(rule)''')
rep('''"corroboracao_release": PDT_PAGES[seq]["release"], "rule_id": rule_id, "regra_v2_substituida": old[0]["rule_id"]})''',
'''"corroboracao_release": PDT_PAGES[seq]["release"], "rule_id": rule_id, "regra_v2_substituida": replaced})''')
rep('''        if a["company_id"] == PDT and not (a["statement_type"], a["account_code"]) in {("DRE", "3.11"), ("BPA", "1")}:''',
'''        if a["company_id"] == PDT and (a["statement_type"], a["account_code"]) not in {("DRE", "3.11"), ("DRE", "3.11.01"), ("DRE", "3.11.02"), ("BPA", "1")}:''')
rep('''    mine = before["accounts"].select(cols).cast(frozen.schema).sort("canonical_id")
    reproduces = mine.equals(frozen.sort("canonical_id"))
    if not reproduces:
        diff = mine.join(frozen, on="canonical_id", how="full", suffix="_congelado").filter(
            pl.any_horizontal([pl.col(c).ne_missing(pl.col(c + "_congelado")) for c in cols if c != "canonical_id"]))
        diff.write_csv(OUT / "simulacao_diferencas_v2_vs_congelado.csv")''',
'''    # O congelado guarda só as linhas tocadas pelos controles e foi gravado antes da chave 'control_warnings' existir na linha do tempo.
    def strip_warnings(t):
        return json.dumps([{k: v for k, v in e.items() if k != "control_warnings"} for e in json.loads(t)], ensure_ascii=False)
    mine = before["accounts"].select(cols).cast(frozen.schema).with_columns(
        pl.col("treatment_timeline").map_elements(strip_warnings, return_dtype=pl.String))
    both = mine.join(frozen, on="canonical_id", how="inner", suffix="_congelado")
    differ = both.filter(pl.any_horizontal([pl.col(c).ne_missing(pl.col(c + "_congelado")) for c in cols if c != "canonical_id"]))
    mine_only = mine.join(frozen, on="canonical_id", how="anti")
    touched = mine_only.filter(pl.col("treatment_timeline").map_elements(
        lambda t: any(e["applied_rule_ids"] or e["control_restrictions"] for e in json.loads(t)), return_dtype=pl.Boolean))
    frozen_only = frozen.join(mine, on="canonical_id", how="anti")
    fo_codes = source.select("canonical_id").join(frozen_only.select("canonical_id"), on="canonical_id", how="inner").height
    reproduces = differ.height == 0 and touched.height == 0 and fo_codes == 0
    reproduction = {"linhas_em_ambos": both.height, "diferentes_em_ambos": differ.height, "so_simulacao": mine_only.height,
                    "so_simulacao_com_regra_ou_restricao": touched.height, "so_congelado": frozen_only.height,
                    "so_congelado_dentro_das_contas_simuladas": fo_codes,
                    "leitura": "O congelado não guarda linhas intactas (só na simulação, sem regra nem restrição) e inclui linhas de contas fora das "
                               "equações (restrições SCALE-V4 em outras contas), que a simulação não carrega."}
    if differ.height:
        differ.write_csv(OUT / "simulacao_diferencas_v2_vs_congelado.csv")''')
rep('''"catalogo_v3_regras": len(v3["rules"]), "v2_reproduz_congelado": reproduces,''',
'''"catalogo_v3_regras": len(v3["rules"]), "v2_reproduz_congelado": reproduces, "reproducao": reproduction,''')
p.write_text(s, encoding='utf8')
print('ok')
