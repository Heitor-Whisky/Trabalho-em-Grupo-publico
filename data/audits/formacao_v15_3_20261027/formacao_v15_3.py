"""Formação v15.3: o painel da formação v15.1 (data/audits/formacao_v15_1_20261026/resultado/painel_formacao.parquet) com o valor de
mercado lido da capitalização v15.3 (data/research/ff3_capitalizacao_v15_3_20261027), pela mesma função da formação
(marketdata.services.market_signals.market_value). Nada mais muda.

Executar da raiz, depois do corrigir.py da capitalização v15.3: python data/audits/formacao_v15_3_20261027/formacao_v15_3.py
Por que não refazer a formação inteira: a capitalização só entra na formação pelo valor de mercado do mês da formação. formation_panel.py
lê dela company_id, ano_mes, d, finalidade e me_documental, e add_market_signals só a passa a market_value; a seleção do papel, os
retornos, o momento, os betas e os retornos ajustados por fatores não a leem. Refazer tudo exigiria de novo os preços, as séries da B3 e
os volumes para chegar aos mesmos valores.
Travas (SystemExit): o painel v15.1 é o que a base v15.2 usou (sha256 do manifesto da base v15.2); as duas capitalizações têm o sha256 dos
seus manifestos; o valor de mercado recalculado com a capitalização v15 reproduz exatamente o do painel v15.1; com a v15.3, só market_value
muda, só nas linhas cujo mês está em correcoes_capitalizacao_v15_3.csv, e cada uma pelo fator do CSV (q e valor divididos por 10^k);
market_value_date e as outras colunas ficam iguais, na mesma ordem de linhas.
Saídas, em resultado/: painel_formacao.parquet e manifest.json (origens, sha256, linhas alteradas). Os retornos
(retornos_formacao.parquet), as demonstrações anteriores e o resto da formação ficam os da v15.1: a configuração da base v15.3 aponta para
eles. Se a saída já existe com o mesmo conteúdo, nada é gravado; com conteúdo diferente, o script recusa.
"""
import json
import math
from pathlib import Path

import polars as pl

from marketdata.services.market_signals import market_value
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
PANEL = ROOT / "data/audits/formacao_v15_1_20261026/resultado/painel_formacao.parquet"
PANEL_SHA256 = "563f724bfbd32dd3634a28f01d541e9eb6f9b431d56703afaae9e75efb478102"  # inputs do manifesto da base v15.2
CAP_V15 = ROOT / "data/research/ff3_capitalizacao_v15_20261024/capitalizacao_documental_contemporanea.parquet"
CAP = ROOT / "data/research/ff3_capitalizacao_v15_3_20261027"
OUT = O / "resultado"
KEY = ["company_id", "formation_date"]
CAP_COLUMNS = ["company_id", "ano_mes", "d", "finalidade", "me_documental"]  # as colunas que formation_panel.py lê


def capitalization(path, expected):
    if compute_file_sha256(path) != expected:
        raise SystemExit(f"capitalização diferente da registrada no manifesto: {path}")
    return pl.read_parquet(path, columns=CAP_COLUMNS)


def build():
    if compute_file_sha256(PANEL) != PANEL_SHA256:
        raise SystemExit("painel da formação v15.1 diferente do usado pela base v15.2 (sha256)")
    panel = pl.read_parquet(PANEL)
    v15_manifest = json.loads((CAP_V15.parent / "manifest.json").read_text("utf8"))
    v153_manifest = json.loads((CAP / "manifest.json").read_text("utf8"))
    old = market_value(panel, capitalization(CAP_V15, v15_manifest["saida_sha256"][CAP_V15.name]))
    new = market_value(panel, capitalization(CAP / "capitalizacao_documental_contemporanea.parquet",
                                             v153_manifest["saida_sha256"]["capitalizacao_documental_contemporanea.parquet"]))
    if not old.equals(panel.select(KEY + ["market_value", "market_value_date"])):
        raise SystemExit("o valor de mercado recalculado com a capitalização v15 não reproduz o do painel v15.1")
    if not new.select(KEY + ["market_value_date"]).equals(old.select(KEY + ["market_value_date"])):
        raise SystemExit("market_value_date mudou")
    out = panel.with_columns(new["market_value"])
    if out.schema != panel.schema or not out.select(KEY).equals(panel.select(KEY)):
        raise SystemExit("esquema ou ordem das linhas alterados")
    if not out.drop("market_value").equals(panel.drop("market_value")):
        raise SystemExit("coluna diferente de market_value alterada")
    log = pl.read_csv(CAP / "correcoes_capitalizacao_v15_3.csv", infer_schema_length=0).select(
        "company_id", "ano_mes", pl.col("fator").str.strip_prefix("10^").cast(pl.Int64).alias("k")).unique()
    diff = (old.rename({"market_value": "market_value_antes"}).with_columns(new["market_value"].alias("market_value_depois"))
            .filter(pl.col("market_value_antes").ne_missing(pl.col("market_value_depois")))
            .with_columns(pl.col("formation_date").dt.strftime("%Y-%m").alias("ano_mes")).join(log, on=["company_id", "ano_mes"], how="left"))
    if diff["k"].null_count():
        raise SystemExit(f"valor de mercado alterado fora dos meses do CSV: {diff.filter(pl.col('k').is_null()).select(KEY).rows()}")
    bad = diff.filter(((pl.col("market_value_depois") * pl.lit(10.0).pow(pl.col("k")) / pl.col("market_value_antes")) - 1).abs() > 1e-12)
    if bad.height:
        raise SystemExit(f"valor de mercado alterado por fator diferente do CSV: {bad.select(KEY).rows()}")
    return panel, out, diff.drop("ano_mes").with_columns(pl.col("formation_date").cast(pl.String), pl.col("market_value_date").cast(pl.String))


def main():
    panel, out, diff = build()
    target = OUT / "painel_formacao.parquet"
    if target.exists():
        if not pl.read_parquet(target).equals(out):
            raise SystemExit("resultado/painel_formacao.parquet existe com conteúdo diferente do recalculado: recusado, nada gravado")
        print(json.dumps({"saida": "existente e idêntica ao recalculado; nada gravado", "linhas_alteradas": diff.height}, ensure_ascii=False))
        return
    origins = {p.relative_to(ROOT).as_posix(): compute_file_sha256(p)
               for p in [PANEL, CAP_V15, CAP / "capitalizacao_documental_contemporanea.parquet", CAP / "correcoes_capitalizacao_v15_3.csv"]}
    OUT.mkdir(exist_ok=True)
    out.write_parquet(target, compression="zstd")
    manifest = {"origem": origins,
                "linhas": out.height, "linhas_alteradas": diff.height, "companhias_alteradas": diff["company_id"].n_unique(),
                "alteradas": [{k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in r.items()} for r in diff.sort(KEY).to_dicts()],
                "mantidos_da_v15_1": ["retornos_formacao.parquet", "demonstracoes_anteriores.parquet", "calendario.parquet", "candidatos_liquidez.parquet",
                                      "variantes de limiar (limiar_3pp, limiar_10pp)"],
                "code_sha256": compute_file_sha256(Path(__file__)), "saida_sha256": {target.name: compute_file_sha256(target)},
                "nota": "conteúdo reproduzível; os bytes do parquet mudam a cada gravação (a conferência de uma nova execução é pelo conteúdo)"}
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "alteradas"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
