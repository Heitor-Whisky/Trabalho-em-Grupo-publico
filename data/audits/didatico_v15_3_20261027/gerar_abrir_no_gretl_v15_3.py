"""Script do Gretl da base v15.3 e a conferência da importação, executada no Gretl (gretlcli).

Executar da raiz, depois da base v15.3: python data/audits/didatico_v15_3_20261027/gerar_abrir_no_gretl_v15_3.py
Parte do script da v15.2 (data/audits/didatico_v15_2_20261026/abrir_no_gretl_v15_2.inp: calendário civil preservado, conferências do
calendário e das marcas), troca o cabeçalho e acrescenta, depois de setobs, a conferência da escala do valor de mercado:
- V153_MV_JUMPS_30X: trimestres civis vizinhos da companhia em que ln_me muda mais que ln 30 além do retorno da janela entre eles
  (ln_me − ln_me(−1) − ln(1 + ret3m_pct(−1)/100)); na v15.2 eram 8, dos quais 7 eram erros de escala da capitalização; o que fica
  na v15.3 é variação de capital (aumento de capital em recuperação judicial), não escala;
- V153_CAP_FIXED_ROWS: linhas com capitalização corrigida (cap_fixed), as da v12.3 e as 8 da v15.3.
Grava abrir_no_gretl_v15_3.inp nesta pasta e abrir_no_gretl.inp e calendario_gretl.csv na entrega, roda o gretlcli em lote na pasta da
entrega e confere cada contagem com base_principal.parquet. Falha se o Gretl falhar ou uma contagem divergir.
Saídas: gretl_v15_3.log e gretl_v15_3.json.
"""
import json
import math
import re
import subprocess
from pathlib import Path

import polars as pl

from marketdata.sources.cvm.version_selection import formation_calendar

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SRC = ROOT / "data/audits/didatico_v15_2_20261026/abrir_no_gretl_v15_2.inp"
BASE = ROOT / "data/exports/mestrado_didatico_v15_3_20261027"
GRETL = Path("C:/Program Files/gretl/gretlcli.exe")
OLD_HEADER = ("# Executar a partir da pasta desta entrega (base v15.2: a v15.1 com o calendário civil preservado no Gretl e as marcas formacao_2011\n"
              "# e revisao_conhecida_nao_usada; mesmas linhas, valores, regras e cenários da v15.1); não estima regressão.\n")
HEADER = ("# Executar a partir da pasta desta entrega (base v15.3: a v15.2 com a escala do valor de mercado corrigida em 8 linhas, ln_me e\n"
          "# bm delas e bm_w das datas afetadas; mesmas linhas, regras e cenários da v15.2); não estima regressão.\n")
ANCHOR = 'printf "V152_PERIODS='
JUMP = 30
CHECKS = r"""# v15.3: escala do valor de mercado. Variação de ln_me entre trimestres civis vizinhos além do retorno da janela entre eles; acima de
# ln 30 (cerca de 30 vezes), só variação de capital documentada, não quantidade de ações em milhares (a v15.2 tinha 7 desses erros).
series v153_mv_resid = ln_me - ln_me(-1) - log(1 + ret3m_pct(-1) / 100)
scalar v153_mv_jumps = sum(!missing(v153_mv_resid) && abs(v153_mv_resid) > log({jump}))
scalar v153_cap_fixed = sum(cap_fixed)
printf "V153_MV_JUMPS_30X=%.0f\nV153_CAP_FIXED_ROWS=%.0f\n", v153_mv_jumps, v153_cap_fixed
"""


def period(d):
    return int(d[:4]) * 4 + (int(d[5:7]) - 1) // 3


def jumps(b):
    """The same count as V153_MV_JUMPS_30X, by the civil quarter in base_principal."""
    s = b.select("company_id", "signal_period_id", "ln_me", "return_future_pct").sort("company_id", "signal_period_id")
    s = s.with_columns(*[pl.col(c).shift().over("company_id").alias(c + "_prev") for c in ("signal_period_id", "ln_me", "return_future_pct")])
    r = (pl.col("ln_me") - pl.col("ln_me_prev") - (1 + pl.col("return_future_pct_prev") / 100).log()).abs()
    return s.filter((pl.col("signal_period_id") - pl.col("signal_period_id_prev") == 1) & (r > math.log(JUMP))).height


def main():
    b = pl.read_parquet(BASE / "base_principal.parquet")
    g = pl.read_csv(BASE / "base_gretl.csv", infer_schema_length=0, columns=["firm_id", "time_id"])
    present = set(b["signal_period_id"].to_list())
    first, last = min(present), max(present)
    calendar = [period(d) for d in formation_calendar("2011-06-30", "2026-06-30")]
    if calendar[0] != first or calendar[-1] != last:
        raise SystemExit(f"calendário de formação ({calendar[0]}–{calendar[-1]}) diferente da base ({first}–{last})")
    empty = [p for p in calendar if p not in present]
    firm = min(int(x) for x in g["firm_id"].to_list())
    pl.DataFrame({"firm_id": [firm] * len(empty), "time_id": empty}).write_csv(BASE / "calendario_gretl.csv")
    s = SRC.read_text("utf8")
    if not s.startswith(OLD_HEADER) or s.count(ANCHOR) != 1:
        raise SystemExit("script da v15.2 inesperado (cabeçalho ou conferência do calendário)")
    lines = s[len(OLD_HEADER):].splitlines(keepends=True)
    at = next(i for i, line in enumerate(lines) if line.startswith(ANCHOR))
    text = HEADER + "".join(lines[:at + 1]) + CHECKS.format(jump=JUMP) + "".join(lines[at + 1:])
    (O / "abrir_no_gretl_v15_3.inp").write_text(text, encoding="utf8")
    (BASE / "abrir_no_gretl.inp").write_text(text, encoding="utf8")
    run = subprocess.run([str(GRETL), "-b", "abrir_no_gretl.inp"], cwd=BASE, capture_output=True, text=True, encoding="utf8", errors="replace")
    (O / "gretl_v15_3.log").write_text(run.stdout + run.stderr, encoding="utf8")
    printed = {k: float(v) for k, v in re.findall(r"^(V15[123]_[A-Z0-9_]+|INPUT_ROWS|COMMON_SAMPLE_ROWS|CAP_FIXED_ROWS|LN_ME_ROWS)=([-0-9.]+)$",
                                                  run.stdout, re.M)}
    r = (pl.read_csv(BASE / "base_gretl.csv", infer_schema_length=0, columns=["firm_id", "time_id", "roa_w"])
         .select(pl.col("firm_id").cast(pl.Int64).alias("f"), pl.col("time_id").cast(pl.Int64).alias("t"),
                 pl.col("roa_w").cast(pl.Float64, strict=False).alias("y")))
    prev = r.with_columns((pl.col("t") + 1).alias("t")).rename({"y": "y_prev"})
    pairs = r.join(prev, on=["f", "t"], how="inner").filter(pl.col("y").is_not_null() & pl.col("y_prev").is_not_null()).height
    cap_fixed = int(b["capitalizacao_corrigida"].sum())
    expected = {"V151_INPUT_ROWS": b.height, "INPUT_ROWS": b.height, "V151_BASIC_ROWS": int(b["complete_basico"].sum()),
                "V151_COMMON_ROWS": int(b["complete_ampliado"].sum()), "COMMON_SAMPLE_ROWS": int(b["complete_ampliado"].sum()),
                "V151_MARKET_ROWS": int(b["complete_mercado"].sum()), "V151_SCOPE_B3_ROWS": int(b["escopo_equivalente_b3"].sum()),
                "V151_ENTRY_ROLL_ROWS": int((b["entry_roll_sessions"] > 0).sum()), "V151_EXIT_ROLL_ROWS": int((b["exit_roll_sessions"] > 0).sum()),
                "V152_PERIODS": len(calendar), "V152_UNITS": b["company_id"].n_unique(), "V152_MISALIGNED": 0, "V152_STEP_NOT_ONE": 0,
                "V152_LAG_PAIRS": pairs, "V152_DIFF_PAIRS": pairs, "V152_LAG_ACROSS_GAP": 0, "V152_VALUES_IN_EMPTY": 0,
                "V152_YEAR_2011_ROWS": int(b["formacao_2011"].sum()), "V152_KNOWN_REVISION_ROWS": int(b["revisao_conhecida_nao_usada"].sum()),
                "LN_ME_ROWS": int(b["ln_me"].is_finite().sum()), "CAP_FIXED_ROWS": cap_fixed, "V153_CAP_FIXED_ROWS": cap_fixed,
                "V153_MV_JUMPS_30X": jumps(b)}
    check = {k: {"gretl": printed.get(k), "base": v, "igual": printed.get(k) == v} for k, v in expected.items()}
    errors = [l for l in (run.stdout + run.stderr).splitlines() if re.search(r"\berror\b|\berro\b|failed", l, re.I)]
    result = {"retorno_gretl": run.returncode, "erros_no_log": errors[:10], "trimestres_vazios": empty, "linha_do_calendario_firm_id": firm,
              "conferencia": check, "tudo_igual": all(c["igual"] for c in check.values())}
    (O / "gretl_v15_3.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(result, ensure_ascii=False))
    if run.returncode or errors or not result["tudo_igual"]:
        raise SystemExit("importação no Gretl com falha ou contagem divergente (gretl_v15_3.log, gretl_v15_3.json)")


if __name__ == "__main__":
    main()
