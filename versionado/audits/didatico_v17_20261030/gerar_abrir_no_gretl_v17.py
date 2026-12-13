"""Script do Gretl da base v17 e a conferência da importação, executada no Gretl (gretlcli).

Executar da raiz, depois da base v17: python data/audits/didatico_v17_20261030/gerar_abrir_no_gretl_v17.py
É um ponto de partida novo, em vez de remendar o .inp da v15.2 (data/audits/didatico_v15_3_20261027/gerar_abrir_no_gretl_v15_3.py), como pedia a auditoria (AI4):
- o script monta o painel, confere a importação na base inteira e termina com a amostra principal ativa, desde 2012, por smpl --time. A restrição por condição
  (smpl ano_2011 == 0 --restrict) tira o conjunto da estrutura de painel e o comando panel recusa: testado no gretl 2026b. Para a base completa, smpl full;
- o fim dos fatores vem do arquivo do NEFIN, não de texto fixo; as datas e as contagens saem da base;
- os filtros de cenário ficam em restricoes_gretl.inp, que a preparação gera; o guia das colunas está em dicionario.csv (gretl_name).
Com --base <pasta> e --saida <pasta>, usa outra entrega (para testar o script numa cópia).
Grava abrir_no_gretl_v17.inp na pasta de saída e abrir_no_gretl.inp e calendario_gretl.csv na entrega, roda o gretlcli em lote na pasta da entrega e confere cada contagem contra
base_principal.parquet. Falha se o Gretl falhar, se uma contagem divergir ou se a amostra ativa não for a principal.
Saídas: gretl_v17.log e gretl_v17.json.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import polars as pl

from _v17 import BASE, O, ROOT, load

from marketdata.sources.cvm.version_selection import formation_calendar

G = load("data/audits/didatico_v15_3_20261027/gerar_abrir_no_gretl_v15_3.py")
GRETL = Path("C:/Program Files/gretl/gretlcli.exe")
FACTORS = ROOT / "data/research/nefin_20261018/nefin_factors.csv"
EXPECTED_FACTORS_END = "2026-09-08"
MAIN_START = "2012-03-31"
MARKS = {"cfo_ponte_substituida": "cfo_ponte_substituida", "cfo_ponte_na": "cfo_ponte_na", "ttm_rotas_divergentes": "ttm_rotas_divergentes",
         "capitalizacao_v17_corrigida": "capitalizacao_v17_corrigida", "sucessao_v17": "sucessao_v17", "cap_fixed": "capitalizacao_corrigida"}
TEMPLATE = r"""# Executar a partir da pasta desta entrega (base {version}). Não estima regressão.
# Ao terminar, a amostra ativa é a principal: formações desde {main_start}. Para voltar à base completa, com as {year_2011} linhas de 2011: smpl full.
# Fatores do NEFIN até {factors_end}: os retornos ajustados por CAPM e FF3 ficam NA com saída depois dessa data.
# Filtros prontos de cenário em restricoes_gretl.inp; nomes e definições das colunas em dicionario.csv (gretl_name).
open "base_gretl.csv" --quiet
scalar input_rows = $nobs
# Calendário civil. calendario_gretl.csv traz uma linha vazia (só firm_id e time_id) para cada trimestre do calendário de formação sem observação ({empty}).
# Com ela, setobs cria o período: defasagens e diferenças respeitam a distância civil, e a posição fica NA, nunca zero.
append "calendario_gretl.csv"
setobs firm_id time_id --panel-vars
# Conferência do calendário e dos conjuntos, na base inteira.
scalar cal_periods = $pd
scalar cal_units = $nobs / $pd
series cal_t = $obsminor
scalar cal_misaligned = sum(!missing(time_id) && (time_id - {first_period} + 1 != cal_t))
series cal_lag_time = time_id(-1)
scalar cal_step_not_one = sum(!missing(time_id) && !missing(cal_lag_time) && (time_id - cal_lag_time != 1))
series cal_lag_roa = roa_w(-1)
series cal_diff_roa = diff(roa_w)
scalar cal_lag_pairs = sum(!missing(roa_w) && !missing(cal_lag_roa))
scalar cal_diff_pairs = sum(!missing(cal_diff_roa))
scalar cal_values_in_empty = sum(missing(time_id) && !missing(roa_w))
scalar basic_rows = sum(complete_basic)
scalar common_rows = sum(complete_expanded)
scalar market_rows = sum(complete_market)
scalar market_prev_rows = sum(complete_market_prev)
scalar year_2011_rows = sum(ano_2011)
printf "V17_INPUT_ROWS=%.0f\nV17_BASIC_ROWS=%.0f\nV17_COMMON_ROWS=%.0f\nV17_MARKET_ROWS=%.0f\nV17_MARKET_PREV_ROWS=%.0f\nV17_PERIODS=%.0f\nV17_UNITS=%.0f\n", input_rows, basic_rows, common_rows, market_rows, market_prev_rows, cal_periods, cal_units
printf "V17_MISALIGNED=%.0f\nV17_STEP_NOT_ONE=%.0f\nV17_LAG_PAIRS=%.0f\nV17_DIFF_PAIRS=%.0f\nV17_VALUES_IN_EMPTY=%.0f\nV17_YEAR_2011_ROWS=%.0f\n", cal_misaligned, cal_step_not_one, cal_lag_pairs, cal_diff_pairs, cal_values_in_empty, year_2011_rows
# Escala do valor de mercado: variação de ln_me entre trimestres civis vizinhos além do retorno da janela entre eles, acima de ln {jump}.
series mv_resid = ln_me - ln_me(-1) - log(1 + ret3m_pct(-1) / 100)
scalar mv_jumps = sum(!missing(mv_resid) && abs(mv_resid) > log({jump}))
printf "V17_MV_JUMPS=%.0f\n", mv_jumps
# Regressoras de mercado da especificação principal e marcas da v17; nenhuma marca exclui linha.
scalar ln_bm_rows = sum(!missing(ln_bm_w))
{mark_lines}
printf "V17_LN_BM_ROWS=%.0f\n", ln_bm_rows
{mark_print}
# Amostra principal: desde {main_start}, em períodos do painel. Fica ativa para o que vier depois deste script.
smpl {main_period} {periods} --time
scalar main_rows = sum(!missing(ret3m_pct))
scalar main_2011 = sum(ano_2011)
scalar main_common = sum(complete_expanded)
scalar main_market = sum(complete_market)
printf "V17_MAIN_ROWS=%.0f\nV17_MAIN_2011_ROWS=%.0f\nV17_MAIN_COMMON_ROWS=%.0f\nV17_MAIN_MARKET_ROWS=%.0f\n", main_rows, main_2011, main_common, main_market
"""


def factors_end():
    end = str(pl.read_csv(FACTORS, columns=["Date"])["Date"].max())[:10]
    if end != EXPECTED_FACTORS_END:
        raise SystemExit(f"fim dos fatores {end}, esperado {EXPECTED_FACTORS_END}")
    return end


def option(name, default):
    return Path(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


def main():
    base, out = option("--base", BASE), option("--saida", O)
    b = pl.read_parquet(base / "base_principal.parquet")
    g = pl.read_csv(base / "base_gretl.csv", infer_schema_length=0, columns=["firm_id", "time_id"])
    present = set(b["signal_period_id"].to_list())
    calendar = [G.period(d) for d in formation_calendar("2011-06-30", "2026-06-30")]
    if calendar[0] != min(present) or calendar[-1] != max(present):
        raise SystemExit(f"calendário de formação ({calendar[0]}–{calendar[-1]}) diferente da base ({min(present)}–{max(present)})")
    empty = [p for p in calendar if p not in present]
    firm = min(int(x) for x in g["firm_id"].to_list())
    pl.DataFrame({"firm_id": [firm] * len(empty), "time_id": empty}).write_csv(base / "calendario_gretl.csv")
    year_2011 = int(b["formacao_2011"].sum())
    lines = "\n".join(f"scalar mark_{i}_rows = sum({alias})" for i, alias in enumerate(MARKS))  # Gretl names have at most 31 characters
    prints = "\n".join(f'printf "V17_{alias.upper()}_ROWS=%.0f\\n", mark_{i}_rows' for i, alias in enumerate(MARKS))
    text = TEMPLATE.format(version="v17", main_start=MAIN_START, year_2011=year_2011, factors_end=factors_end(), empty=", ".join(str(p) for p in empty) or "nenhum",
                           first_period=calendar[0], jump=G.JUMP, mark_lines=lines, mark_print=prints, main_period=calendar.index(G.period(MAIN_START)) + 1, periods=len(calendar))
    (out / "abrir_no_gretl_v17.inp").write_text(text, encoding="utf8")
    (base / "abrir_no_gretl.inp").write_text(text, encoding="utf8")
    run = subprocess.run([str(GRETL), "-b", "abrir_no_gretl.inp"], cwd=base, capture_output=True, text=True, encoding="utf8", errors="replace")
    (out / "gretl_v17.log").write_text(run.stdout + run.stderr, encoding="utf8")
    printed = {k: float(v) for k, v in re.findall(r"^(V17_[A-Z0-9_]+)=([-0-9.]+)$", run.stdout, re.M)}
    r = (pl.read_csv(base / "base_gretl.csv", infer_schema_length=0, columns=["firm_id", "time_id", "roa_w"])
         .select(pl.col("firm_id").cast(pl.Int64).alias("f"), pl.col("time_id").cast(pl.Int64).alias("t"), pl.col("roa_w").cast(pl.Float64, strict=False).alias("y")))
    prev = r.with_columns((pl.col("t") + 1).alias("t")).rename({"y": "y_prev"})
    pairs = r.join(prev, on=["f", "t"], how="inner").filter(pl.col("y").is_not_null() & pl.col("y_prev").is_not_null()).height
    main_rows = b.filter(~pl.col("formacao_2011"))
    expected = {"V17_INPUT_ROWS": b.height, "V17_BASIC_ROWS": int(b["complete_basico"].sum()), "V17_COMMON_ROWS": int(b["complete_ampliado"].sum()), "V17_MARKET_ROWS": int(b["complete_mercado"].sum()),
                "V17_MARKET_PREV_ROWS": int(b["complete_mercado_anterior"].sum()), "V17_PERIODS": len(calendar), "V17_UNITS": b["company_id"].n_unique(), "V17_MISALIGNED": 0, "V17_STEP_NOT_ONE": 0,
                "V17_LAG_PAIRS": pairs, "V17_DIFF_PAIRS": pairs, "V17_VALUES_IN_EMPTY": 0, "V17_YEAR_2011_ROWS": year_2011, "V17_MV_JUMPS": G.jumps(b),
                "V17_LN_BM_ROWS": int(b["ln_bm_winsor"].is_not_null().sum()), "V17_MAIN_ROWS": main_rows.height, "V17_MAIN_2011_ROWS": 0, "V17_MAIN_COMMON_ROWS": int(main_rows["complete_ampliado"].sum()),
                "V17_MAIN_MARKET_ROWS": int(main_rows["complete_mercado"].sum()),
                **{f"V17_{alias.upper()}_ROWS": int(b[column].sum()) for alias, column in MARKS.items()}}
    check = {k: {"gretl": printed.get(k), "base": v, "igual": printed.get(k) == v} for k, v in expected.items()}
    errors = [line for line in (run.stdout + run.stderr).splitlines() if re.search(r"\berror\b|\berro\b|failed", line, re.I)]
    result = {"retorno_gretl": run.returncode, "erros_no_log": errors[:10], "trimestres_vazios": empty, "linha_do_calendario_firm_id": firm, "fim_dos_fatores": factors_end(),
              "conferencia": check, "tudo_igual": all(c["igual"] for c in check.values())}
    (out / "gretl_v17.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in result.items() if k != "conferencia"} | {"divergentes": {k: c for k, c in check.items() if not c["igual"]}}, ensure_ascii=False))
    if run.returncode or errors or not result["tudo_igual"]:
        raise SystemExit("importação no Gretl com falha ou contagem divergente (gretl_v17.log, gretl_v17.json)")


if __name__ == "__main__":
    main()
