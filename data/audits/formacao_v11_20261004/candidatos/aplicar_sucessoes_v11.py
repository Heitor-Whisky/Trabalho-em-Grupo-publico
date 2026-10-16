"""Sucessões de código da GOL e da Azul (tema E09) e o candidato da Atom/Fictor (tema E12) nos candidatos da formação v11.

Executar da raiz, depois de data/research/serie_b3_sucessoes_v11_20261004/construir.py:
    python data/audits/formacao_v11_20261004/candidatos/aplicar_sucessoes_v11.py
A lista de sucessões verificada (evidência E09: sucessoes.csv e candidatos_propostos.csv) troca dois candidatos:
GOLL4 (GOLL4.B3) por GOLL54 com antecessor GOLL4 (GOLL54.B3), e AZUL4 (AZUL4.B3) por AZUL3 com antecessores AZUL4 > AZUL54 >
AZUL53 (AZUL3.B3). As séries novas são as antigas, idênticas até o último pregão do código antigo, seguidas dos pregões dos
códigos novos. Depois, a Atom/Fictor (BR_CVM_015423, recuperada por company_periods) entra no fim, com o candidato ATOM3 e a série
ATOM3.B3 da pasta fictor/ (mesmo padrão das 32). Nenhum outro candidato nem outra série muda.
Saídas (nada é regravado): candidatos_formacao_v11.csv (candidatos_v11.csv com as duas linhas trocadas no mesmo lugar),
series_b3_formacao_v11.parquet (series_b3_sem_yahoo_v11.parquet sem GOLL4.B3 e AZUL4.B3, mais GOLL54.B3, AZUL3.B3 e ATOM3.B3) e
resumo_sucessoes.json.
"""
import csv
import io
import json
from pathlib import Path

import polars as pl

from marketdata.services.formation_panel import load_candidates
from marketdata.services.instrument_candidates import candidate_instrument_id
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
E09 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E09_instrumentos_gol_azul"
SERIES = ROOT / "data/research/serie_b3_sucessoes_v11_20261004/series_b3.parquet"
CANDIDATES, SUPPLEMENTARY = O / "candidatos_v11.csv", O / "series_b3_sem_yahoo_v11.parquet"
OUT_CANDIDATES, OUT_SUPPLEMENTARY = O / "candidatos_formacao_v11.csv", O / "series_b3_formacao_v11.parquet"
FICTOR = O / "fictor"


def main():
    text = CANDIDATES.read_text("utf8")
    reader = csv.DictReader(io.StringIO(text))
    header, rows = reader.fieldnames, list(reader)
    proposed = list(csv.DictReader((E09 / "candidatos_propostos.csv").open(encoding="utf8")))
    replaced = []
    for p in proposed:
        old_id = p["substitui"].split("(")[1].rstrip(")")
        hits = [i for i, r in enumerate(rows) if r["instrument_id"] == old_id]
        if len(hits) != 1 or rows[hits[0]]["company_id"] != p["company_id"]:
            raise ValueError(f"candidato a substituir não encontrado: {p['substitui']}")
        if p["instrument_id"] != candidate_instrument_id(p["company_id"], p["ticker"], p["isin"]):
            raise ValueError(f"instrument_id do candidato proposto não confere: {p['ticker']}")
        old = rows[hits[0]]
        rows[hits[0]] = {k: p[k] for k in header}
        replaced.append({"company_id": p["company_id"], "old": {k: old[k] for k in ("ticker", "isin", "provider_symbol", "valid_from", "valid_to")},
                         "new": {k: p[k] for k in ("ticker", "isin", "provider_symbol", "valid_from", "valid_to", "predecessor_ticker")}})
    added = list(csv.DictReader((FICTOR / "candidatos_fictor.csv").open(encoding="utf8")))
    if list(added[0]) != header or {r["company_id"] for r in added} & {r["company_id"] for r in rows}:
        raise ValueError("candidato do Fictor com outro esquema ou companhia já presente")
    rows += added
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=header, lineterminator="\n" if "\r\n" not in text else "\r\n")
    writer.writeheader()
    writer.writerows(rows)
    OUT_CANDIDATES.write_text(buffer.getvalue(), encoding="utf8", newline="")
    # Every line except the two replaced ones is byte-identical.
    before, after = text.splitlines(), OUT_CANDIDATES.read_text("utf8").splitlines()
    changed = [i for i, (a, b) in enumerate(zip(before, after)) if a != b]
    if len(after) != len(before) + len(added) or len(changed) != len(replaced):
        raise ValueError(f"linhas alteradas inesperadas: {changed}")
    load_candidates(OUT_CANDIDATES)

    supplementary = pl.read_parquet(SUPPLEMENTARY)
    old_symbols = [r["old"]["provider_symbol"] for r in replaced]
    new_symbols = [r["new"]["provider_symbol"] for r in replaced]
    new = pl.read_parquet(SERIES).filter(pl.col("provider_symbol").is_in(new_symbols)).select(supplementary.columns)
    if sorted(new["provider_symbol"].unique().to_list()) != sorted(new_symbols):
        raise ValueError("série nova ausente")
    identity = {}
    for r in replaced:
        o = supplementary.filter(pl.col("provider_symbol") == r["old"]["provider_symbol"]).drop("provider_symbol").sort("date")
        n = new.filter((pl.col("provider_symbol") == r["new"]["provider_symbol"]) & (pl.col("date") <= o["date"].max())).drop("provider_symbol").sort("date")
        identity[r["new"]["provider_symbol"]] = {"compared_bars": o.height, "identical_to": r["old"]["provider_symbol"], "until": str(o["date"].max())}
        if not o.equals(n, null_equal=True):
            raise ValueError(f"{r['new']['provider_symbol']} difere de {r['old']['provider_symbol']} até {o['date'].max()}")
    kept = supplementary.filter(~pl.col("provider_symbol").is_in(old_symbols))
    fictor = pl.read_parquet(FICTOR / "series_b3_fictor.parquet").select(supplementary.columns)
    if set(fictor["provider_symbol"].unique().to_list()) != {r["provider_symbol"] for r in added} or set(fictor["provider_symbol"]) & set(kept["provider_symbol"]):
        raise ValueError("série do Fictor não confere com o candidato ou já existe")
    out = pl.concat([kept, new, fictor])
    out.write_parquet(OUT_SUPPLEMENTARY, compression="zstd")
    summary = {"replaced": replaced, "identity_before_succession": identity,
               "appended": [{k: r[k] for k in ("company_id", "ticker", "isin", "provider_symbol", "valid_from", "valid_to")} for r in added],
               "candidates": len(rows), "supplementary_symbols": out["provider_symbol"].n_unique(), "supplementary_bars": out.height,
               "supplementary_bars_added": out.height - supplementary.height,
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in
                          [CANDIDATES, SUPPLEMENTARY, SERIES, E09 / "candidatos_propostos.csv", E09 / "sucessoes.csv",
                           FICTOR / "candidatos_fictor.csv", FICTOR / "series_b3_fictor.parquet"]},
               "outputs": {p.name: compute_file_sha256(p) for p in [OUT_CANDIDATES, OUT_SUPPLEMENTARY]},
               "code": {str(Path(__file__).relative_to(ROOT)): compute_file_sha256(Path(__file__))}}
    (O / "resumo_sucessoes.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs", "outputs", "code")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
