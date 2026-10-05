import hashlib, json, os, zipfile
import pandas as pd
import pyarrow.dataset as ds

ROOT = r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
R = os.path.join(ROOT, "data", "research")
F = os.path.join(ROOT, r"data\audits\formacao_v11_20261004\candidatos\fictor")
E12 = os.path.join(ROOT, r"data\audits\revisao_v11_20261004\evidencias\E12_fictor_atom")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
out = {}
# sha256 FRE zip
p = os.path.join(E12, "fontes", "fre_2022_v5_doc125676.zip")
out["fre_sha256"] = hashlib.sha256(open(p, "rb").read()).hexdigest()
fj = json.load(open(os.path.join(E12, "fontes.json"), encoding="utf-8"))
fl = fj if isinstance(fj, list) else fj.get("fontes", fj)
out["fre_no_fontes_json"] = [x for x in (fl if isinstance(fl, list) else []) if "125676" in json.dumps(x)]
# COTAHIST
t = ds.dataset(os.path.join(R, "cotahist_vista_v11_20261004", "anos", "COTAHIST_VISTA_2022.parquet")).to_table(
    columns=["date", "ticker", "bdi_code", "share_spec", "close_per_unit", "quote_factor", "quantity", "volume", "dist_number", "isin", "source_line", "trades_count"],
    filter=(ds.field("ticker") == "ATOM3") & (ds.field("date") >= "2022-03-25") & (ds.field("date") <= "2022-07-05")).to_pandas().sort_values("date")
print(t.groupby("bdi_code").size())
t = t[t.bdi_code == "02"].reset_index(drop=True)
chg = t[t.dist_number.diff().fillna(0) != 0]
print("mudancas dist:\n", chg.to_string())
print(t[(t.date >= "2022-04-27") & (t.date <= "2022-05-04")].to_string())
e = t[t.date == "2022-04-01"].iloc[0]; x = t[t.date == "2022-06-30"].iloc[0]
print("entrada", e.to_dict()); print("saida", x.to_dict())
# eventos B3
ev = pd.read_parquet(os.path.join(R, "eventos_b3_fictor_v11_20261004", "eventos_dinheiro.parquet"))
print(ev.to_string())
eva = pd.read_parquet(os.path.join(R, "eventos_b3_fictor_v11_20261004", "eventos_acoes.parquet"))
print("acoes:", len(eva))
# series
s = pd.read_parquet(os.path.join(R, "serie_b3_fictor_v11_20261004", "series_b3_bonificacao_documental.parquet"))
s["date"] = s.date.astype(str)
w = s[(s.date >= "2022-03-30") & (s.date <= "2022-07-01")]
print(w[w.date.isin(["2022-03-31", "2022-04-01", "2022-04-29", "2022-05-02", "2022-06-30"])].to_string())
print("segmentos janela", w[(w.date >= "2022-04-01") & (w.date <= "2022-06-30")].adjustment_segment.unique(),
      "quebras", w[(w.date > "2022-04-01") & (w.date <= "2022-06-30") & (w.event_break)].date.tolist(),
      "eventos", w[(w.date > "2022-04-01") & (w.date <= "2022-06-30") & (w.cash_event | w.ratio_event)][["date", "cash_per_share", "share_ratio", "events"]].to_dict("records"))
s0 = pd.read_parquet(os.path.join(R, "serie_b3_fictor_v11_20261004", "series_b3.parquet")); s0["date"] = s0.date.astype(str)
print(s0[s0.date.isin(["2022-04-01", "2022-05-02", "2022-06-30"])][["date", "close", "adjusted_close", "adjustment_segment", "event_break", "break_reason", "ex_marks"]].to_string())
Pe, Px = float(e.close_per_unit), float(x.close_per_unit)
k = 0.1390451617; D = 0.06897999492
Pp = float(t[t.date == "2022-04-29"].close_per_unit.iloc[0]); Pex = float(t[t.date == "2022-05-02"].close_per_unit.iloc[0])
out["P_entry"] = Pe; out["P_exit"] = Px; out["Q_entry"] = int(e.quantity); out["Q_exit"] = int(x.quantity)
out["doc_sem_reinv_div_antiga"] = (Px * (1 + k) + D) / Pe - 1
out["doc_sem_reinv_div_nova"] = (Px * (1 + k) + D * (1 + k)) / Pe - 1
# reinvest at ex: factor on ex day = Pex*(1+k)/(Pp - D)
f_ex = Pex * (1 + k) / (Pp - D)
out["dia_ex_ret"] = f_ex - 1
out["reinv_div_antiga"] = (Pp / Pe) * f_ex * (Px / Pex) - 1
out["reinv_div_nova"] = (Pp / Pe) * (Pex * (1 + k) / (Pp - D * (1 + k))) * (Px / Pex) - 1
# outros eventos na janela?
out["marcas_janela"] = chg[(chg.date >= "2022-04-01") & (chg.date <= "2022-06-30")][["date", "share_spec", "dist_number"]].to_dict("records")
prop = pd.read_csv(os.path.join(F, "correcao_documental_proposta_fictor.csv"))
out["proposta"] = prop.drop(columns=["evidence"]).to_dict("records")
out["proposta_ret_vs_adj"] = float(prop.exit_adjusted.iloc[0] / prop.entry_adjusted.iloc[0] - 1 - prop["return"].iloc[0])
w2 = s[s.date.isin(["2022-04-01", "2022-06-30"])]
out["serie_doc_entry_exit"] = w2[["date", "adjusted_close", "volume", "adjustment_segment"]].to_dict("records")
v11 = pd.read_parquet(os.path.join(ROOT, r"data\audits\revisao_v11_20261004\retornos\correcoes_v11.parquet"))
out["em_correcoes_v11"] = int(((v11.company_id == "BR_CVM_015423")).sum())
rf = ds.dataset(os.path.join(ROOT, r"data\audits\formacao_v11_20261004\resultado_v11a_sem_correcoes\retornos_formacao.parquet")).to_table(
    filter=ds.field("company_id") == "BR_CVM_015423").to_pandas()
out["em_retornos_formacao_v11a"] = len(rf)
j = pd.read_csv(os.path.join(F, "janelas_fictor.csv"))
print(j[j.formation_date.astype(str).str.startswith("2022-03")].T.to_string())
print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
json.dump(out, open(os.path.join(os.path.dirname(__file__), "fictor.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
