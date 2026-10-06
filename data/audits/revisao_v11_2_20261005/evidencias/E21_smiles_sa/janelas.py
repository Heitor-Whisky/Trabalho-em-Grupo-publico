"""E21: janelas de retorno das formações candidatas da Smiles S.A. (fins de trimestre de 2015-06-30 a 2017-06-30) na série SMLE3.B3.

Executar da raiz do projeto (depois de data/research/serie_b3_smiles_v11_2_20261005/construir.py):
  python data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa/janelas.py
Janela: entrada = 1º pregão do calendário da formação v9 (data/audits/formacao_v9_20261003/resultado/calendario.parquet) depois da
formação; saída = 1º pregão em/após o fim do trimestre seguinte. A série quebra na janela se o segmento de ajuste da entrada for
diferente do da saída (ou se faltar barra do SMLE3 numa das pontas). Também se registra o contrafactual sem os proventos
documentados (só os eventos da B3, que não têm nenhum da Smiles S.A.): cada marca ex de dinheiro dentro da janela viraria quebra
"unrecorded_cash_event". Conferência com as entradas/saídas da auditoria independente
(data/audits/auditoria_independente_v11_1_20261005/amostra/smiles_limite_potencial_formacoes.csv).
Saída: janelas_candidatas.csv.
"""
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SERIES = ROOT / "data/research/serie_b3_smiles_v11_2_20261005/series_b3.parquet"
CALENDAR_V9 = ROOT / "data/audits/formacao_v9_20261003/resultado/calendario.parquet"
AUDIT = ROOT / "data/audits/auditoria_independente_v11_1_20261005/amostra/smiles_limite_potencial_formacoes.csv"
FORMATIONS = ["2015-06-30", "2015-09-30", "2015-12-31", "2016-03-31", "2016-06-30", "2016-09-30", "2016-12-31", "2017-03-31", "2017-06-30"]
NEXT = {"03-31": "06-30", "06-30": "09-30", "09-30": "12-31", "12-31": "03-31"}


def main():
    cal = pl.read_parquet(CALENDAR_V9).select(pl.col("date").cast(pl.Date)).sort("date")["date"].to_list()
    s = pl.read_parquet(SERIES).select("date", "close", "adjusted_close", "adjustment_segment", "volume", "events", "ex_marks", "distribution_changed")
    by = {r["date"]: r for r in s.iter_rows(named=True)}
    audit = {r["formation_date"]: r for r in pl.read_csv(AUDIT, infer_schema_length=0).iter_rows(named=True)}
    ex = s.filter(pl.col("distribution_changed"))
    rows = []
    for f in FORMATIONS:
        fd = pl.Series([f]).str.to_date()[0]
        y, md = fd.year, f[5:]
        end = pl.Series([f"{y + (md == '12-31')}-{NEXT[md]}"]).str.to_date()[0]
        entry = next(d for d in cal if d > fd)
        exit_ = next(d for d in cal if d >= end)
        a, b = by.get(entry), by.get(exit_)
        inside = ex.filter((pl.col("date") > entry) & (pl.col("date") <= exit_))
        ok = a is not None and b is not None and a["adjustment_segment"] == b["adjustment_segment"]
        ref = audit.get(f, {})
        rows.append({"formation_date": f, "entry": str(entry), "exit": str(exit_), "entry_bar": a is not None, "exit_bar": b is not None,
                     "segment_entry": a["adjustment_segment"] if a else None, "segment_exit": b["adjustment_segment"] if b else None,
                     "quebra_na_janela": not ok, "retorno_total": (b["adjusted_close"] / a["adjusted_close"] - 1) if ok else None,
                     "retorno_preco": (b["close"] / a["close"] - 1) if ok else None,
                     "proventos_na_janela": inside.height, "datas_ex_na_janela": ";".join(str(d) for d in inside["date"].to_list()),
                     "eventos_na_janela": ";".join(e or "" for e in inside["events"].to_list()),
                     "quebraria_sem_proventos_documentados": inside.height > 0,
                     "entry_auditoria": ref.get("entry"), "exit_auditoria": ref.get("exit"),
                     "confere_auditoria": ref.get("entry") == str(entry) and ref.get("exit") == str(exit_),
                     "apos_extincao_023140": entry > pl.Series(["2017-07-01"]).str.to_date()[0],
                     "observacao": ("janela inteira depois da extinção da 023140 (01/07/2017): o SMLE3 seguiu negociado como ações da Smiles S.A. até "
                                    "20/10/2017; inclusão é decisão do usuário") if entry > pl.Series(["2017-07-01"]).str.to_date()[0] else None})
    out = pl.DataFrame(rows)
    out.write_csv(O / "janelas_candidatas.csv")
    print(out.select("formation_date", "entry", "exit", "quebra_na_janela", "retorno_total", "proventos_na_janela", "quebraria_sem_proventos_documentados", "confere_auditoria"))


if __name__ == "__main__":
    main()
