# Recalculo independente do E17c (verificador). Nao reusa decidir.py.
import json, math
import numpy as np, pandas as pd

S = r"C:\Users\hcarr\AppData\Local\Temp\claude\c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo\02401a8a-3ca3-496f-82f6-245f1b639bc8\scratchpad\e17cv"
cot = pd.read_parquet(S + r"\cot.parquet")
ya = pd.read_parquet(S + r"\yahoo.parquet")
ya["date"] = ya["date"].astype(str)
bv = ya[ya.provider_symbol == "^BVSP"].sort_values("date").set_index("date")["adjusted_close"]
TICK = 0.01

# Eventos lidos por mim nos textos (pdftotext independente) dos avisos/atas.
# right: (ticker_direito, isin_direito, proporcao por acao na data ex, data_ex)
# grup: (data_ex, fator de acoes)
# cash: (data_ex, valor por acao)
W = {
    "BR_CVM_020702|2013-06-30": dict(tk="VIVR3", ent="2013-07-01", ext="2013-09-30", grup=[], cash=[],
        rights=[("VIVR11", "BRVIVRD01M17", 0.37278996, "2013-08-07")]),
    "BR_CVM_023310|2023-03-31": dict(tk="CVCB3", ent="2023-04-03", ext="2023-06-30", grup=[], cash=[], rights=[]),
    "BR_CVM_025496|2023-06-30": dict(tk="JALL3", ent="2023-07-03", ext="2023-10-02", grup=[], cash=[("2023-08-01", 0.44260702986)],
        rights=[("JALL1", "BRJALLD01OR5", 0.03168254, "2023-08-21")]),
    "BR_CVM_025682|2026-06-30": dict(tk="VVEO3", ent="2026-07-01", ext="2026-09-30", grup=[], cash=[],
        rights=[("VVEO1", "BRVVEOD01OR5", 3.0600879315689, "2026-07-02")]),
    "BR_CVM_025747|2024-12-31": dict(tk="IFCM3", ent="2025-01-02", ext="2025-03-31", grup=[], cash=[],
        rights=[("IFCM1", "BRIFCMD03OR9", 0.85529442303, "2025-03-31")]),
    "BR_CVM_025747|2025-03-31": dict(tk="IFCM3", ent="2025-04-01", ext="2025-06-30", grup=[], cash=[],
        rights=[("IFCM11", "BRIFCMD01M15", 0.9273913, "2025-04-17"), ("IFCM12", "BRIFCMD02M14", 0.1315893, "2025-04-17")]),
    "BR_CVM_025747|2025-06-30": dict(tk="IFCM3", ent="2025-07-01", ext="2025-09-30", grup=[("2025-07-31", 0.05)], cash=[],
        rights=[("IFCM1", "BRIFCMD04OR7", 1.120771853, "2025-09-12")]),
    "BR_CVM_025747|2025-09-30": dict(tk="IFCM3", ent="2025-10-01", ext="2026-01-02", grup=[("2025-11-07", 0.05)], cash=[],
        rights=[("IFCM1", "BRIFCMD05OR4", 0.015248780, "2025-11-12")]),
    "BR_CVM_025747|2025-12-31": dict(tk="IFCM3", ent="2026-01-02", ext="2026-03-31", grup=[], cash=[],
        rights=[("IFCM1", "BRIFCMD06OR2", 0.079192354, "2026-01-16"), ("IFCM1", "BRIFCMD07OR0", 0.047876656, "2026-03-27")]),
    "BR_CVM_026123|2024-03-31": dict(tk="ONCO3", ent="2024-04-01", ext="2024-07-01", grup=[], cash=[],
        rights=[("ONCO1", "BRONCOD01OR1", 0.22700391, "2024-05-28")]),
    "BR_CVM_026123|2025-09-30": dict(tk="ONCO3", ent="2025-10-01", ext="2026-01-02", grup=[], cash=[],
        rights=[("ONCO1", "BRONCOD02OR9", 1.03089458391, "2025-10-09")]),
}

def stock(tk):
    s = cot[(cot.ticker == tk) & (cot.bdi_code == "02")].sort_values("date").reset_index(drop=True)
    return s

def p95_abn(tk, ex):
    s = stock(tk)
    s = s[s.date < ex].copy()
    s["lr"] = np.log(s.close_raw / s.close_raw.shift())
    # dia limpo: mesma distribuicao e especificacao sem marca 'E' (ex) na data e na vespera
    s["clean"] = (s.dist_number == s.dist_number.shift()) & (~s.share_spec.str.contains(r"\bE[A-Z]*\b", regex=True))
    s = s[s.clean & s.lr.notna()]
    lb = np.log(bv / bv.shift())
    s["lb"] = s.date.map(lb)
    s = s[s.lb.notna()].tail(250)
    a = (s.lr - s.lb).abs()
    return float(a.quantile(0.95)), len(s)

out = {}
for k, w in W.items():
    s = stock(w["tk"])
    e = s[s.date == w["ent"]].iloc[0]; x = s[s.date == w["ext"]].iloc[0]
    def N_at(d):
        n = 1.0
        for (dg, f) in w["grup"]:
            if dg <= d: n *= f
        return n
    Nx = N_at(w["ext"])
    cash = sum(v * N_at(d) for d, v in w["cash"] if w["ent"] < d <= w["ext"])
    rights_val = 0.0; band = 0.0; piso_band = 0.0; det = []
    gates = []
    by_ex = {}
    for (rt, isin, p, dex) in w["rights"]:
        r = cot[(cot.ticker == rt) & (cot["isin"] == isin) & (cot.date >= dex) & (cot.date <= w["ext"])].sort_values("date")
        last = r.iloc[-1]
        n_ex = N_at(dex)
        val = n_ex * p * last.close_raw * (1 if last.quote_factor == 1 else 1 / last.quote_factor)
        rights_val += val
        b = TICK * p * n_ex / e.close_raw * 100
        band += b
        at_min = abs(last.close_raw - TICK) < 1e-9
        if at_min: piso_band += b
        prev = s[s.date < dex].iloc[-1]
        by_ex.setdefault(dex, [0.0, prev.close_raw, prev.date])
        by_ex[dex][0] += TICK * p
        det.append(dict(direito=rt, isin=isin, prop=p, data_ex=dex, ultimo=last.date, fech=last.close_raw, n_pregoes=len(r),
                        negocios=int(r.trades_count.sum()), negocios_ultimo=int(last.trades_count), qf=int(last.quote_factor),
                        no_minimo=bool(at_min), banda_pp=b, valor_por_acao_inicial=val, n_ex=n_ex))
    for dex, (tp, prev_close, prev_date) in by_ex.items():
        q, n = p95_abn(w["tk"], dex)
        gates.append(dict(data_ex=dex, vespera=prev_date, fech_vespera=prev_close, tique_prop_sobre_vespera=tp / prev_close, p95=q, n=n, ok=tp / prev_close <= q))
    ret = (Nx * x.close_raw + cash + rights_val) / e.close_raw - 1
    ret_sem = (Nx * x.close_raw + cash) / e.close_raw - 1
    out[k] = dict(entrada=e.close_raw, data_entrada=e.date, vol_entrada=e.volume, linha_entrada=int(e.source_line), neg_entrada=int(e.trades_count),
                  saida=x.close_raw, data_saida=x.date, vol_saida=x.volume, linha_saida=int(x.source_line), neg_saida=int(x.trades_count),
                  N=Nx, proventos=cash, direitos=rights_val, retorno=ret, retorno_sem_direito=ret_sem,
                  banda_total_pp=band, banda_piso_pp=piso_band, direitos_det=det, regra_iii=gates,
                  retorno_um_tique=(Nx * x.close_raw + cash + sum(d["n_ex"] * d["prop"] * TICK for d in det)) / e.close_raw - 1)

json.dump(out, open(S + r"\recalc.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
for k, v in out.items():
    print(k, f"ent {v['entrada']} ({v['data_entrada']}, vol {v['vol_entrada']:.0f}, l{v['linha_entrada']}) sai {v['saida']} ({v['data_saida']}, vol {v['vol_saida']:.0f}, l{v['linha_saida']}) N={v['N']}")
    print("   ret", round(v["retorno"], 10), "sem_dir", round(v["retorno_sem_direito"], 10), "um_tique", round(v["retorno_um_tique"], 10),
          "banda", round(v["banda_total_pp"], 6), "piso", round(v["banda_piso_pp"], 6), "prov", v["proventos"])
    for d in v["direitos_det"]:
        print("   ", d)
    for g in v["regra_iii"]:
        print("   iii", g)
