"""Bloco 8, etapa 8.5: a trava da formação viva, em dois passos, e a leitura das linhas de 30/09/2026.

Executar da raiz, depois das duas rodadas de configurar.py: python data/audits/bloco8_20261126/formacao/comparar.py [pasta]
(padrão C:/motor_execucoes/bloco8_formacao_2; a primeira rodada, antes das decisões da Brisanet e da Tenda, foi em C:/motor_execucoes/bloco8_formacao)
1. A contra a v17 (data/audits/formacao_v17_20261030/resultado), nas formações até 30/06/2026, por chave. Cada célula diferente cai numa causa
   da lista fechada, conferida na propriedade que a causa explica:
   - brisanet: linhas da 026085 e da 027693 (janelas de round20 e regra D1, decisões de 26/11/2026; linhas novas só da 027693);
   - painel_bloco7_1: (companhia, coluna) listada em data/live/bloco7_1/mudancas_vs_v17.parquet, mudança do painel já registrada no Bloco 7
     (colunas reapresentadas e metadados de lacuna; nenhum valor PIT);
   - caminho_do_insumo: entry_snapshot e exit_snapshot citam o arquivo de preço pelo caminho; resolvidos, são o mesmo arquivo;
   - camada_curada: snapshot e chart_sha256 citam um arquivo da camada curada (formacao_viva_bloco8_20261126) no lugar do da v17: os preços
     suplementares (congelado/, os da v16 mais o BRIT3.B3 da Brisanet) e as correções de retorno (as da v17 mais a documental da 027693). O
     caminho e o sha256 são os desses dois pares de arquivos.
2. B contra A, em todas as formações: B só troca os insumos de mercado pelos emendados (mercado_vivo_bloco8_20261126) e o CDI pelo da safra.
   Os sinais têm de ser iguais. Causas aceitas:
   - fim_dos_dados: yahoo_last_bar e occurrence_end (último pregão da fonte), e os pregões novos do calendário, todos depois de 01/10/2026;
   - procedencia: entry/exit_snapshot e entry/exit_chart_sha256 de preço B3, que citam o arquivo de preços suplementares emendado
     (formacao_viva_bloco8_20261126/emendado);
   - janela_futura: as colunas de entrada da janela que começa depois de 30/09/2026, nas linhas de 30/09 (a entrada rola para o primeiro
     pregão com negócio, que só a safra nova tem). O retorno dessas linhas continua incompleto.
3. As linhas de 30/09/2026: situação do retorno (nenhuma pode ter retorno observado), as companhias de 30/06 sem instrumento em 30/09 e a
   cobertura dos fatores do NEFIN (o arquivo termina em 08/09/2026).
Saída: comparacao.json e sem_instrumento_20260930.csv. Falha com diferença sem causa ou com retorno observado em 30/09.
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V17 = ROOT / "data/audits/formacao_v17_20261030/resultado"
STAGING = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("C:/motor_execucoes/bloco8_formacao_2")
A, B = STAGING / "A/resultado", STAGING / "B/resultado"
CHANGES = ROOT / "data/live/bloco7_1/mudancas_vs_v17.parquet"
BRISANET = {"BR_CVM_026085", "BR_CVM_027693"}
LAST_V17, SIGNALS, V17_END = "2026-06-30", "2026-09-30", "2026-10-01"
KEYS = {"painel_formacao.parquet": ["company_id", "formation_date"], "retornos_formacao.parquet": ["company_id", "formation_date"],
        "demonstracoes_anteriores.parquet": ["formation_date", "company_id", "reference_date"],
        "candidatos_liquidez.parquet": ["company_id", "formation_date", "instrument_id"], "selecao_instrumentos.csv": ["company_id", "formation_date"]}
SNAPSHOT = ("entry_snapshot", "exit_snapshot")
END_OF_DATA = ("yahoo_last_bar", "occurrence_end")
PROVENANCE = ("entry_snapshot", "exit_snapshot", "entry_chart_sha256", "exit_chart_sha256")
FLOAT_TOLERANCE = 1e-12
SUPPLEMENTARY_V16 = ROOT / "data/audits/formacao_v16_20261028/series_b3_formacao_v16.parquet"
SUPPLEMENTARY_A = ROOT / "data/research/formacao_viva_bloco8_20261126/congelado/series_b3_formacao.parquet"
SUPPLEMENTARY_B = ROOT / "data/research/formacao_viva_bloco8_20261126/emendado/series_b3_formacao.parquet"
LAYER_PAIRS = [(SUPPLEMENTARY_V16, SUPPLEMENTARY_A),
               (ROOT / "data/audits/formacao_v17_20261030/correcoes_retorno_v17.parquet", ROOT / "data/research/formacao_viva_bloco8_20261126/correcoes_retorno.parquet")]


def read(folder: Path, name: str) -> pl.DataFrame:
    frame = pl.read_parquet(folder / name) if name.endswith(".parquet") else pl.read_csv(folder / name, infer_schema_length=0)
    return frame.with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10)) if "formation_date" in frame.columns else frame


def cell_differences(old: pl.DataFrame, new: pl.DataFrame, key: list) -> tuple:
    """(rows only in old, rows only in new, long frame of differing cells: key, coluna, antes, depois)."""
    only_old = old.join(new, on=key, how="anti", nulls_equal=True)
    only_new = new.join(old, on=key, how="anti", nulls_equal=True)
    both = old.join(new, on=key, how="inner", suffix="__novo", nulls_equal=True)
    parts = []
    for c in old.columns:
        if c in key or f"{c}__novo" not in both.columns:
            continue
        x, y = both[c], both[f"{c}__novo"]
        if x.dtype.is_float():
            bad = (((x - y).abs() > FLOAT_TOLERANCE) | (x.is_null() != y.is_null()) | (x.is_nan().fill_null(False) != y.is_nan().fill_null(False))).fill_null(False)
        elif isinstance(x.dtype, pl.List):
            bad = pl.Series([p != q for p, q in zip(x.to_list(), y.to_list())], dtype=pl.Boolean)
        else:
            bad = ~x.eq_missing(y)
        if bad.any():
            hit = both.filter(bad)
            text = (lambda e: e.list.join("|")) if isinstance(x.dtype, pl.List) else (lambda e: e.cast(pl.String))
            parts.append(hit.select(*key, pl.lit(c).alias("coluna"), text(pl.col(c)).alias("antes"), text(pl.col(f"{c}__novo")).alias("depois")))
    cells = pl.concat(parts) if parts else pl.DataFrame(schema={**{k: pl.String for k in key}, "coluna": pl.String, "antes": pl.String, "depois": pl.String})
    return only_old, only_new, cells


def same_file(a: str, b: str, base: Path) -> bool:
    if a == b:
        return True
    if a is None or b is None:
        return False
    return (base / a).resolve() == Path(b).resolve()


def lock_a_against_v17() -> dict:
    changes = pl.read_parquet(CHANGES).select("company_id", "coluna").unique()
    out, unexplained = {}, []
    for name, key in KEYS.items():
        old, new = read(V17, name), read(A, name)
        new = new.filter(pl.col("formation_date") <= LAST_V17)
        only_old, only_new, cells = cell_differences(old, new, key)
        cells = cells.join(changes.with_columns(pl.lit(True).alias("_painel")), on=["company_id", "coluna"], how="left").with_columns(
            pl.when(pl.col("company_id").is_in(sorted(BRISANET))).then(pl.lit("brisanet"))
            .when(pl.col("_painel").fill_null(False)).then(pl.lit("painel_bloco7_1"))
            .when(pl.col("coluna").is_in(SNAPSHOT)).then(pl.lit("caminho_do_insumo")).otherwise(pl.lit("sem_causa")).alias("causa")).drop("_painel")
        base = ROOT / "data/audits/formacao_v17_20261030"
        pairs = [(old.resolve(), new.resolve(), compute_file_sha256(old), compute_file_sha256(new)) for old, new in LAYER_PAIRS]

        def provenance(r):
            if r["coluna"] in SNAPSHOT:
                if same_file(r["antes"], r["depois"], base):
                    return "caminho_do_insumo"
                if r["antes"] and r["depois"] and any((base / r["antes"]).resolve() == o and Path(r["depois"]).resolve() == n for o, n, _, _ in pairs):
                    return "camada_curada"
            if r["coluna"] in ("entry_chart_sha256", "exit_chart_sha256") and any(r["antes"] == so and r["depois"] == sn for _, _, so, sn in pairs):
                return "camada_curada"
            return "sem_causa"
        loose_mask = (pl.col("causa") == "sem_causa") & pl.col("coluna").is_in(PROVENANCE) | (pl.col("causa") == "caminho_do_insumo")
        cells = cells.with_columns(pl.when(loose_mask).then(pl.struct("coluna", "antes", "depois").map_elements(provenance, return_dtype=pl.String))
                                   .otherwise(pl.col("causa")).alias("causa"))
        wrong_snap = cells.filter(pl.col("coluna").is_in(PROVENANCE) & (pl.col("causa") == "sem_causa")).rows()
        rows_bad = only_old.filter(~pl.col("company_id").is_in(sorted(BRISANET))).height + only_new.filter(~pl.col("company_id").is_in(sorted(BRISANET))).height
        loose = cells.filter(pl.col("causa") == "sem_causa")
        unexplained += loose.head(20).to_dicts()
        if name == "painel_formacao.parquet":
            brisanet_dates = set(cells.filter(pl.col("causa") == "brisanet")["formation_date"]) | set(only_new["formation_date"]) | set(only_old["formation_date"])
        out[name] = {"linhas_v17": old.height, "linhas_A_ate_30_06": new.height, "so_v17": only_old.group_by("company_id").len().rows(),
                     "so_A": only_new.group_by("company_id").len().rows(), "linhas_sem_causa": rows_bad,
                     "celulas_por_causa": dict(cells.group_by("causa").len().sort("causa").iter_rows()),
                     "colunas_brisanet": sorted(set(cells.filter(pl.col("causa") == "brisanet")["coluna"])),
                     "snapshot_outro_arquivo": len(wrong_snap)}
        out[name]["aprovado"] = rows_bad == 0 and loose.height == 0
    old, new = read(V17, "correcoes_retorno.csv"), read(A, "correcoes_retorno.csv")
    mine = new.filter(~pl.col("company_id").is_in(sorted(BRISANET)))
    out["correcoes_retorno.csv"] = {"aprovado": old.columns == new.columns and old.sort(old.columns).equals(mine.sort(mine.columns)), "linhas": [old.height, new.height],
                                    "so_A_brisanet": new.filter(pl.col("company_id").is_in(sorted(BRISANET))).select("company_id", "formation_date").rows()}
    # por_data.csv conta linhas por data: a Brisanet muda no máximo uma linha que sai e uma que entra em cada data em que ela muda
    old, new = read(V17, "por_data.csv"), read(A, "por_data.csv").filter(pl.col("formation_date") <= LAST_V17)
    counts = [c for c in old.columns if c != "formation_date"]
    both = old.join(new, on="formation_date", suffix="_A").with_columns(
        pl.max_horizontal([(pl.col(c).cast(pl.Int64) - pl.col(f"{c}_A").cast(pl.Int64)).abs() for c in counts]).alias("_d"))
    changed = both.filter(pl.col("_d") > 0)
    out["por_data.csv"] = {"datas_diferentes": changed["formation_date"].to_list(), "maior_diferenca": changed["_d"].max(),
                           "aprovado": old.height == new.height and set(changed["formation_date"]) <= brisanet_dates and (changed["_d"].max() or 0) <= 2,
                           "causa": "brisanet: só datas em que uma linha da 026085 ou da 027693 muda, no máximo 2 por contagem"}
    cal_old, cal_new = read(V17, "calendario.parquet"), read(A, "calendario.parquet")
    out["calendario.parquet"] = {"aprovado": cal_old.equals(cal_new)}
    return out | {"sem_causa_exemplos": unexplained}


def lock_b_against_a() -> dict:
    out = {}
    for name, key in KEYS.items():
        old, new = read(A, name), read(B, name)
        only_old, only_new, cells = cell_differences(old, new, key)
        on_signals = pl.col("formation_date") == SIGNALS
        future = pl.col("coluna").str.contains(r"entry") & ~pl.col("coluna").is_in(PROVENANCE) & on_signals
        provenance = pl.col("coluna").is_in(PROVENANCE)
        cells = cells.with_columns(pl.when(pl.col("coluna").is_in(END_OF_DATA)).then(pl.lit("fim_dos_dados"))
                                   .when(provenance).then(pl.lit("procedencia")).when(future).then(pl.lit("janela_futura")).otherwise(pl.lit("sem_causa")).alias("causa"))
        prov = cells.filter(pl.col("causa") == "procedencia")
        prov_bad = 0
        if prov.height and "entry_price_source" in old.columns:
            src = old.select(*key, "entry_price_source")
            prov_bad = prov.join(src, on=key).filter(pl.col("entry_price_source") != "b3_cotahist_total_return").height
            b_sha = compute_file_sha256(SUPPLEMENTARY_B)
            snap_ok = pl.col("depois").map_elements(lambda v: Path(v).resolve() == SUPPLEMENTARY_B.resolve(), return_dtype=pl.Boolean)
            prov_bad += prov.filter(pl.col("coluna").str.ends_with("snapshot") & ~snap_ok).height
            prov_bad += prov.filter(pl.col("coluna").str.ends_with("sha256") & (pl.col("depois") != b_sha)).height
        loose = cells.filter(pl.col("causa") == "sem_causa")
        out[name] = {"linhas": [old.height, new.height], "so_A": only_old.height, "so_B": only_new.height,
                     "celulas_por_causa": dict(cells.group_by("causa").len().sort("causa").iter_rows()),
                     "colunas_janela_futura": sorted(set(cells.filter(pl.col("causa") == "janela_futura")["coluna"])),
                     "companhias_janela_futura": sorted(set(cells.filter(pl.col("causa") == "janela_futura")["company_id"])),
                     "procedencia_fora_da_regra": prov_bad, "sem_causa_exemplos": loose.head(10).to_dicts()}
        out[name]["aprovado"] = not only_old.height and not only_new.height and not loose.height and not prov_bad
    for name in ("por_data.csv", "correcoes_retorno.csv"):
        old, new = read(A, name), read(B, name)
        out[name] = {"aprovado": old.equals(new)}
    cal_a, cal_b = read(A, "calendario.parquet"), read(B, "calendario.parquet")
    extra = cal_b.join(cal_a, on="date", how="anti")
    out["calendario.parquet"] = {"pregoes_novos": extra.height, "primeiro": str(extra["date"].min()), "ultimo": str(extra["date"].max()),
                                 "aprovado": cal_b.join(extra, on="date", how="anti").equals(cal_a) and str(extra["date"].min()) > V17_END}
    return out


def signals_rows() -> dict:
    panel, returns = read(B, "painel_formacao.parquet"), read(B, "retornos_formacao.parquet")
    rows = panel.filter(pl.col("formation_date") == SIGNALS)
    status = returns.filter(pl.col("formation_date") == SIGNALS)
    observed = status.filter(pl.col("return_yahoo_adj").is_not_null() | (pl.col("return_status") == "observed"))
    june = panel.filter(pl.col("formation_date") == LAST_V17)
    june_selected = set(june.filter(pl.col("provider_symbol").is_not_null())["company_id"])
    sept = rows.select("company_id", "provider_symbol", "selection_status", "market_value", "mom_12_1", "beta_capm", "beta_ff3_mkt", "beta_months")
    lost = (june.filter(pl.col("company_id").is_in(sorted(june_selected))).select("company_id", pl.col("provider_symbol").alias("simbolo_30_06"))
            .join(sept, on="company_id", how="left").filter(pl.col("provider_symbol").is_null()))
    lost.write_csv(O / "sem_instrumento_20260930.csv")
    selected = rows.filter(pl.col("provider_symbol").is_not_null())
    factors = {c: selected[c].null_count() for c in ("beta_capm", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml", "mom_12_1", "market_value")}
    june_sel = june.filter(pl.col("provider_symbol").is_not_null())
    june_factors = {c: june_sel[c].null_count() for c in factors}
    months = selected.select(pl.col("beta_months").max().alias("max"), pl.col("beta_months").median().alias("mediana"))
    watch = panel.filter(pl.col("company_id").is_in(["BR_CVM_021148", "BR_CVM_014664", "BR_CVM_026085", "BR_CVM_027693"])
                         & pl.col("formation_date").is_in(["2024-09-30", "2024-12-31", "2025-09-30", SIGNALS]))
    watch = watch.join(returns.select("company_id", "formation_date", "return_yahoo_adj", "return_status", "return_correction_type", "return_to_last_trade"),
                       on=["company_id", "formation_date"], how="left").select(
        "company_id", "formation_date", "provider_symbol", "market_value", "beta_months", "beta_months_predecessor", "return_yahoo_adj", "return_status",
        "return_correction_type", "return_to_last_trade").sort("company_id", "formation_date")
    return {"curadas": watch.to_dicts(), "linhas": rows.height, "com_instrumento": selected.height, "situacao_do_retorno": dict(status.group_by("return_status").len().sort("return_status").iter_rows()),
            "com_retorno_observado": observed.height,
            "companhias_30_06_com_instrumento": len(june_selected), "sem_instrumento_em_30_09": lost.select("company_id", "simbolo_30_06", "selection_status").rows(),
            "nulos_entre_os_com_instrumento": {"30_09": factors, "30_06": june_factors}, "beta_months_30_09": months.row(0, named=True),
            "beta_months_30_06": june_sel.select(pl.col("beta_months").max().alias("max"), pl.col("beta_months").median().alias("mediana")).row(0, named=True)}


def main():
    result = {"A_contra_v17": lock_a_against_v17(), "B_contra_A": lock_b_against_a(), "linhas_de_30_09": signals_rows()}
    result["aprovado"] = (all(v["aprovado"] for k, v in result["A_contra_v17"].items() if isinstance(v, dict) and "aprovado" in v)
                          and all(v["aprovado"] for v in result["B_contra_A"].values()) and result["linhas_de_30_09"]["com_retorno_observado"] == 0)
    (O / "comparacao.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")
    print(json.dumps(result, ensure_ascii=False, indent=1, default=str))
    if not result["aprovado"]:
        raise SystemExit("trava da formação viva reprovada")


if __name__ == "__main__":
    main()
