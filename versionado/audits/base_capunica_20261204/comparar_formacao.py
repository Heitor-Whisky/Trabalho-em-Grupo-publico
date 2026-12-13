"""Passo 4: a trava das formações A e B refeitas com a capitalização única, cada uma contra a da rodada3 (C:/motor_execucoes/rodada3_formacao), arquivo por arquivo e sem
tolerância.

Executar da raiz, depois das duas formações: python data/audits/base_capunica_20261204/comparar_formacao.py
Adaptado de data/audits/auditoria_20261128/base_viva/comparar_formacao.py. O mecanismo: a formação lê da capitalização só me_documental do mês da formação, que vira
market_value (marketdata/services/market_signals.py); não há quebra por tamanho, carteira ou ranque na formação, então nada de outra linha nem de outra coluna pode mudar.
A trava exige:
- todo arquivo de resultado da rodada3 presente na nova e nenhum a mais; arquivos iguais byte a byte, menos painel_formacao.parquet e manifest.json; um parquet ou CSV de
  sha256 diferente é comparado célula a célula e só passa sem célula diferente;
- no painel, as mesmas linhas, e célula diferente só em market_value, numa linha (company_id, data) cujo mês tem correcao_unica, com o valor antes =
  me_documental_antes_unica e o depois = me_documental (vazio só com vazio; números a 1e-12 relativo). A classe é capitalizacao_unica:<correcao_unica>. Ao contrário da
  auditoria, que só trocava valor por valor, aqui uma linha pode ganhar valor (A e B:recuo_fre) ou perder (C);
- toda linha da formação cujo mês tem correcao_unica que muda o valor tem a sua célula, e toda linha da formação nova lê exatamente o me_documental novo (valores_lidos);
- no manifesto, só mudam a capitalização (caminho e sha256), a pasta de saída e a contagem market_signals.filled.market_value, esta só se recontada nos dois painéis e
  igual à da rodada3 mais as que ganham menos as que perdem; a identidade do código tem de ser a mesma (desde 3efd4b2, nada mudou em marketdata/).
Um ruído (diferença relativa até 1e-9) é contado como ruido_regressao e reprova, como sem_causa: com o mesmo código, a formação sai bit a bit.
A formação de base é a que a rodada3_base leu: o painel da B tem o sha256 do manifest da viva_20261125_rodada3.
Saídas: formacao/comparacao.json e formacao/celulas_<A|B>.csv (as células diferentes, com a classe), que configurar_base.py e a trava leem.
"""
import json
import sys
from pathlib import Path

import polars as pl

from comum import (CAPITALIZATION, FORMATION, KEY, O, OLD_BASE, OLD_CAP_SHA, OLD_CAPITALIZATION, OLD_FORMATION, PANEL_TABLE, approved_capitalization, assert_writable,
                   close, corrections, formation_digests, guard_published, norm, old_base_inputs, on_formation, require_snapshot, sha, write_json)

FLOAT_TOLERANCE = 0.0
NOISE = 1e-9
KEYS = {PANEL_TABLE: KEY, "retornos_formacao.parquet": KEY, "demonstracoes_anteriores.parquet": ["formation_date", "company_id", "reference_date"],
        "candidatos_liquidez.parquet": ["company_id", "formation_date", "instrument_id"], "selecao_instrumentos.csv": KEY}
MANIFEST_CHANGES = {"config.inputs.market_capitalization", "config.output"}
FILLED = "market_signals.filled.market_value"
CELL_SCHEMA = {"tabela": pl.String, **{k: pl.String for k in KEY}, "coluna": pl.String, "classe": pl.String, "mudanca": pl.String, "antes": pl.String, "depois": pl.String}


def read(path: Path) -> pl.DataFrame:
    frame = pl.read_parquet(path) if path.suffix == ".parquet" else pl.read_csv(path, infer_schema_length=0)
    return frame.with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10)) if "formation_date" in frame.columns else frame


def cells(old: pl.DataFrame, new: pl.DataFrame, key: list) -> tuple:
    """(linhas só na antiga, linhas só na nova, células diferentes: chave, coluna, antes, depois, rel). A regra de comparar.py do Bloco 8 (a da auditoria)."""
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


def manifest_check(old: dict, new: dict, old_panel: pl.DataFrame, new_panel: pl.DataFrame, cap_sha: str, expected_filled_delta: int) -> dict:
    """Os campos do manifesto que mudaram: a capitalização (inputs comparados por sha256), a saída e a contagem de market_value preenchido, recontada nos dois painéis."""
    a, b = flat({k: v for k, v in old.items() if k != "inputs"}), flat({k: v for k, v in new.items() if k != "inputs"})
    changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    identity = [k for k in changed if k == "code" or k.startswith("code_identity")]
    filled = {"antes": a.get(FILLED), "depois": b.get(FILLED), "recontado_antes": int(old_panel["market_value"].is_not_null().sum()),
              "recontado_depois": int(new_panel["market_value"].is_not_null().sum()), "esperado_ganham_menos_perdem": expected_filled_delta}
    filled["ok"] = (filled["antes"] == filled["recontado_antes"] and filled["depois"] == filled["recontado_depois"]
                    and filled["depois"] - filled["antes"] == expected_filled_delta) if a.get(FILLED) is not None else False
    loose = [k for k in changed if k not in MANIFEST_CHANGES and k not in identity and not (k == FILLED and filled["ok"])]
    ia, ib = ({norm(k): v for k, v in m["inputs"].items()} for m in (old, new))
    ca, cb = ([k for k in i if k.endswith("/" + CAPITALIZATION.name.casefold())] for i in (ia, ib))
    inputs_ok = len(ca) == 1 and len(cb) == 1 and ia[ca[0]] == OLD_CAP_SHA and ib[cb[0]] == cap_sha and \
        ca[0].endswith(norm("ff3_capitalizacao_auditoria_20261128/" + OLD_CAPITALIZATION.name)) and \
        cb[0].endswith(norm("ff3_capitalizacao_unica_20261203/" + CAPITALIZATION.name)) and \
        {k: v for k, v in ia.items() if k != ca[0]} == {k: v for k, v in ib.items() if k != cb[0]}
    return {"campos_mudados": changed, "fora_do_esperado": loose, "market_value_preenchido": filled, "insumos_ok": inputs_ok, "identidade_do_codigo_igual": not identity,
            "ok": not loose and inputs_ok and not identity}


def classify(diff: pl.DataFrame, fixes: pl.DataFrame, table: str) -> pl.DataFrame:
    """capitalizacao_unica:<correcao_unica> para a célula de market_value do painel cuja linha tem correção no mês, com antes e depois iguais aos da capitalização; ruído e o
    resto reprovam."""
    expected = on_formation(diff.select(KEY).unique(), fixes).select(*KEY, "classe", "mudanca", pl.col("antes").alias("@antes"), pl.col("depois").alias("@depois"))
    d = diff.join(expected, on=KEY, how="left")

    def ok(r) -> bool:
        if r["classe"] is None:
            return False
        try:
            before = None if r["antes"] is None else float(r["antes"])
            after = None if r["depois"] is None else float(r["depois"])
        except (TypeError, ValueError):
            return False
        return close(before, r["@antes"]) and close(after, r["@depois"])

    capital = (pl.lit(table == PANEL_TABLE) & (pl.col("coluna") == "market_value")
               & pl.struct("antes", "depois", "classe", "@antes", "@depois").map_elements(ok, return_dtype=pl.Boolean))
    cls = pl.when(capital).then(pl.col("classe")).when((pl.col("rel") <= NOISE).fill_null(False)).then(pl.lit("ruido_regressao")).otherwise(pl.lit("sem_causa"))
    return d.with_columns(cls.alias("classe"), pl.when(capital).then(pl.col("mudanca")).otherwise(pl.lit(None, pl.String)).alias("mudanca")).select(
        pl.lit(table).alias("tabela"), *KEY, "coluna", "classe", "mudanca", "antes", "depois")


def read_values(new_panel: pl.DataFrame, fixes: pl.DataFrame) -> dict:
    """Toda linha da formação nova cujo mês tem correcao_unica lê o me_documental novo (vazio com vazio)."""
    f = on_formation(new_panel.select(*KEY, "market_value"), fixes)
    wrong = f.filter(~pl.struct("market_value", "depois").map_elements(lambda r: close(r["market_value"], r["depois"]), return_dtype=pl.Boolean))
    return {"linhas": f.height, "diferentes": wrong.height, "exemplos": wrong.select(*KEY, "correcao_unica", "market_value", "depois").head(20).rows(), "ok": wrong.height == 0}


def compare(run: str, fixes: pl.DataFrame, cap_sha: str) -> tuple:
    old, new = OLD_FORMATION / run / "resultado", FORMATION / run / "resultado"
    files_old = {p.relative_to(old).as_posix() for p in old.rglob("*") if p.is_file()}
    files_new = {p.relative_to(new).as_posix() for p in new.rglob("*") if p.is_file()}
    out = {"so_na_antiga": sorted(files_old - files_new), "so_na_nova": sorted(files_new - files_old), "iguais": 0, "por_celula": {}, "diferentes": []}
    old_panel, new_panel = read(old / PANEL_TABLE), read(new / PANEL_TABLE)
    touched = on_formation(old_panel.select(KEY), fixes)
    moving = touched.filter(pl.col("mudanca") != "na_na")
    delta = int((moving["mudanca"] == "na_valor").sum()) - int((moving["mudanca"] == "valor_na").sum())
    frames = []
    for name in sorted(files_old & files_new):
        a, b = old / name, new / name
        if sha(a) == sha(b):
            out["iguais"] += 1
            continue
        if name == "manifest.json":
            out["manifesto"] = manifest_check(json.loads(a.read_text("utf8")), json.loads(b.read_text("utf8")), old_panel, new_panel, cap_sha, delta)
            continue
        if Path(name).suffix not in (".parquet", ".csv"):
            out["diferentes"].append(name)
            continue
        fa, fb = (old_panel, new_panel) if name == PANEL_TABLE else (read(a), read(b))
        key = KEYS.get(name)
        if key is None:
            if not fa.equals(fb):
                out["diferentes"].append(name)
            else:
                out["por_celula"][name] = {"celulas": 0, "nota": "bytes diferentes, quadro igual"}
                out["diferentes"].append(f"{name}: bytes diferentes com o quadro igual (mesmo código e insumos: os bytes também têm de ser iguais)")
            continue
        only_old, only_new, diff = cells(fa, fb, key)
        if only_old.height or only_new.height:
            out["diferentes"].append(f"{name}: {only_old.height} linhas só na antiga, {only_new.height} só na nova")
        tagged = classify(diff.select(*KEY, "coluna", "antes", "depois", "rel"), fixes, name) if diff.height else None
        out["por_celula"][name] = {"celulas": diff.height, **({"por_classe": dict(sorted(tagged.group_by("classe").len().iter_rows()))} if tagged is not None else {})}
        if tagged is not None:
            frames.append(tagged)
    found = pl.concat(frames) if frames else pl.DataFrame(schema=CELL_SCHEMA)
    capital = found.filter(pl.col("classe").str.starts_with("capitalizacao_unica:"))
    got = capital.select(KEY).unique()
    expected = moving.select(KEY).unique()
    out["capitalizacao_unica"] = {"celulas": capital.height, "linhas_esperadas": expected.height,
                                  "por_classe_e_mudanca": {f"{c}|{m}": n for c, m, n in capital.group_by("classe", "mudanca").len().sort("classe", "mudanca").iter_rows()},
                                  "esperadas_sem_celula": expected.join(got, on=KEY, how="anti").sort(KEY).rows(),
                                  "linhas_com_correcao_sem_mudanca": touched.filter(pl.col("mudanca") == "na_na").height}
    out["valores_lidos"] = read_values(new_panel, fixes)
    out["sem_causa"] = found.filter(pl.col("classe") == "sem_causa").head(50).rows()
    out["ruido_regressao"] = found.filter(pl.col("classe") == "ruido_regressao").head(50).rows()
    out["ok"] = (not out["so_na_antiga"] and not out["so_na_nova"] and not out["diferentes"] and out.get("manifesto", {}).get("ok", False)
                 and not out["sem_causa"] and not out["ruido_regressao"] and capital.height == expected.height == got.height
                 and not out["capitalizacao_unica"]["esperadas_sem_celula"] and out["valores_lidos"]["ok"])
    return out, found


def baseline() -> dict:
    """A formação B da rodada3 é a que a rodada3_base leu: o painel tem o sha256 que o manifest da viva_20261125_rodada3 registrou."""
    path = OLD_FORMATION / "B/resultado" / PANEL_TABLE
    inputs = old_base_inputs()
    recorded = inputs.get(norm(path)) or inputs.get(norm(path.resolve()))
    found = sha(path)
    if not recorded or found != recorded:
        raise SystemExit(f"a formação B da rodada3 não é a que a viva_20261125_rodada3 leu: {found} contra {recorded}")
    return {"painel_B_rodada3": found, "base": str(OLD_BASE)}


def main():
    guard_published()
    cap = approved_capitalization()
    require_snapshot()
    out = O / "formacao"
    assert_writable(out)
    out.mkdir(exist_ok=True)
    for name in ("comparacao.json", "celulas_A.csv", "celulas_B.csv"):  # um resultado anterior nunca sobrevive a esta execução
        (out / name).unlink(missing_ok=True)
    fixes = corrections()
    result = {"capitalizacao_sha256": cap["sha256"], "formacao_de_base": baseline(),
              "correcoes": {"linhas_mensais": fixes.height, "por_classe_e_mudanca": {f"{c}|{m}": n for c, m, n in
                                                                                    fixes.group_by("classe", "mudanca").len().sort("classe", "mudanca").iter_rows()}}}
    for run in ("A", "B"):
        result[run], found = compare(run, fixes, cap["sha256"])
        found.sort("tabela", *KEY, "coluna").write_csv(out / f"celulas_{run}.csv")
    result["tudo_ok"] = result["A"]["ok"] and result["B"]["ok"]
    result["sha256"] = formation_digests()
    if sha(CAPITALIZATION) != cap["sha256"]:
        raise SystemExit("a capitalização única mudou durante a comparação: rode de novo")
    write_json(out / "comparacao.json", result)
    print(json.dumps({k: result[k] for k in ("tudo_ok", "correcoes")} | {r: {k: result[r][k] for k in ("ok", "capitalizacao_unica", "sem_causa", "diferentes")}
                                                                         for r in ("A", "B")}, ensure_ascii=False, default=str)[:6000])
    if not result["tudo_ok"]:
        sys.exit("a formação nova difere da da rodada3 além do que a capitalização única explica (formacao/comparacao.json)")


if __name__ == "__main__":
    main()
