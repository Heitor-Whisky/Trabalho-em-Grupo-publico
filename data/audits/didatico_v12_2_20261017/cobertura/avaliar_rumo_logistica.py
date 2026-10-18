"""Avaliação da Rumo Logística (CVM 23450) como emissora própria (item 4 da revisão da auditoria independente da v12.1): teto do ganho.

Executar da raiz: python data/audits/didatico_v12_2_20261017/cobertura/avaliar_rumo_logistica.py
Sem misturar identidades: a Rumo Logística entraria com as suas próprias demonstrações e a sua própria ação (RUMO3, BRRUMOACNOR3). Mede, só
com os dados locais e as regras vigentes da formação e da base:
- documentos: ITR e DFP da CVM 23450 nas ZIPs locais da CVM;
- negociação: pregões do RUMO3 no lote padrão (COTAHIST à vista, BDI 02);
- formações possíveis: datas comuns da formação (fim de trimestre) em que o RUMO3 é negociado na data e tem um ano completo de histórico
  (regra de liquidez: a janela de um ano começa depois do primeiro pregão em todas as outras);
- maturação: formações anteriores elegíveis próprias (exige 4); sem elas, só entrariam contando a ALL (CVM 17450) como antecessora, uma
  cadeia ALL > Rumo Logística > Rumo S.A. (a própria 17450) que exigiria uma regra nova;
- custo: rodada contábil da companhia nova e a correção de sucessão da janela que termina no RAIL3.
Saída: resultado.json nesta pasta.
"""
import glob
import io
import json
import zipfile
from datetime import date
from pathlib import Path

import pandas as pd
import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
CVM = 23450
BASE = ROOT / "data/exports/mestrado_didatico_v12_2_20261017/base_principal.parquet"


def documents():
    found = []
    for z in sorted(glob.glob(str(ROOT / "data/raw/cvm/**/*.zip"), recursive=True) + glob.glob(str(ROOT / "data/research/round3/raw/*.zip"))):
        name = Path(z).name.lower()
        if not (name.startswith(("itr_cia_aberta_", "dfp_cia_aberta_")) and any(y in name for y in ("2014", "2015", "2016", "2017"))):
            continue
        zf = zipfile.ZipFile(z)
        main = [n for n in zf.namelist() if n.lower() == name.replace(".zip", ".csv")]
        if not main:
            continue
        df = pd.read_csv(io.BytesIO(zf.read(main[0])), sep=";", encoding="latin1", dtype=str, usecols=lambda c: c in ("CD_CVM", "DT_REFER", "VERSAO"))
        x = df[df.CD_CVM.astype(str).str.lstrip("0") == str(CVM)]
        found += [{"arquivo": Path(z).name, "referencia": r} for r in sorted(x.DT_REFER.unique())]
    return found


def main():
    docs = documents()
    q = (pl.scan_parquet(sorted(glob.glob(str(VISTA / "*.parquet")))).filter((pl.col("ticker") == "RUMO3") & (pl.col("bdi_code") == "02"))
         .select(pl.col("date").str.to_date()).collect().sort("date"))
    first, last = q["date"].min(), q["date"].max()
    quarters = [date(y, m, d) for y in (2015, 2016, 2017) for m, d in ((3, 31), (6, 30), (9, 30), (12, 31))]
    possible = []
    for fd in quarters:
        window_start = date(fd.year - 1, fd.month, fd.day if fd.month != 2 else 28)
        listed = first <= fd <= last
        full_year = first <= window_start
        possible.append({"formacao": str(fd), "negociado_na_data": listed, "ano_completo_de_historico": listed and full_year})
    eligible = [p["formacao"] for p in possible if p["ano_completo_de_historico"]]
    base = pl.read_parquet(BASE, columns=["company_id"]).height
    result = {"documentos_cvm_23450": docs, "rumo3_primeiro_pregao": str(first), "rumo3_ultimo_pregao": str(last), "rumo3_pregoes": q.height,
              "formacoes": possible, "formacoes_elegiveis_pela_liquidez": eligible,
              "formacoes_anteriores_proprias_na_primeira": 0,
              "teto_de_linhas": len(eligible),
              "condicoes": ["rodada contábil da CVM 23450 (companhia fora do painel v12)",
                            "maturação pela ALL (CVM 17450) como antecessora, numa cadeia ALL > Rumo Logística > Rumo S.A. (a própria 17450)",
                            "correção de sucessão na janela de 31/12/2016, cuja saída (31/03/2017) já é no RAIL3"],
              "linhas_da_base_v12_2": base, "ganho_relativo_maximo": len(eligible) / base,
              "decisao": "avaliada e não incluída: o teto é de 3 linhas (0,03% da base), todas condicionadas a uma regra nova de antecessora e a uma rodada contábil",
              "inputs": {str(BASE.relative_to(ROOT)): compute_file_sha256(BASE)}, "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "resultado.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in result.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
