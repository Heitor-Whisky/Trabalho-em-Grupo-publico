"""Insumos e configurações da formação v11.2.

Executar da raiz, depois do E20 e do E21 verificados (e antes da formação): python data/audits/formacao_v11_2_20261005/preparar_formacao_v11_2.py
A formação v11.2 é a v11.1 (mesmos preços do Yahoo, candidatos, séries B3, volumes da COTAHIST, painel contábil de 368 companhias mais a
Smiles) com estas mudanças, todas por anexação conferida (o prefixo de cada arquivo da v11.1 fica byte a byte igual):
- candidatos_formacao_v11_2.csv: os da v11.1 mais o SMLE3 da Smiles S.A. (E21, BR_CVM_023140);
- series_b3_formacao_v11_2.parquet: as da v11.1 mais a SMLE3.B3 (série de retorno total da B3 com os proventos documentados do E21);
- volumes_liquidez_v11_2.parquet: os da v11.1 mais os pregões do SMLE3 (COTAHIST, mercado 010, BDI v2, até 01/10/2026, como em
  data/audits/formacao_v11_20261004/liquidez_cotahist/montar_volumes.py, que não é rodado de novo: tem caminho de entrada fixo);
- sucessoes_liquidez_v11_2.csv: as seis sucessões da v11.1 (successor_listed_before = false) mais as três conversões PN em ON do E20
  (successor_listed_before = true: a ON já negociava antes da troca);
- inputs.return_corrections: data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet (só na formação com correções).
Saídas: os arquivos acima e formacao_v11_2.json / formacao_v11_2_sem_correcoes.json (a formação lê o painel de data/exports/v11_2_20261005).
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.formation_panel import SUCCESSION_COLUMNS, load_candidates
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
F11 = ROOT / "data/audits/formacao_v11_20261004"
F111 = ROOT / "data/audits/formacao_v11_1_20261004"
REV = ROOT / "data/audits/revisao_v11_2_20261005"
E20, E21 = REV / "evidencias/E20_conversoes_pn_on", REV / "evidencias/E21_smiles_sa"
SERIES = ROOT / "data/research/serie_b3_smiles_v11_2_20261005/series_b3.parquet"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
BDI_V2 = ["02", "05", "06", "07", "08", "58"]
CUTOFF = "2026-10-01"
SMILES = "BR_CVM_023140"


def verified(theme, ids):
    items = {i["id"]: i for i in json.loads((theme / "verificacao.json").read_text("utf8"))["itens"]}
    bad = [i for i in ids if i not in items or items[i]["veredito"] not in ("confirmado", "corrigido")]
    if bad:
        raise SystemExit(f"{theme.name}: item sem veredito confirmado ou corrigido: {bad}")
    return items


def candidates():
    text = (F111 / "candidatos_formacao_v11_1.csv").read_text("utf8")
    row = (E21 / "candidato_smle3.csv").read_text("utf8").splitlines()
    if row[0] != text.splitlines()[0]:
        raise ValueError("candidato da Smiles com outro esquema")
    out = text if text.endswith("\n") else text + "\n"
    out += row[1] + "\n"
    target = O / "candidatos_formacao_v11_2.csv"
    target.write_text(out, encoding="utf8", newline="")
    c = load_candidates(target)
    if c.filter(pl.col("company_id") == SMILES).height != 1 or not text.splitlines() == target.read_text("utf8").splitlines()[:len(text.splitlines())]:
        raise ValueError("candidatos v11.2: prefixo alterado ou a Smiles não entrou uma vez")
    return target, c.height


def series():
    base = pl.read_parquet(F11 / "candidatos/series_b3_formacao_v11.parquet")
    new = pl.read_parquet(SERIES).select(base.columns).cast(base.schema)
    if set(new["provider_symbol"]) & set(base["provider_symbol"]) or new["provider_symbol"].unique().to_list() != ["SMLE3.B3"]:
        raise ValueError("série da Smiles repetida ou com outro símbolo")
    out = pl.concat([base, new])
    if not out.head(base.height).equals(base):
        raise ValueError("série v11.2: prefixo alterado")
    target = O / "series_b3_formacao_v11_2.parquet"
    out.write_parquet(target, compression="zstd")
    return target, new.height


def volumes():
    base = pl.read_parquet(F11 / "liquidez_cotahist/volumes_liquidez_v11.parquet")
    new = (pl.scan_parquet(VISTA / "*.parquet")
           .filter((pl.col("ticker") == "SMLE3") & (pl.col("market_type_code") == "010") & pl.col("bdi_code").cast(pl.String).is_in(BDI_V2) & (pl.col("date") <= CUTOFF))
           .select("ticker", pl.col("date").str.to_date(), pl.col("bdi_code").cast(pl.String), "source_line", "quantity",
                   pl.col("volume").cast(pl.Float64).alias("financial_volume"), pl.col("trades_count").alias("trades"))
           .collect().sort("date", "source_line").unique(["ticker", "date"], keep="first", maintain_order=True)
           .with_columns(pl.lit("SMLE3.B3").alias("provider_symbol"), pl.col("ticker").alias("source_ticker"))
           .select(base.columns).cast(base.schema))
    out = pl.concat([base, new])
    if not out.head(base.height).equals(base) or out.select("provider_symbol", "date").is_duplicated().any():
        raise ValueError("volumes v11.2: prefixo alterado ou pregão repetido")
    target = O / "volumes_liquidez_v11_2.parquet"
    out.write_parquet(target, compression="zstd")
    return target, new.height


def successions():
    e20 = pl.read_csv(E20 / "sucessoes_v11_2.csv", infer_schema_length=0)
    verified(E20, ["E20-" + c for c in e20["company_id"]])
    verified(E21, ["E21-0" + str(i) for i in range(1, 9)])
    e19 = pl.read_csv(F111 / "sucessoes_liquidez_v11_1.csv", infer_schema_length=0).with_columns(pl.lit("false").alias("successor_listed_before"))
    c = load_candidates(O / "candidatos_formacao_v11_2.csv")
    new = e20.select(pl.col("company_id"), pl.col("simbolo_novo").alias("provider_symbol"), pl.col("simbolo_antigo").alias("predecessor_symbol"),
                     pl.col("data_sucessao").alias("succession_date"), pl.lit("true").alias("successor_listed_before"))
    for r in new.iter_rows(named=True):
        ok = c.filter((pl.col("company_id") == r["company_id"]) & pl.col("provider_symbol").is_in([r["provider_symbol"], r["predecessor_symbol"]])).height
        if ok < 2:
            raise ValueError(f"conversão sem os dois candidatos da v11.1: {r}")
    out = pl.concat([e19.select(SUCCESSION_COLUMNS + ["successor_listed_before"]), new.select(SUCCESSION_COLUMNS + ["successor_listed_before"])]).sort("company_id", "succession_date")
    out.write_csv(O / "sucessoes_liquidez_v11_2.csv")
    return out


def main():
    c, nc = candidates()
    s, ns = series()
    v, nv = volumes()
    table = successions()
    cfg = json.loads((F111 / "formacao_v11_1.json").read_text("utf8"))
    # resolve each v11.1 input against its own folder and write it relative to this one
    resolved = {k: (F111 / p).resolve() for k, p in cfg["inputs"].items() if k != "return_corrections"}
    rel = lambda p: Path(__import__("os").path.relpath(p, O)).as_posix()
    inputs = {k: rel(p) for k, p in resolved.items()}
    inputs |= {"panel": "../../exports/v11_2_20261005/painel_fundamentos.parquet", "candidates": c.name, "supplementary_prices": s.name,
               "liquidity_volumes": v.name, "liquidity_successions": "sucessoes_liquidez_v11_2.csv"}
    plain = {**cfg, "inputs": inputs, "output": "resultado_sem_correcoes"}
    full = {**plain, "inputs": {**inputs, "return_corrections": "../revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet"}, "output": "resultado"}
    for name, conf in [("formacao_v11_2_sem_correcoes.json", plain), ("formacao_v11_2.json", full)]:
        (O / name).write_text(json.dumps(conf, ensure_ascii=False, indent=2), encoding="utf8")
    summary = {"candidatos": nc, "barras_smle3_serie": ns, "pregoes_smle3_volumes": nv, "sucessoes": table.to_dicts(),
               "saidas": {p.name: compute_file_sha256(p) for p in (c, s, v, O / "sucessoes_liquidez_v11_2.csv")}}
    (O / "preparar_formacao_v11_2.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
