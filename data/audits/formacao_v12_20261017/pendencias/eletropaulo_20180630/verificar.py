"""Pendência Eletropaulo 30/06/2018 (formação v12): verificação da correção proposta (correcao_proposta.parquet).

1. Recalcula o retorno só com a COTAHIST à vista v11 (ELPL3 nas pontas, ELPL1 até a saída) e a proporção relida do texto do aviso,
   sem a série B3 da formação; compara com a linha proposta.
2. Confere esquema e ordem das colunas contra correcoes_v11_2.parquet e correcoes_retorno_v12.parquet, e que a chave
   (BR_CVM_014176, 2018-06-30) não está nas correções da v12.
3. Aplica as correções da v12 mais a linha proposta com marketdata.services.formation_panel.apply_return_corrections (só leitura
   do código, strict=True) às janelas da Eletropaulo na trava v12, e confere que a janela passa a `observed` com o retorno
   proposto e que as outras janelas da companhia não mudam.

Executar da raiz do projeto (depois de reconstruir.py):
  python data/audits/formacao_v12_20261017/pendencias/eletropaulo_20180630/verificar.py
Saída: verificacao.json nesta pasta.
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
ROOT = O.parents[4]
sys.path.insert(0, str(ROOT))
from marketdata.services.formation_panel import apply_return_corrections  # noqa: E402

CID, FD = "BR_CVM_014176", date(2018, 6, 30)
PROP = O / "correcao_proposta.parquet"
V11_2 = ROOT / "data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet"
V12 = ROOT / "data/audits/formacao_v12_20261017/correcoes_retorno_v12.parquet"
RET = ROOT / "data/audits/formacao_v12_20261017/resultado_trava/retornos_formacao.parquet"
COTAHIST = ROOT / "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2018.parquet"
TXT = O / "textos/CVM_ELETROPAULO_2018-07-27_Aviso_aumento_capital_outros.txt"


def main():
    p = pl.read_parquet(PROP)
    m, v12 = pl.read_parquet(V11_2), pl.read_parquet(V12)
    r = p.row(0, named=True)
    out = {"esquema_igual_v11_2": p.schema == m.schema and p.columns == m.columns,
           "esquema_igual_v12": p.schema == v12.schema and p.columns == v12.columns,
           "uma_linha": p.height == 1,
           "chave_ausente_na_v12": v12.filter((pl.col("company_id") == CID) & (pl.col("formation_date") == FD)).height == 0}

    # 1. recálculo independente pela COTAHIST
    txt = re.sub(r"\s+", " ", TXT.read_text("utf8"))
    prop = float(re.search(r"direito à subscrição de (0,\d+) nova ação", txt).group(1).replace(",", "."))
    c = pl.scan_parquet(COTAHIST).filter(pl.col("ticker").is_in(["ELPL3", "ELPL1"])).collect().with_columns(pl.col("date").str.to_date())
    on = c.filter(pl.col("ticker") == "ELPL3")
    p0 = on.filter(pl.col("date") == r["entry"])["close_raw"].item()
    p1 = on.filter(pl.col("date") == r["exit"])["close_raw"].item()
    dirs = c.filter((pl.col("ticker") == "ELPL1") & (pl.col("date") <= r["exit"])).sort("date")
    d_last = dirs["close_per_unit"][-1]
    # marcas ex: o ELPL3 só muda de distribuição uma vez entre as pontas (130 -> 131)
    dist = on.filter(pl.col("date").is_between(r["entry"], r["exit"]))["dist_number"].unique().sort().to_list()
    ret = (p1 + prop * d_last) / p0 - 1
    out |= {"recalculo": {"entrada": p0, "saida": p1, "proporcao_do_texto": prop, "direito_ultimo": d_last,
                          "direito_ultimo_dia": str(dirs["date"][-1]), "distribuicoes_na_janela": dist, "retorno": ret},
            "retorno_igual": abs(ret - r["return"]) < 1e-12,
            "retorno_igual_razao": abs(r["exit_adjusted"] / r["entry_adjusted"] - 1 - r["return"]) <= 1e-9 * (1 + abs(r["return"]))}

    # 3. aplicação pelo programa (strict)
    w = pl.read_parquet(RET).filter(pl.col("company_id") == CID)
    keys = w.select("company_id", "formation_date")
    corr = pl.concat([v12, p]).join(keys, on=["company_id", "formation_date"], how="semi")
    base = apply_return_corrections(w, v12.join(keys, on=["company_id", "formation_date"], how="semi"), strict=True)
    novo = apply_return_corrections(w, corr, strict=True)
    alvo = novo.filter(pl.col("formation_date") == FD).row(0, named=True)
    cols = ["formation_date", "return_yahoo_adj", "return_status", "return_correction_type"]
    outras_iguais = base.filter(pl.col("formation_date") != FD).select(cols).equals(novo.filter(pl.col("formation_date") != FD).select(cols))
    out |= {"aplicacao": {"return_status": alvo["return_status"], "return_yahoo_adj": alvo["return_yahoo_adj"],
                          "return_correction_type": alvo["return_correction_type"], "technical_available": alvo["technical_available"],
                          "excess_return": alvo["excess_return"], "benchmark_return": alvo["benchmark_return"],
                          "status_antes": base.filter(pl.col("formation_date") == FD)["return_status"].item()},
            "aplicacao_ok": alvo["return_status"] == "observed" and abs(alvo["return_yahoo_adj"] - r["return"]) < 1e-12,
            "outras_janelas_iguais": outras_iguais}
    out["tudo_ok"] = all(v for k, v in out.items() if isinstance(v, bool))
    (O / "verificacao.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    if not out["tudo_ok"]:
        raise SystemExit("verificação reprovada")


if __name__ == "__main__":
    main()
