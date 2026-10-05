"""Por que a trava da formação v11-a sem correções não reproduz candidatos_liquidez e retornos_formacao.

Executar da raiz, depois de rodar_travas.py:
    python data/audits/revisao_v11_1_20261004/travas/conferir_v11a_sem_correcoes.py
A saída oficial data/audits/formacao_v11_20261004/resultado_v11a_sem_correcoes foi gravada às 14h31 de 04/10/2026. Depois disso, às 15h10,
candidatos/aplicar_sucessoes_v11.py regravou candidatos_formacao_v11.csv e series_b3_formacao_v11.parquet acrescentando a Atom/Fictor
(candidato ATOM3, série ATOM3.B3). O manifesto da saída oficial guarda o sha256 dos insumos de então, diferente do atual; a formação
v11-a com correções e as da v11 rodaram depois, com os insumos atuais, e a trava as reproduz. Este script refaz a v11-a sem correções
com os insumos atuais e o código da v11.1 e mostra que toda diferença para a saída oficial é da Fictor (BR_CVM_015423, ATOM3.B3) ou
de proveniência: o caminho do snapshot (relocado) e o chart_sha256 das janelas com série B3, que é o sha256 do próprio arquivo de séries
(o antigo na saída oficial, o atual na refeita). Preços, pontas e retornos não mudam.
Saída: conferencia_v11a_sem_correcoes.json nesta pasta (a formação temporária é apagada).
"""
import json
import shutil
from pathlib import Path

import polars as pl

from marketdata.services import formation_panel
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
F = ROOT / "data/audits/formacao_v11_20261004"
OFFICIAL = F / "resultado_v11a_sem_correcoes"
FICTOR = {"company_id": "BR_CVM_015423", "provider_symbol": "ATOM3.B3"}


def main():
    manifest = json.loads((OFFICIAL / "manifest.json").read_text("utf8"))
    drift = {Path(p).name: {"na_saida_oficial": h, "atual": compute_file_sha256(Path(p))} for p, h in manifest["inputs"].items()
             if compute_file_sha256(Path(p)) != h}
    cfg = json.loads((F / "formacao_v11a_sem_correcoes.json").read_text("utf8"))
    cfg["inputs"] = {k: str((F / v).resolve()) for k, v in cfg["inputs"].items()}
    cfg["output"] = str(O / "saida_conferencia_v11a_sem_correcoes")
    (O / "formacao_conferencia_v11a_sem_correcoes.json").write_text(json.dumps(cfg, indent=2), encoding="utf8")
    formation_panel.execute(O / "formacao_conferencia_v11a_sem_correcoes.json")
    out = Path(cfg["output"])
    result = {"insumos_alterados_depois_da_saida_oficial": drift, "tabelas": {}}
    for name in ["candidatos_liquidez", "retornos_formacao", "painel_formacao", "calendario"]:
        a, b = pl.read_parquet(OFFICIAL / f"{name}.parquet"), pl.read_parquet(out / f"{name}.parquet")
        if a.equals(b):
            result["tabelas"][name] = "identica"
            continue
        not_fictor = lambda f: f.filter((pl.col("company_id") != FICTOR["company_id"]) if "company_id" in f.columns else pl.lit(True))
        a2, b2 = not_fictor(a), not_fictor(b)
        snap = [c for c in a2.columns if c.endswith("_snapshot")]
        series = drift.get("series_b3_formacao_v11.parquet")
        sha = [c for c in a2.columns if c.endswith("_chart_sha256")]
        provenance_ok = all(a2.select(pl.col(c).alias("x")).with_columns(b2[c].alias("y")).filter(pl.col("x").ne_missing(pl.col("y"))).unique().rows()
                            in ([], [(series["na_saida_oficial"], series["atual"])]) for c in sha) if series else False
        same = a2.columns == b2.columns and a2.drop(snap + sha).equals(b2.drop(snap + sha)) and provenance_ok
        result["tabelas"][name] = {"linhas_oficial": a.height, "linhas_refeita": b.height,
                                   "linhas_fictor_oficial": a.height - a2.height, "linhas_fictor_refeita": b.height - b2.height,
                                   "identica_sem_a_fictor": same,
                                   "colunas_de_caminho_ignoradas": snap, "chart_sha256_so_do_arquivo_de_series": provenance_ok}
    result["conclusao"] = ("toda diferença é da Fictor, acrescentada aos insumos depois da saída oficial, ou da proveniência do arquivo de séries"
                           if all(v == "identica" or v["identica_sem_a_fictor"] for v in result["tabelas"].values()) else "há diferença fora da Fictor")
    (O / "conferencia_v11a_sem_correcoes.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    shutil.rmtree(out)
    (O / "formacao_conferencia_v11a_sem_correcoes.json").unlink()
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
