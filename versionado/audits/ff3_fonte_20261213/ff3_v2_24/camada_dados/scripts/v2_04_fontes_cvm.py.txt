"""v2_04: tabelas de capital da CVM das empresas do universo v2, ligadas pelo CNPJ (não pelo código CVM, que muda).

- composição do capital do ITR/DFP (2020-2026): ações ON/PN/total e em tesouraria, por documento;
- FRE 2010-2026: capital social (17.1), classes preferenciais, desdobramentos/grupamentos/bonificações (17.3), aumentos e reduções
  de capital, tesouraria e distribuição do capital;
- índice de versões do DFP e do ITR (2010-2026): TODAS as versões de cada documento, com a data de recebimento (DT_RECEB). Os arquivos
  de dados abertos mantêm os valores só da última versão, mas o índice preserva a data de cada entrega.
Saídas (dados/): cvm_composicao, fre_* (como na v1), indice_versoes_cvm.parquet
"""
import io
import zipfile

import polars as pl

from comum import ANO_FIM, ANO_INI, CVM_ZIPS, DADOS, FRE_DIRS, digitos, ler_csv_cvm, registrar

TABELAS_FRE = {"capital_social": "fre_capital", "capital_social_classe_acao": "fre_capital_classe",
               "capital_social_desdobramento": "fre_desdobramento", "capital_social_desdobramento_classe_acao": "fre_desdobramento_classe",
               "valor_mobiliario_tesouraria_movimentacao": "fre_tesouraria", "capital_social_aumento": "fre_aumento",
               "capital_social_reducao": "fre_reducao", "distribuicao_capital": "fre_distribuicao"}


def ler(arq, nome):
    with zipfile.ZipFile(arq) as z:
        alvo = [n for n in z.namelist() if n.lower() == nome.lower()]
        return ler_csv_cvm(z.read(alvo[0])) if alvo else None


def zip_cvm(tipo, ano):
    for pasta in CVM_ZIPS:
        p = pasta / f"{tipo}_cia_aberta_{ano}.zip"
        if p.exists():
            return p
    return None


def zip_fre(ano):
    for pasta in FRE_DIRS:
        p = pasta / f"fre_cia_aberta_{ano}.zip"
        if p.exists():
            return p
    raise FileNotFoundError(f"FRE {ano}")


def main():
    emp = pl.read_parquet(DADOS / "empresas_v2.parquet").select("company_id", "cnpj14")
    cnpj_empresa = emp.with_columns(pl.col("cnpj14").alias("_k"))
    insumos, indices, composicao = [], [], []
    for tipo in ("dfp", "itr"):
        for ano in range(ANO_INI, ANO_FIM + 1):
            arq = zip_cvm(tipo, ano)
            if arq is None:
                continue
            insumos.append(arq)
            idx = ler(arq, f"{tipo}_cia_aberta_{ano}.csv")
            idx = idx.with_columns(pl.col("CNPJ_CIA").map_elements(digitos, return_dtype=pl.String).alias("cnpj14")).join(emp, on="cnpj14", how="inner")
            indices.append(idx.select("company_id", "cnpj14", pl.lit(tipo.upper()).alias("doc"), pl.lit(ano).alias("ano_arquivo"), "CD_CVM",
                                      "DT_REFER", pl.col("VERSAO").cast(pl.Int64).alias("versao"), "DT_RECEB", "ID_DOC" if "ID_DOC" in idx.columns else "CD_CVM"))
            comp = ler(arq, f"{tipo}_cia_aberta_composicao_capital_{ano}.csv")
            if comp is not None:
                comp = comp.with_columns(pl.col("CNPJ_CIA").map_elements(digitos, return_dtype=pl.String).alias("cnpj14")).join(emp, on="cnpj14", how="inner")
                meta = idx.select("cnpj14", "DT_REFER", "VERSAO", "DT_RECEB").unique()
                composicao.append(comp.join(meta, on=["cnpj14", "DT_REFER", "VERSAO"], how="left").with_columns(pl.lit(tipo.upper()).alias("doc")))
    iv = pl.concat(indices, how="diagonal_relaxed").with_columns(pl.col("DT_REFER").str.to_date(), pl.col("DT_RECEB").str.to_date(strict=False))
    iv.write_parquet(DADOS / "indice_versoes_cvm.parquet")
    print("índice de versões:", iv.height, "documentos:", iv.select("company_id", "doc", "DT_REFER").unique().height,
          "| com mais de uma versão:", iv.group_by("company_id", "doc", "DT_REFER").len().filter(pl.col("len") > 1).height)

    num = ["QT_ACAO_ORDIN_CAP_INTEGR", "QT_ACAO_PREF_CAP_INTEGR", "QT_ACAO_TOTAL_CAP_INTEGR", "QT_ACAO_ORDIN_TESOURO", "QT_ACAO_PREF_TESOURO", "QT_ACAO_TOTAL_TESOURO"]
    comp = pl.concat(composicao, how="diagonal_relaxed")
    comp = (comp.with_columns(pl.col("VERSAO").cast(pl.Int64), *[pl.col(c).cast(pl.Int64) for c in num], pl.col("DT_REFER").str.to_date(),
                              pl.col("DT_RECEB").str.to_date(strict=False))
            .sort("company_id", "DT_REFER", "VERSAO", "DT_RECEB").unique(["company_id", "DT_REFER"], keep="last", maintain_order=True)
            .select("company_id", "doc", pl.col("DT_REFER").alias("data_ref"), pl.col("DT_RECEB").alias("data_entrega"), pl.col("VERSAO").alias("versao"), *num))
    comp.write_parquet(DADOS / "cvm_composicao.parquet")
    print("composição ITR/DFP:", comp.height, "linhas,", comp["company_id"].n_unique(), "empresas")

    tabelas = {t: [] for t in TABELAS_FRE}
    for ano in range(ANO_INI, ANO_FIM + 1):
        arq = zip_fre(ano)
        insumos.append(arq)
        idx = (ler(arq, f"fre_cia_aberta_{ano}.csv")
               .select(pl.col("CNPJ_CIA").alias("CNPJ_Companhia"), pl.col("DT_REFER").alias("Data_Referencia"), pl.col("VERSAO").alias("Versao"),
                       pl.col("DT_RECEB").alias("data_entrega")).unique())
        for t in TABELAS_FRE:
            df = ler(arq, f"fre_cia_aberta_{t}_{ano}.csv")
            if df is None:
                continue
            df = df.join(idx, on=["CNPJ_Companhia", "Data_Referencia", "Versao"], how="left")
            df = df.with_columns(pl.col("CNPJ_Companhia").map_elements(digitos, return_dtype=pl.String).alias("cnpj14")).join(emp, on="cnpj14", how="inner")
            tabelas[t].append(df.with_columns(pl.lit(ano).alias("ano_fre")))
    for t, nome in TABELAS_FRE.items():
        df = pl.concat(tabelas[t], how="diagonal_relaxed")
        df.write_parquet(DADOS / f"{nome}.parquet")
        print(f"{nome}: {df.height} linhas, {df['company_id'].n_unique()} empresas")
    registrar("v2_04_fontes_cvm", sorted(set(insumos)), [DADOS / "indice_versoes_cvm.parquet", DADOS / "cvm_composicao.parquet"] +
              [DADOS / f"{n}.parquet" for n in TABELAS_FRE.values()])


if __name__ == "__main__":
    main()
