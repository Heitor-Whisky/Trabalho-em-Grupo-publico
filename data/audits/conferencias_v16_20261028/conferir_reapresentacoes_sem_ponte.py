"""Conferência v16 (Fase 1, item antigo de PENDENCIAS_PROXIMA_VERSAO.md §4): reapresentação sem ponte, escopo misto ou total ausente.

Pergunta
    A lista herdada da v13 (o catálogo caso a caso da revisão de ausências da v12.3 não existe mais no disco) cita GPA 12/2020,
    Equatorial 2011-2013, Braskem, Dexxos e BHG 2011, TIM, Locação, Armac, Padtec, Alupar, Unipar, Telefônica, RJ Capital, Oi e
    Americanas. Para cada companhia e período, a lacuna continua na base v15.5 (formação excluída por causa contábil, ou linha com
    regressora contábil nula) e qual é a causa agora: ausência justificada (classe D da recontagem da v15) ou algo recuperável?

Método (somente leitura; nada fora desta pasta é alterado)
    1. Identifica as companhias pelo nome em universo_amostra da base v15.5 (TIM = TIM Participações e TIM S.A.; Americanas = Lojas
       Americanas e Americanas S.A.; Locação = Companhia de Locação das Américas, a Locamerica; Equatorial = Equatorial S.A., com a
       Equatorial Pará conferida à parte).
    2. Formações excluídas por causa contábil (estado_empresa_data: missing_or_invalid_feature, core_internal_gap_in_feature,
       mixed_scope_feature, feature_not_known_at_signal, ambiguous_reference), com as variáveis e causas da lacuna lidas no painel de
       formação v15.5 (core_internal_gap_variables, <var>__gap_cause, ativo médio e ROA).
    3. Linhas da base v15.5 com regressora do conjunto ampliado nula (cfo_assets_pct, revenue_growth_pct, debt_assets_pct): causa do
       FCO TTM pelo painel v15.1 (cfo_ttm__gap_cause, __gap_operand) e pela linhagem (analytical_long, lida com filtro); causa do
       crescimento pela linhagem de revenue_ytd_yoy_same_doc e pelas linhas 3.01 do próprio documento nos dois escopos (contas
       candidatas v15.1): zero publicado nos dois escopos (zero real), zero só no escopo usado com o outro escopo positivo
       (transição de escopo), janela não publicada.
    4. Cruza com o item (a) (dfc_invariancia_casos.csv, se existir): linhas da base cujo FCO TTM combina os dois métodos do DFC num
       escopo excluído.
    5. Varre a base v15.5 inteira atrás do padrão achado na TIM S.A. 2021: crescimento nulo porque o comparativo do ano anterior é
       zero no escopo usado, com o outro escopo do mesmo documento positivo e o acumulado corrente igual nos dois escopos pelo
       critério da B3 (0,5% ou 4 unidades da escala).
    Classes: ok (nenhuma lacuna da companhia/período chega à base, ou só a ausência estrutural geral das formações de 2011 T1-T3),
    ausencia_justificada (causa documentada, nada a corrigir) e erro_para_v16 (correção concreta possível).

Saídas (nesta pasta)
    reapresentacoes_sem_ponte.json   resumo por companhia, com classe, números e causas
    reapresentacoes_sem_ponte_casos.csv  um caso por linha (formação excluída ou linha da base com regressora nula)
    reapresentacoes_crescimento_escopo_b3.csv  linhas da base com crescimento nulo por transição de escopo no mesmo documento
    conferir_reapresentacoes_sem_ponte.log  saída desta execução

Como rodar (da raiz, ambiente P314; depois de conferir_dfc_invariancia.py)
    MKL_THREADING_LAYER=sequential PYTHONUTF8=1 C:/Users/hcarr/anaconda3/envs/P314/python.exe -B \
        data/audits/conferencias_v16_20261028/conferir_reapresentacoes_sem_ponte.py > data/audits/conferencias_v16_20261028/conferir_reapresentacoes_sem_ponte.log 2>&1
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
B = ROOT / "data/exports/mestrado_didatico_v15_5_20261028"
FORM = ROOT / "data/audits/formacao_v15_5_20261028/resultado/painel_formacao.parquet"
PANEL = ROOT / "data/exports/v15_1_20261026/painel_fundamentos.parquet"
A = ROOT / "data/audits/v15_1_20261026"
LONG = A / "pit/reintegrado/analytical_long.parquet"
ACCOUNTS = [A / f"{k}_candidate_accounts_v15_1.parquet" for k in ("current", "basic", "legacy")]

COMPANIES = [  # (rótulo da lista, company_id, período em foco)
    ("GPA 12/2020", "BR_CVM_014826", ("2020-12-31", "2020-12-31")),
    ("Equatorial 2011-2013", "BR_CVM_020010", ("2011-01-01", "2013-12-31")),
    ("Equatorial 2011-2013 (Equatorial Pará, conferida à parte)", "BR_CVM_018309", ("2011-01-01", "2013-12-31")),
    ("Braskem 2011", "BR_CVM_004820", ("2011-01-01", "2011-12-31")),
    ("Dexxos 2011", "BR_CVM_016632", ("2011-01-01", "2011-12-31")),
    ("BHG 2011", "BR_CVM_020907", ("2011-01-01", "2011-12-31")),
    ("TIM (TIM Participações)", "BR_CVM_017639", None),
    ("TIM (TIM S.A.)", "BR_CVM_024929", None),
    ("Locação (Companhia de Locação das Américas)", "BR_CVM_022691", None),
    ("Armac", "BR_CVM_026069", None),
    ("Padtec", "BR_CVM_018414", None),
    ("Alupar", "BR_CVM_021490", None),
    ("Unipar", "BR_CVM_011592", None),
    ("Telefônica", "BR_CVM_017671", None),
    ("RJ Capital", "BR_CVM_022330", None),
    ("Oi", "BR_CVM_011312", None),
    ("Americanas (Lojas Americanas)", "BR_CVM_008087", None),
    ("Americanas (Americanas S.A.)", "BR_CVM_020990", None),
]
ACCOUNTING_EXCLUSIONS = ["missing_or_invalid_feature", "core_internal_gap_in_feature", "mixed_scope_feature", "feature_not_known_at_signal", "ambiguous_reference"]
AMPLIADO = ["cfo_assets_pct", "revenue_growth_pct", "debt_assets_pct"]
BASICO = ["roa_pct", "equity_assets_pct", "ln_assets"]
JUSTIFIED_CFO = {  # causa do painel -> explicação (todas D na recontagem da v15)
    "source_window_never_published": ("código do painel para o operando do ano anterior; na Oi, escopo excluído da invariância do DFC (métodos separados), "
                                      "a janela existe no outro método: causa provável é a separação dos métodos, a confirmar"),
    "scope_transition_blocked": "transição consolidado/individual entre os operandos (escopo misto; B3 não prova a equivalência)",
    "basis_operand_restated": "operando de período reapresentado sem ponte (reapresentação sem ponte)",
    "account_label_not_verified": "total do FCO ausente/descrição não verificada no formulário (caso documentado em c2/casos_pendentes.json)",
    "source_document_absent": "documento ausente",
}


def log(*a):
    print(*a, flush=True)


def b3_equal(c, i, scale):
    """Igualdade da B3 (equivalencia_escopo_b3.py): até 0,5% do maior ou 4 unidades da escala do documento."""
    unit = 1000 if scale == "MIL" else (1000000 if scale == "MILHAO" else 1)
    return abs(c - i) <= max(0.005 * max(abs(c), abs(i)), 4 * unit)


def in_focus(ref, focus):
    return focus is None or (ref is not None and focus[0] <= ref <= focus[1])


def main():
    ids = [c[1] for c in COMPANIES]
    uni = pl.read_parquet(B / "universo_amostra.parquet").filter(pl.col("company_id").is_in(ids)).select("company_id", "name")
    names = dict(zip(uni["company_id"], uni["name"]))
    base = pl.read_parquet(B / "base_principal.parquet").filter(pl.col("company_id").is_in(ids))
    estado = pl.read_parquet(B / "estado_empresa_data.parquet").filter(pl.col("company_id").is_in(ids))
    form = (pl.scan_parquet(FORM).filter(pl.col("company_id").is_in(ids))
            .select("company_id", "formation_date", "reference_date", "core_internal_gap_variables", "variables_mixed_scope", "assets_average", "roa_ttm",
                    "net_income_total_ttm__gap_cause", "cfo_ttm__gap_cause", "ebit_ttm__gap_cause").collect())
    panel = pl.read_parquet(PANEL, columns=["company_id", "reference_date", "cfo_ttm", "cfo_ttm__gap", "cfo_ttm__gap_cause", "cfo_ttm__gap_operand"]).filter(pl.col("company_id").is_in(ids))
    # 2011: alcance geral da exclusão estrutural
    est_all = pl.read_parquet(B / "estado_empresa_data.parquet", columns=["reference_date", "primary_exclusion"])
    geral_2011 = {r["reference_date"]: r["len"] for r in est_all.filter(pl.col("reference_date").is_in(["2011-03-31", "2011-06-30", "2011-09-30"])
                  & (pl.col("primary_exclusion") == "missing_or_invalid_feature")).group_by("reference_date").len().iter_rows(named=True)}
    form_2011 = pl.scan_parquet(FORM).filter(pl.col("reference_date").is_in(["2011-03-31", "2011-06-30", "2011-09-30"])).select("assets_average").collect()
    log("formações 2011 T1-T3 com missing_or_invalid_feature (todas as companhias):", geral_2011,
        "; ativo médio nulo no painel de formação 2011 T1-T3:", int(form_2011["assets_average"].is_null().sum()), "de", form_2011.height)

    # linhagem dos casos da base com regressora ampliada nula
    na = base.filter(pl.any_horizontal([pl.col(c).is_null() for c in AMPLIADO]))
    keys = na.select("company_id", "reference_date").unique()
    lin = (pl.scan_parquet(LONG).filter(pl.col("company_id").is_in(keys["company_id"].unique().to_list())
                                        & pl.col("variable").is_in(["cfo_ttm", "revenue_ytd_yoy_same_doc", "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year"]))
           .select("company_id", "reference_date", "variable", "value", "reasons", "source_consolidated").collect().join(keys, on=["company_id", "reference_date"]))
    base_all = pl.read_parquet(B / "base_principal.parquet")
    g_na = base_all.filter(pl.col("revenue_growth_pct").is_null())
    rev = pl.concat([pl.scan_parquet(p).filter(pl.col("company_id").is_in(g_na["company_id"].unique().to_list() + keys["company_id"].unique().to_list())
                                               & (pl.col("statement_type") == "DRE") & (pl.col("account_code") == "3.01"))
                     .select("canonical_id", "document_key", "consolidated", "start_date", "end_date", "analytic_value", "scale").collect()
                     for p in ACCOUNTS]).unique("canonical_id")
    dfc_casos = OUT / "dfc_invariancia_casos.csv"
    dfc = pl.read_csv(dfc_casos, infer_schema_length=None) if dfc_casos.exists() else None
    if dfc is not None:
        dfc = dfc.filter((pl.col("classe") == "falha_da_exclusao") & pl.col("na_base_v15_5") & (pl.col("variable") == "cfo_ttm")).select("company_id", "reference_date").unique()

    def lin_get(cid, ref, var):
        x = lin.filter((pl.col("company_id") == cid) & (pl.col("reference_date") == ref) & (pl.col("variable") == var))
        return x.row(0, named=True) if x.height else None

    def rev_cell(doc, cons, start, end):
        x = rev.filter((pl.col("document_key") == doc) & (pl.col("consolidated") == cons) & (pl.col("start_date") == start) & (pl.col("end_date") == end))
        return float(x["analytic_value"][0]) if x.height else None

    def doc_scale(doc):
        x = rev.filter(pl.col("document_key") == doc)
        return x["scale"][0] if x.height else "MIL"

    casos, resumo = [], []
    for label, cid, focus in COMPANIES:
        b = base.filter(pl.col("company_id") == cid)
        b_focus = b.filter(pl.col("reference_date").map_elements(lambda r: in_focus(r, focus), return_dtype=pl.Boolean)) if focus else b
        exc = estado.filter((pl.col("company_id") == cid) & pl.col("primary_exclusion").is_in(ACCOUNTING_EXCLUSIONS))
        exc = exc.filter(pl.col("reference_date").map_elements(lambda r: in_focus(r, focus), return_dtype=pl.Boolean)) if focus else exc
        classes = []
        for e in exc.with_columns(pl.col("formation_date").cast(pl.Date)).iter_rows(named=True):
            f = form.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == e["formation_date"]))
            fr = f.row(0, named=True) if f.height else {}
            gapvars = fr.get("core_internal_gap_variables") or []
            causes = sorted({fr.get(f"{v}__gap_cause") for v in ("net_income_total_ttm", "cfo_ttm", "ebit_ttm") if fr.get(f"{v}__gap_cause")})
            if e["primary_exclusion"] in ("missing_or_invalid_feature", "core_internal_gap_in_feature") and e["reference_date"] in ("2011-03-31", "2011-06-30", "2011-09-30") and fr.get("assets_average") is None:
                causa = "formação de 2011 sem ativo médio (ativo de 12 meses antes não está nos dados abertos: ITR só a partir de 2011)" + \
                        (f"; além disso, lacuna interna {gapvars} por {causes} (B5 route_disagreement desligada, decisão do pesquisador)" if gapvars else "")
                classe = "ausencia_justificada"
            elif e["primary_exclusion"] == "mixed_scope_feature":
                causa = "escopo misto entre os operandos (consolidado diferente do individual de fato; a B3 não prova a equivalência); " + \
                        ("; ".join(sorted({c for c in causes})) or "sem causa de lacuna de TTM")
                classe = "ausencia_justificada"
            else:
                causa = f"{e['primary_exclusion']}: variáveis {gapvars}, causas {causes}"
                classe = "a_conferir"
            classes.append(classe)
            casos.append({"rotulo": label, "company_id": cid, "tipo": "formacao_excluida_contabil", "formation_date": str(e["formation_date"]), "reference_date": e["reference_date"],
                          "variavel": e["primary_exclusion"], "causa": causa, "classe": classe})
        for r in b_focus.filter(pl.any_horizontal([pl.col(c).is_null() for c in AMPLIADO + BASICO])).iter_rows(named=True):
            ref = r["reference_date"]
            for var in [v for v in AMPLIADO + BASICO if r[v] is None]:
                classe, causa = "a_conferir", ""
                if var == "cfo_assets_pct":
                    p = panel.filter((pl.col("company_id") == cid) & (pl.col("reference_date") == ref))
                    pr = p.row(0, named=True) if p.height else {}
                    lc = lin_get(cid, ref, "cfo_ttm") or {}
                    vc = r.get("value_corrections") or ""
                    if "cfo" in vc:
                        classe, causa = "ausencia_justificada", "curadoria documentada (value_corrections): " + vc.split(";cfo_ttm:")[-1][:200]
                    elif pr.get("cfo_ttm__gap_cause") in JUSTIFIED_CFO:
                        classe = "ausencia_justificada"
                        causa = f"cfo_ttm {pr['cfo_ttm__gap']} {pr['cfo_ttm__gap_cause']} (operando {pr.get('cfo_ttm__gap_operand')}): {JUSTIFIED_CFO[pr['cfo_ttm__gap_cause']]}; motivos {lc.get('reasons')}"
                    else:
                        causa = f"cfo_ttm {pr.get('cfo_ttm__gap')} {pr.get('cfo_ttm__gap_cause')}; motivos {lc.get('reasons')}"
                elif var == "revenue_growth_pct":
                    g = lin_get(cid, ref, "revenue_ytd_yoy_same_doc") or {}
                    cur = lin_get(cid, ref, "revenue_ytd_same_doc") or {}
                    pri = lin_get(cid, ref, "revenue_ytd_same_doc_prior_year") or {}
                    doc = r.get("revenue_growth_document") or r.get("observation_document")
                    y = int(ref[:4]); pstart, pend = f"{y - 1}-01-01", f"{y - 1}{ref[4:]}"
                    used = cur.get("source_consolidated")
                    other = None if used is None else rev_cell(doc, not used, pstart, pend)
                    other_cur = None if used is None else rev_cell(doc, not used, f"{y}-01-01", ref)
                    reasons = g.get("reasons") or []
                    if "nonpositive_denominator" in reasons:
                        if (cur.get("value") or 0) == 0:
                            classe, causa = "ausencia_justificada", "receita do período publicada como zero (crescimento indefinido)"
                        elif other not in (None, 0.0):
                            fmt = lambda v: "n/d" if v is None else f"{v:,.0f}"
                            eq = other_cur is not None and cur.get("value") is not None and b3_equal(cur["value"], other_cur, doc_scale(doc))
                            base_txt = (f"transição de escopo: comparativo zero no escopo usado ({'consolidado' if used else 'individual'}) e {fmt(other)} no outro escopo do mesmo documento "
                                        f"(atual no outro escopo {fmt(other_cur)} contra {fmt(cur.get('value'))}); a B11 não se aplica (o documento do ano anterior não tem o escopo usado) "
                                        "e o catálogo B3 só cobre TTM somados (roa, giro, FCO), não o crescimento do mesmo documento")
                            if eq:
                                classe = "erro_para_v16"
                                causa = (base_txt + f"; o atual é igual nos dois escopos (critério B da B3: até 0,5% ou 4 unidades da escala), então o crescimento do outro escopo "
                                         f"no mesmo documento ({cur['value'] / other - 1:+.2%}) é recuperável estendendo a B3 a revenue_ytd_yoy_same_doc")
                            else:
                                classe = "ausencia_justificada"
                                causa = base_txt + "; o atual difere entre os escopos (equivalência não provada)"
                        else:
                            classe, causa = "ausencia_justificada", "comparativo do ano anterior publicado como zero nos dois escopos (base zero real; a B11 não acha valor não nulo no documento do próprio período)"
                    elif "same_document_window_not_published" in reasons:
                        classe, causa = "ausencia_justificada", "janela do ano anterior não publicada no próprio documento"
                    else:
                        causa = f"motivos {reasons}"
                else:
                    causa = "regressora nula sem tratamento neste script"
                if dfc is not None and var == "cfo_assets_pct":
                    pass
                classes.append(classe)
                casos.append({"rotulo": label, "company_id": cid, "tipo": "linha_base_regressora_nula", "formation_date": str(r["formation_date"])[:10], "reference_date": ref,
                              "variavel": var, "causa": causa, "classe": classe})
        # item (a): FCO que combina métodos do DFC num escopo excluído
        if dfc is not None:
            for r in dfc.filter(pl.col("company_id") == cid).iter_rows(named=True):
                if in_focus(r["reference_date"], focus):
                    n = b.filter(pl.col("reference_date") == r["reference_date"]).height
                    classes.append("erro_para_v16")
                    casos.append({"rotulo": label, "company_id": cid, "tipo": "linha_base_valor_a_corrigir", "formation_date": "", "reference_date": r["reference_date"],
                                  "variavel": "cfo_assets_pct", "classe": "erro_para_v16",
                                  "causa": f"cfo_ttm soma operandos DFC_MI e DFC_MD num escopo excluído da invariância (falha da exclusão; ver dfc_invariancia.json); {n} linha(s) da base"})
        mine = [c for c in casos if c["company_id"] == cid]
        so_2011 = bool(mine) and all(c["tipo"] == "formacao_excluida_contabil" and c["variavel"] == "missing_or_invalid_feature"
                                     and c["reference_date"] in ("2011-03-31", "2011-06-30", "2011-09-30") for c in mine)
        if "erro_para_v16" in classes:
            classe = "erro_para_v16"
        elif "a_conferir" in classes:
            classe = "a_conferir"
        elif classes and not so_2011:
            classe = "ausencia_justificada"
        else:
            classe = "ok"  # nenhuma lacuna, ou só a ausência estrutural geral das formações de 2011 T1-T3 (sem ativo médio)
        resumo.append({"rotulo": label, "company_id": cid, "nome": names.get(cid), "periodo_em_foco": list(focus) if focus else "todos",
                       "linhas_base_v15_5": b.height, "linhas_base_no_foco": b_focus.height,
                       "linhas_no_foco_com_regressora_ampliada_nula": {v: int(b_focus[v].is_null().sum()) for v in AMPLIADO},
                       "complete_ampliado_falso_no_foco": int((~b_focus["complete_ampliado"]).sum()) if b_focus.height else 0,
                       "formacoes_excluidas_por_causa_contabil_no_foco": exc.height, "casos": sum(1 for c in casos if c["company_id"] == cid), "classe": classe})
        resumo[-1]["so_ausencia_estrutural_2011"] = so_2011

    # varredura da base inteira: crescimento nulo por comparativo zero só no escopo usado, com o atual igual nos dois escopos (B3, critério B)
    rec = []
    for r in g_na.filter((pl.col("revenue_ytd_same_doc_prior_year") == 0) & (pl.col("revenue_ytd_same_doc") > 0)).iter_rows(named=True):
        doc, ref = r["revenue_growth_document"] or r["observation_document"], r["reference_date"]
        y = int(ref[:4]); cur_w, pri_w = (f"{y}-01-01", ref), (f"{y - 1}-01-01", f"{y - 1}{ref[4:]}")
        for used in (True, False):
            cu, pu = rev_cell(doc, used, *cur_w), rev_cell(doc, used, *pri_w)
            co, po = rev_cell(doc, not used, *cur_w), rev_cell(doc, not used, *pri_w)
            if cu is not None and abs(cu - r["revenue_ytd_same_doc"]) <= 1 and pu == 0 and po not in (None, 0.0) and co is not None:
                ok = b3_equal(cu, co, doc_scale(doc))
                others = [c for c in ("cfo_assets_pct", "debt_assets_pct") if r[c] is None]
                mercado_others = [c for c in ("cfo_assets_pct", "debt_assets_pct", "ln_me", "bm", "mom_pct", "beta_capm") if r[c] is None]
                rec.append({"company_id": r["company_id"], "nome": r["name"], "reference_date": ref, "formation_date": str(r["formation_date"])[:10], "documento": doc,
                            "escopo_usado": "consolidado" if used else "individual", "atual_usado": cu, "atual_outro": co, "comparativo_outro": po,
                            "atual_igual_b3": ok, "crescimento_outro_escopo_pct": 100 * (co / po - 1), "crescimento_com_atual_usado_pct": 100 * (cu / po - 1),
                            "entraria_no_ampliado": ok and not others, "entraria_no_mercado": ok and not mercado_others})
                break
    recup = pl.DataFrame(rec, infer_schema_length=None) if rec else pl.DataFrame()
    if rec:
        recup.write_csv(OUT / "reapresentacoes_crescimento_escopo_b3.csv")
    varredura = {"linhas_base_com_crescimento_nulo": g_na.height,
                 "com_comparativo_zero_e_atual_positivo": g_na.filter((pl.col("revenue_ytd_same_doc_prior_year") == 0) & (pl.col("revenue_ytd_same_doc") > 0)).height,
                 "transicao_de_escopo_no_mesmo_documento": len(rec),
                 "atual_igual_nos_dois_escopos_recuperavel": int(recup["atual_igual_b3"].sum()) if rec else 0,
                 "recuperaveis_que_entrariam_no_ampliado": int(recup["entraria_no_ampliado"].sum()) if rec else 0,
                 "recuperaveis_que_entrariam_no_mercado": int(recup["entraria_no_mercado"].sum()) if rec else 0,
                 "companhias_recuperaveis": sorted(set(recup.filter("atual_igual_b3")["company_id"].to_list())) if rec else [],
                 "limite": "janelas do ano civil (início em 1º de janeiro); exercício não civil não é varrido"}
    log("varredura da base (crescimento por transição de escopo):", json.dumps(varredura, ensure_ascii=False))
    pl.DataFrame(casos, infer_schema_length=None).write_csv(OUT / "reapresentacoes_sem_ponte_casos.csv")
    out = {"pergunta": "Lacunas da lista herdada (reapresentação sem ponte, escopo misto ou total ausente) na base v15.5 e sua causa",
           "fonte_da_lista": "PENDENCIAS_PROXIMA_VERSAO.md §4 (texto da v13); o catálogo caso a caso da revisão de ausências v12.3 não está mais no disco",
           "formacoes_2011_t1_t3_missing_or_invalid_feature_todas_as_companhias": geral_2011,
           "ativo_medio_nulo_no_painel_de_formacao_2011_t1_t3": {"nulos": int(form_2011["assets_average"].is_null().sum()), "linhas": form_2011.height},
           "por_classe": {k: sum(1 for r in resumo if r["classe"] == k) for k in ("ok", "ausencia_justificada", "erro_para_v16", "a_conferir")},
           "casos_por_classe": {k: sum(1 for c in casos if c["classe"] == k) for k in ("ausencia_justificada", "erro_para_v16", "a_conferir")},
           "nota_classe_ok": "ok = nenhuma lacuna da companhia/período na base v15.5, ou só a ausência estrutural geral das formações de 2011 T1-T3 (ativo médio sem o ITR de 2010)",
           "varredura_crescimento_transicao_de_escopo_base_inteira": varredura,
           "correcao_crescimento_escopo": ("Estender a regra B3 (data/audits/didatico_v15_20261025/equivalencia_escopo_b3.py, critério B) ao crescimento do mesmo "
                                           "documento (revenue_ytd_yoy_same_doc / revenue_growth_pct): quando o comparativo do ano anterior é zero no escopo usado, "
                                           "o outro escopo do mesmo documento tem comparativo positivo e o acumulado corrente é igual nos dois escopos (0,5% ou 4 "
                                           "unidades), usar o crescimento do outro escopo, com a marca escopo_equivalente_b3; alternativa no motor: na B11 "
                                           "(quarterly_research.zero_comparative_from_prior_document), aceitar o comparativo do outro escopo do mesmo documento "
                                           "sob a mesma condição. É extensão de regra adotada (decisão do pesquisador)."),
           "companhias": resumo}
    (OUT / "reapresentacoes_sem_ponte.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    log(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    for c in casos:
        log(f"{c['rotulo']} | {c['reference_date']} | {c['tipo']} | {c['variavel']} | {c['classe']} | {c['causa']}")


if __name__ == "__main__":
    main()
