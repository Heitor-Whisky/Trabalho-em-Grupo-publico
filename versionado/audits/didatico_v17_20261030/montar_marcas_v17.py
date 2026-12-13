"""Marcas por linha da base v17: as camadas da v16 (data/audits/didatico_v16_20261028/montar_marcas_v16.py: v15, v15.2, v15.3 e a marca
janela_apos_cancelamento_registro da Rumo Logística) sobre a formação v17, a trilha PIT v17 e as revisões conhecidas v17, mais as marcas novas da v17:
- cfo_ponte_substituida: a demonstração da linha tem o FCO trocado pela ponte (nível 1 de niveis_fco_v17.csv); cfo_ponte_na: o FCO ficou NA (nível 2);
- ttm_rotas_divergentes: alguma das 1.503 células de TTM em que a soma aceita preenche rotas que divergem. Predicado do agente em
  data/audits/revisao_geral_v16_2_20261030/agentes/motor/p6.py (rota sum_four_accepted_observation_quarters, alerta existing_ttm_scope_or_conflict_requires_resolution
  e comparison conflict no calculation_json), refeito na trilha v17. Controle: na trilha v16.2 o mesmo predicado tem de dar as 1.503. A marca vale por demonstração,
  com as 5 variáveis da contagem: nenhuma célula é de cfo_ttm, e net_income_owners_ttm e ebit_ttm não entram em regressora (contagem por variável no resumo);
- capitalizacao_v17_corrigida: as 77 linhas de correcoes_capitalizacao_v17.csv;
- sucessao_v17: linha de um dos 5 sucessores cujo beta usa meses da antecessora.
Trava contra as marcas da v16.2: colunas as mesmas mais NEW_MARKS; as chaves das duas só diferem em companhia com mudança documentada; as marcas fixas iguais nas
linhas comuns; sinal_mercado_ajustado muda só em célula aceita pela trava da formação; as outras, só em companhia de allowed_changes, sucessora (SUCCESSORS) ou
de correção de retorno da v17.
Executar da raiz, depois de revisoes_conhecidas_v17.py: python data/audits/didatico_v17_20261030/montar_marcas_v17.py
Saídas: marcas_v17.csv e resumo_marcas_v17.json nesta pasta.
"""
import json

import polars as pl

from _v17 import CAPITALIZATION, D162, FORMATION, FORMATION_DIR, O, PIT, PIT_V162, RELEASE, RUMO, RUMO_CANCELLATION, SUCCESSORS_V17, load

from marketdata.utils.files import compute_file_sha256

K = load("data/audits/didatico_v16_20261028/montar_marcas_v16.py")
K.O, K.FORMATION, K.PIT = O, FORMATION, PIT
FK = K.FK
PK = ["company_id", "reference_date"]
OLD = D162 / "marcas_v16_2.csv"
SUCCESSORS = K.SUCCESSORS | set(SUCCESSORS_V17)
NEW_MARKS = ["cfo_ponte_substituida", "cfo_ponte_na", "ttm_rotas_divergentes", "capitalizacao_v17_corrigida", "sucessao_v17"]
EXPECTED = {"cfo_ponte_substituida": 32, "cfo_ponte_na": 12, "capitalizacao_v17_corrigida": 77}  # demonstrações (FCO) e linhas (capitalização)
CONFLICT_CELLS_V16_2 = 1503
ROUTE, WARNING, CONFLICT = "sum_four_accepted_observation_quarters", "existing_ttm_scope_or_conflict_requires_resolution", '"comparison": "conflict"'
TTM_VARIABLES = ["revenue_ttm", "ebit_ttm", "cfo_ttm", "net_income_total_ttm", "net_income_owners_ttm"]
SIGNAL_CELLS = FORMATION_DIR / "trava/painel_formacao/trava_mestra_celulas.csv"
RETURN_WINDOWS = FORMATION_DIR / "correcoes_retorno_v17_novas.csv"


def conflict_cells(path):
    c = pl.col("calculation_json")
    return (pl.scan_parquet(path).filter((pl.col("calculation_route") == ROUTE) & pl.col("variable").is_in(TTM_VARIABLES)
                                         & pl.col("calculation_warnings").list.contains(WARNING) & c.str.contains(CONFLICT, literal=True))
            .select("company_id", pl.col("reference_date").cast(pl.String).str.slice(0, 10), "variable").collect(engine="streaming"))


def layer_v15_2(marks):
    """The v16 layer, reading this folder's known revisions (v17)."""
    hits = (pl.read_csv(O / "revisoes_conhecidas_por_linha_v17.csv", infer_schema_length=0).select(FK).unique()
            .with_columns(pl.lit("true").alias("revisao_conhecida_nao_usada")))
    if hits.join(marks, on=FK, how="anti").height:
        raise SystemExit("revisão conhecida fora da tabela de marcas")
    return marks.join(hits, on=FK, how="left").with_columns(
        pl.when(pl.col("formation_date").str.starts_with("2011")).then(pl.lit("true")).otherwise(pl.lit("false")).alias("formacao_2011"),
        pl.col("revisao_conhecida_nao_usada").fill_null("false"))


def marked(formation, keys, on, name):
    hit = formation.join(keys.select(on).unique(), on=on, how="semi").select(FK).unique()
    return hit.with_columns(pl.lit("true").alias(name))


def layer_v17(marks):
    f = pl.read_parquet(FORMATION, columns=FK + ["reference_date", "beta_months_predecessor", "beta_months_previous_selection"]).with_columns(
        pl.col(c).cast(pl.String).str.slice(0, 10) for c in ("formation_date", "reference_date"))
    levels = pl.read_csv(O / "niveis_fco_v17.csv", infer_schema_length=0)
    manifest = json.loads((CAPITALIZATION / "manifest.json").read_text("utf8"))
    log = CAPITALIZATION / "correcoes_capitalizacao_v17.csv"
    if compute_file_sha256(log) != manifest["saida_sha256"][log.name]:
        raise SystemExit("correções da capitalização v17 diferentes das do manifesto (sha256)")
    capitalization = pl.read_csv(log, infer_schema_length=0).select(FK)
    control = conflict_cells(PIT_V162)
    if control.height != CONFLICT_CELLS_V16_2:
        raise SystemExit(f"o predicado das rotas divergentes deu {control.height} células na trilha v16.2, esperadas {CONFLICT_CELLS_V16_2}")
    conflicts = conflict_cells(PIT)
    keys = {"cfo_ponte_substituida": (levels.filter(pl.col("nivel") == "1"), PK), "cfo_ponte_na": (levels.filter(pl.col("nivel") == "2"), PK),
            "ttm_rotas_divergentes": (conflicts, PK), "capitalizacao_v17_corrigida": (capitalization, FK)}
    summary = {}
    for name, (frame, on) in keys.items():
        lost = frame.select(on).unique().join(f, on=on, how="anti").height
        if name in EXPECTED and (frame.select(on).unique().height != EXPECTED[name] or lost):
            raise SystemExit(f"{name}: {frame.select(on).unique().height} chaves, {lost} sem linha na formação; esperadas {EXPECTED[name]}")
        hit = marked(f, frame, on, name)
        summary[name] = {"linhas_da_formacao": hit.height, "chaves": frame.select(on).unique().height, "chaves_sem_linha_na_formacao": lost}
        marks = marks.join(hit, on=FK, how="left").with_columns(pl.col(name).fill_null("false"))
    user = (pl.col("company_id").is_in(SUCCESSORS_V17) & ((pl.col("beta_months_predecessor").fill_null(0) > 0) | (pl.col("beta_months_previous_selection").fill_null(0) > 0)))
    hit = f.filter(user).select(FK).with_columns(pl.lit("true").alias("sucessao_v17"))
    summary["sucessao_v17"] = {"linhas_da_formacao": hit.height, "companhias": hit["company_id"].n_unique()}
    marks = marks.join(hit, on=FK, how="left").with_columns(pl.col("sucessao_v17").fill_null("false"))
    summary["ttm_rotas_divergentes"] |= {"celulas_v16_2": control.height, "celulas_v17": conflicts.height,
                                         "por_variavel_v17": dict(sorted(conflicts.group_by("variable").len().iter_rows())),
                                         "por_variavel_v16_2": dict(sorted(control.group_by("variable").len().iter_rows()))}
    return marks, summary


def main():
    marks, s15 = K.layer_v15()
    marks = layer_v15_2(marks)
    marks, s153 = K.layer_v15_3(marks)
    after = (pl.col("company_id") == RUMO) & (pl.col("formation_date") > RUMO_CANCELLATION)
    marks = marks.with_columns(pl.when(after).then(pl.lit("true")).otherwise(pl.col("janela_apos_cancelamento_registro"))
                               .alias("janela_apos_cancelamento_registro"))
    marks, s17 = layer_v17(marks)
    old = pl.read_csv(OLD, infer_schema_length=0)
    if marks.columns != old.columns + NEW_MARKS:
        raise SystemExit(f"colunas das marcas diferentes das da v16.2 mais as novas: {set(marks.columns) ^ set(old.columns + NEW_MARKS)}")
    allowed = set(json.loads(RELEASE.read_text("utf8"))["allowed_changes"])
    corrected = set(pl.read_csv(RETURN_WINDOWS, infer_schema_length=0)["company_id"])
    companies = sorted(allowed | SUCCESSORS | corrected)
    moved = pl.concat([marks.select(FK).join(old.select(FK), on=FK, how="anti"), old.select(FK).join(marks.select(FK), on=FK, how="anti")])
    if moved.filter(~pl.col("company_id").is_in(sorted(allowed))).height:
        raise SystemExit(f"chaves das marcas mudam fora de allowed_changes: {moved.rows()[:10]}")
    cells = pl.read_csv(SIGNAL_CELLS, infer_schema_length=0).filter((pl.col("coluna") == "signal_adjusted") & pl.col("situacao").is_in(["com_causa"])).select(FK).unique()
    j = old.join(marks, on=FK, suffix="__v17")
    changes, bad = {}, []
    for c in [c for c in old.columns if c not in FK]:
        d = j.filter(pl.col(c) != pl.col(c + "__v17"))
        if not d.height:
            continue
        changes[c] = {"linhas": d.height, "companhias": sorted(d["company_id"].unique().to_list())}
        if c in K.FIXED:
            bad += [f"{c}|{r[0]}|{r[1]}" for r in d.select(FK).rows()]
        elif c in K.MARKET:
            bad += [f"{c}|{r[0]}|{r[1]}" for r in d.select(FK).join(cells, on=FK, how="anti").rows()]
        else:
            bad += [f"{c}|{r[0]}|{r[1]}" for r in d.filter(~pl.col("company_id").is_in(companies)).select(FK).rows()]
    marks.sort(FK).write_csv(O / "marcas_v17.csv")
    res = {"linhas": marks.height, "linhas_v16_2": old.height, "chaves_que_mudam": moved.rows()[:50], "marcas_novas": s17, "mudancas_nas_linhas_da_v16_2": changes, "sem_causa": bad[:50],
           "camada_v15": {k: v for k, v in s15.items() if k not in ("inputs", "code_sha256")}, "camada_v15_3": {k: v for k, v in s153.items() if k != "linhas_marcadas"}}
    (O / "resumo_marcas_v17.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8", newline="\n")
    print(json.dumps({k: v for k, v in res.items() if not k.startswith("camada")}, ensure_ascii=False, default=str))
    if bad:
        raise SystemExit(f"{len(bad)} marcas mudam sem causa (resumo_marcas_v17.json)")


if __name__ == "__main__":
    main()
