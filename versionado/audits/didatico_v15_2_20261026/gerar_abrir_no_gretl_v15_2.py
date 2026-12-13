"""Script do Gretl da base v15.2, com o calendário civil preservado, e a conferência da importação, executada no Gretl (gretlcli).

Executar da raiz, depois da base v15.2: python data/audits/didatico_v15_2_20261026/gerar_abrir_no_gretl_v15_2.py
Na v15.1, setobs firm_id time_id --panel-vars montava um período por valor de time_id presente: 2011T4 (8047), sem observação, sumia, e
um passo entre 2011T3 e 2012T1 valia dois trimestres. A v15.2 grava na entrega calendario_gretl.csv, com uma linha vazia (só firm_id e
time_id, de uma companhia da base) para cada trimestre do calendário de formação sem observação, e o script a acrescenta (append) antes
de setobs: o Gretl cria o período, e a posição fica NA como qualquer lacuna estrutural da grade. Parte do script da v15.1
(data/audits/didatico_v15_1_20261026/abrir_no_gretl_v15_1.inp) e acrescenta:
- as contagens das marcas novas (ano_2011, rev_conhecida);
- a conferência do calendário: períodos e unidades da grade, índice do painel ($obsminor) igual ao trimestre civil em toda linha
  observada, nenhuma defasagem de um trimestre em 2012T1 (cai em 2011T4, vazio), pares de defasagem e de diferença do ROA iguais aos
  contados no Parquet pelo trimestre civil, passo de time_id igual a 1 em todo par observado e nenhuma posição vazia com zero.
Grava abrir_no_gretl_v15_2.inp nesta pasta e abrir_no_gretl.inp e calendario_gretl.csv na entrega, roda o gretlcli em lote na pasta da
entrega e confere cada contagem com base_principal.parquet. Falha se o Gretl falhar ou uma contagem divergir.
Saídas: gretl_v15_2.log e gretl_v15_2.json.
"""
import json
import re
import subprocess
from pathlib import Path

import polars as pl

from marketdata.sources.cvm.version_selection import formation_calendar

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SRC = ROOT / "data/audits/didatico_v15_1_20261026/abrir_no_gretl_v15_1.inp"
BASE = ROOT / "data/exports/mestrado_didatico_v15_2_20261026"
GRETL = Path("C:/Program Files/gretl/gretlcli.exe")
HEADER = ("# Executar a partir da pasta desta entrega (base v15.2: a v15.1 com o calendário civil preservado no Gretl e as marcas formacao_2011\n"
          "# e revisao_conhecida_nao_usada; mesmas linhas, valores, regras e cenários da v15.1); não estima regressão.\n")
OPEN = 'scalar input_rows = $nobs\n'
CALENDAR = """# v15.2: calendário civil. calendario_gretl.csv traz uma linha vazia (só firm_id e time_id) para cada trimestre do calendário de
# formação sem observação (2011T4 = 8047). Com ela, setobs cria o período: defasagens e diferenças respeitam a distância civil e a
# posição fica NA, como as demais lacunas estruturais da grade (nunca zero). input_rows acima conta só as observações da base.
# Recorte contínuo desde 2012 (período principal proposto; cenário sem_formacoes_2011): smpl ano_2011 == 0 --restrict
append "calendario_gretl.csv"
"""
SETOBS = "setobs firm_id time_id --panel-vars\n"
CHECKS = r"""# v15.2: conferência do calendário e contagens das marcas novas.
scalar cal_periods = $pd
scalar cal_units = $nobs / $pd
series cal_t = $obsminor
scalar cal_misaligned = sum(!missing(time_id) && (time_id - {first} + 1 != cal_t))
series cal_lag_time = time_id(-1)
scalar cal_step_not_one = sum(!missing(time_id) && !missing(cal_lag_time) && (time_id - cal_lag_time != 1))
series cal_lag_roa = roa_w(-1)
series cal_diff_roa = diff(roa_w)
scalar cal_lag_pairs = sum(!missing(roa_w) && !missing(cal_lag_roa))
scalar cal_diff_pairs = sum(!missing(cal_diff_roa))
scalar cal_lag_across_gap = sum(time_id == {after_gap} && !missing(cal_lag_roa))
scalar cal_zero_in_empty = sum(missing(time_id) && !missing(roa_w))
scalar year_2011_rows = sum(ano_2011)
scalar known_revision_rows = sum(rev_conhecida)
printf "V152_PERIODS=%.0f\nV152_UNITS=%.0f\nV152_MISALIGNED=%.0f\nV152_STEP_NOT_ONE=%.0f\nV152_LAG_PAIRS=%.0f\nV152_DIFF_PAIRS=%.0f\nV152_LAG_ACROSS_GAP=%.0f\nV152_VALUES_IN_EMPTY=%.0f\nV152_YEAR_2011_ROWS=%.0f\nV152_KNOWN_REVISION_ROWS=%.0f\n", cal_periods, cal_units, cal_misaligned, cal_step_not_one, cal_lag_pairs, cal_diff_pairs, cal_lag_across_gap, cal_zero_in_empty, year_2011_rows, known_revision_rows
"""


def period(d):
    return int(d[:4]) * 4 + (int(d[5:7]) - 1) // 3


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
    head, sep, body = s.partition("marcas e cenários da v15); não estima regressão.\n")
    if not sep or not head.startswith("# Executar a partir da pasta desta entrega (base v15.1:"):
        raise SystemExit("cabeçalho do script da v15.1 inesperado")
    for anchor in (OPEN, SETOBS):
        if body.count(anchor) != 1:
            raise SystemExit(f"trecho inesperado no script da v15.1: {anchor!r}")
    body = body.replace(OPEN, OPEN + CALENDAR).replace(SETOBS, SETOBS + CHECKS.format(first=first, after_gap=min(p for p in present if p > empty[0]) if empty else first))
    text = HEADER + body
    (O / "abrir_no_gretl_v15_2.inp").write_text(text, encoding="utf8")
    (BASE / "abrir_no_gretl.inp").write_text(text, encoding="utf8")
    run = subprocess.run([str(GRETL), "-b", "abrir_no_gretl.inp"], cwd=BASE, capture_output=True, text=True, encoding="utf8", errors="replace")
    (O / "gretl_v15_2.log").write_text(run.stdout + run.stderr, encoding="utf8")
    printed = {k: float(v) for k, v in re.findall(r"^(V15[12]_[A-Z0-9_]+|INPUT_ROWS|COMMON_SAMPLE_ROWS)=([-0-9.]+)$", run.stdout, re.M)}
    # the same lag and difference pairs counted by the civil quarter in the CSV the Gretl reads (roa_w)
    r = (pl.read_csv(BASE / "base_gretl.csv", infer_schema_length=0, columns=["firm_id", "time_id", "roa_w"])
         .select(pl.col("firm_id").cast(pl.Int64).alias("f"), pl.col("time_id").cast(pl.Int64).alias("t"),
                 pl.col("roa_w").cast(pl.Float64, strict=False).alias("y")))
    prev = r.with_columns((pl.col("t") + 1).alias("t")).rename({"y": "y_prev"})
    pairs = r.join(prev, on=["f", "t"], how="inner").filter(pl.col("y").is_not_null() & pl.col("y_prev").is_not_null()).height
    expected = {"V151_INPUT_ROWS": b.height, "INPUT_ROWS": b.height, "V151_BASIC_ROWS": int(b["complete_basico"].sum()),
                "V151_COMMON_ROWS": int(b["complete_ampliado"].sum()), "COMMON_SAMPLE_ROWS": int(b["complete_ampliado"].sum()),
                "V151_MARKET_ROWS": int(b["complete_mercado"].sum()), "V151_SCOPE_B3_ROWS": int(b["escopo_equivalente_b3"].sum()),
                "V151_ENTRY_ROLL_ROWS": int((b["entry_roll_sessions"] > 0).sum()), "V151_EXIT_ROLL_ROWS": int((b["exit_roll_sessions"] > 0).sum()),
                "V152_PERIODS": len(calendar), "V152_UNITS": b["company_id"].n_unique(), "V152_MISALIGNED": 0, "V152_STEP_NOT_ONE": 0,
                "V152_LAG_PAIRS": pairs, "V152_DIFF_PAIRS": pairs, "V152_LAG_ACROSS_GAP": 0, "V152_VALUES_IN_EMPTY": 0,
                "V152_YEAR_2011_ROWS": int(b["formacao_2011"].sum()), "V152_KNOWN_REVISION_ROWS": int(b["revisao_conhecida_nao_usada"].sum())}
    check = {k: {"gretl": printed.get(k), "base": v, "igual": printed.get(k) == v} for k, v in expected.items()}
    errors = [l for l in (run.stdout + run.stderr).splitlines() if re.search(r"\berror\b|\berro\b|failed", l, re.I)]
    result = {"retorno_gretl": run.returncode, "erros_no_log": errors[:10], "trimestres_vazios": empty, "linha_do_calendario_firm_id": firm,
              "conferencia": check, "tudo_igual": all(c["igual"] for c in check.values())}
    (O / "gretl_v15_2.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(result, ensure_ascii=False))
    if run.returncode or errors or not result["tudo_igual"]:
        raise SystemExit("importação no Gretl com falha ou contagem divergente (gretl_v15_2.log, gretl_v15_2.json)")


if __name__ == "__main__":
    main()
