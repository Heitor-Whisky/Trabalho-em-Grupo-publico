"""Capitalização documental do FF3 da v12.4 (18/10/2026): a da v12.3 com as companhias de units sem preço próprio das classes.

Executar da raiz, depois de data/research/ff3_capitalizacao_v12_3_20261018/corrigir.py:
    python data/research/ff3_capitalizacao_v12_4_20261018/corrigir.py
Origem: data/research/ff3_capitalizacao_v12_3_20261018/capitalizacao_documental_contemporanea.parquet (não é alterada). Pendência de
capitalização por classe da investigação das ausências da v12.3 (data/audits/ausencias_v12_3_20261018, capitalizacao_ausente_caso_a_caso.csv:
Santos Brasil 14, Taesa 13, Alupar 4 e Somos 3 linhas da base sem valor de mercado).
Regra 0c, classes_pela_unit (convenção documentada): nos meses em que nem a ON nem a PN negociam (só a unit, lote padrão, BDI 02), o FF3
não avalia as classes e deixa o valor de mercado nulo, embora as quantidades de ON e PN estejam documentadas. Nesses meses, cada ação
(ON ou PN) vale o preço da unit dividido pelo número de ações por unit, pelo último pregão da unit no mês na COTAHIST. Evidência da
equivalência econômica, por companhia (UNITS):
- Taesa (TAEE11 = 1 ON + 2 PN): quando as três negociam (05/2017 a 2018), ON + 2 PN = unit com desvio mediano de 0,9%, e 3 PN = unit;
- Alupar (ALUP11 = 1 ON + 2 PN): ON + 2 PN = unit (desvio mediano de 0,08%), mas a ON negocia uns 18% acima de unit/3 e a PN uns 9%
  abaixo; pela convenção, o valor de mercado fica cerca de 10% abaixo do implícito nas classes (ressalva registrada);
- Santos Brasil (STBP11): na unificação de 08/2016 cada unit vira 5 ON (último STBP11 R$ 14,40 e primeiro STBP3 R$ 2,76 × 5 = 13,80);
- Abril Educação/Somos (ABRE11 = 1 ON + 2 PN): na unificação de 09/2014 cada unit vira 3 ON (ABRE11 R$ 37,85 e ABRE3 R$ 12,99 × 3 = 38,97).
Só muda me_documental (e p_ON, p_PN, me_ON, me_PN) nos meses com valor nulo, ON e PN documentadas positivas e nenhuma classe com preço.
Saídas: capitalizacao_documental_contemporanea.parquet (mesmo esquema, mesma ordem de linhas), correcoes_capitalizacao_v12_4.csv e manifest.json.
"""
import glob
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SRC = ROOT / "data/research/ff3_capitalizacao_v12_3_20261018/capitalizacao_documental_contemporanea.parquet"
COTAHIST = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
# company_id: (unit ticker, shares per unit, last month of the rule, evidence)
UNITS = {
    "BR_CVM_020257": ("TAEE11", 3, "2017-04", "Taesa: TAEE11 = 1 ON + 2 PN; com as três negociando (05/2017 a 2018), ON + 2 PN = unit (desvio mediano 0,9%) e 3 PN = unit"),
    "BR_CVM_021490": ("ALUP11", 3, "2016-08", "Alupar: ALUP11 = 1 ON + 2 PN; ON + 2 PN = unit (desvio mediano 0,08%); ON uns 18% acima de unit/3 e PN uns 9% abaixo (valor cerca de 10% abaixo do das classes)"),
    "BR_CVM_017892": ("STBP11", 5, "2016-07", "Santos Brasil: na unificação de 08/2016 cada STBP11 vira 5 ON (STBP11 R$ 14,40 em 19/08/2016; STBP3 R$ 2,76 em 22/08/2016)"),
    "BR_CVM_022551": ("ABRE11", 3, "2014-08", "Abril Educação/Somos: na unificação de 09/2014 cada ABRE11 vira 3 ON (ABRE11 R$ 37,85 em 25/09/2014; ABRE3 R$ 12,99 em 26/09/2014)"),
}


def unit_closes():
    files = sorted(glob.glob(str(COTAHIST / "*.parquet")))
    tickers = [u for u, _, _, _ in UNITS.values()]
    q = (pl.scan_parquet(files).filter(pl.col("ticker").is_in(tickers) & (pl.col("bdi_code") == "02")).select("ticker", "date", "close_per_unit").collect()
         .sort("date").with_columns(pl.col("date").str.slice(0, 7).alias("ano_mes")).group_by("ticker", "ano_mes").agg(pl.col("close_per_unit").last().alias("unit_close"),
                                                                                                                      pl.col("date").last().alias("unit_date")))
    return q


def main():
    cap = pl.read_parquet(SRC)
    order = cap.select("company_id", "ano_mes", "finalidade").with_row_index("_row")
    closes = unit_closes()
    rows = []
    for cid, (unit, n, last, ev) in UNITS.items():
        m = cap.filter((pl.col("finalidade") == "mensal") & (pl.col("company_id") == cid) & (pl.col("ano_mes") <= last) & pl.col("me_documental").is_null()
                       & pl.col("p_ON").is_null() & pl.col("p_PN").is_null() & (pl.col("estado_ON") == "positivo") & (pl.col("estado_PN") == "positivo")
                       & (pl.col("q_ON") > 0) & (pl.col("q_PN_total") > 0))
        m = m.select("company_id", "ano_mes", "q_ON", "q_PN", "q_PN_total").join(closes.filter(pl.col("ticker") == unit).drop("ticker"), on="ano_mes", how="inner")
        rows.append(m.with_columns((pl.col("unit_close") / n).alias("p_share"), pl.lit(unit).alias("unit"), pl.lit(n).alias("acoes_por_unit"), pl.lit(ev).alias("evidencia")))
    fix = pl.concat(rows).with_columns((pl.col("q_ON") * pl.col("p_share")).alias("me_ON_new"),
                                       (pl.col("q_PN").fill_null(pl.col("q_PN_total")) * pl.col("p_share")).alias("me_PN_new"))
    fix = fix.with_columns((pl.col("me_ON_new") + pl.col("me_PN_new")).alias("me_new"))
    f = fix.select("company_id", "ano_mes", "p_share", "me_ON_new", "me_PN_new", "me_new").with_columns(pl.lit("mensal").alias("finalidade"))
    out = cap.join(f, on=["company_id", "ano_mes", "finalidade"], how="left")
    hit = pl.col("me_new").is_not_null()
    out = out.with_columns(pl.when(hit).then(pl.col("p_share")).otherwise(pl.col("p_ON")).alias("p_ON"),
                           pl.when(hit).then(pl.col("p_share")).otherwise(pl.col("p_PN")).alias("p_PN"),
                           pl.when(hit).then(pl.col("me_ON_new")).otherwise(pl.col("me_ON")).alias("me_ON"),
                           pl.when(hit).then(pl.col("me_PN_new")).otherwise(pl.col("me_PN")).alias("me_PN"),
                           pl.when(hit).then(pl.col("me_new")).otherwise(pl.col("me_documental")).alias("me_documental")).drop("p_share", "me_ON_new", "me_PN_new", "me_new")
    out = out.join(order, on=["company_id", "ano_mes", "finalidade"], how="left").sort("_row").drop("_row")
    if out.columns != cap.columns or out.height != cap.height:
        raise SystemExit("esquema ou número de linhas alterado")
    out.write_parquet(O / "capitalizacao_documental_contemporanea.parquet", compression="zstd")
    log = fix.select("company_id", "ano_mes", pl.lit("classes_pela_unit").alias("tipo"), "unit", "acoes_por_unit", "unit_date", "unit_close",
                     pl.col("p_share").alias("preco_por_acao"), "q_ON", pl.col("q_PN_total").alias("q_PN"), pl.col("me_new").alias("me_depois_mes"), "evidencia").sort("company_id", "ano_mes")
    log.write_csv(O / "correcoes_capitalizacao_v12_4.csv")
    manifest = {"origem": {str(SRC.relative_to(ROOT)): compute_file_sha256(SRC)}, "meses": log.height,
                "por_companhia": dict(log.group_by("company_id").len().sort("company_id").iter_rows()),
                "code_sha256": compute_file_sha256(Path(__file__)), "saida_sha256": compute_file_sha256(O / "capitalizacao_documental_contemporanea.parquet"),
                "nota": "conteúdo reproduzível; os bytes do parquet mudam a cada gravação"}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "origem"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
