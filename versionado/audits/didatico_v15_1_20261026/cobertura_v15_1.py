"""Cobertura da base v15.1 (resposta à auditoria independente da v15, item da descrição da cobertura): por data de formação e por
companhia, com as três medidas de histórico separadas (o procedimento da v14.1 e da v15, historico_v15.py).

Executar da raiz, depois da base v15.1: python data/audits/didatico_v15_1_20261026/cobertura_v15_1.py
Medidas, que não se confundem:
- tempo de listagem na formação (dias_de_listagem = formation_date - occurrence_start, o início do papel escolhido): conhecido na
  formação; é o que a liquidez exige (um ano na regra principal; 182 dias no nível flexível);
- histórico disponível antes da previsão (prior_eligible_formations): formações anteriores da companhia que passaram nos filtros de
  informação; conhecido na formação; nenhuma regra da principal o exige desde a v14 (a maturação de 4 era da v13);
- observações finais da companhia (linhas na amostra principal inteira): só se conhece no fim da amostra (ex post); descreve o painel e
  não seleciona.
Por data de formação: linhas e companhias da base, com a cobertura de 2011 em destaque (a série não é ampla desde 2011).
Saídas: cobertura_por_formacao_v15_1.csv, historico_por_companhia_v15_1.csv e cobertura_v15_1.json.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
B = ROOT / "data/exports/mestrado_didatico_v15_1_20261026/base_principal.parquet"
P = ROOT / "data/exports/mestrado_didatico_v15_20261025/base_principal.parquet"
STATE = ROOT / "data/exports/mestrado_didatico_v15_1_20261026/estado_empresa_data.parquet"


def main():
    b = pl.read_parquet(B).with_columns(pl.col("formation_date").cast(pl.Date))
    b = b.with_columns((pl.col("formation_date") - pl.col("occurrence_start").str.to_date()).dt.total_days().alias("dias_de_listagem"))
    dates = pl.read_parquet(STATE, columns=["formation_date"]).with_columns(pl.col("formation_date").cast(pl.Date)).unique()
    by_date = dates.join(b.group_by("formation_date").agg(pl.len().alias("linhas"), pl.col("company_id").n_unique().alias("companhias")),
                         on="formation_date", how="left").fill_null(0).sort("formation_date")
    by_date.with_columns(pl.col("formation_date").cast(pl.String)).write_csv(O / "cobertura_por_formacao_v15_1.csv")
    firms = b.group_by("company_id").agg(
        pl.col("name").first(), pl.len().alias("observacoes_finais"), pl.col("formation_date").min().alias("primeira_formacao"),
        pl.col("formation_date").max().alias("ultima_formacao"), pl.col("dias_de_listagem").min().alias("menor_tempo_de_listagem_dias"),
        pl.col("prior_eligible_formations").min().alias("historico_na_primeira_linha"),
        (pl.col("prior_eligible_formations") < 4).sum().alias("linhas_com_menos_de_4_formacoes_anteriores")).sort("company_id")
    firms.write_csv(O / "historico_por_companhia_v15_1.csv")
    y2011 = by_date.filter(pl.col("formation_date").dt.year() == 2011)
    first_wide = by_date.filter(pl.col("companhias") >= 100)
    prev = pl.read_parquet(P, columns=["company_id"])
    summary = {
        "linhas": b.height, "companhias": b["company_id"].n_unique(),
        "datas_de_formacao": {"no_calendario": dates.height, "com_linhas": by_date.filter(pl.col("linhas") > 0).height,
                              "primeira": str(by_date["formation_date"].min()), "ultima": str(by_date["formation_date"].max())},
        "cobertura_2011": {str(r["formation_date"]): {"linhas": r["linhas"], "companhias": r["companhias"]} for r in y2011.iter_rows(named=True)},
        "linhas_2011": int(y2011["linhas"].sum()),
        "primeira_data_com_100_companhias": str(first_wide["formation_date"].min()) if first_wide.height else None,
        "companhias_por_observacoes_finais": {"<8": firms.filter(pl.col("observacoes_finais") < 8).height,
                                              "8-19": firms.filter((pl.col("observacoes_finais") >= 8) & (pl.col("observacoes_finais") < 20)).height,
                                              ">=20": firms.filter(pl.col("observacoes_finais") >= 20).height,
                                              "<20": firms.filter(pl.col("observacoes_finais") < 20).height},
        "linhas_de_companhias_com_menos_de_8_observacoes": int(firms.filter(pl.col("observacoes_finais") < 8)["observacoes_finais"].sum()),
        "por_linha": b.select((pl.col("dias_de_listagem") < 365).sum().alias("listagem_menor_que_365_dias"),
                              (pl.col("prior_eligible_formations") < 4).sum().alias("menos_de_4_formacoes_anteriores"),
                              (pl.col("prior_eligible_formations") < 8).sum().alias("menos_de_8_formacoes_anteriores")).to_dicts()[0],
        "companhias_novas_em_relacao_a_v15": sorted(set(b["company_id"]) - set(prev["company_id"])),
        "companhias_da_v15_que_saem": sorted(set(prev["company_id"]) - set(b["company_id"])),
        "nota": ("tempo de listagem, histórico disponível antes da previsão e observações finais são medidas diferentes: uma companhia pode ter "
                 "muitos anos de listagem e poucas linhas finais (prejuízo, liquidez, documentos), e o inverso"),
    }
    (O / "cobertura_v15_1.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
