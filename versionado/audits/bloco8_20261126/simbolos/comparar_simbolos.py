"""Bloco 8, etapa 8.4: os intervalos de símbolo da leitura do bloco7_1 contra os do mesmo painel com a pasta de mercado data/research/simbolos_bloco8_20261126, e as consultas de parada.

Executar da raiz: python data/audits/bloco8_20261126/simbolos/comparar_simbolos.py [--release <nome ou pasta>]
Sem --release, o lado novo é o bloco7_1 com os arquivos de mercado da pasta (o que o release bloco8_1 publica); com --release, é esse release.
Cada intervalo que muda cai numa causa da lista fechada:
- brisanet: 026085 ou 027693 (janelas de round20, decisão de 26/11/2026);
- atma_atmp3 e cyrela_cyre4: as duas errata da v17;
- censura: só o valid_to muda, de aberto para o último pregão. O fim dos dados passou de 01/10/2026 para 25/11/2026, e um símbolo sem pregão nos últimos 90 dias fecha;
- retomada: só o valid_to muda, de uma data para aberto, e o símbolo tem pregão depois do fim dos dados antigos. Um papel ilíquido que voltou a ser negociado depois de 01/10/2026 vale de
  novo do primeiro ao último pregão, como qualquer símbolo da leitura;
- sem_causa: qualquer outra mudança. Reprova.
Consultas de parada, nas bordas: BRIT3 em 04/12/2024 é da 026085; BRST3 em 05/12/2024 e em 30/06/2025 é da 027693; a 026085 não tem ticker em 31/03/2025; a Atma tem o ATMP3 em 24/03/2020 e
em 04/06/2025, e só o CTAX3 em 05/06/2025; a Cyrela tem CYRE3 e CYRE4 em 2026 e só CYRE3 em 2025.
Saída: comparacao_simbolos.json e intervalos_mudados.csv. Falha com mudança sem causa ou consulta reprovada.
"""
import argparse
import json
from pathlib import Path

import polars as pl

from marketdata.fundamentals.instruments import IdentifierError, Instruments
from marketdata.fundamentals.release import Release, open_release
from marketdata.live.symbols import read_market

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
MARKET = "data/research/simbolos_bloco8_20261126"
KEY = ["company_id", "ticker", "share_class", "valid_from", "valid_to"]


def cause(company, ticker, closed, reopened, resumed):
    if company in ("BR_CVM_026085", "BR_CVM_027693"):
        return "brisanet"
    if ticker == "ATMP3":
        return "atma_atmp3"
    if ticker == "CYRE4":
        return "cyrela_cyre4"
    if closed:
        return "censura"
    return "retomada" if reopened and resumed else "sem_causa"


def resolve(inst, symbol, on):
    try:
        return inst.resolve(symbol, on)
    except IdentifierError as e:
        return f"erro: {e}"


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--release")
    args = parser.parse_args(argv)
    old_release = open_release("bloco7_1", ROOT)
    new_release = open_release(args.release, ROOT) if args.release else Release("bloco7_1+simbolos_bloco8", ROOT, {**old_release.files, **read_market(ROOT, ROOT / MARKET)})
    old, new = Instruments(old_release), Instruments(new_release)
    old_end = pl.read_csv(old_release.path("symbol_dates"), infer_schema_length=0)["last_trade"].max()
    resumed = set(pl.read_csv(new_release.path("symbol_dates"), infer_schema_length=0).filter(pl.col("last_trade") > old_end)["ticker"].to_list())
    a = old.intervals.with_columns(pl.lit("antes").alias("lado"))
    b = new.intervals.with_columns(pl.lit("depois").alias("lado"))
    gone = a.join(b.select(KEY), on=KEY, how="anti", nulls_equal=True)
    came = b.join(a.select(KEY), on=KEY, how="anti", nulls_equal=True)
    pairs = gone.join(came, on=["company_id", "ticker", "share_class", "valid_from"], how="full", suffix="_depois", nulls_equal=True, coalesce=True)
    rows = []
    for r in pairs.iter_rows(named=True):
        both = r["lado"] == "antes" and r["lado_depois"] == "depois"
        closed, reopened = both and r["valid_to"] is None and r["valid_to_depois"] is not None, both and r["valid_to"] is not None and r["valid_to_depois"] is None
        rows.append({"company_id": r["company_id"], "ticker": r["ticker"], "share_class": r["share_class"], "valid_from": r["valid_from"],
                     "valid_to_antes": r["valid_to"] if r["lado"] else None, "valid_to_depois": r["valid_to_depois"], "so_no": "antes" if r["lado_depois"] is None else ("depois" if r["lado"] is None else "ambos"),
                     "causa": cause(r["company_id"], r["ticker"], closed, reopened, r["ticker"] in resumed)})
    changed = pl.DataFrame(rows, schema={"company_id": pl.String, "ticker": pl.String, "share_class": pl.String, "valid_from": pl.String, "valid_to_antes": pl.String,
                                         "valid_to_depois": pl.String, "so_no": pl.String, "causa": pl.String}).sort("causa", "company_id", "ticker")
    changed.write_csv(O / "intervalos_mudados.csv")
    panel = pl.read_parquet(old_release.path("panel"), columns=["company_id", "reference_date"])
    last = sorted(panel.filter(pl.col("reference_date").cast(pl.String).str.slice(0, 10) == "2026-06-30")["company_id"].unique().to_list())
    lost = [c for c in last if old.ticker_at(c, "2026-09-30") and not new.ticker_at(c, "2026-09-30")]
    gained = [c for c in last if not old.ticker_at(c, "2026-09-30") and new.ticker_at(c, "2026-09-30")]
    queries = {
        "BRIT3 em 2024-12-04": (resolve(new, "BRIT3", "2024-12-04"), "BR_CVM_026085"),
        "BRST3 em 2024-12-05": (resolve(new, "BRST3", "2024-12-05"), "BR_CVM_027693"),
        "BRST3 em 2025-06-30": (resolve(new, "BRST3", "2025-06-30"), "BR_CVM_027693"),
        "tickers_at 026085 em 2025-03-31": (new.tickers_at("BR_CVM_026085", "2025-03-31"), []),
        "tickers_at 026085 em 2024-09-30": (new.tickers_at("BR_CVM_026085", "2024-09-30"), ["BRIT3"]),
        "tickers_until 026085": (new.tickers_until("BR_CVM_026085", None), ["BRIT3"]),
        "tickers_at 027693 em 2025-06-30": (new.tickers_at("BR_CVM_027693", "2025-06-30"), ["BRST3"]),
        "tickers_at Atma em 2020-03-24": (new.tickers_at("BR_CVM_019100", "2020-03-24"), ["ATMP3"]),
        "tickers_at Atma em 2025-06-04": (new.tickers_at("BR_CVM_019100", "2025-06-04"), ["ATMP3"]),
        "tickers_at Atma em 2025-06-05": (new.tickers_at("BR_CVM_019100", "2025-06-05"), ["CTAX3"]),
        "tickers_at Cyrela em 2026-06-30": (new.tickers_at("BR_CVM_014460", "2026-06-30"), ["CYRE3", "CYRE4"]),
        "tickers_at Cyrela em 2025-12-31": (new.tickers_at("BR_CVM_014460", "2025-12-31"), ["CYRE3"]),
        "ATMP3 em 2023-06-30": (resolve(new, "ATMP3", "2023-06-30"), "BR_CVM_019100"),
        "CYRE4 em 2026-06-30": (resolve(new, "CYRE4", "2026-06-30"), "BR_CVM_014460"),
    }
    failed = {k: v[0] for k, v in queries.items() if v[0] != v[1]}
    report = {"lado_novo": new_release.name, "intervalos": {"antes": old.intervals.height, "depois": new.intervals.height},
              "mudados_por_causa": dict(changed.group_by("causa").len().sort("causa").iter_rows()),
              "sem_causa": changed.filter(pl.col("causa") == "sem_causa").rows(),
              "fim_dos_dados": {"antes": old_end, "depois": pl.read_csv(new_release.path("symbol_dates"), infer_schema_length=0)["last_trade"].max()},
              "censura": changed.filter(pl.col("causa") == "censura").select("company_id", "ticker", "valid_to_depois").unique().sort("ticker").rows(),
              "retomada": changed.filter(pl.col("causa") == "retomada").select("company_id", "ticker", "valid_to_antes").unique().sort("ticker").rows(),
              "ticker_em_2026_09_30": {"companhias_de_2026_06_30": len(last), "perderam": lost, "ganharam": gained},
              "consultas": {k: {"obtido": v[0], "esperado": v[1]} for k, v in queries.items()}, "consultas_reprovadas": failed}
    (O / "comparacao_simbolos.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")
    print(json.dumps(report, ensure_ascii=False, indent=1, default=str))
    if report["sem_causa"] or failed:
        raise SystemExit("mudança sem causa ou consulta reprovada")


if __name__ == "__main__":
    main()
