"""Script do Gretl da base v15.1 e a conferência da importação, executada no Gretl (gretlcli).

Executar da raiz, depois da base v15.1: python data/audits/didatico_v15_1_20261026/gerar_abrir_no_gretl_v15_1.py
Parte do script da v15 (data/audits/didatico_v15_20261025/abrir_no_gretl_v15.inp): troca o cabeçalho pelo da v15.1 e acrescenta as
contagens das marcas da v15 que o script ainda não imprimia (escopo_eq_b3, entry_roll, exit_roll) e dos conjuntos básico e de mercado.
Grava abrir_no_gretl_v15_1.inp nesta pasta e abrir_no_gretl.inp na entrega, roda o gretlcli em modo de lote na pasta da entrega e
confere cada contagem impressa com a base_principal.parquet (linhas, amostra comum, conjuntos, marcas). Falha se o Gretl falhar ou se
uma contagem divergir. Saídas: gretl_v15_1.log (saída do Gretl) e gretl_v15_1.json (conferência).
"""
import json
import re
import subprocess
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SRC = ROOT / "data/audits/didatico_v15_20261025/abrir_no_gretl_v15.inp"
BASE = ROOT / "data/exports/mestrado_didatico_v15_1_20261026"
GRETL = Path("C:/Program Files/gretl/gretlcli.exe")
OLD_END = "# marcadas); não estima regressão.\n"
HEADER = ("# Executar a partir da pasta desta entrega (base v15.1: a v15 sem as versões do RAD que não podem ser a informação de uma formação\n"
          "# e com o corte estrito dos sinais de mercado; mesmas regras de seleção, marcas e cenários da v15); não estima regressão.\n")
EXTRA = r"""
# v15.1: contagens das marcas da v15 (equivalência de escopo B3 e rolagem das pontas B2) e dos conjuntos.
scalar b3_rows = sum(escopo_eq_b3)
scalar entry_roll_rows = sum(entry_roll > 0)
scalar exit_roll_rows = sum(exit_roll > 0)
scalar basic_rows = sum(complete_basic)
scalar market_rows = sum(complete_market)
printf "V151_INPUT_ROWS=%.0f\nV151_BASIC_ROWS=%.0f\nV151_COMMON_ROWS=%.0f\nV151_MARKET_ROWS=%.0f\nV151_SCOPE_B3_ROWS=%.0f\nV151_ENTRY_ROLL_ROWS=%.0f\nV151_EXIT_ROLL_ROWS=%.0f\n", input_rows, basic_rows, common, market_rows, b3_rows, entry_roll_rows, exit_roll_rows
"""


def main():
    s = SRC.read_text("utf8")
    head, sep, body = s.partition(OLD_END)
    if not sep or not head.startswith("# Executar a partir da pasta desta entrega (base v15:"):
        raise SystemExit("cabeçalho do script da v15 inesperado")
    anchor = 'printf "INPUT_ROWS='
    i = body.index(anchor)
    j = body.index("\n", i) + 1
    text = HEADER + body[:j] + EXTRA + body[j:]
    (O / "abrir_no_gretl_v15_1.inp").write_text(text, encoding="utf8")
    (BASE / "abrir_no_gretl.inp").write_text(text, encoding="utf8")
    run = subprocess.run([str(GRETL), "-b", "abrir_no_gretl.inp"], cwd=BASE, capture_output=True, text=True, encoding="utf8", errors="replace")
    (O / "gretl_v15_1.log").write_text(run.stdout + run.stderr, encoding="utf8")
    printed = {k: float(v) for k, v in re.findall(r"^(V151_[A-Z0-9_]+|INPUT_ROWS|COMMON_SAMPLE_ROWS)=([-0-9.]+)$", run.stdout, re.M)}
    b = pl.read_parquet(BASE / "base_principal.parquet")
    expected = {"V151_INPUT_ROWS": b.height, "INPUT_ROWS": b.height, "V151_BASIC_ROWS": int(b["complete_basico"].sum()),
                "V151_COMMON_ROWS": int(b["complete_ampliado"].sum()), "COMMON_SAMPLE_ROWS": int(b["complete_ampliado"].sum()),
                "V151_MARKET_ROWS": int(b["complete_mercado"].sum()), "V151_SCOPE_B3_ROWS": int(b["escopo_equivalente_b3"].sum()),
                "V151_ENTRY_ROLL_ROWS": int((b["entry_roll_sessions"] > 0).sum()), "V151_EXIT_ROLL_ROWS": int((b["exit_roll_sessions"] > 0).sum())}
    check = {k: {"gretl": printed.get(k), "base": v, "igual": printed.get(k) == v} for k, v in expected.items()}
    errors = [l for l in (run.stdout + run.stderr).splitlines() if re.search(r"\berror\b|\berro\b|failed", l, re.I)]
    result = {"retorno_gretl": run.returncode, "erros_no_log": errors[:10], "conferencia": check,
              "tudo_igual": all(c["igual"] for c in check.values())}
    (O / "gretl_v15_1.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(result, ensure_ascii=False))
    if run.returncode or errors or not result["tudo_igual"]:
        raise SystemExit("importação no Gretl com falha ou contagem divergente (gretl_v15_1.log, gretl_v15_1.json)")


if __name__ == "__main__":
    main()
