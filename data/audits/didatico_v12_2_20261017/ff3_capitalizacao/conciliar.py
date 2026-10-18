"""Conciliação das diferenças de capitalização da v12.1 (item 2 da revisão da auditoria independente) e sensibilidade da regressão.

Executar da raiz, depois da base v12.2 (com MKL_THREADING_LAYER=sequential; sem ele o lstsq do numpy aborta neste ambiente):
    python data/audits/didatico_v12_2_20261017/ff3_capitalizacao/conciliar.py
As 7 linhas da base que a medição da v12.1 achou (data/audits/didatico_v12_1_20261017/ff3_capitalizacao/efeito_capitalizacao_ff3.csv: pares
documento-classe em que o FF3 difere da composição do capital da CVM sem evento registrado no FF3). Para cada linha:
- valor de mercado do FF3 na v12.1, o da v12.2 (igual, salvo a Copel de 31/03/2026, corrigida em data/research/ff3_capitalizacao_v12_2_20261017)
  e o implícito nos documentos da CVM de cada classe usados pelo FF3 (circulação = emitidas menos tesouraria do documento, de
  data/audits/formacao_v12_20261017/sinais/conferencia_capitalizacao_2020.csv, ao preço da classe do FF3 ou, sem ele, ao último fechamento
  bruto da classe no mês na COTAHIST; classe ausente do documento = 0);
- ln_me e B/M nos três;
- classificação, com a evidência: explicada (o FF3 reflete um evento de capital posterior ao documento, comprovado pela negociação da classe na
  COTAHIST), corrigida (erro do FF3 com evidência) ou sem efeito (a linha não usa a classe divergente).
Sensibilidade da regressão (conjunto mercado, dependente retorno, os três modelos de estimar.py): base v12.2; v12.2 com os valores da v12.1 na
Copel 31/03/2026 (contrafactual do erro); v12.2 com os valores implícitos nos documentos da CVM nas 7 linhas; e v12.2 sem as 7 linhas.
Saídas nesta pasta: conciliacao.csv, sensibilidade_regressao.csv e resultado.json.
"""
import glob
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("estimar_v12", ROOT / "data/audits/estimacao_v12_20261017/estimar_v12.py")
V12 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V12)
E = V12.E
B121 = ROOT / "data/exports/mestrado_didatico_v12_1_20261017/base_principal.parquet"
B122 = ROOT / "data/exports/mestrado_didatico_v12_2_20261017/base_principal.parquet"
EFFECT = ROOT / "data/audits/didatico_v12_1_20261017/ff3_capitalizacao/efeito_capitalizacao_ff3.csv"
PAIRS = ROOT / "data/audits/formacao_v12_20261017/sinais/conferencia_capitalizacao_2020.csv"
CAP = ROOT / "data/research/ff3_capitalizacao_v12_2_20261017/capitalizacao_documental_contemporanea.parquet"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
KEY = ["company_id", "formation_date"]
CLASSES = ["ON", "PN", "PNA", "PNB", "PNC", "PND"]
TICKER_CLASS = {"3": "ON", "4": "PN", "5": "PNA", "6": "PNB", "7": "PNC", "8": "PND"}
EVIDENCE = {
    ("BR_CVM_017671", "2020-12-31"): ("explicada", "PN convertidas em ON em 2020: VIVT4 negocia até 20/11/2020 (COTAHIST); o documento da CVM (ITR 3T20) é anterior à conversão."),
    ("BR_CVM_002437", "2025-12-31"): ("explicada", "Classe PNC criada em dezembro de 2025: AXIA7 negocia desde 22/12/2025 (COTAHIST); o documento da CVM (ITR 3T25) é anterior."),
    ("BR_CVM_014311", "2025-12-31"): ("explicada", "PNB e PNA convertidas em ON no fim de 2025: CPLE6 negocia até 07/11/2025 e CPLE5 até 19/12/2025 (COTAHIST); o FF3 usa o ITR 3T25 nas duas classes, com o preço defasado das PN."),
    ("BR_CVM_014311", "2026-03-31"): ("corrigida", "Dupla contagem no FF3: as ON da DFP 2025 já incluem as PN convertidas, e o FF3 somava de novo as PN do ITR 3T25 ao preço da ON. Corrigida na v12.2 (data/research/ff3_capitalizacao_v12_2_20261017)."),
    ("BR_CVM_014460", "2025-12-31"): ("sem_efeito", "A linha não tem PN no valor de mercado (CYRE4 só negocia desde 02/01/2026); o par divergente é de outro mês do documento."),
    ("BR_CVM_014460", "2026-03-31"): ("explicada", "PN nova em janeiro de 2026: CYRE4 negocia desde 02/01/2026 (COTAHIST); o documento da CVM (DFP 2025, 31/12/2025) é anterior."),
    ("BR_CVM_019739", "2025-12-31"): ("explicada", "PN nova em dezembro de 2025: RENT4 negocia desde 30/12/2025 (COTAHIST); o documento da CVM (ITR 3T25) é anterior."),
}


def class_close(ticker_root, month):
    files = sorted(glob.glob(str(VISTA / "*.parquet")))
    q = (pl.scan_parquet(files).filter(pl.col("ticker").str.slice(0, 4).eq(ticker_root) & (pl.col("bdi_code") == "02")
                                        & pl.col("date").str.starts_with(month)).select("ticker", "date", "close_per_unit").collect())
    q = q.sort("date").group_by("ticker").last()
    return {TICKER_CLASS.get(t[4:], t): p for t, p in zip(q["ticker"], q["close_per_unit"])}


def main():
    eff = pl.read_csv(EFFECT, infer_schema_length=0).select("company_id", "formation_date").unique()
    pairs = pl.read_csv(PAIRS, infer_schema_length=0)
    cap = pl.read_parquet(CAP).filter(pl.col("finalidade") == "mensal")
    b1 = pl.read_parquet(B121).with_columns(pl.col("formation_date").cast(pl.Date).cast(pl.String))
    b2 = pl.read_parquet(B122).with_columns(pl.col("formation_date").cast(pl.Date).cast(pl.String))
    tick = dict(zip(b2["company_id"], b2["ticker"].str.slice(0, 4)))
    rows = []
    for k in sorted(eff.iter_rows()):
        cid, fd = k
        month = fd[:7]
        c = cap.filter((pl.col("company_id") == cid) & (pl.col("ano_mes") == month)).row(0, named=True)
        cot = class_close(tick[cid], month)
        me_doc = 0.0
        for cls in CLASSES:
            doc = c.get(f"doc_{cls}" if f"doc_{cls}" in c else "doc_PN") if cls in ("ON", "PN") else c.get("doc_PN")
            pr = pairs.filter((pl.col("company_id") == cid) & (pl.col("doc") == str(c.get("doc_ON" if cls == "ON" else "doc_PN"))) & (pl.col("classe") == cls))
            if not pr.height:
                continue
            circ = float(pr["emitidas_cvm"][0]) - float(pr["tesouraria_cvm"][0])
            price = c.get(f"p_{cls}") or cot.get(cls) or (cot.get("PNB") if cls == "PN" else None) or c.get("preco_mais_liquida")
            me_doc += circ * price if circ > 0 else 0.0
        r1 = b1.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).row(0, named=True)
        r2 = b2.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).row(0, named=True)
        eq = r2["bm"] * r2["market_value"]
        cls_, ev = EVIDENCE[(cid, fd)]
        rows.append(dict(company_id=cid, formation_date=fd, empresa=r2["name"], me_v12_1=r1["market_value"], me_v12_2=r2["market_value"],
                         me_documentos_cvm=me_doc or None, ln_me_v12_1=r1["ln_me"], ln_me_v12_2=r2["ln_me"],
                         ln_me_documentos=math.log(me_doc) if me_doc > 0 else None, bm_v12_1=r1["bm"], bm_v12_2=r2["bm"],
                         bm_documentos=eq / me_doc if me_doc > 0 else None, classificacao=cls_, evidencia=ev))
    t = pl.DataFrame(rows).with_columns((pl.col("ln_me_documentos") - pl.col("ln_me_v12_2")).alias("dif_ln_me_documentos"),
                                        (pl.col("ln_me_v12_2") - pl.col("ln_me_v12_1")).alias("dif_ln_me_v12_2"))
    t.write_csv(O / "conciliacao.csv")

    # regression sensitivity on the market set
    base = pd.read_parquet(B122)
    base["formation_date"] = pd.to_datetime(base["formation_date"])
    xs, y = E.SETS["mercado"], E.DEPENDENT["retorno"]
    key = list(zip(base.company_id, base.formation_date.dt.strftime("%Y-%m-%d")))
    def run(frame, label):
        d = frame[frame["complete_mercado"].astype(bool)].dropna(subset=[y] + xs).copy()
        return [dict(r, variante=label) for r in E.in_sample(d, y, xs)]
    out = run(base, "v12_2")
    alt = base.copy()
    old = pd.read_parquet(B121)
    old["formation_date"] = pd.to_datetime(old["formation_date"])
    m = (alt.company_id == "BR_CVM_014311") & (alt.formation_date == pd.Timestamp("2026-03-31"))
    o = (old.company_id == "BR_CVM_014311") & (old.formation_date == pd.Timestamp("2026-03-31"))
    for c in ["ln_me", "bm_winsor"]:
        alt.loc[m, c] = old.loc[o, c].to_numpy()
    out += run(alt, "copel_valor_v12_1")
    docs = base.copy()
    tp = t.to_pandas()
    for _, r in tp.iterrows():
        mm = (docs.company_id == r.company_id) & (docs.formation_date == pd.Timestamp(r.formation_date))
        if pd.notna(r.ln_me_documentos):
            docs.loc[mm, "ln_me"] = r.ln_me_documentos
            docs.loc[mm, "bm_winsor"] = r.bm_documentos  # sem winsorizar de novo: limite superior do efeito
    out += run(docs, "valores_dos_documentos_cvm")
    seven = set(zip(tp.company_id, tp.formation_date))
    out += run(base[[k not in seven for k in key]], "sem_as_7_linhas")
    s = pd.DataFrame(out)
    s.to_csv(O / "sensibilidade_regressao.csv", index=False)
    focus = s[s.variavel.isin(["ln_me", "bm_winsor", "roa_pct_winsor"])].pivot_table(index=["modelo", "variavel"], columns="variante", values="t").round(3)
    result = {"linhas": t.height, "por_classificacao": dict(t.group_by("classificacao").len().sort("classificacao").iter_rows()),
              "conciliacao": t.to_dicts(), "t_por_variante": {f"{a}|{b}": v for (a, b), v in focus.to_dict(orient="index").items()},
              "maior_dif_coef_ln_me": float(s[s.variavel == "ln_me"].groupby("modelo").coef.agg(lambda x: x.max() - x.min()).max()),
              "maior_dif_coef_bm": float(s[s.variavel == "bm_winsor"].groupby("modelo").coef.agg(lambda x: x.max() - x.min()).max()),
              "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [B121, B122, EFFECT, PAIRS, CAP]}, "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "resultado.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(t.select("company_id", "formation_date", "me_v12_1", "me_v12_2", "me_documentos_cvm", "dif_ln_me_documentos", "bm_v12_2", "bm_documentos", "classificacao"))
    print(focus)


if __name__ == "__main__":
    main()
