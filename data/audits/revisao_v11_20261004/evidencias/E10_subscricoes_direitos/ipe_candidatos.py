"""E10 - passo 2: documentos eventuais (IPE/CVM) candidatos a fonte da proporção de cada subscrição.

Executar da raiz:
    python data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/ipe_candidatos.py

Lê os índices IPE baixados em fontes/ipe_cia_aberta_<ano>.zip (dados.cvm.gov.br) e tabelas/eventos_janelas.parquet.
Para cada evento: mesmo código CVM; entrega em [dia ex - 120 dias, dia ex + 5 dias]; categoria entre aviso aos
acionistas, fato relevante, comunicado ao mercado, reunião da administração e assembleia; assunto/tipo/espécie com
aumento de capital, subscrição, capitalização, direito de preferência ou emissão de ações/debêntures conversíveis.
Saída: tabelas/ipe_candidatos.csv (uma linha por evento x documento, com prioridade).
"""
import datetime as dt
import zipfile
from pathlib import Path

import polars as pl

PASTA = Path(__file__).resolve().parent
FONTES = PASTA / "fontes"
TAB = PASTA / "tabelas"
CATS = {"Aviso aos Acionistas": 0, "Fato Relevante": 1, "Comunicado ao Mercado": 2, "Reunião da Administração": 3, "Assembleia": 4}
PADRAO = r"(?i)aumento\s+(do\s+)?capital|subscri|capitaliza|prefer[eê]ncia|emiss[aã]o\s+de\s+(novas\s+)?a[cç][oõ]es|deb[eê]ntures?\s+convers|homologa|b[oô]nus"


def ler(ano):
    with zipfile.ZipFile(FONTES / f"ipe_cia_aberta_{ano}.zip") as z:
        txt = z.read(z.namelist()[0]).decode("latin1")
    lines = txt.splitlines()
    header = lines[0].split(";")
    i = header.index("Assunto")
    rows = []
    for ln in lines[1:]:
        parts = ln.split(";")
        if len(parts) > len(header):  # ';' dentro do assunto
            k = len(parts) - len(header)
            parts = parts[:i] + [";".join(parts[i:i + k + 1])] + parts[i + k + 1:]
        if len(parts) == len(header):
            rows.append(parts)
    return pl.DataFrame(rows, schema=header, orient="row")


def main():
    ipe = pl.concat([ler(a) for a in range(2011, 2027)]).with_columns(
        pl.col("Codigo_CVM").cast(pl.Int64), pl.col("Data_Entrega").str.slice(0, 10).str.to_date(strict=False).alias("entrega"))
    ipe = ipe.filter(pl.col("Categoria").is_in(list(CATS)))
    txt = pl.concat_str([pl.col("Tipo"), pl.col("Especie"), pl.col("Assunto")], separator=" | ", ignore_nulls=True)
    ipe = ipe.with_columns(txt.alias("texto")).filter(pl.col("texto").str.contains(PADRAO))
    ev = pl.read_parquet(TAB / "eventos_janelas.parquet").select(
        ["company_id", "name", "ticker", "formation_date", "data_ex", "direito_ticker", "excluida_so_por_retorno", "included_main",
         "b3_registros"]).unique()
    ev = ev.with_columns(pl.col("company_id").str.slice(7).cast(pl.Int64).alias("cvm"))
    j = ev.join(ipe, left_on="cvm", right_on="Codigo_CVM", how="inner").filter(
        (pl.col("entrega") >= pl.col("data_ex") - dt.timedelta(days=120)) & (pl.col("entrega") <= pl.col("data_ex") + dt.timedelta(days=5)))
    j = j.with_columns(pl.col("Categoria").replace_strict(CATS, return_dtype=pl.Int64).alias("prio_categoria"),
                       (pl.col("data_ex") - pl.col("entrega")).dt.total_days().alias("dias_antes_ex"))
    j = j.sort(["company_id", "data_ex", "prio_categoria", "dias_antes_ex"])
    out = j.select(["company_id", "name", "ticker", "formation_date", "data_ex", "direito_ticker", "excluida_so_por_retorno",
                    "included_main", "b3_registros", "Categoria", "Tipo", "Especie", "Assunto", "Data_Entrega", "Data_Referencia",
                    "Protocolo_Entrega", "Versao", "Link_Download", "prio_categoria", "dias_antes_ex"])
    out.write_csv(TAB / "ipe_candidatos.csv")
    sem = ev.join(out.select(["company_id", "data_ex"]).unique(), on=["company_id", "data_ex"], how="anti")
    print(out.height, "documentos candidatos;", out.select(["company_id", "data_ex"]).unique().height, "eventos com candidato;",
          sem.height, "eventos sem candidato")


if __name__ == "__main__":
    main()
