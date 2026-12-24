"""Etapa 2: as células do painel que mudaram do anterior para o novo, cada uma com a causa que a publicação do novo aceitou (só leitura). Cópia fiel
de data/audits/rodada5_base_20261212/celulas_painel.py.

O mecanismo: a trava da publicação (marketdata/live/release.py) só registra um painel porque toda mudança dele, por (coluna, companhia), tem causa:
uma regra do recibo (versionado/live/regras_release, "mudança de regra: ...") ou documento novo da companhia ("<rótulo>: documentos novos ou
reapresentados da companhia"). A decisão fica em data/live/<rótulo>/mudancas_vs_<anterior>.parquet. Aqui cada célula diferente (exata, sem
tolerância) ganha a classe:
- ruido: diferença que rules.differs não conta (números a 1e-9 relativo, com piso 1), como o release;
- regra: (coluna, companhia) com causa de regra no release;
- documento_novo: (coluna, companhia) com causa de documento novo;
- inesperada: o resto (reprova; não deveria existir, porque a publicação passou).
A coluna `regras` lista, só para leitura, as regras que marcaram a fonte da célula na publicação (fontes_mudadas.parquet, visão PIT; _restated pela
reapresentada). Uma chave (companhia, data) só num dos painéis só pode ser de companhia com documento novo.
Saídas: painel/celulas_painel.csv e conferencia_painel.json.
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.cadeia_base.comum import (NEW_DOCS, NO_CAUSE, NOISE, PK, RULE, RULE_CAUSE_PREFIX, _text, approved_preflight, exact_differs, identity, module,
                                          read_json, sha, write_json)
from marketdata.live import rules as rule_files

SCHEMA = {"company_id": pl.String, "reference_date": pl.String, "coluna": pl.String, "antes": pl.String, "depois": pl.String, "classe": pl.String, "regras": pl.String}
IDENTITY = ("comum", "config", "celulas_painel")


def day(frame: pl.DataFrame) -> pl.DataFrame:
    return frame.with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))


def new_column_rule(column: str, rules: list):
    """A regra que cria a coluna nova, ou None. A regra com marcas só responde pelo nome exato: algumas têm ``colunas`` ["*"], limitado pelas marcas de cada
    célula, e uma coluna nova não tem célula antiga em que ler a marca (revisão do PR 203, A1). A regra sem marcas responde como sempre."""
    name = rule_files.base_name(column)
    exact = next((r["id"] for r in rules if rule_files.marked(r) and name in r["colunas"]), None)
    return exact or rule_files.rule_of(column, rules, "colunas")


def main(c):
    approved_preflight(c)
    old, new = day(pl.read_parquet(c.OLD_PANEL)), day(pl.read_parquet(c.PANEL))
    changes = pl.read_parquet(c.CHANGES).select("coluna", "company_id", "causa").unique()
    if changes.group_by("coluna", "company_id").len().filter(pl.col("len") > 1).height:
        raise SystemExit(f"mudancas_vs_{c.PREVIOUS} tem mais de uma causa por (coluna, companhia)")
    new_docs = sorted(changes.filter(pl.col("causa") == c.NEW_DOCS_CAUSE)["company_id"].unique().to_list())
    only_old, only_new = old.join(new, on=PK, how="anti").select(PK), new.join(old, on=PK, how="anti").select(PK)
    loose_keys = pl.concat([only_old, only_new]).filter(~pl.col("company_id").is_in(new_docs))
    common = [col for col in old.columns if col in new.columns and col not in PK]
    both = old.select(PK + common).join(new.select(PK + common), on=PK, how="inner", suffix="@novo")
    parts = []
    for col in common:
        d = both.filter(exact_differs(col, f"{col}@novo", old.schema[col], new.schema[col]))
        if d.height:
            parts.append(d.select(*PK, pl.lit(col).alias("coluna"), _text(col, old.schema[col]).alias("antes"), _text(f"{col}@novo", new.schema[col]).alias("depois"),
                                  rule_files.differs(col, old.schema).alias("@liberada")))
    cells = pl.concat(parts) if parts else pl.DataFrame(schema={**{k: v for k, v in SCHEMA.items() if k not in ("classe", "regras")}, "@liberada": pl.Boolean})
    cells = cells.join(changes, on=["coluna", "company_id"], how="left")
    marks = []
    for name, suffix in (("fontes_mudadas.parquet", ""), ("fontes_mudadas_reapresentado.parquet", "_restated")):
        f = pl.read_parquet(c.PUBLICATION / name)
        marks.append(f.select(*PK, (pl.col("variable") + pl.lit(suffix) if suffix and not f["variable"].str.ends_with(suffix).all() else pl.col("variable")).alias("coluna"),
                              pl.col("_marcas").list.join("|").alias("@regras")))
    marks_ = pl.concat(marks).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10)).group_by(*PK, "coluna").agg(
        pl.col("@regras").str.split("|").list.explode(keep_nulls=False, empty_as_null=False).unique().sort().str.join("|"))
    cells = cells.join(marks_, on=[*PK, "coluna"], how="left")
    cls = (pl.when(~pl.col("@liberada")).then(pl.lit(NOISE)).when(pl.col("causa").str.starts_with(RULE_CAUSE_PREFIX).fill_null(False)).then(pl.lit(RULE))
           .when((pl.col("causa") == c.NEW_DOCS_CAUSE).fill_null(False)).then(pl.lit(NEW_DOCS)).otherwise(pl.lit(NO_CAUSE)))
    cells = cells.with_columns(cls.alias("classe"), pl.col("@regras").alias("regras")).select(list(SCHEMA)).sort(PK + ["coluna"])
    out = c.O / "painel"
    out.mkdir(parents=True, exist_ok=True)
    cells.write_csv(out / "celulas_painel.csv")
    loose = cells.filter(pl.col("classe") == NO_CAUSE)
    by_class = dict(sorted(cells.group_by("classe").len().iter_rows()))
    result = {"tudo_ok": not loose.height and not loose_keys.height, "painel_sha256": {c.PREVIOUS: sha(c.OLD_PANEL), c.LABEL: sha(c.PANEL)},
              "linhas": {c.PREVIOUS: old.height, c.LABEL: new.height}, "chaves_so_na_antiga": only_old.height, "chaves_so_na_nova": only_new.height,
              "chaves_sem_documento_novo": loose_keys.rows()[:20], "companhias_com_documento_novo": new_docs,
              "colunas_retiradas": [col for col in old.columns if col not in new.columns],
              "colunas_novas": [col for col in new.columns if col not in old.columns], "celulas": cells.height, "por_classe": by_class,
              "por_regra_marcada": dict(sorted(cells.filter(pl.col("classe") == RULE).group_by(pl.col("regras").fill_null("(sem marca na fonte)")).len()
                                               .sort("len", descending=True).head(30).iter_rows())),
              "companhias_por_classe": {k: cells.filter(pl.col("classe") == k)["company_id"].n_unique() for k in by_class},
              "inesperadas": loose.head(50).rows(), "sha256": {"celulas_painel.csv": sha(out / "celulas_painel.csv")},
              "identidade": identity(c, *map(module, IDENTITY))}
    # Uma coluna nova só com regra do recibo que a cobre (rules.rule_of, campo colunas) e com entrada no dicionário do painel novo.
    receipt = read_json(c.RECEIPT)
    rules = rule_files.load([Path(r["arquivo"]) for r in receipt.get("regras") or []], c.ROOT)
    dictionary = set(pl.read_parquet(c.DICTIONARY, columns=["variable"])["variable"].to_list())
    result["colunas_novas_com_regra"] = {col: new_column_rule(col, rules) for col in result["colunas_novas"]}
    result["colunas_novas_no_dicionario"] = {col: col in dictionary for col in result["colunas_novas"]}
    if result["colunas_retiradas"] or not all(result["colunas_novas_com_regra"].values()) or not all(result["colunas_novas_no_dicionario"].values()):
        result["tudo_ok"] = False
    write_json(c.O / "conferencia_painel.json", result)
    print(json.dumps({k: result[k] for k in ("tudo_ok", "linhas", "celulas", "por_classe", "chaves_so_na_antiga", "chaves_so_na_nova", "companhias_por_classe")},
                     ensure_ascii=False))
    if not result["tudo_ok"]:
        sys.exit("célula do painel sem causa no release, chave nova sem documento novo ou coluna nova/retirada (conferencia_painel.json)")
