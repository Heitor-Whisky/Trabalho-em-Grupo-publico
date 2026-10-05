"""E17a, passo 2: lista, no índice IPE da CVM (cópias locais já baixadas por outros temas da revisão v11), os documentos de cada
companhia em torno de cada evento em ações das janelas do E17a (somente leitura fora desta pasta).

Alvos: cada quebra da série B3 nas janelas (tmp/quebras.parquet, gerado por diagnosticar.py) e, quando a quebra só repete a marca B
ou G de um evento em ações já registrado pela B3 na mesma janela, também esse evento registrado (tmp/barras.parquet).
Critério (o do E03b/E16, ampliado para assembleias que aprovam o evento meses antes): Data_Entrega ou Data_Referencia de 150 dias
antes da data ex até 30 dias depois. Categorias: aviso aos acionistas, fato relevante, comunicado ao mercado, reunião da
administração e assembleia. Relevância (coluna "relevancia"): 2 se o assunto, o tipo ou a espécie citam bonificação,
desdobramento, grupamento ou agrupamento; 1 se citam aumento de capital, capital social ou reforma estatutária; 0 nos demais
(mantidos: nos anos antigos o índice muitas vezes não traz o assunto das atas e avisos).
Índices: ipe_cia_aberta_<ano>.zip em data/audits/revisao_v11_20261004/evidencias/*/fontes/ (o primeiro encontrado de cada ano;
sha256 em ipe_indices.json).

Saída: ipe_candidatos.csv (uma linha por documento e alvo) e ipe_indices.json.
Uso (da raiz, P314, PYTHONUTF8=1): python data/audits/revisao_v11_1_20261004/evidencias/E17a_quebras_eventos_acoes/listar_ipe.py
"""
import csv
import hashlib
import io
import json
import zipfile
from datetime import timedelta
from pathlib import Path

import pandas as pd
import polars as pl

PASTA = Path(__file__).resolve().parent
EVID = Path.cwd() / "data/audits/revisao_v11_20261004/evidencias"
CATEGORIAS = ["Aviso aos Acionistas", "Fato Relevante", "Comunicado ao Mercado", "Reunião da Administração", "Assembleia"]
FORTE = r"(?i)bonifica|desdobr|grupament|agrupament|inplit|split"
FRACO = r"(?i)aumento d[oe] capital|capital social|reforma estatut|altera..o do estatuto"


def indice(ano, cache, meta):
    if ano in cache:
        return cache[ano]
    achados = sorted(EVID.glob(f"*/fontes/ipe_cia_aberta_{ano}.zip"))
    if not achados:
        cache[ano] = None
        return None
    p = achados[0]
    meta[str(ano)] = {"arquivo": str(p.relative_to(Path.cwd())).replace("\\", "/"), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                      "url": f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_{ano}.zip"}
    z = zipfile.ZipFile(p)
    nome = [n for n in z.namelist() if n.endswith(".csv")][0]
    # Sem tratamento de aspas (QUOTE_NONE): o leitor com aspas descartava linhas com aspas soltas no assunto; assim todas as linhas
    # do arquivo entram, e as aspas que sobram nas bordas dos campos são removidas.
    df = pd.read_csv(io.BytesIO(z.read(nome)), sep=";", encoding="latin1", dtype=str, quoting=csv.QUOTE_NONE, on_bad_lines="error")
    df = df.apply(lambda c: c.str.strip('"'))
    cache[ano] = pl.from_pandas(df).with_columns(pl.col("Codigo_CVM").cast(pl.Int64))
    return cache[ano]


def alvos():
    q = pl.read_parquet(PASTA / "tmp/quebras.parquet")
    b = pl.read_parquet(PASTA / "tmp/barras.parquet")
    a = q.select("company_id", "formation_date", "ticker_dia", pl.col("data_quebra").alias("data_ex"), pl.lit("quebra").alias("origem"),
                 pl.col("marcas_ex").alias("marcas"))
    # Eventos em ações registrados pela B3 dentro das mesmas janelas (a marca B ou G pode continuar até a quebra seguinte).
    r = b.filter(pl.col("share_ratio") != 1).join(q.select("company_id", "formation_date").unique(), on=["company_id", "formation_date"], how="semi")
    r = r.select("company_id", "formation_date", pl.col("source_ticker").alias("ticker_dia"), pl.col("date").alias("data_ex"),
                 pl.lit("registrado_b3").alias("origem"), pl.col("ex_marks").alias("marcas"))
    return pl.concat([a, r]).unique().sort("company_id", "data_ex")


def main():
    cache, meta, saida = {}, {}, []
    for t in alvos().iter_rows(named=True):
        cvm = int(t["company_id"].replace("BR_CVM_", ""))
        de, ate = (t["data_ex"] - timedelta(days=150)).isoformat(), (t["data_ex"] + timedelta(days=30)).isoformat()
        for ano in sorted({t["data_ex"].year - 1, t["data_ex"].year, (t["data_ex"] + timedelta(days=30)).year}):
            d = indice(ano, cache, meta)
            if d is None:
                continue
            x = d.filter((pl.col("Codigo_CVM") == cvm) & pl.col("Categoria").is_in(CATEGORIAS)
                         & ((pl.col("Data_Entrega") >= de) & (pl.col("Data_Entrega") <= ate)
                            | (pl.col("Data_Referencia") >= de) & (pl.col("Data_Referencia") <= ate)))
            if x.height:
                saida.append(x.with_columns(pl.lit(t["company_id"]).alias("company_id"), pl.lit(t["formation_date"]).alias("formation_date"),
                                            pl.lit(t["ticker_dia"]).alias("ticker"), pl.lit(str(t["data_ex"])).alias("data_ex"),
                                            pl.lit(t["origem"]).alias("origem"), pl.lit(t["marcas"]).alias("marcas"), pl.lit(ano).alias("ano_indice")))
    out = pl.concat(saida, how="diagonal").unique(["company_id", "formation_date", "data_ex", "Link_Download"])  # o protocolo de entrega é vazio nos anos antigos
    texto = pl.concat_str([pl.col(c).fill_null("") for c in ["Tipo", "Especie", "Assunto"]], separator=" | ")
    out = out.with_columns(pl.when(texto.str.contains(FORTE)).then(2).when(texto.str.contains(FRACO)).then(1).otherwise(0).alias("relevancia"),
                           pl.col("Link_Download").str.extract(r"numProtocolo=(\d+)").alias("protocolo"))
    out = out.sort("company_id", "data_ex", "relevancia", "Data_Entrega", descending=[False, False, True, False])
    out.write_csv(PASTA / "ipe_candidatos.csv")
    (PASTA / "ipe_indices.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    alv = alvos()
    com = out.filter(pl.col("relevancia") == 2).select("company_id", "data_ex").unique()
    falta = alv.with_columns(pl.col("data_ex").cast(pl.String)).join(com, on=["company_id", "data_ex"], how="anti")
    print(out.height, "linhas;", com.height, "de", alv.height, "alvos com documento relevante")
    print("alvos sem documento relevante:", falta.select("ticker_dia", "data_ex", "origem").rows())


if __name__ == "__main__":
    main()
