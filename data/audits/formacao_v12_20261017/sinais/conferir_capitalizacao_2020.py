"""Conferência da capitalização documental do FF3 (variante contemporânea, congelada) contra a composição do capital dos dados abertos
da CVM, de 2020 em diante (decisão 1 do pesquisador, 16/10/2026).

Executar da raiz: python data/audits/formacao_v12_20261017/sinais/conferir_capitalizacao_2020.py
Entradas:
- data/research/ff3_capitalizacao_20261016/capitalizacao_documental_contemporanea.parquet (linhas mensais; por classe ON e PN: documento
  doc_*, versão versao_*, tipo tipo_doc_*, ações emitidas emitidas_*, em tesouraria tes_*, a marca escala_x1000_*, a base do
  documento base_documento_* e o número de eventos em ações n_eventos_*, de fluxos de emissão n_fluxos_* e de conversões n_conversoes_* entre o documento e o mês);
- composição do capital dos ZIPs locais da CVM, DFP e ITR de 2020 a 2026 (o mesmo leitor de marketdata/sources/cvm/parser_shares.py:
  arquivo *_composicao_capital_*.csv, ligado ao ID_DOC e ao CD_CVM pelo arquivo principal do ZIP).
Regra: para cada documento DFP ou ITR usado pelo FF3 numa classe (company_id, ID_DOC), compara as ações emitidas e em tesouraria da classe
com as do documento nos dados abertos, na escala que o FF3 aplicou (×1000 quando escala_x1000_*). Como os dados abertos guardam só a
versão sobrevivente de cada documento, a versão do FF3 pode não estar lá: a comparação usa o documento e registra se a versão é a mesma.
Classes: ON contra QT_ACAO_ORDIN_*; PN (total das preferenciais) contra QT_ACAO_PREF_*.
Uma linha por documento, classe e valor usado pelo FF3 (o mesmo documento pode servir meses com e sem evento no intervalo).
Situações: igual (diferença relativa até 1e-6), escala (difere por ×1000 exato), diferente, sem_documento_nos_dados_abertos. Cada diferença
é ajuste_por_evento_no_ff3 (há evento em ações, fluxo de emissão ou conversão entre o documento e o mês, ou o documento não é
sem_evento_no_intervalo) ou
sem_evento_registrado.
Saídas (nesta pasta): conferencia_capitalizacao_2020.csv (uma linha por documento e classe), conferencia_capitalizacao_2020.json.
"""
import glob
import io
import json
import zipfile
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
CAP = ROOT / "data/research/ff3_capitalizacao_20261016/capitalizacao_documental_contemporanea.parquet"
YEARS = range(2020, 2027)
TOLERANCE = 1e-6


def zips():
    found = {}
    for kind in ("dfp", "itr"):
        for year in YEARS:
            for p in sorted(glob.glob(str(ROOT / f"data/**/{kind}_cia_aberta_{year}.zip"), recursive=True)):
                found.setdefault((kind, year), Path(p))
    return found


def composition(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        comp = [n for n in names if "composicao_capital" in n.lower()]
        if not comp:
            return None
        main = path.stem + ".csv"
        c = pl.read_csv(io.BytesIO(z.read(comp[0])), separator=";", encoding="latin1", infer_schema=False)
        m = pl.read_csv(io.BytesIO(z.read(main)), separator=";", encoding="latin1", infer_schema=False).select("CNPJ_CIA", "DT_REFER", "VERSAO", "CD_CVM", "ID_DOC")
    num = lambda col: pl.col(col).cast(pl.Float64)
    return (c.join(m, on=["CNPJ_CIA", "DT_REFER", "VERSAO"], how="left")
            .select(("BR_CVM_" + pl.col("CD_CVM").str.zfill(6)).alias("company_id"), pl.col("ID_DOC").alias("doc"), pl.col("VERSAO").cast(pl.Int64).alias("versao_cvm"),
                    pl.col("DT_REFER").alias("dt_refer"), num("QT_ACAO_ORDIN_CAP_INTEGR").alias("emitidas_ON_cvm"), num("QT_ACAO_ORDIN_TESOURO").alias("tes_ON_cvm"),
                    num("QT_ACAO_PREF_CAP_INTEGR").alias("emitidas_PN_cvm"), num("QT_ACAO_PREF_TESOURO").alias("tes_PN_cvm"), pl.lit(path.name).alias("arquivo")))


def state(ff3, cvm):
    if cvm is None:
        return "sem_documento_nos_dados_abertos"
    if ff3 is None:
        return "sem_valor_no_ff3"
    if abs(ff3 - cvm) <= TOLERANCE * max(abs(ff3), abs(cvm), 1.0):
        return "igual"
    if cvm and abs(ff3 - 1000 * cvm) <= TOLERANCE * abs(ff3) or ff3 and abs(1000 * ff3 - cvm) <= TOLERANCE * abs(cvm):
        return "escala"
    return "diferente"


def main():
    files = zips()
    parts = [x for x in (composition(p) for p in files.values()) if x is not None]
    cvm = pl.concat(parts).unique(["company_id", "doc"], keep="last")
    cap = pl.read_parquet(CAP).filter((pl.col("finalidade") == "mensal") & (pl.col("ano_mes") >= "2020-01"))
    rows = []
    for cls in ("ON", "PN"):
        used = (cap.filter(pl.col(f"tipo_doc_{cls}").is_in(["DFP", "ITR"]))
                .group_by("company_id", pl.col(f"doc_{cls}").alias("doc"), pl.col(f"emitidas_{cls}").alias("emitidas_ff3"), pl.col(f"tes_{cls}").alias("tes_ff3"))
                .agg(pl.col(f"versao_{cls}").first().alias("versao_ff3"), pl.col(f"tipo_doc_{cls}").first().alias("tipo"), pl.col(f"ref_{cls}").first().alias("ref"),
                     pl.col(f"base_documento_{cls}").unique().sort().str.join("|").alias("base_documento"),
                     pl.col(f"n_eventos_{cls}").max().alias("n_eventos"), pl.col(f"n_fluxos_{cls}").max().alias("n_fluxos"),
                     pl.col(f"n_conversoes_{cls}").max().alias("n_conversoes"),
                     pl.col(f"escala_x1000_{cls}").first().alias("escala_x1000"), pl.col("ano_mes").min().alias("primeiro_mes"), pl.len().alias("meses")))
        j = used.join(cvm.select("company_id", "doc", "versao_cvm", "dt_refer", f"emitidas_{cls}_cvm", f"tes_{cls}_cvm", "arquivo"), on=["company_id", "doc"], how="left")
        for r in j.iter_rows(named=True):
            factor = 1000.0 if r["escala_x1000"] else 1.0
            e_cvm = None if r[f"emitidas_{cls}_cvm"] is None else r[f"emitidas_{cls}_cvm"] * factor
            t_cvm = None if r[f"tes_{cls}_cvm"] is None else r[f"tes_{cls}_cvm"] * factor
            in_open = r["arquivo"] is not None
            rows.append({"company_id": r["company_id"], "classe": cls, "doc": r["doc"], "tipo": r["tipo"], "ref": str(r["ref"]), "versao_ff3": r["versao_ff3"],
                         "versao_cvm": r["versao_cvm"], "mesma_versao": (r["versao_ff3"] == r["versao_cvm"]) if in_open else None,
                         "escala_x1000_ff3": r["escala_x1000"], "emitidas_ff3": r["emitidas_ff3"], "emitidas_cvm": e_cvm,
                         "tesouraria_ff3": r["tes_ff3"], "tesouraria_cvm": t_cvm,
                         "base_documento_ff3": r["base_documento"], "eventos_ff3": r["n_eventos"],
                         "fluxos_ff3": r["n_fluxos"], "conversoes_ff3": r["n_conversoes"],
                         "emitidas": state(r["emitidas_ff3"], e_cvm) if in_open else "sem_documento_nos_dados_abertos",
                         "tesouraria": state(r["tes_ff3"], t_cvm) if in_open else "sem_documento_nos_dados_abertos",
                         "primeiro_mes": r["primeiro_mes"], "meses": r["meses"], "arquivo": r["arquivo"]})
    out = pl.DataFrame(rows, infer_schema_length=None).sort("company_id", "classe", "ref", "primeiro_mes")
    # O FF3 leva as quantidades do documento até o mês pelos eventos em ações do intervalo (base_documento pos_evento e afins, n_eventos):
    # diferença com evento no intervalo é ajuste do FF3, não divergência de fonte.
    differ = (pl.col("emitidas") == "diferente") | (pl.col("tesouraria") == "diferente")
    adjusted = ((pl.col("eventos_ff3").fill_null(0) + pl.col("fluxos_ff3").fill_null(0) + pl.col("conversoes_ff3").fill_null(0) > 0)
                | (pl.col("base_documento_ff3").fill_null("") != "sem_evento_no_intervalo"))
    out = out.with_columns(pl.when(~differ).then(pl.lit(None, pl.String)).when(adjusted).then(pl.lit("ajuste_por_evento_no_ff3"))
                           .otherwise(pl.lit("sem_evento_registrado")).alias("diferenca"))
    out.write_csv(O / "conferencia_capitalizacao_2020.csv")
    count = lambda col, f=out: dict(f.group_by(col).len().sort(col).iter_rows())
    summary = {"documentos_classe": out.height, "companhias": out["company_id"].n_unique(), "emitidas": count("emitidas"), "tesouraria": count("tesouraria"),
               "por_classe_emitidas": {c: count("emitidas", out.filter(pl.col("classe") == c)) for c in ("ON", "PN")},
               "mesma_versao": count("mesma_versao"), "diferencas": count("diferenca", out.filter(pl.col("diferenca").is_not_null())),
               "sem_evento_registrado": out.filter(pl.col("diferenca") == "sem_evento_registrado").select(
                   "company_id", "classe", "doc", "ref", "emitidas_ff3", "emitidas_cvm", "tesouraria_ff3", "tesouraria_cvm", "meses").to_dicts(),
               "diferentes_na_mesma_versao": out.filter((pl.col("mesma_versao") == True) & ((pl.col("emitidas") == "diferente") | (pl.col("tesouraria") == "diferente"))).height,  # noqa: E712
               "meses_afetados_por_diferenca": int(out.filter((pl.col("emitidas") == "diferente") | (pl.col("tesouraria") == "diferente"))["meses"].sum()),
               "arquivos": {f"{k[0]}_{k[1]}": str(p.relative_to(ROOT)) for k, p in sorted(files.items())},
               "inputs": {str(CAP.relative_to(ROOT)): compute_file_sha256(CAP), **{str(p.relative_to(ROOT)): compute_file_sha256(p) for p in files.values()}},
               "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "conferencia_capitalizacao_2020.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs", "arquivos")}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
