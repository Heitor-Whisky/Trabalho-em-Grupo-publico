"""v2_01: universo histórico de empresas e papéis (todas as classes) negociados na B3 entre 2010 e 2026.

Regra: toda companhia brasileira com ao menos um papel de ação (ON, PN*, Unit) no mercado à vista (BDI 02, 05, 06, 07, 08, 58) é
registrada; nada depende de sobrevivência, de lucro, de histórico mínimo ou de retornos futuros. A identidade da empresa é o
CNPJ do emissor (censo do projeto principal, codigos_608.csv): uma antecessora incorporada (Cia. de Bebidas das Américas,
AES Tietê S.A., Smiles S.A. ...) é empresa própria, ligada à sucessora na tabela de continuidade.
Exclusões (cada uma com motivo em registro_universo.csv): fundos/ETFs e índices, estrangeiras com BDR, financeiras
(setor CVM; regra do projeto principal), emissor sem CNPJ identificado.
Saídas (dados/): empresas_v2.parquet, tickers_v2.parquet, registro_universo.csv
"""
import polars as pl

from comum import (ANO_FIM, ANO_INI, BDI_ACEITOS, CADASTRO, CENSO, CLASSES_ACAO, COTAHIST, DADOS, SETORES_FINANCEIROS, digitos,
                   registrar)

# Códigos de ticker sem vínculo no censo do projeto principal (sufixo "B", raízes com dígito, trocas de código e novos códigos de
# 2026), ligados ao emissor pelo CNPJ no cadastro da CVM. Cada linha traz a evidência; sem evidência, o código fica como pendência.
MAPEAMENTO_MANUAL = {
    "ENMA": ("06.272.793/0001-84", "pregão 'CEMAR' = Equatorial Maranhão Distribuidora de Energia (cadastro CVM; mesmo CNPJ, nome mudou em 2020)"),
    "EQMA": ("06.272.793/0001-84", "pregão 'EQTLMARANHAO' = Equatorial Maranhão Distribuidora de Energia (cadastro CVM)"),
    "MRSA": ("01.417.222/0001-77", "pregão 'MRS LOGIST' = MRS Logística S/A (cadastro CVM)"),
    "GTDP": ("00.649.881/0001-76", "pregão 'GTD PART' = GTD Participações S.A. (cadastro CVM)"),
    "CCHI": ("52.736.840/0001-10", "pregão 'CHIARELLI' = Cerâmica Chiarelli S.A. em recuperação judicial (cadastro CVM)"),
    "SJOS": ("17.159.005/0001-64", "pregão 'TECEL S JOSE' = Fiação e Tecelagem São José S/A (cadastro CVM)"),
    "CPTP": ("02.591.787/0001-39", "pregão 'CAPITALPART' = Capitalpart Participações S.A. (cadastro CVM)"),
    "QGNP": ("13.608.583/0001-80", "pregão 'QGN PARTIC' = QGN Participações S.A. (cadastro CVM)"),
    "SPRT": ("02.338.534/0001-58", "pregão 'LONGDIS' = Longdis S.A. (cadastro CVM)"),
    "MAOR": ("02.535.295/0001-26", "pregão 'MAORI' = Maori S.A. (cadastro CVM)"),
    "COBE": ("61.192.373/0001-04", "pregão 'CONST BETER' = Construtora Beter S.A. (cadastro CVM)"),
    "ANDG": ("03.601.314/0001-38", "pregão 'AGCONCESSOES' = Andrade Gutierrez Concessões S.A. (cadastro CVM)"),
    "ATMP": ("04.032.433/0001-80", "ATMP3 é papel da Contax/Liq (universo_486_conciliacao/LEIA_ME.md, projeto principal)"),
    "RIOS": ("38.199.406/0001-18", "pregão 'RIO ALTO' = Rio Alto Energias Renováveis (universo_486_conciliacao/LEIA_ME.md)"),
    "B3SA": ("09.346.601/0001-25", "B3SA3 = B3 S.A. (raiz com dígito; mesmo CNPJ do código BVMF)"),
    "EGGY": ("81.616.807/0001-55", "pregão 'GRANJA FARIA' = Granja Faria S.A. (cadastro CVM; IPO em 2026)"),
    "PASS": ("21.389.501/0001-81", "pregão 'COMPASS' = Compass Gás e Energia S.A. (cadastro CVM; listada em 2026)"),
    "B100": ("52.270.350/0001-71", "pregão 'B100 S.A.' = mesmo CNPJ do código ADMF (censo); intermediação financeira"),
    "FASA": ("00.359.742/0001-08", "pregão 'FASA' = nome atual da Fictor Alimentos (mesmo CNPJ do código ATOM)"),
    "ECOM": ("26.345.998/0001-50", "pregão 'ECONOMATICA' = TC S.A./Economatica (mesmo CNPJ do código TRAD)"),
    "SAUD": ("58.119.199/0001-51", "pregão 'BRADSAUDE' = Bradsaúde, antiga Odontoprev (mesmo CNPJ do código ODPV)"),
    "RIAA": ("08.402.943/0001-52", "pregão 'RIACHUELO' = Guararapes Confecções (mesmo CNPJ do código GUAR)"),
}
# Pendência registrada, sem evidência documental no material local: AUAU3 (PetzCobasi, 2026; o CNPJ da Petz foi cancelado em
# 14/05/2026 na fusão e não há documento local que ligue o novo código).

# Exclusões manuais herdadas e documentadas do projeto principal (decisões de pesquisador, com motivo)
EXCLUSOES_MANUAIS = {"02.554.480/0001-30": "Redecard S.A. (subsidiária de adquirência financeira; decisão do projeto principal)"}


def main():
    anos = [COTAHIST / f"COTAHIST_VISTA_{a}.parquet" for a in range(ANO_INI, ANO_FIM + 1)]
    t = (pl.scan_parquet(anos)
         .with_columns(pl.col("share_spec").str.split(" ").list.first().alias("classe"), pl.col("ticker").str.slice(0, 4).alias("codigo"))
         .filter(pl.col("classe").is_in(CLASSES_ACAO), pl.col("bdi_code").is_in(BDI_ACEITOS))
         .group_by("ticker", "isin", "codigo", "classe")
         .agg(pl.col("date").min().alias("primeiro_pregao"), pl.col("date").max().alias("ultimo_pregao"), pl.len().alias("pregoes"),
              pl.col("volume").sum().alias("volume_total"), pl.col("short_name").last().alias("nome_pregao"),
              pl.col("bdi_code").unique().sort().str.join(",").alias("bdi"))
         .collect())
    # um ticker com dois ISIN (troca de código ISIN) fica com o ISIN mais recente, os dois são guardados
    t = (t.sort("ultimo_pregao").group_by("ticker", "codigo", "classe", maintain_order=True)
         .agg(pl.col("isin").last(), pl.col("isin").unique().sort().str.join(",").alias("isins"), pl.col("primeiro_pregao").min(),
              pl.col("ultimo_pregao").max(), pl.col("pregoes").sum(), pl.col("volume_total").sum(), pl.col("nome_pregao").last(),
              pl.col("bdi").first()))
    # tipo de papel pelo ISIN: cotas de fundo (CTF) saem
    t = t.with_columns(pl.col("isin").str.slice(6, 3).alias("tipo_isin"))

    cod = pl.read_csv(CENSO / "codigos_608.csv", infer_schema_length=0).select(
        "codigo", "emissor", "cnpj", "codigo_cvm_486", "classificacao")
    cad = pl.read_csv(CADASTRO, separator=";", encoding="latin1", infer_schema_length=0).select(
        "CNPJ_CIA", "DENOM_SOCIAL", "CD_CVM", "SETOR_ATIV", "SIT", "DT_REG", "DT_CANCEL", "MOTIVO_CANCEL", "TP_MERC", "CATEG_REG")
    cad = cad.with_columns(pl.col("CNPJ_CIA").map_elements(digitos, return_dtype=pl.String).alias("cnpj14"))
    # CNPJ com mais de um registro (recadastramento): fica o ativo; entre cancelados, o de cancelamento mais recente
    cad = (cad.sort(["cnpj14", pl.col("SIT") == "ATIVO", pl.col("DT_CANCEL").fill_null("9999-12-31")], descending=[False, True, True])
           .unique("cnpj14", keep="first", maintain_order=True))
    t = t.join(cod, on="codigo", how="left")
    manual = pl.DataFrame({"codigo": list(MAPEAMENTO_MANUAL), "cnpj_manual": [v[0] for v in MAPEAMENTO_MANUAL.values()],
                           "evidencia_manual": [v[1] for v in MAPEAMENTO_MANUAL.values()]})
    t = t.join(manual, on="codigo", how="left").with_columns(
        pl.when(pl.col("cnpj").is_null() & pl.col("cnpj_manual").is_not_null()).then(pl.lit("manual_cadastro_cvm"))
        .when(pl.col("cnpj").is_not_null()).then(pl.lit("censo_codigos_608")).alias("metodo_mapeamento"),
        pl.coalesce("cnpj", "cnpj_manual").alias("cnpj"))
    t = t.with_columns(pl.col("cnpj").map_elements(digitos, return_dtype=pl.String).alias("cnpj14"))
    falta = [c for c, (cnpj, _e) in MAPEAMENTO_MANUAL.items() if digitos(cnpj) not in set(cad["cnpj14"])]
    assert not falta, f"CNPJ do mapeamento manual ausente do cadastro: {falta}"
    t = t.join(cad.select("cnpj14", pl.col("DENOM_SOCIAL").alias("denominacao"), pl.col("CD_CVM").str.zfill(6).alias("cvm_cadastro"),
                          pl.col("SETOR_ATIV").alias("setor_cvm"), pl.col("SIT").alias("situacao_cvm"), pl.col("DT_REG").alias("dt_registro"),
                          pl.col("DT_CANCEL").alias("dt_cancelamento"), pl.col("MOTIVO_CANCEL").alias("motivo_cancelamento")),
               on="cnpj14", how="left")
    t = t.with_columns(pl.coalesce("codigo_cvm_486", "cvm_cadastro").alias("cvm"))
    t = t.with_columns(pl.when(pl.col("cvm").is_not_null()).then(pl.lit("BR_CVM_") + pl.col("cvm"))
                       .when(pl.col("cnpj14").is_not_null()).then(pl.lit("BR_CNPJ_") + pl.col("cnpj14")).alias("company_id"))

    # --- motivos de exclusão, em ordem de precedência ---
    motivo = (pl.when(pl.col("tipo_isin") == "CTF").then(pl.lit("cota_de_fundo_ou_etf"))
              .when(pl.col("classificacao").is_in(["fundo_etf", "indice"])).then(pl.lit("fundo_etf_ou_indice"))
              .when(pl.col("classificacao") == "estrangeiro_bdr").then(pl.lit("estrangeira_com_bdr"))
              .when(pl.col("cnpj14").is_null()).then(pl.lit("emissor_sem_cnpj_identificado"))
              .when(pl.col("cnpj").is_in(list(EXCLUSOES_MANUAIS))).then(pl.lit("exclusao_manual_documentada"))
              .when(pl.col("setor_cvm").is_in(list(SETORES_FINANCEIROS))).then(pl.lit("financeira_setor_cvm"))
              .otherwise(None))
    t = t.with_columns(motivo.alias("motivo_exclusao"))
    t = t.with_columns(pl.col("motivo_exclusao").is_null().alias("incluido"),
                       pl.col("setor_cvm").is_null().alias("setor_desconhecido"))

    # --- empresas ---
    inc = t.filter(pl.col("incluido"))
    emp = (inc.group_by("company_id").agg(
        pl.col("cnpj14").first(), pl.col("cvm").first().alias("cvm_code"), pl.col("emissor").first().alias("emissor_censo"),
        pl.col("denominacao").first(), pl.col("setor_cvm").first(), pl.col("situacao_cvm").first(), pl.col("dt_registro").first(),
        pl.col("dt_cancelamento").first(), pl.col("motivo_cancelamento").first(), pl.col("setor_desconhecido").first(),
        pl.col("ticker").sort().str.join(",").alias("tickers"), pl.col("codigo").unique().sort().str.join(",").alias("codigos"),
        pl.col("primeiro_pregao").min(), pl.col("ultimo_pregao").max(), pl.col("pregoes").sum(), pl.col("volume_total").sum())
        .with_columns(pl.coalesce("denominacao", "emissor_censo").alias("company_name")).sort("company_id"))
    # conflitos: um CNPJ com mais de um company_id, ou um company_id com mais de um CNPJ
    c1 = inc.group_by("cnpj14").agg(pl.col("company_id").n_unique().alias("n")).filter(pl.col("n") > 1)
    c2 = inc.group_by("company_id").agg(pl.col("cnpj14").n_unique().alias("n")).filter(pl.col("n") > 1)
    assert c1.is_empty() and c2.is_empty(), (c1, c2)

    # registro: toda inclusão e exclusão, no nível do ticker
    reg = t.select("ticker", "codigo", "classe", "isin", "nome_pregao", "primeiro_pregao", "ultimo_pregao", "pregoes", "company_id", "cnpj14",
                   "emissor", "metodo_mapeamento", "evidencia_manual", "setor_cvm", "situacao_cvm", "incluido", "motivo_exclusao", "setor_desconhecido").sort("incluido", "codigo", "ticker")
    reg.write_csv(DADOS / "registro_universo.csv")
    t.drop("cvm_cadastro", "codigo_cvm_486", "cnpj", "cnpj_manual").sort("ticker").write_parquet(DADOS / "tickers_v2.parquet")
    emp.write_parquet(DADOS / "empresas_v2.parquet")

    print(f"papéis encontrados: {t.height} | incluídos: {inc.height} | empresas incluídas: {emp.height}")
    print(t.filter(~pl.col('incluido')).group_by("motivo_exclusao").agg(pl.len().alias("papeis"), pl.col("codigo").n_unique().alias("codigos")).sort("papeis", descending=True))
    print("papéis incluídos sem setor CVM:", inc.filter(pl.col("setor_desconhecido")).height,
          "| empresas:", emp.filter(pl.col("setor_desconhecido")).height)
    sem = t.filter(pl.col("motivo_exclusao") == "emissor_sem_cnpj_identificado")
    print("sem CNPJ (códigos):", sem.select("codigo", "ticker", "nome_pregao", "primeiro_pregao", "ultimo_pregao").sort("primeiro_pregao").head(30))
    registrar("v2_01_universo", [COTAHIST / f"COTAHIST_VISTA_{a}.parquet" for a in range(ANO_INI, ANO_FIM + 1)] +
              [CENSO / "codigos_608.csv", CADASTRO],
              [DADOS / "empresas_v2.parquet", DADOS / "tickers_v2.parquet", DADOS / "registro_universo.csv"],
              {"empresas": emp.height, "papeis_incluidos": inc.height})


if __name__ == "__main__":
    main()
