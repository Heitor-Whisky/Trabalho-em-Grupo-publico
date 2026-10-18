"""Detector sistemático de erros na capitalização documental do FF3 que alcançam a base (v12.3, plano de 18/10/2026, item 1.1).

Executar da raiz: python data/audits/didatico_v12_3_20261018/capitalizacao/detectar.py [capitalizacao.parquet] [base_principal.parquet] [sufixo]
Padrão: a capitalização da v12.2 (data/research/ff3_capitalizacao_v12_2_20261017) e a base v12.2. O valor de mercado de cada linha da base é
o me_documental da capitalização indicada no mês da formação (é assim que a formação o monta), e o B/M é refeito com ele; assim a mesma base
serve para conferir a capitalização corrigida. Só lê; grava nesta pasta (sinais<sufixo>.csv e resumo<sufixo>.json).
Sinais, por companhia (linhas mensais do FF3, finalidade mensal; quantidade total = soma das classes q_*):
1. salto_reversao: |Δln q| >= ln 3 num mês, revertido (|Δln q_t + Δln q_s| < 0,3) em até 3 meses, sem evento de ações, fluxo ou conversão
   registrado pelo FF3 no mês do salto (n_eventos_*, n_fluxos_*, n_conversoes_*). Marca os meses t..s-1;
2. residuo_me: nas linhas da base, |Δln ME − ln(1 + retorno do papel)| > 1 entre formações consecutivas da companhia, com o retorno da
   própria janela anterior (return_future_pct da formação anterior), quando as duas formações são vizinhas;
3. nivel: ME > 10 vezes o ativo ou B/M positivo < 0,05 em 4 ou mais linhas da companhia na base;
4. me_repetido: market_value igual ao da formação anterior, com o preço de entrada diferente em mais de 1%.
Saídas: sinais.csv (uma linha por sinal e linha da base alcançada) e resumo.json.
"""
import json
import math
import sys
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
args = sys.argv[1:]
CAP = ROOT / (args[0] if args else "data/research/ff3_capitalizacao_v12_2_20261017/capitalizacao_documental_contemporanea.parquet")
BASE = ROOT / (args[1] if len(args) > 1 else "data/exports/mestrado_didatico_v12_2_20261017/base_principal.parquet")
SUFFIX = args[2] if len(args) > 2 else ""
CLASSES = ["ON", "PN", "PNA", "PNB", "PNC", "PND"]
JUMP, REVERT, HORIZON = math.log(3), 0.3, 3


def main():
    cap = pl.read_parquet(CAP).filter(pl.col("finalidade") == "mensal")
    ev_cols = [c for c in cap.columns if c.startswith(("n_eventos_", "n_fluxos_", "n_conversoes_"))]
    cap = cap.with_columns(pl.sum_horizontal([pl.col(f"q_{k}").fill_null(0) for k in CLASSES if f"q_{k}" in cap.columns]).alias("q_total"),
                           pl.sum_horizontal([pl.col(c).fill_null(0) for c in ev_cols]).alias("eventos")).sort("company_id", "ano_mes")
    cap = cap.with_columns((pl.col("q_total") / pl.col("q_total").shift(1).over("company_id")).log().alias("dlnq"))
    jumps = []
    for (cid,), g in cap.select("company_id", "ano_mes", "dlnq", "eventos", "q_total").partition_by("company_id", as_dict=True).items():
        rows = g.to_dicts()
        for i, r in enumerate(rows):
            d = r["dlnq"]
            if d is None or not math.isfinite(d) or abs(d) < JUMP or r["eventos"] > 0:
                continue
            for j in range(i + 1, min(i + 1 + HORIZON, len(rows))):
                e = rows[j]["dlnq"]
                if e is not None and math.isfinite(e) and abs(d + e) < REVERT:
                    for k in range(i, j):
                        jumps.append(dict(company_id=cid, ano_mes=rows[k]["ano_mes"], sinal="salto_reversao", detalhe=f"dln_q={d:.3f}; reverte em {rows[j]['ano_mes']}",
                                          q=rows[k]["q_total"], q_antes=rows[i - 1]["q_total"] if i else None))
                    break
    jumps = pl.DataFrame(jumps, schema={"company_id": pl.String, "ano_mes": pl.String, "sinal": pl.String, "detalhe": pl.String, "q": pl.Float64, "q_antes": pl.Float64})
    b = pl.read_parquet(BASE).with_columns(pl.col("formation_date").cast(pl.Date)).sort("company_id", "formation_date").with_columns(
        pl.col("formation_date").dt.strftime("%Y-%m").alias("ano_mes"))
    # the base market_value is the FF3 me_documental of the formation month: take it from the capitalization being checked
    b = b.join(cap.select("company_id", "ano_mes", pl.col("me_documental").alias("_me")), on=["company_id", "ano_mes"], how="left").with_columns(
        (pl.col("bm") * pl.col("market_value") / pl.col("_me")).alias("bm"), pl.col("_me").alias("market_value")).drop("_me")
    b = b.with_columns(pl.col("formation_date").shift(1).over("company_id").alias("prev_fd"), pl.col("market_value").shift(1).over("company_id").alias("prev_mv"),
                       pl.col("return_future_pct").shift(1).over("company_id").alias("prev_ret"), pl.col("entry_adjusted_close").shift(1).over("company_id").alias("prev_entry"))
    neighbor = (pl.col("formation_date").dt.year() * 12 + pl.col("formation_date").dt.month() - pl.col("prev_fd").dt.year() * 12 - pl.col("prev_fd").dt.month()) == 3
    b = b.with_columns(pl.when(neighbor).then((pl.col("market_value") / pl.col("prev_mv")).log() - (1 + pl.col("prev_ret") / 100).log()).alias("residuo"))
    resid = b.filter(pl.col("residuo").abs() > 1).select("company_id", "ano_mes", pl.lit("residuo_me").alias("sinal"),
                                                         pl.format("residuo={}", pl.col("residuo").round(3)).alias("detalhe"))
    level = b.with_columns(((pl.col("market_value") / pl.col("assets")) > 10).alias("_me_ativo"), ((pl.col("bm") > 0) & (pl.col("bm") < 0.05)).alias("_bm_baixo"))
    many = level.group_by("company_id").agg((pl.col("_me_ativo") | pl.col("_bm_baixo")).sum().alias("n")).filter(pl.col("n") >= 4)
    level = level.join(many, on="company_id", how="semi").filter(pl.col("_me_ativo") | pl.col("_bm_baixo")).select(
        "company_id", "ano_mes", pl.lit("nivel").alias("sinal"), pl.format("me/ativo={}; bm={}", (pl.col("market_value") / pl.col("assets")).round(1), pl.col("bm").round(3)).alias("detalhe"))
    rep = b.filter((pl.col("market_value") == pl.col("prev_mv")) & ((pl.col("entry_adjusted_close") / pl.col("prev_entry") - 1).abs() > 0.01)).select(
        "company_id", "ano_mes", pl.lit("me_repetido").alias("sinal"), pl.format("me={}", pl.col("market_value").round(0)).alias("detalhe"))
    keys = b.select("company_id", "ano_mes", "formation_date", "name", "market_value", "ln_me", "bm", "complete_mercado")
    signals = pl.concat([jumps.select("company_id", "ano_mes", "sinal", "detalhe").join(keys.select("company_id", "ano_mes"), on=["company_id", "ano_mes"], how="semi"),
                         resid, level, rep]).join(keys, on=["company_id", "ano_mes"], how="left").sort("company_id", "ano_mes", "sinal")
    signals.write_csv(O / f"sinais{SUFFIX}.csv")
    summary = {"capitalizacao": str(CAP.relative_to(ROOT)), "base": str(BASE.relative_to(ROOT)),
               "saltos_reversao_meses_ff3": jumps.height, "saltos_reversao_companhias": jumps["company_id"].n_unique(),
               "por_sinal": dict(signals.group_by("sinal").len().sort("sinal").iter_rows()),
               "linhas_da_base_com_sinal": signals.select("company_id", "ano_mes").unique().height,
               "companhias": signals["company_id"].n_unique(),
               "no_conjunto_mercado": signals.filter(pl.col("complete_mercado")).select("company_id", "ano_mes").unique().height,
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [CAP, BASE]}, "code_sha256": compute_file_sha256(Path(__file__))}
    (O / f"resumo{SUFFIX}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
