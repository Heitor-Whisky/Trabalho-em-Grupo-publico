"""Conferência da A2 programada (marketdata/live/versao1.py) numa rodada preparada com --versao1, só leitura.

Uso, da raiz do projeto, depois de `python -m marketdata atualizar preparar <rotulo> --versao1 --a-partir <anterior> --quebras-receita`:
    python versionado/audits/versao1_20261213/conferir_versao1.py <rotulo> <rotulo_anterior> <pasta de saída>

Grava na pasta de saída:
- resumo.json: as contagens do preparo (entram, fora por causa, fora da lista PIT, regras copiadas) e as conferências abaixo, com tudo_ok;
- linhas_v1_x_guardada.csv: por versão que entrou, as linhas da versão nova contra as da versão guardada do mesmo documento (mesma demonstração,
  escopo, conta, janela e ordem): comuns, iguais, diferentes, só na nova e só na guardada (diferentes de zero), com o resultado da medição do PC
  (iguais/diferentes nas seis contas);
- documentos_novos.csv: cada versão nova nas listas PIT e reapresentada, com a data de conhecimento (entrega no RAD) e a da versão guardada.
Conferências (tudo_ok exige todas): (1) cada versão que entrou está na lista reapresentada, e na PIT salvo as da seleção de versões; (2) a data de
entrega da versão nova é a da lista do RAD e não é posterior à da guardada (mesmo dia vale); (3) as listas e as contas candidatas da rodada anterior estão inteiras no
começo das novas (nenhuma linha anterior mudou); (4) nas versões que a medição do PC achou iguais nas seis contas, nenhuma linha comum difere
nessas contas; (5) os controles novos não repetem linha.
"""
import csv
import json
import shutil
import sys
import tempfile
from pathlib import Path

import polars as pl

from marketdata.live import update, versao1
from marketdata.utils.insumos import insumo
from marketdata.utils.paths import localizar, project_root

SIX = {code for _, code in versao1.SIX.values()}


def main():
    label, after, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    root = project_root()  # MARKETDATA_ROOT: the conference may run from a worktree, as on the PC
    run, earlier = update.Run(label, root), update.Run(after, root)
    receipt = json.loads((run.work / "preparo.json").read_text("utf8"))
    lista = {str(int(r["id_rad"])): r for r in csv.DictReader(open(localizar(insumo("rad_versao1.lista"), root), encoding="utf-8"))}
    measured = {str(int(r["id_rad"])): r for r in csv.DictReader(open(localizar(insumo("rad_versao1.comparadas"), root), encoding="utf-8"))}
    entered = {d: o for d, o in receipt["por_versao"].items() if not o.get("causa")}
    new = pl.concat([pl.read_parquet(p) for p in sorted((run.work / "versao1_liberado" / "accounting_released").glob("*.parquet"))], how="diagonal_relaxed")
    companies = sorted(new["company_id"].unique().to_list())
    # the stored versions filed after v17 come from the vintages the preparation read (--safra-guardada), as in the preparation
    scratch = Path(tempfile.mkdtemp(prefix="conferir_versao1_"))
    stored = versao1.stored_rows(update.released_paths(root), companies)
    stored = pl.concat([stored, _from_vintages(root, receipt.get("safras_guardadas", []), entered, stored, scratch)], how="vertical_relaxed")
    stored = stored.filter(pl.col("document_id").is_in(sorted({o["guardada"] for o in entered.values()})))
    checks = {}
    # (1) and (2): the lists
    configs = {v: json.loads(run.config(n).read_text("utf8")) for v, n in (("pit", "run_pit"), ("restated", "run_restated"))}
    before = {v: json.loads(earlier.config(n).read_text("utf8")) for v, n in (("pit", "run_pit"), ("restated", "run_restated"))}
    lists = {v: pl.read_parquet(c["documents"], columns=["document_key", "filing_date"]).with_columns(pl.col("document_key").str.split("|").list.last().alias("document_id"))
             for v, c in configs.items()}
    pit_out = {k.rsplit("|", 1)[-1] for k in receipt["fora_da_lista_pit"]}
    rows, bad_dates = [], []
    for doc, o in sorted(entered.items()):
        guardada = lists["restated"].filter(pl.col("document_id") == o["guardada"])
        filing = lists["restated"].filter(pl.col("document_id") == doc)
        rows.append({"document_id": doc, "documento": o["documento"], "versao": o["versao"], "na_reapresentada": filing.height == 1,
                     "na_pit": lists["pit"].filter(pl.col("document_id") == doc).height == 1, "fora_da_pit_pela_selecao": doc in pit_out,
                     "entrega_rad": lista[doc]["data_entrega"][:10], "conhecimento": str(filing["filing_date"][0])[:10] if filing.height else None,
                     "guardada": o["guardada"], "entrega_guardada": str(guardada["filing_date"][0])[:10] if guardada.height else None})
        r = rows[-1]
        # a version restated the same day is legitimate (the selection keeps it out of the point-in-time list)
        if r["conhecimento"] != r["entrega_rad"] or not r["entrega_guardada"] or r["conhecimento"] > r["entrega_guardada"]:
            bad_dates.append(doc)
    pl.DataFrame(rows).write_csv(out / "documentos_novos.csv")
    # the versions the earlier run already had: in which list, and known on the RAD filing date or later
    already = []
    for doc, o in sorted(receipt["por_versao"].items()):
        if o.get("causa") != "ja_na_rodada":
            continue
        pit, rest = (lists[v].filter(pl.col("document_id") == doc) for v in ("pit", "restated"))
        known = str(rest["filing_date"][0])[:10] if rest.height else None
        already.append({"document_id": doc, "documento": o["documento"], "versao": o["versao"], "na_pit": pit.height > 0, "na_reapresentada": rest.height > 0,
                        "entrega_rad": lista[doc]["data_entrega"][:10], "conhecimento_na_lista": known,
                        "na_lista_em_08_12": lista[doc]["na_lista_atual"], "versao_guardada_em_08_12": lista[doc]["versao_guardada"]})
    if already:
        pl.DataFrame(already).write_csv(out / "ja_na_rodada.csv")
        frame = pl.DataFrame(already).with_columns((pl.col("conhecimento_na_lista") == pl.col("entrega_rad")).alias("data_do_rad"))
        checks["ja_na_rodada"] = frame.group_by("na_pit", "na_reapresentada", "data_do_rad").len().sort("len", descending=True).to_dicts()
    checks["1_listas"] = all(r["na_reapresentada"] and (r["na_pit"] != r["fora_da_pit_pela_selecao"]) for r in rows)
    checks["2_datas"] = {"ok": not bad_dates, "erradas": bad_dates[:20]}
    # (3): the earlier rows are the head of the new files
    heads = {}
    for v in configs:
        pairs = [(before[v]["documents"], configs[v]["documents"])] + [(a["accounts"], b["accounts"]) for a, b in zip(before[v]["stages"], configs[v]["stages"])]
        for old, cur in pairs:  # one column at a time: the candidate accounts pass 4 GB read whole (teto do conferir)
            names = pl.read_parquet_schema(old)
            n_old, n_cur = pl.scan_parquet(old).select(pl.len()).collect().item(), pl.scan_parquet(cur).select(pl.len()).collect().item()
            whole = names == pl.read_parquet_schema(cur)
            for name in names if whole else []:
                if not pl.read_parquet(cur, columns=[name], n_rows=n_old).equals(pl.read_parquet(old, columns=[name])):
                    whole = False
                    break
            heads[Path(cur).name] = {"antes": n_old, "depois": n_cur, "inteiro": whole}
    checks["3_anteriores_inteiras"] = {"ok": all(h["inteiro"] for h in heads.values()), "arquivos": heads}
    # (4): new lines against the stored version
    keys = ["statement_type", "consolidated", "account_code", "start_date", "end_date", "exercise_order"]
    line_rows, six_bad = [], []
    for doc, o in sorted(entered.items()):
        # the keys as text on both sides: the released rows of the new versions and the stored ones are typed differently (dates, scope)
        a = new.filter(pl.col("document_id").cast(pl.String) == doc).select([pl.col(k).cast(pl.String) for k in keys]
                                                                             + [pl.col("value_original_canonical").cast(pl.Float64).alias("nova")])
        b = stored.filter(pl.col("document_id") == o["guardada"]).select([pl.col(k).cast(pl.String) for k in keys]
                                                                         + [pl.col("value_original_canonical").cast(pl.Float64).alias("guardada")])
        j = a.join(b, on=keys, how="full", nulls_equal=True, coalesce=True)
        common = j.filter(pl.col("nova").is_not_null() & pl.col("guardada").is_not_null())
        diff = common.filter((pl.col("nova") - pl.col("guardada")).abs() > 1e-6)
        line_rows.append({"document_id": doc, "documento": o["documento"], "comuns": common.height, "iguais": common.height - diff.height, "diferentes": diff.height,
                          "so_nova": j.filter(pl.col("guardada").is_null() & (pl.col("nova") != 0)).height,
                          "so_guardada": j.filter(pl.col("nova").is_null() & (pl.col("guardada") != 0)).height,
                          "medicao_pc": measured.get(doc, {}).get("valores"), "escala_corrigida": bool(o.get("escala_corrigida")),
                          "contas_diferentes": ";".join(sorted(set(diff["account_code"].to_list())))[:300]})
        if measured.get(doc, {}).get("valores") == "iguais":
            base = measured[doc]["base"] == "con"
            current = diff.filter((pl.col("consolidated") == str(base).lower()) & (pl.col("exercise_order") == "ÚLTIMO") & pl.col("account_code").is_in(sorted(SIX)))
            if current.height:
                six_bad.append(doc)
    pl.DataFrame(line_rows).write_csv(out / "linhas_v1_x_guardada.csv")
    no_common = [r["document_id"] for r in line_rows if r["comuns"] == 0]  # 13/12: a join that matched nothing passed for "no difference"
    checks["4_seis_contas_iguais"] = {"ok": not six_bad and not no_common, "divergentes": six_bad[:20], "sem_linha_comum": no_common[:20]}
    controls = pl.read_parquet(json.loads((run.configs / "basic_config_v17.json").read_text("utf8"))["account_controls"], columns=["canonical_id"])
    checks["5_controles_sem_repeticao"] = not controls["canonical_id"].is_duplicated().any()
    summary = {"rodada": label, "a_partir": after, "entram": receipt["entram"], "fora": {k: len(v) for k, v in receipt["fora"].items()},
               "fora_da_lista_pit": len(receipt["fora_da_lista_pit"]), "regras_copiadas": receipt["regras_copiadas"],
               "escala_corrigida": sum(1 for o in entered.values() if o.get("escala_corrigida")),
               "linhas_iguais_total": sum(r["iguais"] for r in line_rows), "linhas_diferentes_total": sum(r["diferentes"] for r in line_rows),
               "versoes_sem_diferenca": sum(1 for r in line_rows if r["diferentes"] == 0 and r["so_nova"] == 0 and r["so_guardada"] == 0),
               "conferencias": checks}
    summary["tudo_ok"] = bool(checks["1_listas"] and checks["2_datas"]["ok"] and checks["3_anteriores_inteiras"]["ok"] and checks["4_seis_contas_iguais"]["ok"]
                              and checks["5_controles_sem_repeticao"])
    shutil.rmtree(scratch, ignore_errors=True)
    (out / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "conferencias"} | {"tudo_ok": summary["tudo_ok"]}, ensure_ascii=False, default=str))


def _from_vintages(root: Path, folders: list, entered: dict, stored: pl.DataFrame, scratch: Path) -> pl.DataFrame:
    """The stored versions the accounting_released lack, from the vintages the preparation read: only their companies and archive years, one archive at a
    time (all the companies of the selection at once passed the 4 GB of the conference)."""
    from marketdata.live import ingest, vintage

    missing = {o["guardada"]: o["documento"] for o in entered.values() if o["guardada"] not in set(stored["document_id"].to_list())}
    if not missing or not folders:
        return stored.clear()
    companies = sorted({d.split("|")[0] for d in missing.values()})
    wanted = {(d.split("|")[1].lower(), int(d.split("|")[2][:4])) for d in missing.values()}
    reference = ingest.load_reference(root, set(companies))
    parts = []
    for folder in folders:
        folder = Path(folder) if Path(folder).is_absolute() else root / folder
        for kind, year, path in vintage.archives(folder):
            if (kind.lower(), int(year)) not in wanted:
                continue
            frame = ingest.treat(path, kind, year, reference, f"{year}-01-01", f"{year}-12-31")
            if frame is not None and (part := frame.with_columns(pl.col("document_id").cast(pl.String)).filter(pl.col("document_id").is_in(sorted(missing)))).height:
                target = scratch / f"{len(parts)}.parquet"
                part.write_parquet(target)
                parts.append(target)
            del frame
    return versao1.stored_rows(parts, companies) if parts else stored.clear()


if __name__ == "__main__":
    main()
