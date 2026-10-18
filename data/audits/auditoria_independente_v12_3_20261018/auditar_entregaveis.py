"""Auditoria independente v12.3 - área 6: coerência dos entregáveis (planilha, Gretl, catálogo, manifesto e números do LEIA_ME).

Executar da raiz do projeto:
    PYTHONUTF8=1 MKL_THREADING_LAYER=sequential python data/audits/auditoria_independente_v12_3_20261018/auditar_entregaveis.py
O Gretl (gretlcli) roda numa cópia temporária de abrir_no_gretl.inp e base_gretl.csv fora do projeto; a saída fica nesta pasta
(gretl_reexecucao.txt). Saídas: entregaveis_excel_conferencia.csv, entregaveis_manifesto.csv, resultado_entregaveis.json.
"""
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

ROOT = Path.cwd()
OUT = ROOT / "data/audits/auditoria_independente_v12_3_20261018"
D3 = ROOT / "data/exports/mestrado_didatico_v12_3_20261018"
XL = ROOT / "BASE_ESTUDO_MESTRADO_v12_3.xlsx"
CAT = ROOT / "ENTREGA_FINAL/catalogo.json"
EST = ROOT / "data/audits/estimacao_v12_3_20261018/v12_3"
EST2 = ROOT / "data/audits/estimacao_v12_2_20261017/v12_2"
CLASS = ROOT / "data/audits/didatico_v12_3_20261018/capitalizacao/classificacao.csv"
GRETL = Path("C:/Program Files/gretl/gretlcli.exe")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def same(a, v):
    if pd.api.types.is_bool_dtype(a) or a.dropna().map(type).eq(bool).all() and a.notna().any():
        vv = v.map(lambda x: {"sim": True, "não": False, True: True, False: False}.get(x, x) if pd.notna(x) else np.nan)
        return a.astype("object").where(a.notna(), None).eq(vv.where(vv.notna(), None)) | (a.isna() & vv.isna())
    if pd.api.types.is_numeric_dtype(a):
        return pd.Series(np.isclose(pd.to_numeric(a, errors="coerce"), pd.to_numeric(v, errors="coerce"), rtol=1e-10, atol=1e-8, equal_nan=True), index=a.index)
    if pd.api.types.is_datetime64_any_dtype(a):
        return pd.to_datetime(a).eq(pd.to_datetime(v)) | (a.isna() & v.isna())
    return a.astype(str).where(a.notna(), "").eq(v.astype(str).where(v.notna(), ""))


def main():
    res = {"inputs": {str(p.relative_to(ROOT)): sha(p) for p in [XL, CAT, D3 / "base_principal.parquet", D3 / "abrir_no_gretl.inp"]}}
    base = pd.read_parquet(D3 / "base_principal.parquet")
    # ---------- Excel
    w = openpyxl.load_workbook(XL, read_only=True, data_only=True)
    res["excel_abas"] = w.sheetnames
    it = w["Base"].iter_rows(values_only=True)
    first = next(it)
    if "company_id" in first:
        cols = list(first)
    else:
        cols = list(next(it))
    x = pd.DataFrame(list(it), columns=cols)
    pres = [[c for c in r if c is not None] for r in w["Apresentação"].iter_rows(values_only=True)]
    key_rows = [[c for c in r if c is not None] for r in w["Números-chave"].iter_rows(values_only=True)]
    resultados = [[c for c in r if c is not None] for r in w["Resultados"].iter_rows(values_only=True)]
    w.close()
    key = ["company_id", "formation_date"]
    x["formation_date"] = pd.to_datetime(x["formation_date"])
    b = base.copy()
    b["formation_date"] = pd.to_datetime(b["formation_date"])
    res["excel_linhas"] = len(x)
    res["excel_colunas"] = len(cols)
    res["excel_colunas_fora_da_base"] = [c for c in cols if c not in b.columns]
    res["excel_tem_colunas_v12_3"] = all(c in cols for c in ["ln_me", "bm_winsor", "complete_mercado", "capitalizacao_direitos_economicos", "capitalizacao_corrigida", "sector", "macro_sector"])
    res["excel_tem_market_value"] = "market_value" in cols
    x = x.set_index(key).sort_index()
    b = b.set_index(key).sort_index()
    res["excel_chaves_iguais"] = bool(x.index.equals(b.index))
    checks = []
    if res["excel_chaves_iguais"]:
        for c in x.columns:
            if c not in b.columns:
                continue
            a = b[c].reset_index(drop=True)
            v = x[c].reset_index(drop=True)
            if c == "split":
                v = v.replace({"construção": "construction", "teste": "test"})
            if c in ("reference_date", "knowledge_date", "entry_date", "exit_date", "return_known_date"):
                a, v = pd.to_datetime(a), pd.to_datetime(v)
            ok = same(a, v)
            checks.append(dict(coluna=c, divergencias=int((~ok).sum())))
    ch = pd.DataFrame(checks)
    ch.to_csv(OUT / "entregaveis_excel_conferencia.csv", index=False)
    res["excel_celulas_comparadas"] = int(len(x) * len(ch))
    res["excel_colunas_com_divergencia"] = ch[ch.divergencias > 0].to_dict("records")
    res["excel_apresentacao_linha_versao"] = pres[1] if len(pres) > 1 else None
    res["excel_resultados_amostra"] = resultados[3:9]
    flat = " ".join(str(c) for r in key_rows for c in r)
    res["excel_numeros_chave_cita_8005"] = ("8005" in flat.replace(".", "")) or ("8.005" in flat)
    tot_rows = [r for r in key_rows if r and str(r[0]).lower().startswith("total")]
    res["excel_numeros_chave_total"] = tot_rows[:2]

    # ---------- Gretl
    res["abrir_no_gretl_existe"] = (D3 / "abrir_no_gretl.inp").exists()
    res["saida_gretl_existe"] = (D3 / "saida_gretl.txt").exists()
    if GRETL.exists():
        with tempfile.TemporaryDirectory() as tmp:
            for f in ["abrir_no_gretl.inp", "base_gretl.csv", "restricoes_gretl.inp"]:
                if (D3 / f).exists():
                    shutil.copy2(D3 / f, tmp)
            p = subprocess.run([str(GRETL), "-b", "abrir_no_gretl.inp"], cwd=tmp, capture_output=True, text=True, encoding="utf8", errors="replace", timeout=600)
            (OUT / "gretl_reexecucao.txt").write_text(p.stdout + "\n--- stderr ---\n" + p.stderr, encoding="utf8")
            res["gretl_codigo_saida"] = p.returncode
            vals = dict(re.findall(r"^([A-Z0-9_]+)=([-\d.]+)\s*$", p.stdout, flags=re.M))
            res["gretl_contagens"] = {k: vals[k] for k in vals if k in ("INPUT_ROWS", "USABLE_ROWS", "COMMON_SAMPLE_ROWS") or "MARKET" in k or "BM" in k
                                      or "CAPITALIZ" in k or "ECONOMIC" in k or "CORRECTED_CAP" in k or "PRICE_BELOW" in k}
            res["gretl_erros"] = len(re.findall(r"(?i)\berro\b|\berror\b", p.stdout))
    gr = pd.read_parquet(D3 / "base_gretl.parquet")
    cfg = json.loads((D3 / "config_used.json").read_text(encoding="utf8"))
    mapping = cfg.get("gretl_export", {}).get("columns", {})
    gm = []
    bb = base.reset_index(drop=True)
    for orig, alias in mapping.items():
        if orig in ("ln_me", "bm_winsor", "bm", "complete_mercado", "market_value", "sector", "macro_sector", "capitalizacao_corrigida", "capitalizacao_direitos_economicos") and alias in gr:
            exp = bb[orig].where(bb[orig + "_admissible"]) if cfg["gretl_export"].get("inadmissible_originals_as_na") and orig + "_admissible" in bb else bb[orig]
            m = gr.merge(bb[["company_id", "formation_date"]].assign(_e=exp), on=["company_id", "formation_date"], how="left") if "company_id" in gr else None
            if m is not None:
                gm.append(dict(original=orig, alias=alias, divergencias=int((~same(m["_e"].reset_index(drop=True), m[alias].reset_index(drop=True))).sum())))
    res["gretl_mapeamento_mercado"] = gm

    # ---------- catalog
    cat = json.loads(CAT.read_text(encoding="utf8"))
    cks = {}
    for k in ["didactic_base", "estimation_results", "same_sample_comparison", "study_workbook", "formation_panel"]:
        v = cat.get(k)
        p = ROOT / v if isinstance(v, str) else None
        cks[k] = dict(valor=v, existe=bool(p and p.exists()), contem_v12_3=bool(v and "v12_3" in v))
    res["catalogo"] = cks
    res["catalogo_status"] = cat.get("status")

    # ---------- manifest of the delivery
    man = json.loads((D3 / "manifest.json").read_text(encoding="utf8"))
    mrows = []
    for f, h in man.get("outputs", {}).items():
        p = D3 / f
        mrows.append(dict(arquivo=f, existe=p.exists(), confere=p.exists() and sha(p) == h))
    mdf = pd.DataFrame(mrows)
    mdf.to_csv(OUT / "entregaveis_manifesto.csv", index=False)
    res["manifesto_arquivos"] = len(mdf)
    res["manifesto_divergentes"] = mdf[~mdf.confere].arquivo.tolist()
    res["manifesto_summary"] = {k: man["summary"].get(k) for k in ["observations", "companies"]}

    # ---------- CSV x parquet (sample of columns)
    csv = pd.read_csv(D3 / "base_principal.csv", usecols=["company_id", "formation_date", "market_value", "ln_me", "bm", "bm_winsor", "complete_mercado", "sector",
                                                           "capitalizacao_corrigida", "capitalizacao_direitos_economicos"], low_memory=False)
    csv["formation_date"] = pd.to_datetime(csv["formation_date"])
    pq = base[csv.columns].copy()
    pq["formation_date"] = pd.to_datetime(pq["formation_date"])
    mm = pq.merge(csv, on=key, suffixes=("", "_csv"))
    res["csv_parquet_linhas"] = len(mm)
    res["csv_parquet_divergencias"] = {c: int((~same(mm[c], mm[c + "_csv"])).sum()) for c in csv.columns if c not in key}

    # ---------- LEIA_ME numbers
    leia = (D3 / "LEIA_ME_BASE_DIDATICA_V12_3.md").read_text(encoding="utf8")
    o = pd.read_csv(EST / "fora_da_amostra.csv")
    o2 = pd.read_csv(EST2 / "fora_da_amostra.csv")
    cls = pd.read_csv(CLASS)
    nums = {
        "linhas": len(base), "companhias": int(base.company_id.nunique()),
        "ampliado": int(base.complete_ampliado.sum()), "mercado": int(base.complete_mercado.sum()),
        "preco_abaixo_1": int(base.preco_abaixo_1.fillna(False).sum()),
        "capitalizacao_corrigida": int(base.capitalizacao_corrigida.fillna(False).sum()),
        "capitalizacao_direitos_economicos": int(base.capitalizacao_direitos_economicos.fillna(False).sum()),
        "direitos_no_mercado": int((base.capitalizacao_direitos_economicos.fillna(False) & base.complete_mercado).sum()),
        "sinais_classificados": len(cls), "sinais_por_destino": cls.destino.value_counts().to_dict(),
        "motivos_mantidos": cls[cls.destino == "mantido"].motivo.str.split(":").str[0].value_counts().to_dict(),
    }
    res["numeros_recalculados"] = nums
    res["leia_me_cita"] = {"9.317": "9.317" in leia, "320": "320 companhias" in leia, "9.132": "9.132" in leia, "8.005": "8.005" in leia,
                           "8.530": "8.530" in leia, "173": "173 linhas" in leia, "77": "77 linhas" in leia, "15 linhas da Track": "15 linhas da Track" in leia,
                           "167 sinais": "167 sinais" in leia, "29 corrigidos": "29 foram corrigidos" in leia, "691": "691 linhas" in leia}
    # out-of-sample claims
    sel = (o.amostra == "completa") & (o.winsorizacao == "1_99") & (o.variante == "base")
    r2c = [c for c in o.columns if c.startswith("r2")]
    res["fora_colunas_r2"] = r2c
    rc = "r2_fora" if "r2_fora" in o.columns else r2c[0]
    res["fora_principal_completa_max_r2"] = float(o.loc[sel, rc].max())
    q = (o.amostra == "completa") & (o.winsorizacao == "1_99") & (o.variante == "base") & (o.dependente == "retorno") & (o.conjunto == "mercado")
    q2 = (o2.amostra == "completa") & (o2.dependente == "retorno") & (o2.conjunto == "mercado")
    res["fora_mercado_retorno_v12_3"] = o.loc[q, ["modelo", "minimo_treino", rc]].round(4).to_dict("records")
    res["fora_mercado_retorno_v12_2"] = o2.loc[q2, ["modelo", "minimo_treino", rc]].round(4).to_dict("records")
    pos = o[o[rc] > 0]
    res["fora_r2_positivos"] = pos.groupby(["modelo", "amostra", "winsorizacao", "variante"])[rc].max().round(4).reset_index().to_dict("records")
    (OUT / "resultado_entregaveis.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str)[:15000])


if __name__ == "__main__":
    main()
