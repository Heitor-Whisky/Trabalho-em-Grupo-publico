"""E9h (c): amostra de 10 blocos conferida contra os arquivos dos documentos nos dados abertos da CVM (zips de ITR e DFP, dado não confiável,
só lido). Para cada bloco: no documento do comparativo, as linhas da coluna comparativa da janela (quantas, quantas não zero) e a versão que o
zip guarda; no documento do próprio período, as linhas da coluna do exercício (quantas não zero). O zip guarda só a última versão de cada
documento: quando a versão do bloco não é a do zip, diz.
Uso: python e9h_amostra.py <dir_scripts_e9> <dir_e9h> <saida>"""
import sys
from pathlib import Path
import polars as pl
sys.path.insert(0, sys.argv[1])
from zips_cvm import ler  # noqa: E402
c = pl.col
e9h, saida = Path(sys.argv[2]), Path(sys.argv[3])
AMOSTRA = [("BR_CVM_020540", "14734", "BPP", "true"), ("BR_CVM_020540", "12778", "BPA", "true"), ("BR_CVM_011207", "36118", "DRE", "false"),
           ("BR_CVM_021393", "124728", "BPA", "true"), ("BR_CVM_022128", "7932", "BPP", "true"), ("BR_CVM_024929", "119130", "DFC_MI", "true"),
           ("BR_CVM_011762", "49704", "DRE", "true"), ("BR_CVM_003549", "121187", "DFC_MI", "false"), ("BR_CVM_025640", "103437", "DFC_MI", "false"),
           ("BR_CVM_027650", "148369", "DVA", "false")]
h = pl.read_csv(e9h / "e9h_linhas.csv", infer_schema_length=0)
docs = pl.concat([pl.read_parquet(Path("C:/motor_execucoes/vivo_rodada5/insumos") / f) for f in ("documents_v16.parquet", "documents_v16_reapresentado.parquet")],
                 how="diagonal_relaxed").select(c("document_id").cast(pl.String), "document_type", c("reference_date").cast(pl.String).str.slice(0, 10),
                                                c("filing_version").cast(pl.Int64)).unique()
out = []
for cid, doc, st, con in AMOSTRA:
    b = h.filter((c("company_id") == cid) & (c("document_id") == doc) & (c("statement_type") == st) & (c("consolidated") == con))
    for (ini, fim), g in b.group_by("start_date", "end_date"):
        r = g.row(0, named=True)
        cd = int(cid[7:])
        base = "con" if con == "true" else "ind"
        def bloco(document_id, ordem, ini=ini, fim=fim):
            m = docs.filter(c("document_id") == document_id)
            if not m.height:
                m = docs.filter(c("document_id") == document_id)
            t, ref = (m["document_type"][0], m["reference_date"][0]) if m.height else (None, None)
            if t is None:
                return None, None, None, None
            z = ler(t.lower(), int(ref[:4]), st, {cd}, base)
            if not z.height:
                return 0, 0, None, None
            z = z.filter((c("DT_REFER") == ref) & (c("DT_FIM_EXERC") == fim) & c("ORDEM_EXERC").str.contains("PEN" if ordem == "PEN" else "LTIMO"))
            if ini:
                z = z.filter(c("DT_INI_EXERC") == ini)
            if "COLUNA_DF" in z.columns:
                z = z.filter(c("COLUNA_DF").is_null() | (c("COLUNA_DF") == ""))
            z = z.filter(~c("CD_CONTA").str.starts_with("3.99"))
            return z.height, z.filter(c("valor") != 0).height, (",".join(sorted(z["VERSAO"].unique().to_list())) if z.height else None), (z["zip"][0] if z.height else None)
        n, nz, ver, zp = bloco(doc, "PEN")
        n2, nz2, ver2, zp2 = bloco(r["proprio_documento"], "ULT")
        out.append({"company_id": cid, "documento": doc, "versao_bloco": r["filing_version"], "demonstracao": st, "consolidado": con, "janela": f"{ini or ''}..{fim}",
                    "linhas_bloco_e9h": int(r["bloco_linhas"]), "zip": zp, "versao_no_zip": ver, "linhas_zip": n, "nao_zero_zip": nz,
                    "proprio": f"{r['proprio_documento']} v{r['proprio_versao']}", "proprio_versao_no_zip": ver2, "proprio_linhas_zip": n2, "proprio_nao_zero_zip": nz2,
                    "proprio_conta": r["proprio_conta"], "proprio_valor": r["proprio_valor"], "so_arredondamento": r["so_arredondamento"]})
o = pl.DataFrame(out).sort("company_id", "documento", "janela")
o.write_csv(saida / "amostra_10_blocos.csv")
pl.Config.set_tbl_rows(50); pl.Config.set_tbl_width_chars(300)
print(o)
