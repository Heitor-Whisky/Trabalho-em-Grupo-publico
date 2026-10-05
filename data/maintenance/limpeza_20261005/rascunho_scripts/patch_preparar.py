p = 'data/audits/v11_20261004/preparar_v11.py'
s = open(p, encoding='utf8').read()


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:100]
    s = s.replace(a, b)


rep('''DIRS = {"2011_2025": ROUND15 / "contabil_2011_2025", "dfp_2010": ROUND15 / "contabil_dfp_2010", "itr_2026": ROUND15 / "contabil_itr_2026"}
''', '''DIRS = {"2011_2025": ROUND15 / "contabil_2011_2025", "dfp_2010": ROUND15 / "contabil_dfp_2010", "itr_2026": ROUND15 / "contabil_itr_2026"}
FICTOR = "BR_CVM_015423"  # E12: Atom/Fictor, recovered for 2020-06-30..2024-12-10 (company_periods in the didactic base)
FICTOR_DIRS = {f"fictor_{g}": ROUND15 / f"contabil_fictor_{g}" for g in DIRS}
ALL_DIRS = DIRS | FICTOR_DIRS
E06 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E06_escopo_tenda_rni_schulz"
# E06 (b) and (c), verified: the documents inventory is corrected only in these three documents.
TENDA_DROP = "BR_CVM_021148|DFP|2023-03-31|1|125703"  # the Tenda 1Q23 ITR filed again as a DFP (same values; the ITR 125713 stays)
ECONOMIC_STARTS = {"BR_CVM_020451|DFP|2018-12-31|1|81209": ["2017-01-01", "2018-01-01"],  # RNI: comparative year starts in January
                   "BR_CVM_014664|DFP|2019-12-31|1|91218": ["2018-01-01", "2019-01-01"]}  # Schulz
''')

rep('''V10F = ROOT / "data/audits/v10f_20261002"
''', '''def fictor():
    """E12: the 2011-2025 rows of Atom/Fictor are its round5/canonical rows (round5 released = canonical filtered by the released
    companies, checked here on the GATE companies; the company was only not released); DFP 2010 and ITR 2026 come from the same
    archives and with the same checks as the 32. Outputs: data/research/round15/contabil_fictor_*/accounting_released."""
    receipt = {"companhia": FICTOR, "conferencia": {}, "linhas": {}}

    def write(target, part):
        if target.exists() and not pl.read_parquet(target).sort("canonical_id").equals(part.sort("canonical_id")):
            raise ValueError(f"{target} existe com conteúdo diferente")
        if not target.exists():
            atomic_write_parquet(target, part)

    for path in sorted((ROUND5 / "canonical").glob("*.parquet")):
        released = pl.read_parquet(ROUND5 / "accounting_released" / path.name)
        canonical = pl.read_parquet(path).select(released.columns)
        same = (canonical.filter(pl.col("company_id").is_in(GATE)).sort("canonical_id")
                .equals(released.filter(pl.col("company_id").is_in(GATE)).sort("canonical_id")))
        receipt["conferencia"][path.name] = dict(identicas=same)
        if not same:
            raise ValueError(f"{path.name}: a liberação do round5 não é um filtro do canonical")
        part = canonical.filter(pl.col("company_id") == FICTOR)
        receipt["linhas"][path.name] = part.height
        if part.height:
            write(FICTOR_DIRS["fictor_2011_2025"] / "accounting_released" / path.name, part)
        log(path.name, part.height)
    ref = reference({FICTOR} | set(GATE))
    for kind, year, group, frozen in [("dfp", 2010, "fictor_dfp_2010", ROUND12 / "accounting_released/dfp_2010.parquet"),
                                      ("itr", 2026, "fictor_itr_2026", ROUND13 / "accounting_released/itr_2026.parquet")]:
        name, path = f"{kind}_{year}.parquet", archive(kind, year)
        canonical = treat(path, kind, year, ref, f"{year}-01-01", f"{year}-12-31")
        old = pl.read_parquet(frozen).filter(pl.col("company_id").is_in(GATE))
        same = canonical.filter(pl.col("company_id").is_in(GATE)).select(old.columns).sort("canonical_id").equals(old.sort("canonical_id"))
        receipt["conferencia"][name] = dict(linhas=old.height, identicas=same, arquivo=str(path.relative_to(ROOT)), sha256=compute_file_sha256(path))
        if not same:
            raise ValueError(f"{name}: o método de hoje não reproduz o congelado para as companhias da conferência")
        part = canonical.filter(pl.col("company_id") == FICTOR)
        receipt["linhas"][name] = part.height
        if part.height:
            write(FICTOR_DIRS[group] / "accounting_released" / name, part)
        log(name, part.height)
    (OUT / "fictor_v11.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf8")


V10F = ROOT / "data/audits/v10f_20261002"
''')

rep('''    ids = sorted({c for f in DIRS.values() for p in (f / "accounting_released").glob("*.parquet")
                  for c in pl.read_parquet(p, columns=["company_id"])["company_id"].unique().to_list()})
    receipt = {"companhias": ids, "conferencia": {}, "projecao": {}}''', '''    ids = sorted({c for f in ALL_DIRS.values() for p in (f / "accounting_released").glob("*.parquet")
                  for c in pl.read_parquet(p, columns=["company_id"])["company_id"].unique().to_list()})
    receipt = {"companhias": ids, "conferencia": {}, "projecao": {}}''')
rep('''    for name, folder in DIRS.items():
        for f in ["delivery_manifest.json"]:''', '''    for name, folder in ALL_DIRS.items():
        for f in ["delivery_manifest.json"]:''')
rep('''    groups += [sorted((DIRS[g] / "accounting_released").glob("*.parquet")) for g in DIRS]''',
    '''    groups += [sorted((ALL_DIRS[g] / "accounting_released").glob("*.parquet")) for g in ALL_DIRS]''')
rep('''        new = [project(DIRS[g], stage, g)[0].select(old.columns) for g in ["2011_2025", "dfp_2010", "itr_2026"]]
        merged = pl.concat([old] + new, how="vertical_relaxed")
        if merged.schema != old.schema or not merged.head(old.height).equals(old) or merged["canonical_id"].is_duplicated().any():
            raise ValueError(f"{stage['name']}: linhas da v10g alteradas ou canonical_id repetido")''', '''        new = [project(ALL_DIRS[g], stage, g)[0].select(old.columns) for g in ALL_DIRS]
        kept = old.filter(pl.col("document_key") != TENDA_DROP)  # E06 (b): the only v10g rows removed
        merged = pl.concat([kept] + new, how="vertical_relaxed")
        if merged.schema != old.schema or not merged.head(kept.height).equals(kept) or merged["canonical_id"].is_duplicated().any():
            raise ValueError(f"{stage['name']}: linhas da v10g alteradas ou canonical_id repetido")''')
rep('''        receipt["etapas"][stage["name"]] = dict(linhas_v10g=old.height, anexadas=merged.height - old.height, sha256=compute_file_sha256(target))
        log(stage["name"], "+", merged.height - old.height)''', '''        receipt["etapas"][stage["name"]] = dict(linhas_v10g=old.height, retiradas_e06=old.height - kept.height, anexadas=merged.height - kept.height,
                                                sha256=compute_file_sha256(target))
        log(stage["name"], "-", old.height - kept.height, "+", merged.height - kept.height)''')
rep('''    docs_new = pl.concat([project(DIRS[g], basic, g)[1].select(documents.columns).cast(documents.schema) for g in ["2011_2025", "dfp_2010", "itr_2026"]]) \\
        .sort("company_id", "reference_date", "filing_version", maintain_order=True)
    merged_docs = pl.concat([documents, docs_new])
    if merged_docs["document_key"].is_duplicated().any() or not merged_docs.head(documents.height).equals(documents) or set(docs_new["company_id"]) != set(ids):''',
    '''    docs_new = pl.concat([project(ALL_DIRS[g], basic, g)[1].select(documents.columns).cast(documents.schema) for g in ALL_DIRS]) \\
        .sort("company_id", "reference_date", "filing_version", maintain_order=True)
    corrected = correct_documents(documents)
    merged_docs = pl.concat([corrected, docs_new])
    if merged_docs["document_key"].is_duplicated().any() or not merged_docs.head(corrected.height).equals(corrected) or set(docs_new["company_id"]) != set(ids):''')
rep('''    receipt.update(documentos_anexados=docs_new.height)''',
    '''    receipt.update(documentos_anexados=docs_new.height, documentos_retirados_e06=documents.height - corrected.height,
                   documentos_corrigidos_e06=len(ECONOMIC_STARTS))''')
rep('''    added = controls_for([pl.concat([pl.read_parquet(p) for p in sorted((g / "accounting_released").glob("*.parquet"))]) for g in DIRS.values()],''',
    '''    added = controls_for([pl.concat([pl.read_parquet(p) for p in sorted((g / "accounting_released").glob("*.parquet"))]) for g in ALL_DIRS.values()],''')
rep('''    replacements |= stage_configs
    selection = ROUND15 / "selecao_v11.parquet"''', '''    replacements |= stage_configs
    scope_v11 = OUT / "scope_policy_v11.json"  # montar_catalogos.py: v1 plus the E06 (a) documented consolidated absences
    scope_v1 = json.loads((PERF / "configs/run_pit_pit_completa.json").read_text(encoding="utf8"))["scope_policy"]
    replacements[scope_v1] = str(scope_v11)
    receipt.update(escopo=str(scope_v11.relative_to(ROOT)), escopo_sha256=compute_file_sha256(scope_v11))
    selection = ROUND15 / "selecao_v11.parquet"''')
rep('''        allowed = {"output", "selection", "documents"} | {k for k in changed_keys if k.startswith("stages[") and k.endswith((".config", ".accounts"))}''',
    '''        allowed = {"output", "selection", "documents", "scope_policy"} | {k for k in changed_keys if k.startswith("stages[") and k.endswith((".config", ".accounts"))}''')
rep('''def anexos():''', '''def correct_documents(documents):
    """E06 (b, c): the v10g inventory without the Tenda DFP 125703 and with the economic_starts of the RNI and Schulz DFPs; every
    other row intact. The record goes to documentos_corrigidos_v11.csv."""
    keys = [TENDA_DROP, *ECONOMIC_STARTS]
    found = documents.filter(pl.col("document_key").is_in(keys))
    if found.height != len(keys):
        raise ValueError("documento corrigido pelo E06 ausente do inventário")
    v = {i["id"]: i for i in json.loads((E06 / "verificacao.json").read_text("utf8"))["itens"]}
    ids = {TENDA_DROP: "E06-b-tenda-125703", **{k: "E06-c-" + k.rsplit("|", 1)[1] for k in ECONOMIC_STARTS}}
    if any(v[i]["decisao_final"] != "corrigir" or v[i]["veredito"] not in ("confirmado", "corrigido") for i in ids.values()):
        raise ValueError("E06: correção de inventário sem veredito para corrigir")
    starts = pl.DataFrame({"document_key": list(ECONOMIC_STARTS), "_starts": list(ECONOMIC_STARTS.values())},
                          schema={"document_key": pl.String, "_starts": documents.schema["economic_starts"]})
    out = (documents.filter(pl.col("document_key") != TENDA_DROP).join(starts, on="document_key", how="left", maintain_order="left")
           .with_columns(pl.coalesce("_starts", "economic_starts").alias("economic_starts")).drop("_starts").select(documents.columns))
    changed = out.join(documents, on="document_key", suffix="_v10g").filter(pl.any_horizontal(
        [pl.col(c).ne_missing(pl.col(c + "_v10g")) for c in documents.columns if c != "document_key"]))
    if sorted(changed["document_key"].to_list()) != sorted(ECONOMIC_STARTS) or out.height != documents.height - 1:
        raise ValueError(f"correção de inventário mudou outros documentos: {changed['document_key'].to_list()}")
    old = dict(zip(found["document_key"], found["economic_starts"].to_list()))
    record = [dict(document_key=TENDA_DROP, acao="retirado", antes="DFP com referência 2023-03-31 (ITR do 1T23 reenviado como DFP)", depois="",
                   evidencia=v[ids[TENDA_DROP]]["valor_final"][:600], evidence_available_date="2023-05-03")]
    record += [dict(document_key=k, acao="economic_starts", antes=",".join(old[k]), depois=",".join(s), evidencia=v[ids[k]]["valor_final"][:600],
                    evidence_available_date=documents.filter(pl.col("document_key") == k)["filing_date"][0]) for k, s in ECONOMIC_STARTS.items()]
    pl.DataFrame(record).write_csv(OUT / "documentos_corrigidos_v11.csv")
    return out


def anexos():''')
rep('''    {"fontes": fontes, "projecao": projecao, "anexos": anexos}[sys.argv[1]]()''',
    '''    {"fontes": fontes, "fictor": fictor, "projecao": projecao, "anexos": anexos}[sys.argv[1]]()''')
open(p, 'w', encoding='utf8', newline='').write(s)
print("ok")
