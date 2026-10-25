"""Histórico e composição da amostra da base v15: três medidas diferentes, por linha e por companhia.

Executar da raiz, depois da base v15: python data/audits/didatico_v15_20261025/historico_v15.py
O procedimento da v14.1 (data/audits/didatico_v14_1_20261019/historico_v14_1.py). Medidas (a auditoria da v14 pediu que não fossem
confundidas):
- tempo de listagem na formação (dias_de_listagem = formation_date - occurrence_start, o início efetivo do papel escolhido): conhecido
  na formação; é o que a liquidez exige (um ano na regra principal; 182 dias no nível flexível);
- histórico disponível na formação (prior_eligible_formations): formações anteriores da companhia que passaram nos filtros de
  informação da formação (inclusive as da antecessora documentada); conhecido na formação; é o que a regra de maturação da v13 exigia (4);
- observações finais da companhia (company_rows_main): linhas da companhia na amostra principal inteira; só se conhece no fim da
  amostra (ex post); serve para descrever o painel, não para selecionar.
Companhias novas = presentes na v15 e ausentes da v13 (as da flexibilização da v14) e, à parte, presentes na v15 e ausentes da v14.1
(na v15 linhas podem entrar e sair). Sem o cenário dos critérios anteriores, retirado na v15.
Saídas: historico_por_companhia_v15.csv, historico_resumo_v15.json.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
B = ROOT / "data/exports/mestrado_didatico_v15_20261025/base_principal.parquet"
A = ROOT / "data/exports/mestrado_didatico_v13_20261018/base_principal.parquet"
P = ROOT / "data/exports/mestrado_didatico_v14_1_20261019/base_principal.parquet"


def bins(s, edges, labels):
    return s.cut(edges, labels=labels, left_closed=True)


def main():
    b = pl.read_parquet(B).with_columns(pl.col("formation_date").cast(pl.Date))
    b = b.with_columns((pl.col("formation_date") - pl.col("occurrence_start").str.to_date()).dt.total_days().alias("dias_de_listagem"))
    old = set(pl.read_parquet(A, columns=["company_id"])["company_id"])
    prev = set(pl.read_parquet(P, columns=["company_id"])["company_id"])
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
                   pl.col("company_id").is_in(list(prev)).not_().alias("nova_em_relacao_a_v14_1")).sort("company_id")
    firms.write_csv(O / "historico_por_companhia_v15.csv")
    new = firms.filter(pl.col("nova_em_relacao_a_v13"))
    new15 = firms.filter(pl.col("nova_em_relacao_a_v14_1"))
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
                             "linhas": int(new["observacoes_finais"].sum())},
        "companhias_novas_em_relacao_a_v14_1": {"total": new15.height, "companhias": new15["company_id"].to_list(),
                                                "linhas": int(new15["observacoes_finais"].sum())},
        "companhias_da_v14_1_que_saem": sorted(prev - set(firms["company_id"])),
        "cruzamento": "uma companhia pode ter muitos anos de listagem e poucas linhas finais (prejuízo, liquidez, documentos), e o inverso",
    }
    (O / "historico_resumo_v15.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
