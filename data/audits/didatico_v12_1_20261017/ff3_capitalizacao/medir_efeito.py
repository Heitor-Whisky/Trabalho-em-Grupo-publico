"""Efeito na base v12.1 dos 8 pares documento-classe em que a capitalização do FF3 difere da composição do capital da CVM sem evento.

Executar da raiz: python data/audits/didatico_v12_1_20261017/ff3_capitalizacao/medir_efeito.py
Pendência da v12 (docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md, seção 4): os 8 pares de
data/audits/formacao_v12_20261017/sinais/conferencia_capitalizacao_2020.json (sem_evento_registrado) são curadoria do próprio FF3; o efeito
na base não tinha sido medido. Para cada par, os meses em que a capitalização congelada (data/research/ff3_capitalizacao_20261016) usa o
documento na classe; as linhas da base v12.1 cujo valor de mercado é desse mês (market_value_date). Valor alternativo: o da base com a
classe recalculada pelas ações em circulação da CVM (emitidas menos tesouraria do mesmo documento) ao preço do FF3 na classe:
me_cvm = me + p_classe × (circulação_cvm − circulação_ff3). Medida, sem mudar nada: ln_me e bm com e sem a troca, e se a linha muda de
lado na mediana de ln_me da data. Quando a CVM não traz a classe (emitidas 0), a alternativa zera a classe e é só um limite.
Saídas nesta pasta: efeito_capitalizacao_ff3.csv e resultado.json.
"""
import json
import math
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
CHECK = ROOT / "data/audits/formacao_v12_20261017/sinais/conferencia_capitalizacao_2020.json"
CAP = ROOT / "data/research/ff3_capitalizacao_20261016/capitalizacao_documental_contemporanea.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v12_1_20261017/base_principal.parquet"


def main():
    pairs = json.loads(CHECK.read_text("utf8"))["sem_evento_registrado"]
    cap = pl.read_parquet(CAP)
    base = pl.read_parquet(BASE, columns=["company_id", "formation_date", "market_value", "market_value_date", "ln_me", "bm", "equity_total"]).with_columns(
        pl.col("market_value_date").cast(pl.Date).dt.strftime("%Y-%m").alias("ano_mes"))
    median = base.group_by("formation_date").agg(pl.col("ln_me").median().alias("mediana_ln_me"))
    rows = []
    for p in pairs:
        cls = p["classe"]
        months = cap.filter((pl.col("company_id") == p["company_id"]) & (pl.col(f"doc_{cls}").cast(pl.String) == str(p["doc"]))).select(
            "company_id", "ano_mes", pl.col(f"p_{cls}").alias("preco_classe"))
        hit = base.join(months, on=["company_id", "ano_mes"], how="inner").join(median, on="formation_date", how="left")
        for r in hit.iter_rows(named=True):
            delta = r["preco_classe"] * ((p["emitidas_cvm"] - p["tesouraria_cvm"]) - (p["emitidas_ff3"] - p["tesouraria_ff3"])) if r["preco_classe"] else None
            me_cvm = r["market_value"] + delta if delta is not None else None
            ln_cvm = math.log(me_cvm) if me_cvm and me_cvm > 0 else None
            rows.append(dict(company_id=p["company_id"], classe=cls, doc=p["doc"], formation_date=str(r["formation_date"])[:10], ano_mes=r["ano_mes"],
                             cvm_sem_a_classe=p["emitidas_cvm"] == 0, market_value=r["market_value"], market_value_cvm=me_cvm, ln_me=r["ln_me"], ln_me_cvm=ln_cvm,
                             dif_ln_me=(ln_cvm - r["ln_me"]) if ln_cvm is not None and r["ln_me"] is not None else None,
                             bm=r["bm"], bm_cvm=(r["equity_total"] / me_cvm) if me_cvm and me_cvm > 0 and r["equity_total"] is not None else None,
                             lado_da_mediana_muda=(ln_cvm is not None and r["ln_me"] is not None and r["mediana_ln_me"] is not None
                                                   and (r["ln_me"] >= r["mediana_ln_me"]) != (ln_cvm >= r["mediana_ln_me"]))))
    out = pl.DataFrame(rows, infer_schema_length=None) if rows else pl.DataFrame()
    out.write_csv(O / "efeito_capitalizacao_ff3.csv")
    full = out.filter(~pl.col("cvm_sem_a_classe")) if out.height else out
    result = {"pares": len(pairs), "linhas_da_base_afetadas": out.select("company_id", "formation_date").unique().height if out.height else 0,
              "linhas_par_x_linha": out.height, "sem_preco_da_classe_no_mes": int(out["market_value_cvm"].is_null().sum()) if out.height else 0, "companhias": out["company_id"].n_unique() if out.height else 0,
              "linhas_por_par": out.group_by("company_id", "classe", "doc").len().sort("company_id").to_dicts() if out.height else [],
              "com_a_classe_na_cvm": {"linhas": full.height,
                                      "dif_ln_me_max_abs": float(full["dif_ln_me"].abs().max()) if full.height else None,
                                      "lado_da_mediana_muda": int(full["lado_da_mediana_muda"].sum()) if full.height else 0},
              "cvm_sem_a_classe_limite": {"linhas": out.height - full.height},
              "linhas_da_base": base.height,
              "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [CHECK, CAP, BASE]}, "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "resultado.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in result.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
