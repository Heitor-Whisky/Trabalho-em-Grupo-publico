"""Insumos e configurações da formação v12 (fase 3).

Executar da raiz, depois de candidatos/preparar_candidatos_v12.py final: python data/audits/formacao_v12_20261017/preparar_formacao_v12.py
A formação v12 é a v11.2 com as companhias novas da v12 (as 56 e as 3 antecessoras do D1), por anexação conferida:
- candidatos: candidatos/candidatos_v12.csv (os da v11.2 com os cortes do D1 em candidatos/cortes_d1_v12.csv, mais os das novas);
- séries B3: candidatos/series_b3_formacao_v12.parquet (as da v11.2 intactas, mais as das novas usadas como fonte);
- preços e fontes do Yahoo: data/research/precos_yahoo_v12_20261017 (os da v11 intactos, mais os das novas);
- volumes_liquidez_v12.parquet: os da v11.2 intactos, mais os pregões dos símbolos novos, pela regra de
  data/audits/formacao_v11_20261004/liquidez_cotahist/montar_volumes.py (COTAHIST à vista, mercado 010, BDI v2, até 01/10/2026,
  uma linha por código e pregão, a primeira do arquivo; cada símbolo usa os pregões do código antigo até o primeiro do novo).
  AMBV4.B3 e GETI3.B3 já estão nos volumes da v11.2 e são reaproveitados;
- sucessões de liquidez: as da v11.2, sem acréscimo (nenhuma companhia nova tem troca de código entre candidatos; a linhagem BRIT3 >
  BRST3 fica dentro do candidato);
- correcoes_retorno_v12.parquet: as da v11.2, sem as janelas que deixam de existir pelo D1 (D1_DROPPED_CORRECTIONS: a Ambev S.A. só
  tem o ABEV3 desde 11/11/2013 e fica sem histórico de um ano de liquidez nas formações de 2014 antes de dezembro), com registro em
  correcoes_retiradas_d1.csv; as 10 omissões do E03 trocadas pelas mesmas correções com a evidência da fonte primária
  (pendencias/e03_omissoes/correcoes_propostas.parquet: mesmos números, só a evidência muda) e a da Eletropaulo 30/06/2018 anexada
  (pendencias/eletropaulo_20180630/correcao_proposta.parquet: documental, direito de subscrição pelo preço observado, como no E10); a da
  Contax 31/12/2019 (pendencias/ff3_conferencias/correcoes_propostas.parquet: documental, saída no ATMP3 da renomeação 1:1 mais o direito
  LIQO1) substitui a suspensão do E10 da mesma janela.
Configurações:
- formacao_v12_trava.json: os insumos da v12 com o painel contábil da v11.2 e as chaves novas desligadas. Serve para a trava contra a
  formação v11.2 (as companhias novas não têm linha no painel v11.2; as diferenças esperadas são só as do D1 na Ambev S.A. e na IMC);
- formacao_v12.json e formacao_v12_sem_correcoes.json (depois do painel v12 da fase 4): os mesmos insumos com o painel contábil v12
  (data/exports/v12_20261017) e o bloco market_signals ligado (momento 12-1, betas CAPM e FF3 de 24 a 60 meses, valor de mercado da
  capitalização documental do FF3 e retornos ajustados), com os fatores diários do NEFIN e a capitalização congelados; a versão sem
  correções não lê inputs.return_corrections, como na v11.2.
Saídas: volumes_liquidez_v12.parquet, formacao_v12_trava.json, formacao_v12.json, formacao_v12_sem_correcoes.json e preparar_formacao_v12.json.
"""
import json
import math
import os
from pathlib import Path

import polars as pl

from marketdata.services.formation_panel import load_candidates
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
F112 = ROOT / "data/audits/formacao_v11_2_20261005"
CANDIDATES = O / "candidatos/candidatos_v12.csv"
SERIES = O / "candidatos/series_b3_formacao_v12.parquet"
YAHOO = ROOT / "data/research/precos_yahoo_v12_20261017"
PANEL_V12 = ROOT / "data/exports/v12_20261017/painel_fundamentos.parquet"
FACTORS = ROOT / "data/research/nefin_20261016/nefin_factors.csv"
CAPITALIZATION = ROOT / "data/research/ff3_capitalizacao_20261016/capitalizacao_documental_contemporanea.parquet"
SIGNALS = {"beta_min_months": 24, "beta_max_months": 60}
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
CUTOFF = "2026-10-01"
BDI_V2 = ["02", "05", "06", "07", "08", "58"]
RENAME_JUMP = 0.105
KEY = ["company_id", "formation_date"]
CORRECTIONS = ROOT / "data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet"
D1_DROPPED_CORRECTIONS = {("BR_CVM_023264", "2014-03-31"): "D1: ABEV3 da Ambev S.A. desde 11/11/2013 (janelas_ticker_v12.csv); sem histórico de liquidez de um ano"
                                                           " na formação de 31/03/2014, a companhia fica sem instrumento e a janela deixa de existir"}


def volumes():
    base = pl.read_parquet(F112 / "volumes_liquidez_v11_2.parquet")
    c = pl.read_csv(CANDIDATES, infer_schema_length=0)
    lin = c.select("company_id", "ticker", "provider_symbol", "predecessor_ticker").unique()
    if lin["provider_symbol"].is_duplicated().any():
        raise ValueError("símbolo com mais de uma linhagem")
    lin = lin.filter(~pl.col("provider_symbol").is_in(base["provider_symbol"].unique().implode()))
    tickers = sorted(set(lin["ticker"]) | {t for p in lin["predecessor_ticker"].drop_nulls() for t in p.split(">")})
    q = (pl.scan_parquet(VISTA / "*.parquet")
         .filter(pl.col("ticker").is_in(tickers) & (pl.col("market_type_code") == "010") & pl.col("bdi_code").cast(pl.String).is_in(BDI_V2)
                 & (pl.col("date") <= CUTOFF))
         .select("ticker", pl.col("date").str.to_date(), pl.col("bdi_code").cast(pl.String), "source_line", "quantity",
                 pl.col("volume").cast(pl.Float64).alias("financial_volume"), pl.col("trades_count").alias("trades"), "close_per_unit")
         .collect().sort("ticker", "date", "source_line").unique(["ticker", "date"], keep="first", maintain_order=True))
    by_ticker = {k[0]: v for k, v in q.partition_by("ticker", as_dict=True).items()}
    parts, junctions = [], []
    for r in lin.sort("provider_symbol").iter_rows(named=True):
        chain = (r["predecessor_ticker"].split(">") if r["predecessor_ticker"] else []) + [r["ticker"]]
        later, previous = None, None
        for source in reversed(chain):
            bars = by_ticker.get(source)
            if bars is None:
                continue
            if later is not None:
                bars = bars.filter(pl.col("date") < later)
            if bars.height:
                if previous is not None:
                    junctions.append(dict(provider_symbol=r["provider_symbol"], de=source, para=previous["ticker"][0], ultimo=str(bars["date"].max()),
                                          primeiro=str(previous["date"].min()),
                                          ln_fechamento=math.log(previous.sort("date")["close_per_unit"][0] / bars.sort("date")["close_per_unit"][-1])))
                later, previous = bars["date"].min(), bars
                parts.append(bars.with_columns(pl.lit(r["provider_symbol"]).alias("provider_symbol"), pl.col("ticker").alias("source_ticker")))
    new = pl.concat(parts).select(base.columns).cast(base.schema).sort("provider_symbol", "date")
    out = pl.concat([base, new])
    if not out.head(base.height).equals(base) or out.select("provider_symbol", "date").is_duplicated().any():
        raise ValueError("volumes v12: prefixo alterado ou pregão repetido")
    if any(abs(j["ln_fechamento"]) > RENAME_JUMP for j in junctions):
        raise ValueError(f"junção de linhagem acima do maior salto de renomeação: {junctions}")
    target = O / "volumes_liquidez_v12.parquet"
    out.write_parquet(target, compression="zstd")
    return target, {"simbolos_novos": lin.height, "simbolos_com_pregoes": new["provider_symbol"].n_unique(),
                    "simbolos_sem_pregao": sorted(set(lin["provider_symbol"]) - set(new["provider_symbol"])),
                    "pregoes_novos": new.height, "pregoes_bdi": new.group_by("bdi_code").len().sort("bdi_code").to_dicts(), "juncoes": junctions}


def corrections():
    base = pl.read_parquet(CORRECTIONS)
    keys = pl.DataFrame([{"company_id": c, "formation_date": d, "motivo": m} for (c, d), m in D1_DROPPED_CORRECTIONS.items()]).with_columns(
        pl.col("formation_date").str.to_date())
    dropped = base.join(keys, on=["company_id", "formation_date"], how="inner")
    if dropped.height != len(D1_DROPPED_CORRECTIONS):
        raise ValueError("correção a retirar pelo D1 ausente")
    out = base.join(keys, on=["company_id", "formation_date"], how="anti")
    pend = O / "pendencias"
    e03 = pl.read_parquet(pend / "e03_omissoes/correcoes_propostas.parquet").select(out.columns).cast(out.schema)
    old = out.join(e03.select(KEY), on=KEY, how="inner")
    numbers = [c for c in out.columns if c != "evidence"]
    if old.height != e03.height or not old.select(numbers).sort(KEY).equals(e03.select(numbers).sort(KEY)):
        raise ValueError("correções do E03 com a fonte primária diferentes das vigentes fora da evidência")
    out = pl.concat([out.join(e03.select(KEY), on=KEY, how="anti"), e03])
    elpl = pl.read_parquet(pend / "eletropaulo_20180630/correcao_proposta.parquet").select(out.columns).cast(out.schema)
    if elpl.height != 1 or out.join(elpl.select(KEY), on=KEY, how="semi").height:
        raise ValueError("correção da Eletropaulo repetida ou ausente")
    out = pl.concat([out, elpl])
    ctax = pl.read_parquet(pend / "ff3_conferencias/correcoes_propostas.parquet").select(out.columns).cast(out.schema)
    replaced = out.join(ctax.select(KEY), on=KEY, how="inner")
    if ctax.height != 1 or replaced.height != 1 or replaced["correction_type"][0] != "suspend":
        raise ValueError("correção da Contax sem a suspensão do E10 a substituir")
    out = pl.concat([out.join(ctax.select(KEY), on=KEY, how="anti"), ctax]).sort(KEY)
    target = O / "correcoes_retorno_v12.parquet"
    out.write_parquet(target, compression="zstd")
    dropped.select("company_id", "formation_date", "entry", "exit", "provider_symbol", "correction_type", "return", "evidence", "motivo").write_csv(
        O / "correcoes_retiradas_d1.csv")
    return target, {"v11_2": base.height, "v12": out.height, "retiradas_d1": dropped.height, "e03_evidencia_trocada": e03.height,
                    "eletropaulo_20180630": elpl.height, "contax_20191231_suspensao_substituida": ctax.height}


def main():
    c = load_candidates(CANDIDATES)
    k, ks = corrections()
    v, vs = volumes()
    cfg = json.loads((F112 / "formacao_v11_2.json").read_text("utf8"))
    resolved = {k: (F112 / p).resolve() for k, p in cfg["inputs"].items()}
    rel = lambda p: Path(os.path.relpath(p, O)).as_posix()
    inputs = {k: rel(p) for k, p in resolved.items()}
    inputs |= {"prices": rel(YAHOO / "precos.parquet"), "sources": rel(YAHOO / "fontes.csv"), "candidates": rel(CANDIDATES),
               "supplementary_prices": rel(SERIES), "liquidity_volumes": v.name,
               "return_corrections": k.name}
    trava = {**cfg, "inputs": inputs, "output": "resultado_trava"}
    (O / "formacao_v12_trava.json").write_text(json.dumps(trava, ensure_ascii=False, indent=2), encoding="utf8")
    finals = []
    if PANEL_V12.exists():
        signals = {**inputs, "panel": rel(PANEL_V12), "market_factors": rel(FACTORS), "market_capitalization": rel(CAPITALIZATION)}
        full = {**cfg, "inputs": signals, "output": "resultado", "market_signals": SIGNALS}
        plain = {**cfg, "inputs": {k: v for k, v in signals.items() if k != "return_corrections"}, "output": "resultado_sem_correcoes",
                 "market_signals": SIGNALS}
        for name, conf in [("formacao_v12.json", full), ("formacao_v12_sem_correcoes.json", plain)]:
            (O / name).write_text(json.dumps(conf, ensure_ascii=False, indent=2), encoding="utf8")
            finals.append(O / name)
    summary = {"candidatos": c.height, "companhias": c["company_id"].n_unique(), "volumes": vs, "correcoes": ks,
               "inputs": {rel(p): compute_file_sha256(p) for p in [CANDIDATES, SERIES, YAHOO / "precos.parquet", YAHOO / "fontes.csv",
                                                                  F112 / "volumes_liquidez_v11_2.parquet", F112 / "formacao_v11_2.json", CORRECTIONS]},
               "code_sha256": compute_file_sha256(Path(__file__)),
               "saidas": {p.name: compute_file_sha256(p) for p in [v, k, O / "correcoes_retiradas_d1.csv", O / "formacao_v12_trava.json"] + finals}}
    (O / "preparar_formacao_v12.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
