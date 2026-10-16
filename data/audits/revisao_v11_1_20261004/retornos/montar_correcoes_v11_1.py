"""v11.1: tabela das correções de retorno da formação v11.1 = as da v11 mais as dos temas da revisão v11.1, e o registro das decisões.

Executar da raiz: python data/audits/revisao_v11_1_20261004/retornos/montar_correcoes_v11_1.py
Fontes:
- v11: data/audits/revisao_v11_20261004/retornos/correcoes_v11.parquet (307 correções, todas verificadas) e decisoes_retorno_v11.csv;
- temas da v11.1 (data/audits/revisao_v11_1_20261004/evidencias), cada um com correcoes.csv no esquema de apply_return_corrections
  (com correction_type e provider_symbol) e verificacao.json do verificador adversarial independente. Contrato do verificador: um item
  por janela, id "company_id|formation_date", veredito (confirmado, corrigido, refutado, insuficiente), decisao_final (documental,
  b3_series, suspend, manter) e valor_final.return quando corrige. Só entram as janelas com decisão final de correção e veredito
  confirmado ou corrigido; o valor tem de ser o do verificador (correcoes_verificadas.csv do tema, quando ele reescreveu a linha,
  senão correcoes.csv). Item refutado ou insuficiente não aplica nada (fica no registro):
  E17a quebras por evento em ações sem registro na B3; E17b quebras por provento em dinheiro sem registro na B3; E17c subscrições e
  as quatro janelas da auditoria (CVCB3 2023-03-31, IFCM3 2024-12-31, ONCO3 2025-09-30, VVEO3 2026-06-30); E19 janelas que
  atravessam as sucessões de código; E16b janelas refeitas por instrumento ou novas na formação v11.1 com divergência.
Uma janela só pode ter uma correção: um tema da v11.1 não substitui correção da v11 (conflito é erro). Cada correção nova precisa
de janela na formação v11.1 sem correções, com o mesmo provider_symbol.
Saídas: correcoes_v11_1.parquet e decisoes_retorno_v11_1.csv (as da v11 mais as janelas tratadas na v11.1, inclusive as mantidas).
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.formation_panel import apply_return_corrections
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
EV = O.parent / "evidencias"
V11 = ROOT / "data/audits/revisao_v11_20261004/retornos"
FORMATION = ROOT / "data/audits/formacao_v11_1_20261004/resultado_sem_correcoes"
KEY = ["company_id", "formation_date"]
THEMES = ["E17a_quebras_eventos_acoes", "E17b_quebras_proventos", "E17c_subscricoes_auditoria", "E19_sucessoes_codigos", "E16b_janelas_refeitas"]
CORRECTING = {"documental", "b3_series", "suspend", "suspender", "corrigir", "succession_documental"}


def theme_rows(theme, schema):
    folder = EV / theme
    if not folder.exists():
        return None, [], []
    check = folder / "verificacao.json"
    if not check.exists():
        raise SystemExit(f"{theme}: sem verificacao.json; rodar a verificação antes de montar as correções")
    items = {i["id"]: i for i in json.loads(check.read_text("utf8"))["itens"] if "|" in str(i["id"])}
    source = folder / ("correcoes_verificadas.csv" if (folder / "correcoes_verificadas.csv").exists() else "correcoes.csv")
    rows = (pl.read_csv(source, infer_schema_length=0) if source.exists() else pl.DataFrame(schema={c: pl.String for c in schema}))
    rows = rows.with_columns((pl.col("company_id") + "|" + pl.col("formation_date")).alias("_id"))
    unverified = sorted(set(rows["_id"]) - set(items))
    if unverified:
        raise SystemExit(f"{theme}: linhas de {source.name} sem item do verificador: {unverified}")
    accept ={k for k, i in items.items() if str(i["decisao_final"]) in CORRECTING and i["veredito"] in ("confirmado", "corrigido")}
    rejected = [dict(company_id=k.split("|")[0], formation_date=k.split("|")[1], fonte=theme, correction_type="nao_aplicado",
                     motivo=f"{items[k]['veredito']}: {str(items[k].get('motivo'))[:300]}")
                for k, i in items.items() if str(i["decisao_final"]) in CORRECTING and k not in accept]
    kept = [dict(company_id=k.split("|")[0], formation_date=k.split("|")[1], fonte=theme, correction_type="mantido",
                 motivo=f"{theme} {i['decisao_final']}: {str(i.get('motivo'))[:300]}") for k, i in items.items() if str(i["decisao_final"]).startswith("manter")]
    out = rows.filter(pl.col("_id").is_in(sorted(accept)))
    if out.height != len(accept) or out["_id"].is_duplicated().any():
        raise SystemExit(f"{theme}: correções verificadas fora de {source.name}: {sorted(accept - set(out['_id']))}")
    for r in out.iter_rows(named=True):
        i = items[r["_id"]]
        decision = {"suspender": "suspend", "corrigir": r["correction_type"]}.get(str(i["decisao_final"]), str(i["decisao_final"]))
        final = i.get("valor_final")
        value = final.get("return") if isinstance(final, dict) else final if isinstance(final, (int, float)) else None
        if decision != r["correction_type"] or (value is not None and r["return"] not in (None, "") and abs(float(r["return"]) - float(value)) > 1e-9):
            raise SystemExit(f"{theme}: decisão ou valor do verificador difere de {source.name} em {r['_id']}")
    out = out.with_columns((pl.col("evidence") + f" Verificação adversarial ({theme}): " + pl.col("_id").replace_strict(
        {k: items[k]["veredito"] for k in accept}, default="")).alias("evidence"))
    return out.drop("_id").with_columns(pl.lit(theme).alias("_fonte")), kept, rejected


def main():
    v11 = pl.read_parquet(V11 / "correcoes_v11.parquet")
    schema = v11.schema
    parts, registry_extra = [v11.with_columns(pl.lit("v11").alias("_fonte"))], []
    for theme in THEMES:
        rows, kept, rejected = theme_rows(theme, schema)
        registry_extra += kept + rejected
        if rows is not None and rows.height:
            parts.append(rows.with_columns(*[pl.col(c).str.to_date() if c in ("formation_date", "entry", "exit")
                                             else pl.col(c).cast(pl.Float64).cast(t) if t == pl.Int64 else pl.col(c).cast(t, strict=True)
                                             for c, t in schema.items()]).select(list(schema) + ["_fonte"]))
    table = pl.concat(parts)
    dup = table.filter(table.select(KEY).is_duplicated())
    if dup.height:
        raise SystemExit(f"janela com mais de uma correção: {dup.select(KEY + ['_fonte']).rows()}")
    w = pl.read_parquet(FORMATION / "retornos_formacao.parquet", columns=KEY + ["provider_symbol", "return_yahoo_adj", "horizon_months"]).filter(
        pl.col("horizon_months") == 3).drop("horizon_months")
    new = table.filter(pl.col("_fonte") != "v11")
    wrong = new.join(w, on=KEY, how="left", suffix="_w").filter(pl.col("provider_symbol_w").is_null() | (pl.col("provider_symbol") != pl.col("provider_symbol_w")))
    if wrong.height:
        raise SystemExit(f"correção nova sem a janela da formação v11.1 com o mesmo símbolo: {wrong.select(KEY + ['_fonte']).rows()}")
    # The whole table must apply to the v11.1 windows (strict: every correction meets its window and symbol).
    returns = pl.read_parquet(FORMATION / "retornos_formacao.parquet")
    apply_return_corrections(returns, table.drop("_fonte"), strict=True)
    registry = pl.read_csv(V11 / "decisoes_retorno_v11.csv", infer_schema_length=0)
    added = new.join(w.select(KEY + [pl.col("return_yahoo_adj").alias("return_original")]), on=KEY, how="left").select(
        pl.col("company_id"), pl.col("formation_date").cast(pl.String), pl.col("_fonte").alias("fonte"), "correction_type",
        pl.col("return_original").cast(pl.String), pl.col("return").cast(pl.String).alias("return_proposto"), "evidence")
    registry = pl.concat([registry, added, pl.DataFrame(registry_extra, schema={k: pl.String for k in ["company_id", "formation_date", "fonte", "correction_type", "motivo"]})
                          if registry_extra else pl.DataFrame(schema=registry.schema)], how="diagonal_relaxed").sort(KEY)
    target = O / "correcoes_v11_1.parquet"
    table.drop("_fonte").sort(KEY).write_parquet(target)
    registry.write_csv(O / "decisoes_retorno_v11_1.csv")
    counts = table.group_by("_fonte", "correction_type").len().sort("_fonte", "correction_type")
    summary = {"correcoes": table.height, "da_v11": v11.height, "novas": new.height,
               "por_fonte_e_tipo": [dict(fonte=r["_fonte"], tipo=r["correction_type"], n=r["len"]) for r in counts.iter_rows(named=True)],
               "mantidas_registradas": sum(r["correction_type"] == "mantido" for r in registry_extra),
               "nao_aplicadas_pelo_veredito": [r for r in registry_extra if r["correction_type"] == "nao_aplicado"],
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [V11 / "correcoes_v11.parquet", V11 / "decisoes_retorno_v11.csv",
                                                                                       FORMATION / "retornos_formacao.parquet"]
                          + [f for t in THEMES for f in [EV / t / "verificacao.json", EV / t / "correcoes.csv", EV / t / "correcoes_verificadas.csv"] if f.exists()]},
               "output_sha256": compute_file_sha256(target), "code": compute_file_sha256(Path(__file__))}
    (O / "resumo_correcoes_v11_1.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
