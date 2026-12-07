"""Documentos da correção de escala da v15.3 nos pacotes de dados abertos da CVM (pendência 0o, etapa 6).

Para cada linha de data/research/ff3_capitalizacao_v15_3_20261027/correcoes_capitalizacao_v15_3.csv:
- o documento que o FF3 leu no mês (doc_<classe> da linha mensal de
  data/research/ff3_capitalizacao_v15_20261024/capitalizacao_documental_contemporanea.parquet);
- o documento de quebra citado em `evidencia` (para a Automob, que não tem quebra, o documento do mês da volta, 2026-05).
Cada documento é procurado no CSV principal (<tipo>_cia_aberta_<ano>.csv) de todos os zips ITR/DFP/FRE passados,
e a quantidade de ações vem do mesmo zip: composicao_capital (ITR/DFP, por CNPJ, DT_REFER e VERSAO) ou
capital_social (FRE, por ID_Documento, capital integralizado).

Os zips são dados não confiáveis: rode com python -I, fora da pasta deles; o script só lê CSV de dentro dos zips.

Uso (na raiz do repositório):
  python -I -X utf8 data/audits/escala_v15_3_documentos_20261207/levantar_documentos.py --saida <pasta> <zip ou pasta> [...]
"""
import argparse
import csv
import hashlib
import io
import re
import sys
import zipfile
from pathlib import Path

import polars as pl

CORRECOES = Path("data/research/ff3_capitalizacao_v15_3_20261027/correcoes_capitalizacao_v15_3.csv")
FF3 = Path("data/research/ff3_capitalizacao_v15_20261024/capitalizacao_documental_contemporanea.parquet")
NOME = re.compile(r"^(itr|dfp|fre)_cia_aberta_(\d{4})\.zip$")
SEM_QUEBRA = {"BR_CVM_027707": "2026-05"}  # salto_e_volta: o documento do mês da volta faz o papel da quebra
PREFERIDAS = ("data/raw/safras/20261124", "C:/motor_execucoes/fre_capital_20261207")  # safra de 24/11 (ITR/DFP) e FRE baixado em 07/12


def sha256(p, _cache={}):
    if p not in _cache:
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for b in iter(lambda: fh.read(1 << 20), b""):
                h.update(b)
        _cache[p] = h.hexdigest()
    return _cache[p]


def ler(zf, nome):
    return csv.DictReader(io.TextIOWrapper(zf.open(nome), encoding="latin-1", newline=""), delimiter=";")


def zips(entradas):
    out = []
    for e in entradas:
        p = Path(e)
        cand = [p] if p.is_file() else sorted(x for x in p.rglob("*.zip") if not x.is_symlink())
        out += [x for x in cand if NOME.match(x.name)]
    return sorted(set(out), key=lambda x: x.as_posix())


def num(s):
    return None if s in (None, "") else float(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", required=True)
    ap.add_argument("entradas", nargs="+")
    a = ap.parse_args()
    saida = Path(a.saida)
    saida.mkdir(parents=True, exist_ok=True)

    c = pl.read_csv(CORRECOES, infer_schema_length=0)
    assert c.height == 127 and c["company_id"].n_unique() == 11, c.shape
    assert set(c["classe"]) == {"ON"}
    c = c.with_columns(pl.col("evidencia").str.extract(r"o documento (\d+) de (\d{4}-\d{2})", 1).alias("doc_quebra"),
                       pl.col("evidencia").str.extract(r"o documento (\d+) de (\d{4}-\d{2})", 2).alias("mes_quebra"))
    c = c.with_columns(pl.when(pl.col("company_id").is_in(list(SEM_QUEBRA))).then(
        pl.col("company_id").replace_strict(SEM_QUEBRA, default=None)).otherwise(pl.col("mes_quebra")).alias("mes_quebra"))
    t = pl.read_parquet(FF3).filter(pl.col("finalidade") == "mensal").select(
        "company_id", "ano_mes", "doc_ON", "tipo_doc_ON", "versao_ON", "ref_ON", "pub_ON", "q_ON", "escala_evidencia_ON")
    assert not t.select("company_id", "ano_mes").is_duplicated().any()
    mes = c.join(t, on=["company_id", "ano_mes"], how="left", maintain_order="left")
    assert mes["doc_ON"].null_count() == 0
    qb = t.rename({k: f"{k}_quebra" for k in t.columns if k not in ("company_id", "ano_mes")}).rename({"ano_mes": "mes_quebra"})
    linhas = mes.join(qb, on=["company_id", "mes_quebra"], how="left", maintain_order="left")
    ok = linhas.filter(pl.col("doc_quebra").is_not_null())
    assert (ok["doc_quebra"] == ok["doc_ON_quebra"]).all(), "documento de quebra da evidência difere do lido pelo FF3 no mês"
    linhas = linhas.with_columns(pl.col("doc_quebra").fill_null(pl.col("doc_ON_quebra")),
                                 pl.when(pl.col("company_id").is_in(list(SEM_QUEBRA))).then(pl.lit("volta")).otherwise(pl.lit("quebra")).alias("papel_quebra"))

    # documentos pedidos: (id, tipo, company, papéis, versão/ref/pub do FF3)
    docs = {}
    for r in linhas.iter_rows(named=True):
        for papel, d, tp, v, ref, pub, q in (("mes", r["doc_ON"], r["tipo_doc_ON"], r["versao_ON"], r["ref_ON"], r["pub_ON"], r["q_ON"]),
                                             (r["papel_quebra"], r["doc_quebra"], r["tipo_doc_ON_quebra"], r["versao_ON_quebra"], r["ref_ON_quebra"], r["pub_ON_quebra"], r["q_ON_quebra"])):
            k = (r["company_id"], d)
            e = docs.setdefault(k, {"company_id": r["company_id"], "id_doc": d, "tipo_ff3": tp, "versao_ff3": v, "ref_ff3": str(ref),
                                    "pub_ff3": str(pub), "q_on_ff3": q, "papeis": set(), "meses": set()})
            e["papeis"].add(papel)
            if papel == "mes":
                e["meses"].add(r["ano_mes"])
    ids = {d for _, d in docs}

    achados = {}  # id -> lista de ocorrências
    for z in zips(a.entradas):
        tipo, ano = NOME.match(z.name).groups()
        with zipfile.ZipFile(z) as zf:
            nomes = set(zf.namelist())
            prin = f"{tipo}_cia_aberta_{ano}.csv"
            if prin not in nomes:
                continue
            hits = [r for r in ler(zf, prin) if r["ID_DOC"] in ids]
            if not hits:
                continue
            if tipo == "fre":
                cap, outra = {}, {}
                cnpjs = {r["CNPJ_CIA"] for r in hits}
                for r in ler(zf, f"fre_cia_aberta_capital_social_{ano}.csv"):
                    if r["Tipo_Capital"] != "Capital Integralizado":
                        continue
                    if r["ID_Documento"] in ids:
                        cap.setdefault(r["ID_Documento"], []).append(r)
                    elif r["CNPJ_Companhia"] in cnpjs:  # o detalhe de outra versão do mesmo FRE (o pacote guarda só a última)
                        outra.setdefault((r["CNPJ_Companhia"], r["Data_Referencia"]), []).append(r)
            else:
                chaves = {(r["CNPJ_CIA"], r["DT_REFER"], r["VERSAO"]) for r in hits}
                comp = {(r["CNPJ_CIA"], r["DT_REFER"], r["VERSAO"]): r for r in ler(zf, f"{tipo}_cia_aberta_composicao_capital_{ano}.csv")
                        if (r["CNPJ_CIA"], r["DT_REFER"], r["VERSAO"]) in chaves}
                esc = {}
                for bal in ("BPP_con", "BPP_ind"):
                    for r in ler(zf, f"{tipo}_cia_aberta_{bal}_{ano}.csv"):
                        k = (r["CNPJ_CIA"], r["DT_REFER"], r["VERSAO"])
                        if k in chaves:
                            esc.setdefault(k, set()).add(r["ESCALA_MOEDA"])
            for h in hits:
                o = {"zip": z.as_posix(), "zip_sha256": sha256(z), "tipo_pacote": h["CATEG_DOC"], "cd_cvm": h["CD_CVM"], "cnpj": h["CNPJ_CIA"],
                     "dt_refer": h["DT_REFER"], "versao": h["VERSAO"], "dt_receb": h["DT_RECEB"]}
                if tipo == "fre":
                    # o item 17.1 pode listar vários "Capital Integralizado" (um por aprovação): vale o de aprovação mais recente
                    rs = sorted(cap.get(h["ID_DOC"], []), key=lambda r: r["Data_Autorizacao_Aprovacao"])
                    unico = bool(rs) and (len(rs) == 1 or rs[-1]["Data_Autorizacao_Aprovacao"] != rs[-2]["Data_Autorizacao_Aprovacao"])
                    o.update(qt_on=num(rs[-1]["Quantidade_Acoes_Ordinarias"]) if unico else None,
                             qt_total=num(rs[-1]["Quantidade_Total_Acoes"]) if unico else None, qt_on_tesouraria=None,
                             linhas_quantidade=1 if unico else len(rs), escala_moeda="",
                             outra_versao=sorted(outra.get((h["CNPJ_CIA"], h["DT_REFER"]), []), key=lambda r: r["Data_Autorizacao_Aprovacao"]),
                             fonte_quantidade=f"fre_cia_aberta_capital_social_{ano}.csv (Capital Integralizado, aprovação mais recente"
                                              f"{'' if len(rs) < 2 else f' de {len(rs)}'})")
                else:
                    k = (h["CNPJ_CIA"], h["DT_REFER"], h["VERSAO"])
                    r = comp.get(k)
                    o.update(qt_on=num(r["QT_ACAO_ORDIN_CAP_INTEGR"]) if r else None, qt_total=num(r["QT_ACAO_TOTAL_CAP_INTEGR"]) if r else None,
                             qt_on_tesouraria=num(r["QT_ACAO_ORDIN_TESOURO"]) if r else None, linhas_quantidade=int(r is not None),
                             escala_moeda="|".join(sorted(esc.get(k, set()))), fonte_quantidade=f"{tipo}_cia_aberta_composicao_capital_{ano}.csv")
                achados.setdefault(h["ID_DOC"], []).append(o)

    def chave(o, versao_ff3):
        return (o["versao"] != str(versao_ff3), not o["zip"].startswith(PREFERIDAS), o["zip"])

    out_docs = []
    for (cia, d), e in sorted(docs.items(), key=lambda kv: (kv[0][0], int(kv[0][1]))):
        oc = [o for o in achados.get(d, []) if o["cd_cvm"] == cia.removeprefix("BR_CVM_")]
        row = {k: e[k] for k in ("company_id", "id_doc", "tipo_ff3", "versao_ff3", "ref_ff3", "pub_ff3", "q_on_ff3")}
        row["papeis"] = "|".join(sorted(e["papeis"]))
        row["meses_em_que_o_ff3_leu"] = f"{min(e['meses'])}..{max(e['meses'])} ({len(e['meses'])})" if e["meses"] else ""
        if not oc:
            row.update(situacao="faltante", causa="ID_DOC ausente de todos os zips passados")
            out_docs.append(row)
            continue
        oc.sort(key=lambda o: chave(o, e["versao_ff3"]))
        o = oc[0]
        row.update({k: o[k] for k in ("tipo_pacote", "versao", "dt_refer", "dt_receb", "qt_on", "qt_total", "qt_on_tesouraria", "fonte_quantidade",
                                      "escala_moeda")})
        row["escala_quantidade_no_pacote"] = "não informada: o CSV de quantidade não tem coluna de escala"
        row["razao_qt_pacote_sobre_q_ff3"] = (o["qt_on"] / e["q_on_ff3"]) if o["qt_on"] and e["q_on_ff3"] else None
        row["zip"], row["zip_sha256"] = o["zip"], o["zip_sha256"]
        row["outros_zips_com_o_documento"] = len(oc) - 1
        vers = sorted({x["versao"] for x in oc})
        row["versoes_nos_zips"] = "|".join(vers)
        if o["versao"] != str(e["versao_ff3"]):
            row.update(situacao="encontrado_outra_versao", causa=f"o FF3 leu a versão {e['versao_ff3']}; os zips têm {','.join(vers)}")
        elif o["linhas_quantidade"] != 1:
            causa = f"{o['linhas_quantidade']} linhas de quantidade no pacote"
            ov = o.get("outra_versao") or []
            if o["linhas_quantidade"] == 0 and ov:
                u = ov[-1]
                causa = (f"versão substituída: o índice lista a versão {o['versao']}, mas o capital_social do pacote só traz a versão "
                         f"{u['Versao']} (ID {u['ID_Documento']}), cujo capital integralizado mais recente ({u['Data_Autorizacao_Aprovacao']}) "
                         f"tem {int(float(u['Quantidade_Acoes_Ordinarias']))} ações ON")
            row.update(situacao="encontrado_sem_quantidade", causa=causa)
        else:
            row.update(situacao="encontrado", causa="")
        out_docs.append(row)
    pl.DataFrame(out_docs, infer_schema_length=None).write_csv(saida / "documentos.csv")

    idx = {(r["company_id"], r["id_doc"]): r for r in out_docs}
    out_l = []
    for r in linhas.iter_rows(named=True):
        dm, dq = idx[(r["company_id"], r["doc_ON"])], idx[(r["company_id"], r["doc_quebra"])]
        out_l.append({"company_id": r["company_id"], "ano_mes": r["ano_mes"], "classe": r["classe"], "fator": r["fator"],
                      "q_antes": float(r["q_antes"]), "q_depois": float(r["q_depois"]),
                      "doc_mes": r["doc_ON"], "tipo_doc_mes": r["tipo_doc_ON"], "versao_doc_mes_ff3": r["versao_ON"],
                      "qt_on_doc_mes_pacote": dm.get("qt_on"), "situacao_doc_mes": dm["situacao"],
                      "papel_quebra": r["papel_quebra"], "mes_quebra": r["mes_quebra"], "doc_quebra": r["doc_quebra"],
                      "tipo_doc_quebra": r["tipo_doc_ON_quebra"], "qt_on_doc_quebra_pacote": dq.get("qt_on"), "situacao_doc_quebra": dq["situacao"]})
    lin = pl.DataFrame(out_l, infer_schema_length=None)
    lin.write_csv(saida / "linhas.csv")
    d = pl.DataFrame(out_docs, infer_schema_length=None)
    print(f"linhas={lin.height} documentos={d.height}", d.group_by("situacao").len().sort("situacao").rows(), file=sys.stderr)


if __name__ == "__main__":
    main()
