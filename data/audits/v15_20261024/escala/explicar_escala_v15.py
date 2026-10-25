"""Explicação das linhas de escala suspeita do painel v15 (portão de qualidade do release-panel: quality_gate.scale_explanations).

Executar da raiz, depois de uma tentativa do release-panel v15 (que grava qualidade/painel_escala_suspeita.parquet e o painel mesmo quando
o portão para): python data/audits/v15_20261024/escala/explicar_escala_v15.py
Cada linha suspeita (ativo mais de 200 vezes acima ou abaixo da mediana da companhia) recebe uma explicação, na taxonomia da v12
(data/audits/v12_20261016/escala/explicacao_escala_suspeita_v12.csv), na ordem:
- a explicação da v12/v14.1 para a mesma companhia e data, quando a linha continua suspeita e vem do mesmo documento ou tem o mesmo
  ativo (até 1% de diferença; o PIT da v15 pode usar outra versão do documento);
- correcao_datada_depois_do_corte: o documento da observação tem regra de escala no catálogo v6 com evidência posterior ao
  recebimento da observação (o valor publicado era o conhecido no corte);
- valor_confirmado_pela_companhia: o documento da observação é uma versão do RAD com os mesmos valores da última versão do mesmo
  documento, a dos dados abertos (a companhia republicou os números na mesma escala);
- serie_continua_com_os_vizinhos: o ativo está entre metade e o dobro do ativo das observações anterior e seguinte da companhia;
- veiculo_pre_operacional: o ativo é igual ao patrimônio líquido, ou a companhia tem observações anteriores e todas, com esta, têm
  ativo de até R$ 1 milhão (companhia sem operação no período, como na v12); nos dois casos, o salto para a observação seguinte não
  pode ser de escala (entre 500 e 2.000 vezes).
Linha sem nenhuma dessas provas fica sem explicação e o script falha (para revisão documento a documento). Saída:
explicacao_escala_suspeita_v15.csv nesta pasta, no formato da v12.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
OUT = ROOT / "data/exports/v15_20261024"
V12 = ROOT / "data/audits/v12_20261016/escala/explicacao_escala_suspeita_v12.csv"
CATALOG = ROOT / "data/audits/v15_20261024/documentary_control_rules_v6.json"
RAD = ROOT / "data/research/round18/contabil_rad_versoes"
KEY = ["company_id", "reference_date"]


def scale_rule_dates():
    """Document id -> latest evidence date of its scale rules in catalog v6."""
    dates = {}
    for r in json.loads(CATALOG.read_text("utf8"))["rules"]:
        if r.get("factor") and r.get("evidence_available_date"):
            d = str(r["match"]["document_id"])
            dates[d] = max(dates.get(d, ""), r["evidence_available_date"])
    return dates


def rad_same_as_last():
    """RAD version document ids whose non-zero lines all equal the last version's (same company, type, reference date); comparing
    with the next version only would confirm a chain of versions with the same wrong scale."""
    lines = ["statement_type", "consolidated", "account_code", "start_date", "end_date", "exercise_order"]
    keys = ["company_id", "document_type", "reference_date"]
    rad = pl.concat([pl.read_parquet(f) for f in sorted((RAD / "accounting_released").glob("*.parquet"))], how="diagonal_relaxed")
    rel = []
    for f in sorted(ROOT.glob("data/research/round*/**/accounting_released/*.parquet")):
        if RAD in f.parents:
            continue
        rel.append(pl.scan_parquet(f).join(rad.select(keys).unique().lazy(), on=keys, how="semi").collect())
    cols = keys + ["document_id", "filing_version"] + lines + ["analytic_value"]
    every = pl.concat([x.with_columns(pl.col("document_id").cast(pl.String)).select(cols) for x in [rad, *rel]], how="vertical_relaxed").unique()
    v = every.select(keys + ["filing_version", "document_id"]).unique(keys + ["filing_version"]).with_columns(
        pl.col("filing_version").max().over(keys).alias("next_version")).filter(pl.col("filing_version") != pl.col("next_version"))
    mine = v.filter(pl.col("document_id").is_in(rad["document_id"].cast(pl.String).unique().to_list()) & pl.col("next_version").is_not_null())
    a = every.join(mine.select("document_id", "next_version"), on="document_id").filter(pl.col("analytic_value") != 0)
    b = every.select(keys + [pl.col("filing_version").alias("next_version")] + lines + [pl.col("analytic_value").alias("next_value")])
    j = a.join(b, on=keys + ["next_version"] + lines, how="inner", nulls_equal=True)
    s = j.group_by("document_id").agg(pl.len().alias("n"), (pl.col("analytic_value") == pl.col("next_value")).sum().alias("iguais"))
    return set(s.filter(pl.col("n") == pl.col("iguais"))["document_id"].to_list())


def main():
    suspect = pl.read_parquet(OUT / "qualidade/painel_escala_suspeita.parquet")
    panel = pl.read_parquet(OUT / "painel_fundamentos.parquet", columns=KEY + ["assets", "equity_total"]).with_columns(
        pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    panel = panel.sort(KEY).with_columns(pl.col("assets").shift(1).over("company_id").alias("anterior"),
                                         pl.col("assets").shift(-1).over("company_id").alias("seguinte"),
                                         pl.col("assets").fill_null(0).cum_max().over("company_id").alias("maior_ate_aqui"),
                                         pl.int_range(pl.len()).over("company_id").alias("anteriores"))
    s = suspect.with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10),
                             pl.col("observation_document").str.split("|").list.last().alias("document_id"))
    s = s.join(panel.select(KEY + ["equity_total", "anterior", "seguinte", "maior_ate_aqui", "anteriores"]), on=KEY, how="left")
    old = pl.read_csv(V12, infer_schema_length=0).select(KEY + ["classe_diagnostico", "explicacao", "detalhe", pl.col("observation_document").alias("doc_v12"),
                                                                pl.col("assets").cast(pl.Float64).alias("assets_v12")])
    s = s.join(old, on=KEY, how="left")
    rules, same = scale_rule_dates(), rad_same_as_last()
    rows = []
    for r in s.iter_rows(named=True):
        if r["explicacao"]:
            a, a12 = r["assets"], r["assets_v12"]
            kept = r["doc_v12"] == r["observation_document"] or a == a12 or bool(a and a12 and abs(a / a12 - 1) <= 0.01)
            if kept:
                rows.append(r | {"origem": "v12"})
                continue
            r |= {"classe_diagnostico": None, "explicacao": None, "detalhe": None}
        known = r["observation_document"].split("|")
        evidence = rules.get(r["document_id"])
        a, prev, nxt = r["assets"], r["anterior"], r["seguinte"]
        near = lambda x: x is not None and a is not None and x != 0 and 0.5 <= a / x <= 2
        jump_not_scale = not (a and nxt and 500 <= abs(nxt / a) <= 2000)
        if evidence:
            r |= {"classe_diagnostico": "x1000", "explicacao": "correcao_datada_depois_do_corte",
                  "detalhe": f"regra de escala do catálogo v6 com evidência de {evidence} para o documento {known[-1]}"}
        elif r["document_id"] in same:
            r |= {"classe_diagnostico": "consistente", "explicacao": "valor_confirmado_pela_companhia",
                  "detalhe": "versão do RAD com os mesmos valores da última versão do documento (republicação na mesma escala)"}
        elif near(prev) and near(nxt):
            r |= {"classe_diagnostico": "sem_evidencia", "explicacao": "serie_continua_com_os_vizinhos",
                  "detalhe": f"razão do ativo para o anterior {a / prev}, para o seguinte {a / nxt}"}
        elif jump_not_scale and a is not None and r["equity_total"] is not None and a == r["equity_total"]:
            r |= {"classe_diagnostico": "sem_evidencia", "explicacao": "veiculo_pre_operacional", "detalhe": f"ativo {a} igual ao patrimônio líquido"}
        elif jump_not_scale and r["anteriores"] and r["maior_ate_aqui"] is not None and r["maior_ate_aqui"] <= 1e6:
            r |= {"classe_diagnostico": "sem_evidencia", "explicacao": "veiculo_pre_operacional",
                  "detalhe": f"ativo {a}; todas as observações da companhia até esta com ativo de até R$ 1 milhão"}
        rows.append(r | {"origem": "v15"})
    out = pl.DataFrame(rows, infer_schema_length=None)
    cols = ["company_id", "reference_date", "document_type", "observation_document", "assets", "company_median_assets", "ratio_to_median",
            "classe_diagnostico", "explicacao", "detalhe", "origem"]
    out = out.select([c for c in cols if c in out.columns]).sort(KEY)
    out.write_csv(O / "explicacao_escala_suspeita_v15.csv")
    missing = out.filter(pl.col("explicacao").is_null())
    print(json.dumps({"linhas": out.height, "por_explicacao": dict(out.group_by("explicacao").len().iter_rows()),
                      "sem_explicacao": missing.height}, ensure_ascii=False, default=str))
    if missing.height:
        with pl.Config(tbl_rows=60, tbl_width_chars=200):
            print(missing.select("company_id", "reference_date", "observation_document", "assets", "ratio_to_median"))
        raise SystemExit("linhas de escala suspeita sem explicação")


if __name__ == "__main__":
    main()
