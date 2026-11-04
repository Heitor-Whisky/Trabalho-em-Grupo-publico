"""Bloco 5: o caminho do release, da rodada ao release que a leitura abre, provado contra a v17.

Executar da raiz, com PYTHONPATH=., depois de `atualizar rodar replay_final` (entradas da v17) e de `atualizar publicar replay_final --anterior v17 --so-montar`:
python data/audits/atualizacao_20261031/conferir_release_vivo.py
1. panel_release.deliver com a configuração da v17 (release_panel_v17.json), só com as rodadas trocadas pelas de replay_final, refaz a entrega da v17. Tabela por tabela; as diferenças aceitas são
   as que têm causa, e cada causa é conferida: orientacoes.json é igual depois de aplicar o registro de corrigir_orientacoes_v17.py, qualidade.json é igual com os caminhos de pasta trocados por
   um marcador, e a trava tem as mesmas linhas em outra ordem.
Até 03/11/2026 as causas eram aceitas sem conferência e só as chaves do relatório da v17 eram comparadas. conferencia_release_vivo.json é dessa versão, e replay_final e release_prova já foram
apagadas, então a prova não foi refeita com as conferências novas.
2. O release montado por `atualizar publicar` sobre a v17: nenhuma companhia com entrada nova, nenhuma chave nova, fila de curadoria vazia, as tabelas da leitura e as lacunas iguais às da v17, e
   as conferências da leitura e do catálogo com os números da v17 (fora os múltiplos, que um release sem base de formação não confere).
Saída: conferencia_release_vivo.json. A pasta da prova 1 fica em C:/motor_execucoes/release_prova.
"""
import json
import re
import shutil
import sys
from pathlib import Path

import polars as pl

from marketdata.live import update
from marketdata.services import panel_release

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V17 = ROOT / "data/audits/v17_20261030"
DELIVERY = ROOT / "data/exports/v17_20261030"
INSTRUMENT = ROOT / "data/audits/instrumento_20261031"
LABEL = "replay_final"
PROOF = Path("C:/motor_execucoes/release_prova/refeito_v17")
WITH_CAUSE = {"orientacoes.json": "dois avisos acrescentados depois do release (corrigir_orientacoes_v17.py, commit 9f47a8e0)",
              "qualidade/qualidade.json": "guarda o caminho da pasta do painel", "trava_vs_v16_2.csv": "mesmas linhas em outra ordem", "trava_vs_v16_2.parquet": "mesmas linhas em outra ordem"}
GUIDE_RECORD = V17 / "painel/corrigir_orientacoes_v17.json"
FOLDER = re.compile(r"^(?:[A-Za-z]:[\\/]|/)")


def guide_explained(delivered: Path, redone: Path) -> bool:
    """The redone guide with the record of corrigir_orientacoes_v17.py applied is the delivered one."""
    guide = json.loads(redone.read_text("utf8"))
    for change in json.loads(GUIDE_RECORD.read_text("utf8")):
        if change["antes"] is None:
            guide.append({"assunto": change["assunto"], "orientacao": change["depois"]})
        else:
            guide = [{**g, "orientacao": change["depois"]} if g["orientacao"] == change["antes"] else g for g in guide]
    key = lambda items: sorted(json.dumps(g, ensure_ascii=False, sort_keys=True) for g in items)
    return key(guide) == key(json.loads(delivered.read_text("utf8")))


def without_folders(value):
    if isinstance(value, dict):
        return {k: without_folders(v) for k, v in value.items()}
    if isinstance(value, list):
        return [without_folders(v) for v in value]
    return "<pasta>" if isinstance(value, str) and FOLDER.match(value) else value


def cause_holds(name: str, state: str, a: Path, b: Path) -> bool:
    if name.startswith("trava_vs_v16_2"):
        return state == "mesmas linhas"
    if name == "orientacoes.json":
        return guide_explained(a, b)
    if name == "qualidade/qualidade.json":
        return without_folders(json.loads(a.read_text("utf8"))) == without_folders(json.loads(b.read_text("utf8")))
    return False


def redo_v17() -> dict:
    """The v17 delivery again, from the runs of replay_final, into PROOF."""
    work = update.Run(LABEL, ROOT).work
    painel = V17 / "painel"
    cfg = json.loads((painel / "release_panel_v17.json").read_text("utf8"))
    absolute = lambda p: str((painel / p).resolve())
    for key in ("previous_delivery", "previous_gap_cells", "documents", "selection", "universe", "dictionary_supplement"):
        cfg[key] = absolute(cfg[key])
    cfg["quality_gate"] = {k: absolute(v) if k in ("accounts", "controls", "scale_explanations") else v for k, v in cfg["quality_gate"].items()}
    cfg["runs"] = {"pit": str(work / "pit/reintegrado"), "restated": str(work / "restated/reintegrado"), "pit_gaps": str(work / "pit/lacunas_final"),
                   "restated_gaps": str(work / "restated/lacunas"), "icpc09": str(work / "icpc09/regeneracao")}
    if PROOF.exists():
        shutil.rmtree(PROOF)
    PROOF.mkdir(parents=True)
    cfg["output"] = str(PROOF)
    config = PROOF.parent / "refeito_v17_config.json"
    config.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    shutil.copy2(DELIVERY / "empresas_v17.parquet", PROOF / "empresas_v17.parquet")
    panel_release.deliver(config)
    found = {}
    names = sorted({p.relative_to(PROOF).as_posix() for p in PROOF.rglob("*") if p.is_file()} | {p.relative_to(DELIVERY).as_posix() for p in DELIVERY.rglob("*") if p.is_file()})
    for name in names:
        if name == "manifest.json":
            continue
        a, b = DELIVERY / name, PROOF / name
        if not (a.exists() and b.exists()):
            found[name] = "só de um lado"
        elif name.endswith(".parquet"):
            x, y = pl.read_parquet(a), pl.read_parquet(b)
            same = x.schema == y.schema and (x.equals(y, null_equal=True) or x.sort(x.columns, nulls_last=True).equals(y.sort(y.columns, nulls_last=True), null_equal=True))
            found[name] = "igual" if x.equals(y, null_equal=True) else ("mesmas linhas" if same else "difere")
        else:
            found[name] = "igual" if a.read_bytes() == b.read_bytes() else "difere"
    if found.get("trava_vs_v16_2.csv") == "difere" and sorted((DELIVERY / "trava_vs_v16_2.csv").read_text("utf8").splitlines()) == sorted((PROOF / "trava_vs_v16_2.csv").read_text("utf8").splitlines()):
        found["trava_vs_v16_2.csv"] = "mesmas linhas"
    explained = {k for k, v in found.items() if v != "igual" and k in WITH_CAUSE and cause_holds(k, v, DELIVERY / k, PROOF / k)}
    unexplained = {k: v for k, v in found.items() if v != "igual" and k not in explained}
    return {"arquivos": len(found), "iguais": sum(v == "igual" for v in found.values()), "diferencas_com_causa": {k: WITH_CAUSE[k] for k in sorted(explained)}, "sem_causa": unexplained}


def live_over_v17() -> dict:
    staging = update.Run(LABEL, ROOT).work / "publicacao" / "release"
    receipt = json.loads((staging / "release.json").read_text("utf8"))
    same = {"colunas": pl.read_csv(INSTRUMENT / "colunas_v17.csv").equals(pl.read_csv(staging / "colunas.csv")),
            "conhecimento": pl.read_parquet(INSTRUMENT / "conhecimento_celulas_v17.parquet").equals(pl.read_parquet(staging / "conhecimento_celulas.parquet")),
            "lacunas": pl.read_parquet(V17 / "pit/lacunas_final/celulas.parquet").equals(pl.read_parquet(staging / "lacunas_celulas.parquet"), null_equal=True),
            "painel": pl.read_parquet(DELIVERY / "painel_fundamentos.parquet").equals(pl.read_parquet(staging / "painel_fundamentos.parquet"), null_equal=True)}
    reports = {}
    for name, ignored in (("conferencia_leitura", {"release"}), ("conferencia_catalogo", {"release", "multiplos", "pares_conferidos"})):
        a = json.loads((INSTRUMENT / f"{name}.json").read_text("utf8"))
        b = json.loads((staging / "conferencias" / f"{name}.json").read_text("utf8"))
        reports[name] = {"tudo_ok": b["tudo_ok"], "diferente_da_v17": sorted(k for k in set(a) | set(b) if k not in ignored and a.get(k) != b.get(k))}
    return {"companhias_com_entrada_nova": len(receipt["companhias_com_entrada_nova"]), "chaves_novas": receipt["chaves_novas"], "curadoria_pendente": receipt["curadoria_pendente"],
            "iguais_a_v17": same, "conferencias": reports}


def main():
    report = {"refeito_v17": redo_v17(), "vivo_sobre_v17": live_over_v17()}
    live = report["vivo_sobre_v17"]
    report["tudo_ok"] = (not report["refeito_v17"]["sem_causa"] and not live["companhias_com_entrada_nova"] and not live["chaves_novas"] and not live["curadoria_pendente"]
                         and all(live["iguais_a_v17"].values()) and all(r["tudo_ok"] and not r["diferente_da_v17"] for r in live["conferencias"].values()))
    (O / "conferencia_release_vivo.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(report, ensure_ascii=False, indent=1))
    if not report["tudo_ok"]:
        sys.exit("o caminho do release não reproduz a v17")


if __name__ == "__main__":
    main()
