"""Controle de depois da rodada da FF3: evento de ações do FRE 17.3 que ficou fora do razão e alcança uma linha da capitalização documental.

O v2_05 procura a data ex pelo salto de preço. O evento aprovado antes do primeiro pregão, ou num dia sem negócio, não tem salto e sai do razão (status "ex_nao_localizado"); o de razão
quebrada é descartado. Isso só importa quando a linha usa uma posição de antes do evento (emitidas ou tesouraria, referência anterior à aprovação) numa data igual ou posterior a ele: a
quantidade pode estar na base antiga (025500, 02/2021: 18.339.103.855 ON, com 41.176.470 depois do grupamento). Não há regra geral que corrija, porque o formulário às vezes já escreve a posição
na base nova (026034). O mesmo evento pode estar no razão por outra fonte (B3 ou curadoria), com outra data: a projeção já o aplica, e ele sai do controle. Cada caso que sobra é lido: ou entra em `eventos_data_ex`, ou fica na lista de lidos, com a causa. Evento que alcança linha e não está em nenhum dos dois é erro.

    python -m marketdata.ff3.eventos_fora_do_razao <pasta dados da camada> <pasta dados da cadeia> <lista de lidos> <saida.csv>
"""
from __future__ import annotations

import sys
from pathlib import Path

import polars as pl

TOL_RAZAO = 0.01
DIAS_ATE_A_DATA_EX = 365  # da aprovação à data ex do mesmo evento no razão
DIAS_ANTES_DA_APROVACAO = 31  # o FRE às vezes traz a data da ratificação, posterior à data ex
CHAVE = ["company_id", "data_aprovacao", "classe"]


def candidatos(eventos: pl.DataFrame, descartados: pl.DataFrame) -> pl.DataFrame:
    """Eventos do FRE sem data ex e os de razão quebrada. A duplicata de evento da B3 não entra: o evento está no razão pela B3."""
    col = [*CHAVE, "label", "razao"]
    return pl.concat([eventos.filter(pl.col("status") == "ex_nao_localizado").select(*col, pl.lit("ex_nao_localizado").alias("situacao")),
                      descartados.filter(pl.col("motivo") == "razao_quebrada").select(*col, pl.lit("razao_quebrada").alias("situacao"))]) \
        .filter(pl.col("razao") > 0).unique()


def fora_do_razao(eventos: pl.DataFrame, descartados: pl.DataFrame) -> pl.DataFrame:
    """Os candidatos com data de aprovação, que é o que diz quais linhas o evento alcança."""
    return candidatos(eventos, descartados).filter(pl.col("data_aprovacao").is_not_null())


def sem_data_de_aprovacao(eventos: pl.DataFrame, descartados: pl.DataFrame) -> int:
    """Quantos candidatos não têm data de aprovação: o controle não os julga, e o total aparece na saída."""
    return candidatos(eventos, descartados).filter(pl.col("data_aprovacao").is_null()).height


def sem_os_do_razao(ev: pl.DataFrame, razao: pl.DataFrame) -> pl.DataFrame:
    """Tira o evento que está no razão por outra fonte: mesma companhia e espécie, razão igual (1%) e data ex perto da aprovação."""
    esp = pl.when(pl.col("classe") == "ON").then(pl.lit("ON")).otherwise(pl.lit("PN")).alias("_esp")
    r = razao.select("company_id", esp, pl.col("data_ex").alias("_dx"), pl.col("razao").alias("_rz"))
    x = ev.with_row_index("_k").with_columns(esp)
    dias = (pl.col("_dx") - pl.col("data_aprovacao")).dt.total_days()
    la = x.join(r, on=["company_id", "_esp"], how="inner").filter((pl.col("razao") / pl.col("_rz")).log().abs() < TOL_RAZAO, dias.is_between(-DIAS_ANTES_DA_APROVACAO, DIAS_ATE_A_DATA_EX))
    return x.join(la.select("_k").unique(), on="_k", how="anti", maintain_order="left").drop("_k", "_esp")


def linhas_alcancadas(ev: pl.DataFrame, cap: pl.DataFrame) -> pl.DataFrame:
    """Linhas da capitalização com posição (emitidas ou tesouraria, maior que zero) de referência anterior à aprovação do evento e data da linha igual ou posterior a ela."""
    partes = []
    for esp in ("ON", "PN"):
        e = ev.filter(pl.col("classe") == "ON" if esp == "ON" else pl.col("classe").str.starts_with("PN"))
        for tipo, q, ref, doc in (("emitidas", f"emitidas_{esp}", f"ref_{esp}", f"doc_{esp}"), ("tesouraria", f"tes_{esp}", f"tes_ref_{esp}", f"tes_doc_{esp}")):
            c = cap.select("company_id", "ano_mes", "finalidade", "d", pl.col(q).cast(pl.Float64).alias("valor_usado"), pl.col(ref).alias("ref"), pl.col(doc).cast(pl.String).alias("doc"),
                           pl.lit(tipo).alias("posicao"), pl.lit(esp).alias("especie"))
            partes.append(e.join(c, on="company_id", how="inner").filter(pl.col("ref") < pl.col("data_aprovacao"), pl.col("data_aprovacao") <= pl.col("d"), pl.col("valor_usado") > 0))
    return pl.concat(partes).with_columns((pl.col("valor_usado") * pl.col("razao")).alias("valor_com_evento")).sort("company_id", "data_aprovacao", "posicao", "especie", "d", "finalidade")


def nao_lidas(linhas: pl.DataFrame, lidos: pl.DataFrame) -> pl.DataFrame:
    """Tira os eventos lidos: mesma companhia, data de aprovação e razão (1%). A lista traz só o que foi lido e não entrou em `eventos_data_ex`."""
    li = lidos.select("company_id", pl.col("data_aprovacao_fre").str.to_date().alias("data_aprovacao"), pl.col("razao").cast(pl.Float64).alias("_rz"))
    x = linhas.with_row_index("_k")
    vistas = x.join(li, on=["company_id", "data_aprovacao"], how="inner").filter((pl.col("razao") / pl.col("_rz")).log().abs() < TOL_RAZAO)
    return x.join(vistas.select("_k").unique(), on="_k", how="anti", maintain_order="left").drop("_k")


def main(argv: list[str]) -> int:
    camada, cadeia, lidos, saida = (Path(a) for a in argv)
    eventos, descartados = pl.read_parquet(camada / "eventos.parquet"), pl.read_parquet(camada / "eventos_fre_descartados.parquet")
    ev = fora_do_razao(eventos, descartados)
    todos = ev.height
    ev = sem_os_do_razao(ev, pl.read_parquet(cadeia / "eventos_ledger.parquet"))
    linhas = linhas_alcancadas(ev, pl.read_parquet(cadeia / "capitalizacao_documental.parquet"))
    falta = nao_lidas(linhas, pl.read_csv(lidos, infer_schema_length=0))
    falta.write_csv(saida)
    print(f"eventos fora do razão: {ev.height} (outros {todos - ev.height} estão nele por outra fonte); alcançam {linhas.height} linhas de {linhas['company_id'].n_unique()} companhias; sem leitura: {falta.height} linhas de {falta['company_id'].n_unique()}")
    print(f"eventos sem data de aprovação, não julgados: {sem_data_de_aprovacao(eventos, descartados)}")
    return 1 if falta.height else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
