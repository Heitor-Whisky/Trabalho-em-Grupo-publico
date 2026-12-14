"""E6, item 2, calibração: o mesmo teste do 17.1 do FRE (e6_2_fre.py) aplicado aos 132 aumentos cujo ato a Q2 leu na ata. Se a data do 17.1 é o
ato, ela tem de coincidir com a data da ata. Saída: e6_2b_calibracao.csv e a contagem por diferença em dias.
Uso: python e6_2b_calibrar.py <triagem.csv> <linhas_lotetodos.csv> <pasta_fre> <saida>"""
import io, sys, zipfile
from datetime import date
from pathlib import Path
import polars as pl
c = pl.col
tri_p, lin_p, fre, saida = (Path(x) for x in sys.argv[1:5])
tri = pl.read_csv(tri_p, infer_schema_length=0).with_columns(c("quantidade_aumento").cast(pl.Float64))
lin = pl.read_csv(lin_p, infer_schema_length=0).select("company_id", "deliberacao", "ato").unique()
ev = tri.select("company_id", "deliberacao", "quantidade_aumento").unique().join(lin, on=["company_id", "deliberacao"])
cds = {int(x[7:]) for x in ev["company_id"].to_list()}
cap = []
for z in sorted(fre.glob("fre_cia_aberta_20??.zip")):
    with zipfile.ZipFile(z) as zz:
        rd = lambda n: pl.read_csv(io.BytesIO(zz.read(n)), separator=";", encoding="latin1", infer_schema_length=0, quote_char=None, truncate_ragged_lines=True)
        idx = rd(z.stem + ".csv").select("CD_CVM", "ID_DOC").filter(c("CD_CVM").cast(pl.Int64).is_in(list(cds)))
        cap.append(rd(z.stem.replace("fre_cia_aberta", "fre_cia_aberta_capital_social") + ".csv").join(idx, left_on="ID_Documento", right_on="ID_DOC"))
cap = pl.concat(cap, how="diagonal_relaxed").with_columns(c("CD_CVM").cast(pl.Int64).map_elements(lambda v: f"BR_CVM_{v:06d}", return_dtype=pl.String).alias("company_id"),
                                                         c("Quantidade_Total_Acoes").cast(pl.Float64).alias("qt")) \
    .filter(c("Tipo_Capital").is_in(["Capital Subscrito", "Capital Integralizado"]) & c("Data_Autorizacao_Aprovacao").is_not_null())
out = []
for e in ev.iter_rows(named=True):
    regs = cap.filter(c("company_id") == e["company_id"]).select("Data_Autorizacao_Aprovacao", "qt").unique()
    datas = sorted({de for de, qd in regs.rows() for an, qa in regs.rows() if an < de and de >= e["deliberacao"] and abs(qd - qa - e["quantidade_aumento"]) <= 1})
    fre_data = datas[0] if datas else None
    dif = (date.fromisoformat(fre_data) - date.fromisoformat(e["ato"])).days if fre_data else None
    out.append(e | {"fre_data": fre_data, "dias_fre_menos_ata": dif, "fre_igual_deliberacao": fre_data == e["deliberacao"] if fre_data else None})
o = pl.DataFrame(out)
o.write_csv(saida / "e6_2b_calibracao.csv")
x = o.filter(c("fre_data").is_not_null())
print("eventos:", o.height, "| com par no 17.1:", x.height)
print("FRE = ata:", x.filter(c("dias_fre_menos_ata") == 0).height, "| FRE antes da ata:", x.filter(c("dias_fre_menos_ata") < 0).height,
      "| FRE depois da ata:", x.filter(c("dias_fre_menos_ata") > 0).height)
print("entre os com data do FRE posterior à deliberação:", x.filter(~c("fre_igual_deliberacao")).group_by(pl.when(c("dias_fre_menos_ata") == 0).then(pl.lit("igual"))
      .when(c("dias_fre_menos_ata") < 0).then(pl.lit("antes")).otherwise(pl.lit("depois")).alias("k")).len().rows())
print(x.filter(c("dias_fre_menos_ata") < 0).select("company_id", "deliberacao", "ato", "fre_data", "dias_fre_menos_ata").rows())
