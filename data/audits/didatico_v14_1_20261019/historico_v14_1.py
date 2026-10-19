"""Histórico e composição da amostra da base v14.1: três medidas diferentes, por linha e por companhia.

Executar da raiz, depois da base v14.1: python data/audits/didatico_v14_1_20261019/historico_v14_1.py
Medidas (a auditoria da v14 pediu que não fossem confundidas):
- tempo de listagem na formação (dias_de_listagem = formation_date - occurrence_start, o início efetivo do papel escolhido): conhecido
  na formação; é o que a liquidez exige (um ano na regra principal; 182 dias no nível flexível);
- histórico disponível na formação (prior_eligible_formations): formações anteriores da companhia que passaram nos filtros de
  informação da formação (inclusive as da antecessora documentada); conhecido na formação; é o que a regra de maturação da v13 exigia (4);
- observações finais da companhia (company_rows_main): linhas da companhia na amostra principal inteira; só se conhece no fim da
  amostra (ex post); serve para descrever o painel, não para selecionar.
Companhias novas = presentes na v14.1 e ausentes da v13. Saídas: historico_por_companhia_v14_1.csv, historico_resumo_v14_1.json.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
B = ROOT / "data/exports/mestrado_didatico_v14_1_20261019/base_principal.parquet"
A = ROOT / "data/exports/mestrado_didatico_v13_20261018/base_principal.parquet"
J = ROOT / "data/exports/mestrado_didatico_v14_1_criterios_anteriores_20261019/base_principal.parquet"


def bins(s, edges, labels):
    return s.cut(edges, labels=labels, left_closed=True)


def main():
    b = pl.read_parquet(B).with_columns(pl.col("formation_date").cast(pl.Date))
    b = b.with_columns((pl.col("formation_date") - pl.col("occurrence_start").str.to_date()).dt.total_days().alias("dias_de_listagem"))
    old = set(pl.read_parquet(A, columns=["company_id"])["company_id"])
    joint = set(pl.read_parquet(J, columns=["company_id"])["company_id"]) if J.exists() else set()
    firms = b.group_by("company_id").agg(
        pl.col("name").first(), pl.len().alias("observacoes_finais"), pl.col("formation_date").min().alias("primeira_formacao"),
        pl.col("formation_date").max().alias("ultima_formacao"),
        pl.col("dias_de_listagem").min().alias("menor_tempo_de_listagem_dias"),
        pl.col("prior_eligible_formations").min().alias("historico_na_primeira_linha"),
        (pl.col("prior_eligible_formations") < 4).sum().alias("linhas_com_menos_de_4_formacoes_anteriores"),
        pl.col("liquidez_flexivel").sum().alias("linhas_liquidez_flexivel"),
        pl.col("historico_menor_que_um_ano").sum().alias("linhas_listagem_menor_que_um_ano"),
        pl.col("ativo_anterior_individual").sum().alias("linhas_ativo_anterior_individual"),
    ).with_columns(pl.col("company_id").is_in(list(old)).not_().alias("nova_em_relacao_a_v13"),
                   pl.col("company_id").is_in(list(joint)).alias("no_cenario_criterios_anteriores")).sort("company_id")
    firms.write_csv(O / "historico_por_companhia_v14_1.csv")
    new = firms.filter(pl.col("nova_em_relacao_a_v13"))
    dist = lambda f: dict(bins(f["observacoes_finais"].cast(pl.Float64), [8, 16, 20], ["<8", "8-15", "16-19", ">=20"]).value_counts().sort("observacoes_finais").iter_rows())
    rows = b.select(
        (pl.col("dias_de_listagem") < 365).sum().alias("linhas_listagem_menor_que_365_dias"),
        (pl.col("prior_eligible_formations") < 4).sum().alias("linhas_com_menos_de_4_formacoes_anteriores"),
        (pl.col("prior_eligible_formations") < 8).sum().alias("linhas_com_menos_de_8_formacoes_anteriores"),
        (pl.col("company_rows_main") < 8).sum().alias("linhas_de_companhias_com_menos_de_8_observacoes"),
    ).to_dicts()[0]
    summary = {
        "linhas": b.height, "companhias": b["company_id"].n_unique(), "por_linha": rows,
        "companhias_por_observacoes_finais": dist(firms),
        "companhias_novas": {"total": new.height, "por_observacoes_finais": dist(new),
                             "com_menos_de_8_observacoes": new.filter(pl.col("observacoes_finais") < 8).height,
                             "no_cenario_criterios_anteriores": new.filter(pl.col("no_cenario_criterios_anteriores")).height,
                             "linhas": int(new["observacoes_finais"].sum())},
        "cruzamento": "uma companhia pode ter muitos anos de listagem e poucas linhas finais (prejuízo, liquidez, documentos), e o inverso",
    }
    (O / "historico_resumo_v14_1.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
