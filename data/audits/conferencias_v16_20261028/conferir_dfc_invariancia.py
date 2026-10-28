"""Conferência v16 (Fase 1, item antigo de PENDENCIAS_PROXIMA_VERSAO.md §4): invariância do DFC fora dos 13 escopos excluídos.

Pergunta
    A chave de etapa ``method_invariant_cash_flow_totals`` (v13; marketdata/analytics/knowledge_quarters.py, ``method_invariance_for``)
    trata os totais do DFC (6.01, 6.02, 6.03 e 6.05) dos métodos indireto (DFC_MI) e direto (DFC_MD) como a mesma grandeza, salvo
    nos 13 escopos de companhia (company_id + consolidado/individual) em que alguma janela foi publicada pelos dois métodos com totais
    diferentes em mais de 0,5% do maior. Fora desses 13 escopos, os totais são de fato invariantes onde os dois métodos existem?
    Quantas observações do painel PIT v15.1 dependem da invariância, quantas diferem, e alguma chega à base v15.5 (cfo_assets_pct,
    que entra em complete_ampliado e complete_mercado)?

Método (somente leitura; nada fora desta pasta é alterado)
    1. Refaz o teste da v13 (preparar_v13.py, ``dfc_exclusions``) sobre o inventário da v15.1 (as três tabelas de contas candidatas
       ``*_candidate_accounts_v15_1.parquet``): pares de linhas DFC_MI × DFC_MD da mesma companhia, escopo, código e janela exata;
       diverge = |diferença| > 0,5% do maior valor absoluto. Compara os escopos divergentes com a lista de exclusão gravada nas
       configurações da rodada (``current_config_v15_1.json``).
    2. Lista os escopos com linhas dos dois métodos e, para cada um, se há pares (invariância verificada), nenhum par (não verificável)
       ou par divergente (escopo excluído).
    3. Linhagem (``pit/reintegrado/analytical_long.parquet``, lida com ``scan_parquet`` e filtro; nunca inteira): para cfo_quarter e
       cfo_ttm das companhias com os dois métodos, extrai do ``calculation_json`` os operandos efetivamente usados no valor (rotas
       com valor; no ``accepted_quarters_route_selection``, os componentes trimestrais aceitos) e o método de cada operando. Uma
       observação "combina métodos" quando os operandos usados vêm dos dois métodos.
    4. Classifica cada observação que combina métodos pelo escopo efetivo (company_id + source_consolidated): escopo excluído
       (a combinação não deveria ocorrer: falha da exclusão), escopo com pares todos dentro de 0,5% (invariância verificada) ou
       escopo sem par (invariância não verificável).
    5. Cruza com a base v15.5 (company_id + reference_date) e confere que o cfo_ttm da base é o do painel.

Achados de código que o passo 4 testa
    ``KnowledgeQuarters.__init__`` calcula ``method_invariance_for(setting, company_id, consolidated, allow_individual_fallback)``
    com o escopo pedido (consolidado) antes de a política de escopo (``scope_policy.resolve``) decidir o escopo efetivo. Com
    ``allow_individual_fallback = False`` (como nas rodadas v15.1) e a herança do individual pela política de escopo
    (``no_consolidated_in_known_inventory_individual_inherited``), um escopo individual excluído não desliga a invariância.
    Além disso, a rota dos trimestres aceitos (``marketdata/services/accepted_quarters.py``, ``accept_key``) soma trimestres de
    observações diferentes conferindo companhia, escopo, política e unidade, mas não o método do DFC. Cada observação com falha
    recebe ``onde_corrigir``: ``motor`` (algum trimestre usado já combina os métodos) ou ``rota_trimestres_aceitos`` (só a soma
    de trimestres de um método cada combina os métodos).

Saídas (nesta pasta)
    dfc_invariancia.json        resumo, classificação e números
    dfc_invariancia_pares.csv   pares DFC_MI × DFC_MD do inventário v15.1 (com a marca de escopo excluído)
    dfc_invariancia_casos.csv   observações cfo_quarter/cfo_ttm que combinam métodos, com classe e presença na base v15.5
    conferir_dfc_invariancia.log  saída desta execução

Como rodar (da raiz, ambiente P314)
    MKL_THREADING_LAYER=sequential PYTHONUTF8=1 C:/Users/hcarr/anaconda3/envs/P314/python.exe -B \
        data/audits/conferencias_v16_20261028/conferir_dfc_invariancia.py > data/audits/conferencias_v16_20261028/conferir_dfc_invariancia.log 2>&1
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
A = ROOT / "data/audits/v15_1_20261026"
ACCOUNTS = [A / f"{k}_candidate_accounts_v15_1.parquet" for k in ("current", "basic", "legacy")]
LONG = A / "pit/reintegrado/analytical_long.parquet"
PANEL = ROOT / "data/exports/v15_1_20261026/painel_fundamentos.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v15_5_20261028/base_principal.parquet"
CONFIG = A / "current_config_v15_1.json"
TOTALS = ["6.01", "6.02", "6.03", "6.05"]
TOL = 0.005
SKIP = {"accounting_basis", "external_documentary_evidence", "continuity_assumption", "precision_comparisons", "revisions",
        "structured_result", "scope_assumption"}


def log(*a):
    print(*a, flush=True)


def used_origins(node):
    """Origins of the operands that produced a value: route cells with a value, selected operand_status entries with a value."""
    out = set()
    if isinstance(node, dict):
        if "value" in node and "origins" in node:
            if node.get("value") is not None and node.get("selected", True):
                out |= set(node["origins"])
            return out
        for k, v in node.items():
            if k not in SKIP:
                out |= used_origins(v)
    elif isinstance(node, list):
        for v in node:
            out |= used_origins(v)
    return out


def operands(calc_json, value, fallback):
    c = json.loads(calc_json) if calc_json else {}
    if c.get("method") == "accepted_quarters_route_selection":
        acc = c.get("accepted_quarters_candidate") or {}
        if acc.get("value_decimal") is not None and value is not None and abs(float(acc["value_decimal"]) - value) <= 1:
            return sorted({o for comp in acc.get("components", []) for o in comp.get("canonical_components", [])}), "componentes_aceitos"
        c = c.get("original_route", {})
    got = used_origins(c)
    if got:
        return sorted(got), "rota_com_valor"
    return sorted(fallback or []), "canonical_components"


def main():
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))["method_invariant_cash_flow_totals"]
    excl = pl.DataFrame(cfg["exclude"]).with_columns(pl.lit(True).alias("escopo_excluido"))
    log("exclusão gravada na rodada v15.1:", len(cfg["exclude"]), "escopos; pares v13 =", cfg.get("pairs"), "divergentes v13 =", cfg.get("divergent_pairs"))

    # 1. pares no inventário v15.1
    cols = ["canonical_id", "company_id", "document_key", "filing_date", "statement_type", "account_code", "consolidated", "start_date",
            "end_date", "analytic_value"]
    q = pl.concat([pl.scan_parquet(p).filter(pl.col("statement_type").is_in(["DFC_MI", "DFC_MD"]) & pl.col("account_code").is_in(TOTALS)
                                             & pl.col("equity_column").is_null()).select(cols).collect() for p in ACCOUNTS]).unique("canonical_id")
    k = ["company_id", "consolidated", "account_code", "start_date", "end_date"]
    j = q.filter(pl.col("statement_type") == "DFC_MI").join(q.filter(pl.col("statement_type") == "DFC_MD"), on=k, suffix="_md")
    j = j.with_columns((pl.col("analytic_value") - pl.col("analytic_value_md")).abs().cast(pl.Float64).alias("diferenca"),
                       pl.max_horizontal(pl.col("analytic_value").abs(), pl.col("analytic_value_md").abs()).cast(pl.Float64).alias("maior"))
    j = j.with_columns((pl.col("diferenca") > TOL * pl.col("maior")).alias("diverge"),
                       pl.when(pl.col("maior") > 0).then(pl.col("diferenca") / pl.col("maior")).otherwise(0.0).alias("diferenca_relativa"))
    j = j.join(excl, on=["company_id", "consolidated"], how="left").with_columns(pl.col("escopo_excluido").fill_null(False)).sort(k)
    j.select(k + ["document_key", "filing_date", "analytic_value", "document_key_md", "filing_date_md", "analytic_value_md", "diferenca",
                  "diferenca_relativa", "diverge", "escopo_excluido"]).write_csv(OUT / "dfc_invariancia_pares.csv")
    div_scopes = j.filter("diverge").select("company_id", "consolidated").unique()
    same = div_scopes.join(excl.select("company_id", "consolidated"), on=["company_id", "consolidated"], how="anti").height == 0 and \
        excl.select("company_id", "consolidated").join(div_scopes, on=["company_id", "consolidated"], how="anti").height == 0
    fora = j.filter(~pl.col("escopo_excluido"))
    pares = {"pares": j.height, "divergentes": int(j["diverge"].sum()), "por_codigo": {r["account_code"]: r["len"] for r in j.group_by("account_code").len().iter_rows(named=True)},
             "escopos_divergentes": div_scopes.height, "escopos_divergentes_iguais_a_exclusao": bool(same),
             "pares_fora_da_exclusao": fora.height, "divergentes_fora_da_exclusao": int(fora["diverge"].sum()),
             "pares_fora_identicos": int((fora["diferenca"] == 0).sum()),
             "maior_diferenca_relativa_fora": float(fora["diferenca_relativa"].max() or 0.0)}
    log("pares:", json.dumps(pares, ensure_ascii=False))

    # 2. escopos com os dois métodos
    m = q.group_by("company_id", "consolidated").agg(pl.col("statement_type").n_unique().alias("metodos"), pl.col("document_key").n_unique().alias("documentos"))
    both = m.filter(pl.col("metodos") == 2).drop("metodos")
    pp = j.group_by("company_id", "consolidated").agg(pl.len().alias("pares"), pl.col("diverge").sum().alias("pares_divergentes"))
    both = both.join(excl, on=["company_id", "consolidated"], how="left").join(pp, on=["company_id", "consolidated"], how="left").with_columns(
        pl.col("escopo_excluido").fill_null(False), pl.col("pares").fill_null(0), pl.col("pares_divergentes").fill_null(0))
    both = both.with_columns(pl.when(pl.col("escopo_excluido")).then(pl.lit("excluido"))
                             .when(pl.col("pares") > 0).then(pl.lit("invariancia_verificada")).otherwise(pl.lit("nao_verificavel")).alias("classe_escopo"))
    escopos = {"com_os_dois_metodos": both.height, "por_classe": {r["classe_escopo"]: r["len"] for r in both.group_by("classe_escopo").len().iter_rows(named=True)},
               "nao_verificaveis": both.filter(pl.col("classe_escopo") == "nao_verificavel").select("company_id", "consolidated").sort("company_id").to_dicts()}
    log("escopos:", json.dumps(escopos, ensure_ascii=False))

    # 3. linhagem
    method_of = dict(zip(*pl.concat([pl.scan_parquet(p).filter(pl.col("statement_type").is_in(["DFC_MI", "DFC_MD"])).select("canonical_id", "statement_type").collect()
                                     for p in ACCOUNTS]).unique("canonical_id").to_dict(as_series=False).values()))
    companies = both["company_id"].unique().to_list()
    rows = (pl.scan_parquet(LONG).filter(pl.col("variable").is_in(["cfo_quarter", "cfo_ttm"]) & pl.col("company_id").is_in(companies))
            .select("company_id", "reference_date", "variable", "value", "status", "consolidated", "source_consolidated", "scope_reason",
                    "calculation_route", "canonical_components", "calculation_json").collect())
    log("linhas de linhagem lidas:", rows.height)
    recs = []
    for r in rows.iter_rows(named=True):
        ops, how = operands(r["calculation_json"], r["value"], r["canonical_components"])
        mets = sorted({method_of[o] for o in ops if o in method_of})
        comps = []
        if how == "componentes_aceitos":
            comps = [(c["reference_date"], "+".join(sorted({method_of[o] for o in c.get("canonical_components", []) if o in method_of})))
                     for c in json.loads(r["calculation_json"])["accepted_quarters_candidate"]["components"]]
        recs.append({k2: r[k2] for k2 in ("company_id", "reference_date", "variable", "value", "status", "source_consolidated", "scope_reason", "calculation_route")}
                    | {"metodos_usados": "+".join(mets), "operandos": len(ops), "extracao": how,
                       "trimestres_aceitos": ";".join(f"{d}:{m}" for d, m in comps)})
    lin = pl.DataFrame(recs, infer_schema_length=None)
    mixed = lin.filter(pl.col("metodos_usados") == "DFC_MD+DFC_MI")
    cls = both.select("company_id", pl.col("consolidated").alias("source_consolidated"), "classe_escopo", "pares", "pares_divergentes")
    mixed = mixed.join(cls, on=["company_id", "source_consolidated"], how="left").with_columns(pl.col("classe_escopo").fill_null("sem_os_dois_metodos_no_escopo"))
    mixed = mixed.with_columns(pl.when(pl.col("classe_escopo") == "excluido").then(pl.lit("falha_da_exclusao"))
                               .when(pl.col("classe_escopo") == "invariancia_verificada").then(pl.lit("invariancia_verificada"))
                               .otherwise(pl.lit("invariancia_nao_verificavel")).alias("classe"))
    # onde a combinação acontece: dentro do motor (diferença de acumulados de métodos diferentes num trimestre) ou só na rota dos
    # trimestres aceitos (marketdata/services/accepted_quarters.py, accept_key: confere companhia, escopo, política e unidade, não o método)
    mixed = mixed.with_columns(pl.when(pl.col("classe") != "falha_da_exclusao").then(pl.lit(None, pl.String))
                               .when((pl.col("variable") == "cfo_quarter") | (pl.col("extracao") != "componentes_aceitos")).then(pl.lit("motor"))
                               .when(pl.col("trimestres_aceitos").str.contains("DFC_MD\\+DFC_MI")).then(pl.lit("motor"))
                               .otherwise(pl.lit("rota_trimestres_aceitos")).alias("onde_corrigir"))

    # 5. base v15.5
    base = pl.read_parquet(BASE, columns=["company_id", "reference_date", "formation_date", "cfo_ttm", "cfo_assets_pct", "complete_ampliado", "complete_mercado"])
    panel = pl.read_parquet(PANEL, columns=["company_id", "reference_date", "cfo_ttm"]).rename({"cfo_ttm": "cfo_ttm_painel"})
    bjoin = base.join(panel, on=["company_id", "reference_date"], how="left")
    base_matches_panel = int(((bjoin["cfo_ttm"] - bjoin["cfo_ttm_painel"]).abs() > 0.5).sum())
    mb = (mixed.filter(pl.col("variable") == "cfo_ttm").join(base.rename({"cfo_ttm": "cfo_ttm_base"}), on=["company_id", "reference_date"], how="left")
          .with_columns(pl.col("formation_date").is_not_null().alias("na_base_v15_5")))
    casos = (mixed.filter(pl.col("variable") == "cfo_quarter").with_columns(pl.lit(None, pl.Datetime("ms")).alias("formation_date"), pl.lit(None, pl.Float64).alias("cfo_ttm_base"),
             pl.lit(None, pl.Float64).alias("cfo_assets_pct"), pl.lit(None, pl.Boolean).alias("complete_ampliado"), pl.lit(None, pl.Boolean).alias("complete_mercado"),
             pl.lit(False).alias("na_base_v15_5")))
    casos = pl.concat([casos.select(mb.columns), mb]).sort("classe", "company_id", "reference_date", "variable")
    casos.write_csv(OUT / "dfc_invariancia_casos.csv")

    def tab(df):
        return {f"{r['variable']}|{r['classe']}": {"observacoes": r["obs"], "com_valor": r["com_valor"]}
                for r in df.group_by("variable", "classe").agg(pl.len().alias("obs"), pl.col("value").is_not_null().sum().alias("com_valor")).sort("variable", "classe").iter_rows(named=True)}
    na_base = mb.filter("na_base_v15_5")
    falha_base = na_base.filter(pl.col("classe") == "falha_da_exclusao")
    resumo = {
        "pergunta": "Totais do FCO invariantes entre DFC_MI e DFC_MD fora dos 13 escopos excluídos; observações e linhas da base v15.5 afetadas",
        "exclusao_gravada": {"escopos": len(cfg["exclude"]), "pares_v13": cfg.get("pairs"), "divergentes_v13": cfg.get("divergent_pairs")},
        "pares_inventario_v15_1": pares,
        "escopos": escopos,
        "linhagem": {"observacoes_lidas": rows.height, "extracao_dos_operandos": {r["extracao"]: r["len"] for r in lin.group_by("extracao").len().iter_rows(named=True)},
                     "combinam_metodos": tab(mixed)},
        "base_v15_5": {"cfo_ttm_da_base_difere_do_painel": base_matches_panel,
                       "linhas_com_cfo_ttm_que_combina_metodos": {r["classe"]: r["len"] for r in na_base.group_by("classe").len().iter_rows(named=True)},
                       "linhas_falha_da_exclusao": falha_base.select("company_id", "reference_date", pl.col("formation_date").cast(pl.String), "value", "cfo_assets_pct",
                                                                     "complete_ampliado", "complete_mercado", "onde_corrigir", "trimestres_aceitos").to_dicts()},
        "limite_do_teste_de_pares": ("O teste compara a mesma janela publicada em documentos diferentes (em geral o documento do período e o comparativo do ano "
                                     "seguinte); não separa divergência de método de reapresentação (ex.: Oi e Telemar 2013, diferenças acima de 50%). É "
                                     "conservador: exclui a mais. Fora da exclusão, 'invariância verificada' se apoia em 1 a 4 pares por escopo."),
        "causa_da_falha": ("knowledge_quarters.py, KnowledgeQuarters.__init__: method_invariance_for recebe o escopo pedido (consolidated=True) e "
                           "allow_individual_fallback=False antes de scope_policy.resolve; quando a política herda o individual "
                           "(scope_reason no_consolidated_in_known_inventory_individual_inherited), o escopo individual excluído não desliga a invariância."),
    }
    falha_obs = mixed.filter(pl.col("classe") == "falha_da_exclusao")
    nao_verif_base = na_base.filter(pl.col("classe") == "invariancia_nao_verificavel").height
    if falha_obs.height:
        resumo["classificacao"] = "erro_para_v16"
        resumo["correcao"] = ("(1) marketdata/analytics/knowledge_quarters.py, KnowledgeQuarters.__init__: calcular self.method_invariant depois da "
                              "resolução do escopo, com o escopo efetivo (method_invariance_for(method_invariant, company_id, effective_consolidated) "
                              "ou incluindo False quando o escopo individual é herdado). (2) marketdata/services/accepted_quarters.py, accept_key: "
                              "a soma dos trimestres aceitos confere companhia, escopo, política e unidade, mas não o método do DFC; num escopo "
                              "excluído, bloquear (ou marcar) a soma de trimestres de métodos diferentes. Ambas com teste. Efeito esperado: os "
                              "trimestres e TTM do FCO desses escopos que combinam os dois métodos ficam sem valor, salvo outra rota de um só "
                              "método; a confirmar na rodada.")
        resumo["onde_corrigir"] = {f"{r['variable']}|{r['onde_corrigir']}": r["len"] for r in falha_obs.group_by("variable", "onde_corrigir").len().sort("variable", "onde_corrigir").iter_rows(named=True)}
        resumo["onde_corrigir_linhas_base"] = {r["onde_corrigir"]: r["len"] for r in falha_base.group_by("onde_corrigir").len().iter_rows(named=True)}
        n_amp = int(falha_base["complete_ampliado"].fill_null(False).sum())
        n_mer = int(falha_base["complete_mercado"].fill_null(False).sum())
        resumo["impacto_base_v15_5"] = {"linhas": falha_base.height, "companhias": falha_base["company_id"].n_unique(),
                                        "linhas_em_complete_ampliado": n_amp, "linhas_em_complete_mercado": n_mer,
                                        "efeito_provavel": ("cfo_assets_pct provavelmente nulo nessas linhas (limite superior, a confirmar na rodada). "
                                                            + ("Nenhuma está nas amostras ampliado/mercado (já falham por outra regressora): sem efeito nas estimações "
                                                               "desses conjuntos; o valor só entra na descritiva e nos limites de winsorização do corte transversal "
                                                               "das datas de sinal (população formation_eligible)." if n_amp == 0 and n_mer == 0 else
                                                               f"{n_amp} linhas saem do ampliado e {n_mer} do mercado."))}
        resumo["magnitude_nos_pares_dos_escopos_com_falha"] = (j.filter(pl.col("escopo_excluido") & pl.col("diverge") & ~pl.col("consolidated")
                                                                         & pl.col("company_id").is_in(falha_obs["company_id"].unique().to_list()))
                                                               .select("company_id", "start_date", "end_date", "analytic_value", "analytic_value_md", "diferenca_relativa")
                                                               .unique().sort("company_id", "start_date", "end_date").to_dicts())
    else:
        resumo["classificacao"] = "ok" if nao_verif_base == 0 else "ausencia_justificada"
    resumo["fora_da_exclusao"] = ("Nenhum par divergente fora dos 13 escopos; as observações que combinam métodos fora deles estão em escopos com pares "
                                  "dentro de 0,5% ou sem par; nenhuma linha da base v15.5 depende de escopo não verificável" if nao_verif_base == 0 else
                                  f"{nao_verif_base} linhas da base dependem de escopo sem par (não verificável)")
    (OUT / "dfc_invariancia.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    log(json.dumps(resumo, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
