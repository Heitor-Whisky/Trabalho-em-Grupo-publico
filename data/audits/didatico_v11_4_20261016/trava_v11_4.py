"""Trava da base v11.4 contra a v11.3.1: as mesmas linhas e os mesmos valores; só colunas, cenários e entradas de dicionário novos.

Executar da raiz, depois da base e do Gretl: python data/audits/didatico_v11_4_20261016/trava_v11_4.py
Compara data/exports/mestrado_didatico_v11_4_20261016 com data/exports/mestrado_didatico_v11_3_1_20261016:
- base_principal, observacoes_auditadas e base_gretl: mesmas linhas na mesma ordem e todas as colunas da v11.3.1 idênticas; as colunas a
  mais têm de ser exatamente as marcas novas (NOVAS_BASE, NOVAS_GRETL; a auditoria leva as mesmas colunas novas que a base);
- sensibilidade: as linhas da v11.3.1 idênticas nas colunas dela; as linhas a mais só com os cenários novos (CENARIOS_NOVOS);
- dicionario: toda entrada da v11.3.1 idêntica; as novas só para colunas exportadas;
- restricoes_gretl.inp: o texto da v11.3.1 é o começo do da v11.4;
- toda outra tabela Parquet da v11.3.1 idêntica, e os CSV dela iguais byte a byte, salvo os que a política csv_outputs deixa só em Parquet;
- Gretl: as contagens da v11.3.1 (linhas *_ROWS=) iguais em saida_gretl.txt.
Saída: trava_v11_4.json na pasta da v11.4; termina com erro se algo diferir.
"""
import hashlib
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
A = ROOT / "data/exports/mestrado_didatico_v11_3_1_20261016"
B = ROOT / "data/exports/mestrado_didatico_v11_4_20261016"
FLAGS = ["escala_suspeita", "preco_abaixo_1", "volume_baixo", "patrimonio_negativo", "salto_ativo", "entrega_atrasada", "receita_negativa", "primeira_versao_ausente"]
NOVAS_BASE = set(FLAGS) | {"setor_fca_na_data", "macrossetor_fca_na_data", "provento_repetido_estado"}
NOVAS_GRETL = {"scale_alert", "price_lt_1", "low_volume", "neg_equity", "asset_jump", "late_filing", "neg_revenue", "first_missing", "macro_fca"}
CENARIOS_NOVOS = {"sem_" + f for f in FLAGS} | {"deslistagem_menos_30", "deslistagem_menos_100", "e10_limite_inferior", "e10_limite_superior"}
PARQUET_ONLY = {"observacoes_auditadas", "estado_empresa_data"}
SPECIAL = {"base_principal", "base_gretl", "observacoes_auditadas", "sensibilidade", "dicionario"}
SKIP = {"manifest.json", "config_used.json", "summary.json", "abrir_no_gretl.inp", "restricoes_gretl.inp", "saida_gretl.txt"}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rows_and_columns(name, new_expected):
    a, b = pl.read_parquet(A / f"{name}.parquet"), pl.read_parquet(B / f"{name}.parquet")
    extra = set(b.columns) - set(a.columns)
    return {"linhas_v11_3_1": a.height, "linhas_v11_4": b.height, "colunas_antigas_identicas": b.height == a.height and b.select(a.columns).equals(a),
            "faltando": sorted(set(a.columns) - set(b.columns)), "colunas_novas": sorted(extra), "colunas_novas_esperadas": extra == new_expected}


def main():
    out = {"base_principal": rows_and_columns("base_principal", NOVAS_BASE), "observacoes_auditadas": rows_and_columns("observacoes_auditadas", NOVAS_BASE),
           "base_gretl": rows_and_columns("base_gretl", NOVAS_GRETL)}
    a, b = pl.read_parquet(A / "sensibilidade.parquet"), pl.read_parquet(B / "sensibilidade.parquet")
    added = b.slice(a.height)
    out["sensibilidade"] = {"linhas_antigas_identicas": b.head(a.height).select(a.columns).equals(a), "cenarios_novos": added["scenario"].to_list(),
                            "cenarios_esperados": set(added["scenario"].to_list()) == CENARIOS_NOVOS and added.height == len(CENARIOS_NOVOS)}
    da, db = pl.read_parquet(A / "dicionario.parquet"), pl.read_parquet(B / "dicionario.parquet")
    old_rows = db.filter(pl.col("variable").is_in(da["variable"].to_list())).join(da.select("variable").with_row_index("_o"), on="variable").sort("_o").drop("_o")
    exported = set(pl.read_parquet_schema(B / "base_principal.parquet")) | set(pl.read_parquet_schema(B / "base_gretl.parquet")) | set(db["variable"].to_list())
    new_rows = db.filter(~pl.col("variable").is_in(da["variable"].to_list()))
    out["dicionario"] = {"entradas_v11_3_1": da.height, "entradas_v11_4": db.height, "entradas_antigas_identicas": old_rows.select(da.columns).equals(da),
                         "entradas_novas": new_rows.height, "novas_sem_coluna_exportada": [v for v in new_rows["variable"].to_list() if v not in exported]}
    ra, rb = (A / "restricoes_gretl.inp").read_text("utf8"), (B / "restricoes_gretl.inp").read_text("utf8")
    out["restricoes_gretl"] = {"v11_3_1_e_o_comeco": rb.startswith(ra), "linhas_novas": len(rb.splitlines()) - len(ra.splitlines())}
    differ, missing = [], []
    for p in sorted(A.iterdir()):
        if not p.is_file() or p.name in SKIP or p.name.startswith("trava_") or p.suffix not in (".parquet", ".csv", ".inp"):
            continue
        if p.stem in SPECIAL:
            continue
        q = B / p.name
        if not q.exists():
            if not (p.suffix == ".csv" and p.stem in PARQUET_ONLY):
                missing.append(p.name)
            continue
        same = pl.read_parquet(p).equals(pl.read_parquet(q)) if p.suffix == ".parquet" else digest(p) == digest(q)
        if not same:
            differ.append(p.name)
    out["outras_tabelas"] = {"diferentes": differ, "faltando": missing, "so_parquet_por_politica": sorted(f"{s}.csv" for s in PARQUET_ONLY if not (B / f"{s}.csv").exists())}
    counts = lambda folder: [l for l in (folder / "saida_gretl.txt").read_text("utf8", errors="replace").splitlines() if "_ROWS=" in l] if (folder / "saida_gretl.txt").is_file() else None
    ca, cb = counts(A), counts(B)
    out["gretl"] = {"contagens_v11_3_1_iguais": cb is not None and all(l in cb for l in ca), "contagens_novas": [l for l in (cb or []) if l not in ca]}
    ok = (all(out[k]["colunas_antigas_identicas"] and out[k]["colunas_novas_esperadas"] and not out[k]["faltando"] for k in ("base_principal", "observacoes_auditadas", "base_gretl"))
          and out["sensibilidade"]["linhas_antigas_identicas"] and out["sensibilidade"]["cenarios_esperados"]
          and out["dicionario"]["entradas_antigas_identicas"] and not out["dicionario"]["novas_sem_coluna_exportada"]
          and out["restricoes_gretl"]["v11_3_1_e_o_comeco"] and not differ and not missing and out["gretl"]["contagens_v11_3_1_iguais"])
    out["trava_ok"] = ok
    (B / "trava_v11_4.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if not ok:
        raise SystemExit("trava v11.4: diferença fora das colunas, cenários e entradas novas")


if __name__ == "__main__":
    main()
