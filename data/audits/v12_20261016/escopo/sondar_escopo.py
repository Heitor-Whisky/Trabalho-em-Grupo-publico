"""Sondagem do item 1.4 da v12: PIT das 7 companhias do efeito esperado do E06 com a política de escopo v12, contra a v11.2.

Executar da raiz:
  python data/audits/v12_20261016/escopo/sondar_escopo.py lancar     (tarefa em segundo plano, 2 processos, PYTHONHASHSEED=0)
  python data/audits/v12_20261016/escopo/sondar_escopo.py comparar   (grava sondagem.json nesta pasta)
  Um segundo argumento (ex.: _b) muda a pasta do staging, para uma nova sondagem depois de mudar o código.
A configuração é a da rodada PIT v11.2 (data/audits/desempenho_20261003/configs/run_pit_v11_2.json), só com a seleção
reduzida, a política de escopo v12 e outra saída no staging. As outras chaves da v12 ficam desligadas.
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
STAGING = Path("C:/motor_execucoes/v12_sonda_escopo" + (sys.argv[2] if len(sys.argv) > 2 else ""))
COMPANHIAS = ["BR_CVM_005258", "BR_CVM_014443", "BR_CVM_020044", "BR_CVM_022691", "BR_CVM_024929", "BR_CVM_025089", "BR_CVM_025704"]
V11_2 = ROOT / "data/audits/v11_2_20261005/pit/regeneracao/analytical_wide.parquet"


def lancar():
    from marketdata.services import job_runner
    src = json.loads((ROOT / "data/audits/desempenho_20261003/configs/run_pit_v11_2.json").read_text("utf8"))
    STAGING.mkdir(parents=True, exist_ok=True)
    selecao = pl.read_parquet(src["selection"]).filter(pl.col("company_id").is_in(COMPANHIAS))
    assert selecao.height == len(COMPANHIAS), selecao["company_id"].to_list()
    selecao.write_parquet(STAGING / "selecao.parquet")
    cfg = dict(src, workers=2, selection=str(STAGING / "selecao.parquet"), output=str(STAGING / "regeneracao"),
               scope_policy=str(HERE / "scope_policy_v12.json"))
    path = STAGING / "run_pit_sonda.json"
    path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(job_runner.start("Sondagem v12 escopo por operando", job_runner.research_command("regenerate-derived", path), cwd=ROOT,
                           env={"PYTHONHASHSEED": "0"}))


def comparar():
    novo = pl.read_parquet(STAGING / "regeneracao/analytical_wide.parquet")
    velho = pl.read_parquet(V11_2).filter(pl.col("company_id").is_in(COMPANHIAS))
    chaves = ["company_id", "reference_date"]
    assert novo.select(chaves).sort(chaves).equals(velho.select(chaves).sort(chaves))
    comuns = [c for c in velho.columns if c in novo.columns and c not in chaves]
    junto = velho.join(novo, on=chaves, suffix="__v12")
    diferencas = []
    for c in comuns:
        d = junto.filter(~pl.col(c).eq_missing(pl.col(c + "__v12")))
        for r in d.select(chaves + [c, c + "__v12"]).iter_rows(named=True):
            diferencas.append({"company_id": r["company_id"], "reference_date": r["reference_date"], "coluna": c,
                               "v11_2": None if r[c] is None else str(r[c]), "v12": None if r[c + "__v12"] is None else str(r[c + "__v12"])})
    tabela = pl.DataFrame(diferencas, infer_schema_length=None) if diferencas else pl.DataFrame()
    resumo = {"colunas_so_v11_2": sorted(set(velho.columns) - set(novo.columns)), "colunas_so_v12": sorted(set(novo.columns) - set(velho.columns)),
              "celulas_diferentes": len(diferencas)}
    if diferencas:
        tabela.write_csv(HERE / f"sondagem_diferencas{sys.argv[2] if len(sys.argv) > 2 else ''}.csv")
        resumo["por_coluna"] = dict(tabela.group_by("coluna").len().sort("len", descending=True).iter_rows())
        resumo["por_companhia"] = dict(tabela.group_by("company_id").len().sort("company_id").iter_rows())
        resumo["observacoes"] = tabela.select(chaves).unique().height
    (HERE / f"sondagem{sys.argv[2] if len(sys.argv) > 2 else ''}.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(resumo, ensure_ascii=False, indent=1)[:4000])


if __name__ == "__main__":
    {"lancar": lancar, "comparar": comparar}[sys.argv[1]]()
