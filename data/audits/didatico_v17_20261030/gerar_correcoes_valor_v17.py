"""Correções de valor da base v17: as da v16 mais as do FCO, pela regra dos três níveis do pesquisador (curadoria/DECISOES_PESQUISADOR.md), e as duas de
giro da curadoria de receita negativa.

Executar da raiz: python data/audits/didatico_v17_20261030/gerar_correcoes_valor_v17.py
Com --conferir-painel, depois do release-panel v17, confere também os valores contra o painel v17 (a corrente da cadeia).
Fonte: curadoria/fco/decisoes.csv e medicao_substituicao.csv (67 linhas, uma por demonstração):
1. action=documented_value, 32 linhas: a ponte confere com o reapresentado, com erro de até TOLERANCE_PP (1,5 pp do ativo). new_value = ponte em cfo_ttm e
   ponte / assets_average em cfo_assets_ttm, sobre o mesmo denominador do painel;
2. action=na, 12 linhas: as demais das classes de reclassificação, TTM errado, sem prova e comparativo reapresentado, em que nenhum valor conhecido na data
   está certo (a linha sem reapresentado conta aqui: a ponte não foi validada);
3. nenhuma linha nos 20 falsos positivos (falso_positivo_ponte) e nas 3 da AGRO3: 23 linhas ficam como estão.
Colunas derivadas do FCO. As features leem só cfo_assets_ttm, e o Gretl e a base exportam cfo_ttm; por isso as duas variáveis recebem correção, como nas da v11 e
da v16. fcf_ttm, fcf e cfo_ttm_yoy* existem no painel da formação, mas nenhuma regressora, cenário ou exportação da base os lê: ficam como estão em
observacoes_auditadas, e isso é registrado em colunas_derivadas no JSON. FCO do ano seguinte: cfo_ttm_prior_year_at_current_cutoff também não é lido.
Giro (curadoria/fco/receita_negativa.csv, decisao asset_turnover_na): AES Tietê 2016-06-30 e Gafisa 2017-09-30 ficam NA em asset_turnover_ttm. A decisão é anterior
ao ponto de parada e nenhuma linha das contagens 32, 12 e 23 muda por ela.
Saídas: correcoes_valor_v17.csv (o insumo da base), correcoes_valor_v17_antes_ponte.csv (as mesmas sem o FCO, insumo da base paralela do cenário
sem_cfo_ponte), niveis_fco_v17.csv (a classificação das 67 linhas, que as marcas leem) e correcoes_valor_v17.json. Falha se as contagens divergirem, se uma
chave se repetir ou se uma correção casar com uma das da v16.
"""
import json
import sys
from pathlib import Path

import polars as pl

from _v17 import CURADORIA, D16, O, PANEL, ROOT

from marketdata.utils.files import compute_file_sha256

FCO = CURADORIA / "fco"
SOURCES = [D16 / "correcoes_valor_v16.csv", FCO / "decisoes.csv", FCO / "medicao_substituicao.csv", FCO / "receita_negativa.csv"]
KEY = ["company_id", "reference_date", "variable"]
TOLERANCE_PP = 1.5
EXPECTED = {1: 32, 2: 12, 3: 23}
EXPECTED_CLASSES = {"reclassificacao_real": 35, "falso_positivo_ponte": 20, "sem_prova": 9, "ttm_errado": 2, "comparativo_reapresentado": 1}
AGRO3, FALSE_POSITIVE = "AGRO3", "falso_positivo_ponte"
REASON_1 = ("TTM do FCO soma trimestres de bases diferentes depois de uma reclassificação do DFC; vale a ponte em base única (exercício anterior + acumulado corrente - "
            "comparativo do mesmo documento), que confere com o reapresentado (regra dos três níveis, decisão do pesquisador de 30/10/2026)")
REASON_2 = ("TTM do FCO com bases diferentes e sem valor conhecido na data que confira com o reapresentado (regra dos três níveis, decisão do pesquisador de 30/10/2026)")
REASON_GIRO = "TTM de receita mistura bases (receita TTM negativa como artefato, D2); giro sem significado econômico"


def levels():
    """The 67 rows with their level: the error against the restated value decides between 1 and 2; class and ticker decide 3."""
    d = pl.read_csv(FCO / "decisoes.csv", infer_schema_length=0)
    m = pl.read_csv(FCO / "medicao_substituicao.csv", infer_schema_length=0).select("company_id", "reference_date", "cfo_ttm_restated", "assets_average", "erro_atual_pp", "erro_ponte_pp")
    x = d.join(m, on=["company_id", "reference_date"], how="left", validate="1:1")
    if x.height != d.height or x["assets_average"].null_count():
        raise SystemExit("decisoes.csv e medicao_substituicao.csv com chaves diferentes")
    x = x.with_columns(pl.col(c).cast(pl.Float64, strict=False) for c in ("cfo_ttm", "ponte", "assets_average", "erro_ponte_pp"))
    keep = (pl.col("classe") == FALSE_POSITIVE) | (pl.col("ticker") == AGRO3)
    x = x.with_columns(pl.when(keep).then(3).when(pl.col("erro_ponte_pp") <= TOLERANCE_PP).then(1).otherwise(2).alias("nivel"))
    classes = dict(x.group_by("classe").len().iter_rows())
    if classes != EXPECTED_CLASSES:
        raise SystemExit(f"classes do FCO: {classes}")
    counts = dict(x.group_by("nivel").len().iter_rows())
    assert counts == EXPECTED, f"níveis do FCO: {counts}, esperados {EXPECTED}"
    assert x.filter(pl.col("nivel") == 3).height == 23 and x.filter(pl.col("ticker") == AGRO3).height == 3 and x.filter(pl.col("classe") == FALSE_POSITIVE).height == 20
    if x.filter((pl.col("nivel") == 1) & pl.col("ponte").is_null()).height:
        raise SystemExit("nível 1 sem ponte")
    return x


def fco_rows(x, value_of, level, action, reason):
    rows = []
    for r in x.filter(pl.col("nivel") == level).iter_rows(named=True):
        base = dict(company_id=r["company_id"], reference_date=r["reference_date"], action=action, reason=reason, formation_date=r["formation_date"],
                    evidence_available_date=r["disponibilidade"], level=level)
        evidence = (f"formação {r['formation_date']}; {r['ticker']}; classe {r['classe']}; ponte {r['ponte']} = {r['ytd_corrente']} + {r['exercicio_anterior']} - {r['ytd_comparativo']}; "
                    f"reapresentado {r['cfo_ttm_restated']}; erro de {r['erro_ponte_pp']} pp do ativo na ponte e {r['erro_atual_pp']} pp no atual; documento {r['observation_document']}; "
                    f"curadoria/fco/decisoes.csv: {r['evidencia']}")
        cfo, ratio = value_of(r)
        rows.append({**base, "variable": "cfo_ttm", "new_value": cfo, "valor_original": repr(r["cfo_ttm"]), "evidence": evidence})
        rows.append({**base, "variable": "cfo_assets_ttm", "new_value": ratio, "valor_original": repr(r["cfo_ttm"] / r["assets_average"]),
                     "evidence": f"quociente do cfo_ttm da mesma referência sobre o ativo médio {r['assets_average']}; {evidence}"})
    return rows


def turnover_rows():
    d = pl.read_csv(FCO / "receita_negativa.csv", infer_schema_length=0).filter(pl.col("decisao") == "asset_turnover_na")
    if sorted(d["ticker"].to_list()) != ["GFSA3", "TIET11"]:
        raise SystemExit(f"receita negativa: {d['ticker'].to_list()}")
    return [dict(company_id=r["company_id"], reference_date=r["reference_date"], variable="asset_turnover_ttm", action="na", reason=REASON_GIRO,
                 evidence=f"formação {r['formation_date']}; {r['ticker']}; receita TTM {r['revenue_ttm']} contra ponte {r['ponte']}; curadoria/fco/receita_negativa.csv: {r['evidencia']}",
                 formation_date=r["formation_date"], valor_original=None, evidence_available_date=r["formation_date"], new_value=None, level=0) for r in d.iter_rows(named=True)]


def check_panel(out):
    """After the release-panel: the bridge was computed on the v16.2 values, so the v17 panel must still hold them (value and denominator). An action=na row whose
    value the v17 engine already leaves null agrees with the panel (RJ Capital 2013-03-31: the same DFC method mix, now closed by dfc_method_guard)."""
    p = pl.read_parquet(PANEL, columns=["company_id", "reference_date", "cfo_ttm", "cfo_assets_ttm", "assets_average"]).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    x = out.filter(pl.col("variable") == "cfo_ttm").select("company_id", "reference_date", "action", pl.col("valor_original").cast(pl.Float64)).join(
        p, on=["company_id", "reference_date"], how="left")
    agreed = (pl.col("action") == "na") & pl.col("cfo_ttm").is_null()
    moved = x.filter(~agreed & ((pl.col("cfo_ttm").is_null()) | ((pl.col("cfo_ttm") - pl.col("valor_original")).abs() > 1e-6 * (1 + pl.col("valor_original").abs()))))
    if moved.height:
        raise SystemExit(f"correção do FCO sobre valor que mudou no painel v17: {moved.select('company_id', 'reference_date', 'valor_original', 'cfo_ttm').rows()[:10]}")
    return x.height


def main():
    x = levels()
    old = pl.read_csv(D16 / "correcoes_valor_v16.csv", infer_schema_length=0)
    bridge = lambda r: (repr(r["ponte"]), repr(r["ponte"] / r["assets_average"]))
    rows = fco_rows(x, bridge, 1, "documented_value", REASON_1) + fco_rows(x, lambda r: (None, None), 2, "na", REASON_2)
    fco = pl.DataFrame(rows, schema={c: pl.Int64 if c == "level" else pl.String for c in rows[0]})
    turnover = pl.DataFrame(turnover_rows(), schema=fco.schema)
    columns = old.columns + ["new_value"]
    previous = old.with_columns(pl.lit(None, pl.String).alias("new_value")).select(columns)
    out = pl.concat([previous, fco.select(columns), turnover.select(columns)])
    if out.select(KEY).is_duplicated().any():
        raise SystemExit("correção de valor repetida")
    if fco.join(old, on=KEY, how="semi").height or turnover.join(old, on=KEY, how="semi").height:
        raise SystemExit("correção nova já está nas da v16")
    assert fco.filter(pl.col("action") == "documented_value").height == 2 * EXPECTED[1]
    assert fco.filter(pl.col("action") == "na").height == 2 * EXPECTED[2]
    assert out.height == old.height + 2 * (EXPECTED[1] + EXPECTED[2]) + 2
    out.write_csv(O / "correcoes_valor_v17.csv")
    pl.concat([previous, turnover.select(columns)]).write_csv(O / "correcoes_valor_v17_antes_ponte.csv")
    x.select("company_id", "reference_date", "formation_date", "ticker", "classe", "decisao", "nivel", "cfo_ttm", "ponte", "cfo_ttm_restated", "erro_ponte_pp").sort(
        "nivel", "company_id", "reference_date").write_csv(O / "niveis_fco_v17.csv")
    res = {"niveis": {str(k): v for k, v in sorted(EXPECTED.items())}, "tolerancia_pp": TOLERANCE_PP, "correcoes_v16": old.height, "correcoes_v17": out.height,
           "por_acao": dict(sorted(out.group_by("action").len().iter_rows())), "por_variavel": dict(sorted(out.group_by("variable").len().iter_rows())),
           "colunas_derivadas": {"corrigidas": ["cfo_ttm", "cfo_assets_ttm"], "sem_correcao_e_sem_leitura_na_base": ["fcf_ttm", "fcf", "cfo_ttm_yoy", "cfo_ttm_yoy_panel", "cfo_ttm_yoy_single_basis",
                                                                                                                      "cfo_ttm_prior_year_at_current_cutoff"]},
           "nivel_por_ampliado_mercado": {str(k): {"ampliado": int((g["complete_ampliado"] == "True").sum()), "mercado": int((g["complete_mercado"] == "True").sum())}
                                          for (k,), g in x.group_by(["nivel"])},
           "origens": {p.relative_to(ROOT).as_posix(): compute_file_sha256(p) for p in SOURCES}, "code_sha256": compute_file_sha256(Path(__file__))}
    if "--conferir-painel" in sys.argv:
        res["conferidas_no_painel_v17"] = check_panel(out)
    (O / "correcoes_valor_v17.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if k != "origens"}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
