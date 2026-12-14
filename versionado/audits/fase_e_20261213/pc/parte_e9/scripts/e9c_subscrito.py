"""E9c: de 2020 em diante, FRE (dados abertos, a versão que ficou) em que o capital subscrito difere do integralizado, nas companhias da tabela de
capitalização 2.24 bruta; para cada uma, a quantidade que a tabela usa nos meses seguintes à aprovação, comparada às duas, e o capital
realizado do balanço (2.03.01) da DFP do ano anterior à referência e do ITR mais próximo.
Uso: python -I e9c_subscrito.py <pasta_fre> <capitalizacao_2_24.parquet> <saida>"""
import io, sys, zipfile, hashlib
from pathlib import Path
import polars as pl
sys.path.insert(0, str(Path(__file__).resolve().parent))
from zips_cvm import ler  # noqa: E402
c = pl.col
fre, cap_p, saida = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
cap = pl.read_parquet(cap_p)
univ = set(cap["company_id"].unique().to_list())
reg, shas = [], {}
for ano in range(2020, 2027):
    z = fre / f"fre_cia_aberta_{ano}.zip"
    shas[z.name] = hashlib.sha256(z.read_bytes()).hexdigest()
    with zipfile.ZipFile(z) as zz:
        rd = lambda n: pl.read_csv(io.BytesIO(zz.read(n)), separator=";", encoding="latin1", infer_schema_length=0, quote_char=None, truncate_ragged_lines=True)
        idx = rd(f"fre_cia_aberta_{ano}.csv").select("CNPJ_CIA", "VERSAO", "CD_CVM", "ID_DOC", "DT_RECEB")
        cs = rd(f"fre_cia_aberta_capital_social_{ano}.csv")
    cs = cs.join(idx, left_on=["CNPJ_Companhia", "ID_Documento"], right_on=["CNPJ_CIA", "ID_DOC"], how="left")
    reg.append(cs.with_columns(pl.lit(z.name).alias("zip")))
fr = pl.concat(reg, how="diagonal_relaxed").with_columns(c("CD_CVM").cast(pl.Int64).map_elements(lambda v: f"BR_CVM_{v:06d}", return_dtype=pl.String).alias("company_id"))
fr = fr.filter(c("company_id").is_in(list(univ)))
num = lambda x: c(x).cast(pl.Float64)
sub = fr.filter(c("Tipo_Capital") == "Capital Subscrito").select("company_id", "Data_Referencia", "ID_Documento", "Versao", "DT_RECEB", "zip",
        c("Data_Autorizacao_Aprovacao").alias("aprov_subscrito"), num("Valor_Capital").alias("valor_subscrito"),
        num("Quantidade_Acoes_Ordinarias").alias("on_subscrito"), num("Quantidade_Acoes_Preferenciais").alias("pn_subscrito"), num("Quantidade_Total_Acoes").alias("tot_subscrito"))
itg = fr.filter(c("Tipo_Capital") == "Capital Integralizado").select("company_id", "ID_Documento", c("Data_Autorizacao_Aprovacao").alias("aprov_integralizado"),
        num("Valor_Capital").alias("valor_integralizado"), num("Quantidade_Acoes_Ordinarias").alias("on_integralizado"),
        num("Quantidade_Acoes_Preferenciais").alias("pn_integralizado"), num("Quantidade_Total_Acoes").alias("tot_integralizado"), c("Prazo_Integralizacao"))
# várias linhas por tipo quando há aumentos: a soma por documento
sub = sub.group_by("company_id", "Data_Referencia", "ID_Documento", "Versao", "DT_RECEB", "zip").agg(c("aprov_subscrito").max(), c("valor_subscrito").sum(),
        c("on_subscrito").sum(), c("pn_subscrito").sum(), c("tot_subscrito").sum())
itg = itg.group_by("company_id", "ID_Documento").agg(c("aprov_integralizado").max(), c("valor_integralizado").sum(), c("on_integralizado").sum(),
        c("pn_integralizado").sum(), c("tot_integralizado").sum(), c("Prazo_Integralizacao").drop_nulls().first())
d = sub.join(itg, on=["company_id", "ID_Documento"], how="inner")
todos = d.filter(((c("tot_subscrito") - c("tot_integralizado")).abs() > 0) | ((c("valor_subscrito") - c("valor_integralizado")).abs() > 1))
todos.write_csv(saida / "e9c_fre_subscrito_difere_todos.csv")  # inclui os registros em que o integralizado passa do subscrito (preenchimento)
# subscrito e não integralizado: mais ações subscritas que integralizadas, ou o mesmo número de ações com valor subscrito maior
d = todos.filter((c("tot_subscrito") > c("tot_integralizado")) | ((c("tot_subscrito") == c("tot_integralizado")) & (c("valor_subscrito") > c("valor_integralizado") + 1)))
# a quantidade da tabela 2.24 nos meses do recebimento do FRE e no seguinte
mens = cap.filter(c("finalidade") == "mensal").select("company_id", "ano_mes", c("q_ON").alias("tab_on"), c("q_PN").alias("tab_pn"), c("doc_ON").alias("tab_doc_on"))
d = d.with_columns(c("DT_RECEB").str.slice(0, 7).alias("ano_mes")).join(mens, on=["company_id", "ano_mes"], how="left")
tab = c("tab_on").fill_null(0) + c("tab_pn").fill_null(0)
# a tabela desconta a tesouraria: vale o lado mais próximo, quando as quantidades diferem
d = d.with_columns(pl.when(c("tab_on").is_null()).then(pl.lit("sem_linha")).when(c("tot_subscrito") == c("tot_integralizado")).then(pl.lit("mesma_quantidade"))
                   .when((tab - c("tot_subscrito")).abs() < (tab - c("tot_integralizado")).abs()).then(pl.lit("subscrito"))
                   .otherwise(pl.lit("integralizado")).alias("tabela_usa"), tab.alias("tab_total"))
# capital realizado (2.03.01) do ITR/DFP com DT_REFER mais próxima antes do recebimento
cds = {int(x[7:]) for x in d["company_id"].to_list()}
bpp = []
for tipo in ("itr", "dfp"):
    for ano in range(2019, 2027):
        for b in ("con", "ind"):
            x = ler(tipo, ano, "BPP", cds, b)
            if x.height:
                bpp.append(x.filter((c("CD_CONTA") == "2.03.01") & ~c("ORDEM_EXERC").str.contains("PEN")).select(c("CD_CVM").cast(pl.Int64), "DT_REFER", pl.lit(b).alias("b"), "valor"))
bpp = pl.concat(bpp).filter(c("b") == "ind").unique(["CD_CVM", "DT_REFER"]).with_columns(c("CD_CVM").map_elements(lambda v: f"BR_CVM_{v:06d}", return_dtype=pl.String).alias("company_id"))
cap_real = []
for r in d.iter_rows(named=True):
    x = bpp.filter((c("company_id") == r["company_id"]) & (c("DT_REFER") <= r["DT_RECEB"][:10])).sort("DT_REFER")
    cap_real.append((x["DT_REFER"][-1], x["valor"][-1]) if x.height else (None, None))
d = d.with_columns(pl.Series("bpp_data", [x[0] for x in cap_real]), pl.Series("capital_realizado_2_03_01", [x[1] for x in cap_real]))
d = d.with_columns(pl.when((c("capital_realizado_2_03_01") - c("valor_integralizado")).abs() <= 0.005 * c("valor_integralizado")).then(pl.lit("integralizado"))
                   .when((c("capital_realizado_2_03_01") - c("valor_subscrito")).abs() <= 0.005 * c("valor_subscrito")).then(pl.lit("subscrito")).otherwise(pl.lit("outro")).alias("balanco_bate_com"))
d = d.with_columns(pl.Series("zip_sha256", [shas[z] for z in d["zip"].to_list()])).sort("company_id", "Data_Referencia")
d.write_csv(saida / "e9c_subscrito_integralizado.csv")
print(d.height, d["company_id"].n_unique())
print(d.group_by("tabela_usa", "balanco_bate_com").len().sort("len", descending=True).rows())
for r in d.select("company_id", "Data_Referencia", "DT_RECEB", "aprov_subscrito", "aprov_integralizado", "tot_subscrito", "tot_integralizado", "tab_total",
                  "valor_subscrito", "valor_integralizado", "capital_realizado_2_03_01", "tabela_usa", "balanco_bate_com", "Prazo_Integralizacao").rows():
    print(r)
