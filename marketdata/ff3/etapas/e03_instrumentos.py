"""e03: identificação histórica dos INSTRUMENTOS (empresa, ISIN, classe, vigência) em vez de apenas o ticker.

Defeito confirmado (v2.2): a cadeia de retorno era por ticker. Um código reutilizado (CTAX3: Contax→LIQO3→ATMP3→CTAX3; NATU3→NTCO3→NATU3; JSLG3 antiga→SIMH3 e JSLG3 nova) tinha a
série emendada por nome, com retornos calculados contra preços de empresas/épocas diferentes, e intervalos de anos viravam "sem negociação" com retorno zero ou salto composto.
Método:
  1. cada (ticker, ISIN do dia na COTAHIST) em sequência contígua é um SEGMENTO; ISIN ou ticker que mudam abrem novo segmento;
  2. a tabela curada fontes/reorganizacoes/instrumentos_curados.csv (com documento e sha256) parte um segmento (mesmo ticker e mesmo ISIN) em vidas diferentes e atribui empresa
     e classe a cada vida (ex.: NATU3 antes de 12/2019 = Natura Cosméticos; NATU3 depois de 07/2025 = Natura &Co Holding renomeada);
  3. instrumento_id = ISIN:ticker:n (n = ordem do segmento);
  4. hiatos de negociação > 120 dias dentro de um instrumento são VERIFICADOS (outro instrumento da mesma empresa começando/terminando perto, reorganização documentada, cancelamento de
     registro) e classificados; só o que não tem indício de reorganização é tratado como ilíquido, e mesmo assim o retorno no hiato não é zerado por esta etapa (ver e06).
Saídas (dados/): instrumentos, instrumento_dia (ticker, data -> instrumento), hiatos_instrumento, precos_classe (último fechamento por empresa, classe e data de determinação)
"""
import glob
import io
from datetime import date

import polars as pl

from comum import COTAHIST, FONTES, Etapa

CLASSES = ["ON", "PN", "PNA", "PNB", "PNC", "PND"]
HIATO = 120


def main():
    with Etapa(__file__) as E:
        base = E.ler_dado("base_mestre_diaria", columns=["ticker", "data", "company_id", "entidade_acoes", "classe", "isin", "fechamento", "preco_usado_no_retorno"]).filter(pl.col("preco_usado_no_retorno")).drop("preco_usado_no_retorno")  # v2.5: base mestre (inclui negociações fora da base da v2)
        tickers = base["ticker"].unique().to_list()
        raw = []
        for f in sorted(glob.glob(str(COTAHIST / "COTAHIST_VISTA_*.parquet"))):
            d = E.ler(f, columns=["date", "ticker", "isin"]).filter(pl.col("ticker").is_in(tickers))
            raw.append(d.select(pl.col("date").str.to_date().alias("data"), "ticker", pl.col("isin").alias("isin_dia")))
        raw = pl.concat(raw).unique(["ticker", "data"])
        b = base.join(raw, on=["ticker", "data"], how="left").with_columns(pl.coalesce("isin_dia", "isin").alias("isin_dia")).sort("ticker", "data")
        # segmentos contíguos de (ticker, isin_dia)
        b = b.with_columns(((pl.col("isin_dia") != pl.col("isin_dia").shift()) | (pl.col("ticker") != pl.col("ticker").shift())).fill_null(True).cum_sum().alias("_seg"))
        # curadoria: partes de vida (mesmo ticker e ISIN) com empresa/classe próprias
        arq = FONTES / "reorganizacoes" / "instrumentos_curados.csv"
        cur = E.ler_csv(arq, infer_schema_length=0).with_columns(pl.col("data_inicio").str.to_date(), pl.col("data_fim").str.to_date()) if arq.exists() else None
        b = b.with_columns(pl.lit(None, pl.String).alias("_vida"), pl.col("company_id").alias("company_id_v25"), pl.col("entidade_acoes").alias("entidade_acoes_v25"), pl.col("classe").alias("classe_v25"))
        if cur is not None:
            for r in cur.iter_rows(named=True):
                cond = (pl.col("ticker") == r["ticker"]) & (pl.col("data") >= r["data_inicio"]) & (pl.col("data") <= r["data_fim"])
                b = b.with_columns(pl.when(cond).then(pl.lit(r["vida"])).otherwise(pl.col("_vida")).alias("_vida"),
                                   pl.when(cond).then(pl.lit(r["company_id"])).otherwise(pl.col("company_id_v25")).alias("company_id_v25"),
                                   pl.when(cond).then(pl.lit(r["entidade_acoes"] or r["company_id"])).otherwise(pl.col("entidade_acoes_v25")).alias("entidade_acoes_v25"),
                                   pl.when(cond).then(pl.lit(r["classe"])).otherwise(pl.col("classe_v25")).alias("classe_v25"))
        b = b.with_columns(((pl.col("isin_dia") != pl.col("isin_dia").shift()) | (pl.col("ticker") != pl.col("ticker").shift()) | (pl.col("_vida").fill_null("") != pl.col("_vida").shift().fill_null(""))
                            | (pl.col("company_id_v25") != pl.col("company_id_v25").shift())).fill_null(True).cum_sum().alias("_seg"))
        seg = b.group_by("_seg").agg(pl.col("ticker").first(), pl.col("isin_dia").first().alias("isin"), pl.col("company_id_v25").first().alias("company_id"), pl.col("entidade_acoes_v25").first().alias("entidade_acoes"),
                                     pl.col("classe_v25").first().alias("classe"), pl.col("data").min().alias("primeiro_pregao"), pl.col("data").max().alias("ultimo_pregao"), pl.len().alias("pregoes"), pl.col("_vida").first().alias("vida_curada")).sort("ticker", "primeiro_pregao")
        seg = seg.with_columns((pl.col("isin").fill_null("SEM_ISIN") + pl.lit(":") + pl.col("ticker") + pl.lit(":") + (pl.int_range(pl.len()).over("isin", "ticker") + 1).cast(pl.String)).alias("instrumento_id"))
        seg = seg.with_columns(pl.when(pl.col("vida_curada").is_not_null()).then(pl.lit("curadoria documentada (fontes/reorganizacoes)")).otherwise(pl.lit("COTAHIST: ticker e ISIN contíguos")).alias("origem_segmentacao"))
        E.gravar(seg.drop("_seg"), "instrumentos")
        inst_dia = b.join(seg.select("_seg", "instrumento_id"), on="_seg", how="left").select("ticker", "data", "instrumento_id", pl.col("company_id_v25").alias("company_id"), pl.col("entidade_acoes_v25").alias("entidade_acoes"), pl.col("classe_v25").alias("classe"), pl.col("fechamento"))
        E.gravar(inst_dia.select("ticker", "data", "instrumento_id", "company_id", "classe"), "instrumento_dia")

        # hiatos > 120 dias dentro do instrumento
        g = inst_dia.sort("instrumento_id", "data").with_columns(pl.col("data").shift().over("instrumento_id").alias("ant"), (pl.col("data") - pl.col("data").shift().over("instrumento_id")).dt.total_days().alias("dias"))
        h = g.filter(pl.col("dias") > HIATO).select("instrumento_id", "ticker", "company_id", "classe", pl.col("ant").alias("ultimo_pregao_antes"), pl.col("data").alias("primeiro_pregao_depois"), "dias")
        s2 = seg.select("company_id", pl.col("instrumento_id").alias("outro_instrumento"), pl.col("ticker").alias("outro_ticker"), pl.col("primeiro_pregao").alias("o_ini"), pl.col("ultimo_pregao").alias("o_fim"))
        j = h.join(s2, on="company_id", how="left").filter(pl.col("outro_instrumento") != pl.col("instrumento_id"))
        # mudança ESTRUTURAL: outro instrumento da mesma empresa que COMEÇA perto do hiato (sem existir antes dele) ou TERMINA perto do hiato; instrumento que apenas coexiste
        # (já negociava antes do hiato e continua depois) não indica troca de instrumento
        j = j.filter((((pl.col("o_ini") - pl.col("ultimo_pregao_antes")).dt.total_days() >= -20) & ((pl.col("o_ini") - pl.col("primeiro_pregao_depois")).dt.total_days() <= 20))
                     | (((pl.col("o_fim") - pl.col("ultimo_pregao_antes")).dt.total_days() >= -20) & ((pl.col("o_fim") - pl.col("primeiro_pregao_depois")).dt.total_days() <= 20)))
        ind = j.group_by("instrumento_id", "ultimo_pregao_antes").agg(pl.col("outro_ticker").unique().sort().str.join(",").alias("instrumentos_proximos"))
        h = h.join(ind, on=["instrumento_id", "ultimo_pregao_antes"], how="left")
        emp = E.ler_v2("empresas_v2").select("company_id", "situacao_cvm", pl.col("dt_cancelamento").str.to_date(strict=False))
        h = h.join(emp, on="company_id", how="left")
        cur_t = set(cur["ticker"].to_list()) if cur is not None else set()
        h = h.with_columns(pl.when(pl.col("ticker").is_in(list(cur_t))).then(pl.lit("reorganizacao_documentada_na_curadoria"))
                           .when(pl.col("instrumentos_proximos").is_not_null()).then(pl.lit("possivel_reorganizacao: outro instrumento da mesma empresa começa/termina perto do hiato"))
                           .otherwise(pl.lit("sem_indicio_de_reorganizacao: mesmo ISIN, mesma empresa, sem outro instrumento próximo; hiato por falta de negócios")).alias("verificacao"))
        E.gravar(h, "hiatos_instrumento")

        # preços por empresa, classe e data de determinação (último pregão de cada mês de calendário do mercado)
        cal = inst_dia.select("data").unique().sort("data").with_columns(pl.col("data").dt.strftime("%Y-%m").alias("ano_mes"))
        d_mes = cal.group_by("ano_mes").agg(pl.col("data").max().alias("d")).sort("d")
        emp_ext = seg.group_by("company_id").agg(pl.col("primeiro_pregao").min().alias("p0"), pl.col("ultimo_pregao").max().alias("p1"))
        req = emp_ext.join(d_mes, how="cross").filter(pl.col("d") >= pl.col("p0"), pl.col("d") <= (pl.col("p1") + pl.duration(days=90))).select("company_id", "ano_mes", "d")
        # v2.14 (I4): a entidade das ações (emissor legal) é a do instrumento VIGENTE na data (o de primeiro pregão mais recente até d); antes ela era única por empresa e uma
        # troca de emissor dentro da mesma cadeia de investimento (RUMO3 2015–2016: Rumo Logística, CVM 23450) não era vista
        vig = seg.select("company_id", "entidade_acoes", pl.col("primeiro_pregao").alias("d")).sort("d")
        req = req.sort("d").join_asof(vig, on="d", by="company_id", strategy="backward").select("company_id", "entidade_acoes", "ano_mes", "d").sort("company_id", "ano_mes")
        E.gravar(req, "empresa_meses")
        px = inst_dia.filter(pl.col("classe").is_in(CLASSES)).select("company_id", "classe", pl.col("data").alias("data_negocio"), "fechamento", "ticker", "instrumento_id").sort("data_negocio")
        out = []
        for cl in CLASSES:
            r = req.sort("d").join_asof(px.filter(pl.col("classe") == cl).drop("classe"), left_on="d", right_on="data_negocio", by="company_id", strategy="backward")
            out.append(r.with_columns(pl.lit(cl).alias("classe"), (pl.col("d") - pl.col("data_negocio")).dt.total_days().alias("dias_desde_ultimo_negocio")).filter(pl.col("fechamento").is_not_null()))
        pc = pl.concat(out).select("company_id", "classe", "ano_mes", "d", "fechamento", "data_negocio", "dias_desde_ultimo_negocio", "ticker", "instrumento_id")
        E.gravar(pc, "precos_classe")
        with pl.Config(tbl_rows=30, tbl_width_chars=200):
            print("instrumentos:", seg.height, "| tickers:", seg["ticker"].n_unique(), "| tickers com mais de um instrumento:", seg.group_by("ticker").len().filter(pl.col("len") > 1).height)
            print(seg.group_by("ticker").len().filter(pl.col("len") > 1).sort("len", descending=True).head(15))
            print("hiatos > 120 dias:", h.height, h["verificacao"].value_counts().to_dicts())
            print(h.filter(pl.col("verificacao").str.starts_with("possivel")).select("ticker", "ultimo_pregao_antes", "primeiro_pregao_depois", "dias", "instrumentos_proximos").head(25))


if __name__ == "__main__":
    main()
