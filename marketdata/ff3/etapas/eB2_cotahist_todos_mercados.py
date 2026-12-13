"""eB2: COTAHIST de TODOS os mercados a partir dos 17 zips oficiais do projeto Trabalho em Grupo, lidos com o parser do MarketData (marketdata.sources.b3.cotahist.CotahistParser).

Reaproveitamento (PLANO_V2_6.md, def. 1 e 7): o parquet usado até a v2.5 (cotahist_vista_v11) é a extração do mercado 010; os mercados 017 (leilão) e 020 (fracionário) só existem nos zips.
  * conferência: as linhas do 010 lidas pelo parser (todos os emissores) são comparadas, ano a ano, com o parquet usado (contagem e hash de conteúdo de data, ticker, BDI, ISIN,
    fechamento bruto, fator de cotação, volume, negócios e número de distribuição); qualquer diferença é registrada e interrompe a execução;
  * extração: linhas dos mercados 010, 017 e 020 cujo ISIN tem código de emissor de uma empresa da amostra (todos os tipos de instrumento), com zip, sha256 do zip e linha;
  * o parser marca cada linha com o horário de ingestão (`ingestion_timestamp`); a coluna é descartada para que duas rodadas sejam idênticas;
  * o código do parser é lido do projeto de origem sem gravar bytecode (sys.dont_write_bytecode); o sha256 do arquivo do módulo vai para o manifesto (mapa de módulos).
Saídas (dados/): cotahist_bruto_amostra, cotahist_conferencia_010
"""
import hashlib
import io
import sys
import zipfile

import polars as pl

from comum import COTAHIST, COTAHIST_ZIPS, MARKETDATA, Etapa, hash_conteudo

MERCADOS = {"010", "017", "020"}
CHAVE = ["date", "ticker", "bdi_code", "isin", "close_raw", "quote_factor", "volume", "trades_count", "dist_number"]


def parser(E):
    sys.dont_write_bytecode = True
    if str(MARKETDATA.parent) not in sys.path:
        sys.path.insert(0, str(MARKETDATA.parent))
    E.ler_bytes(MARKETDATA / "sources" / "b3" / "cotahist.py")          # sha256 do código reaproveitado no manifesto
    from marketdata.sources.b3.cotahist import CotahistParser
    return CotahistParser()


def main():
    with Etapa(__file__) as E:
        P = parser(E)
        t = E.ler_v2("tickers_v2").filter(pl.col("incluido"))
        emis = t.with_columns(pl.col("isin").str.slice(2, 4).alias("emissor")).group_by("emissor").agg(pl.col("company_id").first()).rename({"company_id": "company_id"})
        partes, conf = [], []
        for z in COTAHIST_ZIPS:
            b = E.ler_bytes(z)
            sha = hashlib.sha256(b).hexdigest()
            with zipfile.ZipFile(io.BytesIO(b)) as zf:
                nomes = [n for n in zf.namelist() if n.lower().endswith(".txt")] or zf.namelist()
                with zf.open(nomes[0]) as f:
                    d = P.parse_lines(io.TextIOWrapper(f, encoding="latin1"), market_types=MERCADOS, source_file=z.name)
            d = d.drop("ingestion_timestamp", "security_id", strict=False).with_columns(pl.lit(sha).alias("source_sha256"))
            ano = int(z.stem[-4:])
            # conferência do 010 com o parquet usado até a v2.5
            pq = COTAHIST / f"COTAHIST_VISTA_{ano}.parquet"
            p0 = pl.read_parquet(io.BytesIO(E.ler_bytes(pq)), columns=CHAVE) if pq.exists() else pl.DataFrame()
            d0 = d.filter(pl.col("market_type_code") == "010").select(CHAVE)
            if p0.height:
                p0 = p0.with_columns(pl.col(c).cast(d0.schema[c]) for c in CHAVE)
            iguais = p0.height == d0.height and p0.height > 0 and hash_conteudo(p0) == hash_conteudo(d0)
            conf.append({"zip": z.name, "ano": ano, "sha256_zip": sha, "linhas_010_parser": d0.height, "linhas_010_parquet_usado": p0.height, "conteudo_identico": iguais,
                         "linhas_017": d.filter(pl.col("market_type_code") == "017").height, "linhas_020": d.filter(pl.col("market_type_code") == "020").height})
            d = d.with_columns(pl.col("isin").str.slice(2, 4).alias("emissor")).join(emis, on="emissor", how="inner").drop("emissor")
            partes.append(d)
            print(z.name, conf[-1], flush=True)
        c = pl.DataFrame(conf)
        E.gravar(c, "cotahist_conferencia_010")
        a = pl.concat(partes, how="diagonal_relaxed").sort("date", "ticker", "market_type_code", "bdi_code", "source_line")
        E.gravar(a, "cotahist_bruto_amostra")
        print(a.group_by("market_type_code").agg(pl.len(), pl.col("ticker").n_unique()).sort("market_type_code"))
        if not c["conteudo_identico"].all():
            print("CONFERÊNCIA DO 010 FALHOU:", c.filter(~pl.col("conteudo_identico")).to_dicts())
            sys.exit(1)


if __name__ == "__main__":
    main()
