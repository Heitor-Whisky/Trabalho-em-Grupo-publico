# -*- coding: utf-8 -*-
"""Varredura complementar (mecânica): papéis de ação/unit novos (ISIN que estreia na COTAHIST) com a
mesma raiz de quatro letras do papel escolhido, cujo primeiro pregão cai dentro de uma janela incluída
na v9. Pega distribuições em outra classe que a lista de eventos da B3 não registra (ex.: PN resgatável
bonificada). Recibos, direitos e bônus de subscrição (ISIN com D/R/N na posição 7) ficam fora.

Somente leitura; grava varredura_novos_isins.csv nesta pasta. Rodar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E02_distribuicoes_sem_fator/varrer_novos_isins.py
"""
from pathlib import Path
import polars as pl

ROOT = Path.cwd()
OUT = ROOT / "data/audits/revisao_v11_20261004/evidencias/E02_distribuicoes_sem_fator"
fs = sorted((ROOT / "data/research/cotahist_vista_v11_20261004/anos").glob("COTAHIST_VISTA_*.parquet"))
first = (pl.concat([pl.scan_parquet(str(f)).select("isin", "ticker", "date", "bdi_code").collect() for f in fs])
         .sort("date").group_by("isin").agg(pl.col("date").first().alias("primeiro_pregao"), pl.col("ticker").first().alias("papel_novo"),
                                            pl.col("bdi_code").first().alias("bdi")))
first = first.with_columns(pl.col("primeiro_pregao").str.to_date(), pl.col("papel_novo").str.slice(0, 4).alias("code"),
                           pl.col("papel_novo").str.slice(4).alias("suf"), pl.col("isin").str.slice(6, 1).alias("tipo_isin"))
first = first.filter(pl.col("suf").is_in(["3", "4", "5", "6", "7", "8", "11"]) & (pl.col("primeiro_pregao") > pl.date(2010, 1, 10)))
base = (pl.scan_parquet(ROOT / "data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet").filter(pl.col("included_main"))
        .select("ticker", "isin", "formation_date", "entry_date", "exit_date", "return_future_pct").collect()
        .with_columns(*[pl.col(c).cast(pl.Date) for c in ["formation_date", "entry_date", "exit_date"]], pl.col("ticker").str.slice(0, 4).alias("code")))
m = (base.join(first, on="code").filter((pl.col("primeiro_pregao") > pl.col("entry_date")) & (pl.col("primeiro_pregao") <= pl.col("exit_date"))
                                        & (pl.col("isin") != pl.col("isin_right")))
     .with_columns(pl.when(pl.col("tipo_isin").is_in(["D", "R", "N"])).then(pl.lit("recibo/direito/bônus de subscrição"))
                   .otherwise(pl.lit("ação ou unit")).alias("natureza")))
NOTAS = {
    "AXIA7": "PNC bonificada (E02, reconstruída)", "CYRE4": "PN especial bonificada (E02, reconstruída)", "RENT4": "PN bonificada (E02, reconstruída)",
    "AXIA5": "PNA1 da conversão das PNA (não atinge a ON)", "AXIA6": "troca de código ELET6 -> AXIA6 (não atinge a ON)",
    "TIET3": "reorganização AES Tietê (migração de emissor); fora do padrão de distribuição", "ALUP4": "classe das units passa a negociar; sem distribuição",
    "ALUP3": "classe das units passa a negociar; sem distribuição", "TAEE3": "classe das units passa a negociar; sem distribuição",
    "TAEE4": "classe das units passa a negociar; sem distribuição", "SAPR11": "criação de units por conversão voluntária; sem distribuição",
    "CPLE11": "criação de units por conversão voluntária; sem distribuição", "IGTI11": "reorganização Jereissati/Iguatemi (linhagem); fora do padrão",
    "IGTI4": "classe das units passa a negociar; sem distribuição", "DEXP4": "PN passa a negociar; número de distribuição da DEXP3 inalterado",
    "TASA4": "PN com novo ISIN; sem evento de distribuição na B3", "BOBR3": "ON passa a negociar; sem distribuição", "ISAE4": "troca de código TRPL4 -> ISAE4",
    "RIAA3": "mesmo código com novo ISIN (linhagem); fora do padrão", "SAUD3": "mesmo código com novo ISIN (linhagem); fora do padrão",
    "KLBN11": "units Klabin (2014); sem distribuição",
    "GFSA11": ("ações novas do aumento de capital homologado (IPE 03-04/01/2023, protocolos 016101IPE030120230104493011-80 e "
               "016101IPE030120230104492913-96), linha A01 negociada só em 09-10/01/2023; número de distribuição da GFSA3 "
               "inalterado (122); sem distribuição aos acionistas (ver E10)"),
}
m = m.with_columns(pl.col("papel_novo").replace_strict(NOTAS, default=None).alias("leitura"))
m = m.select("ticker", "formation_date", "entry_date", "exit_date", "papel_novo", "isin_right", "primeiro_pregao", "bdi", "natureza",
             "leitura", "return_future_pct").rename({"isin_right": "isin_novo"}).sort("natureza", "formation_date")
m.write_csv(OUT / "varredura_novos_isins.csv")
print(m.group_by("natureza").len())
with pl.Config(tbl_rows=80, tbl_width_chars=220, fmt_str_lengths=60):
    print(m.filter(pl.col("natureza") == "ação ou unit"))
