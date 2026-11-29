"""Passo 5: a trava da base viva nova contra a viva_20261125, num passo só, pela trava-mestra (marketdata/validation/delivery_lock.py), no molde do passo 3 do Bloco 8
(data/audits/bloco8_20261126/base/trava.py).

Executar da raiz, depois de prepare-estimation: python data/audits/auditoria_20261128/base_viva/trava.py
A = data/live/bases/viva_20261125 (a base do bloco8_2), B = C:/motor_execucoes/auditoria_20261128_base/resultado. Causas, todas presas às 22 linhas do log:
- capitalizacao_auditoria: as células de market_value da formação B nova que diferem da do Bloco 8 (formacao/celulas_B.csv, classe capitalizacao_auditoria). Pelo column_map da
  v17, cobrem as colunas da base que leem market_value (ln_me, bm, ln_bm, bm_pl_total, seus _admissible, complete_mercado e afins). Limite relativo 2,0: ln_bm pode
  trocar de sinal;
- marca_capitalizacao_auditoria: capitalizacao_viva_corrigida nas 22 linhas (de false para true).
Sem linha nova ou retirada, sem coluna nova, dicionário e cenários iguais (com a tolerância do Bloco 8). As cópias winsorizadas são recalculadas pela trava; um limite por data
que muda precisa de causa na data, e uma mudança acima de 10% precisa de exceção nominal em WINSOR_EXCEPTIONS, com o motivo (trava/limites_acima_de_10pct.csv lista as
candidatas, com as linhas corrigidas da data).
Depois, observacoes_auditadas (o que o release publica como formation_rows), A contra B, em todas as linhas: célula diferente só nas 22 linhas, e só em coluna que lê
market_value pelo column_map ou na marca. E, nas 22 linhas de B, market_value = me_documental do log e ln_me = ln(market_value).
Saídas: trava/ (trava.json da trava-mestra, a configuração, as tabelas e as causas) e trava.json (resumo). Falha com qualquer checagem que não passe.
"""
import importlib.util
import json
import math
import sys
from pathlib import Path

import polars as pl

from comum import KEY, MARK, O, OLD_BASE, RUN, approved_formation, corrections

from marketdata.utils.files import compute_file_sha256
from marketdata.validation.delivery_lock import _differs, run

OUT = O / "trava"
CAUSES = OUT / "causas"
B = RUN / "resultado"
CELLS = O / "formacao/celulas_B.csv"
BLOCO8_LOCK = Path.cwd() / "data/audits/bloco8_20261126/base/trava.py"
# Limites por data que mudam mais de 10% com as 22 linhas: só entram depois de conferidos, um a um, com o motivo ({variable, signal_date, reason}).
WINSOR_EXCEPTIONS = [
    {"variable": "bm", "signal_date": "2025-09-30",
     "reason": "limite inferior (1%) de 0,0852 para 0,1061: a linha corrigida BR_CVM_020788 tinha bm 0,0664, abaixo do limite antigo, e passa a 0,1015; "
               "era a observação da cauda que fixava o limite"},
    {"variable": "bm_pl_total", "signal_date": "2015-12-31",
     "reason": "limite superior (99%) de 38,25 para 27,06: a linha corrigida BR_CVM_008656 (GOAU3) tinha bm_pl_total 51,49 e passa a 23,09; era a observação da cauda"},
    {"variable": "bm", "signal_date": "2015-12-31",
     "reason": "limite superior (w25) de 17,21 para 10,55: a linha corrigida BR_CVM_008656 (GOAU3) tinha bm 19,68 e passa a 8,82; era a observação da cauda"},
    {"variable": "bm", "signal_date": "2016-03-31",
     "reason": "limite superior (w25) de 10,33 para 8,92: a linha corrigida BR_CVM_008656 (GOAU3) tinha bm 12,00 e passa a 5,38; era a observação da cauda"},
    {"variable": "ln_bm", "signal_date": "2015-12-31",
     "reason": "limite superior (w25) de 2,844 para 2,336: a linha corrigida BR_CVM_008656 (GOAU3) tinha ln_bm 2,979 e passa a 2,177; era a observação da cauda"},
]
SCENARIO_EXCEPTIONS = {}
BASE_FILES = ("manifest.json", "config_used.json", "base_principal.parquet", "observacoes_auditadas.parquet")


def bloco8():
    spec = importlib.util.spec_from_file_location("trava_bloco8", BLOCO8_LOCK)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def config(m, keys_path: Path) -> dict:
    cfg = json.loads((B / "config_used.json").read_text("utf8"))
    columns = pl.read_parquet_schema(B / "base_principal.parquet")
    history = {"group": "company_id", "columns": {"company_rows_main": {"count": "rows"},
                                                  "company_rows_common": {"count": "rows", "where": "complete_" + cfg["minimum_observation_scenarios"]["common_set"]},
                                                  "prior_eligible_formations": {"count": "prior_dates", "table": "estado_empresa_data.parquet", "date": "formation_date",
                                                                                "where": "formation_eligible", "predecessors": cfg["maturity_predecessors"]}}}
    long = lambda cls: {"kind": "long", "path": str(CELLS), "key": KEY, "column_field": "coluna", "where": {"classe": cls}}
    causes = [m.cause("capitalizacao_auditoria", long("capitalizacao_auditoria"), limit=2.0),
              m.cause("marca_capitalizacao_auditoria", {"kind": "keys", "path": str(keys_path), "key": KEY, "columns": [MARK]})]
    return {"labels": {"a": "viva_20261125", "b": "viva_20261125_auditoria"}, "a": str(OLD_BASE), "b": str(B), "output": str(OUT / "mestra"),
            "table": {"file": "base_principal.parquet", "key": KEY}, "tolerance": m.TOLERANCE, "declared_columns": {"added": [], "removed": [], "type_changes": {}},
            "column_map": m.column_map(cfg, list(columns)), "causes": causes, "row_causes": [],
            "winsorization": {"suffixes": {"_winsor": "limites_winsorizacao.parquet", "_winsor_w25": "limites_winsorizacao_w25.parquet"}, "date_column": "signal_date",
                              "source_date_column": "formation_date", "max_relative_change": 0.10, "exceptions": WINSOR_EXCEPTIONS},
            "history": history, "dictionary": {"file": "dicionario.parquet", "altered": [], "added": [], "removed": []},
            "scenarios": {"file": "sensibilidade.parquet", "key": "scenario", "tolerance": m.SCENARIO_TOLERANCE, "exceptions": SCENARIO_EXCEPTIONS, "added": [], "removed": []}}


def audited_rows(m, column_map: dict, log: pl.DataFrame) -> dict:
    """observacoes_auditadas de A contra B, célula a célula: fora das 22 linhas nada muda; nelas, só colunas que leem market_value, ou a marca."""
    a, b = (m.day(pl.read_parquet(p / "observacoes_auditadas.parquet")) for p in (OLD_BASE, B))
    schema = {"so_a": sorted(set(a.columns) - set(b.columns)), "so_b": sorted(set(b.columns) - set(a.columns)),
              "tipos": {c: [str(a.schema[c]), str(b.schema[c])] for c in a.columns if c in b.columns and a.schema[c] != b.schema[c]}}
    rows = pl.concat([b.join(a, on=KEY, how="anti").select(KEY), a.join(b, on=KEY, how="anti").select(KEY)])
    columns = [c for c in a.columns if c in b.columns and c not in KEY]
    j = a.rename({c: c + "@a" for c in columns}).join(b.rename({c: c + "@b" for c in columns}), on=KEY, how="inner")
    frames = [j.filter(_differs(pl.col(c + "@a"), pl.col(c + "@b"), a.schema[c], b.schema[c], m.TOLERANCE)).select(*KEY, pl.lit(c).alias("coluna")) for c in columns]
    cells = pl.concat(frames) if frames else pl.DataFrame(schema={**{k: pl.String for k in KEY}, "coluna": pl.String})
    expected = log.select(KEY).with_columns(pl.lit(True).alias("@log"))
    reads = {c for c, sources in column_map.items() if "market_value" in sources} | {MARK}
    c = cells.join(expected, on=KEY, how="left").with_columns(pl.col("@log").fill_null(False), pl.col("coluna").is_in(sorted(reads)).alias("@le"))
    loose = c.filter(~pl.col("@log") | ~pl.col("@le"))
    return {"linhas_so_num_lado": rows.height, "colunas_comparadas": len(columns), "celulas": c.height, "por_coluna": dict(sorted(c.group_by("coluna").len().iter_rows())),
            "fora_das_22_linhas_ou_das_colunas": loose.group_by("coluna").len().sort("coluna").rows(), "linhas_com_mudanca": c.select(KEY).n_unique(),
            "esquema": schema, "ok": rows.height == 0 and loose.height == 0 and not any(schema.values()), "colunas_que_leem_market_value": sorted(reads & set(columns))}


def corrected_values(log: pl.DataFrame) -> dict:
    """Nas 22 linhas: market_value de A = me_documental_antes_auditoria e de B = me_documental, e ln_me = ln(market_value), em base_principal e observacoes_auditadas."""
    out, ok = {}, True
    for name in ("base_principal.parquet", "observacoes_auditadas.parquet"):
        frames = {side: pl.read_parquet(folder / name).with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10)).join(log, on=KEY, how="inner")
                  for side, folder in (("a", OLD_BASE), ("b", B))}
        rows = []
        for side, f in frames.items():
            target = "me_documental_antes_auditoria" if side == "a" else "me_documental"
            for r in f.iter_rows(named=True):
                good = r["market_value"] is not None and math.isclose(r["market_value"], r[target], rel_tol=1e-12) and \
                    (r.get("ln_me") is None or math.isclose(r["ln_me"], math.log(r["market_value"]), rel_tol=1e-12))
                rows.append({"lado": side, "company_id": r["company_id"], "formation_date": r["formation_date"], "ok": good})
                ok &= good
        out[name] = {"linhas": {s: f.height for s, f in frames.items()}, "divergentes": [r for r in rows if not r["ok"]]}
        ok &= frames["a"].height == frames["b"].height
    return {"ok": ok, **out}


def limits_over(path: Path, log: pl.DataFrame) -> pl.DataFrame:
    """Os limites acima de 10% que a trava-mestra achou, com as linhas corrigidas da mesma data: a lista que se confere antes de escrever WINSOR_EXCEPTIONS."""
    limits = pl.read_csv(path, infer_schema_length=0)
    over = limits.filter(pl.col("situacao") == "acima_do_limite")
    date = next((c for c in ("signal_date", "formation_date") if c in over.columns), None)
    if over.is_empty() or date is None:
        return over
    corrected = log.group_by("formation_date").agg(pl.col("company_id").sort().str.join(", ").alias("linhas_corrigidas"))
    return over.with_columns(pl.col(date).str.slice(0, 10).alias("@data")).join(corrected, left_on="@data", right_on="formation_date", how="left").drop("@data")


def main():
    (O / "trava.json").unlink(missing_ok=True)  # um resumo anterior nunca sobrevive a esta execução: copiar.py só lê o desta
    approved_formation()
    m = bloco8()
    log = corrections()
    CAUSES.mkdir(parents=True, exist_ok=True)
    (OUT / "mestra").mkdir(exist_ok=True)
    keys_path = CAUSES / "chaves_auditoria.csv"
    log.select(KEY).sort(KEY).write_csv(keys_path)
    cells = pl.read_csv(CELLS, infer_schema_length=0)
    if not (cells["classe"] == "capitalizacao_auditoria").all():
        raise SystemExit("formacao/celulas_B.csv tem célula sem causa: rode comparar_formacao.py")
    cfg = config(m, keys_path)
    path = OUT / "trava.json"
    path.write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    r = run(path)
    checks = {c["checagem"]: c for c in r["checagens"]}
    mestra = Path(cfg["output"])
    table = pl.read_csv(mestra / "trava_mestra_celulas.csv", infer_schema_length=0)
    over = limits_over(mestra / "trava_mestra_limites.csv", log)
    over.write_csv(OUT / "limites_acima_de_10pct.csv")
    res = {"tudo_ok": r["tudo_ok"], "checagens": {k: v["situacao"] for k, v in checks.items()},
           "linhas": {k: checks["linhas"][k] for k in ("novas", "retiradas", "sem_causa")},
           "celulas_por_causa": dict(sorted(table.group_by(pl.col("causa").fill_null(pl.col("situacao"))).len().iter_rows())),
           "fora_das_causas": table.filter(~pl.col("situacao").is_in(["com_causa", "recalculado"])).group_by("coluna", "situacao").len().sort("coluna").rows(),
           "causas_sem_celula": r["causas_sem_celula"], "limites_acima_de_10pct": over.height, "excecoes_de_limite": WINSOR_EXCEPTIONS}
    ok = r["tudo_ok"]
    res["observacoes_auditadas"] = audited_rows(m, cfg["column_map"], log)
    res["valores_corrigidos"] = corrected_values(log)
    ok &= res["observacoes_auditadas"]["ok"] and res["valores_corrigidos"]["ok"]
    res["tudo_ok"] = ok
    res["sha256"] = {**{n: compute_file_sha256(B / n) for n in BASE_FILES}, "base.json": compute_file_sha256(RUN / "base.json")}
    (O / "trava.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")
    print(json.dumps(res, ensure_ascii=False, default=str)[:6000])
    if not ok:
        sys.exit("a base nova difere da viva_20261125 além das 22 linhas (trava.json, trava/mestra e trava/limites_acima_de_10pct.csv)")


if __name__ == "__main__":
    main()
