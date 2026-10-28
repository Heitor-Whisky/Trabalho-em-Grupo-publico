"""Confere as variantes de limiar da formação v15.5 (3 e 10 pp) contra as da v15.1, que a estimação v15.3 usava.

Executar da raiz, depois de gerar_variantes_v15_5.py: python data/audits/formacao_v15_5_20261028/conferir_variantes_v15_5.py
Em cada variante: as mesmas chaves e colunas; mudam só (i) o beta e os retornos ajustados por fatores das linhas de sucessão da
formação v15.5 (linhas_alteradas_formacao_v15_5.csv) e (ii) o valor de mercado das 39 linhas corrigidas pela capitalização v15.3
(resultado/manifest.json da formação v15.3). A estimação v15.3 lia as variantes da v15.1, sem a correção de escala: a v15.5 corrige isso.
Saída: conferencia_variantes_v15_5.json nesta pasta. Falha com qualquer outra diferença.
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
OLD = ROOT / "data/audits/formacao_v15_1_20261026/variantes"
BETA = O / "linhas_alteradas_formacao_v15_5.csv"
MV = ROOT / "data/audits/formacao_v15_3_20261027/resultado/manifest.json"
KEY = ["company_id", "formation_date"]
BETA_COLUMNS = {"beta_capm", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml", "beta_months", "ret_capm_3m", "ret_ff3_3m"}


def changed(x, y):
    if x.dtype == pl.Float64:
        return ~((x.is_null() & y.is_null()) | (x == y).fill_null(False) | ((x - y).abs() <= 1e-12 * (x.abs() + y.abs()) + 1e-14).fill_null(False))
    return ~((x == y).fill_null(False) | (x.is_null() & y.is_null()))


def main():
    beta = {(r["company_id"], r["formation_date"]) for r in pl.read_csv(BETA, infer_schema_length=0).iter_rows(named=True)}
    mv = {(r["company_id"], str(r["formation_date"])[:10]) for r in json.loads(MV.read_text("utf8"))["alteradas"]}
    res = {}
    for name in ("limiar_3pp", "limiar_10pp"):
        a = pl.read_parquet(OLD / name / "resultado/painel_formacao.parquet").sort(KEY)
        b = pl.read_parquet(O / "variantes" / name / "resultado/painel_formacao.parquet").sort(KEY)
        out = {"chaves_iguais": a.select(KEY).equals(b.select(KEY)), "colunas_iguais": a.columns == b.columns, "celulas_diferentes": {}, "fora_das_causas": {}}
        keys = [(c, str(d)) for c, d in a.select("company_id", pl.col("formation_date").cast(pl.String)).rows()]
        for c in a.columns:
            m = changed(a[c], b[c])
            if not m.any():
                continue
            rows = [keys[i] for i in range(a.height) if m[i]]
            out["celulas_diferentes"][c] = len(rows)
            allowed = beta if c in BETA_COLUMNS else mv if c == "market_value" else set()
            bad = [f"{k[0]}|{k[1]}" for k in rows if k not in allowed]
            if bad:
                out["fora_das_causas"][c] = bad[:10]
        out["ok"] = out["chaves_iguais"] and out["colunas_iguais"] and not out["fora_das_causas"]
        res[name] = out
    res["tudo_ok"] = all(v["ok"] for v in res.values())
    (O / "conferencia_variantes_v15_5.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False))
    if not res["tudo_ok"]:
        sys.exit("variante da formação v15.5 com diferença fora do beta e do valor de mercado")


if __name__ == "__main__":
    main()
