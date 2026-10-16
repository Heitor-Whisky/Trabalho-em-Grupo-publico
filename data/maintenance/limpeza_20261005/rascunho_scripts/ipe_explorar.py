import sys, io, zipfile, csv
sys.path.insert(0, r"data/audits/revisao_v11_20261004/evidencias/E15_fontes_primarias")
import comum_e15 as c
import polars as pl

pl.Config.set_tbl_cols(20); pl.Config.set_fmt_str_lengths(110); pl.Config.set_tbl_width_chars(400); pl.Config.set_tbl_rows(80)


def ler(y):
    z = zipfile.ZipFile(c.PASTA / f"fontes/ipe_cia_aberta_{y}.zip")
    raw = z.read(z.namelist()[0]).decode("latin1")
    rows = list(csv.reader(io.StringIO(raw), delimiter=";", quotechar='"'))
    cab = rows[0]
    ok = [r for r in rows[1:] if len(r) == len(cab)]
    print(y, "linhas", len(rows) - 1, "ok", len(ok))
    return pl.DataFrame(ok, schema=cab, orient="row")


for y in (2014, 2019, 2025):
    u = f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_{y}.zip"
    c.baixar(u, f"ipe_cia_aberta_{y}.zip", "provisorio", None)
    df = ler(y)
    if y == 2014:
        print(df.columns)
    cod = {2014: 20257, 2019: 23574, 2025: 18660}[y]
    d = df.filter(pl.col("Codigo_CVM").cast(pl.Int64, strict=False) == cod)
    mes = {2014: ("2014-09-01", "2014-10-31"), 2019: ("2018-12-15", "2019-02-28"), 2025: ("2025-04-01", "2025-05-15")}[y]
    d = d.filter((pl.col("Data_Entrega") >= mes[0]) & (pl.col("Data_Entrega") <= mes[1]))
    for r in d.sort("Data_Entrega").to_dicts(): print(y, r["Data_Referencia"], r["Data_Entrega"], "|", r["Categoria"], "|", r["Tipo"], "|", r["Especie"], "|", r["Assunto"][:120], "|", r["Protocolo_Entrega"], r["Versao"], r["Link_Download"])

