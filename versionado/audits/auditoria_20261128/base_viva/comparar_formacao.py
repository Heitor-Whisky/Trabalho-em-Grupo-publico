"""Passo 2: a trava das formações A e B refeitas com a capitalização da auditoria, cada uma contra a mesma rodada do Bloco 8, arquivo por arquivo.

Executar da raiz, depois das duas formações: python data/audits/auditoria_20261128/base_viva/comparar_formacao.py
A formação lê da capitalização só me_documental do mês da formação, que vira market_value (marketdata/services/market_signals.py); não há quebra por tamanho, carteira ou
ranque na formação, então nada de outra linha pode mudar. A trava exige:
- todo arquivo de resultado da rodada do Bloco 8 presente na nova e nenhum a mais;
- arquivos iguais byte a byte, menos painel_formacao.parquet e manifest.json; um parquet ou CSV de sha256 diferente é comparado célula a célula e só passa sem célula diferente;
- no painel, as mesmas linhas, e célula diferente só em market_value, exatamente nas 22 linhas do log, com o valor antes = me_documental_antes_auditoria e o depois =
  me_documental (diferença relativa até 1e-12): classe capitalizacao_auditoria. A comparação é exata: no Bloco 8, a formação B contra a A, com o mesmo código, saiu bit a
  bit, e um ruído aqui, que a base em pontos percentuais tornaria visível, pede investigação antes da base. Ele é contado como ruido_regressao e reprova, como sem_causa;
- no manifesto, só mudam a capitalização (caminho e sha256) e a pasta de saída; a identidade do código é comparada e informada.
Saídas: formacao/comparacao.json e formacao/celulas_<A|B>.csv (as células diferentes, com a classe), que a trava da base lê.
"""
import json
import math
import sys
from pathlib import Path

import polars as pl

from comum import CAPITALIZATION, FORMATION, KEY, O, OLD_CAPITALIZATION, OLD_FORMATION, corrections, norm

from marketdata.utils.files import compute_file_sha256

FLOAT_TOLERANCE = 0.0
NOISE = 1e-9
VALUE_TOLERANCE = 1e-12
PANEL = "painel_formacao.parquet"
KEYS = {PANEL: KEY, "retornos_formacao.parquet": KEY, "demonstracoes_anteriores.parquet": ["formation_date", "company_id", "reference_date"],
        "candidatos_liquidez.parquet": ["company_id", "formation_date", "instrument_id"], "selecao_instrumentos.csv": KEY}
MANIFEST_CHANGES = {"config.inputs.market_capitalization", "config.output"}


def read(path: Path) -> pl.DataFrame:
    frame = pl.read_parquet(path) if path.suffix == ".parquet" else pl.read_csv(path, infer_schema_length=0)
    return frame.with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10)) if "formation_date" in frame.columns else frame


def cells(old: pl.DataFrame, new: pl.DataFrame, key: list) -> tuple:
    """(linhas só na antiga, linhas só na nova, células diferentes: chave, coluna, antes, depois, rel). Mesma regra de comparar.py do Bloco 8."""
    if old.columns != new.columns:
        raise SystemExit(f"colunas diferentes: {sorted(set(old.columns) ^ set(new.columns))}")
    only_old = old.join(new, on=key, how="anti", nulls_equal=True)
    only_new = new.join(old, on=key, how="anti", nulls_equal=True)
    both = old.join(new, on=key, how="inner", suffix="__novo", nulls_equal=True)
    parts = []
    for c in old.columns:
        if c in key:
            continue
        x, y = both[c], both[f"{c}__novo"]
        rel = pl.lit(None, pl.Float64)
        if x.dtype.is_float():
            bad = (((x - y).abs() > FLOAT_TOLERANCE) | (x.is_null() != y.is_null()) | (x.is_nan().fill_null(False) != y.is_nan().fill_null(False))).fill_null(False)
            rel = (pl.col(c) - pl.col(f"{c}__novo")).abs() / pl.max_horizontal(pl.col(c).abs(), pl.col(f"{c}__novo").abs())
        elif isinstance(x.dtype, pl.List):
            bad = pl.Series([p != q for p, q in zip(x.to_list(), y.to_list())], dtype=pl.Boolean)
        else:
            bad = ~x.eq_missing(y)
        if bad.any():
            text = (lambda e: e.list.join("|")) if isinstance(x.dtype, pl.List) else (lambda e: e.cast(pl.String))
            parts.append(both.filter(bad).select(*key, pl.lit(c).alias("coluna"), text(pl.col(c)).alias("antes"), text(pl.col(f"{c}__novo")).alias("depois"), rel.alias("rel")))
    schema = {**{k: pl.String for k in key}, "coluna": pl.String, "antes": pl.String, "depois": pl.String, "rel": pl.Float64}
    return only_old, only_new, pl.concat(parts) if parts else pl.DataFrame(schema=schema)


def flat(value, prefix=""):
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            out |= flat(v, f"{prefix}.{k}" if prefix else str(k))
        return out
    return {prefix: value}


def manifest_check(old: dict, new: dict) -> dict:
    """Os campos do manifesto que mudaram: só a capitalização e a saída podem; inputs é comparado por sha256, com a capitalização trocada."""
    a, b = flat({k: v for k, v in old.items() if k != "inputs"}), flat({k: v for k, v in new.items() if k != "inputs"})
    changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    identity = [k for k in changed if k == "code" or k.startswith("code_identity")]
    loose = [k for k in changed if k not in MANIFEST_CHANGES and k not in identity]
    ia, ib = ({norm(k): v for k, v in m["inputs"].items()} for m in (old, new))
    cap_a, cap_b = norm(OLD_CAPITALIZATION.resolve()), norm(CAPITALIZATION.resolve())
    inputs_ok = ia.get(cap_a) == compute_file_sha256(OLD_CAPITALIZATION) and ib.get(cap_b) == compute_file_sha256(CAPITALIZATION) and \
        {k: v for k, v in ia.items() if k != cap_a} == {k: v for k, v in ib.items() if k != cap_b}
    return {"campos_mudados": changed, "fora_do_esperado": loose, "insumos_ok": inputs_ok, "identidade_do_codigo_igual": not identity, "ok": not loose and inputs_ok}


def classify(diff: pl.DataFrame, log: pl.DataFrame, table: str) -> pl.DataFrame:
    expected = log.select("company_id", "formation_date", "me_documental", "me_documental_antes_auditoria").with_columns(pl.lit(True).alias("@log"))
    d = diff.join(expected, on=KEY, how="left").with_columns(pl.col("@log").fill_null(False))

    def ok(r) -> bool:
        if r["me_documental"] is None or r["me_documental_antes_auditoria"] is None:
            return False
        try:
            before, after = float(r["antes"]), float(r["depois"])
        except (TypeError, ValueError):
            return False
        return math.isclose(before, r["me_documental_antes_auditoria"], rel_tol=VALUE_TOLERANCE) and math.isclose(after, r["me_documental"], rel_tol=VALUE_TOLERANCE)

    capital = (pl.lit(table == PANEL) & (pl.col("coluna") == "market_value") & pl.col("@log")
               & pl.struct("antes", "depois", "me_documental", "me_documental_antes_auditoria").map_elements(ok, return_dtype=pl.Boolean))
    return d.with_columns(pl.when(capital).then(pl.lit("capitalizacao_auditoria")).when((pl.col("rel") <= NOISE).fill_null(False)).then(pl.lit("ruido_regressao"))
                          .otherwise(pl.lit("sem_causa")).alias("classe")).select(pl.lit(table).alias("tabela"), *KEY, "coluna", "classe", "antes", "depois")


def compare(run: str, log: pl.DataFrame) -> tuple:
    old, new = OLD_FORMATION / run / "resultado", FORMATION / run / "resultado"
    files_old = {p.relative_to(old).as_posix() for p in old.rglob("*") if p.is_file()}
    files_new = {p.relative_to(new).as_posix() for p in new.rglob("*") if p.is_file()}
    out = {"so_na_antiga": sorted(files_old - files_new), "so_na_nova": sorted(files_new - files_old), "iguais": 0, "por_celula": {}, "diferentes": []}
    frames = []
    for name in sorted(files_old & files_new):
        a, b = old / name, new / name
        if compute_file_sha256(a) == compute_file_sha256(b):
            out["iguais"] += 1
            continue
        if name == "manifest.json":
            out["manifesto"] = manifest_check(json.loads(a.read_text("utf8")), json.loads(b.read_text("utf8")))
            continue
        if Path(name).suffix not in (".parquet", ".csv"):
            out["diferentes"].append(name)
            continue
        fa, fb = read(a), read(b)
        key = KEYS.get(name)
        if key is None:
            if not fa.equals(fb):
                out["diferentes"].append(name)
            else:
                out["por_celula"][name] = {"celulas": 0}
            continue
        only_old, only_new, diff = cells(fa, fb, key)
        if only_old.height or only_new.height:
            out["diferentes"].append(f"{name}: {only_old.height} linhas só na antiga, {only_new.height} só na nova")
        tagged = classify(diff.select(*KEY, "coluna", "antes", "depois", "rel"), log, name) if diff.height else None
        out["por_celula"][name] = {"celulas": diff.height, **({"por_classe": dict(sorted(tagged.group_by("classe").len().iter_rows()))} if tagged is not None else {})}
        if tagged is not None:
            frames.append(tagged)
    found = pl.concat(frames) if frames else pl.DataFrame(schema={"tabela": pl.String, **{k: pl.String for k in KEY}, "coluna": pl.String, "classe": pl.String,
                                                                     "antes": pl.String, "depois": pl.String})
    capital = found.filter(pl.col("classe") == "capitalizacao_auditoria").select(KEY).unique()
    expected = log.select(KEY).unique()
    out["capitalizacao_auditoria"] = {"celulas": capital.height, "linhas_do_log": expected.height,
                                      "log_sem_celula": expected.join(capital, on=KEY, how="anti").sort(KEY).rows()}
    out["sem_causa"] = found.filter(pl.col("classe") == "sem_causa").head(50).rows()
    out["ruido_regressao"] = found.filter(pl.col("classe") == "ruido_regressao").head(50).rows()
    out["ok"] = (not out["so_na_antiga"] and not out["so_na_nova"] and not out["diferentes"] and out.get("manifesto", {}).get("ok", False)
                 and not out["sem_causa"] and not out["ruido_regressao"] and capital.height == expected.height == log.height and not out["capitalizacao_auditoria"]["log_sem_celula"])
    return out, found


def main():
    log = corrections()
    out = O / "formacao"
    out.mkdir(exist_ok=True)
    for name in ("comparacao.json", "celulas_A.csv", "celulas_B.csv"):  # um resultado anterior nunca sobrevive a esta execução
        (out / name).unlink(missing_ok=True)
    result = {"log": {"linhas": log.height, "datas": log["formation_date"].n_unique()}}
    for run in ("A", "B"):
        result[run], found = compare(run, log)
        found.sort("tabela", *KEY, "coluna").write_csv(out / f"celulas_{run}.csv")
    result["tudo_ok"] = result["A"]["ok"] and result["B"]["ok"]
    result["sha256"] = {"celulas_B.csv": compute_file_sha256(out / "celulas_B.csv"), "painel_B": compute_file_sha256(FORMATION / "B/resultado" / PANEL)}
    (out / "comparacao.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")
    print(json.dumps(result, ensure_ascii=False, default=str)[:4000])
    if not result["tudo_ok"]:
        sys.exit("a formação nova difere da do Bloco 8 além das 22 linhas de market_value (formacao/comparacao.json)")


if __name__ == "__main__":
    main()
