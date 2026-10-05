def ler_documentos(fontes: dict) -> pl.DataFrame:
    """Anos com ITR e com DFP por CNPJ (índices dos arquivos anuais da CVM já baixados no projeto)."""
    linhas = []
    for tipo in ("itr", "dfp"):
        for ano in ANOS:
            p = next((q for q in (ROOT / f"data/research/round3/raw/{tipo}_cia_aberta_{ano}.zip",
                                  ROOT / f"data/raw/cvm/{tipo}/{tipo}_cia_aberta_{ano}.zip") if q.exists()), None)
            if p is None:
                fontes["documentos_ausentes"].append(f"{tipo}_{ano}")
                continue
            meta = p.with_name(p.name + ".download.json")
            esperado = json.loads(meta.read_text(encoding="utf8"))["sha256"] if meta.exists() else None
            fontes["documentos"].append(conferir(p, esperado, meta.name if esperado else ""))
            with zipfile.ZipFile(p) as z:
                d = pl.read_csv(io.BytesIO(z.read(f"{tipo}_cia_aberta_{ano}.csv")), separator=";", encoding="latin1",
                                infer_schema_length=0, quote_char=None, columns=["CNPJ_CIA", "CD_CVM"])
            linhas.append(d.with_columns(pl.lit(tipo).alias("tipo"), pl.lit(ano).alias("ano")))
    d = pl.concat(linhas).with_columns(pl.col("CNPJ_CIA").str.replace_all(r"\D", "").alias("cnpj"))
    return (d.group_by("cnpj").agg(pl.col("ano").filter(pl.col("tipo") == "itr").n_unique().alias("anos_itr"),
                                   pl.col("ano").filter(pl.col("tipo") == "dfp").n_unique().alias("anos_dfp")))


def main() -> None:
    fontes: dict = {"cotahist": [], "fca": [], "documentos": [], "documentos_ausentes": []}
    lote, outros_bdi = ler_cotahist(fontes)
    empresas, tickers_ref, eventos = ler_planilha()
    fontes["planilha"] = conferir(PLANILHA, None, "")
    fontes["referencia_486"] = conferir(REF486, None, "")
    ref486 = pl.read_csv(REF486, infer_schema_length=0)
    if set(ref486["codigo_cvm"]) != set(empresas["codigo_cvm"]) or ref486.height != 486:
        raise SystemExit("486 da planilha diferente do resumo atual")
    vm, ger = ler_fca(fontes)
    cad, est = ler_cadastros(fontes)
    docs = ler_documentos(fontes)

    dig = lambda c: pl.col(c).str.replace_all(r"\D", "").alias("cnpj")  # noqa: E731
    cad, est = cad.with_columns(dig("CNPJ_CIA")), est.with_columns(dig("CNPJ"))
    ger, vm = ger.with_columns(dig("CNPJ_Companhia")), vm.with_columns(dig("CNPJ_Companhia"))
    empresas = empresas.with_columns(pl.col("cnpj_digits").alias("cnpj"))
    ref_cnpj = dict(empresas.select("codigo_cvm", "cnpj").iter_rows())
    cnpjs_486 = set(ref_cnpj.values())
    info486 = {r["codigo_cvm"]: r for r in ref486.iter_rows(named=True)}

    lote = lote.with_columns(pl.col("ticker").str.slice(0, 4).alias("raiz"),
                             pl.col("date").str.slice(0, 4).cast(pl.Int32).alias("ano"))
    raizes = sorted(lote["raiz"].unique())
    assert len(raizes) == 608, len(raizes)
    assert lote.filter(pl.col("isin").str.slice(2, 4) != pl.col("raiz")).is_empty()

    # ---------- cadastro por CNPJ: janela de registro, nomes, setor ----------
    cad_all = pl.concat([
        cad.select("cnpj", "CD_CVM", "DENOM_SOCIAL", "DENOM_COMERC", "DT_REG", "DT_CANCEL", "SIT", "SETOR_ATIV",
                   pl.lit("aberta").alias("cadastro")),
        est.select("cnpj", "CD_CVM", "DENOM_SOCIAL", "DENOM_COMERC", "DT_REG", "DT_CANCEL", "SIT", "SETOR_ATIV",
                   pl.lit("estrangeira").alias("cadastro"))])
    janela = {}
    for cnpj, g in cad_all.group_by("cnpj"):
        ativos = g.filter(pl.col("SIT") != "CANCELADA").height > 0
        janela[cnpj[0]] = (g["DT_REG"].drop_nulls().min(), None if ativos else g["DT_CANCEL"].drop_nulls().max())
    nomes: dict[str, set[str]] = {}

    def add(cnpj, *ns):
        for n in ns:
            if n:
                nomes.setdefault(cnpj, set()).add(n)

    for r in cad_all.select("cnpj", "DENOM_SOCIAL", "DENOM_COMERC").iter_rows():
        add(*r)
    for cnpj, n1, n2, web in ger.select("cnpj", "Nome_Empresarial", "Nome_Empresarial_Anterior", "Pagina_Web").iter_rows():
        dom = re.sub(r"^(https?://)?(www\.)?", "", (web or "").lower()).split(".")[0] if web else None
        add(cnpj, n1, n2, dom.upper() if dom else None)
    for r in vm.select("cnpj", "Nome_Empresarial").iter_rows():
        add(*r)
    for r in empresas.select("cnpj", "nome_empresarial", "nome_anterior_cvm").iter_rows():
        add(*r)
    cnpj_cvm: dict[str, set[str]] = {}
    for cnpj, cvm in pl.concat([cad_all.select("cnpj", pl.col("CD_CVM").alias("cvm")),
                                ger.select("cnpj", pl.col("Codigo_CVM").alias("cvm"))]).unique().iter_rows():
        cnpj_cvm.setdefault(cnpj, set()).add(cvm)
    cvm_cnpj = {cvm: cnpj for cnpj, cvms in cnpj_cvm.items() for cvm in cvms}
    cvm_cnpj.update(ref_cnpj)
    setor = {c: s for c, s in cad_all.sort("DT_REG").select("cnpj", "SETOR_ATIV").iter_rows() if s}
    for c, s in ger.sort("ano_fca").select("cnpj", "Setor_Atividade").iter_rows():
        if s and c not in setor:
            setor[c] = s
    razao = {c: n for c, n in cad_all.sort("DT_REG").select("cnpj", "DENOM_SOCIAL").iter_rows()}
    cadastro_tipo = dict(cad_all.select("cnpj", "cadastro").unique(subset="cnpj", keep="first").iter_rows())

    # ---------- FCA: ticker -> CNPJs ----------
    fca_t = (vm.filter(pl.col("ticker").is_not_null() & (pl.col("ticker") != ""))
             .group_by("ticker").agg(pl.col("cnpj").unique().sort().alias("cnpj_fca"),
                                     pl.col("ano_fca").min().alias("fca_primeiro_ano")))
    fca_map = {t: list(c) for t, c, _ in fca_t.iter_rows()}

    # ---------- planilha: cada pregão -> companhia pelo intervalo da aba Tickers ----------
    iv = tickers_ref.select("ticker", "codigo_cvm", "primeiro_pregao", "ultimo_pregao", "metodo_mapeamento")
    atrib = (lote.join(iv.select("ticker", "codigo_cvm", "primeiro_pregao", "ultimo_pregao"), on="ticker", how="left")
             .with_columns(pl.when((pl.col("date") >= pl.col("primeiro_pregao").str.slice(0, 10))
                                   & (pl.col("date") <= pl.col("ultimo_pregao").str.slice(0, 10)))
                           .then(pl.col("codigo_cvm")).alias("cvm_ref"))
             .group_by("date", "ticker", "isin", "short_name", "share_spec", "raiz", "ano")
             .agg(pl.col("cvm_ref").drop_nulls().unique().alias("cvms")))
    if not atrib.filter(pl.col("cvms").list.len() > 1).is_empty():
        raise SystemExit("pregões com mais de uma companhia na planilha")
    atrib = atrib.with_columns(pl.col("cvms").list.first().alias("cvm_ref")).drop("cvms")
    assert atrib.height == lote.select("date", "ticker").unique().height

    # ---------- conferência por (papel, companhia da planilha) ----------
    jan_ref = pl.DataFrame([{"cvm_ref": c, "reg_ini": janela.get(ref_cnpj[c], (None, None))[0],
                             "reg_fim": janela.get(ref_cnpj[c], (None, None))[1]} for c in ref_cnpj],
                           schema={"cvm_ref": pl.String, "reg_ini": pl.String, "reg_fim": pl.String})
    papel = (atrib.join(jan_ref, on="cvm_ref", how="left")
             .group_by("ticker", "cvm_ref")
             .agg(pl.col("raiz").first(), pl.col("date").n_unique().alias("pregoes"),
                  pl.col("date").min().alias("primeiro"), pl.col("date").max().alias("ultimo"),
                  pl.col("short_name").unique().sort().alias("nomes_curtos"),
                  pl.col("isin").unique().sort().str.join(" | ").alias("isins"),
                  (pl.col("date") < pl.col("reg_ini")).sum().alias("pregoes_antes_registro"),
                  (pl.col("date") > pl.col("reg_fim")).sum().alias("pregoes_apos_cancelamento"),
                  pl.col("reg_ini").first(), pl.col("reg_fim").first())
             .join(iv.group_by("ticker", "codigo_cvm").agg(pl.col("metodo_mapeamento").unique().sort().str.join(","))
                   .rename({"codigo_cvm": "cvm_ref"}), on=["ticker", "cvm_ref"], how="left")
             .sort("ticker", "primeiro"))
    linhas = []
    for r in papel.iter_rows(named=True):
        cvm, cnpj = r["cvm_ref"], ref_cnpj.get(r["cvm_ref"])
        fca = fca_map.get(r["ticker"], [])
        score = max((nome_confere(n, sorted(nomes.get(cnpj, []))) for n in r["nomes_curtos"]), default=0.0) if cnpj else 0.0
        if cvm is None:
            conf = "sem_vinculo_na_planilha"
        elif fca and cnpj in fca:
            conf = "fca_confirma"
        elif fca:
            conf = "fca_diverge"
        elif score >= 0.5:
            conf = "nome_confirma"
        elif r["ticker"] in REVISAO_MANUAL:
            conf = "revisao_manual_confirma"
        else:
            conf = "nao_confirmado"
        linhas.append({**r, "cnpj_ref": cnpj, "cnpj_fca": " | ".join(fca) or None, "score_nome": round(score, 2),
                       "conferencia": conf, "nomes_curtos": " | ".join(r["nomes_curtos"]),
                       "revisao_manual": REVISAO_MANUAL.get(r["ticker"])})
    papel = pl.DataFrame(linhas, infer_schema_length=None)
    return locals()


if __name__ == "__main__":
    main()
