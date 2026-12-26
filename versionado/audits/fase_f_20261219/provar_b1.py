"""Prova do B1 da fase F (revisão do PR 115, C3): os controles do preparo completo refeitos pelas linhas liberadas da v17, antes do primeiro preparo.

Roda só a parte de controles do preparo completo (marketdata.live.update._full_controls) sobre as listas de documentos da v17, numa pasta própria, sem
a FF3 e sem tocar a v17. Só leitura das tabelas liberadas; grava o arquivo de controles novo e o registro de regras na pasta de saída.

No PC, sempre pelo comando de conferência (uma por vez, teto de 4 GB, nunca durante uma rodada):

    python -m marketdata conferir --teto 4 versionado/audits/fase_f_20261219/provar_b1.py C:/motor_execucoes/prova_b1_20261219

Pronto quando: os 2.578 documentos (2.554 das regras curadas, com os dois da BrasilAgro, e, de datas_de_prova.json, os dois da IGB, catorze da Schlosser e o 130096 da 023426) saem "refeito" (ou "em_dia"), nenhum canonical_id repetido com conteúdo diferente (o preparo para), regras_na_rodada
diz 2.554 documentos e 24.785 regras, regras_nao_aplicadas vazia (vintage.unapplied no arquivo escrito), e documentos_de_regra_fora_da_rodada lista só 143189 v1, 161641 v1, 161867 v1, 162005 v1, 162007 v1, 162016 v1, 162085 v1, 162212 v1, 162250 v1, 162281 v1, 162293 v1, 162311 v1, 162317 v1, 162324 v1, 162334 v1, 162336 v1, 162349 v1, 162430 v1, 162463 v1, 162487 v1, 162496 v1, 162498 v1, 162505 v1, 162550 v1, 162560 v1, 162570 v1, 162571 v1, 162572 v1, 162590 v1, 162632 v1, 162660 v1, 162661 v1, 162684 v1, 162698 v1, 162721 v1, 162722 v1, 162730 v1, 162798 v2 e 163164 v1 (209 regras, que chegam com a safra) e 125703 v1 (uma regra; ITR 1T23 da Tenda reenviado como DFP e retirado pela curadoria na v11). O pico de
memória fica em C:/motor_execucoes/conferencias.jsonl. Documento que só difere num aviso que o motor não lê é refeito e
sai em so_aviso_diferente (vintage.warnings_only, 23/12/2026); com qualquer outra diferença, o preparo para com o documento: o caso vai
ao pesquisador como decisão de método, com o mecanismo explicado, e não se contorna no código.
"""
import json
import sys
import time
from pathlib import Path

from marketdata.live import update


def main(saida: str) -> int:
    out = Path(saida)
    inputs = out / "insumos"
    if inputs.exists() and any(inputs.iterdir()):
        raise SystemExit(f"{inputs} já tem arquivos: use outra pasta")
    inputs.mkdir(parents=True, exist_ok=True)
    root = Path.cwd()
    started = time.time()
    table, cut = {}, []
    receipt = update._full_controls(update.Run("prova_b1", root), table, cut, inputs)
    summary = {"pasta": str(out), "segundos": round(time.time() - started, 1), "trocas": table, "cortados": cut, "controles": receipt}
    if receipt is not None:
        from marketdata.live import vintage
        documents = [str(root / source) for source in (update.DOCUMENTS, update.DOCUMENTS_RESTATED)]
        written = Path(receipt["controles"])
        summary["regras_nao_aplicadas"] = vintage.unapplied(vintage.curated_rules(root), vintage.applied_ledger(written), written, documents)
        states = {}
        for doc in receipt["controles_refeitos"].values():
            states[doc["estado"]] = states.get(doc["estado"], 0) + 1
        summary["estados"] = states
        summary["so_aviso_diferente"] = {name: doc["so_aviso_diferente"] for name, doc in receipt["controles_refeitos"].items() if doc.get("so_aviso_diferente")}
        summary["sem_linha_na_v17"] = sorted(name for name, doc in receipt["controles_refeitos"].items() if (doc.get("linhas") or {}).get("antes") == 0)
    (out / "prova_b1.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: summary.get(k) for k in ("segundos", "estados", "so_aviso_diferente", "sem_linha_na_v17")} | {"regras_na_rodada": (receipt or {}).get("regras_na_rodada")}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("uso: provar_b1.py <pasta de saída em C:/motor_execucoes>")
    sys.exit(main(sys.argv[1]))
