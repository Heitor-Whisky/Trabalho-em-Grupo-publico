import hashlib, json, os, sys
import pandas as pd
import pyarrow.parquet as pq

ROOT = r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
E = os.path.join(ROOT, r"data\audits\revisao_v11_20261004\evidencias\E03b_pendencias_proventos")
OUT = os.path.join(os.path.dirname(__file__), "etapa1.json")
res = {}

# 1. sha256
fontes = json.load(open(os.path.join(E, "fontes.json"), encoding="utf-8"))
ok, bad, missing = 0, [], []
for f in fontes:
    p = os.path.join(E, f["arquivo"])
    if not os.path.exists(p):
        missing.append(f["arquivo"]); continue
    h = hashlib.sha256(open(p, "rb").read()).hexdigest()
    if h == f["sha256"] and os.path.getsize(p) == f["bytes"]:
        ok += 1
    else:
        bad.append((f["arquivo"], h, f["sha256"]))
files_on_disk = set("fontes/" + x for x in os.listdir(os.path.join(E, "fontes")))
listed = set(f["arquivo"] for f in fontes)
res["sha256"] = {"ok": ok, "bad": bad, "missing": missing, "nao_listados": sorted(files_on_disk - listed)}
# textos non empty
tx = os.listdir(os.path.join(E, "textos"))
small = [(t, os.path.getsize(os.path.join(E, "textos", t))) for t in tx if os.path.getsize(os.path.join(E, "textos", t)) < 300]
res["textos_pequenos"] = small
res["protocolos_por_arquivo"] = {f["protocolo_ipe"]: f["arquivo"] for f in fontes}

# 2. collisions
cor = pd.read_csv(os.path.join(E, "correcoes.csv"), dtype={"formation_date": str})
corp = pd.read_parquet(os.path.join(E, "correcoes.parquet"))
v11 = pd.read_parquet(os.path.join(ROOT, r"data\audits\revisao_v11_20261004\retornos\correcoes_v11.parquet"))
v11k = set(zip(v11.company_id, v11.formation_date.astype(str)))
ck = list(zip(cor.company_id, cor.formation_date.astype(str)))
res["n_correcoes"] = len(cor)
res["chaves_repetidas_csv"] = len(ck) - len(set(ck))
res["intersecao_v11"] = sorted(set(ck) & v11k)
res["v11_n"] = len(v11)
res["v11_tipos"] = v11.correction_type.value_counts().to_dict()
# csv vs parquet identical?
cmp = []
corp2 = corp.copy(); corp2["formation_date"] = corp2.formation_date.astype(str)
m = cor.merge(corp2, on=["company_id", "formation_date"], suffixes=("_c", "_p"))
for c in ["entry", "exit", "entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume", "return", "provider_symbol", "correction_type"]:
    a = m[c + "_c"].astype(str) if c in ("entry", "exit", "provider_symbol", "correction_type") else m[c + "_c"]
    b = m[c + "_p"].astype(str) if c in ("entry", "exit", "provider_symbol", "correction_type") else m[c + "_p"]
    if c in ("entry", "exit", "provider_symbol", "correction_type"):
        n = int((a != b).sum())
    else:
        n = int(((a - b).abs() > 1e-12).sum())
    cmp.append((c, n))
res["csv_vs_parquet_diferencas"] = cmp
res["parquet_n"] = len(corp)
res["parquet_dtypes"] = {k: str(v) for k, v in corp.dtypes.items()}
res["v11_dtypes"] = {k: str(v) for k, v in v11.dtypes.items()}

# 3. formation
dec = pd.read_csv(os.path.join(E, "decisoes.csv"), dtype={"formation_date": str})
rf = pq.read_table(os.path.join(ROOT, r"data\audits\formacao_v11_20261004\resultado_v11a_sem_correcoes\retornos_formacao.parquet"),
                   columns=["company_id", "formation_date", "provider_symbol", "entry", "exit", "entry_adjusted", "exit_adjusted",
                            "entry_close", "exit_close", "return_yahoo_adj", "return_status", "horizon_months", "entry_price_source"]).to_pandas()
rf["formation_date"] = rf.formation_date.astype(str)
print(rf.horizon_months.value_counts())
rf = rf[rf.horizon_months == 3] if "horizon_months" in rf else rf
keys = set(zip(dec.company_id, dec.formation_date))
sub = rf[[k in keys for k in zip(rf.company_id, rf.formation_date)]]
res["formacao_linhas_por_chave"] = sub.groupby(["company_id", "formation_date"]).size().value_counts().to_dict()
rows = []
for _, d in dec.iterrows():
    s = sub[(sub.company_id == d.company_id) & (sub.formation_date == d.formation_date)]
    r = {"id": d.id, "ticker": d.ticker, "n_formacao": len(s)}
    if len(s) == 1:
        s = s.iloc[0]
        r.update({"f_entry": str(s.entry), "f_exit": str(s.exit), "f_symbol": s.provider_symbol, "f_ret": s.return_yahoo_adj,
                  "f_status": s.return_status, "f_entry_adj": s.entry_adjusted, "f_exit_adj": s.exit_adjusted,
                  "f_entry_close": s.entry_close, "f_exit_close": s.exit_close, "f_src": s.entry_price_source})
        r["entry_ok"] = r["f_entry"] == d.entry
        r["exit_ok"] = r["f_exit"] == d.exit
        r["sym_ok"] = r["f_symbol"] == d.provider_symbol
        r["ret_yahoo_ok"] = abs(r["f_ret"] - d.retorno_yahoo) < 1e-12 if pd.notna(r["f_ret"]) else None
    c = cor[(cor.company_id == d.company_id) & (cor.formation_date == d.formation_date)]
    r["n_cor"] = len(c)
    if len(c) == 1 and len(s) > 0:
        c = c.iloc[0]
        r["cor_entry_ok"] = str(c.entry) == r.get("f_entry")
        r["cor_exit_ok"] = str(c.exit) == r.get("f_exit")
        r["cor_sym_ok"] = c.provider_symbol == r.get("f_symbol")
        r["cor_ret"] = c["return"]
        r["cor_ret_vs_adj"] = c.exit_adjusted / c.entry_adjusted - 1 - c["return"]
        r["cor_type"] = c.correction_type
        r["dec_prop"] = d.retorno_proposto
    rows.append(r)
res["janelas"] = rows
json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
df = pd.DataFrame(rows)
pd.set_option("display.width", 250)
print(json.dumps({k: v for k, v in res.items() if k not in ("janelas", "protocolos_por_arquivo")}, ensure_ascii=False, indent=1, default=str))
print(df[["id", "ticker", "n_formacao", "entry_ok", "exit_ok", "sym_ok", "ret_yahoo_ok", "f_status", "f_src", "n_cor", "cor_entry_ok", "cor_exit_ok", "cor_sym_ok", "cor_ret_vs_adj", "cor_type"]].to_string())
