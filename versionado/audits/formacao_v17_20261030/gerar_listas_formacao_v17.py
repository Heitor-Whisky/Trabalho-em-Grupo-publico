"""Listas da formação v17: correções de retorno e sucessões de liquidez. Lê arquivos pequenos e não roda formação.

Executar da raiz: python data/audits/formacao_v17_20261030/gerar_listas_formacao_v17.py
1. correcoes_retorno_v17.parquet: correcoes_retorno_v12_1.parquet (330 linhas, sem mudança) mais as 7 de curadoria/retornos/correcoes_propostas.csv:
   2 documental (CTSA3 2020-06-30, OIBR3 2011-12-31) e 5 suspend (GSHP3 2018-12-31, TASA4 2011-06-30, KLBN4 2013-09-30, ENEV3 2014-03-31,
   PRIO3 2014-09-30; as três últimas são as do E10, por decisão do pesquisador). Confere contra curadoria/retornos/decisoes.csv e contra a janela
   da formação v16.2 (as regras de marketdata.services.formation_panel._apply_typed: mesmas datas e símbolo, preços e volumes positivos, retorno
   igual à razão dos preços). correcoes_retorno_v17_novas.csv guarda só as 7, para a trava (causa retorno).
2. sucessoes_liquidez_v17.csv: sucessoes_liquidez_v12_1.csv (11 linhas, predecessor_company_id vazio) mais os 5 pares de
   curadoria/sucessoes/linhas_previstas_fase4.json. liquidity_successions aceita um antecessor por sucessor: entre as classes da antecessora, fica a de
   maior volume financeiro médio nos pregões finais (constante FINAL_WINDOWS, a mesma resposta nas três janelas; falha se elas discordarem).
   Com isso TIET11.B3 e CESP6.B3 ocupam o lugar de TIET3.B3 e CESP3.B3 da curadoria. O efeito sai da variante C de curadoria/sucessoes/simular_sinais.py
   (simulacao_por_linha.csv, coluna beta_capm_c), lido do arquivo, sem rodar formação.
   A função real (marketdata.services.formation_panel.liquidity_successions) é executada sobre os candidatos e a série B3 da formação.
Saídas nesta pasta: correcoes_retorno_v17.parquet, correcoes_retorno_v17_novas.csv, sucessoes_liquidez_v17.csv, escolha_antecessor_v17.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.formation_panel import liquidity_successions, load_candidates, load_return_corrections
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V121 = ROOT / "data/audits/formacao_v12_1_20261017"
V16 = ROOT / "data/audits/formacao_v16_20261028"
V162 = ROOT / "data/audits/formacao_v16_2_20261030/resultado"
CURA = ROOT / "data/audits/v17_20261030/curadoria"
RETURNS_SOURCE, RETURNS_NEW = V121 / "correcoes_retorno_v12_1.parquet", CURA / "retornos/correcoes_propostas.csv"
SUCCESSIONS_SOURCE, SUCCESSIONS_NEW = V121 / "sucessoes_liquidez_v12_1.csv", CURA / "sucessoes/linhas_previstas_fase4.json"
VOLUMES, CANDIDATES, SERIES = V16 / "volumes_liquidez_v16.parquet", V16 / "candidatos_v16.csv", V16 / "series_b3_formacao_v16.parquet"
SIMULATION = CURA / "sucessoes/simulacao_por_linha.csv"
KEY = ["company_id", "formation_date"]
EXPECTED_RETURNS = {("BR_CVM_004081", "2020-06-30"): ("CTSA3", "documental"), ("BR_CVM_011312", "2011-12-31"): ("OIBR3", "documental"),
                    ("BR_CVM_021008", "2018-12-31"): ("GSHP3", "suspend"), ("BR_CVM_006173", "2011-06-30"): ("TASA4", "suspend"),
                    ("BR_CVM_012653", "2013-09-30"): ("KLBN4", "suspend"), ("BR_CVM_021237", "2014-03-31"): ("ENEV3", "suspend"),
                    ("BR_CVM_022187", "2014-09-30"): ("PRIO3", "suspend")}
# os dois sucessores com mais de uma classe na antecessora: (sucessor, id da antecessora, classes, resposta esperada)
MULTIPLE = {"AESB3": ("BR_CVM_025640", "BR_CVM_018970", ["TIET3.B3", "TIET4.B3", "TIET11.B3"], "TIET11.B3"),
            "AURE3": ("BR_CVM_026620", "BR_CVM_002577", ["CESP3.B3", "CESP5.B3", "CESP6.B3"], "CESP6.B3")}
FINAL_WINDOWS = (63, 126, 252)  # pregões finais da antecessora
TOL = 1e-9


def corrections():
    old = pl.read_parquet(RETURNS_SOURCE)
    new = pl.read_csv(RETURNS_NEW, infer_schema_length=0)
    got = {(r["company_id"], r["formation_date"]): (r["provider_symbol"].split(".")[0], r["correction_type"]) for r in new.iter_rows(named=True)}
    if got != EXPECTED_RETURNS or new.height != len(EXPECTED_RETURNS):
        raise SystemExit(f"correções propostas diferentes das esperadas: {got}")
    typed = new.with_columns([pl.col(c).str.to_date() for c in ("formation_date", "entry", "exit")]
                             + [pl.col(c).cast(pl.Float64, strict=False) for c in ("entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume", "return")]
                             + [pl.col(c).cast(pl.Int64, strict=False) for c in ("entry_segment", "exit_segment")]).select(old.columns).cast(old.schema)
    if typed.join(old, on=KEY, how="semi").height:
        raise SystemExit("correção proposta já está na lista da v12.1")
    # the decisions of the curated table: 2 corrigir and 5 suspender on these tickers
    d = pl.read_csv(CURA / "retornos/decisoes.csv", infer_schema_length=0).filter(pl.col("decisao").is_in(["corrigir", "suspender"]))
    labels = {"documental": "corrigir", "suspend": "suspender"}
    wanted = sorted((t, labels[k]) for t, k in EXPECTED_RETURNS.values())
    found = sorted(d.select("ticker", "decisao").rows())
    if found != wanted:
        raise SystemExit(f"decisoes.csv diz outra coisa: {found}")
    window = pl.read_parquet(V162 / "retornos_formacao.parquet", columns=KEY + ["provider_symbol", "entry", "exit"]).with_columns(
        pl.col(c).cast(pl.Date) for c in ("formation_date", "entry", "exit"))
    j = typed.join(window, on=KEY, how="left", suffix="_w")
    if j.height != typed.height or not all(r["entry"] == r["entry_w"] and r["exit"] == r["exit_w"] and r["provider_symbol"] == r["provider_symbol_w"]
                                           for r in j.iter_rows(named=True)):
        raise SystemExit("correção diferente da janela da formação v16.2 (datas ou símbolo)")
    priced = typed.filter(pl.col("correction_type") == "documental")
    ratio = (pl.col("exit_adjusted") / pl.col("entry_adjusted") - 1 - pl.col("return")).abs()
    if priced.filter((pl.col("entry_adjusted") <= 0) | (pl.col("exit_adjusted") <= 0) | (pl.col("entry_volume") <= 0) | (pl.col("exit_volume") <= 0) | (ratio > TOL)).height:
        raise SystemExit("correção documental com preço, volume ou retorno inconsistente")
    out = pl.concat([old, typed])
    if out.select(KEY).is_duplicated().any():
        raise SystemExit("janela corrigida duas vezes")
    out.write_parquet(O / "correcoes_retorno_v17.parquet", compression="zstd")
    typed.write_csv(O / "correcoes_retorno_v17_novas.csv")
    loaded = load_return_corrections(O / "correcoes_retorno_v17.parquet")
    if loaded.height != old.height + typed.height:
        raise SystemExit("correções v17 não recarregam")
    counts = dict(out.group_by("correction_type").len().iter_rows())
    return {"v12_1": old.height, "novas": typed.height, "v17": out.height, "por_tipo": dict(sorted(counts.items())),
            "novas_por_tipo": dict(sorted(typed.group_by("correction_type").len().iter_rows()))}


def final_liquidity():
    """Mean daily traded value of each class over the last sessions of the predecessor: an absent session counts as zero, as a liquidity measure must."""
    out = {}
    volumes = pl.scan_parquet(VOLUMES)
    for name, (_, _, symbols, expected) in MULTIPLE.items():
        d = volumes.filter(pl.col("provider_symbol").is_in(symbols)).select("provider_symbol", "date", "financial_volume", "trades").collect()
        days = d["date"].unique().sort()
        table = {}
        for n in FINAL_WINDOWS:
            cut = days[-n]
            total = dict(d.filter(pl.col("date") >= cut).group_by("provider_symbol").agg(pl.col("financial_volume").sum()).iter_rows())
            table[str(n)] = {"desde": str(cut), "media_diaria": {s: total.get(s, 0.0) / n for s in symbols}}
        winners = {max(v["media_diaria"], key=v["media_diaria"].get) for v in table.values()}
        if winners != {expected}:
            raise SystemExit(f"{name}: maior liquidez final {winners}, esperada {expected}")
        out[name] = {"escolhido": expected, "ultimo_pregao": str(days[-1]), "janelas": table}
    return out


def effect():
    """TIET3/CESP3 against TIET11/CESP6 in the rows of the base: variant B against variant C of the curated simulation."""
    s = pl.read_csv(SIMULATION, infer_schema_length=0).filter(pl.col("sucessora").is_in(list(MULTIPLE))).with_columns(
        pl.col("beta_capm_b").cast(pl.Float64), pl.col("beta_capm_c").cast(pl.Float64))
    d = s.filter(pl.col("na_base") == "true").with_columns((pl.col("beta_capm_c") - pl.col("beta_capm_b")).alias("dif"))
    out = {}
    for name in MULTIPLE:
        g = d.filter(pl.col("sucessora") == name)
        out[name] = {"linhas_na_base": g.height, "dif_beta_mediana_abs": float(g["dif"].abs().median()), "dif_beta_max_abs": float(g["dif"].abs().max()),
                     "dif_beta_media": float(g["dif"].mean())}
    return out


def successions():
    old = pl.read_csv(SUCCESSIONS_SOURCE, infer_schema_length=0)
    plan = json.loads(SUCCESSIONS_NEW.read_text("utf8"))
    new = pl.DataFrame(plan["sucessoes_liquidez"], schema={k: pl.String for k in plan["sucessoes_liquidez"][0]})
    if new.height != 5:
        raise SystemExit(f"pares de sucessão: {new.height}, esperados 5")
    choice = final_liquidity()
    expected = {v[0]: v[3] for v in MULTIPLE.values()}
    new = new.with_columns(pl.col("company_id").replace_strict(expected, default=pl.col("predecessor_symbol"), return_dtype=pl.String).alias("predecessor_symbol"))
    out = pl.concat([old.with_columns(pl.lit(None, pl.String).alias("predecessor_company_id")), new.select(old.columns + ["predecessor_company_id"])])
    if out.select("provider_symbol").is_duplicated().any():
        raise SystemExit("um sucessor com dois antecessores")
    out.write_csv(O / "sucessoes_liquidez_v17.csv")
    # the real rule, on the candidates and the B3 series of the formation
    companies = out["company_id"].to_list() + out["predecessor_company_id"].drop_nulls().to_list()
    candidates = load_candidates(CANDIDATES).filter(pl.col("company_id").is_in(companies))
    symbols = out["predecessor_symbol"].to_list() + out["provider_symbol"].to_list()
    prices = pl.read_parquet(SERIES).filter(pl.col("provider_symbol").is_in(symbols))
    read_back = pl.read_csv(O / "sucessoes_liquidez_v17.csv", infer_schema_length=0)
    result, bars = liquidity_successions(candidates, prices, read_back, cross_issuer=True)
    filled = result.filter(pl.col("provider_symbol").is_in(new["provider_symbol"].to_list())).select("provider_symbol", pl.col("liquidity_from").cast(pl.String)).sort("provider_symbol")
    if filled.height != new.height or filled["liquidity_from"].null_count():
        raise SystemExit(f"sucessor novo sem início de liquidez: {filled.rows()}")
    return {"v12_1": old.height, "novas": new.height, "v17": out.height, "pares": new.select("provider_symbol", "predecessor_symbol", "predecessor_company_id").rows(),
            "inicio_da_liquidez": dict(filled.rows()), "escolha": choice, "efeito_contra_tiet3_cesp3": effect()}


def main():
    res = {"correcoes_retorno": corrections(), "sucessoes_liquidez": successions(),
           "origens": {p.relative_to(ROOT).as_posix(): compute_file_sha256(p) for p in (RETURNS_SOURCE, RETURNS_NEW, SUCCESSIONS_SOURCE, SUCCESSIONS_NEW, VOLUMES, CANDIDATES, SERIES, SIMULATION)},
           "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "escolha_antecessor_v17.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if k != "origens"}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
