"""E01 - JFEN3 (BR_CVM_007811), formação 30/06/2026: recálculo do retorno da janela 01/07 a 30/09/2026
com o grupamento 5:1 documentado (Fato Relevante de 18/08/2026 e ata da AGE de 17/08/2026, RAD/CVM).

Rodar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E01_jfen3_grupamento/recalcular_retorno.py

Lê só arquivos locais (nada de rede); grava apenas nesta pasta:
    serie_diaria_janela.csv  - trajetória diária (COTAHIST bruta, fator, preço ajustado, série B3, volume)
    recalculo.json           - retornos, verificações e sha256 dos insumos
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path

import polars as pl

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parents[4]

COTAHIST = RAIZ / "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2026.parquet"
SERIE_B3 = RAIZ / "data/research/serie_b3_recuperadas_20261003/series_b3.parquet"
EVT_ACOES = RAIZ / "data/research/eventos_b3_recuperadas_20261003/eventos_acoes.parquet"
EVT_DINHEIRO = RAIZ / "data/research/eventos_b3_recuperadas_20261003/eventos_dinheiro.parquet"
RET_V9 = RAIZ / "data/audits/formacao_v9_20261003/resultado/retornos_formacao.parquet"
BASE_V9 = RAIZ / "data/exports/mestrado_didatico_v9_20261003/base_principal.parquet"
FR_TXT = next((PASTA / "texto").glob("2026-08-18_fato_*IPE180820260189007921-67.txt"))
ATA_TXT = next((PASTA / "texto").glob("2026-08-17_assembleia_AGE_Ata_*.txt"))

COMPANY = "BR_CVM_007811"
TICKER = "JFEN3"
ISIN = "BRJFENACNOR0"
FORMACAO = date(2026, 6, 30)
ENTRADA = date(2026, 7, 1)   # primeiro pregão após a formação
SAIDA = date(2026, 9, 30)    # primeiro pregão em ou após a formação seguinte (30/09/2026)
EX = date(2026, 9, 18)       # primeiro pregão grupado (prazo de ajuste encerrado em 17/09/2026)
ACOES_ANTES = 12_802_745
ACOES_DEPOIS = 2_560_549
RAZAO = 5                    # 5 ações antigas -> 1 nova (Fato Relevante 18/08/2026)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def verificar_documentos() -> dict:
    fr = FR_TXT.read_text(encoding="utf-8")
    ata = ATA_TXT.read_text(encoding="utf-8")
    norm = lambda s: re.sub(r"\s+", " ", s)  # noqa: E731
    fr, ata = norm(fr), norm(ata)
    checks = {
        "fr_razao_5_para_1": "5 (cinco) ações ordinárias para 1 (uma) ação ordinária" in fr,
        "fr_acoes_12802745_para_2560549": "12.802.745" in fr and "2.560.549" in fr,
        "fr_prazo_ajuste_ate_17_09_2026": "17 de setembro de 2026" in fr and "18/08/2026" in fr,
        "fr_negociacao_grupada_apos_prazo": "passarão a ser negociadas grupadas" in fr,
        "fr_age_17_08_2026_segunda_convocacao": "17/08/2026" in fr and "segunda convocação" in fr,
        "ata_razao_5_para_1": "5 (cinco) ações ordinárias para 1 (uma) ação ordinária" in ata,
        "ata_aprovado_por_maioria": "aprovar, por maioria de votos, o grupamento" in ata,
        "ata_prazo_ate_17_09_2026": "17 de setembro de 2026" in ata,
        "aritmetica_12802745_div_5_igual_2560549_sem_resto": ACOES_ANTES % RAZAO == 0 and ACOES_ANTES // RAZAO == ACOES_DEPOIS,
    }
    assert all(checks.values()), checks
    return checks


def main() -> None:
    docs = verificar_documentos()

    # COTAHIST bruta (date é texto ISO); só o ISIN da JFEN, só o intervalo de interesse
    c = (pl.scan_parquet(COTAHIST)
         .filter(pl.col("isin") == ISIN)
         .filter(pl.col("date").is_between(pl.lit("2026-06-29"), pl.lit("2026-10-01")))
         .select(["date", "bdi_code", "ticker", "share_spec", "open", "high", "low", "close_raw", "best_bid",
                  "best_ask", "quantity", "trades_count", "volume", "quote_factor", "dist_number", "source_file",
                  "source_sha256"])
         .collect()
         .with_columns(pl.col("date").str.to_date())
         .sort("date"))
    assert c["ticker"].unique().to_list() == [TICKER], c["ticker"].unique()
    assert c["date"].is_unique().all()
    jan = c.filter(pl.col("date").is_between(ENTRADA, SAIDA))

    # verificações mecânicas da janela
    quote_factor_1 = bool((jan["quote_factor"] == 1).all())
    mudancas_dist = (jan.with_columns(pl.col("dist_number").diff().alias("d"))
                     .filter(pl.col("d").fill_null(0) != 0)["date"].to_list())
    marcas = jan.filter(pl.col("share_spec").str.strip_chars() != "ON").select(["date", "share_spec"])
    marcas_ex = [(str(d), s) for d, s in marcas.iter_rows()]
    bdi = sorted(jan["bdi_code"].unique().to_list())

    # eventos B3 (já coletados; sem rede)
    acoes = pl.read_parquet(EVT_ACOES).filter(pl.col("code") == "JFEN")
    acoes = acoes.with_columns(pl.col("lastDatePrior").str.to_date("%d/%m/%Y").alias("data_com"))
    acoes_jan = acoes.filter(pl.col("data_com").is_between(FORMACAO, SAIDA))
    din = pl.read_parquet(EVT_DINHEIRO).filter(pl.col("code") == "JFEN")
    din = din.with_columns(pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y").alias("data_com"))
    din_jan = din.filter(pl.col("data_com").is_between(FORMACAO, SAIDA))
    ultimo_provento = str(din["data_com"].max())

    checks = {
        "quote_factor_1_em_todos_os_pregoes_da_janela": quote_factor_1,
        "dist_number_muda_so_no_dia_ex": mudancas_dist == [EX],
        "marca_ex_so_no_periodo_grupado_e_comeca_no_dia_ex": bool(marcas.height > 0 and marcas["date"].min() == EX
                                                                 and all("G" in s for _, s in marcas_ex)),
        "um_unico_evento_em_acoes_na_janela_grupamento_0_2_com_17_09": (
            acoes_jan.height == 1 and acoes_jan["label"][0] == "GRUPAMENTO"
            and acoes_jan["factor"][0].replace(",", ".").startswith("0.2") and str(acoes_jan["data_com"][0]) == "2026-09-17"),
        "nenhum_provento_em_dinheiro_na_janela": din_jan.height == 0,
        "pregao_de_entrada_e_saida_existem": bool(jan["date"].min() == ENTRADA and jan["date"].max() == SAIDA),
    }
    assert all(checks.values()), checks

    # fator: ações detidas por 1 ação original (1 antes do ex; 1/5 a partir do ex)
    tab = c.with_columns(
        pl.when(pl.col("date") < EX).then(1.0).otherwise(1.0 / RAZAO).alias("acoes_por_acao_original"),
        pl.when(pl.col("date") < EX).then(float(RAZAO)).otherwise(1.0).alias("multiplicador_base_pos_grupamento"),
    ).with_columns(
        (pl.col("close_raw") * pl.col("acoes_por_acao_original")).alias("valor_por_acao_original"),
        (pl.col("close_raw") * pl.col("multiplicador_base_pos_grupamento")).alias("fech_ajustado_base_pos_grupamento"),
    )

    b3 = (pl.scan_parquet(SERIE_B3)
          .filter((pl.col("ticker") == TICKER) & pl.col("date").is_between(date(2026, 6, 29), date(2026, 10, 1)))
          .select(["date", pl.col("close_raw").alias("b3_close_raw"), pl.col("adjusted_close").alias("b3_adjusted_close"),
                   pl.col("share_ratio").alias("b3_share_ratio"), pl.col("cash_per_share").alias("b3_cash_per_share"),
                   pl.col("events").alias("b3_events"), pl.col("ex_marks").alias("b3_ex_marks"),
                   pl.col("adjustment_segment").alias("b3_segmento")])
          .collect())
    tab = tab.join(b3, on="date", how="left")
    tab = tab.with_columns(
        (pl.col("fech_ajustado_base_pos_grupamento") / pl.col("fech_ajustado_base_pos_grupamento").shift(1)).log().alias("log_ret_dia"),
        pl.col("date").is_between(ENTRADA, SAIDA).alias("na_janela"),
    )
    assert (tab.filter(pl.col("na_janela"))
            .select(((pl.col("b3_adjusted_close") - pl.col("fech_ajustado_base_pos_grupamento")).abs() < 1e-9).all())
            .item()), "série B3 diverge da COTAHIST ajustada pelo fator documental"
    tab.write_csv(PASTA / "serie_diaria_janela.csv")

    def linha(d):
        return tab.filter(pl.col("date") == d).row(0, named=True)

    e, s, x, xa = linha(ENTRADA), linha(SAIDA), linha(EX), linha(date(2026, 9, 17))
    ret_cotahist = s["valor_por_acao_original"] / e["valor_por_acao_original"] - 1
    ret_b3 = s["b3_adjusted_close"] / e["b3_adjusted_close"] - 1
    ret_sem_fator = s["close_raw"] / e["close_raw"] - 1
    assert abs(ret_cotahist - ret_b3) < 1e-12

    v9 = (pl.scan_parquet(RET_V9)
          .filter((pl.col("company_id") == COMPANY) & (pl.col("formation_date").cast(pl.Date) == FORMACAO))
          .collect().row(0, named=True))
    base = (pl.scan_parquet(BASE_V9)
            .filter((pl.col("company_id") == COMPANY) & (pl.col("formation_date").cast(pl.Date) == FORMACAO))
            .select(["ticker", "alt_ticker", "return_future_pct", "return_volume_first_pct", "excess_return_pct",
                     "excess_rf_pct", "benchmark_return_pct", "return_future_pct_winsor", "excess_return_pct_winsor",
                     "excess_rf_pct_winsor", "return_volume_first_pct_winsor", "return_cross_check",
                     "janela_com_alerta", "situacao_especial_na_janela", "return_known_date"])
            .collect().row(0, named=True))
    bench = v9["benchmark_return"]
    rf = v9["risk_free_return"]

    # dia ex: movimento residual depois do fator
    ex_bruto = x["close_raw"] / xa["close_raw"] - 1
    ex_ajustado = x["fech_ajustado_base_pos_grupamento"] / xa["fech_ajustado_base_pos_grupamento"] - 1

    out = {
        "observacao": {"company_id": COMPANY, "ticker": TICKER, "isin": ISIN, "formation_date": str(FORMACAO),
                       "entrada": str(ENTRADA), "saida": str(SAIDA), "retorno_conhecido_em": str(SAIDA),
                       "dia_ex": str(EX), "data_com": "2026-09-17"},
        "documentos": {"verificacoes": docs, "fato_relevante_txt": FR_TXT.name, "ata_txt": ATA_TXT.name},
        "verificacoes_janela": checks,
        "detalhes_janela": {"mudancas_dist_number": [str(d) for d in mudancas_dist], "marcas_ex": marcas_ex,
                            "bdi_codes": bdi, "ultimo_provento_em_dinheiro_b3": ultimo_provento},
        "precos": {
            "entrada_close_raw": e["close_raw"], "entrada_negocios": e["trades_count"], "entrada_quantidade": e["quantity"],
            "saida_close_raw": s["close_raw"], "saida_negocios": s["trades_count"], "saida_quantidade": s["quantity"],
            "vespera_ex_close_raw": xa["close_raw"], "ex_close_raw": x["close_raw"], "ex_negocios": x["trades_count"],
            "ex_quantidade": x["quantity"], "ex_open": x["open"], "ex_bid": x["best_bid"], "ex_ask": x["best_ask"],
            "b3_entrada_ajustado": e["b3_adjusted_close"], "b3_saida_ajustado": s["b3_adjusted_close"],
        },
        "retornos": {
            "cotahist_bruta_com_fator_5_1": ret_cotahist,
            "serie_b3": ret_b3,
            "cotahist_bruta_sem_fator": ret_sem_fator,
            "yahoo_v9": v9["return_yahoo_adj"],
            "dia_ex_bruto": ex_bruto,
            "dia_ex_com_fator": ex_ajustado,
        },
        "derivados_propostos": {
            "return_future_pct": 100 * ret_cotahist,
            "return_volume_first_pct": 100 * ret_cotahist,
            "excess_return_pct": 100 * (ret_cotahist - bench),
            "excess_rf_pct": 100 * (ret_cotahist - rf),
            "benchmark_return_pct_inalterado": 100 * bench,
            "risk_free_return_pct_inalterado": 100 * rf,
        },
        "valores_v9": base,
        "insumos_sha256": {str(p.relative_to(RAIZ)).replace("\\", "/"): sha256(p)
                           for p in [COTAHIST, SERIE_B3, EVT_ACOES, EVT_DINHEIRO, RET_V9, BASE_V9]},
        "cotahist_fonte_original": {"source_file": e["source_file"], "source_sha256": e["source_sha256"]},
    }
    (PASTA / "recalculo.json").write_text(json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ["verificacoes_janela", "detalhes_janela", "precos", "retornos",
                                          "derivados_propostos", "valores_v9"]}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
