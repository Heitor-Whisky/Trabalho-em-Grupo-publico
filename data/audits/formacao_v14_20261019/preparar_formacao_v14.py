"""Insumos e configuração da formação v14 (19/10/2026): a formação v13 sobre o painel v14, com as correções e escolhas da avaliação dos gaps.

Executar da raiz, depois do release-panel v14: python data/audits/formacao_v14_20261019/preparar_formacao_v14.py [3|10]
Origem: data/audits/avaliacao_gaps_v13_20261019/RELATORIO_GAPS_V13.md. Muda em relação à v13:
Correções necessárias (insumos derivados; os da v12.1 não são editados):
- candidatos_v14.csv:
  - JSL (BR_CVM_022020), JSLG3 de 2011-01-03 a 2020-09-17: o Yahoo só tem barras de JSLG3.SA desde 2020-09-10 (cobertura zero em 2012-2020,
    32 linhas limpas perdidas). O intervalo passa à série de retorno total da B3 (JSLG3.B3, data/research/serie_b3_20261002), como os
    demais papéis sem série no provedor. Identidade conferida: mesmo código CVM, CNPJ 52.548.435/0001-79 e ISIN BRJSLGACNOR2 (a Simpar
    é outra companhia, CVM 025003, SIMH3 desde 2020-09-18). O intervalo de 2020-11-11 em diante continua no Yahoo;
  - censura à esquerda de 2011: candidatos cujo primeiro pregão é até 2011-01-10 e que negociam na COTAHIST de 2010 passam a censurados
    (o critério era primeiro pregão <= 2011-01-03; papéis que negociaram só em 04 ou 05/01/2011 ficavam com histórico incompleto);
  - fim de cobertura: candidatos fechados entre 2025-11-01 e 2025-12-30 que negociam na COTAHIST de 2026 voltam a abertos, só no último
    intervalo do papel e quando ele tem mais de um dia (o corte da lista em 2025-12-30 com 5 dias de tolerância fechava papéis ilíquidos
    que continuaram listados; os intervalos de um dia são de renomeações, como AXIA5);
- series_b3_formacao_v14.parquet: as séries da v12.1 mais JSLG3.B3;
- volumes_liquidez_v14.parquet: os da v12.1 mais os pregões de JSLG3 até 2020-09-17 com o símbolo JSLG3.B3 (mesma COTAHIST).
Escolhas metodológicas (decisões do pesquisador de 19/10/2026):
- liquidez em dois níveis: a regra principal da v13 continua (presença de 0,95 e um ano de histórico); só quando nenhum papel da
  companhia passa nela, vale o nível flexível (instrument_policy.fallback_minimum_presence = 0,90 e fallback_minimum_history_days = 182:
  6 meses de listagem bastam, com a presença medida na janela que o papel tem). Coluna selection_tier (main ou fallback).
  A leitura sem níveis (minimum_presence 0,90 para todos) foi testada e descartada: trocava o papel de 134 linhas já selecionadas
  (34 companhias, PN -> ON menos negociada), tirava o retorno observado de 17 e deixava 5 correções auditadas sem efeito;
  ver selecao_sem_niveis_v14.csv.
Painel: data/exports/v14_20261019/painel_fundamentos.parquet. Com o argumento limiar (3 ou 10), a variante da v13 com as mesmas mudanças.
Saídas: formacao_v14.json (ou variantes/limiar_<n>pp/formacao.json), insumos e preparar_formacao_v14.json.
"""
import glob
import json
import os
import sys
from pathlib import Path

import polars as pl

from marketdata.services.formation_panel import load_candidates
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
F13 = ROOT / "data/audits/formacao_v13_20261018"
F121 = ROOT / "data/audits/formacao_v12_1_20261017"
PANEL = ROOT / "data/exports/v14_20261019/painel_fundamentos.parquet"
B3 = ROOT / "data/research/serie_b3_20261002/series_b3.parquet"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
JSL, JSL_TICKER, JSL_TO = "BR_CVM_022020", "JSLG3", "2020-09-17"
POLICY = {"fallback_minimum_presence": 0.90, "fallback_minimum_history_days": 182}


def traded(year):
    files = [f for f in glob.glob(str(VISTA / "*.parquet")) if year in Path(f).name]
    return set(pl.scan_parquet(files).filter(pl.col("quantity") > 0).select("ticker").unique().collect()["ticker"].to_list()) if files else set()


def candidates():
    c = pl.read_csv(F121 / "candidatos_v12_1.csv", infer_schema_length=0)
    jsl = (pl.col("company_id") == JSL) & (pl.col("ticker") == JSL_TICKER) & (pl.col("valid_to") == JSL_TO)
    if c.filter(jsl).height != 1 or c.filter(jsl)["provider_symbol"][0] != "JSLG3.SA":
        raise ValueError("candidato JSLG3 2011-2020 diferente do esperado")
    t2010, t2026 = traded("2010"), traded("2026")
    censor = (pl.col("left_censored") == "false") & (pl.col("valid_from") <= "2011-01-10") & pl.col("ticker").is_in(sorted(t2010))
    last = pl.col("valid_from") == pl.col("valid_from").max().over("company_id", "ticker")  # only the last interval of the ticker reopens
    reopen = (pl.col("valid_to").is_between(pl.lit("2025-11-01"), pl.lit("2025-12-30")) & pl.col("ticker").is_in(sorted(t2026)) & last
              & (pl.col("valid_from") < pl.col("valid_to")))
    out = c.with_columns(
        pl.when(jsl).then(pl.lit("JSLG3.B3")).otherwise(pl.col("provider_symbol")).alias("provider_symbol"),
        pl.when(jsl).then(pl.lit("b3_cotahist_total_return")).otherwise(pl.col("price_source")).alias("price_source"),
        pl.when(censor).then(pl.lit("true")).otherwise(pl.col("left_censored")).alias("left_censored"),
        pl.when(reopen).then(pl.lit(None, pl.String)).otherwise(pl.col("valid_to")).alias("valid_to"))
    log = {"jsl": 1, "censura_2011": c.filter(censor).select("company_id", "ticker").to_dicts(), "reabertos_2026": c.filter(reopen).select("company_id", "ticker", "valid_to").to_dicts()}
    target = O / "candidatos_v14.csv"
    out.write_csv(target)
    load_candidates(target)
    return target, log


def series():
    old = pl.read_parquet(F121 / "series_b3_formacao_v12_1.parquet")
    if "JSLG3.B3" in set(old["provider_symbol"].to_list()):
        raise ValueError("JSLG3.B3 já está nas séries da formação")
    add = pl.scan_parquet(B3).filter(pl.col("provider_symbol") == "JSLG3.B3").collect().select(old.columns).cast(old.schema)
    if add.height == 0 or add["isin"].unique().to_list() != ["BRJSLGACNOR2"]:
        raise ValueError("série JSLG3.B3 ausente ou com outro ISIN")
    out = pl.concat([old, add])
    target = O / "series_b3_formacao_v14.parquet"
    out.write_parquet(target, compression="zstd")
    return target, {"barras_jslg3_b3": add.height, "de": str(add["date"].min()), "ate": str(add["date"].max())}


def volumes():
    v = pl.read_parquet(F121 / "volumes_liquidez_v12_1.parquet")
    add = v.filter((pl.col("provider_symbol") == "JSLG3.SA") & (pl.col("date") <= pl.lit(JSL_TO).str.to_date())).with_columns(pl.lit("JSLG3.B3").alias("provider_symbol"))
    if "JSLG3.B3" in set(v["provider_symbol"].to_list()) or add.height == 0:
        raise ValueError("volumes de JSLG3.B3 já existem ou não há pregões a copiar")
    out = pl.concat([v, add])
    target = O / "volumes_liquidez_v14.parquet"
    out.write_parquet(target, compression="zstd")
    return target, {"pregoes_jslg3_b3": add.height}


def main():
    pp = int(sys.argv[1]) if len(sys.argv) > 1 else None
    source = F13 / "formacao_v13.json" if pp is None else F13 / "variantes" / f"limiar_{pp}pp" / "formacao.json"
    target = O if pp is None else O / "variantes" / f"limiar_{pp}pp"
    target.mkdir(parents=True, exist_ok=True)
    name = "formacao_v14.json" if pp is None else "formacao.json"
    built = {"candidates": candidates(), "supplementary_prices": series(), "liquidity_volumes": volumes()} if pp is None else {
        k: (O / f, None) for k, f in [("candidates", "candidatos_v14.csv"), ("supplementary_prices", "series_b3_formacao_v14.parquet"),
                                      ("liquidity_volumes", "volumes_liquidez_v14.parquet")]}
    cfg = json.loads(source.read_text("utf8"))
    rel = lambda p: Path(os.path.relpath(p, target)).as_posix()
    resolve = lambda v: rel((source.parent / v).resolve())
    inputs = {k: ([resolve(x) for x in v] if isinstance(v, list) else resolve(v)) for k, v in cfg["inputs"].items()}
    inputs |= {"panel": rel(PANEL)} | {k: rel(p) for k, (p, _) in built.items()}
    out = {**cfg, "inputs": inputs, "output": "resultado", "instrument_policy": {**cfg["instrument_policy"], **POLICY}}
    (target / name).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    summary = {"politica": POLICY, "correcoes": {k: s for k, (_, s) in built.items() if s is not None},
               "insumos": {rel(p): compute_file_sha256(p) for p, _ in built.values()} | {rel(PANEL): compute_file_sha256(PANEL)},
               "base": {rel(source): compute_file_sha256(source)}, "code_sha256": compute_file_sha256(Path(__file__)),
               "saida": compute_file_sha256(target / name)}
    (target / "preparar_formacao_v14.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "insumos"}, ensure_ascii=False, indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
