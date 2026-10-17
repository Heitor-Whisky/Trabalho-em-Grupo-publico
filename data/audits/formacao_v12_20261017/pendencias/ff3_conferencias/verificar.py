"""Conferências do FF3 (formação v12): verificação da correção proposta (correcoes_propostas.parquet, Contax 31/12/2019).

1. Recalcula o retorno só com a COTAHIST à vista v11 (LIQO3 na entrada, ATMP3 na saída, LIQO1 até a saída) e a proporção relida do
   texto do aviso de 06/01/2020 (E10), sem a série B3 da formação; compara com a linha proposta.
2. Confere o esquema e a ordem das colunas contra correcoes_v11_2.parquet e correcoes_retorno_v12.parquet, e que a chave
   (BR_CVM_019100, 2019-12-31) está na v12 como suspend (a linha proposta a substitui).
3. Aplica as correções da v12, com a linha suspend trocada pela proposta, com marketdata.services.formation_panel.apply_return_corrections
   (só leitura do código, strict=True) às janelas da Contax na trava v12; confere que a janela passa a `observed` com o retorno
   proposto e que as outras janelas da companhia não mudam.

Executar da raiz do projeto (depois de conferir.py):
  PYTHONUTF8=1 python data/audits/formacao_v12_20261017/pendencias/ff3_conferencias/verificar.py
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

CID, FD = "BR_CVM_019100", date(2019, 12, 31)
PROP = O / "correcoes_propostas.parquet"
V11_2 = ROOT / "data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet"
V12 = ROOT / "data/audits/formacao_v12_20261017/correcoes_retorno_v12.parquet"
RET = ROOT / "data/audits/formacao_v12_20261017/resultado_trava/retornos_formacao.parquet"
COTAHIST = ROOT / "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2020.parquet"
TXT = ROOT / "data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/textos/aviso_LIQO3_2020-01-10_019100IPE060120200104383605-25.txt"
K = ["company_id", "formation_date"]


def main():
    p = pl.read_parquet(PROP)
    m, v12 = pl.read_parquet(V11_2), pl.read_parquet(V12)
    r = p.row(0, named=True)
    old = v12.filter((pl.col("company_id") == CID) & (pl.col("formation_date") == FD))
    out = {"esquema_igual_v11_2": p.schema == m.schema and p.columns == m.columns,
           "esquema_igual_v12": p.schema == v12.schema and p.columns == v12.columns,
           "uma_linha": p.height == 1,
           "chave_na_v12_como_suspend": old.height == 1 and old["correction_type"].item() == "suspend"}

    # 1. recálculo independente pela COTAHIST e pelo texto do aviso
    txt = re.sub(r"\s+", " ", TXT.read_text("utf8", errors="replace"))
    prop = float(re.search(r"subscrição de (\d+,\d+) novas ações", txt).group(1).replace(",", "."))
    c = pl.scan_parquet(COTAHIST).filter(pl.col("ticker").is_in(["LIQO3", "ATMP3", "LIQO1"])).collect().with_columns(pl.col("date").str.to_date())
    p0 = c.filter((pl.col("ticker") == "LIQO3") & (pl.col("date") == r["entry"])).row(0, named=True)
    p1 = c.filter((pl.col("ticker") == "ATMP3") & (pl.col("date") == r["exit"])).row(0, named=True)
    dirs = c.filter((pl.col("ticker") == "LIQO1") & (pl.col("date") <= r["exit"])).sort("date")
    gap = c.filter(pl.col("ticker").is_in(["LIQO3", "ATMP3"]) & pl.col("date").is_between(date(2020, 3, 20), date(2020, 3, 26))).sort("date")
    ret = (p1["close_raw"] + prop * dirs["close_per_unit"][-1]) / p0["close_raw"] - 1
    out |= {"recalculo": {"entrada": p0["close_raw"], "entrada_volume": p0["volume"], "saida": p1["close_raw"], "saida_volume": p1["volume"],
                          "proporcao_do_texto": prop, "direito_ultimo": dirs["close_per_unit"][-1], "direito_ultimo_dia": str(dirs["date"][-1]),
                          "troca_de_codigo": gap.select("date", "ticker", "isin", "bdi_code", "close_raw").to_dicts(), "retorno": ret},
            "retorno_igual": abs(ret - r["return"]) < 1e-12,
            "volumes_iguais": p0["volume"] == r["entry_volume"] and p1["volume"] == r["exit_volume"],
            "retorno_igual_razao": abs(r["exit_adjusted"] / r["entry_adjusted"] - 1 - r["return"]) <= 1e-9 * (1 + abs(r["return"]))}

    # 3. aplicação pelo programa (strict)
    w = pl.read_parquet(RET).filter(pl.col("company_id") == CID)
    keys = w.select(K)
    cur = v12.join(keys, on=K, how="semi")
    new = pl.concat([cur.filter(~((pl.col("company_id") == CID) & (pl.col("formation_date") == FD))), p])
    base = apply_return_corrections(w, cur, strict=True)
    novo = apply_return_corrections(w, new, strict=True)
    alvo = novo.filter(pl.col("formation_date") == FD).row(0, named=True)
    cols = ["formation_date", "return_yahoo_adj", "return_status", "return_correction_type"]
    outras = base.filter(pl.col("formation_date") != FD).select(cols).equals(novo.filter(pl.col("formation_date") != FD).select(cols))
    out |= {"aplicacao": {"status_antes": base.filter(pl.col("formation_date") == FD)["return_status"].item(), "return_status": alvo["return_status"],
                          "return_yahoo_adj": alvo["return_yahoo_adj"], "return_correction_type": alvo["return_correction_type"],
                          "technical_available": alvo["technical_available"], "benchmark_return": alvo["benchmark_return"],
                          "excess_return": alvo["excess_return"]},
            "aplicacao_ok": alvo["return_status"] == "observed" and abs(alvo["return_yahoo_adj"] - r["return"]) < 1e-12,
            "outras_janelas_iguais": outras,
            "chaves_unicas": not new.select(K).is_duplicated().any()}
    out["tudo_ok"] = all(v for v in out.values() if isinstance(v, bool))
    (O / "verificacao.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    if not out["tudo_ok"]:
        raise SystemExit("verificação reprovada")


if __name__ == "__main__":
    main()
