"""Auditoria independente v12.3 - área 4: setor por predominância (> 50% da receita líquida).

Executar da raiz do projeto:
    PYTHONUTF8=1 MKL_THREADING_LAYER=sequential python data/audits/auditoria_independente_v12_3_20261018/auditar_setor.py
1. Lê nos textos das demonstrações (setor_predominancia/textos) as tabelas de segmento de três afirmações (CSU 2025, Dexxos 2019,
   Embpar 2020) e uma de controle (São Carlos 2019), localizando as linhas pelo rótulo (não pelo número de linha citado), e refaz a
   participação do segmento predominante na receita líquida.
2. Confere, nas bases v12.3 e v12.2, que o setor só mudou nas companhias e nos períodos de periodos_setor.json e que setor_fca_na_data
   não mudou.
Saídas: resultado_setor.json e setor_linhas_por_periodo.csv nesta pasta.
"""
import hashlib
import json
import re
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = ROOT / "data/audits/auditoria_independente_v12_3_20261018"
SP = ROOT / "data/audits/didatico_v12_3_20261018/setor_predominancia"
T = SP / "textos"
B3 = ROOT / "data/exports/mestrado_didatico_v12_3_20261018/base_principal.parquet"
B2 = ROOT / "data/exports/mestrado_didatico_v12_2_20261017/base_principal.parquet"
NUM = re.compile(r"\(?-?\d{1,3}(?:\.\d{3})+\)?|\(?-?\d+\)?")


def nums(line):
    out = []
    for m in NUM.findall(line):
        neg = m.startswith("(") or m.startswith("-")
        v = float(m.strip("()-").replace(".", ""))
        out.append(-v if neg else v)
    return out


def lines(name):
    return (T / name).read_text(encoding="utf8", errors="replace").splitlines()


def find(ls, pattern, start=0):
    rx = re.compile(pattern)
    for i in range(start, len(ls)):
        if rx.search(ls[i]):
            return i
    return None


def main():
    res = {"inputs": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in [B3, B2, SP / "periodos_setor.json", T / "BR_CVM_020044_2025_DF.txt", T / "BR_CVM_016632_2019_DF.txt",
                                T / "BR_CVM_015458_2020_DF.txt", T / "BR_CVM_013781_2019_DF.txt"]}}
    checks = {}
    # CSU 2025: note 29, consolidated table, 'Receita líquida de prestação de serviços' -> CSU Pays 2025, CSU Pays 2024, CSU DX 2025, CSU DX 2024
    ls = lines("BR_CVM_020044_2025_DF.txt")
    i0 = find(ls, r"INFORMAÇÕES POR SEGMENTO")
    i1 = find(ls, r"^\s*Consolidado\s*$", i0)
    i = find(ls, r"Receita líquida de prestação de serviços", i1)
    v = nums(ls[i])
    pays, dx = v[0], v[2]
    checks["CSU_2025"] = {"linha": i + 1, "texto": ls[i].strip(), "CSU_Pays": pays, "CSU_DX": dx, "participacao_predominante": round(pays / (pays + dx), 4),
                          "afirmado": 0.626, "segmento": "CSU Pays (processamento de cartões e meios de pagamento)"}
    # Dexxos 2019: note 26, 'Receita Líquida' -> Químico, Tubos, (Holding/Eliminação '-'), Total; then 2018
    ls = lines("BR_CVM_016632_2019_DF.txt")
    i0 = find(ls, r"Informações por segmento")
    i = find(ls, r"^\s*Receita Líquida\s", i0)
    v = nums(ls[i])
    q, tb, tot = v[0], v[1], v[2]
    checks["Dexxos_2019"] = {"linha": i + 1, "texto": ls[i].strip()[:160], "quimico": q, "tubos": tb, "total": tot, "soma_confere": abs(q + tb - tot) < 1,
                             "participacao_predominante": round(q / tot, 4), "afirmado": 0.647, "segmento": "Químico (resinas, formol, metanol)"}
    # Embpar 2020: note 29; the table is garbled by the PDF extraction: Florestal on the 'Receita Líquida' line, Veículos pesados on the next
    ls = lines("BR_CVM_015458_2020_DF.txt")
    i0 = find(ls, r"29 Informações por segmento")
    i = find(ls, r"^\s*Receita Líquida\s", i0)
    flo = nums(ls[i])[0]
    tot = nums(ls[i])[-1]
    nxt = nums(ls[i + 1])
    vp = [x for x in nxt if x > 0 and abs(flo + x - tot) < 1]
    checks["Embpar_2020"] = {"linhas": [i + 1, i + 2], "texto": [ls[i].strip()[:160], ls[i + 1].strip()[:160]], "florestal": flo, "veiculos_pesados": vp[0] if vp else None,
                             "total": tot, "participacao_predominante": round(vp[0] / tot, 4) if vp else None, "afirmado": 0.712,
                             "segmento": "Veículos pesados (concessionária Scania)", "nota": "a soma Florestal + Veículos pesados = total consolidado confirma a leitura da tabela desalinhada"}
    # São Carlos 2019 (control): look for 'Office' share near the cited lines
    ls = lines("BR_CVM_013781_2019_DF.txt")
    hits = [(k + 1, ls[k].strip()[:200]) for k in range(len(ls)) if re.search(r"58,6", ls[k])]
    checks["SaoCarlos_2019_ocorrencias_58_6"] = hits[:5]
    for k, c in checks.items():
        if isinstance(c, dict) and c.get("participacao_predominante") is not None:
            c["confere_com_afirmado_0_1pp"] = abs(c["participacao_predominante"] - c["afirmado"]) <= 0.001
            c["acima_de_50pct"] = c["participacao_predominante"] > 0.5
    res["afirmacoes"] = checks

    # application of sector_periods
    per = json.loads((SP / "periodos_setor.json").read_text(encoding="utf8"))["sector_periods"]
    cols = ["company_id", "formation_date", "sector", "macro_sector", "setor_fca_na_data", "macrossetor_fca_na_data"]
    b3 = pl.read_parquet(B3, columns=cols)
    b2 = pl.read_parquet(B2, columns=cols).rename({c: c + "_v2" for c in cols[2:]})
    j = b3.join(b2, on=["company_id", "formation_date"])
    changed = j.filter(pl.col("sector") != pl.col("sector_v2"))
    rows = []
    allowed = pl.lit(False)
    for p in per:
        cond = pl.col("company_id") == p["company_id"]
        if p.get("start"):
            cond = cond & (pl.col("formation_date") >= pl.lit(p["start"]).str.to_datetime())
        if p.get("end"):
            cond = cond & (pl.col("formation_date") <= pl.lit(p["end"]).str.to_datetime())
        allowed = allowed | cond
        inside = j.filter(cond)
        rows.append(dict(company_id=p["company_id"], inicio=p.get("start"), fim=p.get("end"), setor_aplicado=p["sector"], linhas_no_periodo=inside.height,
                         linhas_com_setor_aplicado=int((inside["sector"] == p["sector"]).sum()),
                         linhas_da_empresa_fora_do_periodo_alteradas=changed.filter((pl.col("company_id") == p["company_id"]) & ~cond).height))
    pl.DataFrame(rows).write_csv(OUT / "setor_linhas_por_periodo.csv")
    res["periodos"] = rows
    res["linhas_alteradas"] = changed.height
    res["linhas_alteradas_fora_dos_periodos"] = changed.filter(~allowed).height
    res["linhas_nos_periodos_sem_setor_aplicado"] = j.filter(allowed).filter(
        ~pl.col("sector").is_in([p["sector"] for p in per])).height
    res["setor_fca_na_data_alterado"] = j.filter(pl.col("setor_fca_na_data").ne_missing(pl.col("setor_fca_na_data_v2"))).height
    res["macrossetor_fca_na_data_alterado"] = j.filter(pl.col("macrossetor_fca_na_data").ne_missing(pl.col("macrossetor_fca_na_data_v2"))).height
    res["macro_sector_por_setor_consistente"] = (b3.group_by("sector").agg(pl.col("macro_sector").n_unique().alias("n")).filter(pl.col("n") > 1).height == 0)
    (OUT / "resultado_setor.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
