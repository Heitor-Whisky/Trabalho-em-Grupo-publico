"""Insumos e configuração da formação v12.1 (17/10/2026): a formação v12 com quatro mudanças de instrumento e retorno.

Executar da raiz, depois de data/research/serie_b3_v12_1_20261017/construir.py: python data/audits/formacao_v12_1_20261017/preparar_formacao_v12_1.py
Plano: docs/pesquisa/PROXIMA_ETAPA_V12.md (bloco A). Tudo o mais é o da formação v12 (data/audits/formacao_v12_20261017), sem mudança:
1. Rumo (BR_CVM_017450), D1 aplicado (cada período de ticker com um só emissor, pelo ISIN; janelas da COTAHIST):
   - o candidato RAIL3 da v12 tinha a linhagem ALLL3 > RUMO3 > RAIL3 desde 2011. De 01/04/2015 a 10/03/2017 o RUMO3 (BRRUMOACNOR3) era da
     Rumo Logística (CVM 23450), outra emissora (E13 da revisão v11), e o Yahoo (RAIL3.SA) só tem barras desde 02/04/2015, que são as do
     RUMO3. Na v12.1 o RAIL3 começa no próprio ISIN (BRRAILACNOR9, primeiro pregão 13/03/2017), sem antecessor e sem censura;
   - entra o ALLL3 (BRALLLACNOR6), a ação própria da companhia até 31/03/2015, com a série B3 de data/research/serie_b3_v12_1_20261017
     (censurado à esquerda, como os candidatos de 2011).
2. Sinqia (BR_CVM_022799): entra o SNSL3M (BRSNSLACNOR9, Bovespa Mais, 08/03/2013 a 31/01/2014), com a série B3 nova, e a sucessão de
   liquidez SNSL3M > SQIA3 em 03/02/2014 (mesmo ISIN; troca para o segmento principal). Só a liquidez muda: a série do SQIA3 não é tocada.
3. Somos (BR_CVM_022551): sucessão de liquidez ABRE11 > SEDU3 em 26/09/2014 (FR de 08/09/2014, E08: units extintas e PN convertidas em
   ON 1:1). Só a liquidez muda. A janela de 30/06/2014, que atravessa a troca, continua sem saída (composição da unit sem documento).
4. Contax 31/12/2019: a correção da v12 (saída no ATMP3 da renomeação 1:1 mais os direitos LIQO1) passa do tipo documental ao tipo
   succession_documental_rights (v12.1), com os mesmos números e a mesma evidência. A base aceita a saída no código sucessor só nas
   correções de sucessão (a regra da ocorrência do papel); o tipo novo é o da sucessão com direitos.
Sucessões de liquidez: as da v11.2 mais as duas acima (sucessoes_liquidez_v12_1.csv). Volumes: os da v12 intactos, mais os pregões do
ALLL3 e do SNSL3M pela mesma regra (COTAHIST à vista, mercado 010, BDI v2, até 01/10/2026, a primeira linha do arquivo por pregão).
Saídas: candidatos_v12_1.csv, series_b3_formacao_v12_1.parquet, volumes_liquidez_v12_1.parquet, sucessoes_liquidez_v12_1.csv,
correcoes_retorno_v12_1.parquet, formacao_v12_1.json e preparar_formacao_v12_1.json.
"""
import json
import os
from pathlib import Path

import polars as pl

from marketdata.services.formation_panel import load_candidates
from marketdata.services.instrument_candidates import attach_ids
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
F12 = ROOT / "data/audits/formacao_v12_20261017"
CANDIDATES = F12 / "candidatos/candidatos_v12.csv"
SERIES = F12 / "candidatos/series_b3_formacao_v12.parquet"
VOLUMES = F12 / "volumes_liquidez_v12.parquet"
SUCCESSIONS = ROOT / "data/audits/formacao_v11_2_20261005/sucessoes_liquidez_v11_2.csv"
CORRECTIONS = F12 / "correcoes_retorno_v12.parquet"
CONFIG = F12 / "formacao_v12.json"
NEW_SERIES = ROOT / "data/research/serie_b3_v12_1_20261017/series_b3.parquet"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
CUTOFF = "2026-10-01"
BDI_V2 = ["02", "05", "06", "07", "08", "58"]
KEY = ["company_id", "formation_date"]
RUMO, SINQIA, SOMOS, CONTAX = "BR_CVM_017450", "BR_CVM_022799", "BR_CVM_022551", "BR_CVM_019100"
NEW_ROWS = [dict(company_id=RUMO, ticker="ALLL3", isin="BRALLLACNOR6", share_class="ON", valid_from="2011-01-03", valid_to="2015-03-31",
                 left_censored="true", provider_symbol="ALLL3.B3", predecessor_ticker=None, issuer_name="ALL AMER LAT",
                 price_source="b3_cotahist_total_return"),
            dict(company_id=SINQIA, ticker="SNSL3M", isin="BRSNSLACNOR9", share_class="ON", valid_from="2013-03-08", valid_to="2014-01-31",
                 left_censored="false", provider_symbol="SNSL3M.B3", predecessor_ticker=None, issuer_name="SENIOR SOLUTION",
                 price_source="b3_cotahist_total_return")]
RAIL3_FROM = "2017-03-13"
NEW_SUCCESSIONS = [dict(company_id=SOMOS, provider_symbol="SEDU3.B3", predecessor_symbol="ABRE11.B3", succession_date="2014-09-26",
                        successor_listed_before="false"),
                   dict(company_id=SINQIA, provider_symbol="SQIA3.B3", predecessor_symbol="SNSL3M.B3", succession_date="2014-02-03",
                        successor_listed_before="false")]
CONTAX_DATE = "2019-12-31"


def candidates():
    c = pl.read_csv(CANDIDATES, infer_schema_length=0)
    rail = (pl.col("company_id") == RUMO) & (pl.col("ticker") == "RAIL3")
    row = c.filter(rail)
    if row.height != 1 or row["predecessor_ticker"][0] != "ALLL3>RUMO3" or row["valid_from"][0] != "2011-01-03" or row["isin"][0] != "BRRAILACNOR9":
        raise ValueError("candidato RAIL3 da v12 diferente do esperado")
    c = c.with_columns(pl.when(rail).then(pl.lit(RAIL3_FROM)).otherwise(pl.col("valid_from")).alias("valid_from"),
                       pl.when(rail).then(pl.lit(None, pl.String)).otherwise(pl.col("predecessor_ticker")).alias("predecessor_ticker"),
                       pl.when(rail).then(pl.lit("false")).otherwise(pl.col("left_censored")).alias("left_censored"))
    new = attach_ids(pl.DataFrame(NEW_ROWS, schema={k: pl.String for k in NEW_ROWS[0]})).select(c.columns)
    if set(new["instrument_id"].to_list()) & set(c["instrument_id"].to_list()) or set(new["provider_symbol"].to_list()) & set(c["provider_symbol"].to_list()):
        raise ValueError("candidato novo repetido")
    out = pl.concat([c, new], how="vertical")
    target = O / "candidatos_v12_1.csv"
    out.write_csv(target)
    loaded = load_candidates(target)
    return target, {"v12": c.height, "v12_1": loaded.height, "novos": new.select("company_id", "ticker", "valid_from", "valid_to").to_dicts(),
                    "rail3": {"valid_from_v12": "2011-01-03", "valid_from_v12_1": RAIL3_FROM, "predecessor_v12": "ALLL3>RUMO3"}}


def series():
    old = pl.read_parquet(SERIES)
    added = pl.read_parquet(NEW_SERIES).select(old.columns).cast(old.schema)
    if set(added["provider_symbol"].to_list()) & set(old["provider_symbol"].to_list()):
        raise ValueError("série nova já existe na formação v12")
    out = pl.concat([old, added], how="vertical")
    target = O / "series_b3_formacao_v12_1.parquet"
    out.write_parquet(target, compression="zstd")
    reread = pl.read_parquet(target)
    if not (reread.head(old.height).equals(old) and reread.tail(added.height).equals(added)):
        raise ValueError("releitura das séries suplementares diferente")
    return target, {"barras_novas": added.group_by("provider_symbol").len().sort("provider_symbol").to_dicts()}


def volumes():
    base = pl.read_parquet(VOLUMES)
    tickers = {r["ticker"]: r["provider_symbol"] for r in NEW_ROWS}
    q = (pl.scan_parquet(VISTA / "*.parquet")
         .filter(pl.col("ticker").is_in(list(tickers)) & (pl.col("market_type_code") == "010") & pl.col("bdi_code").cast(pl.String).is_in(BDI_V2)
                 & (pl.col("date") <= CUTOFF))
         .select("ticker", pl.col("date").str.to_date(), pl.col("bdi_code").cast(pl.String), "source_line", "quantity",
                 pl.col("volume").cast(pl.Float64).alias("financial_volume"), pl.col("trades_count").alias("trades"))
         .collect().sort("ticker", "date", "source_line").unique(["ticker", "date"], keep="first", maintain_order=True))
    new = q.with_columns(pl.col("ticker").replace_strict(tickers).alias("provider_symbol"), pl.col("ticker").alias("source_ticker")).select(
        base.columns).cast(base.schema).sort("provider_symbol", "date")
    if set(new["provider_symbol"].to_list()) & set(base["provider_symbol"].to_list()):
        raise ValueError("símbolo novo já nos volumes da v12")
    out = pl.concat([base, new])
    if not out.head(base.height).equals(base) or out.select("provider_symbol", "date").is_duplicated().any():
        raise ValueError("volumes v12.1: prefixo alterado ou pregão repetido")
    target = O / "volumes_liquidez_v12_1.parquet"
    out.write_parquet(target, compression="zstd")
    return target, {"pregoes_novos": new.group_by("provider_symbol", "bdi_code").len().sort("provider_symbol", "bdi_code").to_dicts()}


def successions():
    base = pl.read_csv(SUCCESSIONS, infer_schema_length=0)
    out = pl.concat([base, pl.DataFrame(NEW_SUCCESSIONS).select(base.columns)], how="vertical")
    target = O / "sucessoes_liquidez_v12_1.csv"
    out.write_csv(target)
    return target, {"v11_2": base.height, "v12_1": out.height}


def corrections():
    base = pl.read_parquet(CORRECTIONS)
    key = (pl.col("company_id") == CONTAX) & (pl.col("formation_date").cast(pl.String) == CONTAX_DATE)
    row = base.filter(key)
    if row.height != 1 or row["correction_type"][0] != "documental" or row["provider_symbol"][0] != "LIQO3.B3":
        raise ValueError("correção da Contax da v12 diferente da esperada")
    out = base.with_columns(pl.when(key).then(pl.lit("succession_documental_rights")).otherwise(pl.col("correction_type")).alias("correction_type"))
    if not out.filter(~key).equals(base.filter(~key)):
        raise ValueError("outras correções alteradas")
    target = O / "correcoes_retorno_v12_1.parquet"
    out.write_parquet(target, compression="zstd")
    return target, {"v12": base.height, "v12_1": out.height, "contax_tipo": ["documental", "succession_documental_rights"]}


def main():
    c, cs = candidates()
    s, ss = series()
    v, vs = volumes()
    u, us = successions()
    k, ks = corrections()
    cfg = json.loads(CONFIG.read_text("utf8"))
    resolved = {name: (F12 / p).resolve() for name, p in cfg["inputs"].items()}
    rel = lambda p: Path(os.path.relpath(p, O)).as_posix()
    inputs = {name: rel(p) for name, p in resolved.items()} | {"candidates": c.name, "supplementary_prices": s.name, "liquidity_volumes": v.name,
                                                               "liquidity_successions": u.name, "return_corrections": k.name}
    (O / "formacao_v12_1.json").write_text(json.dumps({**cfg, "inputs": inputs, "output": "resultado"}, ensure_ascii=False, indent=2), encoding="utf8")
    summary = {"candidatos": cs, "series": ss, "volumes": vs, "sucessoes": us, "correcoes": ks,
               "inputs": {rel(p): compute_file_sha256(p) for p in [CANDIDATES, SERIES, VOLUMES, SUCCESSIONS, CORRECTIONS, CONFIG, NEW_SERIES]},
               "code_sha256": compute_file_sha256(Path(__file__)),
               "saidas": {p.name: compute_file_sha256(p) for p in [c, s, v, u, k, O / "formacao_v12_1.json"]}}
    (O / "preparar_formacao_v12_1.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({x: y for x, y in summary.items() if x != "inputs"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
