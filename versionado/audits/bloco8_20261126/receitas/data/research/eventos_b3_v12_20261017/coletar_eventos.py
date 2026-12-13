"""Eventos corporativos da B3 das companhias novas da v12 (fase 3), pelo módulo marketdata.sources.b3.listed_companies.

A regra é a mesma das coletas das 277, das 58 e da v11 (data/research/eventos_b3_v11_20261004/coletar_eventos.py), agora no pacote
desde 16/10/2026: mesmo endpoint público da B3 (listedCompaniesProxy/CompanyCall), mesma regra de nome de pregão e de paginação,
respostas guardadas com sha256, 0,6 s entre consultas e retomada sem repetir consultas.
- códigos: as quatro letras dos tickers dos candidatos das 56 e dos seus antecessores
  (data/audits/formacao_v12_20261017/candidatos/candidatos_novas_base.csv);
- os códigos das 3 antecessoras do D1 (AMBV, GETI e IMCH) já foram coletados na coleta das 277
  (data/research/eventos_b3_20261002) e não são consultados de novo: as séries delas usam aqueles eventos;
- nomes de pregão: COTAHIST à vista local, BDI da política v1 (02, 05, 06, 07, 08); o último nome de cada código.
Nenhum código coincide com os de coletas anteriores (conferido).

Executar da raiz: python data/research/eventos_b3_v12_20261017/coletar_eventos.py
Saídas: respostas/, emissores.parquet, eventos_dinheiro.parquet, eventos_acoes.parquet e manifest.json.
"""
import glob
import json
from pathlib import Path

import polars as pl

from marketdata.sources.b3.listed_companies import collect_to_folder, normalized

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
CANDIDATES = ROOT / "data/audits/formacao_v12_20261017/candidatos/candidatos_novas_base.csv"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004"
POLICY_V1 = ROOT / "data/research/round5/research_policy_v1.json"


def main():
    cand = pl.read_csv(CANDIDATES, infer_schema_length=0)
    pairs = pl.concat([cand.select("company_id", "ticker"),
                       cand.filter(pl.col("predecessor_ticker").is_not_null())
                       .select("company_id", pl.col("predecessor_ticker").str.split(">").alias("ticker")).explode("ticker")])
    codes = pairs.select(pl.col("ticker").str.slice(0, 4).alias("code"), "company_id").unique()
    if not codes["code"].is_unique().all():
        raise ValueError("código em duas companhias")
    company_of = dict(codes.iter_rows())
    for previous in sorted(glob.glob(str(ROOT / "data/research/eventos_b3*/emissores.parquet"))):
        if Path(previous).parent == O:
            continue
        hit = set(company_of) & set(pl.read_parquet(previous)["code"].to_list())
        if hit:
            raise ValueError(f"código já coletado em {previous}: {sorted(hit)}")
    policy = json.loads(POLICY_V1.read_text("utf8"))["price_policy"]
    allowed = sorted(k for k, v in policy["bdi"].items() if v.get("decision") == "allow")
    quotes = (pl.scan_parquet(VISTA / "anos" / "*.parquet")
              .filter(pl.col("ticker").is_in(sorted(set(pairs["ticker"]))) & pl.col("market_type_code").is_in(policy["markets"])
                      & pl.col("bdi_code").is_in(allowed)).select("ticker", "date", "short_name").collect())
    by_code = quotes.sort("date").group_by(pl.col("ticker").str.slice(0, 4).alias("code")).agg(
        pl.col("short_name").str.strip_chars().last().alias("last"), pl.col("short_name").str.strip_chars().unique().alias("all"))
    cotahist_last = dict(by_code.select("code", "last").iter_rows())
    cotahist_names = {c: {normalized(n) for n in names} for c, names in by_code.select("code", "all").iter_rows()}
    manifest = collect_to_folder(O, company_of, cotahist_names, cotahist_last)
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("files", "responses")}, ensure_ascii=False, default=str)[:2000])


if __name__ == "__main__":
    main()
