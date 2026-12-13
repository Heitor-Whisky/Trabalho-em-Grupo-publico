"""Universo v12 (round17): sem o requisito ex post de 5 anos com ITR e DFP; continuam os outros filtros (decisão de 16/10/2026).

Executar da raiz, um passo por vez:
    python data/research/round17/montar_universo_v12.py evidencias   # tabela de evidência e proposta de decisão por companhia
    python data/research/round17/montar_universo_v12.py universo     # com as decisões: seleção, universo e referência v12

Passo "evidencias". Candidatas:
- as 56 companhias da aba de referência (round5/companies_reference, o motivo "Menos de 5 anos com ITR e DFP") que não estão na
  seleção v11.2;
- as companhias do projeto FF3 fora do universo v11.2 (melhorias_20261016/impacto/f_universo_sem_requisito.csv, 75), das
  quais 51 coincidem com as 56.
Evidência de cada uma, sem nada da internet:
- cadastro da CVM (data/raw/cvm/cad/cad_cia_aberta.csv): situação, mercado, categoria, cancelamento, setor e controle;
- documentos originais nas ZIPs anuais locais (índices dfp/itr_cia_aberta_<ano>.csv, versão 1 = original): anos com DFP e com ITR;
- painel do projeto FF3 v2.23 (pasta irmã, só leitura): ticker raiz, meses válidos, primeiro e último mês;
- cache COTAHIST à vista (cotahist_vista_v11_20261004): pregões no lote padrão (BDI 02) dos tickers da raiz.
Proposta de decisão (o pesquisador confirma as que ficam "pendente"):
- incluir: as 56 da aba excluídas só pelos 5 anos (decisão de 16/10);
- excluir com o motivo da aba: as que a aba excluiu por outro motivo (financeira, sem documentos etc.);
- fora da aba: excluir quando há motivo objetivo, o mesmo da aba (estrangeira, sem documentos ITR/DFP, balcão, sem pregão no
  lote padrão desde 2011, categoria B, estreia em 2026 sem maturação possível); senão "pendente" com a evidência.
Saídas nesta pasta: candidatas_v12.csv e evidencias_v12.json.
"""
import json
import sys
import zipfile
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
REFERENCE = ROOT / "data/research/round16/companies_reference_v11_2.parquet"
SELECTION = ROOT / "data/research/round16/selecao_v11_2.parquet"
FF3_OUT = ROOT / "data/audits/melhorias_20261016/impacto/f_universo_sem_requisito.csv"
FF3_PANEL = ROOT.parent / "Trabalho Fama 3 Fatores/ff3_v2_23/dados/painel_amplo_por_empresa.parquet"
CAD = ROOT / "data/raw/cvm/cad/cad_cia_aberta.csv"
COTAHIST = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
ZIPS = [ROOT / "data/research/round3/raw", ROOT / "data/raw/cvm/dfp", ROOT / "data/raw/cvm/itr"]
FIVE_YEARS = "Menos de 5 anos com ITR e DFP"


def document_years():
    """(cd_cvm, kind) -> sorted years with an original (version 1) document, from the index CSV of each local annual ZIP."""
    out = {}
    seen = set()
    for folder in ZIPS:
        for path in sorted(folder.glob("*_cia_aberta_*.zip")):
            kind, year = path.stem.split("_")[0].upper(), path.stem.split("_")[-1]
            if (kind, year) in seen:
                continue
            seen.add((kind, year))
            with zipfile.ZipFile(path) as z:
                index = f"{path.stem}.csv"
                frame = pl.read_csv(z.read(index), separator=";", encoding="latin1", infer_schema_length=0)
            for code in frame.filter(pl.col("VERSAO") == "1")["CD_CVM"].unique().to_list():
                out.setdefault((code.zfill(6), kind), set()).add(year)
    return {k: sorted(v) for k, v in out.items()}, sorted(seen)


def lote_padrao(tickers):
    """ticker raiz (4 letras) -> pregões no BDI 02 e primeiro/último, no cache COTAHIST à vista 2010-2026."""
    roots = sorted({t[:4] for t in tickers if t})
    parts = [pl.scan_parquet(p).filter(pl.col("ticker").str.slice(0, 4).is_in(roots)).select("date", "bdi_code", "ticker").collect()
             for p in sorted(COTAHIST.glob("*.parquet"))]
    frame = pl.concat(parts).with_columns(pl.col("ticker").str.slice(0, 4).alias("raiz"))
    return {r["raiz"]: r for r in frame.group_by("raiz").agg(
        (pl.col("bdi_code") == "02").sum().alias("pregoes_bdi02"), pl.len().alias("pregoes_todos"),
        pl.col("date").filter(pl.col("bdi_code") == "02").min().alias("primeiro_bdi02"),
        pl.col("date").filter(pl.col("bdi_code") == "02").max().alias("ultimo_bdi02")).iter_rows(named=True)}


def evidencias():
    reference = pl.read_parquet(REFERENCE)
    selection = set(pl.read_parquet(SELECTION)["company_id"])
    ff3_out = pl.read_csv(FF3_OUT, infer_schema_length=0)
    ref = reference.select(pl.col("internal_company_id").alias("company_id"), "codigo_cvm", "nome_empresarial", "motivo_exclusao",
                           "setor_atividade_cvm", "tickers_observados", "primeiro_pregao_observado", "ultimo_pregao_observado")
    five = ref.filter((pl.col("motivo_exclusao") == FIVE_YEARS) & ~pl.col("company_id").is_in(list(selection)))
    ids = sorted(set(five["company_id"]) | set(ff3_out["company_id"]))
    panel = pl.scan_parquet(FF3_PANEL).filter(pl.col("company_id").is_in(ids)).select(
        "company_id", "ticker_raiz", "ano_mes", "observacao_mensal_valida").collect()
    ff3 = panel.group_by("company_id").agg(
        pl.col("ticker_raiz").unique().sort().str.join(",").alias("ff3_tickers"),
        pl.col("observacao_mensal_valida").sum().alias("ff3_meses_validos"),
        pl.col("ano_mes").filter(pl.col("observacao_mensal_valida")).min().alias("ff3_primeiro_mes"),
        pl.col("ano_mes").filter(pl.col("observacao_mensal_valida")).max().alias("ff3_ultimo_mes"))
    cad = pl.read_csv(CAD, separator=";", encoding="latin1", infer_schema_length=0).with_columns(
        pl.col("CD_CVM").str.zfill(6).alias("cd")).unique("cd", keep="last")
    docs, zips = document_years()
    rows = []
    tickers = set()
    for cid in ids:
        code = cid.split("_")[-1]
        r = ref.filter(pl.col("company_id") == cid)
        f = ff3.filter(pl.col("company_id") == cid)
        c = cad.filter(pl.col("cd") == code)
        row = {"company_id": cid, "codigo_cvm": code,
               "na_aba": r.height > 0, "motivo_aba": r["motivo_exclusao"][0] if r.height else None,
               "nome": (r["nome_empresarial"][0] if r.height else (c["DENOM_SOCIAL"][0] if c.height else None)),
               "no_ff3_fora_v11_2": cid in set(ff3_out["company_id"]),
               "ff3_tickers": f["ff3_tickers"][0] if f.height else None,
               "ff3_meses_validos": f["ff3_meses_validos"][0] if f.height else 0,
               "ff3_primeiro_mes": f["ff3_primeiro_mes"][0] if f.height else None,
               "ff3_ultimo_mes": f["ff3_ultimo_mes"][0] if f.height else None,
               **{f"cad_{k.lower()}": (c[k][0] if c.height else None) for k in
                  ("SIT", "TP_MERC", "CATEG_REG", "DT_REG", "DT_CANCEL", "MOTIVO_CANCEL", "SETOR_ATIV", "SIT_EMISSOR", "PAIS", "CONTROLE_ACIONARIO")},
               "dfp_anos": ",".join(docs.get((code, "DFP"), [])), "itr_anos": ",".join(docs.get((code, "ITR"), [])),
               "tickers_aba": r["tickers_observados"][0] if r.height else None}
        tickers |= {t.strip() for t in (row["ff3_tickers"] or "").split(",") + (row["tickers_aba"] or "").split(",") if t.strip()}
        rows.append(row)
    lote = lote_padrao(tickers)
    owners = [{"company_id": r["company_id"], "tickers": {t.strip() for t in (r["tickers_observados"] or "").split(",") if t.strip()}}
              for r in ref.iter_rows(named=True) if r["company_id"]]
    for row in rows:
        roots = sorted({t.strip()[:4] for t in (row["ff3_tickers"] or "").split(",") + (row["tickers_aba"] or "").split(",") if t.strip()})
        hits = [lote[x] for x in roots if x in lote]
        row["raizes"] = ",".join(roots)
        row["pregoes_bdi02"] = sum(h["pregoes_bdi02"] for h in hits)
        row["primeiro_bdi02"] = min((h["primeiro_bdi02"] for h in hits if h["primeiro_bdi02"]), default=None)
        row["ultimo_bdi02"] = max((h["ultimo_bdi02"] for h in hits if h["ultimo_bdi02"]), default=None)
        row["anos_dfp"] = len([y for y in row["dfp_anos"].split(",") if y])
        row["anos_itr"] = len([y for y in row["itr_anos"].split(",") if y])
        row["proposta"], row["motivo_proposta"] = propose(row)
        # identidade: tickers da candidata já ligados, na aba, a outra companhia (em geral a sucessora já no universo)
        own = {t.strip() for t in (row["ff3_tickers"] or "").split(",") if t.strip()}
        others = sorted({o["company_id"] for o in owners if o["company_id"] != row["company_id"] and own & o["tickers"]})
        row["tickers_de_outra_companhia_na_aba"] = ",".join(others)
        if row["proposta"] == "pendente":
            row["recomendacao"] = ("excluir: identidade do emissor (tickers ligados na aba a " + ",".join(others) + ")" if others else
                                   "excluir: cancelada antes de 2013, sem maturação possível" if (row["ultimo_bdi02"] or "") < "2013-01-01" else "avaliar")
        else:
            row["recomendacao"] = row["proposta"]
    table = pl.DataFrame(rows, infer_schema_length=None).sort("proposta", "company_id")
    table.write_csv(HERE / "candidatas_v12.csv")
    summary = {"candidatas": table.height, "aba_5_anos_fora_v11_2": five.height, "ff3_fora_v11_2": ff3_out.height,
               "zips_indexadas": len(zips), "por_proposta": dict(table.group_by("proposta").len().sort("proposta").iter_rows())}
    (HERE / "evidencias_v12.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


def propose(row):
    if row["na_aba"]:
        if row["motivo_aba"] == FIVE_YEARS:
            if not row["anos_dfp"] and not row["anos_itr"]:
                return "excluir", "sem DFP nem ITR original nas ZIPs locais"
            return "incluir", "excluída só pelo requisito de 5 anos (decisão de 16/10/2026)"
        return "excluir", "motivo da aba de referência: " + str(row["motivo_aba"])
    if (row["cad_pais"] or "BRASIL").upper() not in ("BRASIL", "") or int(row["codigo_cvm"]) >= 80000:
        return "excluir", "emissor estrangeiro (código CVM da faixa de estrangeiras ou país no cadastro)"
    if not row["anos_dfp"] and not row["anos_itr"]:
        return "excluir", "sem DFP nem ITR original nas ZIPs locais"
    tickers = [t.strip() for t in (row["ff3_tickers"] or "").split(",") if t.strip()]
    if (row["cad_tp_merc"] or "").startswith("BALCÃO") or (tickers and all(t.endswith("B") for t in tickers)):
        return "excluir", "negociação em balcão (fora do lote padrão de bolsa, critério da aba)"
    if row["pregoes_bdi02"] == 0 or (row["ultimo_bdi02"] or "") < "2011-01-01":
        return "excluir", "sem pregão no lote padrão (BDI 02) a partir de 2011 no cache COTAHIST"
    if (row["primeiro_bdi02"] or "") >= "2026-01-01":
        return "excluir", "estreia em 2026: sem formações anteriores para a maturação até a última formação (30/09/2026)"
    if row["cad_categ_reg"] == "Categoria B":
        return "excluir", "categoria B na CVM (sem ações em bolsa)"
    return "pendente", "fora da aba de referência: decisão do pesquisador com a evidência"


# Decisão do pesquisador (D1, 17/10/2026) sobre as pendentes: entram as antecessoras com documentos e ações próprias; cada período
# de ticker fica com um só emissor (janelas_ticker_v12.csv, aplicadas na formação da fase 3).
D1 = {"BR_CVM_018112": ("incluir", "D1 (pesquisador, 17/10/2026): Ambev antiga, DFP e ITR próprios 2011-2013; AMBV3 e AMBV4 até 08/11/2013"),
      "BR_CVM_018350": ("incluir", "D1 (pesquisador, 17/10/2026): AES Tietê SA, DFP e ITR próprios 2011-2015; GETI3 e GETI4 até 30/12/2015"),
      "BR_CVM_022438": ("incluir", "D1 (pesquisador, 17/10/2026): IMC Holdings, DFP e ITR próprios 2011-2014; IMCH3 até 30/03/2015"),
      "BR_CVM_027693": ("excluir", "D1 (pesquisador, 17/10/2026): identidade do emissor; o BRST3 fica com a Brisanet Participações (026085)"),
      "BR_CVM_011320": ("excluir", "D1 (pesquisador, 17/10/2026): identidade do emissor; os TMAR ficam com a Telemar Participações (018678)"),
      "BR_CVM_016730": ("excluir", "D1 (pesquisador, 17/10/2026): cancelada em 21/11/2011, sem maturação possível")}
# Janelas por ISIN (cache COTAHIST, BDI 02), uma por emissor; as sucessoras deixam de herdar o período das antecessoras.
TICKER_WINDOWS = [
    ("BR_CVM_018112", "AMBV3", "BRAMBVACNOR4", "2011-01-03", "2013-11-08"), ("BR_CVM_018112", "AMBV4", "BRAMBVACNPR1", "2011-01-03", "2013-11-08"),
    ("BR_CVM_023264", "ABEV3", "BRABEVACNOR1", "2013-11-11", None),
    ("BR_CVM_018350", "GETI3", "BRGETIACNOR7", "2011-01-03", "2015-12-30"), ("BR_CVM_018350", "GETI4", "BRGETIACNPR4", "2011-01-03", "2015-12-30"),
    ("BR_CVM_022438", "IMCH3", "BRIMCHACNOR4", "2011-03-09", "2015-03-30"),
    ("BR_CVM_023574", "MEAL3", "BRMEALACNOR9", "2015-03-31", None)]
LIMIT = "filing_date_from_stored_CVM_metadata_not_reference_date; no_intraday_timestamp; no_missing_versions_reconstruction"
SUCCESSOR = {"BR_CVM_018112": "BR_CVM_023264", "BR_CVM_018350": "BR_CVM_018970", "BR_CVM_022438": "BR_CVM_023574"}


def universo():
    from marketdata.utils.files import compute_file_sha256
    table = pl.read_csv(HERE / "candidatas_v12.csv", infer_schema_length=0)
    decided = []
    for r in table.iter_rows(named=True):
        decision, motive = D1.get(r["company_id"], (r["proposta"], r["motivo_proposta"]))
        if decision == "pendente":
            raise SystemExit("candidata sem decisão: " + r["company_id"])
        decided.append({**r, "decisao": decision, "motivo_decisao": motive})
    decisions = pl.DataFrame(decided, infer_schema_length=None).sort("decisao", "company_id")
    decisions.write_csv(HERE / "decisoes_v12.csv")
    new = decisions.filter(pl.col("decisao") == "incluir")
    selection = pl.read_parquet(SELECTION)
    universe = pl.read_parquet(ROOT / "data/research/round16/universo_v11_2.parquet")
    reference = pl.read_parquet(REFERENCE)
    cad = pl.read_csv(CAD, separator=";", encoding="latin1", infer_schema_length=0).with_columns(
        pl.col("CD_CVM").str.zfill(6).alias("cd")).unique("cd", keep="last")
    if set(new["company_id"]) & set(selection["company_id"]):
        raise SystemExit("companhia nova já está na seleção v11.2")
    sel_rows, uni_rows, ref_rows = [], [], []
    for r in new.iter_rows(named=True):
        c = cad.filter(pl.col("cd") == r["codigo_cvm"]).row(0, named=True)
        cnpj = "".join(ch for ch in c["CNPJ_CIA"] if ch.isdigit())
        itr = [y for y in (r["itr_anos"] or "").split(",") if y and "2011" <= y <= "2025"]
        dfp = [y for y in (r["dfp_anos"] or "").split(",") if y and "2011" <= y <= "2025"]
        d1 = r["company_id"] in D1
        row = dict(company_id=r["company_id"], external_company_id="CVM" + r["codigo_cvm"], name=c["DENOM_SOCIAL"], itr_years=itr, dfp_years=dfp,
                   minimum_history_met=len(itr) >= 5 and len(dfp) >= 5, company_identity="confirmed",
                   instrument_identity="curated_interval_v12_d1" if d1 else "curated_intervals_only", restricted_accounts_versions=0,
                   price_coverage="within_declared_intervals", dated_original_periods=len(itr) + len(dfp), original_periods=len(itr) + len(dfp),
                   disclosure_limit=LIMIT, included=True,
                   reasons=["new_v12_d1_predecessor_issuer" if d1 else "new_v12_no_five_year_rule"], codigo_cvm=r["codigo_cvm"], cnpj_digits=cnpj)
        sel_rows.append(row)
        uni_rows.append({k: row[k] for k in universe.columns if k in row} | dict(
            review_class="emissor_antecessor_d1" if d1 else "sem_requisito_5_anos", review_decision="incluir", review_reason=r["motivo_decisao"],
            reliable_start=None, reliable_end=None, recovered=False, new_v11=False, review_round15=None, new_v11_2=False))
        if d1:  # fora da aba: registro a partir do cadastro da CVM, no molde da linha da sucessora (como a Smiles na v11.2)
            template = reference.filter(pl.col("internal_company_id") == SUCCESSOR[r["company_id"]]).row(0, named=True)
            tickers = sorted(w[1] for w in TICKER_WINDOWS if w[0] == r["company_id"])
            ref_rows.append(dict(template, cnpj=c["CNPJ_CIA"], cnpj_digits=cnpj, codigo_cvm=r["codigo_cvm"], nome_empresarial=c["DENOM_SOCIAL"],
                                 nome_anterior_cvm=None, tickers_observados=", ".join(tickers), quantidade_tickers=len(tickers),
                                 situacao_registro_cvm="Cancelada", external_company_id="CVM" + r["codigo_cvm"], internal_company_id=r["company_id"],
                                 resolved_cvm_code=r["codigo_cvm"], reference_row_id="v12_d1_" + r["codigo_cvm"], reconciliation_rule="supplement_v12_d1",
                                 reconciliation_status="confirmed", reconciliation_note="Complemento da v12 (D1); a planilha de referência não foi editada",
                                 selected=True, source_sheet="supplement_v12", motivo_exclusao=None))
    sel = pl.concat([selection, pl.DataFrame(sel_rows, schema=selection.schema)]).sort("company_id")
    uni = pl.concat([universe.with_columns(pl.lit(False).alias("new_v12")),
                     pl.DataFrame([u | {"new_v12": True} for u in uni_rows], schema={**universe.schema, "new_v12": pl.Boolean})]).sort("company_id")
    ref = pl.concat([reference, pl.DataFrame(ref_rows, schema=reference.schema)], how="vertical_relaxed")
    windows = pl.DataFrame(TICKER_WINDOWS, schema=["company_id", "ticker", "isin", "valid_from", "valid_to"], orient="row")
    for name, frame in (("selecao_v12", sel), ("universo_v12", uni), ("companies_reference_v12", ref)):
        frame.write_parquet(HERE / f"{name}.parquet")
    windows.write_csv(HERE / "janelas_ticker_v12.csv")
    manifest = {"linhas": {"selecao": sel.height, "universo": uni.height, "referencia": ref.height},
                "novas": new.height, "novas_d1": len([c for c in D1 if D1[c][0] == "incluir"]),
                "decisoes": dict(decisions.group_by("decisao").len().iter_rows()),
                "saidas": {p.name: compute_file_sha256(p) for p in [HERE / "selecao_v12.parquet", HERE / "universo_v12.parquet",
                                                                    HERE / "companies_reference_v12.parquet", HERE / "decisoes_v12.csv",
                                                                    HERE / "janelas_ticker_v12.csv"]},
                "insumos": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [SELECTION, REFERENCE, ROOT / "data/research/round16/universo_v11_2.parquet", CAD]}}
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "saidas"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"evidencias": evidencias, "universo": universo}[sys.argv[1]]()
