"""Lock de neutralidade da Fase 1 da v17: prepara as reconstruções da v16.2 com o código novo e as chaves desligadas.

Executar da raiz: python data/audits/v17_20261030/neutralidade/preparar.py
Grava cópias das configurações da v16.2 com só as saídas trocadas. As cópias que precisam ficar ao lado da original, por causa dos caminhos
relativos, têm o prefixo _neutro e são apagadas por concluir.py. A v16.2 não é tocada.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
STAGING = Path("C:/motor_execucoes/v17_neutro")
EMPRESAS = ["BR_CVM_026069", "BR_CVM_018368", "BR_CVM_010960", "BR_CVM_006815", "BR_CVM_022330", "BR_CVM_004170",
            "BR_CVM_022691", "BR_CVM_005258", "BR_CVM_024929", "BR_CVM_014443"]


def main():
    base = json.loads(Path("examples/prepare_didactic_panel_v16_2.json").read_text("utf8"))
    base["output"] = "../data/audits/v17_20261030/neutralidade/base"
    Path("examples/_neutro_base.json").write_text(json.dumps(base, ensure_ascii=False, indent=2), encoding="utf8")

    formacao = Path("data/audits/formacao_v16_2_20261030")
    f = json.loads((formacao / "formacao_v16_2.json").read_text("utf8"))
    f["output"] = "../v17_20261030/neutralidade/formacao"
    (formacao / "_neutro_formacao.json").write_text(json.dumps(f, ensure_ascii=False, indent=2), encoding="utf8")

    configs = Path("data/audits/v16_2_20261030/configs")
    run = json.loads((configs / "run_pit_v16_2.json").read_text("utf8"))
    selecao = pl.read_parquet(run["selection"]).filter(pl.col("company_id").is_in(EMPRESAS))
    faltam = sorted(set(EMPRESAS) - set(selecao["company_id"].to_list()))
    print("companhias", selecao.height, "faltam", faltam)
    selecao.write_parquet(O / "selecao_neutro.parquet")
    run["selection"] = str((O / "selecao_neutro.parquet").resolve())
    run["output"] = str(STAGING / "pit" / "regeneracao")
    (O / "run_pit_neutro.json").write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf8")
    r = json.loads((configs / "reintegrar_pit_v16_2.json").read_text("utf8"))
    r["source_partitions"] = str(STAGING / "pit" / "regeneracao" / "integration_partitions")
    r["output"] = str(STAGING / "pit" / "reintegrado")
    (O / "reintegrar_pit_neutro.json").write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf8")

    t = Path(r"C:\Users\hcarr\AppData\Local\Temp\claude\trava_mestra")
    nulo = json.loads((t / "nulo.json").read_text("utf8"))
    nulo["labels"] = {"a": "v16.2", "b": "v16.2-reconstruida"}
    nulo["b"] = str((O / "base").resolve())
    nulo["output"] = str((O / "trava_nulo").resolve())
    (O / "trava_nulo.json").write_text(json.dumps(nulo, ensure_ascii=False, indent=1), encoding="utf8")
    positivo = json.loads((t / "positivo.json").read_text("utf8"))
    positivo["output"] = str((O / "trava_positivo").resolve())
    (O / "trava_positivo.json").write_text(json.dumps(positivo, ensure_ascii=False, indent=1), encoding="utf8")
    print({k: (v if len(str(v)) < 70 else "...") for k, v in {"reint": r}.items()})


if __name__ == "__main__":
    main()
