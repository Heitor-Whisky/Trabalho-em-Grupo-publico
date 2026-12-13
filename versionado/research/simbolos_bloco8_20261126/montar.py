"""Bloco 8, etapa 8.4: os símbolos da leitura do release bloco8_1, numa pasta de mercado (marketdata/live/symbols.py).

Executar da raiz: python data/research/simbolos_bloco8_20261126/montar.py
Decisões aplicadas (PENDENCIAS_PROXIMA_VERSAO.md e decisão do pesquisador de 26/11/2026, Brisanet pelas janelas de round20 em todas as datas):
- instrumentos (candidatos_bloco8.csv): os de data/audits/formacao_v16_20261028/candidatos_v16.csv, os mesmos da formação v17, com duas mudanças:
  - a 026085 (Brisanet Participações) fica com a série BRIT3>BRST3 só até 04/12/2024, último pregão do BRIT3 (valid_to). O instrument_id não muda;
  - a 027693 (Brisanet Serviços) ganha o BRST3 desde 05/12/2024, primeiro pregão do BRST3, sobre a mesma série BRST3.B3 (regra D1, sem herdar o histórico).
  A formação viva (8.5) lê estes mesmos candidatos.
- janelas (janelas_ticker_bloco8.csv): as de data/research/round20/janelas_ticker_20261103.csv (BRIT3 da 026085 e BRST3 da 027693), mais as duas errata da v17:
  - ATMP3 da Atma (019100), negociado em BDI 07 e 08 de 24/03/2020 a 04/06/2025;
  - CYRE4 da Cyrela (014460), negociada desde 02/01/2026.
  As janelas só servem à leitura: a formação não as lê, então o ATMP3 e o CYRE4 não mudam nenhuma linha da formação.
- datas dos símbolos (tickers_b3_bloco8.csv): primeiro e último pregão de cada símbolo dos instrumentos, das janelas, da tabela de companhias e do painel do bloco7_1, no COTAHIST
  da v11 (anos até 2025) e da safra cotahist_b3_20261126 (2026, até 25/11/2026). Feitas por último: um símbolo sem pregão não ganha intervalo.
- sucessões: data/audits/formacao_v17_20261030/sucessoes_liquidez_v17.csv, sem mudança.
Travas: as fontes com o sha256 conferido; a única linha mudada dos candidatos é a da 026085, e só no valid_to; os pregões dos símbolos novos dentro das janelas declaradas.
Saídas: candidatos_bloco8.csv, janelas_ticker_bloco8.csv, tickers_b3_bloco8.csv, resumo.json e mercado.json. Uma saída existente diferente do recalculado para a execução.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.live.market import add_candidates
from marketdata.live.market_sources import vintage_vista
from marketdata.live.symbols import dated_symbols, reading_symbols, write_market
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
CANDIDATES = ROOT / "data/audits/formacao_v16_20261028/candidatos_v16.csv"
WINDOWS = ROOT / "data/research/round20/janelas_ticker_20261103.csv"
RELEASE = ROOT / "data/live/bloco7_1"
COTAHIST = ROOT / "data/research/cotahist_b3_20261126"
SUCCESSIONS = ROOT / "data/audits/formacao_v17_20261030/sucessoes_liquidez_v17.csv"
BRISANET_CUT = {"company_id": "BR_CVM_026085", "ticker": "BRST3", "valid_to": "2024-12-04"}
NEW_CANDIDATES = [{"company_id": "BR_CVM_027693", "ticker": "BRST3", "isin": "BRBRSTACNOR9", "share_class": "ON", "valid_from": "2024-12-05", "valid_to": None, "left_censored": "false",
                   "provider_symbol": "BRST3.B3", "predecessor_ticker": None, "issuer_name": "BRISANET SERV", "price_source": "b3_cotahist_total_return"}]
NEW_WINDOWS = [{"company_id": "BR_CVM_019100", "ticker": "ATMP3", "isin": "BRATMPACNOR8", "valid_from": "2020-03-24", "valid_to": "2025-06-04"},
               {"company_id": "BR_CVM_014460", "ticker": "CYRE4", "isin": "BRCYREACNPR4", "valid_from": "2026-01-02", "valid_to": None}]


def candidates() -> pl.DataFrame:
    old = pl.read_csv(CANDIDATES, infer_schema_length=0)
    hit = (pl.col("company_id") == BRISANET_CUT["company_id"]) & (pl.col("ticker") == BRISANET_CUT["ticker"])
    if old.filter(hit).height != 1 or old.filter(hit)["valid_to"].item() is not None:
        raise SystemExit("a linha da 026085 não é a esperada (BRST3 sem valid_to)")
    cut = old.with_columns(pl.when(hit).then(pl.lit(BRISANET_CUT["valid_to"])).otherwise(pl.col("valid_to")).alias("valid_to"))
    new = add_candidates(cut, NEW_CANDIDATES)
    changed = new.head(old.height).with_row_index().join(old.with_row_index(), on="index", suffix="_v17").filter(
        pl.any_horizontal(pl.col(c).ne_missing(pl.col(f"{c}_v17")) for c in old.columns))
    if changed.select("company_id", "ticker").rows() != [(BRISANET_CUT["company_id"], BRISANET_CUT["ticker"])] or \
            any(changed[c].ne_missing(changed[f"{c}_v17"]).any() for c in old.columns if c != "valid_to"):
        raise SystemExit(f"candidatos mudados além do valid_to da 026085: {changed.rows()}")
    return new


def windows() -> pl.DataFrame:
    old = pl.read_csv(WINDOWS, infer_schema_length=0)
    return pl.concat([old, pl.DataFrame(NEW_WINDOWS, schema={c: pl.String for c in old.columns})])


def within_windows(dates: pl.DataFrame) -> None:
    """The new symbols trade only inside the windows declared for them, BDI 07 and 08 included (rights and warrants out, as in the reader)."""
    for w in NEW_WINDOWS + NEW_CANDIDATES:
        row = dates.filter(pl.col("ticker") == w["ticker"])
        if row.height != 1:
            raise SystemExit(f"{w['ticker']} sem pregão no COTAHIST")
        first, last = row.row(0, named=True)["first_trade"], row.row(0, named=True)["last_trade"]
        if first != w["valid_from"] or (w["valid_to"] and last != w["valid_to"]):
            raise SystemExit(f"{w['ticker']}: pregões de {first} a {last}, janela de {w['valid_from']} a {w['valid_to']}")


def write(frame: pl.DataFrame, path: Path) -> None:
    if path.exists():
        if not pl.read_csv(path, infer_schema_length=0).equals(frame.cast(pl.String)):
            raise SystemExit(f"{path.name} existente difere do recalculado")
        return
    frame.write_csv(path)


def main():
    files = {"candidatos_v16.csv": compute_file_sha256(CANDIDATES), "janelas_ticker_20261103.csv": compute_file_sha256(WINDOWS),
             "release_bloco7_1": json.loads((RELEASE / "release.json").read_text("utf8"))["sha256"]}
    for name in ("empresas_bloco7_1.parquet", "painel_fundamentos.parquet"):
        if compute_file_sha256(RELEASE / name) != files["release_bloco7_1"][name]:
            raise SystemExit(f"bloco7_1/{name} mudou depois de publicado")
    cand, wins = candidates(), windows()
    companies = pl.read_parquet(RELEASE / "empresas_bloco7_1.parquet", columns=["ticker"])
    panel = pl.read_parquet(RELEASE / "painel_fundamentos.parquet", columns=["ticker", "provider_symbol"])
    symbols = reading_symbols(cand, wins, companies, panel)
    vista = vintage_vista(ROOT, COTAHIST)
    dates, missing = dated_symbols(vista, symbols)
    within_windows(dates)
    write(cand, O / "candidatos_bloco8.csv")
    write(wins, O / "janelas_ticker_bloco8.csv")
    write(dates, O / "tickers_b3_bloco8.csv")
    summary = {"simbolos": len(symbols), "com_negocio": dates.height, "sem_negocio": missing, "primeiro_pregao": dates["first_trade"].min(), "ultimo_pregao": dates["last_trade"].max(),
               "cotahist": [p.relative_to(ROOT).as_posix() for p in vista], "cotahist_sha256": {p.name: compute_file_sha256(p) for p in vista},
               "fontes_sha256": {k: v for k, v in files.items() if k != "release_bloco7_1"}, "candidatos": {"linhas": cand.height, "026085_valid_to": BRISANET_CUT["valid_to"],
               "novos": [r["company_id"] + " " + r["ticker"] for r in NEW_CANDIDATES]}, "janelas_novas": [w["company_id"] + " " + w["ticker"] for w in NEW_WINDOWS]}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    write_market(ROOT, O, {"instruments": O / "candidatos_bloco8.csv", "ticker_windows": O / "janelas_ticker_bloco8.csv", "symbol_dates": O / "tickers_b3_bloco8.csv",
                           "successions": SUCCESSIONS}, {"montado_por": "data/research/simbolos_bloco8_20261126/montar.py", "release_do_painel": "bloco7_1"})
    print(json.dumps({k: v for k, v in summary.items() if k not in ("cotahist_sha256",)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
